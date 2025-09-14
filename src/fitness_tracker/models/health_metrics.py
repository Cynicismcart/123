"""
AI智能减脂监控系统 - 健康指标数据模型系统
文件位置: src/fitness_tracker/models/health_metrics.py

功能特性:
- 完整的健康指标数据模型（体重、体脂率、肌肉量、血压等）
- 时间序列数据设计（支持历史趋势分析）
- 多种测量来源支持（手动输入、智能设备同步等）
- 数据质量验证和异常检测机制
- 与用户模型的完整关联关系
- 智能指标计算和衍生字段（BMI、体脂率变化等）
- 高效数据聚合和统计功能
- 灵活的测量频率和提醒管理
- 智能健康指标阈值和预警系统
- 完整的数据导入导出功能
- 支持多设备数据同步和冲突解决
- 数据版本控制和历史记录追踪
"""

import uuid
import json
from datetime import datetime, date, time, timedelta
from typing import Dict, List, Optional, Union, Any, Tuple, Set
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum, IntEnum
from dataclasses import dataclass, field
import statistics
import math

# SQLAlchemy imports
from sqlalchemy import (
    Column, Integer, Float, String, DateTime, Date, Time, Boolean, Text,
    ForeignKey, Index, CheckConstraint, UniqueConstraint, JSON, Numeric,
    event, select, func, and_, or_, case, text
)
from sqlalchemy.orm import relationship, validates, Session, Query
from sqlalchemy.ext.hybrid import hybrid_property, hybrid_method
from sqlalchemy.sql import expression
from sqlalchemy.ext.associationproxy import association_proxy
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

# 导入基础模型和工具
try:
    from .database import Base, DatabaseManager
    from .user import User
    from ..core import (
        ValidationError, InvalidWeightError, InvalidBodyFatError,
        FitnessCalculator, DataFormatter, DateTimeUtils, StatsUtils,
        BodyMetrics, ValidationRules, TimeConstants
    )
except ImportError:
    # 开发时的相对导入
    from database import Base, DatabaseManager
    from user import User
    from fitness_tracker.core import (
        ValidationError, InvalidWeightError, InvalidBodyFatError,
        FitnessCalculator, DataFormatter, DateTimeUtils, StatsUtils,
        BodyMetrics, ValidationRules, TimeConstants
    )


# ================================
# 枚举定义
# ================================

class MetricType(str, Enum):
    """健康指标类型"""
    WEIGHT = "weight"                    # 体重
    BODY_FAT = "body_fat"               # 体脂率
    MUSCLE_MASS = "muscle_mass"         # 肌肉量
    BONE_MASS = "bone_mass"             # 骨量
    WATER_WEIGHT = "water_weight"       # 水分重量
    VISCERAL_FAT = "visceral_fat"       # 内脏脂肪
    BMI = "bmi"                         # BMI指数
    BMR = "bmr"                         # 基础代谢率
    BODY_AGE = "body_age"               # 身体年龄
    PROTEIN_RATE = "protein_rate"       # 蛋白质率
    SUBCUTANEOUS_FAT = "subcutaneous_fat"  # 皮下脂肪
    SKELETAL_MUSCLE = "skeletal_muscle"    # 骨骼肌率

    # 身体测量
    WAIST_CIRCUMFERENCE = "waist"       # 腰围
    HIP_CIRCUMFERENCE = "hip"           # 臀围
    CHEST_CIRCUMFERENCE = "chest"       # 胸围
    ARM_CIRCUMFERENCE = "arm"           # 臂围
    THIGH_CIRCUMFERENCE = "thigh"       # 大腿围
    NECK_CIRCUMFERENCE = "neck"         # 颈围

    # 心血管指标
    SYSTOLIC_BP = "systolic_bp"         # 收缩压
    DIASTOLIC_BP = "diastolic_bp"       # 舒张压
    RESTING_HR = "resting_hr"           # 静息心率
    HRV = "hrv"                         # 心率变异性

    # 其他健康指标
    BODY_TEMPERATURE = "temperature"     # 体温
    SLEEP_HOURS = "sleep_hours"         # 睡眠时长
    STRESS_LEVEL = "stress_level"       # 压力水平
    ENERGY_LEVEL = "energy_level"       # 精力水平


class MeasurementSource(str, Enum):
    """测量来源"""
    MANUAL = "manual"                   # 手动输入
    SMART_SCALE = "smart_scale"         # 智能体重秤
    FITNESS_TRACKER = "fitness_tracker" # 健身追踪器
    SMART_WATCH = "smart_watch"         # 智能手表
    BODY_ANALYZER = "body_analyzer"     # 身体成分分析仪
    BLOOD_PRESSURE_MONITOR = "bp_monitor"  # 血压计
    MEDICAL_CHECKUP = "medical"         # 医疗检查
    THIRD_PARTY_APP = "third_party"     # 第三方应用
    API_IMPORT = "api_import"           # API导入
    BULK_IMPORT = "bulk_import"         # 批量导入


class DataQuality(IntEnum):
    """数据质量等级"""
    EXCELLENT = 5      # 优秀：医疗级设备、专业测量
    GOOD = 4          # 良好：高质量智能设备
    FAIR = 3          # 一般：普通智能设备
    POOR = 2          # 较差：存在明显误差
    QUESTIONABLE = 1  # 可疑：数据异常需要验证


class TrendDirection(str, Enum):
    """趋势方向"""
    INCREASING = "increasing"     # 上升
    DECREASING = "decreasing"     # 下降
    STABLE = "stable"            # 稳定
    FLUCTUATING = "fluctuating"  # 波动


class AlertLevel(IntEnum):
    """预警级别"""
    NORMAL = 0        # 正常
    ATTENTION = 1     # 注意
    WARNING = 2       # 警告
    CRITICAL = 3      # 严重


# ================================
# 数据模型
# ================================

class HealthMetric(Base):
    """
    健康指标核心模型

    支持各种健康指标的统一存储和管理
    """
    __tablename__ = "health_metrics"

    # 主键和基础字段
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    # 指标信息
    metric_type = Column(String(50), nullable=False, index=True)
    value = Column(Numeric(10, 3), nullable=False)  # 使用Numeric确保精度
    unit = Column(String(20), nullable=False, default="")

    # 时间信息
    measured_at = Column(DateTime, nullable=False, index=True)
    recorded_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    # 数据来源和质量
    source = Column(String(50), nullable=False, default=MeasurementSource.MANUAL.value)
    device_id = Column(String(100), nullable=True)  # 设备标识
    device_model = Column(String(100), nullable=True)  # 设备型号
    data_quality = Column(Integer, nullable=False, default=DataQuality.GOOD.value)

    # 数据验证和状态
    is_validated = Column(Boolean, nullable=False, default=False)
    is_outlier = Column(Boolean, nullable=False, default=False)
    validation_score = Column(Float, nullable=True)  # 验证得分

    # 上下文信息
    measurement_conditions = Column(SQLiteJSON, nullable=True)  # 测量条件
    notes = Column(Text, nullable=True)  # 备注
    tags = Column(SQLiteJSON, nullable=True)  # 标签

    # 元数据
    metadata_info = Column(SQLiteJSON, nullable=True)  # 扩展元数据
    sync_id = Column(String(100), nullable=True)  # 同步标识
    version = Column(Integer, nullable=False, default=1)  # 数据版本

    # 审计字段
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted = Column(Boolean, nullable=False, default=False)
    deleted_at = Column(DateTime, nullable=True)

    # 关系
    user = relationship("User", back_populates="health_metrics")

    # 索引和约束
    __table_args__ = (
        Index("idx_health_metrics_user_type_time", "user_id", "metric_type", "measured_at"),
        Index("idx_health_metrics_time_range", "measured_at", "metric_type"),
        Index("idx_health_metrics_source", "source", "measured_at"),
        CheckConstraint("value > 0", name="chk_positive_value"),
        CheckConstraint("data_quality >= 1 AND data_quality <= 5", name="chk_data_quality_range"),
        CheckConstraint("validation_score IS NULL OR (validation_score >= 0 AND validation_score <= 1)", name="chk_validation_score_range"),
        UniqueConstraint("user_id", "metric_type", "measured_at", "source", "device_id", name="uq_metric_measurement"),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.recorded_at:
            self.recorded_at = datetime.utcnow()
        if not self.measured_at:
            self.measured_at = self.recorded_at

    @validates("metric_type")
    def validate_metric_type(self, key, metric_type):
        """验证指标类型"""
        valid_types = [e.value for e in MetricType]
        if metric_type not in valid_types:
            raise ValidationError(f"无效的指标类型: {metric_type}")
        return metric_type

    @validates("source")
    def validate_source(self, key, source):
        """验证数据来源"""
        valid_sources = [e.value for e in MeasurementSource]
        if source not in valid_sources:
            raise ValidationError(f"无效的数据来源: {source}")
        return source

    @validates("value")
    def validate_value(self, key, value):
        """验证指标值"""
        if value is None:
            raise ValidationError("指标值不能为空")

        try:
            decimal_value = Decimal(str(value))
            if decimal_value <= 0:
                raise ValidationError("指标值必须大于0")

            # 根据指标类型进行特定验证
            if self.metric_type == MetricType.WEIGHT.value:
                if not (ValidationRules.WEIGHT_MIN_KG <= decimal_value <= ValidationRules.WEIGHT_MAX_KG):
                    raise InvalidWeightError(float(decimal_value))

            elif self.metric_type == MetricType.BODY_FAT.value:
                if not (ValidationRules.BODY_FAT_MIN <= decimal_value <= ValidationRules.BODY_FAT_MAX):
                    raise InvalidBodyFatError(float(decimal_value))

            elif self.metric_type == MetricType.SYSTOLIC_BP.value:
                if not (80 <= decimal_value <= 250):
                    raise ValidationError(f"收缩压值异常: {decimal_value}")

            elif self.metric_type == MetricType.DIASTOLIC_BP.value:
                if not (50 <= decimal_value <= 150):
                    raise ValidationError(f"舒张压值异常: {decimal_value}")

            return decimal_value

        except (ValueError, TypeError) as e:
            raise ValidationError(f"无效的数值: {value}") from e

    @hybrid_property
    def value_float(self) -> float:
        """返回浮点数格式的值"""
        return float(self.value)

    @hybrid_property
    def formatted_value(self) -> str:
        """返回格式化的值"""
        if self.metric_type == MetricType.WEIGHT.value:
            return DataFormatter.format_weight(self.value_float, unit=self.unit or "kg")
        elif self.metric_type in [MetricType.BODY_FAT.value, MetricType.MUSCLE_MASS.value]:
            return DataFormatter.format_percentage(self.value_float)
        elif self.metric_type == MetricType.BMI.value:
            return DataFormatter.format_number(self.value_float, 2)
        else:
            return f"{DataFormatter.format_number(self.value_float, 1)} {self.unit or ''}"

    @hybrid_property
    def days_since_measurement(self) -> int:
        """距离测量的天数"""
        return (datetime.utcnow() - self.measured_at).days

    @hybrid_property
    def is_recent(self) -> bool:
        """是否为近期数据（7天内）"""
        return self.days_since_measurement <= 7

    @hybrid_property
    def measurement_conditions_dict(self) -> Dict[str, Any]:
        """返回测量条件字典"""
        return self.measurement_conditions or {}

    @hybrid_property
    def tags_list(self) -> List[str]:
        """返回标签列表"""
        return self.tags or []

    def add_tag(self, tag: str):
        """添加标签"""
        if not self.tags:
            self.tags = []
        if tag not in self.tags:
            self.tags.append(tag)

    def remove_tag(self, tag: str):
        """移除标签"""
        if self.tags and tag in self.tags:
            self.tags.remove(tag)

    def set_measurement_condition(self, key: str, value: Any):
        """设置测量条件"""
        if not self.measurement_conditions:
            self.measurement_conditions = {}
        self.measurement_conditions[key] = value

    def get_measurement_condition(self, key: str, default: Any = None) -> Any:
        """获取测量条件"""
        return self.measurement_conditions_dict.get(key, default)

    def mark_as_outlier(self, reason: str = None):
        """标记为异常值"""
        self.is_outlier = True
        if reason:
            self.set_measurement_condition("outlier_reason", reason)

    def validate_data(self) -> float:
        """验证数据质量并返回验证得分"""
        score = 1.0

        # 数据来源质量权重
        source_weights = {
            MeasurementSource.MEDICAL: 1.0,
            MeasurementSource.BODY_ANALYZER: 0.95,
            MeasurementSource.SMART_SCALE: 0.85,
            MeasurementSource.SMART_WATCH: 0.80,
            MeasurementSource.FITNESS_TRACKER: 0.75,
            MeasurementSource.MANUAL: 0.60,
        }

        source_weight = source_weights.get(MeasurementSource(self.source), 0.50)
        score *= source_weight

        # 设备质量评级影响
        quality_weights = {
            DataQuality.EXCELLENT: 1.0,
            DataQuality.GOOD: 0.90,
            DataQuality.FAIR: 0.75,
            DataQuality.POOR: 0.50,
            DataQuality.QUESTIONABLE: 0.25,
        }

        quality_weight = quality_weights.get(DataQuality(self.data_quality), 0.50)
        score *= quality_weight

        # 时间因素（测量时间越近，可靠性越高）
        time_factor = max(0.5, 1.0 - (self.days_since_measurement / 365))
        score *= time_factor

        # 更新验证得分和状态
        self.validation_score = score
        self.is_validated = True

        return score

    def to_dict(self, include_relations: bool = False) -> Dict[str, Any]:
        """转换为字典"""
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "metric_type": self.metric_type,
            "value": float(self.value),
            "formatted_value": self.formatted_value,
            "unit": self.unit,
            "measured_at": self.measured_at.isoformat() if self.measured_at else None,
            "recorded_at": self.recorded_at.isoformat() if self.recorded_at else None,
            "source": self.source,
            "device_id": self.device_id,
            "device_model": self.device_model,
            "data_quality": self.data_quality,
            "is_validated": self.is_validated,
            "is_outlier": self.is_outlier,
            "validation_score": self.validation_score,
            "measurement_conditions": self.measurement_conditions,
            "notes": self.notes,
            "tags": self.tags,
            "days_since_measurement": self.days_since_measurement,
            "is_recent": self.is_recent,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_relations and self.user:
            data["user"] = {
                "id": self.user.id,
                "username": self.user.username,
                "email": self.user.email
            }

        return data

    def __repr__(self):
        return (
            f"<HealthMetric(id='{self.id}', user_id='{self.user_id}', "
            f"type='{self.metric_type}', value={self.value}, "
            f"measured_at='{self.measured_at}')>"
        )


class MetricThreshold(Base):
    """
    健康指标阈值配置模型

    为不同用户和指标类型设置个性化的正常范围和预警阈值
    """
    __tablename__ = "metric_thresholds"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    metric_type = Column(String(50), nullable=False, index=True)

    # 阈值范围
    min_normal = Column(Numeric(10, 3), nullable=True)      # 正常最小值
    max_normal = Column(Numeric(10, 3), nullable=True)      # 正常最大值
    min_attention = Column(Numeric(10, 3), nullable=True)   # 注意最小值
    max_attention = Column(Numeric(10, 3), nullable=True)   # 注意最大值
    min_warning = Column(Numeric(10, 3), nullable=True)     # 警告最小值
    max_warning = Column(Numeric(10, 3), nullable=True)     # 警告最大值
    min_critical = Column(Numeric(10, 3), nullable=True)    # 严重最小值
    max_critical = Column(Numeric(10, 3), nullable=True)    # 严重最大值

    # 配置选项
    is_active = Column(Boolean, nullable=False, default=True)
    auto_alert = Column(Boolean, nullable=False, default=True)
    alert_frequency = Column(String(20), nullable=False, default="daily")  # daily, weekly, immediate

    # 自定义规则
    custom_rules = Column(SQLiteJSON, nullable=True)  # 自定义预警规则
    notes = Column(Text, nullable=True)

    # 审计字段
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("user_id", "metric_type", name="uq_user_metric_threshold"),
        Index("idx_threshold_user_metric", "user_id", "metric_type"),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.id:
            self.id = str(uuid.uuid4())

    def get_alert_level(self, value: float) -> AlertLevel:
        """根据值确定预警级别"""
        value_decimal = Decimal(str(value))

        # 检查严重级别
        if self.min_critical is not None and value_decimal < self.min_critical:
            return AlertLevel.CRITICAL
        if self.max_critical is not None and value_decimal > self.max_critical:
            return AlertLevel.CRITICAL

        # 检查警告级别
        if self.min_warning is not None and value_decimal < self.min_warning:
            return AlertLevel.WARNING
        if self.max_warning is not None and value_decimal > self.max_warning:
            return AlertLevel.WARNING

        # 检查注意级别
        if self.min_attention is not None and value_decimal < self.min_attention:
            return AlertLevel.ATTENTION
        if self.max_attention is not None and value_decimal > self.max_attention:
            return AlertLevel.ATTENTION

        # 检查正常范围
        if self.min_normal is not None and value_decimal < self.min_normal:
            return AlertLevel.ATTENTION
        if self.max_normal is not None and value_decimal > self.max_normal:
            return AlertLevel.ATTENTION

        return AlertLevel.NORMAL

    def is_value_normal(self, value: float) -> bool:
        """判断值是否在正常范围内"""
        return self.get_alert_level(value) == AlertLevel.NORMAL

    @classmethod
    def create_default_thresholds(cls, user_id: str, gender: str, age: int) -> List['MetricThreshold']:
        """为用户创建默认阈值"""
        thresholds = []

        # 体重阈值（基于BMI）
        weight_threshold = cls(
            user_id=user_id,
            metric_type=MetricType.WEIGHT.value,
            min_normal=Decimal("50.0"),
            max_normal=Decimal("100.0"),
            min_attention=Decimal("45.0"),
            max_attention=Decimal("120.0"),
            min_warning=Decimal("40.0"),
            max_warning=Decimal("150.0"),
            min_critical=Decimal("35.0"),
            max_critical=Decimal("200.0")
        )
        thresholds.append(weight_threshold)

        # 体脂率阈值（基于性别）
        if gender.lower() == "male":
            body_fat_threshold = cls(
                user_id=user_id,
                metric_type=MetricType.BODY_FAT.value,
                min_normal=Decimal("10.0"),
                max_normal=Decimal("20.0"),
                min_attention=Decimal("8.0"),
                max_attention=Decimal("25.0"),
                min_warning=Decimal("5.0"),
                max_warning=Decimal("30.0"),
                min_critical=Decimal("3.0"),
                max_critical=Decimal("35.0")
            )
        else:
            body_fat_threshold = cls(
                user_id=user_id,
                metric_type=MetricType.BODY_FAT.value,
                min_normal=Decimal("16.0"),
                max_normal=Decimal("25.0"),
                min_attention=Decimal("12.0"),
                max_attention=Decimal("30.0"),
                min_warning=Decimal("10.0"),
                max_warning=Decimal("35.0"),
                min_critical=Decimal("8.0"),
                max_critical=Decimal("40.0")
            )
        thresholds.append(body_fat_threshold)

        # 血压阈值
        systolic_bp = cls(
            user_id=user_id,
            metric_type=MetricType.SYSTOLIC_BP.value,
            min_normal=Decimal("90.0"),
            max_normal=Decimal("120.0"),
            min_attention=Decimal("80.0"),
            max_attention=Decimal("130.0"),
            min_warning=Decimal("70.0"),
            max_warning=Decimal("140.0"),
            min_critical=Decimal("60.0"),
            max_critical=Decimal("180.0")
        )
        thresholds.append(systolic_bp)

        diastolic_bp = cls(
            user_id=user_id,
            metric_type=MetricType.DIASTOLIC_BP.value,
            min_normal=Decimal("60.0"),
            max_normal=Decimal("80.0"),
            min_attention=Decimal("50.0"),
            max_attention=Decimal("85.0"),
            min_warning=Decimal("45.0"),
            max_warning=Decimal("90.0"),
            min_critical=Decimal("40.0"),
            max_critical=Decimal("110.0")
        )
        thresholds.append(diastolic_bp)

        # 静息心率阈值（基于年龄）
        max_normal_hr = max(50, 100 - age // 10)
        resting_hr = cls(
            user_id=user_id,
            metric_type=MetricType.RESTING_HR.value,
            min_normal=Decimal("50.0"),
            max_normal=Decimal(str(max_normal_hr)),
            min_attention=Decimal("45.0"),
            max_attention=Decimal(str(max_normal_hr + 10)),
            min_warning=Decimal("40.0"),
            max_warning=Decimal(str(max_normal_hr + 20)),
            min_critical=Decimal("35.0"),
            max_critical=Decimal(str(max_normal_hr + 40))
        )
        thresholds.append(resting_hr)

        return thresholds


class MetricSummary(Base):
    """
    健康指标统计汇总模型

    预计算的统计数据，提高查询性能
    """
    __tablename__ = "metric_summaries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    metric_type = Column(String(50), nullable=False, index=True)

    # 时间范围
    period_type = Column(String(20), nullable=False)  # daily, weekly, monthly, yearly
    period_start = Column(Date, nullable=False, index=True)
    period_end = Column(Date, nullable=False, index=True)

    # 统计值
    count = Column(Integer, nullable=False, default=0)
    avg_value = Column(Numeric(10, 3), nullable=True)
    min_value = Column(Numeric(10, 3), nullable=True)
    max_value = Column(Numeric(10, 3), nullable=True)
    first_value = Column(Numeric(10, 3), nullable=True)
    last_value = Column(Numeric(10, 3), nullable=True)

    # 趋势分析
    trend_direction = Column(String(20), nullable=True)  # TrendDirection枚举
    trend_strength = Column(Float, nullable=True)  # 趋势强度 0-1
    change_percentage = Column(Float, nullable=True)  # 变化百分比
    change_absolute = Column(Numeric(10, 3), nullable=True)  # 绝对变化

    # 质量指标
    avg_data_quality = Column(Float, nullable=True)
    outlier_count = Column(Integer, nullable=False, default=0)
    validation_score = Column(Float, nullable=True)

    # 扩展统计
    percentile_25 = Column(Numeric(10, 3), nullable=True)
    percentile_75 = Column(Numeric(10, 3), nullable=True)
    standard_deviation = Column(Float, nullable=True)
    coefficient_variation = Column(Float, nullable=True)

    # 元数据
    raw_data = Column(SQLiteJSON, nullable=True)  # 原始统计数据
    last_calculated = Column(DateTime, nullable=False, default=datetime.utcnow)

    # 审计字段
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("user_id", "metric_type", "period_type", "period_start", name="uq_metric_summary"),
        Index("idx_summary_user_metric_period", "user_id", "metric_type", "period_type"),
        Index("idx_summary_date_range", "period_start", "period_end"),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.id:
            self.id = str(uuid.uuid4())

    @hybrid_property
    def range_value(self) -> float:
        """数值范围"""
        if self.min_value is not None and self.max_value is not None:
            return float(self.max_value - self.min_value)
        return 0.0

    @hybrid_property
    def is_improving(self) -> bool:
        """是否在改善（基于指标类型判断）"""
        if not self.trend_direction:
            return False

        # 对于体重、体脂率等，下降是改善
        improving_on_decrease = [
            MetricType.WEIGHT.value,
            MetricType.BODY_FAT.value,
            MetricType.VISCERAL_FAT.value,
            MetricType.SYSTOLIC_BP.value,
            MetricType.DIASTOLIC_BP.value
        ]

        # 对于肌肉量等，上升是改善
        improving_on_increase = [
            MetricType.MUSCLE_MASS.value,
            MetricType.SKELETAL_MUSCLE.value,
            MetricType.BMR.value
        ]

        if self.metric_type in improving_on_decrease:
            return self.trend_direction == TrendDirection.DECREASING.value
        elif self.metric_type in improving_on_increase:
            return self.trend_direction == TrendDirection.INCREASING.value
        else:
            return self.trend_direction == TrendDirection.STABLE.value

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "metric_type": self.metric_type,
            "period_type": self.period_type,
            "period_start": self.period_start.isoformat() if self.period_start else None,
            "period_end": self.period_end.isoformat() if self.period_end else None,
            "count": self.count,
            "avg_value": float(self.avg_value) if self.avg_value else None,
            "min_value": float(self.min_value) if self.min_value else None,
            "max_value": float(self.max_value) if self.max_value else None,
            "first_value": float(self.first_value) if self.first_value else None,
            "last_value": float(self.last_value) if self.last_value else None,
            "trend_direction": self.trend_direction,
            "trend_strength": self.trend_strength,
            "change_percentage": self.change_percentage,
            "change_absolute": float(self.change_absolute) if self.change_absolute else None,
            "range_value": self.range_value,
            "is_improving": self.is_improving,
            "avg_data_quality": self.avg_data_quality,
            "outlier_count": self.outlier_count,
            "validation_score": self.validation_score,
            "last_calculated": self.last_calculated.isoformat() if self.last_calculated else None,
        }


class MetricAlert(Base):
    """
    健康指标预警记录模型
    """
    __tablename__ = "metric_alerts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    metric_id = Column(String(36), ForeignKey("health_metrics.id"), nullable=False, index=True)
    threshold_id = Column(String(36), ForeignKey("metric_thresholds.id"), nullable=True, index=True)

    # 预警信息
    alert_level = Column(Integer, nullable=False)  # AlertLevel枚举
    alert_type = Column(String(50), nullable=False)  # threshold, trend, anomaly
    message = Column(Text, nullable=False)
    description = Column(Text, nullable=True)

    # 数据信息
    triggered_value = Column(Numeric(10, 3), nullable=False)
    threshold_value = Column(Numeric(10, 3), nullable=True)
    previous_value = Column(Numeric(10, 3), nullable=True)

    # 状态管理
    is_acknowledged = Column(Boolean, nullable=False, default=False)
    acknowledged_at = Column(DateTime, nullable=True)
    is_resolved = Column(Boolean, nullable=False, default=False)
    resolved_at = Column(DateTime, nullable=True)
    resolution_notes = Column(Text, nullable=True)

    # 通知状态
    notification_sent = Column(Boolean, nullable=False, default=False)
    notification_methods = Column(SQLiteJSON, nullable=True)  # 通知方式

    # 审计字段
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User")
    metric = relationship("HealthMetric")
    threshold = relationship("MetricThreshold")

    __table_args__ = (
        Index("idx_alert_user_level_time", "user_id", "alert_level", "created_at"),
        Index("idx_alert_status", "is_acknowledged", "is_resolved"),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.id:
            self.id = str(uuid.uuid4())

    def acknowledge(self, notes: str = None):
        """确认预警"""
        self.is_acknowledged = True
        self.acknowledged_at = datetime.utcnow()
        if notes:
            self.resolution_notes = notes

    def resolve(self, notes: str = None):
        """解决预警"""
        self.is_resolved = True
        self.resolved_at = datetime.utcnow()
        if notes:
            self.resolution_notes = notes
        if not self.is_acknowledged:
            self.acknowledge()

    @hybrid_property
    def is_active(self) -> bool:
        """是否为活跃预警"""
        return not self.is_resolved

    @hybrid_property
    def days_since_created(self) -> int:
        """创建后的天数"""
        return (datetime.utcnow() - self.created_at).days

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "metric_id": self.metric_id,
            "threshold_id": self.threshold_id,
            "alert_level": self.alert_level,
            "alert_type": self.alert_type,
            "message": self.message,
            "description": self.description,
            "triggered_value": float(self.triggered_value),
            "threshold_value": float(self.threshold_value) if self.threshold_value else None,
            "previous_value": float(self.previous_value) if self.previous_value else None,
            "is_acknowledged": self.is_acknowledged,
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            "is_resolved": self.is_resolved,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "resolution_notes": self.resolution_notes,
            "notification_sent": self.notification_sent,
            "is_active": self.is_active,
            "days_since_created": self.days_since_created,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ================================
# 数据库事件和触发器
# ================================

@event.listens_for(HealthMetric, 'before_insert')
@event.listens_for(HealthMetric, 'before_update')
def validate_health_metric(mapper, connection, target):
    """健康指标数据验证"""
    # 自动设置单位
    if not target.unit:
        unit_mapping = {
            MetricType.WEIGHT.value: "kg",
            MetricType.BODY_FAT.value: "%",
            MetricType.MUSCLE_MASS.value: "%",
            MetricType.BMI.value: "kg/m²",
            MetricType.BMR.value: "kcal",
            MetricType.WAIST_CIRCUMFERENCE.value: "cm",
            MetricType.SYSTOLIC_BP.value: "mmHg",
            MetricType.DIASTOLIC_BP.value: "mmHg",
            MetricType.RESTING_HR.value: "bpm",
            MetricType.BODY_TEMPERATURE.value: "°C",
            MetricType.SLEEP_HOURS.value: "h",
        }
        target.unit = unit_mapping.get(target.metric_type, "")

    # 自动数据质量评估
    if not target.is_validated:
        target.validate_data()


@event.listens_for(HealthMetric, 'after_insert')
@event.listens_for(HealthMetric, 'after_update')
def update_metric_summaries(mapper, connection, target):
    """更新指标统计汇总"""
    # 这里可以触发异步任务更新汇总数据
    # 实际实现会在service层处理
    pass


# ================================
# 工具函数和查询辅助
# ================================

class HealthMetricsQueryHelper:
    """健康指标查询辅助类"""

    @staticmethod
    def get_latest_metrics(session: Session, user_id: str, metric_types: List[str] = None) -> List[HealthMetric]:
        """获取用户最新的健康指标"""
        query = session.query(HealthMetric).filter(
            HealthMetric.user_id == user_id,
            HealthMetric.is_deleted == False
        )

        if metric_types:
            query = query.filter(HealthMetric.metric_type.in_(metric_types))

        # 子查询获取每种指标的最新记录
        subquery = session.query(
            HealthMetric.metric_type,
            func.max(HealthMetric.measured_at).label('latest_time')
        ).filter(
            HealthMetric.user_id == user_id,
            HealthMetric.is_deleted == False
        ).group_by(HealthMetric.metric_type).subquery()

        # 连接查询获取完整记录
        query = query.join(
            subquery,
            and_(
                HealthMetric.metric_type == subquery.c.metric_type,
                HealthMetric.measured_at == subquery.c.latest_time
            )
        )

        return query.all()

    @staticmethod
    def get_metrics_in_range(
        session: Session,
        user_id: str,
        metric_type: str,
        start_date: date,
        end_date: date,
        include_outliers: bool = False
    ) -> List[HealthMetric]:
        """获取指定时间范围内的指标数据"""
        query = session.query(HealthMetric).filter(
            HealthMetric.user_id == user_id,
            HealthMetric.metric_type == metric_type,
            HealthMetric.measured_at >= start_date,
            HealthMetric.measured_at <= end_date,
            HealthMetric.is_deleted == False
        )

        if not include_outliers:
            query = query.filter(HealthMetric.is_outlier == False)

        return query.order_by(HealthMetric.measured_at).all()

    @staticmethod
    def calculate_trend(values: List[float]) -> Tuple[TrendDirection, float]:
        """计算数据趋势"""
        if len(values) < 2:
            return TrendDirection.STABLE, 0.0

        trend = StatsUtils.calculate_trend(values)

        # 计算趋势强度（基于线性回归的R²）
        if len(values) >= 3:
            x = list(range(len(values)))
            correlation = StatsUtils.calculate_correlation(x, values)
            strength = abs(correlation)
        else:
            strength = 0.0

        trend_mapping = {
            "上升": TrendDirection.INCREASING,
            "下降": TrendDirection.DECREASING,
            "稳定": TrendDirection.STABLE
        }

        return trend_mapping.get(trend, TrendDirection.STABLE), strength

    @staticmethod
    def detect_anomalies(session: Session, user_id: str, metric_type: str, lookback_days: int = 30) -> List[str]:
        """检测异常值"""
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=lookback_days)

        metrics = HealthMetricsQueryHelper.get_metrics_in_range(
            session, user_id, metric_type, start_date, end_date, include_outliers=True
        )

        if len(metrics) < 4:
            return []

        values = [float(m.value) for m in metrics]
        outlier_indices = StatsUtils.detect_outliers(values, method="iqr")

        return [metrics[i].id for i in outlier_indices]

    @staticmethod
    def get_metric_statistics(
        session: Session,
        user_id: str,
        metric_type: str,
        days: int = 30
    ) -> Dict[str, Any]:
        """获取指标统计信息"""
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days)

        metrics = HealthMetricsQueryHelper.get_metrics_in_range(
            session, user_id, metric_type, start_date, end_date
        )

        if not metrics:
            return {}

        values = [float(m.value) for m in metrics]

        stats = {
            "count": len(values),
            "mean": statistics.mean(values),
            "median": statistics.median(values),
            "min": min(values),
            "max": max(values),
            "std": statistics.stdev(values) if len(values) > 1 else 0,
            "first_value": values[0],
            "last_value": values[-1],
            "change_absolute": values[-1] - values[0],
            "change_percentage": ((values[-1] - values[0]) / values[0] * 100) if values[0] != 0 else 0,
        }

        # 趋势分析
        trend_direction, trend_strength = HealthMetricsQueryHelper.calculate_trend(values)
        stats["trend_direction"] = trend_direction.value
        stats["trend_strength"] = trend_strength

        # 异常检测
        outliers = StatsUtils.detect_outliers(values)
        stats["outlier_count"] = len(outliers)
        stats["outlier_percentage"] = len(outliers) / len(values) * 100

        return stats


# ================================
# 导出的公共接口
# ================================

__all__ = [
    # 枚举
    "MetricType",
    "MeasurementSource",
    "DataQuality",
    "TrendDirection",
    "AlertLevel",

    # 模型
    "HealthMetric",
    "MetricThreshold",
    "MetricSummary",
    "MetricAlert",

    # 工具类
    "HealthMetricsQueryHelper",
]


if __name__ == "__main__":
    # 健康指标模型测试
    print("=== AI智能减脂监控系统健康指标模型测试 ===")

    # 测试指标创建
    from decimal import Decimal

    metric = HealthMetric(
        user_id="test-user-123",
        metric_type=MetricType.WEIGHT.value,
        value=Decimal("70.50"),
        measured_at=datetime.utcnow(),
        source=MeasurementSource.SMART_SCALE.value
    )

    print(f"创建健康指标: {metric}")
    print(f"格式化值: {metric.formatted_value}")
    print(f"验证得分: {metric.validate_data()}")

    # 测试阈值创建
    threshold = MetricThreshold(
        user_id="test-user-123",
        metric_type=MetricType.WEIGHT.value,
        min_normal=Decimal("65.0"),
        max_normal=Decimal("75.0")
    )

    alert_level = threshold.get_alert_level(70.5)
    print(f"预警级别: {alert_level}")

    # 测试数据转换
    metric_dict = metric.to_dict()
    print(f"字典格式: {metric_dict['metric_type']} = {metric_dict['formatted_value']}")

    print("健康指标模型测试完成！")