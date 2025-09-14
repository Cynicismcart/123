"""
AI智能减脂监控系统 - 数据格式化工具系统
文件位置: src/fitness_tracker/utils/formatters.py

功能特性:
- 健身数据专业格式化（体重、身高、体脂率、BMI等）
- 营养数据精确格式化（热量、宏量营养素、微量元素）
- 运动数据动态格式化（时长、强度、消耗、心率等）
- 多精度数值格式化（小数位控制、四舍五入、科学计数法）
- 日期时间智能格式化（相对时间、本地化、时区处理）
- 单位转换格式化（公制英制、温度、重量、距离）
- 百分比和比率美化（进度条、完成度、变化率）
- 多语言本地化支持（中英文、数字格式、货币符号）
- 数据导出格式化（CSV、JSON、PDF、Excel）
- 图表数据预处理（轴标签、图例、tooltip）
- 报告生成格式化（摘要、详细数据、趋势分析）
- 移动端适配格式化（屏幕尺寸、响应式显示）
"""

import re
import math
import locale
import decimal
from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN, ROUND_UP
from datetime import datetime, date, timedelta, timezone
from typing import (
    Union, Optional, Dict, List, Any, Tuple, Callable,
    Literal, TypeVar, Generic, Protocol
)
from dataclasses import dataclass, field
from enum import Enum, auto
from abc import ABC, abstractmethod
import logging

# 第三方库导入
try:
    import babel
    from babel.numbers import format_decimal, format_percent, format_currency
    from babel.dates import format_datetime, format_date, format_time
    from babel.core import Locale
    BABEL_AVAILABLE = True
except ImportError:
    BABEL_AVAILABLE = False
    logging.warning("Babel库未安装，将使用基础格式化功能")

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

try:
    from PyQt6.QtCore import QLocale, QDateTime
    PYQT_AVAILABLE = True
except ImportError:
    PYQT_AVAILABLE = False

# 类型定义
NumberType = Union[int, float, Decimal]
DateTimeType = Union[datetime, date, str]
FormatResult = Union[str, Dict[str, Any]]

# ================================
# 格式化配置类
# ================================

class FormatPrecision(Enum):
    """格式化精度枚举"""
    ULTRA_HIGH = auto()    # 超高精度（6位小数）
    HIGH = auto()          # 高精度（4位小数）
    MEDIUM = auto()        # 中等精度（2位小数）
    LOW = auto()           # 低精度（1位小数）
    INTEGER = auto()       # 整数精度（0位小数）


class DisplayContext(Enum):
    """显示上下文枚举"""
    DASHBOARD = "dashboard"           # 仪表板
    DETAILED_VIEW = "detailed"       # 详细视图
    SUMMARY_CARD = "summary"         # 摘要卡片
    CHART_LABEL = "chart"           # 图表标签
    EXPORT_DATA = "export"          # 导出数据
    MOBILE_VIEW = "mobile"          # 移动端视图
    NOTIFICATION = "notification"    # 通知消息
    REPORT = "report"               # 报告文档


class UnitSystem(Enum):
    """单位系统枚举"""
    METRIC = "metric"        # 公制
    IMPERIAL = "imperial"    # 英制
    MIXED = "mixed"         # 混合制


@dataclass
class FormatConfig:
    """格式化配置类"""
    locale: str = "zh_CN"
    unit_system: UnitSystem = UnitSystem.METRIC
    precision: FormatPrecision = FormatPrecision.MEDIUM
    context: DisplayContext = DisplayContext.DASHBOARD
    show_units: bool = True
    use_separators: bool = True
    decimal_places: Optional[int] = None
    rounding_mode: str = ROUND_HALF_UP
    currency_symbol: str = "¥"
    date_format: str = "default"
    time_format: str = "24h"
    timezone: Optional[str] = None
    compact_large_numbers: bool = True
    scientific_notation_threshold: float = 1e6
    null_display: str = "N/A"
    zero_display: Optional[str] = None
    negative_style: Literal["minus", "parentheses", "red"] = "minus"

    def __post_init__(self):
        """初始化后处理"""
        if self.decimal_places is None:
            self.decimal_places = self._get_default_decimal_places()

    def _get_default_decimal_places(self) -> int:
        """获取默认小数位数"""
        precision_map = {
            FormatPrecision.ULTRA_HIGH: 6,
            FormatPrecision.HIGH: 4,
            FormatPrecision.MEDIUM: 2,
            FormatPrecision.LOW: 1,
            FormatPrecision.INTEGER: 0
        }
        return precision_map.get(self.precision, 2)


# ================================
# 基础格式化器抽象类
# ================================

class BaseFormatter(ABC):
    """基础格式化器抽象类"""

    def __init__(self, config: Optional[FormatConfig] = None):
        self.config = config or FormatConfig()
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    @abstractmethod
    def format(self, value: Any, **kwargs) -> str:
        """格式化方法，子类必须实现"""
        pass

    def _handle_null_value(self, value: Any) -> Optional[str]:
        """处理空值"""
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return self.config.null_display
        return None

    def _apply_negative_style(self, formatted: str, is_negative: bool) -> str:
        """应用负数样式"""
        if not is_negative:
            return formatted

        if self.config.negative_style == "parentheses":
            return f"({formatted.lstrip('-')})"
        elif self.config.negative_style == "red":
            return f"<span style='color: red;'>{formatted}</span>"
        else:
            return formatted


# ================================
# 数值格式化器
# ================================

class NumberFormatter(BaseFormatter):
    """数值格式化器"""

    def format(
        self,
        value: NumberType,
        decimal_places: Optional[int] = None,
        show_separator: Optional[bool] = None,
        compact: Optional[bool] = None,
        percentage: bool = False,
        **kwargs
    ) -> str:
        """
        格式化数值

        Args:
            value: 要格式化的数值
            decimal_places: 小数位数
            show_separator: 是否显示千分位分隔符
            compact: 是否使用紧凑格式（K, M, B）
            percentage: 是否格式化为百分比

        Returns:
            格式化后的字符串
        """
        # 处理空值
        null_result = self._handle_null_value(value)
        if null_result is not None:
            return null_result

        try:
            # 转换为Decimal确保精度
            if isinstance(value, str):
                decimal_value = Decimal(value)
            else:
                decimal_value = Decimal(str(value))

            # 处理零值
            if decimal_value == 0 and self.config.zero_display:
                return self.config.zero_display

            # 百分比处理
            if percentage:
                decimal_value *= 100

            # 确定小数位数
            places = decimal_places if decimal_places is not None else self.config.decimal_places

            # 紧凑格式处理
            if (compact or self.config.compact_large_numbers) and abs(decimal_value) >= 1000:
                return self._format_compact_number(decimal_value, places, percentage)

            # 科学计数法处理
            if abs(decimal_value) >= self.config.scientific_notation_threshold:
                return self._format_scientific_notation(decimal_value, places)

            # 标准格式化
            quantize_exp = Decimal('0.' + '0' * places) if places > 0 else Decimal('1')
            rounded_value = decimal_value.quantize(quantize_exp, rounding=self.config.rounding_mode)

            # 格式化字符串
            if show_separator or (show_separator is None and self.config.use_separators):
                if BABEL_AVAILABLE:
                    locale_obj = Locale(self.config.locale)
                    formatted = format_decimal(float(rounded_value), locale=locale_obj)
                else:
                    formatted = f"{rounded_value:,.{places}f}"
            else:
                formatted = f"{rounded_value:.{places}f}"

            # 添加百分号
            if percentage:
                formatted += "%"

            # 应用负数样式
            is_negative = decimal_value < 0
            formatted = self._apply_negative_style(formatted, is_negative)

            return formatted

        except (ValueError, decimal.InvalidOperation) as e:
            self.logger.warning(f"数值格式化失败: {value}, 错误: {e}")
            return str(value)

    def _format_compact_number(self, value: Decimal, places: int, percentage: bool = False) -> str:
        """格式化紧凑数字（K, M, B, T）"""
        abs_value = abs(value)
        sign = "-" if value < 0 else ""

        if abs_value >= Decimal('1e12'):  # 万亿
            compact_value = abs_value / Decimal('1e12')
            suffix = "T"
        elif abs_value >= Decimal('1e9'):  # 十亿
            compact_value = abs_value / Decimal('1e9')
            suffix = "B"
        elif abs_value >= Decimal('1e6'):  # 百万
            compact_value = abs_value / Decimal('1e6')
            suffix = "M"
        elif abs_value >= Decimal('1e3'):  # 千
            compact_value = abs_value / Decimal('1e3')
            suffix = "K"
        else:
            compact_value = abs_value
            suffix = ""

        # 动态调整小数位数
        if compact_value >= 100:
            decimal_places = max(0, places - 2)
        elif compact_value >= 10:
            decimal_places = max(0, places - 1)
        else:
            decimal_places = places

        quantize_exp = Decimal('0.' + '0' * decimal_places) if decimal_places > 0 else Decimal('1')
        rounded_compact = compact_value.quantize(quantize_exp, rounding=self.config.rounding_mode)

        formatted = f"{sign}{rounded_compact}{suffix}"
        if percentage:
            formatted += "%"

        return formatted

    def _format_scientific_notation(self, value: Decimal, places: int) -> str:
        """格式化科学计数法"""
        float_value = float(value)
        formatted = f"{float_value:.{places}e}"
        return formatted

    def format_range(self, min_val: NumberType, max_val: NumberType, separator: str = " - ") -> str:
        """格式化数值范围"""
        min_formatted = self.format(min_val)
        max_formatted = self.format(max_val)
        return f"{min_formatted}{separator}{max_formatted}"

    def format_with_change(
        self,
        current: NumberType,
        previous: NumberType,
        show_percentage: bool = True,
        show_direction: bool = True
    ) -> str:
        """格式化带变化的数值"""
        current_formatted = self.format(current)

        if previous is None or previous == 0:
            return current_formatted

        change = Decimal(str(current)) - Decimal(str(previous))
        change_percentage = (change / Decimal(str(previous))) * 100

        # 方向指示器
        if show_direction:
            if change > 0:
                direction = "↗"
                style_class = "positive"
            elif change < 0:
                direction = "↘"
                style_class = "negative"
            else:
                direction = "→"
                style_class = "neutral"
        else:
            direction = ""
            style_class = ""

        # 变化值
        change_formatted = self.format(abs(change))

        if show_percentage:
            percentage_formatted = self.format(abs(change_percentage), percentage=True)
            change_info = f"{direction}{change_formatted} ({percentage_formatted})"
        else:
            change_info = f"{direction}{change_formatted}"

        if style_class:
            change_info = f"<span class='{style_class}'>{change_info}</span>"

        return f"{current_formatted} {change_info}"


# ================================
# 健身数据格式化器
# ================================

class FitnessFormatter(BaseFormatter):
    """健身数据专用格式化器"""

    def __init__(self, config: Optional[FormatConfig] = None):
        super().__init__(config)
        self.number_formatter = NumberFormatter(config)

    def format_weight(
        self,
        weight_kg: NumberType,
        target_unit: Optional[str] = None,
        show_unit: bool = True,
        precision: int = 2
    ) -> str:
        """
        格式化体重

        Args:
            weight_kg: 体重（公斤）
            target_unit: 目标单位 ("kg", "lb", "st")
            show_unit: 是否显示单位
            precision: 小数精度

        Returns:
            格式化的体重字符串
        """
        null_result = self._handle_null_value(weight_kg)
        if null_result is not None:
            return null_result

        weight_decimal = Decimal(str(weight_kg))

        # 确定目标单位
        if target_unit is None:
            target_unit = "kg" if self.config.unit_system == UnitSystem.METRIC else "lb"

        # 单位转换
        if target_unit == "lb":
            converted_weight = weight_decimal * Decimal('2.20462')
            unit_symbol = "磅" if self.config.locale.startswith("zh") else "lb"
        elif target_unit == "st":  # 英石
            converted_weight = weight_decimal * Decimal('0.157473')
            unit_symbol = "st"
        else:  # kg
            converted_weight = weight_decimal
            unit_symbol = "公斤" if self.config.locale.startswith("zh") else "kg"

        # 格式化数值
        formatted_number = self.number_formatter.format(converted_weight, decimal_places=precision)

        if show_unit and self.config.show_units:
            return f"{formatted_number}{unit_symbol}"
        return formatted_number

    def format_height(
        self,
        height_cm: NumberType,
        target_unit: Optional[str] = None,
        show_unit: bool = True
    ) -> str:
        """
        格式化身高

        Args:
            height_cm: 身高（厘米）
            target_unit: 目标单位 ("cm", "ft", "in")
            show_unit: 是否显示单位

        Returns:
            格式化的身高字符串
        """
        null_result = self._handle_null_value(height_cm)
        if null_result is not None:
            return null_result

        height_decimal = Decimal(str(height_cm))

        # 确定目标单位
        if target_unit is None:
            target_unit = "cm" if self.config.unit_system == UnitSystem.METRIC else "ft"

        if target_unit == "ft":
            # 转换为英尺和英寸
            total_inches = height_decimal / Decimal('2.54')
            feet = int(total_inches // 12)
            inches = total_inches % 12

            inches_rounded = inches.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)

            if show_unit and self.config.show_units:
                return f"{feet}'{inches_rounded}\""
            else:
                return f"{feet}.{int(inches_rounded * 10):02d}"

        elif target_unit == "in":
            # 转换为英寸
            inches = height_decimal / Decimal('2.54')
            formatted_number = self.number_formatter.format(inches, decimal_places=1)
            unit_symbol = "in" if not self.config.locale.startswith("zh") else "英寸"

        else:  # cm
            formatted_number = self.number_formatter.format(height_decimal, decimal_places=1)
            unit_symbol = "厘米" if self.config.locale.startswith("zh") else "cm"

        if show_unit and self.config.show_units:
            return f"{formatted_number}{unit_symbol}"
        return formatted_number

    def format_bmi(self, bmi: NumberType, include_category: bool = True) -> str:
        """格式化BMI"""
        null_result = self._handle_null_value(bmi)
        if null_result is not None:
            return null_result

        bmi_decimal = Decimal(str(bmi))
        formatted_bmi = self.number_formatter.format(bmi_decimal, decimal_places=1)

        if include_category:
            category = self._get_bmi_category(float(bmi_decimal))
            return f"{formatted_bmi} ({category})"

        return formatted_bmi

    def _get_bmi_category(self, bmi: float) -> str:
        """获取BMI分类"""
        if self.config.locale.startswith("zh"):
            if bmi < 18.5:
                return "体重不足"
            elif bmi < 25:
                return "正常"
            elif bmi < 30:
                return "超重"
            else:
                return "肥胖"
        else:
            if bmi < 18.5:
                return "Underweight"
            elif bmi < 25:
                return "Normal"
            elif bmi < 30:
                return "Overweight"
            else:
                return "Obese"

    def format_body_fat_percentage(
        self,
        body_fat: NumberType,
        gender: Optional[str] = None,
        include_category: bool = True
    ) -> str:
        """格式化体脂率"""
        null_result = self._handle_null_value(body_fat)
        if null_result is not None:
            return null_result

        body_fat_decimal = Decimal(str(body_fat))
        formatted_bf = self.number_formatter.format(body_fat_decimal, percentage=True, decimal_places=1)

        if include_category and gender:
            category = self._get_body_fat_category(float(body_fat_decimal), gender)
            return f"{formatted_bf} ({category})"

        return formatted_bf

    def _get_body_fat_category(self, body_fat: float, gender: str) -> str:
        """获取体脂率分类"""
        is_chinese = self.config.locale.startswith("zh")

        if gender.lower() == "male":
            if body_fat < 6:
                return "极低" if is_chinese else "Essential"
            elif body_fat < 14:
                return "运动员" if is_chinese else "Athletic"
            elif body_fat < 18:
                return "健美" if is_chinese else "Fitness"
            elif body_fat < 25:
                return "一般" if is_chinese else "Average"
            else:
                return "肥胖" if is_chinese else "Obese"
        else:  # female
            if body_fat < 16:
                return "极低" if is_chinese else "Essential"
            elif body_fat < 20:
                return "运动员" if is_chinese else "Athletic"
            elif body_fat < 25:
                return "健美" if is_chinese else "Fitness"
            elif body_fat < 32:
                return "一般" if is_chinese else "Average"
            else:
                return "肥胖" if is_chinese else "Obese"

    def format_heart_rate(
        self,
        heart_rate: NumberType,
        context: Optional[str] = None,
        show_zone: bool = False,
        max_hr: Optional[NumberType] = None
    ) -> str:
        """
        格式化心率

        Args:
            heart_rate: 心率值
            context: 上下文 ("resting", "max", "target")
            show_zone: 是否显示心率区间
            max_hr: 最大心率（计算区间用）

        Returns:
            格式化的心率字符串
        """
        null_result = self._handle_null_value(heart_rate)
        if null_result is not None:
            return null_result

        hr_decimal = Decimal(str(heart_rate))
        formatted_hr = self.number_formatter.format(hr_decimal, decimal_places=0)

        unit = "bpm"
        if self.config.show_units:
            formatted_hr += f" {unit}"

        # 添加上下文信息
        if context:
            context_map = {
                "resting": "静息" if self.config.locale.startswith("zh") else "Resting",
                "max": "最大" if self.config.locale.startswith("zh") else "Max",
                "target": "目标" if self.config.locale.startswith("zh") else "Target"
            }
            context_label = context_map.get(context, context)
            formatted_hr = f"{context_label}: {formatted_hr}"

        # 添加心率区间信息
        if show_zone and max_hr:
            zone = self._get_heart_rate_zone(float(hr_decimal), float(max_hr))
            formatted_hr += f" ({zone})"

        return formatted_hr

    def _get_heart_rate_zone(self, heart_rate: float, max_hr: float) -> str:
        """获取心率区间"""
        percentage = (heart_rate / max_hr) * 100
        is_chinese = self.config.locale.startswith("zh")

        if percentage < 60:
            return "恢复区" if is_chinese else "Recovery"
        elif percentage < 70:
            return "有氧基础" if is_chinese else "Aerobic Base"
        elif percentage < 80:
            return "有氧区" if is_chinese else "Aerobic"
        elif percentage < 90:
            return "无氧阈值" if is_chinese else "Threshold"
        else:
            return "无氧区" if is_chinese else "Anaerobic"


# ================================
# 营养数据格式化器
# ================================

class NutritionFormatter(BaseFormatter):
    """营养数据专用格式化器"""

    def __init__(self, config: Optional[FormatConfig] = None):
        super().__init__(config)
        self.number_formatter = NumberFormatter(config)

    def format_calories(
        self,
        calories: NumberType,
        context: Optional[str] = None,
        show_unit: bool = True,
        precision: int = 0
    ) -> str:
        """
        格式化热量

        Args:
            calories: 热量值
            context: 上下文 ("intake", "burned", "net", "goal")
            show_unit: 是否显示单位
            precision: 小数精度

        Returns:
            格式化的热量字符串
        """
        null_result = self._handle_null_value(calories)
        if null_result is not None:
            return null_result

        cal_decimal = Decimal(str(calories))
        formatted_cal = self.number_formatter.format(cal_decimal, decimal_places=precision)

        # 单位处理
        if show_unit and self.config.show_units:
            unit = "千卡" if self.config.locale.startswith("zh") else "kcal"
            formatted_cal += f" {unit}"

        # 上下文前缀
        if context:
            context_map = {
                "intake": "摄入" if self.config.locale.startswith("zh") else "Intake",
                "burned": "消耗" if self.config.locale.startswith("zh") else "Burned",
                "net": "净值" if self.config.locale.startswith("zh") else "Net",
                "goal": "目标" if self.config.locale.startswith("zh") else "Goal"
            }
            context_label = context_map.get(context, context)
            formatted_cal = f"{context_label}: {formatted_cal}"

        return formatted_cal

    def format_macronutrient(
        self,
        grams: NumberType,
        macro_type: str,
        show_calories: bool = False,
        show_percentage: bool = False,
        total_calories: Optional[NumberType] = None
    ) -> str:
        """
        格式化宏量营养素

        Args:
            grams: 克数
            macro_type: 营养素类型 ("protein", "carbs", "fat")
            show_calories: 是否显示热量
            show_percentage: 是否显示百分比
            total_calories: 总热量（计算百分比用）

        Returns:
            格式化的营养素字符串
        """
        null_result = self._handle_null_value(grams)
        if null_result is not None:
            return null_result

        grams_decimal = Decimal(str(grams))
        formatted_grams = self.number_formatter.format(grams_decimal, decimal_places=1)

        # 单位
        unit = "g"
        result = f"{formatted_grams}{unit}"

        # 热量计算
        calories_per_gram = {
            "protein": 4,
            "carbs": 4,
            "fat": 9,
            "alcohol": 7
        }

        if show_calories or show_percentage:
            cal_per_g = calories_per_gram.get(macro_type, 4)
            macro_calories = grams_decimal * cal_per_g

            if show_calories:
                cal_formatted = self.number_formatter.format(macro_calories, decimal_places=0)
                result += f" ({cal_formatted}千卡)" if self.config.locale.startswith("zh") else f" ({cal_formatted}kcal)"

            if show_percentage and total_calories:
                percentage = (macro_calories / Decimal(str(total_calories))) * 100
                pct_formatted = self.number_formatter.format(percentage, decimal_places=1)
                result += f" ({pct_formatted}%)"

        return result

    def format_nutrition_summary(
        self,
        protein_g: NumberType,
        carbs_g: NumberType,
        fat_g: NumberType,
        style: Literal["compact", "detailed", "percentage"] = "compact"
    ) -> str:
        """
        格式化营养摘要

        Args:
            protein_g: 蛋白质克数
            carbs_g: 碳水化合物克数
            fat_g: 脂肪克数
            style: 显示样式

        Returns:
            格式化的营养摘要
        """
        # 计算总热量
        total_calories = (
            Decimal(str(protein_g)) * 4 +
            Decimal(str(carbs_g)) * 4 +
            Decimal(str(fat_g)) * 9
        )

        if style == "compact":
            # 紧凑格式：P/C/F
            p = self.number_formatter.format(protein_g, decimal_places=0)
            c = self.number_formatter.format(carbs_g, decimal_places=0)
            f = self.number_formatter.format(fat_g, decimal_places=0)
            return f"{p}/{c}/{f}g"

        elif style == "percentage":
            # 百分比格式
            p_pct = (Decimal(str(protein_g)) * 4 / total_calories * 100)
            c_pct = (Decimal(str(carbs_g)) * 4 / total_calories * 100)
            f_pct = (Decimal(str(fat_g)) * 9 / total_calories * 100)

            p_str = self.number_formatter.format(p_pct, decimal_places=0)
            c_str = self.number_formatter.format(c_pct, decimal_places=0)
            f_str = self.number_formatter.format(f_pct, decimal_places=0)

            return f"蛋白质{p_str}% 碳水{c_str}% 脂肪{f_str}%" if self.config.locale.startswith("zh") else f"P{p_str}% C{c_str}% F{f_str}%"

        else:  # detailed
            # 详细格式
            protein_line = self.format_macronutrient(protein_g, "protein", show_calories=True, show_percentage=True, total_calories=total_calories)
            carbs_line = self.format_macronutrient(carbs_g, "carbs", show_calories=True, show_percentage=True, total_calories=total_calories)
            fat_line = self.format_macronutrient(fat_g, "fat", show_calories=True, show_percentage=True, total_calories=total_calories)

            if self.config.locale.startswith("zh"):
                return f"蛋白质: {protein_line}\n碳水: {carbs_line}\n脂肪: {fat_line}"
            else:
                return f"Protein: {protein_line}\nCarbs: {carbs_line}\nFat: {fat_line}"

    def format_water_intake(
        self,
        milliliters: NumberType,
        target_unit: Optional[str] = None,
        show_progress: bool = False,
        daily_goal: Optional[NumberType] = None
    ) -> str:
        """格式化水分摄入"""
        null_result = self._handle_null_value(milliliters)
        if null_result is not None:
            return null_result

        ml_decimal = Decimal(str(milliliters))

        # 单位转换
        if target_unit == "L" or (target_unit is None and ml_decimal >= 1000):
            value = ml_decimal / 1000
            unit = "L" if not self.config.locale.startswith("zh") else "升"
            precision = 2
        elif target_unit == "cups":
            value = ml_decimal / Decimal('236.588')  # 1杯 ≈ 236.588ml
            unit = "cups" if not self.config.locale.startswith("zh") else "杯"
            precision = 1
        elif target_unit == "fl_oz":
            value = ml_decimal / Decimal('29.5735')  # 1液盎司 ≈ 29.5735ml
            unit = "fl oz" if not self.config.locale.startswith("zh") else "液盎司"
            precision = 1
        else:
            value = ml_decimal
            unit = "ml" if not self.config.locale.startswith("zh") else "毫升"
            precision = 0

        formatted_value = self.number_formatter.format(value, decimal_places=precision)
        result = f"{formatted_value}{unit}"

        # 进度显示
        if show_progress and daily_goal:
            goal_decimal = Decimal(str(daily_goal))
            progress_pct = (ml_decimal / goal_decimal) * 100
            progress_formatted = self.number_formatter.format(progress_pct, decimal_places=0)
            result += f" ({progress_formatted}%)"

        return result


# ================================
# 运动数据格式化器
# ================================

class ExerciseFormatter(BaseFormatter):
    """运动数据专用格式化器"""

    def __init__(self, config: Optional[FormatConfig] = None):
        super().__init__(config)
        self.number_formatter = NumberFormatter(config)

    def format_duration(
        self,
        minutes: NumberType,
        style: Literal["compact", "full", "digital"] = "compact",
        show_seconds: bool = False
    ) -> str:
        """
        格式化运动时长

        Args:
            minutes: 分钟数（可以是小数）
            style: 显示样式
            show_seconds: 是否显示秒数

        Returns:
            格式化的时长字符串
        """
        null_result = self._handle_null_value(minutes)
        if null_result is not None:
            return null_result

        total_minutes = Decimal(str(minutes))
        hours = int(total_minutes // 60)
        remaining_minutes = int(total_minutes % 60)
        seconds = int((total_minutes % 1) * 60) if show_seconds else 0

        is_chinese = self.config.locale.startswith("zh")

        if style == "digital":
            if hours > 0:
                if show_seconds:
                    return f"{hours:02d}:{remaining_minutes:02d}:{seconds:02d}"
                else:
                    return f"{hours:02d}:{remaining_minutes:02d}"
            else:
                if show_seconds:
                    return f"{remaining_minutes:02d}:{seconds:02d}"
                else:
                    return f"{remaining_minutes}分钟" if is_chinese else f"{remaining_minutes}min"

        elif style == "full":
            parts = []
            if hours > 0:
                hour_unit = "小时" if is_chinese else ("hour" if hours == 1 else "hours")
                parts.append(f"{hours}{hour_unit}")
            if remaining_minutes > 0:
                minute_unit = "分钟" if is_chinese else ("minute" if remaining_minutes == 1 else "minutes")
                parts.append(f"{remaining_minutes}{minute_unit}")
            if show_seconds and seconds > 0:
                second_unit = "秒" if is_chinese else ("second" if seconds == 1 else "seconds")
                parts.append(f"{seconds}{second_unit}")

            return " ".join(parts) if parts else ("0分钟" if is_chinese else "0 minutes")

        else:  # compact
            if hours > 0:
                return f"{hours}h {remaining_minutes}m" if not is_chinese else f"{hours}小时{remaining_minutes}分"
            else:
                return f"{remaining_minutes}m" if not is_chinese else f"{remaining_minutes}分钟"

    def format_intensity(
        self,
        intensity: Union[NumberType, str],
        intensity_type: Literal["mets", "hr_percentage", "rpe", "level"] = "mets",
        context: Optional[str] = None
    ) -> str:
        """
        格式化运动强度

        Args:
            intensity: 强度值
            intensity_type: 强度类型
            context: 上下文信息

        Returns:
            格式化的强度字符串
        """
        null_result = self._handle_null_value(intensity)
        if null_result is not None:
            return null_result

        is_chinese = self.config.locale.startswith("zh")

        if intensity_type == "mets":
            # METs值
            mets_value = Decimal(str(intensity))
            formatted_mets = self.number_formatter.format(mets_value, decimal_places=1)
            result = f"{formatted_mets} METs"

            # 添加强度描述
            if float(mets_value) < 3:
                desc = "轻度" if is_chinese else "Light"
            elif float(mets_value) < 6:
                desc = "中度" if is_chinese else "Moderate"
            elif float(mets_value) < 9:
                desc = "高强度" if is_chinese else "Vigorous"
            else:
                desc = "极高强度" if is_chinese else "Very Vigorous"

            result += f" ({desc})"

        elif intensity_type == "hr_percentage":
            # 心率百分比
            hr_pct = Decimal(str(intensity))
            formatted_pct = self.number_formatter.format(hr_pct, decimal_places=0)
            result = f"{formatted_pct}% HRmax"

        elif intensity_type == "rpe":
            # RPE量表 (1-10)
            rpe_value = int(float(intensity))
            rpe_descriptions = {
                1: ("很轻松", "Very Easy"),
                2: ("轻松", "Easy"),
                3: ("轻度", "Light"),
                4: ("适中-", "Moderate-"),
                5: ("适中", "Moderate"),
                6: ("适中+", "Moderate+"),
                7: ("费力", "Hard"),
                8: ("很费力", "Very Hard"),
                9: ("极费力", "Very Very Hard"),
                10: ("最大努力", "Maximum")
            }

            desc = rpe_descriptions.get(rpe_value, ("未知", "Unknown"))
            description = desc[0] if is_chinese else desc[1]
            result = f"RPE {rpe_value} ({description})"

        elif intensity_type == "level":
            # 等级描述
            if isinstance(intensity, str):
                level_translations = {
                    "low": ("低强度", "Low"),
                    "moderate": ("中等强度", "Moderate"),
                    "high": ("高强度", "High"),
                    "maximum": ("最大强度", "Maximum")
                }
                trans = level_translations.get(intensity.lower(), (intensity, intensity))
                result = trans[0] if is_chinese else trans[1]
            else:
                result = str(intensity)

        # 添加上下文
        if context:
            result = f"{context}: {result}"

        return result

    def format_distance(
        self,
        meters: NumberType,
        target_unit: Optional[str] = None,
        precision: int = 2
    ) -> str:
        """格式化运动距离"""
        null_result = self._handle_null_value(meters)
        if null_result is not None:
            return null_result

        meters_decimal = Decimal(str(meters))

        # 确定目标单位
        if target_unit is None:
            if self.config.unit_system == UnitSystem.METRIC:
                target_unit = "km" if meters_decimal >= 1000 else "m"
            else:
                target_unit = "miles"

        # 单位转换和格式化
        if target_unit == "km":
            value = meters_decimal / 1000
            unit = "km" if not self.config.locale.startswith("zh") else "公里"
        elif target_unit == "miles":
            value = meters_decimal / Decimal('1609.344')
            unit = "miles" if not self.config.locale.startswith("zh") else "英里"
        elif target_unit == "ft":
            value = meters_decimal * Decimal('3.28084')
            unit = "ft" if not self.config.locale.startswith("zh") else "英尺"
        else:  # meters
            value = meters_decimal
            unit = "m" if not self.config.locale.startswith("zh") else "米"

        formatted_value = self.number_formatter.format(value, decimal_places=precision)
        return f"{formatted_value}{unit}"

    def format_pace(
        self,
        minutes_per_km: NumberType,
        target_unit: Literal["km", "mile"] = "km",
        style: Literal["digital", "decimal"] = "digital"
    ) -> str:
        """
        格式化配速

        Args:
            minutes_per_km: 每公里分钟数
            target_unit: 目标单位
            style: 显示样式

        Returns:
            格式化的配速字符串
        """
        null_result = self._handle_null_value(minutes_per_km)
        if null_result is not None:
            return null_result

        pace_decimal = Decimal(str(minutes_per_km))

        # 单位转换
        if target_unit == "mile":
            pace_decimal *= Decimal('1.609344')  # 转换为每英里分钟数
            unit = "/mile" if not self.config.locale.startswith("zh") else "/英里"
        else:
            unit = "/km" if not self.config.locale.startswith("zh") else "/公里"

        if style == "digital":
            # 数字格式 (mm:ss)
            total_minutes = pace_decimal
            minutes = int(total_minutes)
            seconds = int((total_minutes % 1) * 60)
            return f"{minutes:02d}:{seconds:02d}{unit}"
        else:
            # 小数格式
            formatted_pace = self.number_formatter.format(pace_decimal, decimal_places=2)
            return f"{formatted_pace}分钟{unit}" if self.config.locale.startswith("zh") else f"{formatted_pace}min{unit}"

    def format_power(
        self,
        watts: NumberType,
        context: Optional[str] = None,
        show_relative: bool = False,
        body_weight_kg: Optional[NumberType] = None
    ) -> str:
        """格式化功率输出"""
        null_result = self._handle_null_value(watts)
        if null_result is not None:
            return null_result

        watts_decimal = Decimal(str(watts))
        formatted_watts = self.number_formatter.format(watts_decimal, decimal_places=0)

        result = f"{formatted_watts}W"

        # 相对功率 (W/kg)
        if show_relative and body_weight_kg:
            relative_power = watts_decimal / Decimal(str(body_weight_kg))
            relative_formatted = self.number_formatter.format(relative_power, decimal_places=1)
            result += f" ({relative_formatted}W/kg)"

        # 上下文前缀
        if context:
            context_map = {
                "avg": "平均" if self.config.locale.startswith("zh") else "Avg",
                "max": "最大" if self.config.locale.startswith("zh") else "Max",
                "normalized": "标准化" if self.config.locale.startswith("zh") else "NP"
            }
            context_label = context_map.get(context, context)
            result = f"{context_label}: {result}"

        return result


# ================================
# 日期时间格式化器
# ================================

class DateTimeFormatter(BaseFormatter):
    """日期时间专用格式化器"""

    def format_date(
        self,
        date_value: DateTimeType,
        format_style: Literal["short", "medium", "long", "full", "relative"] = "medium",
        include_weekday: bool = False
    ) -> str:
        """
        格式化日期

        Args:
            date_value: 日期值
            format_style: 格式样式
            include_weekday: 是否包含星期

        Returns:
            格式化的日期字符串
        """
        null_result = self._handle_null_value(date_value)
        if null_result is not None:
            return null_result

        # 转换为datetime对象
        if isinstance(date_value, str):
            try:
                dt = datetime.fromisoformat(date_value.replace('Z', '+00:00'))
            except ValueError:
                return str(date_value)
        elif isinstance(date_value, date) and not isinstance(date_value, datetime):
            dt = datetime.combine(date_value, datetime.min.time())
        else:
            dt = date_value

        # 相对时间格式
        if format_style == "relative":
            return self._format_relative_date(dt)

        # 标准格式
        is_chinese = self.config.locale.startswith("zh")

        if format_style == "short":
            if is_chinese:
                formatted = dt.strftime("%m/%d")
                if include_weekday:
                    weekday = self._get_weekday_chinese(dt.weekday())
                    formatted = f"{weekday} {formatted}"
            else:
                formatted = dt.strftime("%m/%d")
                if include_weekday:
                    formatted = dt.strftime("%a %m/%d")

        elif format_style == "medium":
            if is_chinese:
                formatted = dt.strftime("%Y年%m月%d日")
                if include_weekday:
                    weekday = self._get_weekday_chinese(dt.weekday())
                    formatted = f"{formatted} {weekday}"
            else:
                formatted = dt.strftime("%b %d, %Y")
                if include_weekday:
                    formatted = dt.strftime("%a, %b %d, %Y")

        elif format_style == "long":
            if is_chinese:
                formatted = dt.strftime("%Y年%m月%d日")
                if include_weekday:
                    weekday = self._get_weekday_chinese(dt.weekday())
                    formatted = f"{formatted} 星期{weekday}"
            else:
                formatted = dt.strftime("%B %d, %Y")
                if include_weekday:
                    formatted = dt.strftime("%A, %B %d, %Y")

        else:  # full
            if is_chinese:
                weekday = self._get_weekday_chinese(dt.weekday())
                formatted = dt.strftime(f"%Y年%m月%d日 星期{weekday}")
            else:
                formatted = dt.strftime("%A, %B %d, %Y")

        return formatted

    def _format_relative_date(self, dt: datetime) -> str:
        """格式化相对日期"""
        now = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
        delta = now.date() - dt.date()
        days_diff = delta.days

        is_chinese = self.config.locale.startswith("zh")

        if days_diff == 0:
            return "今天" if is_chinese else "Today"
        elif days_diff == 1:
            return "昨天" if is_chinese else "Yesterday"
        elif days_diff == -1:
            return "明天" if is_chinese else "Tomorrow"
        elif days_diff == 2:
            return "前天" if is_chinese else "2 days ago"
        elif days_diff == -2:
            return "后天" if is_chinese else "In 2 days"
        elif 0 < days_diff <= 7:
            return f"{days_diff}天前" if is_chinese else f"{days_diff} days ago"
        elif -7 <= days_diff < 0:
            return f"{abs(days_diff)}天后" if is_chinese else f"In {abs(days_diff)} days"
        else:
            # 超过一周，显示具体日期
            return self.format_date(dt, "short")

    def _get_weekday_chinese(self, weekday: int) -> str:
        """获取中文星期"""
        weekdays = ["一", "二", "三", "四", "五", "六", "日"]
        return weekdays[weekday]

    def format_time(
        self,
        time_value: Union[datetime, str],
        format_24h: Optional[bool] = None,
        show_seconds: bool = False,
        show_timezone: bool = False
    ) -> str:
        """格式化时间"""
        null_result = self._handle_null_value(time_value)
        if null_result is not None:
            return null_result

        # 转换为datetime对象
        if isinstance(time_value, str):
            try:
                dt = datetime.fromisoformat(time_value.replace('Z', '+00:00'))
            except ValueError:
                return str(time_value)
        else:
            dt = time_value

        # 确定时间格式
        if format_24h is None:
            format_24h = self.config.time_format == "24h"

        if format_24h:
            if show_seconds:
                time_str = dt.strftime("%H:%M:%S")
            else:
                time_str = dt.strftime("%H:%M")
        else:
            if show_seconds:
                time_str = dt.strftime("%I:%M:%S %p")
            else:
                time_str = dt.strftime("%I:%M %p")

        # 时区信息
        if show_timezone and dt.tzinfo:
            time_str += f" {dt.strftime('%Z')}"

        return time_str

    def format_datetime(
        self,
        datetime_value: DateTimeType,
        style: Literal["compact", "standard", "verbose"] = "standard",
        relative_threshold_hours: int = 24
    ) -> str:
        """格式化日期时间组合"""
        null_result = self._handle_null_value(datetime_value)
        if null_result is not None:
            return null_result

        # 转换为datetime对象
        if isinstance(datetime_value, str):
            try:
                dt = datetime.fromisoformat(datetime_value.replace('Z', '+00:00'))
            except ValueError:
                return str(datetime_value)
        elif isinstance(datetime_value, date) and not isinstance(datetime_value, datetime):
            dt = datetime.combine(datetime_value, datetime.min.time())
        else:
            dt = datetime_value

        # 检查是否使用相对时间
        now = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
        hours_diff = abs((now - dt).total_seconds() / 3600)

        if hours_diff <= relative_threshold_hours:
            # 使用相对时间 + 具体时间
            relative_date = self._format_relative_date(dt)
            time_str = self.format_time(dt, show_seconds=False)
            return f"{relative_date} {time_str}"

        # 标准格式
        if style == "compact":
            date_str = self.format_date(dt, "short")
            time_str = self.format_time(dt, show_seconds=False)
        elif style == "verbose":
            date_str = self.format_date(dt, "long", include_weekday=True)
            time_str = self.format_time(dt, show_seconds=True)
        else:  # standard
            date_str = self.format_date(dt, "medium")
            time_str = self.format_time(dt, show_seconds=False)

        return f"{date_str} {time_str}"

    def format_duration_between(
        self,
        start_time: DateTimeType,
        end_time: DateTimeType,
        precision: Literal["days", "hours", "minutes", "seconds"] = "minutes"
    ) -> str:
        """格式化时间间隔"""
        # 转换为datetime对象
        if isinstance(start_time, str):
            start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
        elif isinstance(start_time, date):
            start_dt = datetime.combine(start_time, datetime.min.time())
        else:
            start_dt = start_time

        if isinstance(end_time, str):
            end_dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
        elif isinstance(end_time, date):
            end_dt = datetime.combine(end_time, datetime.min.time())
        else:
            end_dt = end_time

        # 计算时间差
        delta = end_dt - start_dt
        total_seconds = abs(delta.total_seconds())

        is_chinese = self.config.locale.startswith("zh")

        if precision == "days":
            days = total_seconds // (24 * 3600)
            return f"{int(days)}天" if is_chinese else f"{int(days)} days"

        elif precision == "hours":
            hours = total_seconds // 3600
            return f"{int(hours)}小时" if is_chinese else f"{int(hours)} hours"

        elif precision == "minutes":
            minutes = total_seconds // 60
            return f"{int(minutes)}分钟" if is_chinese else f"{int(minutes)} minutes"

        else:  # seconds
            return f"{int(total_seconds)}秒" if is_chinese else f"{int(total_seconds)} seconds"


# ================================
# 统一格式化器管理类
# ================================

class UnifiedFormatter:
    """统一格式化器管理类"""

    def __init__(self, config: Optional[FormatConfig] = None):
        self.config = config or FormatConfig()

        # 初始化各个专用格式化器
        self.number = NumberFormatter(self.config)
        self.fitness = FitnessFormatter(self.config)
        self.nutrition = NutritionFormatter(self.config)
        self.exercise = ExerciseFormatter(self.config)
        self.datetime = DateTimeFormatter(self.config)

    def update_config(self, **kwargs):
        """更新配置"""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)

        # 重新初始化格式化器
        self.__init__(self.config)

    def format_auto(self, value: Any, data_type: str, **kwargs) -> str:
        """
        自动格式化 - 根据数据类型自动选择合适的格式化器

        Args:
            value: 要格式化的值
            data_type: 数据类型
            **kwargs: 额外参数

        Returns:
            格式化后的字符串
        """
        try:
            if data_type in ["weight", "体重"]:
                return self.fitness.format_weight(value, **kwargs)
            elif data_type in ["height", "身高"]:
                return self.fitness.format_height(value, **kwargs)
            elif data_type in ["bmi", "BMI"]:
                return self.fitness.format_bmi(value, **kwargs)
            elif data_type in ["body_fat", "体脂率"]:
                return self.fitness.format_body_fat_percentage(value, **kwargs)
            elif data_type in ["heart_rate", "心率"]:
                return self.fitness.format_heart_rate(value, **kwargs)
            elif data_type in ["calories", "热量"]:
                return self.nutrition.format_calories(value, **kwargs)
            elif data_type in ["duration", "时长"]:
                return self.exercise.format_duration(value, **kwargs)
            elif data_type in ["distance", "距离"]:
                return self.exercise.format_distance(value, **kwargs)
            elif data_type in ["date", "日期"]:
                return self.datetime.format_date(value, **kwargs)
            elif data_type in ["time", "时间"]:
                return self.datetime.format_time(value, **kwargs)
            elif data_type in ["datetime", "日期时间"]:
                return self.datetime.format_datetime(value, **kwargs)
            elif data_type in ["number", "数字", "percentage", "百分比"]:
                return self.number.format(value, **kwargs)
            else:
                # 默认数字格式化
                return self.number.format(value, **kwargs)

        except Exception as e:
            logging.warning(f"自动格式化失败: {data_type}={value}, 错误: {e}")
            return str(value)

    def batch_format(
        self,
        data: Dict[str, Any],
        format_map: Dict[str, Dict[str, Any]]
    ) -> Dict[str, str]:
        """
        批量格式化

        Args:
            data: 要格式化的数据字典
            format_map: 格式化映射 {field_name: {type: str, **kwargs}}

        Returns:
            格式化后的数据字典
        """
        result = {}

        for field_name, value in data.items():
            if field_name in format_map:
                format_config = format_map[field_name]
                data_type = format_config.get('type', 'number')
                kwargs = {k: v for k, v in format_config.items() if k != 'type'}

                result[field_name] = self.format_auto(value, data_type, **kwargs)
            else:
                result[field_name] = str(value)

        return result


# ================================
# 导出和工厂函数
# ================================

def create_formatter(
    locale: str = "zh_CN",
    unit_system: UnitSystem = UnitSystem.METRIC,
    context: DisplayContext = DisplayContext.DASHBOARD
) -> UnifiedFormatter:
    """
    创建格式化器的工厂函数

    Args:
        locale: 语言环境
        unit_system: 单位系统
        context: 显示上下文

    Returns:
        配置好的统一格式化器
    """
    config = FormatConfig(
        locale=locale,
        unit_system=unit_system,
        context=context
    )

    return UnifiedFormatter(config)


def get_mobile_formatter() -> UnifiedFormatter:
    """获取移动端优化的格式化器"""
    config = FormatConfig(
        context=DisplayContext.MOBILE_VIEW,
        precision=FormatPrecision.LOW,
        compact_large_numbers=True,
        show_units=True
    )

    return UnifiedFormatter(config)


def get_export_formatter() -> UnifiedFormatter:
    """获取导出专用的格式化器"""
    config = FormatConfig(
        context=DisplayContext.EXPORT_DATA,
        precision=FormatPrecision.HIGH,
        show_units=False,
        use_separators=False
    )

    return UnifiedFormatter(config)


# 全局默认格式化器实例
default_formatter = create_formatter()

# 导出列表
__all__ = [
    # 配置类
    'FormatConfig',
    'FormatPrecision',
    'DisplayContext',
    'UnitSystem',

    # 格式化器类
    'BaseFormatter',
    'NumberFormatter',
    'FitnessFormatter',
    'NutritionFormatter',
    'ExerciseFormatter',
    'DateTimeFormatter',
    'UnifiedFormatter',

    # 工厂函数
    'create_formatter',
    'get_mobile_formatter',
    'get_export_formatter',

    # 全局实例
    'default_formatter',
]


if __name__ == "__main__":
    # 格式化器测试
    print("=== AI智能减脂监控系统 - 数据格式化工具测试 ===")

    # 创建测试格式化器
    formatter = create_formatter()

    # 测试健身数据格式化
    print("\n健身数据格式化测试:")
    print(f"体重: {formatter.fitness.format_weight(75.67)}")
    print(f"身高: {formatter.fitness.format_height(178.5)}")
    print(f"BMI: {formatter.fitness.format_bmi(23.8)}")
    print(f"体脂率: {formatter.fitness.format_body_fat_percentage(15.2, 'male')}")
    print(f"心率: {formatter.fitness.format_heart_rate(145, 'target', True, 185)}")

    # 测试营养数据格式化
    print("\n营养数据格式化测试:")
    print(f"热量: {formatter.nutrition.format_calories(2150)}")
    print(f"蛋白质: {formatter.nutrition.format_macronutrient(120, 'protein', True, True, 2150)}")
    print(f"营养摘要: {formatter.nutrition.format_nutrition_summary(120, 200, 80, 'percentage')}")

    # 测试运动数据格式化
    print("\n运动数据格式化测试:")
    print(f"时长: {formatter.exercise.format_duration(85.5, 'full', True)}")
    print(f"距离: {formatter.exercise.format_distance(5280)}")
    print(f"配速: {formatter.exercise.format_pace(4.5, 'km', 'digital')}")
    print(f"强度: {formatter.exercise.format_intensity(7.5, 'mets')}")

    # 测试日期时间格式化
    print("\n日期时间格式化测试:")
    now = datetime.now()
    print(f"日期: {formatter.datetime.format_date(now, 'medium', True)}")
    print(f"时间: {formatter.datetime.format_time(now, True, True)}")
    print(f"相对时间: {formatter.datetime.format_date(now - timedelta(days=1), 'relative')}")

    # 测试自动格式化
    print("\n自动格式化测试:")
    test_data = {
        "weight": 75.67,
        "calories": 2150,
        "duration": 85.5,
        "date": now
    }

    format_map = {
        "weight": {"type": "weight", "precision": 2},
        "calories": {"type": "calories"},
        "duration": {"type": "duration", "style": "compact"},
        "date": {"type": "date", "format_style": "medium"}
    }

    formatted_data = formatter.batch_format(test_data, format_map)
    for key, value in formatted_data.items():
        print(f"{key}: {value}")

    print("\n数据格式化工具测试完成！")