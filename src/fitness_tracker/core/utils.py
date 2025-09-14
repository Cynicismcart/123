"""
AI智能减脂监控系统 - 通用工具函数库
文件位置: src/fitness_tracker/core/utils.py

功能特性:
- 完整的健身计算函数库（BMI、BMR、TDEE、体脂率等）
- 数据格式化和转换工具
- 日期时间处理工具
- 字符串处理和验证
- 文件系统操作工具  
- 加密解密安全工具
- 单位转换计算
- 缓存和性能优化
- 数据导入导出辅助
- 统计分析工具
- 用户体验增强工具
"""

import os
import re
import json
import csv
import hashlib
import base64
import gzip
import pickle
import tempfile
import shutil
import functools
import threading
import time
import math
import statistics
from pathlib import Path
from datetime import datetime, timedelta, date
from typing import (
    Dict, List, Tuple, Any, Optional, Union, Callable,
    TypeVar, Generic, Iterator, Set
)
from dataclasses import dataclass, asdict
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
import logging

# 第三方库
try:
    import pandas as pd
    import numpy as np
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from PyQt6.QtCore import QSettings, QStandardPaths, QTimer
    from PyQt6.QtGui import QPixmap, QIcon
except ImportError as e:
    print(f"Warning: Some optional dependencies not available: {e}")

# 导入自定义模块
try:
    from .constants import (
        BMRFormulas, TDEEMultipliers, BodyMetrics, NutritionConstants,
        PhysicalConstants, ValidationRules, EXERCISE_METS
    )
    from .exceptions import ValidationError, FileOperationError
except ImportError:
    # 开发时的相对导入
    from constants import (
        BMRFormulas, TDEEMultipliers, BodyMetrics, NutritionConstants,
        PhysicalConstants, ValidationRules, EXERCISE_METS
    )
    from exceptions import ValidationError, FileOperationError

# ================================
# 类型定义
# ================================

T = TypeVar('T')
Number = Union[int, float, Decimal]
DateLike = Union[datetime, date, str]


# ================================
# 健身计算函数
# ================================

class FitnessCalculator:
    """健身相关计算函数集合"""

    @staticmethod
    def calculate_bmi(weight_kg: float, height_cm: float) -> float:
        """
        计算BMI (Body Mass Index)

        Args:
            weight_kg: 体重（公斤）
            height_cm: 身高（厘米）

        Returns:
            BMI值

        Raises:
            ValidationError: 参数无效
        """
        if not (ValidationRules.WEIGHT_MIN_KG <= weight_kg <= ValidationRules.WEIGHT_MAX_KG):
            raise ValidationError(f"体重超出有效范围: {weight_kg}kg")

        if not (ValidationRules.HEIGHT_MIN_CM <= height_cm <= ValidationRules.HEIGHT_MAX_CM):
            raise ValidationError(f"身高超出有效范围: {height_cm}cm")

        height_m = height_cm / 100.0
        bmi = weight_kg / (height_m ** 2)
        return round(bmi, 2)

    @staticmethod
    def classify_bmi(bmi: float) -> str:
        """
        BMI分类

        Args:
            bmi: BMI值

        Returns:
            BMI分类字符串
        """
        if bmi < BodyMetrics.BMI_UNDERWEIGHT:
            return "体重不足"
        elif bmi <= BodyMetrics.BMI_NORMAL_MAX:
            return "正常"
        elif bmi <= BodyMetrics.BMI_OVERWEIGHT_MAX:
            return "超重"
        elif bmi <= BodyMetrics.BMI_OBESE_CLASS_1_MAX:
            return "轻度肥胖"
        elif bmi <= BodyMetrics.BMI_OBESE_CLASS_2_MAX:
            return "中度肥胖"
        else:
            return "重度肥胖"

    @staticmethod
    def calculate_bmr(
            weight_kg: float,
            height_cm: float,
            age: int,
            gender: str,
            formula: str = "mifflin"
    ) -> float:
        """
        计算基础代谢率 (BMR)

        Args:
            weight_kg: 体重（公斤）
            height_cm: 身高（厘米）
            age: 年龄
            gender: 性别 ("male" 或 "female")
            formula: 计算公式 ("mifflin", "harris", "katch")

        Returns:
            BMR值（kcal/day）
        """
        gender = gender.lower()
        formula = formula.lower()

        if formula == "mifflin":
            # Mifflin-St Jeor 公式（推荐）
            if gender == "male":
                bmr = (
                        BMRFormulas.MifflinStJeor.MALE_BASE +
                        BMRFormulas.MifflinStJeor.MALE_WEIGHT_FACTOR * weight_kg +
                        BMRFormulas.MifflinStJeor.MALE_HEIGHT_FACTOR * height_cm -
                        BMRFormulas.MifflinStJeor.MALE_AGE_FACTOR * age +
                        BMRFormulas.MifflinStJeor.MALE_CONSTANT
                )
            else:
                bmr = (
                        BMRFormulas.MifflinStJeor.FEMALE_BASE +
                        BMRFormulas.MifflinStJeor.FEMALE_WEIGHT_FACTOR * weight_kg +
                        BMRFormulas.MifflinStJeor.FEMALE_HEIGHT_FACTOR * height_cm -
                        BMRFormulas.MifflinStJeor.FEMALE_AGE_FACTOR * age +
                        BMRFormulas.MifflinStJeor.FEMALE_CONSTANT
                )

        elif formula == "harris":
            # Harris-Benedict 修正公式
            if gender == "male":
                bmr = (
                        BMRFormulas.HarrisBenedict.MALE_BASE +
                        BMRFormulas.HarrisBenedict.MALE_WEIGHT_FACTOR * weight_kg +
                        BMRFormulas.HarrisBenedict.MALE_HEIGHT_FACTOR * height_cm -
                        BMRFormulas.HarrisBenedict.MALE_AGE_FACTOR * age
                )
            else:
                bmr = (
                        BMRFormulas.HarrisBenedict.FEMALE_BASE +
                        BMRFormulas.HarrisBenedict.FEMALE_WEIGHT_FACTOR * weight_kg +
                        BMRFormulas.HarrisBenedict.FEMALE_HEIGHT_FACTOR * height_cm -
                        BMRFormulas.HarrisBenedict.FEMALE_AGE_FACTOR * age
                )

        elif formula == "katch":
            # 需要体脂率或瘦体重
            raise NotImplementedError("Katch-McArdle公式需要体脂率参数")

        else:
            raise ValueError(f"不支持的BMR计算公式: {formula}")

        return round(bmr, 1)

    @staticmethod
    def calculate_tdee(bmr: float, activity_level: str) -> float:
        """
        计算总日消耗 (TDEE)

        Args:
            bmr: 基础代谢率
            activity_level: 活动水平

        Returns:
            TDEE值（kcal/day）
        """
        multipliers = {
            "sedentary": TDEEMultipliers.SEDENTARY,
            "light": TDEEMultipliers.LIGHTLY_ACTIVE,
            "moderate": TDEEMultipliers.MODERATELY_ACTIVE,
            "active": TDEEMultipliers.VERY_ACTIVE,
            "very_active": TDEEMultipliers.EXTREMELY_ACTIVE
        }

        if activity_level not in multipliers:
            raise ValueError(f"不支持的活动水平: {activity_level}")

        tdee = bmr * multipliers[activity_level]
        return round(tdee, 1)

    @staticmethod
    def calculate_body_fat_navy(
            waist_cm: float,
            neck_cm: float,
            height_cm: float,
            gender: str,
            hips_cm: Optional[float] = None
    ) -> float:
        """
        使用美国海军公式计算体脂率

        Args:
            waist_cm: 腰围（厘米）
            neck_cm: 颈围（厘米）
            height_cm: 身高（厘米）
            gender: 性别
            hips_cm: 臀围（厘米，女性需要）

        Returns:
            体脂率百分比
        """
        gender = gender.lower()

        if gender == "male":
            body_fat = (
                    495 / (1.0324 - 0.19077 * math.log10(waist_cm - neck_cm) +
                           0.15456 * math.log10(height_cm)) - 450
            )
        else:
            if hips_cm is None:
                raise ValueError("女性体脂率计算需要臀围参数")

            body_fat = (
                    495 / (1.29579 - 0.35004 * math.log10(waist_cm + hips_cm - neck_cm) +
                           0.22100 * math.log10(height_cm)) - 450
            )

        return max(0, round(body_fat, 1))

    @staticmethod
    def calculate_ideal_weight_range(height_cm: float, gender: str) -> Tuple[float, float]:
        """
        计算理想体重范围

        Args:
            height_cm: 身高（厘米）
            gender: 性别

        Returns:
            (最小理想体重, 最大理想体重)
        """
        height_m = height_cm / 100.0

        # 基于BMI 18.5-24.9的理想体重范围
        min_weight = 18.5 * (height_m ** 2)
        max_weight = 24.9 * (height_m ** 2)

        return (round(min_weight, 1), round(max_weight, 1))

    @staticmethod
    def calculate_max_heart_rate(age: int, formula: str = "tanaka") -> int:
        """
        计算最大心率

        Args:
            age: 年龄
            formula: 计算公式 ("tanaka", "fox")

        Returns:
            最大心率（bpm）
        """
        if formula == "tanaka":
            # Tanaka公式，更准确
            max_hr = 208 - (0.7 * age)
        else:
            # 传统Fox公式
            max_hr = 220 - age

        return round(max_hr)

    @staticmethod
    def calculate_heart_rate_zones(max_hr: int) -> Dict[str, Tuple[int, int]]:
        """
        计算心率训练区间

        Args:
            max_hr: 最大心率

        Returns:
            心率区间字典
        """
        return {
            "恢复区": (round(max_hr * 0.50), round(max_hr * 0.60)),
            "有氧基础": (round(max_hr * 0.60), round(max_hr * 0.70)),
            "有氧区": (round(max_hr * 0.70), round(max_hr * 0.80)),
            "无氧阈值": (round(max_hr * 0.80), round(max_hr * 0.90)),
            "无氧区": (round(max_hr * 0.90), round(max_hr * 1.00))
        }

    @staticmethod
    def calculate_one_rep_max(weight: float, reps: int, formula: str = "brzycki") -> float:
        """
        计算1RM (一次最大重量)

        Args:
            weight: 举起的重量
            reps: 重复次数
            formula: 计算公式

        Returns:
            1RM重量
        """
        if reps == 1:
            return weight

        if formula == "brzycki":
            # Brzycki公式，适用于2-10次
            one_rm = weight * (36 / (37 - reps))
        elif formula == "epley":
            # Epley公式
            one_rm = weight * (1 + reps / 30)
        elif formula == "lander":
            # Lander公式
            one_rm = weight * (100 / (101.3 - 2.67123 * reps))
        else:
            raise ValueError(f"不支持的1RM计算公式: {formula}")

        return round(one_rm, 1)

    @staticmethod
    def calculate_calories_burned(
            activity: str,
            duration_minutes: int,
            weight_kg: float,
            intensity: str = "moderate"
    ) -> float:
        """
        计算运动消耗热量

        Args:
            activity: 运动类型
            duration_minutes: 运动时长（分钟）
            weight_kg: 体重（公斤）
            intensity: 运动强度

        Returns:
            消耗热量（kcal）
        """
        # 获取METs值
        activity_key = f"{activity}_{intensity}" if intensity != "moderate" else activity
        mets = EXERCISE_METS.get(activity_key, EXERCISE_METS.get(activity, 5.0))

        # 计算热量: METs × 体重(kg) × 时间(小时)
        calories = mets * weight_kg * (duration_minutes / 60)
        return round(calories, 1)

    @staticmethod
    def calculate_protein_needs(
            weight_kg: float,
            activity_level: str,
            goal: str = "maintain"
    ) -> float:
        """
        计算蛋白质需求

        Args:
            weight_kg: 体重（公斤）
            activity_level: 活动水平
            goal: 目标 ("maintain", "cutting", "bulking")

        Returns:
            每日蛋白质需求（克）
        """
        if goal == "cutting":
            protein_per_kg = NutritionConstants.PROTEIN_CUTTING
        elif goal == "bulking":
            protein_per_kg = NutritionConstants.PROTEIN_BULKING
        elif activity_level in ["very_active", "extremely_active"]:
            protein_per_kg = NutritionConstants.PROTEIN_ATHLETE
        elif activity_level in ["moderately_active"]:
            protein_per_kg = NutritionConstants.PROTEIN_ACTIVE
        else:
            protein_per_kg = NutritionConstants.PROTEIN_SEDENTARY

        return round(weight_kg * protein_per_kg, 1)

    @staticmethod
    def calculate_macros(
            calories: float,
            goal: str = "maintain",
            custom_ratios: Optional[Dict[str, float]] = None
    ) -> Dict[str, float]:
        """
        计算宏量营养素分配

        Args:
            calories: 目标热量
            goal: 目标类型
            custom_ratios: 自定义比例

        Returns:
            宏量营养素分配 (蛋白质、碳水、脂肪的克数)
        """
        if custom_ratios:
            protein_ratio = custom_ratios.get("protein", 0.25)
            carb_ratio = custom_ratios.get("carbs", 0.50)
            fat_ratio = custom_ratios.get("fat", 0.25)
        else:
            if goal == "cutting":
                protein_ratio, carb_ratio, fat_ratio = 0.30, 0.40, 0.30
            elif goal == "bulking":
                protein_ratio, carb_ratio, fat_ratio = 0.25, 0.50, 0.25
            else:
                protein_ratio, carb_ratio, fat_ratio = 0.25, 0.50, 0.25

        protein_calories = calories * protein_ratio
        carb_calories = calories * carb_ratio
        fat_calories = calories * fat_ratio

        return {
            "protein_g": round(protein_calories / NutritionConstants.PROTEIN_KCAL_PER_GRAM, 1),
            "carbs_g": round(carb_calories / NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM, 1),
            "fat_g": round(fat_calories / NutritionConstants.FAT_KCAL_PER_GRAM, 1)
        }


# ================================
# 数据格式化工具
# ================================

class DataFormatter:
    """数据格式化工具"""

    @staticmethod
    def format_number(
            value: Number,
            decimal_places: int = 1,
            use_comma: bool = True
    ) -> str:
        """
        格式化数字

        Args:
            value: 数值
            decimal_places: 小数位数
            use_comma: 是否使用千分位分隔符

        Returns:
            格式化后的字符串
        """
        if value is None:
            return "N/A"

        # 使用Decimal确保精度
        decimal_value = Decimal(str(value))

        # 四舍五入到指定小数位
        quantized = decimal_value.quantize(
            Decimal('0.' + '0' * decimal_places),
            rounding=ROUND_HALF_UP
        )

        formatted = str(quantized)

        if use_comma and '.' in formatted:
            integer_part, decimal_part = formatted.split('.')
            integer_part = f"{int(integer_part):,}"
            formatted = f"{integer_part}.{decimal_part}"
        elif use_comma:
            formatted = f"{int(quantized):,}"

        return formatted

    @staticmethod
    def format_weight(weight_kg: float, unit: str = "kg", decimal_places: int = 2) -> str:
        """格式化体重显示"""
        if unit == "lb":
            weight_value = weight_kg * PhysicalConstants.KG_TO_LB
            unit_str = "磅"
        else:
            weight_value = weight_kg
            unit_str = "公斤"

        return f"{DataFormatter.format_number(weight_value, decimal_places)}{unit_str}"

    @staticmethod
    def format_height(height_cm: float, unit: str = "cm") -> str:
        """格式化身高显示"""
        if unit == "ft":
            total_inches = height_cm * PhysicalConstants.CM_TO_INCHES
            feet = int(total_inches // 12)
            inches = round(total_inches % 12, 1)
            return f"{feet}'${inches}\""
        else:
            return f"{DataFormatter.format_number(height_cm, 1)}厘米"

    @staticmethod
    def format_calories(calories: float) -> str:
        """格式化热量显示"""
        return f"{DataFormatter.format_number(calories, 0)}千卡"

    @staticmethod
    def format_percentage(value: float, decimal_places: int = 1) -> str:
        """格式化百分比"""
        return f"{DataFormatter.format_number(value, decimal_places)}%"

    @staticmethod
    def format_duration(minutes: int) -> str:
        """格式化时长显示"""
        if minutes < 60:
            return f"{minutes}分钟"
        else:
            hours = minutes // 60
            remaining_minutes = minutes % 60
            if remaining_minutes == 0:
                return f"{hours}小时"
            else:
                return f"{hours}小时{remaining_minutes}分钟"

    @staticmethod
    def format_date_range(start_date: date, end_date: date) -> str:
        """格式化日期范围"""
        if start_date == end_date:
            return start_date.strftime("%Y年%m月%d日")
        elif start_date.year == end_date.year:
            if start_date.month == end_date.month:
                return f"{start_date.year}年{start_date.month}月{start_date.day}-{end_date.day}日"
            else:
                return f"{start_date.year}年{start_date.month}月{start_date.day}日-{end_date.month}月{end_date.day}日"
        else:
            return f"{start_date.strftime('%Y年%m月%d日')} - {end_date.strftime('%Y年%m月%d日')}"


# ================================
# 日期时间工具
# ================================

class DateTimeUtils:
    """日期时间处理工具"""

    @staticmethod
    def parse_date(date_str: str, formats: Optional[List[str]] = None) -> date:
        """
        解析日期字符串

        Args:
            date_str: 日期字符串
            formats: 尝试的日期格式列表

        Returns:
            date对象
        """
        if formats is None:
            formats = [
                "%Y-%m-%d",
                "%Y/%m/%d",
                "%m/%d/%Y",
                "%d/%m/%Y",
                "%Y-%m-%d %H:%M:%S",
                "%Y/%m/%d %H:%M:%S"
            ]

        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue

        raise ValueError(f"无法解析日期字符串: {date_str}")

    @staticmethod
    def get_date_range(
            start_date: DateLike,
            end_date: DateLike
    ) -> List[date]:
        """
        获取日期范围内的所有日期

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            日期列表
        """
        if isinstance(start_date, str):
            start_date = DateTimeUtils.parse_date(start_date)
        elif isinstance(start_date, datetime):
            start_date = start_date.date()

        if isinstance(end_date, str):
            end_date = DateTimeUtils.parse_date(end_date)
        elif isinstance(end_date, datetime):
            end_date = end_date.date()

        dates = []
        current_date = start_date
        while current_date <= end_date:
            dates.append(current_date)
            current_date += timedelta(days=1)

        return dates

    @staticmethod
    def get_week_start(target_date: date, start_day: int = 0) -> date:
        """
        获取周的开始日期

        Args:
            target_date: 目标日期
            start_day: 周开始日 (0=周一, 6=周日)

        Returns:
            周开始日期
        """
        days_since_start = (target_date.weekday() - start_day) % 7
        return target_date - timedelta(days=days_since_start)

    @staticmethod
    def get_month_start(target_date: date) -> date:
        """获取月份开始日期"""
        return date(target_date.year, target_date.month, 1)

    @staticmethod
    def get_month_end(target_date: date) -> date:
        """获取月份结束日期"""
        if target_date.month == 12:
            next_month = date(target_date.year + 1, 1, 1)
        else:
            next_month = date(target_date.year, target_date.month + 1, 1)
        return next_month - timedelta(days=1)

    @staticmethod
    def calculate_age(birth_date: date, reference_date: Optional[date] = None) -> int:
        """
        计算年龄

        Args:
            birth_date: 出生日期
            reference_date: 参考日期，默认为今天

        Returns:
            年龄
        """
        if reference_date is None:
            reference_date = date.today()

        age = reference_date.year - birth_date.year

        # 检查是否还没到生日
        if (reference_date.month, reference_date.day) < (birth_date.month, birth_date.day):
            age -= 1

        return age

    @staticmethod
    def days_between(date1: date, date2: date) -> int:
        """计算两个日期之间的天数"""
        return abs((date2 - date1).days)

    @staticmethod
    def is_weekend(target_date: date) -> bool:
        """判断是否为周末"""
        return target_date.weekday() >= 5

    @staticmethod
    def get_relative_date_string(target_date: date) -> str:
        """获取相对日期字符串（今天、昨天、明天等）"""
        today = date.today()
        delta = (target_date - today).days

        if delta == 0:
            return "今天"
        elif delta == 1:
            return "明天"
        elif delta == -1:
            return "昨天"
        elif delta == 2:
            return "后天"
        elif delta == -2:
            return "前天"
        elif 0 < delta <= 7:
            return f"{delta}天后"
        elif -7 <= delta < 0:
            return f"{abs(delta)}天前"
        else:
            return target_date.strftime("%m月%d日")


# ================================
# 字符串处理工具
# ================================

class StringUtils:
    """字符串处理工具"""

    @staticmethod
    def is_valid_email(email: str) -> bool:
        """验证邮箱格式"""
        pattern = ValidationRules.EMAIL_PATTERN
        return bool(re.match(pattern, email))

    @staticmethod
    def is_valid_phone(phone: str) -> bool:
        """验证手机号格式"""
        pattern = ValidationRules.PHONE_PATTERN
        return bool(re.match(pattern, phone))

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """
        清理文件名，移除非法字符

        Args:
            filename: 原始文件名

        Returns:
            清理后的文件名
        """
        # 移除或替换非法字符
        illegal_chars = '<>:"/\\|?*'
        for char in illegal_chars:
            filename = filename.replace(char, '_')

        # 移除连续的空格和下划线
        filename = re.sub(r'[_\s]+', '_', filename)

        # 移除开头和结尾的空格和下划线
        filename = filename.strip(' _')

        # 限制长度
        if len(filename) > 255:
            name, ext = os.path.splitext(filename)
            filename = name[:255 - len(ext)] + ext

        return filename

    @staticmethod
    def truncate_text(text: str, max_length: int, suffix: str = "...") -> str:
        """
        截断文本

        Args:
            text: 原始文本
            max_length: 最大长度
            suffix: 后缀

        Returns:
            截断后的文本
        """
        if len(text) <= max_length:
            return text

        return text[:max_length - len(suffix)] + suffix

    @staticmethod
    def camel_to_snake(name: str) -> str:
        """驼峰命名转下划线命名"""
        s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
        return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()

    @staticmethod
    def snake_to_camel(name: str) -> str:
        """下划线命名转驼峰命名"""
        components = name.split('_')
        return components[0] + ''.join(x.title() for x in components[1:])

    @staticmethod
    def generate_slug(text: str) -> str:
        """
        生成URL友好的slug

        Args:
            text: 原始文本

        Returns:
            slug字符串
        """
        # 转换为小写
        text = text.lower()

        # 移除特殊字符，只保留字母数字和空格
        text = re.sub(r'[^\w\s-]', '', text)

        # 将空格替换为连字符
        text = re.sub(r'[\s_-]+', '-', text)

        # 移除开头和结尾的连字符
        text = text.strip('-')

        return text

    @staticmethod
    def mask_sensitive_data(data: str, mask_char: str = "*", visible_chars: int = 4) -> str:
        """
        遮蔽敏感数据

        Args:
            data: 敏感数据
            mask_char: 遮蔽字符
            visible_chars: 可见字符数

        Returns:
            遮蔽后的字符串
        """
        if len(data) <= visible_chars:
            return mask_char * len(data)

        visible_prefix = data[:visible_chars // 2]
        visible_suffix = data[-(visible_chars // 2):] if visible_chars > 1 else ""
        mask_length = len(data) - len(visible_prefix) - len(visible_suffix)

        return visible_prefix + mask_char * mask_length + visible_suffix


# ================================
# 文件系统工具
# ================================

class FileUtils:
    """文件系统操作工具"""

    @staticmethod
    def ensure_directory(directory: Union[str, Path]) -> Path:
        """
        确保目录存在

        Args:
            directory: 目录路径

        Returns:
            Path对象
        """
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def get_file_size(file_path: Union[str, Path]) -> int:
        """
        获取文件大小

        Args:
            file_path: 文件路径

        Returns:
            文件大小（字节）
        """
        return Path(file_path).stat().st_size

    @staticmethod
    def format_file_size(size_bytes: int) -> str:
        """
        格式化文件大小

        Args:
            size_bytes: 字节数

        Returns:
            格式化后的大小字符串
        """
        if size_bytes == 0:
            return "0B"

        size_names = ["B", "KB", "MB", "GB", "TB"]
        i = int(math.floor(math.log(size_bytes, 1024)))
        p = math.pow(1024, i)
        s = round(size_bytes / p, 2)

        return f"{s}{size_names[i]}"

    @staticmethod
    def get_available_filename(file_path: Union[str, Path]) -> Path:
        """
        获取可用的文件名（如果文件已存在，则添加序号）

        Args:
            file_path: 文件路径

        Returns:
            可用的文件路径
        """
        path = Path(file_path)

        if not path.exists():
            return path

        stem = path.stem
        suffix = path.suffix
        parent = path.parent

        counter = 1
        while True:
            new_name = f"{stem}_{counter}{suffix}"
            new_path = parent / new_name
            if not new_path.exists():
                return new_path
            counter += 1

    @staticmethod
    def copy_with_progress(
            src: Union[str, Path],
            dst: Union[str, Path],
            progress_callback: Optional[Callable[[int, int], None]] = None
    ):
        """
        带进度回调的文件复制

        Args:
            src: 源文件路径
            dst: 目标文件路径
            progress_callback: 进度回调函数 (已复制字节, 总字节)
        """
        src_path = Path(src)
        dst_path = Path(dst)

        # 确保目标目录存在
        dst_path.parent.mkdir(parents=True, exist_ok=True)

        file_size = src_path.stat().st_size
        copied = 0

        with open(src_path, 'rb') as src_file, open(dst_path, 'wb') as dst_file:
            while True:
                chunk = src_file.read(8192)  # 8KB chunks
                if not chunk:
                    break

                dst_file.write(chunk)
                copied += len(chunk)

                if progress_callback:
                    progress_callback(copied, file_size)

    @staticmethod
    def clean_temp_files(temp_dir: Optional[Union[str, Path]] = None, older_than_days: int = 7):
        """
        清理临时文件

        Args:
            temp_dir: 临时目录，默认使用系统临时目录
            older_than_days: 清理多少天前的文件
        """
        if temp_dir is None:
            temp_dir = Path(tempfile.gettempdir())
        else:
            temp_dir = Path(temp_dir)

        cutoff_time = time.time() - (older_than_days * 24 * 60 * 60)

        for file_path in temp_dir.rglob('*'):
            if file_path.is_file():
                try:
                    if file_path.stat().st_mtime < cutoff_time:
                        file_path.unlink()
                except (OSError, IOError):
                    # 文件可能被其他进程使用
                    pass


# ================================
# 加密解密工具
# ================================

class CryptoUtils:
    """加密解密工具"""

    @staticmethod
    def generate_key() -> bytes:
        """生成新的加密密钥"""
        return Fernet.generate_key()

    @staticmethod
    def derive_key_from_password(password: str, salt: bytes) -> bytes:
        """
        从密码派生密钥

        Args:
            password: 密码
            salt: 盐值

        Returns:
            派生的密钥
        """
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode()))

    @staticmethod
    def encrypt_data(data: Union[str, bytes], key: bytes) -> bytes:
        """
        加密数据

        Args:
            data: 要加密的数据
            key: 加密密钥

        Returns:
            加密后的数据
        """
        if isinstance(data, str):
            data = data.encode()

        f = Fernet(key)
        return f.encrypt(data)

    @staticmethod
    def decrypt_data(encrypted_data: bytes, key: bytes) -> bytes:
        """
        解密数据

        Args:
            encrypted_data: 加密的数据
            key: 解密密钥

        Returns:
            解密后的数据
        """
        f = Fernet(key)
        return f.decrypt(encrypted_data)

    @staticmethod
    def hash_password(password: str, salt: Optional[bytes] = None) -> Tuple[bytes, bytes]:
        """
        哈希密码

        Args:
            password: 明文密码
            salt: 盐值，如果为None则生成新的

        Returns:
            (哈希值, 盐值)
        """
        if salt is None:
            salt = os.urandom(32)

        pwdhash = hashlib.pbkdf2_hmac('sha256',
                                      password.encode('utf-8'),
                                      salt,
                                      100000)
        return pwdhash, salt

    @staticmethod
    def verify_password(password: str, hash_value: bytes, salt: bytes) -> bool:
        """
        验证密码

        Args:
            password: 明文密码
            hash_value: 哈希值
            salt: 盐值

        Returns:
            密码是否正确
        """
        pwdhash, _ = CryptoUtils.hash_password(password, salt)
        return pwdhash == hash_value

    @staticmethod
    def generate_random_string(length: int = 16) -> str:
        """生成随机字符串"""
        import secrets
        import string

        alphabet = string.ascii_letters + string.digits
        return ''.join(secrets.choice(alphabet) for _ in range(length))


# ================================
# 单位转换工具
# ================================

class UnitConverter:
    """单位转换工具"""

    @staticmethod
    def kg_to_lb(kg: float) -> float:
        """公斤转磅"""
        return kg * PhysicalConstants.KG_TO_LB

    @staticmethod
    def lb_to_kg(lb: float) -> float:
        """磅转公斤"""
        return lb * PhysicalConstants.LB_TO_KG

    @staticmethod
    def cm_to_inches(cm: float) -> float:
        """厘米转英寸"""
        return cm * PhysicalConstants.CM_TO_INCHES

    @staticmethod
    def inches_to_cm(inches: float) -> float:
        """英寸转厘米"""
        return inches * PhysicalConstants.INCHES_TO_CM

    @staticmethod
    def celsius_to_fahrenheit(celsius: float) -> float:
        """摄氏度转华氏度"""
        return (celsius * 9 / 5) + 32

    @staticmethod
    def fahrenheit_to_celsius(fahrenheit: float) -> float:
        """华氏度转摄氏度"""
        return (fahrenheit - 32) * 5 / 9

    @staticmethod
    def kcal_to_kj(kcal: float) -> float:
        """千卡转千焦"""
        return kcal * PhysicalConstants.KCAL_TO_KJ

    @staticmethod
    def kj_to_kcal(kj: float) -> float:
        """千焦转千卡"""
        return kj * PhysicalConstants.KJ_TO_KCAL


# ================================
# 缓存和性能优化工具
# ================================

class CacheUtils:
    """缓存工具"""

    _cache = {}
    _cache_timestamps = {}
    _lock = threading.Lock()

    @classmethod
    def cached(cls, ttl: int = 3600, key_func: Optional[Callable] = None):
        """
        缓存装饰器

        Args:
            ttl: 缓存时间（秒）
            key_func: 自定义键生成函数
        """

        def decorator(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # 生成缓存键
                if key_func:
                    cache_key = key_func(*args, **kwargs)
                else:
                    cache_key = f"{func.__name__}:{hash((args, tuple(sorted(kwargs.items()))))}"

                with cls._lock:
                    # 检查缓存是否存在且未过期
                    if cache_key in cls._cache:
                        timestamp = cls._cache_timestamps.get(cache_key, 0)
                        if time.time() - timestamp < ttl:
                            return cls._cache[cache_key]

                    # 执行函数并缓存结果
                    result = func(*args, **kwargs)
                    cls._cache[cache_key] = result
                    cls._cache_timestamps[cache_key] = time.time()

                    return result

            return wrapper

        return decorator

    @classmethod
    def clear_cache(cls, pattern: Optional[str] = None):
        """
        清理缓存

        Args:
            pattern: 要清理的键模式，如果为None则清理所有
        """
        with cls._lock:
            if pattern is None:
                cls._cache.clear()
                cls._cache_timestamps.clear()
            else:
                keys_to_remove = [key for key in cls._cache.keys() if pattern in key]
                for key in keys_to_remove:
                    del cls._cache[key]
                    if key in cls._cache_timestamps:
                        del cls._cache_timestamps[key]

    @classmethod
    def cache_info(cls) -> Dict[str, Any]:
        """获取缓存信息"""
        with cls._lock:
            current_time = time.time()
            expired_count = sum(
                1 for timestamp in cls._cache_timestamps.values()
                if current_time - timestamp >= 3600
            )

            return {
                "total_entries": len(cls._cache),
                "expired_entries": expired_count,
                "memory_usage": sum(
                    len(str(key)) + len(str(value))
                    for key, value in cls._cache.items()
                )
            }


# ================================
# 统计分析工具
# ================================

class StatsUtils:
    """统计分析工具"""

    @staticmethod
    def calculate_trend(values: List[float], window: int = 7) -> str:
        """
        计算趋势

        Args:
            values: 数值列表
            window: 窗口大小

        Returns:
            趋势字符串 ("上升", "下降", "稳定")
        """
        if len(values) < 2:
            return "稳定"

        # 使用线性回归计算趋势
        recent_values = values[-window:] if len(values) >= window else values
        x = list(range(len(recent_values)))

        if len(recent_values) < 2:
            return "稳定"

        # 简单线性回归
        n = len(recent_values)
        sum_x = sum(x)
        sum_y = sum(recent_values)
        sum_xy = sum(x[i] * recent_values[i] for i in range(n))
        sum_x2 = sum(xi * xi for xi in x)

        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)

        if abs(slope) < 0.1:  # 阈值可调整
            return "稳定"
        elif slope > 0:
            return "上升"
        else:
            return "下降"

    @staticmethod
    def calculate_moving_average(values: List[float], window: int = 7) -> List[float]:
        """
        计算移动平均

        Args:
            values: 数值列表
            window: 窗口大小

        Returns:
            移动平均列表
        """
        if len(values) < window:
            return values

        moving_averages = []
        for i in range(len(values)):
            if i < window - 1:
                moving_averages.append(values[i])
            else:
                avg = sum(values[i - window + 1:i + 1]) / window
                moving_averages.append(avg)

        return moving_averages

    @staticmethod
    def detect_outliers(values: List[float], method: str = "iqr") -> List[int]:
        """
        检测异常值

        Args:
            values: 数值列表
            method: 检测方法 ("iqr", "zscore")

        Returns:
            异常值的索引列表
        """
        if len(values) < 4:
            return []

        outliers = []

        if method == "iqr":
            q1 = np.percentile(values, 25)
            q3 = np.percentile(values, 75)
            iqr = q3 - q1
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr

            for i, value in enumerate(values):
                if value < lower_bound or value > upper_bound:
                    outliers.append(i)

        elif method == "zscore":
            mean = statistics.mean(values)
            std = statistics.stdev(values)

            for i, value in enumerate(values):
                z_score = abs((value - mean) / std)
                if z_score > 2:  # 2个标准差外
                    outliers.append(i)

        return outliers

    @staticmethod
    def calculate_correlation(x: List[float], y: List[float]) -> float:
        """
        计算相关系数

        Args:
            x: 第一个变量的值列表
            y: 第二个变量的值列表

        Returns:
            皮尔逊相关系数
        """
        if len(x) != len(y) or len(x) < 2:
            return 0.0

        n = len(x)
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_x2 = sum(xi * xi for xi in x)
        sum_y2 = sum(yi * yi for yi in y)

        numerator = n * sum_xy - sum_x * sum_y
        denominator = math.sqrt((n * sum_x2 - sum_x ** 2) * (n * sum_y2 - sum_y ** 2))

        if denominator == 0:
            return 0.0

        return numerator / denominator


# ================================
# 用户体验增强工具
# ================================

class UXUtils:
    """用户体验增强工具"""

    @staticmethod
    def create_loading_animation(steps: List[str], delay: float = 0.5) -> Iterator[str]:
        """
        创建加载动画

        Args:
            steps: 动画步骤
            delay: 延迟时间

        Yields:
            当前动画步骤
        """
        while True:
            for step in steps:
                yield step
                time.sleep(delay)

    @staticmethod
    def format_large_number(number: int) -> str:
        """
        格式化大数字为用户友好格式

        Args:
            number: 数字

        Returns:
            格式化后的字符串
        """
        if number < 1000:
            return str(number)
        elif number < 1000000:
            return f"{number / 1000:.1f}K"
        elif number < 1000000000:
            return f"{number / 1000000:.1f}M"
        else:
            return f"{number / 1000000000:.1f}B"

    @staticmethod
    def create_progress_bar(
            current: int,
            total: int,
            width: int = 50,
            fill: str = "█",
            empty: str = "░"
    ) -> str:
        """
        创建文本进度条

        Args:
            current: 当前值
            total: 总值
            width: 进度条宽度
            fill: 填充字符
            empty: 空白字符

        Returns:
            进度条字符串
        """
        if total == 0:
            return empty * width

        filled_width = int(width * current / total)
        empty_width = width - filled_width

        percentage = 100 * current / total

        bar = fill * filled_width + empty * empty_width
        return f"|{bar}| {percentage:.1f}%"

    @staticmethod
    def generate_achievement_message(
            milestone: str,
            value: float,
            unit: str = "",
            congratulatory: bool = True
    ) -> str:
        """
        生成成就消息

        Args:
            milestone: 里程碑名称
            value: 达成的值
            unit: 单位
            congratulatory: 是否祝贺

        Returns:
            成就消息
        """
        prefix = "🎉 恭喜！" if congratulatory else "✅"
        formatted_value = DataFormatter.format_number(value, 1)

        return f"{prefix} 您已达成「{milestone}」! 当前: {formatted_value}{unit}"

    @staticmethod
    def create_health_tip(category: str, tips: List[str]) -> str:
        """
        创建健康小贴士

        Args:
            category: 类别
            tips: 贴士列表

        Returns:
            随机选择的贴士
        """
        import random

        tip_icons = {
            "nutrition": "🍎",
            "exercise": "🏃‍♂️",
            "sleep": "😴",
            "hydration": "💧",
            "general": "💡"
        }

        icon = tip_icons.get(category, "💡")
        selected_tip = random.choice(tips)

        return f"{icon} 健康小贴士：{selected_tip}"


# ================================
# 导出所有工具函数
# ================================

__all__ = [
    # 主要类
    'FitnessCalculator',
    'DataFormatter',
    'DateTimeUtils',
    'StringUtils',
    'FileUtils',
    'CryptoUtils',
    'UnitConverter',
    'CacheUtils',
    'StatsUtils',
    'UXUtils',

    # 类型定义
    'Number',
    'DateLike',
]

if __name__ == "__main__":
    # 工具函数测试
    print("=== AI智能减脂监控系统工具函数测试 ===")

    # 测试健身计算
    calc = FitnessCalculator()
    bmi = calc.calculate_bmi(70, 175)
    print(f"BMI计算: {bmi} ({calc.classify_bmi(bmi)})")

    bmr = calc.calculate_bmr(70, 175, 25, "male")
    print(f"BMR计算: {bmr} kcal/day")

    tdee = calc.calculate_tdee(bmr, "moderate")
    print(f"TDEE计算: {tdee} kcal/day")

    # 测试数据格式化
    formatter = DataFormatter()
    print(f"体重格式化: {formatter.format_weight(70.567)}")
    print(f"热量格式化: {formatter.format_calories(2543.7)}")

    # 测试日期工具
    date_utils = DateTimeUtils()
    today = date.today()
    print(f"相对日期: {date_utils.get_relative_date_string(today)}")
    print(f"周开始: {date_utils.get_week_start(today)}")

    # 测试统计工具
    stats = StatsUtils()
    values = [70.5, 70.3, 70.1, 69.8, 69.6, 69.4, 69.2]
    trend = stats.calculate_trend(values)
    print(f"趋势分析: {trend}")

    moving_avg = stats.calculate_moving_average(values, 3)
    print(f"移动平均: {[round(x, 1) for x in moving_avg[-3:]]}")

    print("工具函数测试完成！")