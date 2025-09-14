"""
AI智能减脂监控系统 - 身体成分分析AI模型系统
文件位置: src/fitness_tracker/ai/body_composition.py

功能特性:
- 多种身体成分计算方法的智能集成
- 体脂率、肌肉量、内脏脂肪的精确分析
- 基于多维数据的机器学习预测模型
- 身体成分变化趋势分析和预测
- 肌肉增长和脂肪减少的分离式建模
- 水分滞留和糖原储备影响的智能分析
- 个体化身体成分目标设定和跟踪
- 与其他AI模型的协同分析系统
- 身体成分健康风险评估和预警
- 高精度的身体重组预测算法
"""

import numpy as np
import pandas as pd
import logging
import pickle
import json
import warnings
from datetime import datetime, timedelta, date
from typing import Dict, List, Tuple, Optional, Any, Union, NamedTuple
from dataclasses import dataclass, field, asdict
from pathlib import Path
from enum import Enum
import math
import statistics

# 机器学习库
try:
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.linear_model import Ridge, ElasticNet
    from sklearn.preprocessing import StandardScaler, MinMaxScaler
    from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    from sklearn.pipeline import Pipeline
    from sklearn.compose import ColumnTransformer
    from sklearn.feature_selection import SelectKBest, f_regression
    import joblib
except ImportError as e:
    print(f"Warning: Machine learning libraries not available: {e}")

# 导入项目模块
try:
    from .base_model import BaseAIModel, ModelMetrics, PredictionResult
    from ..core import (
        settings, FitnessCalculator, DataFormatter, DateTimeUtils,
        ValidationError, AIModelError, CacheUtils
    )
    from ..core.constants import BodyMetrics, ValidationRules, NutritionConstants
except ImportError:
    # 开发时的相对导入
    print("Warning: Using relative imports for development")


# ================================
# 数据结构定义
# ================================

class BodyCompositionMethod(Enum):
    """身体成分分析方法枚举"""
    US_NAVY = "us_navy"                    # 美国海军公式
    DEXA_SIMULATION = "dexa_simulation"    # DEXA扫描模拟
    BIA_ANALYSIS = "bia_analysis"          # 生物电阻抗分析
    SKINFOLD_7SITE = "skinfold_7site"     # 7点皮褶厚度法
    YMCA_FORMULA = "ymca_formula"          # YMCA公式
    BOER_FORMULA = "boer_formula"          # Boer公式（瘦体重）
    AI_ENSEMBLE = "ai_ensemble"            # AI集成模型
    HYBRID_METHOD = "hybrid_method"        # 混合方法


@dataclass
class BodyMeasurements:
    """身体测量数据"""
    # 基础测量
    weight_kg: float
    height_cm: float
    age: int
    gender: str  # "male" or "female"

    # 围度测量
    waist_cm: Optional[float] = None
    hip_cm: Optional[float] = None
    neck_cm: Optional[float] = None
    chest_cm: Optional[float] = None
    arm_cm: Optional[float] = None
    thigh_cm: Optional[float] = None
    forearm_cm: Optional[float] = None

    # 皮褶厚度测量 (mm)
    tricep_skinfold: Optional[float] = None
    bicep_skinfold: Optional[float] = None
    subscapular_skinfold: Optional[float] = None
    suprailiac_skinfold: Optional[float] = None
    abdominal_skinfold: Optional[float] = None
    thigh_skinfold: Optional[float] = None
    chest_skinfold: Optional[float] = None

    # 生物电阻抗数据
    impedance_ohm: Optional[float] = None
    reactance_ohm: Optional[float] = None
    phase_angle: Optional[float] = None

    # 其他数据
    activity_level: str = "moderate"
    measurement_date: date = field(default_factory=date.today)
    measurement_time: str = "morning"  # morning, evening
    hydration_status: str = "normal"   # dehydrated, normal, overhydrated

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = asdict(self)
        result['measurement_date'] = self.measurement_date.isoformat()
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BodyMeasurements':
        """从字典创建实例"""
        if 'measurement_date' in data and isinstance(data['measurement_date'], str):
            data['measurement_date'] = date.fromisoformat(data['measurement_date'])
        return cls(**data)


@dataclass
class BodyCompositionResult:
    """身体成分分析结果"""
    # 主要成分
    body_fat_percentage: float
    lean_body_mass_kg: float
    fat_mass_kg: float
    muscle_mass_kg: float

    # 详细成分
    bone_mass_kg: Optional[float] = None
    water_percentage: Optional[float] = None
    protein_percentage: Optional[float] = None
    mineral_percentage: Optional[float] = None

    # 分布分析
    visceral_fat_level: Optional[int] = None
    subcutaneous_fat_kg: Optional[float] = None
    trunk_fat_percentage: Optional[float] = None
    limb_fat_percentage: Optional[float] = None

    # 健康指标
    metabolic_age: Optional[int] = None
    basal_metabolic_rate: Optional[float] = None

    # 分析元数据
    method_used: BodyCompositionMethod = BodyCompositionMethod.AI_ENSEMBLE
    confidence_score: float = 0.0
    measurement_date: date = field(default_factory=date.today)
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = asdict(self)
        result['method_used'] = self.method_used.value
        result['measurement_date'] = self.measurement_date.isoformat()
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BodyCompositionResult':
        """从字典创建实例"""
        if 'method_used' in data and isinstance(data['method_used'], str):
            data['method_used'] = BodyCompositionMethod(data['method_used'])
        if 'measurement_date' in data and isinstance(data['measurement_date'], str):
            data['measurement_date'] = date.fromisoformat(data['measurement_date'])
        return cls(**data)


@dataclass
class BodyCompositionTrend:
    """身体成分变化趋势"""
    # 时间范围
    start_date: date
    end_date: date

    # 变化量
    fat_change_kg: float
    muscle_change_kg: float
    weight_change_kg: float
    body_fat_change_pct: float

    # 变化率 (per week)
    fat_loss_rate: float
    muscle_gain_rate: float

    # 趋势方向
    fat_trend: str  # "decreasing", "stable", "increasing"
    muscle_trend: str
    overall_trend: str  # "recomposition", "cutting", "bulking", "maintenance"

    # 质量评估
    trend_quality: str  # "excellent", "good", "fair", "poor"
    sustainability_score: float  # 0-1

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = asdict(self)
        result['start_date'] = self.start_date.isoformat()
        result['end_date'] = self.end_date.isoformat()
        return result


class BodyCompositionGoal(NamedTuple):
    """身体成分目标"""
    target_body_fat_pct: float
    target_muscle_mass_kg: float
    target_weight_kg: float
    timeline_weeks: int
    priority: str  # "fat_loss", "muscle_gain", "recomposition"


# ================================
# 身体成分计算方法库
# ================================

class BodyCompositionCalculators:
    """身体成分计算方法集合"""

    @staticmethod
    def us_navy_method(measurements: BodyMeasurements) -> Dict[str, float]:
        """
        美国海军公式计算体脂率

        Args:
            measurements: 身体测量数据

        Returns:
            计算结果字典
        """
        if not all([measurements.waist_cm, measurements.neck_cm]):
            raise ValidationError("海军公式需要腰围和颈围数据")

        gender = measurements.gender.lower()

        if gender == "male":
            # 男性公式
            body_fat_pct = (
                495 / (1.0324 - 0.19077 * math.log10(measurements.waist_cm - measurements.neck_cm) +
                       0.15456 * math.log10(measurements.height_cm)) - 450
            )
        else:
            # 女性公式，需要臀围
            if not measurements.hip_cm:
                raise ValidationError("女性海军公式需要臀围数据")

            body_fat_pct = (
                495 / (1.29579 - 0.35004 * math.log10(measurements.waist_cm + measurements.hip_cm - measurements.neck_cm) +
                       0.22100 * math.log10(measurements.height_cm)) - 450
            )

        body_fat_pct = max(0, body_fat_pct)
        fat_mass_kg = measurements.weight_kg * (body_fat_pct / 100)
        lean_mass_kg = measurements.weight_kg - fat_mass_kg

        return {
            "body_fat_percentage": round(body_fat_pct, 2),
            "fat_mass_kg": round(fat_mass_kg, 2),
            "lean_body_mass_kg": round(lean_mass_kg, 2)
        }

    @staticmethod
    def dexa_simulation_method(measurements: BodyMeasurements) -> Dict[str, float]:
        """
        DEXA扫描模拟算法

        基于多项研究数据建立的模拟DEXA结果的算法
        """
        # 基础参数
        age_factor = 0.002 * measurements.age
        gender_factor = 0.05 if measurements.gender.lower() == "female" else 0.0

        # BMI影响
        bmi = measurements.weight_kg / (measurements.height_cm / 100) ** 2
        bmi_factor = 0.008 * (bmi - 22) if bmi > 22 else 0.004 * (bmi - 22)

        # 如果有围度数据，使用更精确的算法
        if measurements.waist_cm and measurements.neck_cm:
            waist_height_ratio = measurements.waist_cm / measurements.height_cm
            base_body_fat = 15 + gender_factor * 100 + age_factor * 100
            body_fat_pct = base_body_fat + 300 * waist_height_ratio - 50
        else:
            # 仅基于BMI和基础参数
            body_fat_pct = -20 + 1.2 * bmi + 12 * gender_factor + 0.3 * measurements.age

        # 限制合理范围
        if measurements.gender.lower() == "male":
            body_fat_pct = max(3, min(50, body_fat_pct))
        else:
            body_fat_pct = max(10, min(55, body_fat_pct))

        fat_mass_kg = measurements.weight_kg * (body_fat_pct / 100)
        lean_mass_kg = measurements.weight_kg - fat_mass_kg

        # 估算肌肉量（约占瘦体重的75-80%）
        muscle_mass_kg = lean_mass_kg * 0.78

        # 估算骨量（约占体重的12-15%）
        bone_mass_kg = measurements.weight_kg * (0.14 if measurements.gender.lower() == "male" else 0.12)

        return {
            "body_fat_percentage": round(body_fat_pct, 2),
            "fat_mass_kg": round(fat_mass_kg, 2),
            "lean_body_mass_kg": round(lean_mass_kg, 2),
            "muscle_mass_kg": round(muscle_mass_kg, 2),
            "bone_mass_kg": round(bone_mass_kg, 2)
        }

    @staticmethod
    def bia_analysis_method(measurements: BodyMeasurements) -> Dict[str, float]:
        """
        生物电阻抗分析 (BIA) 算法

        基于电阻抗、身高、体重等数据的身体成分分析
        """
        if not measurements.impedance_ohm:
            raise ValidationError("BIA分析需要阻抗数据")

        height_m = measurements.height_cm / 100

        # Kyle公式计算瘦体重
        if measurements.gender.lower() == "male":
            lean_mass_kg = (
                -4.104 +
                (0.518 * (height_m ** 2 / measurements.impedance_ohm)) +
                (0.231 * measurements.weight_kg) +
                (0.130 * measurements.age)
            )
        else:
            lean_mass_kg = (
                -9.529 +
                (0.646 * (height_m ** 2 / measurements.impedance_ohm)) +
                (0.111 * measurements.weight_kg) +
                (0.079 * measurements.age)
            )

        fat_mass_kg = measurements.weight_kg - lean_mass_kg
        body_fat_pct = (fat_mass_kg / measurements.weight_kg) * 100

        # 估算水分含量（瘦体重的73%）
        water_pct = (lean_mass_kg * 0.73 / measurements.weight_kg) * 100

        # 相角影响细胞质量评估
        cell_quality = "good"
        if measurements.phase_angle:
            if measurements.phase_angle < 4.0:
                cell_quality = "poor"
            elif measurements.phase_angle > 7.0:
                cell_quality = "excellent"

        return {
            "body_fat_percentage": round(body_fat_pct, 2),
            "fat_mass_kg": round(fat_mass_kg, 2),
            "lean_body_mass_kg": round(lean_mass_kg, 2),
            "water_percentage": round(water_pct, 2),
            "cell_quality": cell_quality
        }

    @staticmethod
    def skinfold_7site_method(measurements: BodyMeasurements) -> Dict[str, float]:
        """
        7点皮褶厚度法计算体脂率

        使用Jackson & Pollock 7点位法
        """
        required_skinfolds = [
            measurements.chest_skinfold,
            measurements.tricep_skinfold,
            measurements.subscapular_skinfold,
            measurements.suprailiac_skinfold,
            measurements.abdominal_skinfold,
            measurements.thigh_skinfold
        ]

        # 检查是否有足够的皮褶厚度数据
        available_skinfolds = [sf for sf in required_skinfolds if sf is not None]

        if len(available_skinfolds) < 4:
            raise ValidationError("皮褶厚度法至少需要4个测量点数据")

        # 计算皮褶厚度总和
        skinfold_sum = sum(available_skinfolds)

        # Jackson & Pollock 公式
        if measurements.gender.lower() == "male":
            # 男性7点法
            body_density = (
                1.112 -
                0.00043499 * skinfold_sum +
                0.00000055 * (skinfold_sum ** 2) -
                0.00028826 * measurements.age
            )
        else:
            # 女性7点法
            body_density = (
                1.097 -
                0.00046971 * skinfold_sum +
                0.00000056 * (skinfold_sum ** 2) -
                0.00012828 * measurements.age
            )

        # Siri公式转换为体脂率
        body_fat_pct = ((4.95 / body_density) - 4.50) * 100

        fat_mass_kg = measurements.weight_kg * (body_fat_pct / 100)
        lean_mass_kg = measurements.weight_kg - fat_mass_kg

        return {
            "body_fat_percentage": round(body_fat_pct, 2),
            "fat_mass_kg": round(fat_mass_kg, 2),
            "lean_body_mass_kg": round(lean_mass_kg, 2),
            "measurement_points": len(available_skinfolds)
        }


# ================================
# 身体成分AI模型
# ================================

class BodyCompositionAI(BaseAIModel):
    """身体成分分析AI模型"""

    def __init__(self, model_name: str = "body_composition_analyzer"):
        """
        初始化身体成分AI模型

        Args:
            model_name: 模型名称
        """
        super().__init__(model_name)

        # 模型组件
        self.body_fat_model = None
        self.muscle_mass_model = None
        self.trend_model = None
        self.risk_model = None

        # 特征处理器
        self.feature_scaler = StandardScaler()
        self.feature_selector = SelectKBest(f_regression, k=15)

        # 计算器集合
        self.calculators = BodyCompositionCalculators()

        # 缓存
        self.prediction_cache = {}
        self.trend_cache = {}

        # 配置
        self.min_samples_for_training = 30
        self.ensemble_methods = [
            BodyCompositionMethod.US_NAVY,
            BodyCompositionMethod.DEXA_SIMULATION,
            BodyCompositionMethod.BIA_ANALYSIS
        ]

        self.logger = logging.getLogger(f"{__class__.__module__}.{__class__.__name__}")

    def prepare_features(self, measurements: BodyMeasurements) -> Dict[str, float]:
        """
        准备机器学习特征

        Args:
            measurements: 身体测量数据

        Returns:
            特征字典
        """
        features = {
            # 基础特征
            'weight_kg': measurements.weight_kg,
            'height_cm': measurements.height_cm,
            'age': measurements.age,
            'gender_encoded': 1.0 if measurements.gender.lower() == 'male' else 0.0,

            # 派生特征
            'bmi': measurements.weight_kg / (measurements.height_cm / 100) ** 2,
            'weight_height_ratio': measurements.weight_kg / measurements.height_cm,
            'age_squared': measurements.age ** 2,
            'weight_squared': measurements.weight_kg ** 2,

            # 围度特征
            'waist_cm': measurements.waist_cm or 0,
            'hip_cm': measurements.hip_cm or 0,
            'neck_cm': measurements.neck_cm or 0,
            'chest_cm': measurements.chest_cm or 0,
            'arm_cm': measurements.arm_cm or 0,
            'thigh_cm': measurements.thigh_cm or 0,

            # 围度比值特征
            'waist_hip_ratio': (measurements.waist_cm / measurements.hip_cm)
                              if (measurements.waist_cm and measurements.hip_cm) else 0,
            'waist_height_ratio': (measurements.waist_cm / measurements.height_cm)
                                 if measurements.waist_cm else 0,
            'neck_height_ratio': (measurements.neck_cm / measurements.height_cm)
                                if measurements.neck_cm else 0,

            # 皮褶厚度特征
            'tricep_skinfold': measurements.tricep_skinfold or 0,
            'bicep_skinfold': measurements.bicep_skinfold or 0,
            'subscapular_skinfold': measurements.subscapular_skinfold or 0,
            'suprailiac_skinfold': measurements.suprailiac_skinfold or 0,
            'abdominal_skinfold': measurements.abdominal_skinfold or 0,
            'thigh_skinfold': measurements.thigh_skinfold or 0,
            'chest_skinfold': measurements.chest_skinfold or 0,

            # 皮褶厚度派生特征
            'total_skinfold': sum(filter(None, [
                measurements.tricep_skinfold,
                measurements.bicep_skinfold,
                measurements.subscapular_skinfold,
                measurements.suprailiac_skinfold,
                measurements.abdominal_skinfold,
                measurements.thigh_skinfold,
                measurements.chest_skinfold
            ])),

            # BIA特征
            'impedance_ohm': measurements.impedance_ohm or 0,
            'reactance_ohm': measurements.reactance_ohm or 0,
            'phase_angle': measurements.phase_angle or 0,
            'impedance_index': ((measurements.height_cm ** 2) / measurements.impedance_ohm)
                              if measurements.impedance_ohm else 0,

            # 活动水平编码
            'activity_level_encoded': {
                'sedentary': 1.0,
                'light': 2.0,
                'moderate': 3.0,
                'active': 4.0,
                'very_active': 5.0
            }.get(measurements.activity_level, 3.0),

            # 时间特征
            'measurement_time_encoded': 1.0 if measurements.measurement_time == 'morning' else 0.0,
            'hydration_encoded': {
                'dehydrated': -1.0,
                'normal': 0.0,
                'overhydrated': 1.0
            }.get(measurements.hydration_status, 0.0)
        }

        return features

    def ensemble_predict(self, measurements: BodyMeasurements) -> BodyCompositionResult:
        """
        使用集成方法预测身体成分

        Args:
            measurements: 身体测量数据

        Returns:
            身体成分分析结果
        """
        results = []
        weights = []
        methods_used = []

        # 尝试每种方法
        for method in self.ensemble_methods:
            try:
                if method == BodyCompositionMethod.US_NAVY:
                    if measurements.waist_cm and measurements.neck_cm:
                        result = self.calculators.us_navy_method(measurements)
                        results.append(result)
                        weights.append(0.25)
                        methods_used.append(method)

                elif method == BodyCompositionMethod.DEXA_SIMULATION:
                    result = self.calculators.dexa_simulation_method(measurements)
                    results.append(result)
                    weights.append(0.35)
                    methods_used.append(method)

                elif method == BodyCompositionMethod.BIA_ANALYSIS:
                    if measurements.impedance_ohm:
                        result = self.calculators.bia_analysis_method(measurements)
                        results.append(result)
                        weights.append(0.30)
                        methods_used.append(method)

            except Exception as e:
                self.logger.warning(f"Method {method.value} failed: {e}")
                continue

        if not results:
            raise AIModelError("所有身体成分分析方法都失败了")

        # 加权平均集成结果
        weights = np.array(weights)
        weights = weights / weights.sum()  # 归一化权重

        # 计算加权平均
        ensemble_result = {}
        for key in results[0].keys():
            if isinstance(results[0][key], (int, float)):
                values = [r[key] for r in results if key in r and r[key] is not None]
                if values:
                    ensemble_result[key] = np.average(values, weights=weights[:len(values)])

        # 计算置信度分数
        confidence_score = min(1.0, len(results) / len(self.ensemble_methods))

        # 使用AI模型优化结果（如果可用）
        if self.body_fat_model is not None and self.muscle_mass_model is not None:
            try:
                ai_result = self._ai_predict(measurements)
                # 将AI结果与传统方法结合
                ensemble_result['body_fat_percentage'] = (
                    0.7 * ensemble_result.get('body_fat_percentage', ai_result['body_fat_percentage']) +
                    0.3 * ai_result['body_fat_percentage']
                )
                ensemble_result['muscle_mass_kg'] = (
                    0.7 * ensemble_result.get('muscle_mass_kg', ai_result['muscle_mass_kg']) +
                    0.3 * ai_result['muscle_mass_kg']
                )
                confidence_score = min(1.0, confidence_score + 0.2)
            except Exception as e:
                self.logger.warning(f"AI prediction enhancement failed: {e}")

        # 计算内脏脂肪等级
        if 'body_fat_percentage' in ensemble_result:
            visceral_fat_level = self._estimate_visceral_fat(measurements, ensemble_result['body_fat_percentage'])
            ensemble_result['visceral_fat_level'] = visceral_fat_level

        # 计算代谢年龄
        if 'muscle_mass_kg' in ensemble_result:
            metabolic_age = self._estimate_metabolic_age(measurements, ensemble_result)
            ensemble_result['metabolic_age'] = metabolic_age

        # 构建结果对象
        composition_result = BodyCompositionResult(
            body_fat_percentage=round(ensemble_result.get('body_fat_percentage', 0), 2),
            lean_body_mass_kg=round(ensemble_result.get('lean_body_mass_kg', 0), 2),
            fat_mass_kg=round(ensemble_result.get('fat_mass_kg', 0), 2),
            muscle_mass_kg=round(ensemble_result.get('muscle_mass_kg',
                                                  ensemble_result.get('lean_body_mass_kg', 0) * 0.75), 2),
            bone_mass_kg=ensemble_result.get('bone_mass_kg'),
            water_percentage=ensemble_result.get('water_percentage'),
            visceral_fat_level=ensemble_result.get('visceral_fat_level'),
            metabolic_age=ensemble_result.get('metabolic_age'),
            method_used=BodyCompositionMethod.AI_ENSEMBLE,
            confidence_score=round(confidence_score, 3),
            measurement_date=measurements.measurement_date,
            notes=f"Used methods: {[m.value for m in methods_used]}"
        )

        return composition_result

    def _ai_predict(self, measurements: BodyMeasurements) -> Dict[str, float]:
        """
        使用AI模型进行预测

        Args:
            measurements: 身体测量数据

        Returns:
            AI预测结果
        """
        features = self.prepare_features(measurements)
        feature_array = np.array([list(features.values())]).reshape(1, -1)

        # 特征标准化
        feature_scaled = self.feature_scaler.transform(feature_array)

        # 预测体脂率
        body_fat_pct = self.body_fat_model.predict(feature_scaled)[0]

        # 预测肌肉量
        muscle_mass_kg = self.muscle_mass_model.predict(feature_scaled)[0]

        # 计算其他成分
        fat_mass_kg = measurements.weight_kg * (body_fat_pct / 100)
        lean_mass_kg = measurements.weight_kg - fat_mass_kg

        return {
            'body_fat_percentage': body_fat_pct,
            'muscle_mass_kg': muscle_mass_kg,
            'fat_mass_kg': fat_mass_kg,
            'lean_body_mass_kg': lean_mass_kg
        }

    def _estimate_visceral_fat(self, measurements: BodyMeasurements, body_fat_pct: float) -> int:
        """
        估算内脏脂肪等级

        Args:
            measurements: 身体测量数据
            body_fat_pct: 体脂率

        Returns:
            内脏脂肪等级 (1-30)
        """
        # 基于年龄、性别、体脂率和腰围的估算算法
        base_level = 1

        # 年龄影响
        age_factor = max(0, (measurements.age - 20) * 0.1)

        # 性别影响
        gender_factor = 2 if measurements.gender.lower() == 'male' else 0

        # 体脂率影响
        bf_factor = max(0, (body_fat_pct - 15) * 0.3)

        # 腰围影响
        waist_factor = 0
        if measurements.waist_cm:
            if measurements.gender.lower() == 'male':
                waist_factor = max(0, (measurements.waist_cm - 85) * 0.2)
            else:
                waist_factor = max(0, (measurements.waist_cm - 75) * 0.2)

        visceral_level = base_level + age_factor + gender_factor + bf_factor + waist_factor

        return max(1, min(30, round(visceral_level)))

    def _estimate_metabolic_age(self, measurements: BodyMeasurements, composition: Dict[str, float]) -> int:
        """
        估算代谢年龄

        Args:
            measurements: 身体测量数据
            composition: 身体成分数据

        Returns:
            代谢年龄
        """
        # 基于肌肉量、体脂率和BMR的代谢年龄估算
        body_fat_pct = composition.get('body_fat_percentage', 20)
        muscle_mass_kg = composition.get('muscle_mass_kg', 30)

        # 计算BMR
        bmr = FitnessCalculator.calculate_bmr(
            measurements.weight_kg, measurements.height_cm, measurements.age, measurements.gender
        )

        # 估算同龄人平均BMR
        avg_bmr = FitnessCalculator.calculate_bmr(
            measurements.weight_kg, measurements.height_cm, measurements.age, measurements.gender
        )

        # 代谢年龄调整因子
        bmr_ratio = bmr / avg_bmr

        # 体脂率影响
        if measurements.gender.lower() == 'male':
            bf_adjustment = (body_fat_pct - 15) * 0.8
        else:
            bf_adjustment = (body_fat_pct - 25) * 0.8

        # 肌肉量影响
        muscle_adjustment = (35 - muscle_mass_kg) * 0.3 if muscle_mass_kg < 35 else 0

        metabolic_age = measurements.age + bf_adjustment + muscle_adjustment + (1 - bmr_ratio) * 10

        return max(16, min(80, round(metabolic_age)))

    def analyze_trend(self, composition_history: List[BodyCompositionResult],
                     days: int = 30) -> BodyCompositionTrend:
        """
        分析身体成分变化趋势

        Args:
            composition_history: 身体成分历史记录
            days: 分析天数

        Returns:
            趋势分析结果
        """
        if len(composition_history) < 2:
            raise ValidationError("需要至少2个测量点来分析趋势")

        # 按日期排序
        history = sorted(composition_history, key=lambda x: x.measurement_date)

        # 筛选指定时间范围内的数据
        end_date = history[-1].measurement_date
        start_date = end_date - timedelta(days=days)
        filtered_history = [h for h in history if h.measurement_date >= start_date]

        if len(filtered_history) < 2:
            raise ValidationError("指定时间范围内的数据点不足")

        # 计算变化量
        first_measurement = filtered_history[0]
        last_measurement = filtered_history[-1]
        time_span_days = (last_measurement.measurement_date - first_measurement.measurement_date).days

        if time_span_days == 0:
            raise ValidationError("无效的时间跨度")

        # 计算各项变化
        fat_change = last_measurement.fat_mass_kg - first_measurement.fat_mass_kg
        muscle_change = last_measurement.muscle_mass_kg - first_measurement.muscle_mass_kg
        weight_change = (last_measurement.fat_mass_kg + last_measurement.lean_body_mass_kg) - \
                       (first_measurement.fat_mass_kg + first_measurement.lean_body_mass_kg)
        bf_pct_change = last_measurement.body_fat_percentage - first_measurement.body_fat_percentage

        # 计算变化率（每周）
        weeks = time_span_days / 7.0
        fat_loss_rate = -fat_change / weeks if weeks > 0 else 0  # 负值表示减脂
        muscle_gain_rate = muscle_change / weeks if weeks > 0 else 0

        # 判断趋势方向
        fat_trend = self._classify_trend(fat_change, 0.5)
        muscle_trend = self._classify_trend(muscle_change, 0.3)

        # 判断整体趋势
        if fat_change < -0.5 and muscle_change > 0.2:
            overall_trend = "recomposition"  # 身体重组
        elif fat_change < -1.0 and muscle_change <= 0:
            overall_trend = "cutting"        # 减脂期
        elif muscle_change > 0.5 and fat_change >= 0:
            overall_trend = "bulking"        # 增肌期
        else:
            overall_trend = "maintenance"    # 维持期

        # 评估趋势质量
        trend_quality, sustainability = self._assess_trend_quality(
            fat_loss_rate, muscle_gain_rate, overall_trend
        )

        return BodyCompositionTrend(
            start_date=first_measurement.measurement_date,
            end_date=last_measurement.measurement_date,
            fat_change_kg=round(fat_change, 2),
            muscle_change_kg=round(muscle_change, 2),
            weight_change_kg=round(weight_change, 2),
            body_fat_change_pct=round(bf_pct_change, 2),
            fat_loss_rate=round(fat_loss_rate, 2),
            muscle_gain_rate=round(muscle_gain_rate, 2),
            fat_trend=fat_trend,
            muscle_trend=muscle_trend,
            overall_trend=overall_trend,
            trend_quality=trend_quality,
            sustainability_score=round(sustainability, 3)
        )

    def _classify_trend(self, change: float, threshold: float) -> str:
        """
        分类趋势方向

        Args:
            change: 变化量
            threshold: 阈值

        Returns:
            趋势分类
        """
        if abs(change) < threshold:
            return "stable"
        elif change > threshold:
            return "increasing"
        else:
            return "decreasing"

    def _assess_trend_quality(self, fat_loss_rate: float, muscle_gain_rate: float,
                            trend_type: str) -> Tuple[str, float]:
        """
        评估趋势质量和可持续性

        Args:
            fat_loss_rate: 减脂率（每周）
            muscle_gain_rate: 肌肉增长率（每周）
            trend_type: 趋势类型

        Returns:
            (质量评级, 可持续性评分)
        """
        sustainability = 1.0

        if trend_type == "cutting":
            # 减脂期：理想减脂率 0.5-1.0kg/周
            if 0.3 <= fat_loss_rate <= 1.0:
                quality = "excellent" if muscle_gain_rate >= -0.1 else "good"
                sustainability = 0.9
            elif fat_loss_rate > 1.0:
                quality = "fair"
                sustainability = 0.6  # 过快减脂不可持续
            else:
                quality = "poor"
                sustainability = 0.8

        elif trend_type == "bulking":
            # 增肌期：理想增重率 0.25-0.5kg/周
            total_gain_rate = muscle_gain_rate + abs(fat_loss_rate)
            if 0.2 <= total_gain_rate <= 0.6:
                quality = "excellent" if muscle_gain_rate > fat_loss_rate else "good"
                sustainability = 0.9
            elif total_gain_rate > 0.8:
                quality = "fair"
                sustainability = 0.7  # 过快增重可能增加过多脂肪
            else:
                quality = "poor"
                sustainability = 0.8

        elif trend_type == "recomposition":
            # 身体重组：同时减脂增肌
            if fat_loss_rate >= 0.3 and muscle_gain_rate >= 0.1:
                quality = "excellent"
                sustainability = 0.95  # 身体重组是最理想的状态
            elif fat_loss_rate >= 0.2 or muscle_gain_rate >= 0.05:
                quality = "good"
                sustainability = 0.9
            else:
                quality = "fair"
                sustainability = 0.8

        else:  # maintenance
            quality = "good"
            sustainability = 1.0

        return quality, sustainability

    def predict_future_composition(self, current: BodyCompositionResult,
                                 trend: BodyCompositionTrend,
                                 weeks_ahead: int) -> BodyCompositionResult:
        """
        预测未来身体成分

        Args:
            current: 当前身体成分
            trend: 变化趋势
            weeks_ahead: 预测周数

        Returns:
            预测的身体成分
        """
        # 基于趋势率预测
        predicted_fat_change = trend.fat_loss_rate * weeks_ahead * -1  # 转换符号
        predicted_muscle_change = trend.muscle_gain_rate * weeks_ahead

        # 应用衰减因子（时间越长，趋势越不稳定）
        decay_factor = max(0.5, 1.0 - (weeks_ahead / 20.0))
        predicted_fat_change *= decay_factor
        predicted_muscle_change *= decay_factor

        # 计算预测值
        predicted_fat_mass = max(0, current.fat_mass_kg + predicted_fat_change)
        predicted_muscle_mass = max(0, current.muscle_mass_kg + predicted_muscle_change)
        predicted_lean_mass = predicted_muscle_mass / 0.75  # 假设肌肉占瘦体重的75%

        total_weight = predicted_fat_mass + predicted_lean_mass
        predicted_bf_pct = (predicted_fat_mass / total_weight) * 100 if total_weight > 0 else 0

        # 构建预测结果
        prediction_date = current.measurement_date + timedelta(weeks=weeks_ahead)

        predicted_composition = BodyCompositionResult(
            body_fat_percentage=round(predicted_bf_pct, 2),
            lean_body_mass_kg=round(predicted_lean_mass, 2),
            fat_mass_kg=round(predicted_fat_mass, 2),
            muscle_mass_kg=round(predicted_muscle_mass, 2),
            method_used=BodyCompositionMethod.AI_ENSEMBLE,
            confidence_score=round(trend.sustainability_score * decay_factor, 3),
            measurement_date=prediction_date,
            notes=f"Predicted {weeks_ahead} weeks ahead based on trend analysis"
        )

        return predicted_composition

    def set_body_composition_goals(self, current: BodyCompositionResult,
                                 measurements: BodyMeasurements,
                                 goal_type: str = "recomposition") -> BodyCompositionGoal:
        """
        设定身体成分目标

        Args:
            current: 当前身体成分
            measurements: 身体测量数据
            goal_type: 目标类型 ("fat_loss", "muscle_gain", "recomposition")

        Returns:
            身体成分目标
        """
        # 获取健康范围
        gender = measurements.gender.lower()
        age = measurements.age

        if gender == "male":
            healthy_bf_range = (10, 18) if age < 40 else (12, 20)
            ideal_muscle_mass = measurements.weight_kg * 0.45  # 45%肌肉量
        else:
            healthy_bf_range = (16, 25) if age < 40 else (18, 28)
            ideal_muscle_mass = measurements.weight_kg * 0.40  # 40%肌肉量

        # 根据目标类型设定
        if goal_type == "fat_loss":
            target_bf_pct = min(current.body_fat_percentage * 0.85, healthy_bf_range[1])
            target_muscle_kg = max(current.muscle_mass_kg * 0.95, ideal_muscle_mass * 0.9)
            timeline_weeks = 12

        elif goal_type == "muscle_gain":
            target_bf_pct = min(current.body_fat_percentage * 1.05, healthy_bf_range[1])
            target_muscle_kg = current.muscle_mass_kg * 1.15
            timeline_weeks = 16

        else:  # recomposition
            target_bf_pct = (healthy_bf_range[0] + healthy_bf_range[1]) / 2
            target_muscle_kg = ideal_muscle_mass
            timeline_weeks = 20

        # 计算目标体重
        target_fat_mass = (target_bf_pct / 100) * measurements.weight_kg
        target_lean_mass = target_muscle_kg / 0.75
        target_weight = target_fat_mass + target_lean_mass

        return BodyCompositionGoal(
            target_body_fat_pct=round(target_bf_pct, 1),
            target_muscle_mass_kg=round(target_muscle_kg, 1),
            target_weight_kg=round(target_weight, 1),
            timeline_weeks=timeline_weeks,
            priority=goal_type
        )

    def assess_health_risks(self, composition: BodyCompositionResult,
                          measurements: BodyMeasurements) -> Dict[str, Any]:
        """
        评估身体成分健康风险

        Args:
            composition: 身体成分数据
            measurements: 身体测量数据

        Returns:
            健康风险评估结果
        """
        risks = {
            "overall_risk_level": "low",
            "risk_factors": [],
            "recommendations": [],
            "health_score": 100
        }

        gender = measurements.gender.lower()
        age = measurements.age
        bf_pct = composition.body_fat_percentage

        # 体脂率风险评估
        if gender == "male":
            if bf_pct < 5:
                risks["risk_factors"].append("体脂率过低，可能影响激素水平和免疫功能")
                risks["health_score"] -= 20
            elif bf_pct > 25:
                risks["risk_factors"].append("体脂率偏高，增加代谢疾病风险")
                risks["health_score"] -= 15
        else:
            if bf_pct < 12:
                risks["risk_factors"].append("体脂率过低，可能影响生殖健康和骨密度")
                risks["health_score"] -= 20
            elif bf_pct > 32:
                risks["risk_factors"].append("体脂率偏高，增加心血管疾病风险")
                risks["health_score"] -= 15

        # 内脏脂肪风险评估
        if composition.visceral_fat_level and composition.visceral_fat_level > 15:
            risks["risk_factors"].append("内脏脂肪偏高，增加2型糖尿病和心血管疾病风险")
            risks["health_score"] -= 15

        # 肌肉量风险评估
        ideal_muscle = measurements.weight_kg * (0.45 if gender == "male" else 0.40)
        if composition.muscle_mass_kg < ideal_muscle * 0.8:
            risks["risk_factors"].append("肌肉量不足，可能影响代谢率和骨骼健康")
            risks["health_score"] -= 10

        # 腰围风险评估（如果有数据）
        if measurements.waist_cm:
            if gender == "male" and measurements.waist_cm > 102:
                risks["risk_factors"].append("腰围过大，显著增加代谢综合征风险")
                risks["health_score"] -= 15
            elif gender == "female" and measurements.waist_cm > 88:
                risks["risk_factors"].append("腰围过大，显著增加代谢综合征风险")
                risks["health_score"] -= 15

        # 代谢年龄风险
        if composition.metabolic_age and composition.metabolic_age > age + 5:
            risks["risk_factors"].append("代谢年龄偏高，建议改善饮食和运动习惯")
            risks["health_score"] -= 10

        # 确定整体风险等级
        if risks["health_score"] >= 85:
            risks["overall_risk_level"] = "low"
        elif risks["health_score"] >= 70:
            risks["overall_risk_level"] = "moderate"
        else:
            risks["overall_risk_level"] = "high"

        # 生成个性化建议
        risks["recommendations"] = self._generate_health_recommendations(
            composition, measurements, risks["risk_factors"]
        )

        return risks

    def _generate_health_recommendations(self, composition: BodyCompositionResult,
                                       measurements: BodyMeasurements,
                                       risk_factors: List[str]) -> List[str]:
        """
        生成个性化健康建议

        Args:
            composition: 身体成分数据
            measurements: 身体测量数据
            risk_factors: 风险因素列表

        Returns:
            建议列表
        """
        recommendations = []

        # 基于体脂率的建议
        if composition.body_fat_percentage > 25 if measurements.gender.lower() == "male" else 32:
            recommendations.extend([
                "建议进行有氧运动，每周150-300分钟中等强度或75-150分钟高强度",
                "控制热量摄入，创造适度的热量缺口（300-500kcal/天）",
                "增加高纤维食物摄入，有助于饱腹感和脂肪代谢"
            ])

        # 基于肌肉量的建议
        ideal_muscle = measurements.weight_kg * (0.45 if measurements.gender.lower() == "male" else 0.40)
        if composition.muscle_mass_kg < ideal_muscle * 0.85:
            recommendations.extend([
                "进行规律的力量训练，每周2-3次，覆盖全身主要肌群",
                f"确保充足的蛋白质摄入：{composition.muscle_mass_kg * 2.2:.0f}g/天",
                "保证充足睡眠（7-9小时），促进肌肉合成和恢复"
            ])

        # 基于内脏脂肪的建议
        if composition.visceral_fat_level and composition.visceral_fat_level > 10:
            recommendations.extend([
                "减少精制糖和加工食品的摄入",
                "增加膳食纤维摄入，特别是可溶性纤维",
                "考虑间歇性禁食或其他时间限制性饮食方法"
            ])

        # 基于年龄的建议
        if measurements.age > 40:
            recommendations.extend([
                "重视钙质和维生素D的补充，维护骨骼健康",
                "定期进行平衡性和柔韧性训练",
                "考虑补充Omega-3脂肪酸，有助于关节和心血管健康"
            ])

        # 通用建议
        recommendations.extend([
            "保持规律的作息时间，有助于激素平衡",
            "多饮水，建议每天至少8杯水",
            "定期监测身体成分变化，建议每2-4周测量一次"
        ])

        return recommendations[:6]  # 限制建议数量

    def train_model(self, training_data: List[Dict[str, Any]]) -> ModelMetrics:
        """
        训练身体成分预测模型

        Args:
            training_data: 训练数据列表

        Returns:
            模型训练指标
        """
        if len(training_data) < self.min_samples_for_training:
            raise AIModelError(f"训练数据不足，至少需要 {self.min_samples_for_training} 个样本")

        self.logger.info(f"开始训练身体成分模型，样本数: {len(training_data)}")

        # 准备训练数据
        features_list = []
        body_fat_targets = []
        muscle_mass_targets = []

        for data in training_data:
            measurements = BodyMeasurements.from_dict(data['measurements'])
            composition = BodyCompositionResult.from_dict(data['composition'])

            features = self.prepare_features(measurements)
            features_list.append(list(features.values()))
            body_fat_targets.append(composition.body_fat_percentage)
            muscle_mass_targets.append(composition.muscle_mass_kg)

        X = np.array(features_list)
        y_bf = np.array(body_fat_targets)
        y_muscle = np.array(muscle_mass_targets)

        # 数据预处理
        self.feature_scaler.fit(X)
        X_scaled = self.feature_scaler.transform(X)

        # 特征选择
        self.feature_selector.fit(X_scaled, y_bf)
        X_selected = self.feature_selector.transform(X_scaled)

        # 分割训练测试集
        X_train, X_test, y_bf_train, y_bf_test, y_muscle_train, y_muscle_test = train_test_split(
            X_selected, y_bf, y_muscle, test_size=0.2, random_state=42
        )

        # 训练体脂率预测模型
        self.body_fat_model = self._train_ensemble_regressor(X_train, y_bf_train, "body_fat")

        # 训练肌肉量预测模型
        self.muscle_mass_model = self._train_ensemble_regressor(X_train, y_muscle_train, "muscle_mass")

        # 评估模型
        bf_predictions = self.body_fat_model.predict(X_test)
        muscle_predictions = self.muscle_mass_model.predict(X_test)

        # 计算评估指标
        bf_mae = mean_absolute_error(y_bf_test, bf_predictions)
        bf_rmse = np.sqrt(mean_squared_error(y_bf_test, bf_predictions))
        bf_r2 = r2_score(y_bf_test, bf_predictions)

        muscle_mae = mean_absolute_error(y_muscle_test, muscle_predictions)
        muscle_rmse = np.sqrt(mean_squared_error(y_muscle_test, muscle_predictions))
        muscle_r2 = r2_score(y_muscle_test, muscle_predictions)

        # 综合评估指标
        overall_score = (bf_r2 + muscle_r2) / 2

        metrics = ModelMetrics(
            accuracy=overall_score,
            precision=bf_r2,  # 使用体脂率R²作为精确度
            recall=muscle_r2,  # 使用肌肉量R²作为召回率
            f1_score=(2 * bf_r2 * muscle_r2) / (bf_r2 + muscle_r2) if (bf_r2 + muscle_r2) > 0 else 0,
            training_samples=len(training_data),
            validation_score=overall_score,
            training_time=0.0,  # 简化处理
            additional_metrics={
                'body_fat_mae': bf_mae,
                'body_fat_rmse': bf_rmse,
                'body_fat_r2': bf_r2,
                'muscle_mass_mae': muscle_mae,
                'muscle_mass_rmse': muscle_rmse,
                'muscle_mass_r2': muscle_r2
            }
        )

        # 更新模型状态
        self.is_trained = True
        self.last_training_time = datetime.now()
        self.training_metrics = metrics

        self.logger.info(f"模型训练完成 - 体脂率R²: {bf_r2:.3f}, 肌肉量R²: {muscle_r2:.3f}")
        return metrics

    def _train_ensemble_regressor(self, X_train: np.ndarray, y_train: np.ndarray,
                                target_name: str) -> object:
        """
        训练集成回归模型

        Args:
            X_train: 训练特征
            y_train: 训练标签
            target_name: 目标变量名称

        Returns:
            训练好的模型
        """
        # 定义基础模型
        models = {
            'rf': RandomForestRegressor(n_estimators=100, random_state=42),
            'gb': GradientBoostingRegressor(n_estimators=100, random_state=42),
            'ridge': Ridge(alpha=1.0)
        }

        best_model = None
        best_score = -float('inf')

        # 选择最佳模型
        for name, model in models.items():
            scores = cross_val_score(model, X_train, y_train, cv=5,
                                   scoring='neg_mean_absolute_error')
            avg_score = scores.mean()

            self.logger.debug(f"{target_name} - {name}: {avg_score:.3f} ± {scores.std():.3f}")

            if avg_score > best_score:
                best_score = avg_score
                best_model = model

        # 训练最佳模型
        best_model.fit(X_train, y_train)
        self.logger.info(f"{target_name} 最佳模型: {type(best_model).__name__}")

        return best_model

    def save_model(self, file_path: str) -> bool:
        """
        保存模型到文件

        Args:
            file_path: 保存路径

        Returns:
            保存是否成功
        """
        try:
            model_data = {
                'body_fat_model': self.body_fat_model,
                'muscle_mass_model': self.muscle_mass_model,
                'feature_scaler': self.feature_scaler,
                'feature_selector': self.feature_selector,
                'is_trained': self.is_trained,
                'last_training_time': self.last_training_time,
                'training_metrics': self.training_metrics,
                'model_version': self.model_version,
                'min_samples_for_training': self.min_samples_for_training
            }

            joblib.dump(model_data, file_path)
            self.logger.info(f"模型已保存到: {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"模型保存失败: {e}")
            raise AIModelError(f"模型保存失败: {e}")

    def load_model(self, file_path: str) -> bool:
        """
        从文件加载模型

        Args:
            file_path: 模型文件路径

        Returns:
            加载是否成功
        """
        try:
            if not Path(file_path).exists():
                raise AIModelError(f"模型文件不存在: {file_path}")

            model_data = joblib.load(file_path)

            self.body_fat_model = model_data.get('body_fat_model')
            self.muscle_mass_model = model_data.get('muscle_mass_model')
            self.feature_scaler = model_data.get('feature_scaler')
            self.feature_selector = model_data.get('feature_selector')
            self.is_trained = model_data.get('is_trained', False)
            self.last_training_time = model_data.get('last_training_time')
            self.training_metrics = model_data.get('training_metrics')
            self.model_version = model_data.get('model_version', 1.0)

            self.logger.info(f"模型已从 {file_path} 加载")
            return True

        except Exception as e:
            self.logger.error(f"模型加载失败: {e}")
            raise AIModelError(f"模型加载失败: {e}")

    def predict(self, measurements: BodyMeasurements) -> PredictionResult:
        """
        预测身体成分

        Args:
            measurements: 身体测量数据

        Returns:
            预测结果
        """
        try:
            composition_result = self.ensemble_predict(measurements)

            # 构建预测结果
            result = PredictionResult(
                predicted_values={
                    'body_fat_percentage': composition_result.body_fat_percentage,
                    'lean_body_mass_kg': composition_result.lean_body_mass_kg,
                    'fat_mass_kg': composition_result.fat_mass_kg,
                    'muscle_mass_kg': composition_result.muscle_mass_kg,
                    'visceral_fat_level': composition_result.visceral_fat_level,
                    'metabolic_age': composition_result.metabolic_age
                },
                confidence_score=composition_result.confidence_score,
                model_version=self.model_version,
                prediction_date=datetime.now(),
                features_used=list(self.prepare_features(measurements).keys()),
                additional_info={
                    'method_used': composition_result.method_used.value,
                    'measurement_date': composition_result.measurement_date.isoformat(),
                    'notes': composition_result.notes
                }
            )

            return result

        except Exception as e:
            self.logger.error(f"预测失败: {e}")
            raise AIModelError(f"身体成分预测失败: {e}")


# ================================
# 导出接口
# ================================

__all__ = [
    'BodyCompositionMethod',
    'BodyMeasurements',
    'BodyCompositionResult',
    'BodyCompositionTrend',
    'BodyCompositionGoal',
    'BodyCompositionCalculators',
    'BodyCompositionAI'
]


# ================================
# 测试和示例代码
# ================================

if __name__ == "__main__":
    # 身体成分分析测试
    print("=== 身体成分分析AI模型测试 ===")

    # 创建测试数据
    test_measurements = BodyMeasurements(
        weight_kg=75.0,
        height_cm=175,
        age=25,
        gender="male",
        waist_cm=82,
        neck_cm=38,
        hip_cm=95,
        impedance_ohm=500
    )

    # 初始化AI模型
    ai_model = BodyCompositionAI()

    print(f"测试数据: {test_measurements.weight_kg}kg, {test_measurements.height_cm}cm, {test_measurements.age}岁")

    try:
        # 执行身体成分分析
        result = ai_model.ensemble_predict(test_measurements)

        print(f"\n=== 身体成分分析结果 ===")
        print(f"体脂率: {result.body_fat_percentage}%")
        print(f"瘦体重: {result.lean_body_mass_kg}kg")
        print(f"脂肪量: {result.fat_mass_kg}kg")
        print(f"肌肉量: {result.muscle_mass_kg}kg")
        print(f"内脏脂肪等级: {result.visceral_fat_level}")
        print(f"代谢年龄: {result.metabolic_age}岁")
        print(f"置信度: {result.confidence_score:.1%}")
        print(f"分析方法: {result.method_used.value}")

        # 健康风险评估
        risk_assessment = ai_model.assess_health_risks(result, test_measurements)
        print(f"\n=== 健康风险评估 ===")
        print(f"整体风险等级: {risk_assessment['overall_risk_level']}")
        print(f"健康评分: {risk_assessment['health_score']}/100")

        if risk_assessment['risk_factors']:
            print(f"风险因素:")
            for factor in risk_assessment['risk_factors']:
                print(f"  - {factor}")

        print(f"个性化建议:")
        for rec in risk_assessment['recommendations'][:3]:
            print(f"  - {rec}")

        # 设定身体成分目标
        goal = ai_model.set_body_composition_goals(result, test_measurements, "recomposition")
        print(f"\n=== 身体成分目标 ===")
        print(f"目标体脂率: {goal.target_body_fat_pct}%")
        print(f"目标肌肉量: {goal.target_muscle_mass_kg}kg")
        print(f"目标体重: {goal.target_weight_kg}kg")
        print(f"预计时长: {goal.timeline_weeks}周")
        print(f"主要目标: {goal.priority}")

        print("\n身体成分分析AI模型测试完成！")

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()