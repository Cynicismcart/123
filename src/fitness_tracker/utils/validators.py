"""
AI智能减脂监控系统 - 数据验证工具系统
文件位置: src/fitness_tracker/utils/validators.py

功能特性:
- 完整的健身数据验证器（体重、身高、体脂率等）
- 营养数据验证器（热量、宏量营养素等）
- 运动数据验证器（时长、强度、类型等）
- 用户信息验证器（邮箱、手机号、密码等）
- 文件上传验证器（类型、大小、格式等）
- 日期时间验证器（日期范围、格式等）
- AI模型输入验证器（特征数据等）
- 批量数据验证器（导入数据等）
- 实时验证装饰器
- 验证结果详细报告
- 自定义验证规则引擎
- 多语言错误消息支持
"""

import re
import json
import math
import uuid
import mimetypes
from datetime import datetime, date, timedelta
from typing import (
    Dict, List, Tuple, Any, Optional, Union, Callable,
    Type, TypeVar, Generic, Set, Pattern
)
from dataclasses import dataclass, field
from enum import Enum
from decimal import Decimal, InvalidOperation
from pathlib import Path
import functools
import logging

# 第三方库
try:
    import pandas as pd
    import numpy as np
    from pydantic import BaseModel, validator, Field, ValidationError as PydanticValidationError
    from email_validator import validate_email, EmailNotValidError
    import phonenumbers
    from phonenumbers import NumberParseException
except ImportError as e:
    print(f"Warning: Some validation dependencies not available: {e}")

# 导入项目模块
try:
    from ..core.constants import ValidationRules, BodyMetrics, NutritionConstants
    from ..core.exceptions import ValidationError, InvalidWeightError, InvalidHeightError
    from ..core.utils import DateTimeUtils, StringUtils
except ImportError:
    # 开发时的相对导入
    print("Warning: Using fallback imports for development")


# ================================
# 验证结果类型定义
# ================================

T = TypeVar('T')

class ValidationSeverity(Enum):
    """验证错误严重程度"""
    INFO = "info"           # 信息提示
    WARNING = "warning"     # 警告
    ERROR = "error"         # 错误
    CRITICAL = "critical"   # 严重错误


class ValidationStatus(Enum):
    """验证状态"""
    PASSED = "passed"       # 通过
    FAILED = "failed"       # 失败
    PARTIAL = "partial"     # 部分通过
    SKIPPED = "skipped"     # 跳过


@dataclass
class ValidationMessage:
    """验证消息"""
    field_name: str
    message: str
    severity: ValidationSeverity = ValidationSeverity.ERROR
    code: Optional[str] = None
    suggestion: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


@dataclass
class ValidationResult:
    """验证结果"""
    status: ValidationStatus
    messages: List[ValidationMessage] = field(default_factory=list)
    validated_data: Optional[Any] = None
    original_data: Optional[Any] = None
    metadata: Optional[Dict[str, Any]] = None

    @property
    def is_valid(self) -> bool:
        """是否验证通过"""
        return self.status == ValidationStatus.PASSED

    @property
    def has_errors(self) -> bool:
        """是否有错误"""
        return any(msg.severity in [ValidationSeverity.ERROR, ValidationSeverity.CRITICAL]
                  for msg in self.messages)

    @property
    def has_warnings(self) -> bool:
        """是否有警告"""
        return any(msg.severity == ValidationSeverity.WARNING for msg in self.messages)

    @property
    def error_count(self) -> int:
        """错误数量"""
        return sum(1 for msg in self.messages
                  if msg.severity in [ValidationSeverity.ERROR, ValidationSeverity.CRITICAL])

    @property
    def warning_count(self) -> int:
        """警告数量"""
        return sum(1 for msg in self.messages
                  if msg.severity == ValidationSeverity.WARNING)

    def add_message(self, message: ValidationMessage):
        """添加验证消息"""
        self.messages.append(message)

    def add_error(self, field_name: str, message: str, code: str = None, suggestion: str = None):
        """添加错误消息"""
        self.add_message(ValidationMessage(
            field_name=field_name,
            message=message,
            severity=ValidationSeverity.ERROR,
            code=code,
            suggestion=suggestion
        ))

    def add_warning(self, field_name: str, message: str, code: str = None, suggestion: str = None):
        """添加警告消息"""
        self.add_message(ValidationMessage(
            field_name=field_name,
            message=message,
            severity=ValidationSeverity.WARNING,
            code=code,
            suggestion=suggestion
        ))

    def get_errors(self) -> List[ValidationMessage]:
        """获取所有错误消息"""
        return [msg for msg in self.messages
                if msg.severity in [ValidationSeverity.ERROR, ValidationSeverity.CRITICAL]]

    def get_warnings(self) -> List[ValidationMessage]:
        """获取所有警告消息"""
        return [msg for msg in self.messages
                if msg.severity == ValidationSeverity.WARNING]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'status': self.status.value,
            'is_valid': self.is_valid,
            'error_count': self.error_count,
            'warning_count': self.warning_count,
            'messages': [
                {
                    'field_name': msg.field_name,
                    'message': msg.message,
                    'severity': msg.severity.value,
                    'code': msg.code,
                    'suggestion': msg.suggestion,
                    'context': msg.context
                }
                for msg in self.messages
            ],
            'validated_data': self.validated_data,
            'metadata': self.metadata
        }


# ================================
# 基础验证器类
# ================================

class BaseValidator:
    """基础验证器"""

    def __init__(self,
                 strict_mode: bool = False,
                 auto_correct: bool = False,
                 locale: str = "zh_CN"):
        """
        初始化验证器

        Args:
            strict_mode: 严格模式，更严格的验证规则
            auto_correct: 自动纠正，尝试修复可修复的错误
            locale: 本地化语言
        """
        self.strict_mode = strict_mode
        self.auto_correct = auto_correct
        self.locale = locale
        self.logger = logging.getLogger(f"validators.{self.__class__.__name__}")

    def validate(self, value: Any, field_name: str = "value") -> ValidationResult:
        """
        验证数据

        Args:
            value: 要验证的值
            field_name: 字段名称

        Returns:
            验证结果
        """
        result = ValidationResult(
            status=ValidationStatus.PASSED,
            original_data=value,
            validated_data=value
        )

        try:
            # 执行具体的验证逻辑
            validated_value = self._validate_value(value, field_name, result)

            if not result.has_errors:
                result.validated_data = validated_value
                result.status = ValidationStatus.PASSED if not result.has_warnings else ValidationStatus.PARTIAL
            else:
                result.status = ValidationStatus.FAILED

        except Exception as e:
            self.logger.error(f"验证过程中发生异常: {e}")
            result.add_error(
                field_name=field_name,
                message=f"验证失败: {str(e)}",
                code="VALIDATION_EXCEPTION"
            )
            result.status = ValidationStatus.FAILED

        return result

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> Any:
        """
        子类需要实现的验证逻辑

        Args:
            value: 要验证的值
            field_name: 字段名称
            result: 验证结果对象

        Returns:
            验证后的值
        """
        raise NotImplementedError("子类必须实现 _validate_value 方法")

    def _add_auto_correction_warning(self, result: ValidationResult, field_name: str,
                                   original: Any, corrected: Any, reason: str):
        """添加自动纠正警告"""
        if self.auto_correct:
            result.add_warning(
                field_name=field_name,
                message=f"值已自动纠正: {original} → {corrected} ({reason})",
                code="AUTO_CORRECTED"
            )


# ================================
# 数值验证器
# ================================

class NumberValidator(BaseValidator):
    """数值验证器"""

    def __init__(self,
                 min_value: Optional[float] = None,
                 max_value: Optional[float] = None,
                 decimal_places: Optional[int] = None,
                 allow_negative: bool = True,
                 allow_zero: bool = True,
                 **kwargs):
        """
        初始化数值验证器

        Args:
            min_value: 最小值
            max_value: 最大值
            decimal_places: 小数位数
            allow_negative: 是否允许负数
            allow_zero: 是否允许零
        """
        super().__init__(**kwargs)
        self.min_value = min_value
        self.max_value = max_value
        self.decimal_places = decimal_places
        self.allow_negative = allow_negative
        self.allow_zero = allow_zero

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> Union[int, float]:
        """验证数值"""
        # 1. 类型转换
        try:
            if isinstance(value, str):
                # 移除空格和常见的非数字字符
                cleaned_value = re.sub(r'[^\d\.\-\+]', '', value.strip())
                if not cleaned_value:
                    result.add_error(field_name, "数值不能为空", "EMPTY_VALUE")
                    return value

                # 尝试转换为数字
                if '.' in cleaned_value:
                    numeric_value = float(cleaned_value)
                else:
                    numeric_value = int(cleaned_value)

                if cleaned_value != value.strip():
                    self._add_auto_correction_warning(
                        result, field_name, value, cleaned_value, "移除了非数字字符"
                    )
            else:
                numeric_value = float(value) if not isinstance(value, (int, float)) else value

        except (ValueError, TypeError):
            result.add_error(
                field_name,
                f"无效的数值格式: {value}",
                "INVALID_NUMBER_FORMAT",
                "请输入有效的数字"
            )
            return value

        # 2. 负数检查
        if not self.allow_negative and numeric_value < 0:
            if self.auto_correct:
                numeric_value = abs(numeric_value)
                self._add_auto_correction_warning(
                    result, field_name, value, numeric_value, "转换为正数"
                )
            else:
                result.add_error(
                    field_name,
                    "不允许负数",
                    "NEGATIVE_NOT_ALLOWED"
                )
                return value

        # 3. 零值检查
        if not self.allow_zero and numeric_value == 0:
            result.add_error(
                field_name,
                "不允许零值",
                "ZERO_NOT_ALLOWED"
            )
            return value

        # 4. 范围检查
        if self.min_value is not None and numeric_value < self.min_value:
            if self.auto_correct:
                numeric_value = self.min_value
                self._add_auto_correction_warning(
                    result, field_name, value, numeric_value, f"调整到最小值 {self.min_value}"
                )
            else:
                result.add_error(
                    field_name,
                    f"数值太小，最小值为 {self.min_value}",
                    "VALUE_TOO_SMALL",
                    f"请输入大于等于 {self.min_value} 的数值"
                )
                return value

        if self.max_value is not None and numeric_value > self.max_value:
            if self.auto_correct:
                numeric_value = self.max_value
                self._add_auto_correction_warning(
                    result, field_name, value, numeric_value, f"调整到最大值 {self.max_value}"
                )
            else:
                result.add_error(
                    field_name,
                    f"数值太大，最大值为 {self.max_value}",
                    "VALUE_TOO_LARGE",
                    f"请输入小于等于 {self.max_value} 的数值"
                )
                return value

        # 5. 小数位数检查
        if self.decimal_places is not None:
            decimal_part = str(numeric_value).split('.')[1] if '.' in str(numeric_value) else ""
            if len(decimal_part) > self.decimal_places:
                if self.auto_correct:
                    numeric_value = round(numeric_value, self.decimal_places)
                    self._add_auto_correction_warning(
                        result, field_name, value, numeric_value,
                        f"四舍五入到 {self.decimal_places} 位小数"
                    )
                else:
                    result.add_error(
                        field_name,
                        f"小数位数过多，最多 {self.decimal_places} 位",
                        "TOO_MANY_DECIMALS"
                    )
                    return value

        return numeric_value


# ================================
# 健身数据验证器
# ================================

class WeightValidator(NumberValidator):
    """体重验证器"""

    def __init__(self, unit: str = "kg", **kwargs):
        """
        初始化体重验证器

        Args:
            unit: 单位 ("kg" 或 "lb")
        """
        self.unit = unit.lower()

        if self.unit == "kg":
            min_val, max_val = ValidationRules.WEIGHT_MIN_KG, ValidationRules.WEIGHT_MAX_KG
        else:  # lb
            min_val = ValidationRules.WEIGHT_MIN_KG * 2.20462
            max_val = ValidationRules.WEIGHT_MAX_KG * 2.20462

        super().__init__(
            min_value=min_val,
            max_value=max_val,
            decimal_places=2,
            allow_negative=False,
            allow_zero=False,
            **kwargs
        )

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> float:
        """验证体重值"""
        weight = super()._validate_value(value, field_name, result)

        if result.has_errors:
            return weight

        # 健康性检查
        if self.unit == "kg":
            if weight < 40:
                result.add_warning(
                    field_name,
                    f"体重 {weight}kg 可能过轻，请确认是否正确",
                    "WEIGHT_TOO_LOW",
                    "建议咨询医生或营养师"
                )
            elif weight > 200:
                result.add_warning(
                    field_name,
                    f"体重 {weight}kg 可能过重，请确认是否正确",
                    "WEIGHT_TOO_HIGH",
                    "建议咨询医生制定健康的减重计划"
                )

        return weight


class HeightValidator(NumberValidator):
    """身高验证器"""

    def __init__(self, unit: str = "cm", **kwargs):
        """
        初始化身高验证器

        Args:
            unit: 单位 ("cm" 或 "ft")
        """
        self.unit = unit.lower()

        if self.unit == "cm":
            min_val, max_val = ValidationRules.HEIGHT_MIN_CM, ValidationRules.HEIGHT_MAX_CM
            decimal_places = 1
        else:  # ft (feet and inches)
            min_val = ValidationRules.HEIGHT_MIN_CM / 30.48
            max_val = ValidationRules.HEIGHT_MAX_CM / 30.48
            decimal_places = 2

        super().__init__(
            min_value=min_val,
            max_value=max_val,
            decimal_places=decimal_places,
            allow_negative=False,
            allow_zero=False,
            **kwargs
        )


class AgeValidator(NumberValidator):
    """年龄验证器"""

    def __init__(self, **kwargs):
        super().__init__(
            min_value=ValidationRules.AGE_MIN,
            max_value=ValidationRules.AGE_MAX,
            decimal_places=0,
            allow_negative=False,
            allow_zero=False,
            **kwargs
        )

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> int:
        """验证年龄"""
        age = super()._validate_value(value, field_name, result)

        if result.has_errors:
            return age

        age = int(age)  # 年龄必须是整数

        # 合理性检查
        if age < 18:
            result.add_warning(
                field_name,
                f"年龄 {age} 岁，未成年人请在监护人指导下使用",
                "MINOR_AGE",
                "建议咨询儿科医生制定适合的健康计划"
            )
        elif age > 80:
            result.add_warning(
                field_name,
                f"年龄 {age} 岁，建议在医生指导下制定健康计划",
                "SENIOR_AGE",
                "老年人群请定期体检并咨询医生"
            )

        return age


class BodyFatValidator(NumberValidator):
    """体脂率验证器"""

    def __init__(self, gender: Optional[str] = None, **kwargs):
        """
        初始化体脂率验证器

        Args:
            gender: 性别 ("male" 或 "female")，用于更精确的验证
        """
        self.gender = gender.lower() if gender else None

        super().__init__(
            min_value=ValidationRules.BODY_FAT_MIN,
            max_value=ValidationRules.BODY_FAT_MAX,
            decimal_places=1,
            allow_negative=False,
            allow_zero=False,
            **kwargs
        )

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> float:
        """验证体脂率"""
        body_fat = super()._validate_value(value, field_name, result)

        if result.has_errors:
            return body_fat

        # 根据性别进行健康范围检查
        if self.gender == "male":
            if body_fat < BodyMetrics.BodyFatRanges.MALE_ESSENTIAL_FAT:
                result.add_warning(
                    field_name,
                    f"男性体脂率 {body_fat}% 过低，可能影响健康",
                    "BODY_FAT_TOO_LOW"
                )
            elif body_fat > BodyMetrics.BodyFatRanges.MALE_OBESE:
                result.add_warning(
                    field_name,
                    f"男性体脂率 {body_fat}% 较高，建议减脂",
                    "BODY_FAT_TOO_HIGH"
                )
        elif self.gender == "female":
            if body_fat < BodyMetrics.BodyFatRanges.FEMALE_ESSENTIAL_FAT:
                result.add_warning(
                    field_name,
                    f"女性体脂率 {body_fat}% 过低，可能影响健康",
                    "BODY_FAT_TOO_LOW"
                )
            elif body_fat > BodyMetrics.BodyFatRanges.FEMALE_OBESE:
                result.add_warning(
                    field_name,
                    f"女性体脂率 {body_fat}% 较高，建议减脂",
                    "BODY_FAT_TOO_HIGH"
                )

        return body_fat


# ================================
# 营养数据验证器
# ================================

class CalorieValidator(NumberValidator):
    """热量验证器"""

    def __init__(self, **kwargs):
        super().__init__(
            min_value=ValidationRules.CALORIES_MIN,
            max_value=ValidationRules.CALORIES_MAX,
            decimal_places=0,
            allow_negative=False,
            allow_zero=True,  # 允许零热量（如纯水）
            **kwargs
        )

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> float:
        """验证热量值"""
        calories = super()._validate_value(value, field_name, result)

        if result.has_errors:
            return calories

        # 合理性检查
        if calories < 800:
            result.add_warning(
                field_name,
                f"热量摄入 {calories}kcal 过低，可能影响健康",
                "CALORIES_TOO_LOW",
                "建议咨询营养师制定合理的饮食计划"
            )
        elif calories > 4000:
            result.add_warning(
                field_name,
                f"热量摄入 {calories}kcal 过高，请注意控制",
                "CALORIES_TOO_HIGH",
                "建议减少高热量食物摄入"
            )

        return calories


class MacronutrientValidator(BaseValidator):
    """宏量营养素验证器"""

    def __init__(self, total_calories: Optional[float] = None, **kwargs):
        """
        初始化宏量营养素验证器

        Args:
            total_calories: 总热量，用于计算比例
        """
        super().__init__(**kwargs)
        self.total_calories = total_calories

    def _validate_value(self, value: Dict[str, float], field_name: str, result: ValidationResult) -> Dict[str, float]:
        """验证宏量营养素"""
        if not isinstance(value, dict):
            result.add_error(
                field_name,
                "宏量营养素数据必须是字典格式",
                "INVALID_MACRO_FORMAT"
            )
            return value

        required_fields = ["protein_g", "carbs_g", "fat_g"]
        macros = {}

        # 验证各个营养素
        for field in required_fields:
            if field not in value:
                result.add_error(
                    field,
                    f"缺少必需的营养素字段: {field}",
                    "MISSING_MACRO_FIELD"
                )
                continue

            # 使用数值验证器验证每个营养素
            if field == "protein_g":
                validator = NumberValidator(
                    min_value=ValidationRules.PROTEIN_MIN_G,
                    max_value=ValidationRules.PROTEIN_MAX_G,
                    decimal_places=1,
                    allow_negative=False
                )
            elif field == "carbs_g":
                validator = NumberValidator(
                    min_value=ValidationRules.CARBS_MIN_G,
                    max_value=ValidationRules.CARBS_MAX_G,
                    decimal_places=1,
                    allow_negative=False
                )
            else:  # fat_g
                validator = NumberValidator(
                    min_value=ValidationRules.FAT_MIN_G,
                    max_value=ValidationRules.FAT_MAX_G,
                    decimal_places=1,
                    allow_negative=False
                )

            macro_result = validator.validate(value[field], field)
            if macro_result.has_errors:
                for msg in macro_result.get_errors():
                    result.add_message(msg)
            else:
                macros[field] = macro_result.validated_data

        if result.has_errors:
            return value

        # 计算总热量和比例
        calculated_calories = (
            macros["protein_g"] * NutritionConstants.PROTEIN_KCAL_PER_GRAM +
            macros["carbs_g"] * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM +
            macros["fat_g"] * NutritionConstants.FAT_KCAL_PER_GRAM
        )

        # 如果有总热量，检查一致性
        if self.total_calories:
            calorie_diff = abs(calculated_calories - self.total_calories)
            if calorie_diff > 50:  # 允许50kcal的误差
                result.add_warning(
                    field_name,
                    f"宏量营养素热量({calculated_calories:.0f}kcal)与总热量({self.total_calories:.0f}kcal)不符",
                    "CALORIE_MISMATCH",
                    "请检查营养素数据的准确性"
                )

        # 检查营养素比例的合理性
        if calculated_calories > 0:
            protein_ratio = (macros["protein_g"] * NutritionConstants.PROTEIN_KCAL_PER_GRAM) / calculated_calories
            carb_ratio = (macros["carbs_g"] * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM) / calculated_calories
            fat_ratio = (macros["fat_g"] * NutritionConstants.FAT_KCAL_PER_GRAM) / calculated_calories

            # 蛋白质比例检查
            if protein_ratio < NutritionConstants.PROTEIN_RATIO_MIN:
                result.add_warning(
                    "protein_g",
                    f"蛋白质比例 {protein_ratio:.1%} 过低，建议增加蛋白质摄入",
                    "PROTEIN_RATIO_LOW"
                )
            elif protein_ratio > NutritionConstants.PROTEIN_RATIO_MAX:
                result.add_warning(
                    "protein_g",
                    f"蛋白质比例 {protein_ratio:.1%} 过高，请注意均衡营养",
                    "PROTEIN_RATIO_HIGH"
                )

            # 脂肪比例检查
            if fat_ratio < NutritionConstants.FAT_RATIO_MIN:
                result.add_warning(
                    "fat_g",
                    f"脂肪比例 {fat_ratio:.1%} 过低，可能影响激素分泌",
                    "FAT_RATIO_LOW"
                )
            elif fat_ratio > NutritionConstants.FAT_RATIO_MAX:
                result.add_warning(
                    "fat_g",
                    f"脂肪比例 {fat_ratio:.1%} 过高，建议控制脂肪摄入",
                    "FAT_RATIO_HIGH"
                )

        # 添加计算的热量到结果
        macros["calculated_calories"] = calculated_calories

        return macros


# ================================
# 运动数据验证器
# ================================

class ExerciseValidator(BaseValidator):
    """运动数据验证器"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.duration_validator = NumberValidator(
            min_value=ValidationRules.EXERCISE_DURATION_MIN,
            max_value=ValidationRules.EXERCISE_DURATION_MAX,
            decimal_places=0,
            allow_negative=False,
            allow_zero=False
        )

    def _validate_value(self, value: Dict[str, Any], field_name: str, result: ValidationResult) -> Dict[str, Any]:
        """验证运动数据"""
        if not isinstance(value, dict):
            result.add_error(
                field_name,
                "运动数据必须是字典格式",
                "INVALID_EXERCISE_FORMAT"
            )
            return value

        exercise_data = {}

        # 验证运动时长
        if "duration_minutes" in value:
            duration_result = self.duration_validator.validate(
                value["duration_minutes"], "duration_minutes"
            )
            if duration_result.has_errors:
                for msg in duration_result.get_errors():
                    result.add_message(msg)
            else:
                exercise_data["duration_minutes"] = duration_result.validated_data

                # 时长合理性检查
                duration = duration_result.validated_data
                if duration > 180:  # 3小时
                    result.add_warning(
                        "duration_minutes",
                        f"运动时长 {duration} 分钟较长，请注意休息",
                        "LONG_EXERCISE_DURATION"
                    )

        # 验证运动类型
        if "exercise_type" in value:
            exercise_type = value["exercise_type"]
            valid_types = [
                "cardio", "strength", "flexibility", "balance",
                "sports", "hiit", "yoga", "pilates", "swimming",
                "cycling", "running", "walking"
            ]

            if exercise_type not in valid_types:
                result.add_error(
                    "exercise_type",
                    f"无效的运动类型: {exercise_type}",
                    "INVALID_EXERCISE_TYPE",
                    f"有效类型: {', '.join(valid_types)}"
                )
            else:
                exercise_data["exercise_type"] = exercise_type

        # 验证运动强度
        if "intensity" in value:
            intensity = value["intensity"]
            valid_intensities = ["light", "moderate", "vigorous", "very_vigorous"]

            if intensity not in valid_intensities:
                result.add_error(
                    "intensity",
                    f"无效的运动强度: {intensity}",
                    "INVALID_INTENSITY",
                    f"有效强度: {', '.join(valid_intensities)}"
                )
            else:
                exercise_data["intensity"] = intensity

        # 验证心率数据（如果提供）
        if "heart_rate_avg" in value:
            hr_validator = NumberValidator(
                min_value=60,
                max_value=220,
                decimal_places=0,
                allow_negative=False
            )
            hr_result = hr_validator.validate(value["heart_rate_avg"], "heart_rate_avg")
            if hr_result.has_errors:
                for msg in hr_result.get_errors():
                    result.add_message(msg)
            else:
                exercise_data["heart_rate_avg"] = hr_result.validated_data

        # 验证消耗热量（如果提供）
        if "calories_burned" in value:
            cal_validator = NumberValidator(
                min_value=1,
                max_value=2000,
                decimal_places=0,
                allow_negative=False
            )
            cal_result = cal_validator.validate(value["calories_burned"], "calories_burned")
            if cal_result.has_errors:
                for msg in cal_result.get_errors():
                    result.add_message(msg)
            else:
                exercise_data["calories_burned"] = cal_result.validated_data

        return exercise_data if not result.has_errors else value


# ================================
# 用户信息验证器
# ================================

class EmailValidator(BaseValidator):
    """邮箱验证器"""

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> str:
        """验证邮箱地址"""
        if not isinstance(value, str):
            result.add_error(
                field_name,
                "邮箱地址必须是字符串类型",
                "INVALID_EMAIL_TYPE"
            )
            return value

        email = value.strip().lower()

        # 基本格式检查
        email_pattern = ValidationRules.EMAIL_PATTERN
        if not re.match(email_pattern, email):
            result.add_error(
                field_name,
                "邮箱地址格式不正确",
                "INVALID_EMAIL_FORMAT",
                "请输入有效的邮箱地址，如: user@example.com"
            )
            return value

        # 使用email_validator库进行更严格的验证（如果可用）
        try:
            from email_validator import validate_email, EmailNotValidError
            try:
                valid = validate_email(email)
                email = valid.email  # 规范化的邮箱地址
            except EmailNotValidError as e:
                result.add_error(
                    field_name,
                    f"邮箱地址无效: {str(e)}",
                    "EMAIL_VALIDATION_FAILED"
                )
                return value
        except ImportError:
            # 如果没有email_validator库，使用基本验证
            pass

        # 长度检查
        if len(email) > 254:  # RFC 5321 标准
            result.add_error(
                field_name,
                "邮箱地址过长，最大长度为254个字符",
                "EMAIL_TOO_LONG"
            )
            return value

        # 常见错误模式检查
        if ".." in email:
            result.add_error(
                field_name,
                "邮箱地址不能包含连续的点号",
                "CONSECUTIVE_DOTS"
            )
            return value

        if email.startswith('.') or email.endswith('.'):
            result.add_error(
                field_name,
                "邮箱地址不能以点号开头或结尾",
                "LEADING_TRAILING_DOT"
            )
            return value

        return email


class PhoneValidator(BaseValidator):
    """手机号验证器"""

    def __init__(self, country_code: str = "CN", **kwargs):
        """
        初始化手机号验证器

        Args:
            country_code: 国家代码，默认中国
        """
        super().__init__(**kwargs)
        self.country_code = country_code

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> str:
        """验证手机号"""
        if not isinstance(value, str):
            result.add_error(
                field_name,
                "手机号必须是字符串类型",
                "INVALID_PHONE_TYPE"
            )
            return value

        phone = value.strip()

        # 移除常见的分隔符
        cleaned_phone = re.sub(r'[-\s\(\)]', '', phone)

        # 中国手机号验证
        if self.country_code == "CN":
            # 中国手机号格式：1开头，11位数字
            china_pattern = r'^1[3-9]\d{9}$'
            if not re.match(china_pattern, cleaned_phone):
                result.add_error(
                    field_name,
                    "中国手机号格式不正确，应为1开头的11位数字",
                    "INVALID_CHINA_PHONE",
                    "示例: 13812345678"
                )
                return value
        else:
            # 使用phonenumbers库进行国际手机号验证（如果可用）
            try:
                import phonenumbers
                from phonenumbers import NumberParseException

                try:
                    parsed_number = phonenumbers.parse(phone, self.country_code)
                    if not phonenumbers.is_valid_number(parsed_number):
                        result.add_error(
                            field_name,
                            f"无效的{self.country_code}手机号",
                            "INVALID_INTERNATIONAL_PHONE"
                        )
                        return value

                    # 格式化手机号
                    cleaned_phone = phonenumbers.format_number(
                        parsed_number,
                        phonenumbers.PhoneNumberFormat.E164
                    )

                except NumberParseException as e:
                    result.add_error(
                        field_name,
                        f"手机号解析失败: {str(e)}",
                        "PHONE_PARSE_ERROR"
                    )
                    return value

            except ImportError:
                # 基本的国际格式检查
                international_pattern = r'^\+?[1-9]\d{1,14}$'
                if not re.match(international_pattern, cleaned_phone):
                    result.add_error(
                        field_name,
                        "国际手机号格式不正确",
                        "INVALID_INTERNATIONAL_PHONE_FORMAT"
                    )
                    return value

        return cleaned_phone


class PasswordValidator(BaseValidator):
    """密码验证器"""

    def __init__(self,
                 min_length: int = 8,
                 max_length: int = 128,
                 require_uppercase: bool = True,
                 require_lowercase: bool = True,
                 require_digits: bool = True,
                 require_special: bool = True,
                 **kwargs):
        """
        初始化密码验证器

        Args:
            min_length: 最小长度
            max_length: 最大长度
            require_uppercase: 是否需要大写字母
            require_lowercase: 是否需要小写字母
            require_digits: 是否需要数字
            require_special: 是否需要特殊字符
        """
        super().__init__(**kwargs)
        self.min_length = min_length
        self.max_length = max_length
        self.require_uppercase = require_uppercase
        self.require_lowercase = require_lowercase
        self.require_digits = require_digits
        self.require_special = require_special

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> str:
        """验证密码"""
        if not isinstance(value, str):
            result.add_error(
                field_name,
                "密码必须是字符串类型",
                "INVALID_PASSWORD_TYPE"
            )
            return value

        password = value

        # 长度检查
        if len(password) < self.min_length:
            result.add_error(
                field_name,
                f"密码太短，最少需要 {self.min_length} 个字符",
                "PASSWORD_TOO_SHORT"
            )
            return value

        if len(password) > self.max_length:
            result.add_error(
                field_name,
                f"密码太长，最多 {self.max_length} 个字符",
                "PASSWORD_TOO_LONG"
            )
            return value

        # 字符类型检查
        missing_requirements = []

        if self.require_uppercase and not re.search(r'[A-Z]', password):
            missing_requirements.append("大写字母")

        if self.require_lowercase and not re.search(r'[a-z]', password):
            missing_requirements.append("小写字母")

        if self.require_digits and not re.search(r'\d', password):
            missing_requirements.append("数字")

        if self.require_special and not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            missing_requirements.append("特殊字符")

        if missing_requirements:
            result.add_error(
                field_name,
                f"密码缺少: {', '.join(missing_requirements)}",
                "PASSWORD_MISSING_REQUIREMENTS",
                "密码应包含大写字母、小写字母、数字和特殊字符"
            )
            return value

        # 常见弱密码检查
        weak_patterns = [
            r'(.)\1{3,}',  # 连续重复字符
            r'123456|654321|password|qwerty|abc123',  # 常见弱密码
            r'^\d+$',  # 纯数字
            r'^[a-zA-Z]+$'  # 纯字母
        ]

        for pattern in weak_patterns:
            if re.search(pattern, password.lower()):
                result.add_warning(
                    field_name,
                    "密码强度较低，建议使用更复杂的密码",
                    "WEAK_PASSWORD",
                    "避免使用常见密码模式和重复字符"
                )
                break

        return password


# ================================
# 文件验证器
# ================================

class FileValidator(BaseValidator):
    """文件验证器"""

    def __init__(self,
                 allowed_extensions: Optional[Set[str]] = None,
                 max_size_mb: Optional[float] = None,
                 min_size_kb: Optional[float] = None,
                 check_content: bool = True,
                 **kwargs):
        """
        初始化文件验证器

        Args:
            allowed_extensions: 允许的文件扩展名
            max_size_mb: 最大文件大小（MB）
            min_size_kb: 最小文件大小（KB）
            check_content: 是否检查文件内容
        """
        super().__init__(**kwargs)
        self.allowed_extensions = allowed_extensions or {'.jpg', '.jpeg', '.png', '.gif', '.csv', '.xlsx', '.json'}
        self.max_size_mb = max_size_mb
        self.min_size_kb = min_size_kb
        self.check_content = check_content

    def _validate_value(self, value: Union[str, Path], field_name: str, result: ValidationResult) -> Path:
        """验证文件"""
        if isinstance(value, str):
            file_path = Path(value)
        elif isinstance(value, Path):
            file_path = value
        else:
            result.add_error(
                field_name,
                "文件路径必须是字符串或Path对象",
                "INVALID_FILE_PATH_TYPE"
            )
            return value

        # 检查文件是否存在
        if not file_path.exists():
            result.add_error(
                field_name,
                f"文件不存在: {file_path}",
                "FILE_NOT_EXISTS"
            )
            return value

        # 检查是否为文件
        if not file_path.is_file():
            result.add_error(
                field_name,
                f"路径不是文件: {file_path}",
                "NOT_A_FILE"
            )
            return value

        # 检查文件扩展名
        file_extension = file_path.suffix.lower()
        if self.allowed_extensions and file_extension not in self.allowed_extensions:
            result.add_error(
                field_name,
                f"不支持的文件类型: {file_extension}",
                "UNSUPPORTED_FILE_TYPE",
                f"支持的类型: {', '.join(self.allowed_extensions)}"
            )
            return value

        # 检查文件大小
        try:
            file_size_bytes = file_path.stat().st_size
            file_size_mb = file_size_bytes / (1024 * 1024)
            file_size_kb = file_size_bytes / 1024

            if self.max_size_mb and file_size_mb > self.max_size_mb:
                result.add_error(
                    field_name,
                    f"文件过大: {file_size_mb:.2f}MB，最大允许: {self.max_size_mb}MB",
                    "FILE_TOO_LARGE"
                )
                return value

            if self.min_size_kb and file_size_kb < self.min_size_kb:
                result.add_error(
                    field_name,
                    f"文件过小: {file_size_kb:.2f}KB，最小要求: {self.min_size_kb}KB",
                    "FILE_TOO_SMALL"
                )
                return value

        except OSError as e:
            result.add_error(
                field_name,
                f"无法获取文件信息: {str(e)}",
                "FILE_STAT_ERROR"
            )
            return value

        # 内容验证
        if self.check_content:
            try:
                # 检查MIME类型
                mime_type, _ = mimetypes.guess_type(str(file_path))

                # 图片文件验证
                if file_extension in {'.jpg', '.jpeg', '.png', '.gif', '.bmp'}:
                    if not mime_type or not mime_type.startswith('image/'):
                        result.add_warning(
                            field_name,
                            "文件扩展名与内容类型不匹配",
                            "MIME_TYPE_MISMATCH"
                        )

                # CSV文件基本验证
                elif file_extension == '.csv':
                    try:
                        import pandas as pd
                        df = pd.read_csv(file_path, nrows=1)  # 只读第一行验证格式
                        if df.empty:
                            result.add_warning(
                                field_name,
                                "CSV文件为空",
                                "EMPTY_CSV_FILE"
                            )
                    except Exception:
                        result.add_error(
                            field_name,
                            "CSV文件格式错误",
                            "INVALID_CSV_FORMAT"
                        )
                        return value

                # JSON文件验证
                elif file_extension == '.json':
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            json.load(f)
                    except json.JSONDecodeError:
                        result.add_error(
                            field_name,
                            "JSON文件格式错误",
                            "INVALID_JSON_FORMAT"
                        )
                        return value

            except Exception as e:
                result.add_warning(
                    field_name,
                    f"文件内容验证失败: {str(e)}",
                    "CONTENT_VALIDATION_ERROR"
                )

        return file_path


# ================================
# 日期时间验证器
# ================================

class DateTimeValidator(BaseValidator):
    """日期时间验证器"""

    def __init__(self,
                 min_date: Optional[date] = None,
                 max_date: Optional[date] = None,
                 allowed_formats: Optional[List[str]] = None,
                 **kwargs):
        """
        初始化日期时间验证器

        Args:
            min_date: 最小日期
            max_date: 最大日期
            allowed_formats: 允许的日期格式
        """
        super().__init__(**kwargs)
        self.min_date = min_date
        self.max_date = max_date or date.today()
        self.allowed_formats = allowed_formats or [
            "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y",
            "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"
        ]

    def _validate_value(self, value: Any, field_name: str, result: ValidationResult) -> date:
        """验证日期时间"""
        if isinstance(value, date):
            target_date = value
        elif isinstance(value, datetime):
            target_date = value.date()
        elif isinstance(value, str):
            try:
                target_date = DateTimeUtils.parse_date(value, self.allowed_formats)
            except ValueError:
                result.add_error(
                    field_name,
                    f"日期格式不正确: {value}",
                    "INVALID_DATE_FORMAT",
                    f"支持的格式: {', '.join(self.allowed_formats[:3])}"
                )
                return value
        else:
            result.add_error(
                field_name,
                "日期必须是date、datetime或字符串类型",
                "INVALID_DATE_TYPE"
            )
            return value

        # 日期范围检查
        if self.min_date and target_date < self.min_date:
            result.add_error(
                field_name,
                f"日期太早，最早日期为: {self.min_date}",
                "DATE_TOO_EARLY"
            )
            return value

        if self.max_date and target_date > self.max_date:
            result.add_error(
                field_name,
                f"日期太晚，最晚日期为: {self.max_date}",
                "DATE_TOO_LATE"
            )
            return value

        # 合理性检查
        if target_date > date.today():
            result.add_warning(
                field_name,
                "日期是未来时间，请确认是否正确",
                "FUTURE_DATE"
            )

        return target_date


# ================================
# 批量数据验证器
# ================================

class BatchValidator(BaseValidator):
    """批量数据验证器"""

    def __init__(self,
                 item_validator: BaseValidator,
                 max_items: Optional[int] = None,
                 min_items: Optional[int] = None,
                 stop_on_first_error: bool = False,
                 **kwargs):
        """
        初始化批量验证器

        Args:
            item_validator: 单个项目的验证器
            max_items: 最大项目数
            min_items: 最小项目数
            stop_on_first_error: 遇到第一个错误时是否停止
        """
        super().__init__(**kwargs)
        self.item_validator = item_validator
        self.max_items = max_items
        self.min_items = min_items
        self.stop_on_first_error = stop_on_first_error

    def _validate_value(self, value: List[Any], field_name: str, result: ValidationResult) -> List[Any]:
        """验证批量数据"""
        if not isinstance(value, (list, tuple)):
            result.add_error(
                field_name,
                "批量数据必须是列表或元组类型",
                "INVALID_BATCH_TYPE"
            )
            return value

        items = list(value)

        # 数量检查
        if self.min_items and len(items) < self.min_items:
            result.add_error(
                field_name,
                f"项目数量太少，最少需要 {self.min_items} 个",
                "TOO_FEW_ITEMS"
            )
            return value

        if self.max_items and len(items) > self.max_items:
            result.add_error(
                field_name,
                f"项目数量太多，最多允许 {self.max_items} 个",
                "TOO_MANY_ITEMS"
            )
            return value

        # 逐个验证
        validated_items = []
        error_count = 0

        for i, item in enumerate(items):
            item_field_name = f"{field_name}[{i}]"
            item_result = self.item_validator.validate(item, item_field_name)

            # 将子验证的消息添加到主结果
            for msg in item_result.messages:
                result.add_message(msg)

            if item_result.has_errors:
                error_count += 1
                if self.stop_on_first_error:
                    result.add_error(
                        field_name,
                        f"在第 {i+1} 个项目处停止验证",
                        "BATCH_VALIDATION_STOPPED"
                    )
                    break
                validated_items.append(item)  # 保留原始数据
            else:
                validated_items.append(item_result.validated_data)

        # 添加批量验证统计
        result.metadata = result.metadata or {}
        result.metadata.update({
            "total_items": len(items),
            "validated_items": len(validated_items),
            "error_items": error_count,
            "success_rate": (len(validated_items) - error_count) / len(items) if items else 0
        })

        return validated_items


# ================================
# 复合数据验证器
# ================================

class CompositeValidator(BaseValidator):
    """复合数据验证器"""

    def __init__(self,
                 field_validators: Dict[str, BaseValidator],
                 required_fields: Optional[Set[str]] = None,
                 allow_extra_fields: bool = True,
                 **kwargs):
        """
        初始化复合验证器

        Args:
            field_validators: 字段验证器映射
            required_fields: 必需字段集合
            allow_extra_fields: 是否允许额外字段
        """
        super().__init__(**kwargs)
        self.field_validators = field_validators
        self.required_fields = required_fields or set()
        self.allow_extra_fields = allow_extra_fields

    def _validate_value(self, value: Dict[str, Any], field_name: str, result: ValidationResult) -> Dict[str, Any]:
        """验证复合数据"""
        if not isinstance(value, dict):
            result.add_error(
                field_name,
                "复合数据必须是字典类型",
                "INVALID_COMPOSITE_TYPE"
            )
            return value

        validated_data = {}

        # 检查必需字段
        for required_field in self.required_fields:
            if required_field not in value:
                result.add_error(
                    required_field,
                    f"缺少必需字段: {required_field}",
                    "MISSING_REQUIRED_FIELD"
                )

        # 验证已知字段
        for field, field_value in value.items():
            if field in self.field_validators:
                validator = self.field_validators[field]
                field_result = validator.validate(field_value, field)

                # 将子验证的消息添加到主结果
                for msg in field_result.messages:
                    result.add_message(msg)

                if not field_result.has_errors:
                    validated_data[field] = field_result.validated_data
                else:
                    validated_data[field] = field_value  # 保留原始值

            elif not self.allow_extra_fields:
                result.add_warning(
                    field,
                    f"未知字段: {field}",
                    "UNKNOWN_FIELD"
                )
            else:
                validated_data[field] = field_value  # 保留额外字段

        return validated_data


# ================================
# 验证装饰器
# ================================

def validate_input(validator: BaseValidator, field_name: str = "input"):
    """
    输入验证装饰器

    Args:
        validator: 验证器实例
        field_name: 字段名称
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # 假设第一个参数是要验证的值
            if args:
                input_value = args[0]
                validation_result = validator.validate(input_value, field_name)

                if validation_result.has_errors:
                    error_messages = [msg.message for msg in validation_result.get_errors()]
                    raise ValidationError(
                        f"输入验证失败: {'; '.join(error_messages)}",
                        field_name=field_name,
                        field_value=input_value
                    )

                # 用验证后的值替换原始参数
                args = (validation_result.validated_data,) + args[1:]

            return func(*args, **kwargs)

        return wrapper
    return decorator


def validate_output(validator: BaseValidator, field_name: str = "output"):
    """
    输出验证装饰器

    Args:
        validator: 验证器实例
        field_name: 字段名称
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)

            validation_result = validator.validate(result, field_name)

            if validation_result.has_errors:
                error_messages = [msg.message for msg in validation_result.get_errors()]
                raise ValidationError(
                    f"输出验证失败: {'; '.join(error_messages)}",
                    field_name=field_name,
                    field_value=result
                )

            return validation_result.validated_data

        return wrapper
    return decorator


# ================================
# 快捷验证器工厂
# ================================

class ValidatorFactory:
    """验证器工厂"""

    @staticmethod
    def create_weight_validator(unit: str = "kg", **kwargs) -> WeightValidator:
        """创建体重验证器"""
        return WeightValidator(unit=unit, **kwargs)

    @staticmethod
    def create_height_validator(unit: str = "cm", **kwargs) -> HeightValidator:
        """创建身高验证器"""
        return HeightValidator(unit=unit, **kwargs)

    @staticmethod
    def create_age_validator(**kwargs) -> AgeValidator:
        """创建年龄验证器"""
        return AgeValidator(**kwargs)

    @staticmethod
    def create_body_fat_validator(gender: str = None, **kwargs) -> BodyFatValidator:
        """创建体脂率验证器"""
        return BodyFatValidator(gender=gender, **kwargs)

    @staticmethod
    def create_calorie_validator(**kwargs) -> CalorieValidator:
        """创建热量验证器"""
        return CalorieValidator(**kwargs)

    @staticmethod
    def create_macro_validator(total_calories: float = None, **kwargs) -> MacronutrientValidator:
        """创建宏量营养素验证器"""
        return MacronutrientValidator(total_calories=total_calories, **kwargs)

    @staticmethod
    def create_exercise_validator(**kwargs) -> ExerciseValidator:
        """创建运动数据验证器"""
        return ExerciseValidator(**kwargs)

    @staticmethod
    def create_email_validator(**kwargs) -> EmailValidator:
        """创建邮箱验证器"""
        return EmailValidator(**kwargs)

    @staticmethod
    def create_phone_validator(country_code: str = "CN", **kwargs) -> PhoneValidator:
        """创建手机号验证器"""
        return PhoneValidator(country_code=country_code, **kwargs)

    @staticmethod
    def create_password_validator(**kwargs) -> PasswordValidator:
        """创建密码验证器"""
        return PasswordValidator(**kwargs)

    @staticmethod
    def create_file_validator(
        allowed_extensions: Set[str] = None,
        max_size_mb: float = None,
        **kwargs
    ) -> FileValidator:
        """创建文件验证器"""
        return FileValidator(
            allowed_extensions=allowed_extensions,
            max_size_mb=max_size_mb,
            **kwargs
        )

    @staticmethod
    def create_date_validator(
        min_date: date = None,
        max_date: date = None,
        **kwargs
    ) -> DateTimeValidator:
        """创建日期验证器"""
        return DateTimeValidator(min_date=min_date, max_date=max_date, **kwargs)

    @staticmethod
    def create_user_profile_validator() -> CompositeValidator:
        """创建用户档案验证器"""
        return CompositeValidator(
            field_validators={
                "weight_kg": ValidatorFactory.create_weight_validator(),
                "height_cm": ValidatorFactory.create_height_validator(),
                "age": ValidatorFactory.create_age_validator(),
                "email": ValidatorFactory.create_email_validator(),
                "phone": ValidatorFactory.create_phone_validator(),
            },
            required_fields={"weight_kg", "height_cm", "age"},
            allow_extra_fields=True
        )

    @staticmethod
    def create_daily_record_validator() -> CompositeValidator:
        """创建日常记录验证器"""
        return CompositeValidator(
            field_validators={
                "date": ValidatorFactory.create_date_validator(),
                "weight_kg": ValidatorFactory.create_weight_validator(),
                "calories": ValidatorFactory.create_calorie_validator(),
                "exercise": ValidatorFactory.create_exercise_validator(),
            },
            required_fields={"date"},
            allow_extra_fields=True
        )


# ================================
# 导出所有验证器
# ================================

__all__ = [
    # 基础类型
    'ValidationSeverity',
    'ValidationStatus',
    'ValidationMessage',
    'ValidationResult',
    'BaseValidator',

    # 具体验证器
    'NumberValidator',
    'WeightValidator',
    'HeightValidator',
    'AgeValidator',
    'BodyFatValidator',
    'CalorieValidator',
    'MacronutrientValidator',
    'ExerciseValidator',
    'EmailValidator',
    'PhoneValidator',
    'PasswordValidator',
    'FileValidator',
    'DateTimeValidator',
    'BatchValidator',
    'CompositeValidator',

    # 装饰器
    'validate_input',
    'validate_output',

    # 工厂
    'ValidatorFactory',
]


if __name__ == "__main__":
    # 验证器测试
    print("=== AI智能减脂监控系统验证器测试 ===")

    # 测试体重验证器
    weight_validator = ValidatorFactory.create_weight_validator()
    weight_result = weight_validator.validate(75.5, "weight")
    print(f"体重验证: {weight_result.is_valid}, 值: {weight_result.validated_data}")

    # 测试邮箱验证器
    email_validator = ValidatorFactory.create_email_validator()
    email_result = email_validator.validate("user@example.com", "email")
    print(f"邮箱验证: {email_result.is_valid}, 值: {email_result.validated_data}")

    # 测试复合验证器
    profile_validator = ValidatorFactory.create_user_profile_validator()
    profile_data = {
        "weight_kg": 70.0,
        "height_cm": 175.0,
        "age": 25,
        "email": "test@example.com"
    }
    profile_result = profile_validator.validate(profile_data, "profile")
    print(f"用户档案验证: {profile_result.is_valid}")
    print(f"错误数: {profile_result.error_count}, 警告数: {profile_result.warning_count}")

    # 测试批量验证
    batch_validator = BatchValidator(
        item_validator=ValidatorFactory.create_weight_validator(),
        max_items=5
    )
    weights = [70.0, 75.5, 68.2, "invalid", 72.1]
    batch_result = batch_validator.validate(weights, "weights")
    print(f"批量验证: 成功率 {batch_result.metadata['success_rate']:.1%}")

    print("验证器测试完成！")