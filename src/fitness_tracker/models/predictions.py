"""
AI智能减脂监控系统 - AI预测结果数据模型系统
文件位置: src/fitness_tracker/models/predictions.py

功能特性:
- AI预测结果的完整数据模型
- 体重变化趋势预测存储和管理
- TDEE智能计算结果记录
- 身体成分变化预测追踪
- 训练效果预期分析存储
- 营养需求动态预测管理
- 目标达成时间预估记录
- 模型准确性追踪和评估
- 预测置信度和不确定性量化
- 个性化建议生成和存储
- 预测模型版本管理
- 历史预测结果对比分析
- 预测性能监控和优化
"""

import uuid
import json
import logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple
from decimal import Decimal
from enum import Enum
from dataclasses import dataclass, field, asdict

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Date, Boolean,
    Text, JSON, ForeignKey, Index, CheckConstraint, UniqueConstraint,
    DECIMAL, LargeBinary
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, validates, Session
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.sql import func
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

# 导入核心模块
try:
    from ..core.exceptions import ValidationError, DatabaseError, AIModelError
    from ..core.constants import ValidationRules, ErrorCode
    from ..core.utils import DataFormatter, DateTimeUtils, StatsUtils
    from .database import Base, get_session
    from .user import User
except ImportError:
    # 开发时的相对导入
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
    from core.exceptions import ValidationError, DatabaseError, AIModelError
    from core.constants import ValidationRules, ErrorCode
    from core.utils import DataFormatter, DateTimeUtils, StatsUtils


# 配置日志
logger = logging.getLogger(__name__)


# ================================
# 枚举类型定义
# ================================

class PredictionType(Enum):
    """预测类型枚举"""
    WEIGHT_TREND = "weight_trend"              # 体重趋势预测
    TDEE_CALCULATION = "tdee_calculation"      # TDEE计算预测
    BODY_COMPOSITION = "body_composition"      # 身体成分预测
    TRAINING_EFFECT = "training_effect"        # 训练效果预测
    NUTRITION_NEEDS = "nutrition_needs"        # 营养需求预测
    GOAL_TIMELINE = "goal_timeline"            # 目标达成时间预测
    PLATEAU_DETECTION = "plateau_detection"    # 平台期检测
    METABOLIC_ADAPTATION = "metabolic_adaptation"  # 代谢适应预测
    HEALTH_RISK = "health_risk"                # 健康风险评估
    PERFORMANCE_PREDICTION = "performance_prediction"  # 运动表现预测


class PredictionStatus(Enum):
    """预测状态枚举"""
    PENDING = "pending"          # 待生成
    PROCESSING = "processing"    # 计算中
    COMPLETED = "completed"      # 已完成
    VERIFIED = "verified"        # 已验证
    OUTDATED = "outdated"        # 已过期
    FAILED = "failed"            # 生成失败


class ConfidenceLevel(Enum):
    """置信度级别枚举"""
    VERY_LOW = "very_low"        # 非常低 (<0.5)
    LOW = "low"                  # 低 (0.5-0.6)
    MODERATE = "moderate"        # 中等 (0.6-0.75)
    HIGH = "high"                # 高 (0.75-0.9)
    VERY_HIGH = "very_high"      # 非常高 (>0.9)


class ModelVersion(Enum):
    """模型版本枚举"""
    V1_0 = "v1.0"
    V1_1 = "v1.1"
    V2_0 = "v2.0"
    V2_1 = "v2.1"
    LATEST = "latest"


# ================================
# 预测相关数据类
# ================================

@dataclass
class PredictionMetrics:
    """预测指标数据类"""
    accuracy: float                    # 准确性
    precision: float                   # 精确度
    recall: float                      # 召回率
    f1_score: Optional[float] = None   # F1分数
    mse: Optional[float] = None        # 均方误差
    mae: Optional[float] = None        # 平均绝对误差
    r2_score: Optional[float] = None   # R²分数

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


@dataclass
class UncertaintyEstimate:
    """不确定性估计数据类"""
    standard_error: float              # 标准误差
    confidence_interval_lower: float  # 置信区间下限
    confidence_interval_upper: float  # 置信区间上限
    prediction_interval_lower: Optional[float] = None  # 预测区间下限
    prediction_interval_upper: Optional[float] = None  # 预测区间上限

    def get_interval_width(self) -> float:
        """获取置信区间宽度"""
        return self.confidence_interval_upper - self.confidence_interval_lower

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


@dataclass
class FeatureImportance:
    """特征重要性数据类"""
    feature_name: str
    importance_score: float
    rank: int
    description: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


# ================================
# 主预测模型
# ================================

class Prediction(Base):
    """
    AI预测结果主模型
    存储各种AI预测的核心结果和元数据
    """
    __tablename__ = 'predictions'

    # 基础字段
    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)

    # 预测基本信息
    prediction_type = Column(String(50), nullable=False, index=True)
    prediction_name = Column(String(200), nullable=False)
    description = Column(Text)

    # 时间信息
    created_at = Column(DateTime, nullable=False, default=datetime.now, index=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    prediction_date = Column(Date, nullable=False, index=True)  # 预测针对的日期
    valid_until = Column(DateTime, nullable=True)  # 预测有效期

    # 预测状态和置信度
    status = Column(String(20), nullable=False, default=PredictionStatus.PENDING.value)
    confidence_score = Column(DECIMAL(4, 3), nullable=True)  # 置信分数 0.000-1.000
    confidence_level = Column(String(20), nullable=True)

    # 模型信息
    model_name = Column(String(100), nullable=False)
    model_version = Column(String(20), nullable=False, default=ModelVersion.LATEST.value)
    algorithm_type = Column(String(50), nullable=True)  # 算法类型

    # 预测结果（主要结果）
    predicted_value = Column(DECIMAL(12, 4), nullable=True)  # 主要预测值
    predicted_value_unit = Column(String(20), nullable=True)  # 单位
    predicted_values = Column(SQLiteJSON, nullable=True)  # 多个预测值（JSON格式）

    # 不确定性估计
    uncertainty_data = Column(SQLiteJSON, nullable=True)  # 不确定性估计数据

    # 输入数据快照
    input_data = Column(SQLiteJSON, nullable=False)  # 预测时使用的输入数据
    data_sources = Column(SQLiteJSON, nullable=True)  # 数据来源信息

    # 预测性能指标
    metrics = Column(SQLiteJSON, nullable=True)  # 预测指标
    feature_importance = Column(SQLiteJSON, nullable=True)  # 特征重要性

    # 业务字段
    is_active = Column(Boolean, nullable=False, default=True)
    priority = Column(Integer, nullable=False, default=0)  # 优先级
    tags = Column(SQLiteJSON, nullable=True)  # 标签
    metadata = Column(SQLiteJSON, nullable=True)  # 其他元数据

    # 关系
    user = relationship("User", back_populates="predictions")
    validations = relationship("PredictionValidation", back_populates="prediction", cascade="all, delete-orphan")
    comparisons = relationship("PredictionComparison", back_populates="base_prediction", cascade="all, delete-orphan")

    # 表约束
    __table_args__ = (
        Index('ix_predictions_user_type_date', 'user_id', 'prediction_type', 'prediction_date'),
        Index('ix_predictions_status_created', 'status', 'created_at'),
        Index('ix_predictions_model_version', 'model_name', 'model_version'),
        CheckConstraint('confidence_score >= 0 AND confidence_score <= 1', name='ck_confidence_score_range'),
        CheckConstraint('priority >= 0 AND priority <= 100', name='ck_priority_range'),
        UniqueConstraint('user_id', 'prediction_type', 'prediction_date', 'model_name',
                        name='uq_user_prediction_unique'),
    )

    def __init__(self, **kwargs):
        """初始化预测记录"""
        super().__init__(**kwargs)
        if not self.uuid:
            self.uuid = str(uuid.uuid4())
        if not self.prediction_date:
            self.prediction_date = date.today()

    @validates('prediction_type')
    def validate_prediction_type(self, key, prediction_type):
        """验证预测类型"""
        valid_types = [t.value for t in PredictionType]
        if prediction_type not in valid_types:
            raise ValidationError(f"无效的预测类型: {prediction_type}")
        return prediction_type

    @validates('status')
    def validate_status(self, key, status):
        """验证预测状态"""
        valid_statuses = [s.value for s in PredictionStatus]
        if status not in valid_statuses:
            raise ValidationError(f"无效的预测状态: {status}")
        return status

    @validates('confidence_score')
    def validate_confidence_score(self, key, confidence_score):
        """验证置信度分数"""
        if confidence_score is not None:
            if not 0 <= confidence_score <= 1:
                raise ValidationError(f"置信度分数必须在0-1之间: {confidence_score}")
        return confidence_score

    @validates('model_version')
    def validate_model_version(self, key, model_version):
        """验证模型版本"""
        if model_version:
            valid_versions = [v.value for v in ModelVersion]
            if model_version not in valid_versions and not model_version.startswith(('v', 'V')):
                raise ValidationError(f"无效的模型版本格式: {model_version}")
        return model_version

    @hybrid_property
    def is_expired(self) -> bool:
        """检查预测是否过期"""
        if self.valid_until:
            return datetime.now() > self.valid_until
        return False

    @hybrid_property
    def days_until_expiry(self) -> Optional[int]:
        """距离过期的天数"""
        if self.valid_until:
            delta = self.valid_until - datetime.now()
            return max(0, delta.days)
        return None

    @hybrid_property
    def confidence_level_enum(self) -> Optional[ConfidenceLevel]:
        """获取置信度级别枚举"""
        if self.confidence_score is None:
            return None

        score = float(self.confidence_score)
        if score < 0.5:
            return ConfidenceLevel.VERY_LOW
        elif score < 0.6:
            return ConfidenceLevel.LOW
        elif score < 0.75:
            return ConfidenceLevel.MODERATE
        elif score < 0.9:
            return ConfidenceLevel.HIGH
        else:
            return ConfidenceLevel.VERY_HIGH

    def get_uncertainty_estimate(self) -> Optional[UncertaintyEstimate]:
        """获取不确定性估计"""
        if not self.uncertainty_data:
            return None

        try:
            return UncertaintyEstimate(**self.uncertainty_data)
        except Exception as e:
            logger.warning(f"无法解析不确定性数据: {e}")
            return None

    def set_uncertainty_estimate(self, uncertainty: UncertaintyEstimate):
        """设置不确定性估计"""
        self.uncertainty_data = uncertainty.to_dict()

    def get_prediction_metrics(self) -> Optional[PredictionMetrics]:
        """获取预测指标"""
        if not self.metrics:
            return None

        try:
            return PredictionMetrics(**self.metrics)
        except Exception as e:
            logger.warning(f"无法解析预测指标: {e}")
            return None

    def set_prediction_metrics(self, metrics: PredictionMetrics):
        """设置预测指标"""
        self.metrics = metrics.to_dict()

    def get_feature_importance_list(self) -> List[FeatureImportance]:
        """获取特征重要性列表"""
        if not self.feature_importance:
            return []

        try:
            return [FeatureImportance(**item) for item in self.feature_importance]
        except Exception as e:
            logger.warning(f"无法解析特征重要性数据: {e}")
            return []

    def set_feature_importance_list(self, importance_list: List[FeatureImportance]):
        """设置特征重要性列表"""
        self.feature_importance = [item.to_dict() for item in importance_list]

    def update_confidence_level(self):
        """更新置信度级别"""
        if self.confidence_score is not None:
            level = self.confidence_level_enum
            self.confidence_level = level.value if level else None

    def mark_as_expired(self):
        """标记为过期"""
        self.status = PredictionStatus.OUTDATED.value
        self.is_active = False
        self.updated_at = datetime.now()

    def extend_validity(self, days: int):
        """延长有效期"""
        if self.valid_until:
            self.valid_until += timedelta(days=days)
        else:
            self.valid_until = datetime.now() + timedelta(days=days)
        self.updated_at = datetime.now()

    def get_formatted_result(self) -> str:
        """获取格式化的预测结果"""
        if self.predicted_value is None:
            return "N/A"

        value = float(self.predicted_value)
        unit = self.predicted_value_unit or ""

        if self.prediction_type == PredictionType.WEIGHT_TREND.value:
            return DataFormatter.format_weight(value)
        elif self.prediction_type == PredictionType.TDEE_CALCULATION.value:
            return DataFormatter.format_calories(value)
        elif self.prediction_type == PredictionType.BODY_COMPOSITION.value:
            return DataFormatter.format_percentage(value)
        else:
            return f"{DataFormatter.format_number(value, 2)}{unit}"

    def to_dict(self, include_relationships: bool = False) -> Dict[str, Any]:
        """转换为字典格式"""
        data = {
            'id': self.id,
            'uuid': self.uuid,
            'user_id': self.user_id,
            'prediction_type': self.prediction_type,
            'prediction_name': self.prediction_name,
            'description': self.description,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'prediction_date': self.prediction_date.isoformat() if self.prediction_date else None,
            'valid_until': self.valid_until.isoformat() if self.valid_until else None,
            'status': self.status,
            'confidence_score': float(self.confidence_score) if self.confidence_score else None,
            'confidence_level': self.confidence_level,
            'model_name': self.model_name,
            'model_version': self.model_version,
            'algorithm_type': self.algorithm_type,
            'predicted_value': float(self.predicted_value) if self.predicted_value else None,
            'predicted_value_unit': self.predicted_value_unit,
            'predicted_values': self.predicted_values,
            'uncertainty_data': self.uncertainty_data,
            'input_data': self.input_data,
            'data_sources': self.data_sources,
            'metrics': self.metrics,
            'feature_importance': self.feature_importance,
            'is_active': self.is_active,
            'priority': self.priority,
            'tags': self.tags,
            'metadata': self.metadata,
            'is_expired': self.is_expired,
            'days_until_expiry': self.days_until_expiry,
            'formatted_result': self.get_formatted_result(),
        }

        if include_relationships:
            data['validations'] = [v.to_dict() for v in self.validations]
            data['comparisons'] = [c.to_dict() for c in self.comparisons]

        return data

    def __repr__(self):
        return (f"<Prediction(id={self.id}, type={self.prediction_type}, "
                f"value={self.predicted_value}, confidence={self.confidence_score})>")


# ================================
# 预测验证模型
# ================================

class PredictionValidation(Base):
    """
    预测验证结果模型
    存储预测结果与实际结果的对比验证
    """
    __tablename__ = 'prediction_validations'

    # 基础字段
    id = Column(Integer, primary_key=True, autoincrement=True)
    prediction_id = Column(Integer, ForeignKey('predictions.id'), nullable=False)

    # 验证信息
    validation_date = Column(Date, nullable=False, index=True)
    actual_value = Column(DECIMAL(12, 4), nullable=False)
    actual_value_unit = Column(String(20), nullable=True)

    # 误差分析
    absolute_error = Column(DECIMAL(12, 4), nullable=True)
    relative_error = Column(DECIMAL(8, 4), nullable=True)  # 相对误差百分比
    squared_error = Column(DECIMAL(12, 4), nullable=True)

    # 验证结果
    is_within_confidence_interval = Column(Boolean, nullable=True)
    accuracy_grade = Column(String(20), nullable=True)  # A, B, C, D, F

    # 元数据
    data_source = Column(String(100), nullable=True)  # 实际数据来源
    validator_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    # 关系
    prediction = relationship("Prediction", back_populates="validations")

    # 表约束
    __table_args__ = (
        Index('ix_validation_date_prediction', 'validation_date', 'prediction_id'),
        UniqueConstraint('prediction_id', 'validation_date', name='uq_prediction_validation_date'),
    )

    def __init__(self, **kwargs):
        """初始化验证记录"""
        super().__init__(**kwargs)
        self._calculate_errors()

    def _calculate_errors(self):
        """计算各种误差指标"""
        if self.prediction and self.prediction.predicted_value and self.actual_value:
            predicted = float(self.prediction.predicted_value)
            actual = float(self.actual_value)

            # 绝对误差
            self.absolute_error = abs(predicted - actual)

            # 相对误差百分比
            if actual != 0:
                self.relative_error = abs((predicted - actual) / actual) * 100

            # 平方误差
            self.squared_error = (predicted - actual) ** 2

            # 检查是否在置信区间内
            uncertainty = self.prediction.get_uncertainty_estimate()
            if uncertainty:
                self.is_within_confidence_interval = (
                    uncertainty.confidence_interval_lower <= actual <= uncertainty.confidence_interval_upper
                )

            # 评估准确性等级
            self._assign_accuracy_grade()

    def _assign_accuracy_grade(self):
        """分配准确性等级"""
        if self.relative_error is None:
            return

        error_pct = float(self.relative_error)

        if error_pct <= 2:
            self.accuracy_grade = "A"  # 优秀
        elif error_pct <= 5:
            self.accuracy_grade = "B"  # 良好
        elif error_pct <= 10:
            self.accuracy_grade = "C"  # 一般
        elif error_pct <= 20:
            self.accuracy_grade = "D"  # 较差
        else:
            self.accuracy_grade = "F"  # 失败

    @validates('actual_value')
    def validate_actual_value(self, key, actual_value):
        """验证实际值"""
        if actual_value is not None:
            if self.prediction and self.prediction.prediction_type == PredictionType.WEIGHT_TREND.value:
                if not (ValidationRules.WEIGHT_MIN_KG <= actual_value <= ValidationRules.WEIGHT_MAX_KG):
                    raise ValidationError(f"实际体重值超出范围: {actual_value}")
        return actual_value

    @hybrid_property
    def error_percentage(self) -> Optional[float]:
        """获取误差百分比"""
        return float(self.relative_error) if self.relative_error else None

    @hybrid_property
    def is_accurate(self) -> bool:
        """判断预测是否准确（相对误差<10%）"""
        return self.error_percentage is not None and self.error_percentage <= 10.0

    def get_accuracy_description(self) -> str:
        """获取准确性描述"""
        grade_descriptions = {
            "A": "优秀 (误差≤2%)",
            "B": "良好 (误差≤5%)",
            "C": "一般 (误差≤10%)",
            "D": "较差 (误差≤20%)",
            "F": "失败 (误差>20%)"
        }
        return grade_descriptions.get(self.accuracy_grade, "未评估")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'prediction_id': self.prediction_id,
            'validation_date': self.validation_date.isoformat() if self.validation_date else None,
            'actual_value': float(self.actual_value) if self.actual_value else None,
            'actual_value_unit': self.actual_value_unit,
            'absolute_error': float(self.absolute_error) if self.absolute_error else None,
            'relative_error': float(self.relative_error) if self.relative_error else None,
            'squared_error': float(self.squared_error) if self.squared_error else None,
            'is_within_confidence_interval': self.is_within_confidence_interval,
            'accuracy_grade': self.accuracy_grade,
            'accuracy_description': self.get_accuracy_description(),
            'data_source': self.data_source,
            'validator_notes': self.validator_notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_accurate': self.is_accurate,
            'error_percentage': self.error_percentage,
        }

    def __repr__(self):
        return (f"<PredictionValidation(id={self.id}, prediction_id={self.prediction_id}, "
                f"error={self.relative_error}%, grade={self.accuracy_grade})>")


# ================================
# 预测对比模型
# ================================

class PredictionComparison(Base):
    """
    预测对比分析模型
    存储不同模型或版本间的预测对比结果
    """
    __tablename__ = 'prediction_comparisons'

    # 基础字段
    id = Column(Integer, primary_key=True, autoincrement=True)
    base_prediction_id = Column(Integer, ForeignKey('predictions.id'), nullable=False)
    comparison_prediction_id = Column(Integer, ForeignKey('predictions.id'), nullable=False)

    # 对比信息
    comparison_type = Column(String(50), nullable=False)  # model_version, algorithm, time_series
    comparison_date = Column(Date, nullable=False, default=date.today)

    # 对比结果
    value_difference = Column(DECIMAL(12, 4), nullable=True)
    percentage_difference = Column(DECIMAL(8, 4), nullable=True)
    confidence_difference = Column(DECIMAL(4, 3), nullable=True)

    # 统计指标
    statistical_significance = Column(Boolean, nullable=True)
    p_value = Column(DECIMAL(10, 8), nullable=True)
    effect_size = Column(DECIMAL(8, 4), nullable=True)

    # 优劣评估
    better_prediction_id = Column(Integer, ForeignKey('predictions.id'), nullable=True)
    improvement_score = Column(DECIMAL(6, 3), nullable=True)  # -100 to +100

    # 元数据
    comparison_notes = Column(Text, nullable=True)
    analysis_metadata = Column(SQLiteJSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    # 关系
    base_prediction = relationship("Prediction", foreign_keys=[base_prediction_id], back_populates="comparisons")
    comparison_prediction = relationship("Prediction", foreign_keys=[comparison_prediction_id])
    better_prediction = relationship("Prediction", foreign_keys=[better_prediction_id])

    # 表约束
    __table_args__ = (
        Index('ix_comparison_predictions', 'base_prediction_id', 'comparison_prediction_id'),
        CheckConstraint('base_prediction_id != comparison_prediction_id', name='ck_different_predictions'),
        CheckConstraint('improvement_score >= -100 AND improvement_score <= 100', name='ck_improvement_score_range'),
        UniqueConstraint('base_prediction_id', 'comparison_prediction_id', 'comparison_type',
                        name='uq_prediction_comparison'),
    )

    def __init__(self, **kwargs):
        """初始化对比记录"""
        super().__init__(**kwargs)
        self._calculate_differences()

    def _calculate_differences(self):
        """计算预测差异"""
        if (self.base_prediction and self.comparison_prediction and
            self.base_prediction.predicted_value and self.comparison_prediction.predicted_value):

            base_value = float(self.base_prediction.predicted_value)
            comp_value = float(self.comparison_prediction.predicted_value)

            # 数值差异
            self.value_difference = comp_value - base_value

            # 百分比差异
            if base_value != 0:
                self.percentage_difference = ((comp_value - base_value) / base_value) * 100

            # 置信度差异
            if (self.base_prediction.confidence_score and
                self.comparison_prediction.confidence_score):
                self.confidence_difference = (
                    self.comparison_prediction.confidence_score -
                    self.base_prediction.confidence_score
                )

    def determine_better_prediction(self):
        """确定更好的预测"""
        if not (self.base_prediction and self.comparison_prediction):
            return

        base_score = self._calculate_prediction_score(self.base_prediction)
        comp_score = self._calculate_prediction_score(self.comparison_prediction)

        if comp_score > base_score:
            self.better_prediction_id = self.comparison_prediction_id
            self.improvement_score = ((comp_score - base_score) / base_score) * 100
        else:
            self.better_prediction_id = self.base_prediction_id
            self.improvement_score = ((base_score - comp_score) / comp_score) * 100

    def _calculate_prediction_score(self, prediction: Prediction) -> float:
        """计算预测评分"""
        score = 0.0

        # 置信度分数权重50%
        if prediction.confidence_score:
            score += float(prediction.confidence_score) * 50

        # 模型版本分数权重20%
        version_scores = {
            ModelVersion.V1_0.value: 10,
            ModelVersion.V1_1.value: 15,
            ModelVersion.V2_0.value: 20,
            ModelVersion.V2_1.value: 20,
            ModelVersion.LATEST.value: 20
        }
        score += version_scores.get(prediction.model_version, 10)

        # 特征重要性数量权重15%
        if prediction.feature_importance:
            feature_count = len(prediction.get_feature_importance_list())
            score += min(feature_count * 2, 15)

        # 预测指标权重15%
        metrics = prediction.get_prediction_metrics()
        if metrics:
            if metrics.accuracy:
                score += metrics.accuracy * 15

        return score

    @hybrid_property
    def is_significant_improvement(self) -> bool:
        """判断是否有显著改进"""
        return (self.improvement_score is not None and
                self.improvement_score >= 5.0 and
                (self.statistical_significance is None or self.statistical_significance))

    @hybrid_property
    def improvement_category(self) -> str:
        """改进类别"""
        if self.improvement_score is None:
            return "未评估"

        score = float(self.improvement_score)
        if score >= 20:
            return "显著改进"
        elif score >= 10:
            return "中等改进"
        elif score >= 5:
            return "轻微改进"
        elif score >= -5:
            return "基本相当"
        elif score >= -10:
            return "轻微退步"
        elif score >= -20:
            return "中等退步"
        else:
            return "显著退步"

    def get_comparison_summary(self) -> Dict[str, Any]:
        """获取对比摘要"""
        return {
            'comparison_type': self.comparison_type,
            'value_difference': float(self.value_difference) if self.value_difference else None,
            'percentage_difference': float(self.percentage_difference) if self.percentage_difference else None,
            'confidence_difference': float(self.confidence_difference) if self.confidence_difference else None,
            'better_model': self.better_prediction.model_name if self.better_prediction else None,
            'improvement_score': float(self.improvement_score) if self.improvement_score else None,
            'improvement_category': self.improvement_category,
            'is_significant': self.is_significant_improvement,
        }

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'base_prediction_id': self.base_prediction_id,
            'comparison_prediction_id': self.comparison_prediction_id,
            'comparison_type': self.comparison_type,
            'comparison_date': self.comparison_date.isoformat() if self.comparison_date else None,
            'value_difference': float(self.value_difference) if self.value_difference else None,
            'percentage_difference': float(self.percentage_difference) if self.percentage_difference else None,
            'confidence_difference': float(self.confidence_difference) if self.confidence_difference else None,
            'statistical_significance': self.statistical_significance,
            'p_value': float(self.p_value) if self.p_value else None,
            'effect_size': float(self.effect_size) if self.effect_size else None,
            'better_prediction_id': self.better_prediction_id,
            'improvement_score': float(self.improvement_score) if self.improvement_score else None,
            'improvement_category': self.improvement_category,
            'is_significant_improvement': self.is_significant_improvement,
            'comparison_notes': self.comparison_notes,
            'analysis_metadata': self.analysis_metadata,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'summary': self.get_comparison_summary(),
        }

    def __repr__(self):
        return (f"<PredictionComparison(id={self.id}, base={self.base_prediction_id}, "
                f"comp={self.comparison_prediction_id}, improvement={self.improvement_score}%)>")


# ================================
# 预测模型性能跟踪
# ================================

class ModelPerformance(Base):
    """
    预测模型性能跟踪模型
    存储和监控各个AI模型的长期性能表现
    """
    __tablename__ = 'model_performance'

    # 基础字段
    id = Column(Integer, primary_key=True, autoincrement=True)
    model_name = Column(String(100), nullable=False, index=True)
    model_version = Column(String(20), nullable=False)
    prediction_type = Column(String(50), nullable=False)

    # 统计期间
    evaluation_start_date = Column(Date, nullable=False)
    evaluation_end_date = Column(Date, nullable=False)

    # 基本统计
    total_predictions = Column(Integer, nullable=False, default=0)
    validated_predictions = Column(Integer, nullable=False, default=0)
    successful_predictions = Column(Integer, nullable=False, default=0)

    # 性能指标
    overall_accuracy = Column(DECIMAL(5, 4), nullable=True)  # 总体准确率
    mean_absolute_error = Column(DECIMAL(12, 4), nullable=True)
    mean_squared_error = Column(DECIMAL(12, 4), nullable=True)
    root_mean_squared_error = Column(DECIMAL(12, 4), nullable=True)
    r_squared = Column(DECIMAL(5, 4), nullable=True)

    # 置信度分析
    avg_confidence_score = Column(DECIMAL(4, 3), nullable=True)
    confidence_accuracy_correlation = Column(DECIMAL(5, 4), nullable=True)

    # 错误分析
    systematic_bias = Column(DECIMAL(12, 4), nullable=True)  # 系统性偏差
    error_variance = Column(DECIMAL(12, 4), nullable=True)  # 误差方差
    outlier_count = Column(Integer, nullable=False, default=0)

    # 趋势分析
    performance_trend = Column(String(20), nullable=True)  # improving, stable, declining
    trend_slope = Column(DECIMAL(8, 4), nullable=True)

    # 详细分析数据
    accuracy_by_confidence = Column(SQLiteJSON, nullable=True)  # 按置信度分组的准确率
    error_distribution = Column(SQLiteJSON, nullable=True)  # 误差分布数据
    feature_stability = Column(SQLiteJSON, nullable=True)  # 特征稳定性分析

    # 元数据
    last_updated = Column(DateTime, nullable=False, default=datetime.now)
    analysis_notes = Column(Text, nullable=True)

    # 表约束
    __table_args__ = (
        Index('ix_model_performance_lookup', 'model_name', 'model_version', 'prediction_type'),
        Index('ix_model_performance_period', 'evaluation_start_date', 'evaluation_end_date'),
        CheckConstraint('total_predictions >= 0', name='ck_total_predictions_positive'),
        CheckConstraint('validated_predictions <= total_predictions', name='ck_validated_le_total'),
        CheckConstraint('successful_predictions <= validated_predictions', name='ck_successful_le_validated'),
        CheckConstraint('overall_accuracy >= 0 AND overall_accuracy <= 1', name='ck_accuracy_range'),
        UniqueConstraint('model_name', 'model_version', 'prediction_type',
                        'evaluation_start_date', 'evaluation_end_date',
                        name='uq_model_performance_period'),
    )

    @validates('performance_trend')
    def validate_performance_trend(self, key, trend):
        """验证性能趋势"""
        if trend and trend not in ['improving', 'stable', 'declining']:
            raise ValidationError(f"无效的性能趋势: {trend}")
        return trend

    @hybrid_property
    def validation_rate(self) -> Optional[float]:
        """获取验证率"""
        if self.total_predictions > 0:
            return self.validated_predictions / self.total_predictions
        return None

    @hybrid_property
    def success_rate(self) -> Optional[float]:
        """获取成功率"""
        if self.validated_predictions > 0:
            return self.successful_predictions / self.validated_predictions
        return None

    @hybrid_property
    def model_quality_score(self) -> Optional[float]:
        """计算模型质量评分"""
        if not self.overall_accuracy:
            return None

        score = float(self.overall_accuracy) * 100

        # 置信度准确性加成
        if self.confidence_accuracy_correlation:
            corr = float(self.confidence_accuracy_correlation)
            if corr > 0.5:
                score += (corr - 0.5) * 20  # 最多加10分

        # 系统性偏差扣分
        if self.systematic_bias:
            bias = abs(float(self.systematic_bias))
            score -= min(bias * 10, 20)  # 最多扣20分

        # 成功率加成
        if self.success_rate:
            score += (self.success_rate - 0.8) * 25  # 成功率>80%时加分

        return max(0, min(100, score))

    def get_performance_grade(self) -> str:
        """获取性能等级"""
        score = self.model_quality_score
        if score is None:
            return "N/A"

        if score >= 90:
            return "A+"
        elif score >= 85:
            return "A"
        elif score >= 80:
            return "B+"
        elif score >= 75:
            return "B"
        elif score >= 70:
            return "C+"
        elif score >= 65:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"

    def update_performance_trend(self):
        """更新性能趋势"""
        # 这里应该基于历史数据计算趋势
        # 简化实现，实际应该查询历史记录
        if self.trend_slope is not None:
            slope = float(self.trend_slope)
            if slope > 0.01:
                self.performance_trend = "improving"
            elif slope < -0.01:
                self.performance_trend = "declining"
            else:
                self.performance_trend = "stable"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'model_name': self.model_name,
            'model_version': self.model_version,
            'prediction_type': self.prediction_type,
            'evaluation_period': {
                'start_date': self.evaluation_start_date.isoformat() if self.evaluation_start_date else None,
                'end_date': self.evaluation_end_date.isoformat() if self.evaluation_end_date else None,
            },
            'statistics': {
                'total_predictions': self.total_predictions,
                'validated_predictions': self.validated_predictions,
                'successful_predictions': self.successful_predictions,
                'validation_rate': self.validation_rate,
                'success_rate': self.success_rate,
            },
            'performance_metrics': {
                'overall_accuracy': float(self.overall_accuracy) if self.overall_accuracy else None,
                'mean_absolute_error': float(self.mean_absolute_error) if self.mean_absolute_error else None,
                'mean_squared_error': float(self.mean_squared_error) if self.mean_squared_error else None,
                'root_mean_squared_error': float(self.root_mean_squared_error) if self.root_mean_squared_error else None,
                'r_squared': float(self.r_squared) if self.r_squared else None,
            },
            'confidence_analysis': {
                'avg_confidence_score': float(self.avg_confidence_score) if self.avg_confidence_score else None,
                'confidence_accuracy_correlation': float(self.confidence_accuracy_correlation) if self.confidence_accuracy_correlation else None,
            },
            'error_analysis': {
                'systematic_bias': float(self.systematic_bias) if self.systematic_bias else None,
                'error_variance': float(self.error_variance) if self.error_variance else None,
                'outlier_count': self.outlier_count,
            },
            'trend_analysis': {
                'performance_trend': self.performance_trend,
                'trend_slope': float(self.trend_slope) if self.trend_slope else None,
            },
            'quality_assessment': {
                'quality_score': self.model_quality_score,
                'performance_grade': self.get_performance_grade(),
            },
            'detailed_analysis': {
                'accuracy_by_confidence': self.accuracy_by_confidence,
                'error_distribution': self.error_distribution,
                'feature_stability': self.feature_stability,
            },
            'metadata': {
                'last_updated': self.last_updated.isoformat() if self.last_updated else None,
                'analysis_notes': self.analysis_notes,
            }
        }

    def __repr__(self):
        return (f"<ModelPerformance(id={self.id}, model={self.model_name} v{self.model_version}, "
                f"accuracy={self.overall_accuracy}, grade={self.get_performance_grade()})>")


# ================================
# 导出所有模型类
# ================================

__all__ = [
    # 枚举类型
    'PredictionType',
    'PredictionStatus',
    'ConfidenceLevel',
    'ModelVersion',

    # 数据类
    'PredictionMetrics',
    'UncertaintyEstimate',
    'FeatureImportance',

    # 主要模型类
    'Prediction',
    'PredictionValidation',
    'PredictionComparison',
    'ModelPerformance',
]


if __name__ == "__main__":
    # 模型测试
    print("=== AI智能减脂监控系统 - 预测模型测试 ===")

    # 测试预测类型枚举
    print("预测类型:")
    for pred_type in PredictionType:
        print(f"  {pred_type.value}")

    # 测试置信度级别
    print("\n置信度级别:")
    for level in ConfidenceLevel:
        print(f"  {level.value}")

    # 测试数据类
    print("\n测试不确定性估计:")
    uncertainty = UncertaintyEstimate(
        standard_error=0.5,
        confidence_interval_lower=68.5,
        confidence_interval_upper=71.5
    )
    print(f"  置信区间宽度: {uncertainty.get_interval_width()}")

    print("\n预测模型系统测试完成！")