"""
AI智能减脂监控系统 - TDEE智能计算AI模型
文件位置: src/fitness_tracker/ai/tdee_calculator.py

功能特性:
- 多算法集成的TDEE智能计算
- 个性化代谢率学习和预测
- 活动水平智能识别和分类
- 历史数据模式识别和趋势分析
- 动态TDEE调整和优化
- 代谢适应性检测和补偿
- 环境因素影响分析
- 预测准确性评估和模型迭代
- 与体重预测器协同工作
- 实时TDEE监控和预警
"""

import numpy as np
import pandas as pd
import logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Tuple, Optional, Any, Union
from dataclasses import dataclass, asdict
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge, LinearRegression
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.cluster import KMeans
import joblib
import warnings
warnings.filterwarnings('ignore')

# 导入项目模块
try:
    from .base_model import BaseAIModel, ModelMetrics, TrainingResult
    from ..core import (
        FitnessCalculator, BMRFormulas, TDEEMultipliers,
        ValidationError, AIModelError, CacheUtils, StatsUtils
    )
    from ..core.exceptions import InsufficientDataError, ModelTrainingError
except ImportError:
    # 开发时的相对导入
    from base_model import BaseAIModel, ModelMetrics, TrainingResult
    from fitness_tracker.core import (
        FitnessCalculator, BMRFormulas, TDEEMultipliers,
        ValidationError, AIModelError, CacheUtils, StatsUtils
    )
    from fitness_tracker.core.exceptions import InsufficientDataError, ModelTrainingError


@dataclass
class TDEEFeatures:
    """TDEE预测特征数据结构"""
    # 基础生理特征
    weight_kg: float
    height_cm: float
    age: int
    gender: str  # 'male' or 'female'
    body_fat_percentage: Optional[float] = None

    # 活动水平特征
    exercise_minutes_daily: float = 0.0
    exercise_intensity_avg: float = 5.0  # METs平均值
    steps_daily: Optional[int] = None
    active_calories_daily: Optional[float] = None

    # 生活方式特征
    job_activity_level: str = "sedentary"  # sedentary, light, moderate, heavy
    sleep_hours_daily: float = 7.0
    stress_level: float = 5.0  # 1-10评分
    climate_temperature: Optional[float] = None

    # 健康状况特征
    resting_heart_rate: Optional[int] = None
    blood_pressure_systolic: Optional[int] = None
    thyroid_medication: bool = False
    other_medications: List[str] = None

    # 历史数据特征
    recent_weight_change_rate: float = 0.0  # kg/week
    calorie_intake_avg: Optional[float] = None
    weight_loss_plateau_days: int = 0

    # 时间特征
    season: str = "spring"  # spring, summer, autumn, winter
    day_of_week: int = 1  # 1=Monday

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)

    def validate(self) -> bool:
        """验证特征数据的有效性"""
        if not (30 <= self.weight_kg <= 300):
            raise ValidationError(f"体重超出有效范围: {self.weight_kg}kg")

        if not (100 <= self.height_cm <= 250):
            raise ValidationError(f"身高超出有效范围: {self.height_cm}cm")

        if not (16 <= self.age <= 100):
            raise ValidationError(f"年龄超出有效范围: {self.age}")

        if self.gender not in ['male', 'female']:
            raise ValidationError(f"性别参数无效: {self.gender}")

        if self.body_fat_percentage and not (3 <= self.body_fat_percentage <= 50):
            raise ValidationError(f"体脂率超出有效范围: {self.body_fat_percentage}%")

        return True


@dataclass
class TDEEPrediction:
    """TDEE预测结果"""
    predicted_tdee: float
    confidence_score: float
    prediction_range: Tuple[float, float]  # (min, max)
    contributing_factors: Dict[str, float]
    method_used: str
    bmr_estimated: float
    activity_factor: float
    metabolic_adaptation: float  # 代谢适应调整
    prediction_date: datetime

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = asdict(self)
        result['prediction_date'] = self.prediction_date.isoformat()
        return result


class TDEECalculatorAI(BaseAIModel):
    """TDEE智能计算AI模型"""

    def __init__(self, model_name: str = "tdee_calculator"):
        """
        初始化TDEE计算器

        Args:
            model_name: 模型名称
        """
        super().__init__(model_name)

        # AI模型组件
        self.ensemble_models = {}
        self.scaler = StandardScaler()
        self.label_encoders = {}

        # 传统计算器
        self.fitness_calculator = FitnessCalculator()

        # 个性化学习参数
        self.user_metabolic_profiles = {}
        self.activity_classifiers = {}

        # 预测历史和准确性跟踪
        self.prediction_history = []
        self.accuracy_metrics = {}

        # 配置参数
        self.min_training_samples = 21  # 至少3周数据
        self.feature_importance_threshold = 0.01
        self.ensemble_weights = {
            'rf': 0.4,
            'gbr': 0.3,
            'ridge': 0.2,
            'traditional': 0.1
        }

        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def _prepare_features(self, features: TDEEFeatures) -> np.ndarray:
        """
        准备机器学习特征

        Args:
            features: TDEE特征对象

        Returns:
            标准化的特征数组
        """
        features.validate()

        # 基础特征
        feature_array = [
            features.weight_kg,
            features.height_cm,
            features.age,
            1.0 if features.gender == 'male' else 0.0,
            features.body_fat_percentage or self._estimate_body_fat(features),

            # 活动特征
            features.exercise_minutes_daily,
            features.exercise_intensity_avg,
            features.steps_daily or 5000,  # 默认步数
            features.active_calories_daily or 0,

            # 生活方式特征编码
            self._encode_activity_level(features.job_activity_level),
            features.sleep_hours_daily,
            features.stress_level,
            features.climate_temperature or 20,  # 默认温度

            # 健康指标
            features.resting_heart_rate or self._estimate_rhr(features),
            features.blood_pressure_systolic or 120,
            1.0 if features.thyroid_medication else 0.0,

            # 历史趋势
            features.recent_weight_change_rate,
            features.calorie_intake_avg or 2000,
            features.weight_loss_plateau_days,

            # 时间特征
            self._encode_season(features.season),
            features.day_of_week,

            # 计算的衍生特征
            self._calculate_bmi(features),
            self._calculate_lean_body_mass(features),
            self._calculate_activity_score(features),
        ]

        return np.array(feature_array, dtype=np.float32)

    def _estimate_body_fat(self, features: TDEEFeatures) -> float:
        """估算体脂率（如果没有提供）"""
        # 使用Jackson-Pollock公式的简化版本
        if features.gender == 'male':
            # 男性估算公式
            body_fat = 0.14 * features.age + 0.08 * self._calculate_bmi(features) - 5.0
        else:
            # 女性估算公式
            body_fat = 0.16 * features.age + 0.12 * self._calculate_bmi(features) - 5.4

        return max(3.0, min(50.0, body_fat))

    def _estimate_rhr(self, features: TDEEFeatures) -> int:
        """估算静息心率"""
        # 基础心率：年龄相关
        base_rhr = 220 - features.age
        resting_rhr = base_rhr * 0.3  # 约30%的最大心率

        # 健身水平调整
        fitness_adjustment = -features.exercise_minutes_daily * 0.1

        # 性别调整
        gender_adjustment = -5 if features.gender == 'male' else 5

        estimated_rhr = resting_rhr + fitness_adjustment + gender_adjustment
        return int(max(40, min(100, estimated_rhr)))

    def _encode_activity_level(self, level: str) -> float:
        """编码工作活动水平"""
        mapping = {
            "sedentary": 1.0,
            "light": 2.0,
            "moderate": 3.0,
            "heavy": 4.0
        }
        return mapping.get(level, 1.0)

    def _encode_season(self, season: str) -> float:
        """编码季节（影响代谢）"""
        mapping = {
            "spring": 1.0,
            "summer": 2.0,
            "autumn": 3.0,
            "winter": 4.0
        }
        return mapping.get(season, 1.0)

    def _calculate_bmi(self, features: TDEEFeatures) -> float:
        """计算BMI"""
        return features.weight_kg / ((features.height_cm / 100) ** 2)

    def _calculate_lean_body_mass(self, features: TDEEFeatures) -> float:
        """计算瘦体重"""
        body_fat = features.body_fat_percentage or self._estimate_body_fat(features)
        return features.weight_kg * (1 - body_fat / 100)

    def _calculate_activity_score(self, features: TDEEFeatures) -> float:
        """计算综合活动评分"""
        exercise_score = features.exercise_minutes_daily * features.exercise_intensity_avg / 100
        steps_score = (features.steps_daily or 5000) / 1000
        job_score = self._encode_activity_level(features.job_activity_level)

        return (exercise_score + steps_score + job_score) / 3

    def calculate_traditional_tdee(
        self,
        features: TDEEFeatures,
        method: str = "mifflin"
    ) -> float:
        """
        使用传统公式计算TDEE

        Args:
            features: 特征数据
            method: BMR计算方法

        Returns:
            传统TDEE估算值
        """
        # 计算BMR
        bmr = self.fitness_calculator.calculate_bmr(
            features.weight_kg,
            features.height_cm,
            features.age,
            features.gender,
            method
        )

        # 确定活动系数
        activity_factor = self._determine_activity_factor(features)

        return bmr * activity_factor

    def _determine_activity_factor(self, features: TDEEFeatures) -> float:
        """智能确定活动系数"""
        base_factor = TDEEMultipliers.SEDENTARY

        # 根据运动时间调整
        if features.exercise_minutes_daily >= 60:
            base_factor = TDEEMultipliers.VERY_ACTIVE
        elif features.exercise_minutes_daily >= 30:
            base_factor = TDEEMultipliers.MODERATELY_ACTIVE
        elif features.exercise_minutes_daily >= 10:
            base_factor = TDEEMultipliers.LIGHTLY_ACTIVE

        # 工作活动水平调整
        job_adjustments = {
            "sedentary": 0.0,
            "light": 0.1,
            "moderate": 0.2,
            "heavy": 0.3
        }
        base_factor += job_adjustments.get(features.job_activity_level, 0.0)

        # 步数调整
        if features.steps_daily:
            if features.steps_daily >= 15000:
                base_factor += 0.2
            elif features.steps_daily >= 10000:
                base_factor += 0.1
            elif features.steps_daily < 3000:
                base_factor -= 0.1

        return max(TDEEMultipliers.SEDENTARY, min(TDEEMultipliers.EXTREMELY_ACTIVE, base_factor))

    def train_model(self, training_data: List[Dict[str, Any]]) -> TrainingResult:
        """
        训练TDEE预测模型

        Args:
            training_data: 训练数据列表，每个包含features和actual_tdee

        Returns:
            训练结果
        """
        if len(training_data) < self.min_training_samples:
            raise InsufficientDataError(self.min_training_samples, len(training_data))

        try:
            self.logger.info(f"开始训练TDEE模型，样本数: {len(training_data)}")

            # 准备训练数据
            X, y = self._prepare_training_data(training_data)

            # 分割训练集和验证集
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

            # 特征标准化
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)

            # 训练集成模型
            models_performance = {}

            # Random Forest
            rf_model = RandomForestRegressor(
                n_estimators=100,
                max_depth=15,
                min_samples_split=5,
                random_state=42,
                n_jobs=-1
            )
            rf_model.fit(X_train_scaled, y_train)
            rf_pred = rf_model.predict(X_test_scaled)
            rf_score = r2_score(y_test, rf_pred)
            models_performance['rf'] = rf_score
            self.ensemble_models['rf'] = rf_model

            # Gradient Boosting
            gbr_model = GradientBoostingRegressor(
                n_estimators=100,
                learning_rate=0.1,
                max_depth=8,
                random_state=42
            )
            gbr_model.fit(X_train_scaled, y_train)
            gbr_pred = gbr_model.predict(X_test_scaled)
            gbr_score = r2_score(y_test, gbr_pred)
            models_performance['gbr'] = gbr_score
            self.ensemble_models['gbr'] = gbr_model

            # Ridge Regression
            ridge_model = Ridge(alpha=1.0)
            ridge_model.fit(X_train_scaled, y_train)
            ridge_pred = ridge_model.predict(X_test_scaled)
            ridge_score = r2_score(y_test, ridge_pred)
            models_performance['ridge'] = ridge_score
            self.ensemble_models['ridge'] = ridge_model

            # 集成预测评估
            ensemble_pred = self._ensemble_predict(X_test_scaled)
            ensemble_score = r2_score(y_test, ensemble_pred)

            # 计算综合指标
            mse = mean_squared_error(y_test, ensemble_pred)
            mae = mean_absolute_error(y_test, ensemble_pred)

            # 更新模型状态
            self.is_trained = True
            self.last_training_date = datetime.now()

            # 保存特征重要性
            self._analyze_feature_importance()

            result = TrainingResult(
                success=True,
                model_name=self.model_name,
                training_samples=len(training_data),
                validation_score=ensemble_score,
                training_time=datetime.now() - self.last_training_date,
                metrics=ModelMetrics(
                    accuracy=ensemble_score,
                    precision=1.0 - (mae / np.mean(y_test)),
                    recall=1.0 - (mse / np.var(y_test)),
                    f1_score=ensemble_score
                ),
                feature_importance=self.feature_importance.copy(),
                model_params={
                    'ensemble_weights': self.ensemble_weights,
                    'individual_scores': models_performance,
                    'mse': mse,
                    'mae': mae
                }
            )

            self.logger.info(f"TDEE模型训练完成，R²得分: {ensemble_score:.4f}")
            return result

        except Exception as e:
            self.logger.error(f"TDEE模型训练失败: {e}")
            raise ModelTrainingError(self.model_name, cause=e)

    def _prepare_training_data(self, training_data: List[Dict[str, Any]]) -> Tuple[np.ndarray, np.ndarray]:
        """准备训练数据"""
        X_list = []
        y_list = []

        for data in training_data:
            try:
                features = TDEEFeatures(**data['features'])
                actual_tdee = data['actual_tdee']

                X_list.append(self._prepare_features(features))
                y_list.append(actual_tdee)

            except Exception as e:
                self.logger.warning(f"跳过无效训练样本: {e}")
                continue

        return np.array(X_list), np.array(y_list)

    def _ensemble_predict(self, X: np.ndarray) -> np.ndarray:
        """集成模型预测"""
        predictions = []
        weights = []

        for model_name, weight in self.ensemble_weights.items():
            if model_name == 'traditional':
                continue  # 传统方法需要单独处理

            if model_name in self.ensemble_models:
                pred = self.ensemble_models[model_name].predict(X)
                predictions.append(pred)
                weights.append(weight)

        # 加权平均
        if predictions:
            weights = np.array(weights) / sum(weights)
            ensemble_pred = np.average(predictions, axis=0, weights=weights)
        else:
            ensemble_pred = np.zeros(X.shape[0])

        return ensemble_pred

    def predict(self, features: TDEEFeatures) -> TDEEPrediction:
        """
        预测TDEE值

        Args:
            features: 特征数据

        Returns:
            TDEE预测结果
        """
        features.validate()

        # 传统方法计算
        traditional_tdee = self.calculate_traditional_tdee(features)

        if not self.is_trained:
            # 如果模型未训练，使用传统方法
            self.logger.warning("模型未训练，使用传统公式计算TDEE")

            prediction = TDEEPrediction(
                predicted_tdee=traditional_tdee,
                confidence_score=0.7,
                prediction_range=(traditional_tdee * 0.9, traditional_tdee * 1.1),
                contributing_factors={"traditional_formula": 1.0},
                method_used="traditional",
                bmr_estimated=self.fitness_calculator.calculate_bmr(
                    features.weight_kg, features.height_cm, features.age, features.gender
                ),
                activity_factor=self._determine_activity_factor(features),
                metabolic_adaptation=0.0,
                prediction_date=datetime.now()
            )
        else:
            # 使用AI模型预测
            X = self._prepare_features(features).reshape(1, -1)
            X_scaled = self.scaler.transform(X)

            # 集成预测
            ai_prediction = self._ensemble_predict(X_scaled)[0]

            # 结合传统方法和AI预测
            traditional_weight = self.ensemble_weights.get('traditional', 0.1)
            ai_weight = 1.0 - traditional_weight

            final_prediction = ai_prediction * ai_weight + traditional_tdee * traditional_weight

            # 计算置信度
            confidence = self._calculate_confidence(features, X_scaled)

            # 计算预测区间
            uncertainty = max(100, final_prediction * 0.05)  # 至少5%的不确定性
            prediction_range = (
                final_prediction - uncertainty,
                final_prediction + uncertainty
            )

            # 分析贡献因素
            contributing_factors = self._analyze_contributing_factors(X_scaled)

            # 检测代谢适应
            metabolic_adaptation = self._detect_metabolic_adaptation(features)

            prediction = TDEEPrediction(
                predicted_tdee=final_prediction,
                confidence_score=confidence,
                prediction_range=prediction_range,
                contributing_factors=contributing_factors,
                method_used="ai_ensemble",
                bmr_estimated=self.fitness_calculator.calculate_bmr(
                    features.weight_kg, features.height_cm, features.age, features.gender
                ),
                activity_factor=self._determine_activity_factor(features),
                metabolic_adaptation=metabolic_adaptation,
                prediction_date=datetime.now()
            )

        # 记录预测历史
        self.prediction_history.append({
            'prediction': prediction,
            'features': features,
            'timestamp': datetime.now()
        })

        # 限制历史记录长度
        if len(self.prediction_history) > 1000:
            self.prediction_history = self.prediction_history[-1000:]

        return prediction

    def _calculate_confidence(self, features: TDEEFeatures, X_scaled: np.ndarray) -> float:
        """计算预测置信度"""
        base_confidence = 0.8

        # 数据完整性影响置信度
        completeness = self._calculate_data_completeness(features)
        confidence = base_confidence * completeness

        # 训练数据相似性影响置信度
        if hasattr(self, 'training_features'):
            similarity = self._calculate_similarity_to_training_data(X_scaled)
            confidence *= similarity

        # 模型一致性影响置信度
        if len(self.ensemble_models) > 1:
            consistency = self._calculate_model_consistency(X_scaled)
            confidence *= consistency

        return min(0.95, max(0.1, confidence))

    def _calculate_data_completeness(self, features: TDEEFeatures) -> float:
        """计算数据完整性"""
        total_fields = len(features.__dataclass_fields__)
        filled_fields = sum(1 for field in features.__dataclass_fields__.values()
                          if getattr(features, field.name) is not None)

        return filled_fields / total_fields

    def _calculate_similarity_to_training_data(self, X_scaled: np.ndarray) -> float:
        """计算与训练数据的相似性"""
        # 这里简化实现，实际可以使用更复杂的相似性度量
        return 0.8  # 占位值

    def _calculate_model_consistency(self, X_scaled: np.ndarray) -> float:
        """计算模型一致性"""
        if len(self.ensemble_models) < 2:
            return 1.0

        predictions = []
        for model_name, model in self.ensemble_models.items():
            pred = model.predict(X_scaled)[0]
            predictions.append(pred)

        if not predictions:
            return 1.0

        # 计算预测的变异系数
        mean_pred = np.mean(predictions)
        std_pred = np.std(predictions)

        if mean_pred == 0:
            return 1.0

        cv = std_pred / mean_pred
        consistency = max(0.3, 1.0 - cv)  # CV越小，一致性越高

        return consistency

    def _analyze_contributing_factors(self, X_scaled: np.ndarray) -> Dict[str, float]:
        """分析TDEE的贡献因素"""
        factors = {}

        if 'rf' in self.ensemble_models and hasattr(self.ensemble_models['rf'], 'feature_importances_'):
            # 使用随机森林的特征重要性
            importances = self.ensemble_models['rf'].feature_importances_

            feature_names = [
                'weight', 'height', 'age', 'gender', 'body_fat',
                'exercise_minutes', 'exercise_intensity', 'steps', 'active_calories',
                'job_activity', 'sleep_hours', 'stress_level', 'temperature',
                'resting_hr', 'blood_pressure', 'thyroid_medication',
                'weight_change_rate', 'calorie_intake', 'plateau_days',
                'season', 'day_of_week', 'bmi', 'lean_mass', 'activity_score'
            ]

            for i, importance in enumerate(importances):
                if i < len(feature_names) and importance > self.feature_importance_threshold:
                    factors[feature_names[i]] = float(importance)

        # 归一化因素权重
        if factors:
            total_weight = sum(factors.values())
            factors = {k: v/total_weight for k, v in factors.items()}

        return factors

    def _detect_metabolic_adaptation(self, features: TDEEFeatures) -> float:
        """检测代谢适应程度"""
        adaptation = 0.0

        # 体重停滞天数影响
        if features.weight_loss_plateau_days > 14:
            adaptation -= 0.02 * (features.weight_loss_plateau_days - 14)

        # 长期低热量摄入影响
        if features.calorie_intake_avg and features.calorie_intake_avg < 1200:
            adaptation -= 0.05

        # 过度训练影响
        if features.exercise_minutes_daily > 120:
            adaptation -= 0.03

        # 睡眠不足影响
        if features.sleep_hours_daily < 6:
            adaptation -= 0.02

        # 高压力影响
        if features.stress_level > 7:
            adaptation -= 0.01

        return max(-0.15, adaptation)  # 最大15%的代谢适应

    def _analyze_feature_importance(self):
        """分析特征重要性"""
        if 'rf' in self.ensemble_models:
            self.feature_importance = dict(zip(
                ['weight', 'height', 'age', 'gender', 'body_fat',
                 'exercise_minutes', 'exercise_intensity', 'steps', 'active_calories',
                 'job_activity', 'sleep_hours', 'stress_level', 'temperature',
                 'resting_hr', 'blood_pressure', 'thyroid_medication',
                 'weight_change_rate', 'calorie_intake', 'plateau_days',
                 'season', 'day_of_week', 'bmi', 'lean_mass', 'activity_score'],
                self.ensemble_models['rf'].feature_importances_
            ))

    def update_with_actual_data(
        self,
        features: TDEEFeatures,
        actual_tdee: float,
        prediction: TDEEPrediction
    ) -> bool:
        """
        使用实际数据更新模型

        Args:
            features: 特征数据
            actual_tdee: 实际TDEE值
            prediction: 之前的预测结果

        Returns:
            是否成功更新
        """
        try:
            # 记录预测准确性
            prediction_error = abs(actual_tdee - prediction.predicted_tdee)
            relative_error = prediction_error / actual_tdee

            # 更新准确性统计
            user_id = hash(f"{features.age}_{features.gender}_{features.height_cm}")
            if user_id not in self.accuracy_metrics:
                self.accuracy_metrics[user_id] = []

            self.accuracy_metrics[user_id].append({
                'prediction': prediction.predicted_tdee,
                'actual': actual_tdee,
                'error': prediction_error,
                'relative_error': relative_error,
                'date': datetime.now()
            })

            # 保留最近100条记录
            if len(self.accuracy_metrics[user_id]) > 100:
                self.accuracy_metrics[user_id] = self.accuracy_metrics[user_id][-100:]

            # 如果误差较大，触发模型重训练标志
            if relative_error > 0.15:  # 15%以上误差
                self.logger.warning(f"TDEE预测误差较大: {relative_error:.2%}")
                # 这里可以设置重训练标志

            self.logger.debug(f"更新TDEE模型准确性数据，误差: {relative_error:.2%}")
            return True

        except Exception as e:
            self.logger.error(f"更新TDEE模型失败: {e}")
            return False

    def get_user_metabolic_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        获取用户代谢档案

        Args:
            user_id: 用户ID

        Returns:
            代谢档案信息
        """
        user_hash = hash(user_id)

        if user_hash in self.accuracy_metrics:
            metrics = self.accuracy_metrics[user_hash]

            if len(metrics) >= 5:  # 至少5次记录
                recent_metrics = metrics[-10:]  # 最近10次

                actual_tdees = [m['actual'] for m in recent_metrics]
                predicted_tdees = [m['prediction'] for m in recent_metrics]
                errors = [m['relative_error'] for m in recent_metrics]

                profile = {
                    'average_actual_tdee': np.mean(actual_tdees),
                    'average_predicted_tdee': np.mean(predicted_tdees),
                    'average_error': np.mean(errors),
                    'prediction_consistency': 1.0 - np.std(predicted_tdees) / np.mean(predicted_tdees),
                    'metabolic_stability': 1.0 - np.std(actual_tdees) / np.mean(actual_tdees),
                    'sample_count': len(metrics),
                    'last_updated': metrics[-1]['date']
                }

                return profile

        return None

    def optimize_for_user(self, user_id: str) -> Dict[str, Any]:
        """
        为特定用户优化模型

        Args:
            user_id: 用户ID

        Returns:
            优化结果
        """
        profile = self.get_user_metabolic_profile(user_id)

        if not profile or profile['sample_count'] < 10:
            return {"status": "insufficient_data", "message": "需要更多数据进行个性化优化"}

        try:
            # 分析用户的代谢特征
            user_hash = hash(user_id)
            user_metrics = self.accuracy_metrics[user_hash]

            # 计算个性化调整因子
            actual_tdees = [m['actual'] for m in user_metrics[-20:]]
            predicted_tdees = [m['prediction'] for m in user_metrics[-20:]]

            # 线性回归找到个性化调整
            from sklearn.linear_model import LinearRegression
            lr = LinearRegression()
            lr.fit(np.array(predicted_tdees).reshape(-1, 1), actual_tdees)

            # 保存用户的个性化参数
            self.user_metabolic_profiles[user_hash] = {
                'adjustment_slope': lr.coef_[0],
                'adjustment_intercept': lr.intercept_,
                'r2_score': lr.score(np.array(predicted_tdees).reshape(-1, 1), actual_tdees),
                'last_optimized': datetime.now()
            }

            result = {
                "status": "success",
                "user_profile": profile,
                "adjustment_factor": lr.coef_[0],
                "baseline_adjustment": lr.intercept_,
                "optimization_quality": lr.score(np.array(predicted_tdees).reshape(-1, 1), actual_tdees)
            }

            self.logger.info(f"用户{user_id}模型个性化优化完成")
            return result

        except Exception as e:
            self.logger.error(f"用户模型优化失败: {e}")
            return {"status": "error", "message": str(e)}

    def predict_with_user_optimization(self, features: TDEEFeatures, user_id: str) -> TDEEPrediction:
        """
        使用用户个性化优化进行预测

        Args:
            features: 特征数据
            user_id: 用户ID

        Returns:
            优化后的预测结果
        """
        # 获取基础预测
        base_prediction = self.predict(features)

        # 应用个性化调整
        user_hash = hash(user_id)
        if user_hash in self.user_metabolic_profiles:
            profile = self.user_metabolic_profiles[user_hash]

            # 应用个性化调整
            adjusted_tdee = (base_prediction.predicted_tdee * profile['adjustment_slope'] +
                           profile['adjustment_intercept'])

            # 更新预测结果
            base_prediction.predicted_tdee = adjusted_tdee
            base_prediction.method_used += "_personalized"
            base_prediction.confidence_score = min(0.95,
                                                 base_prediction.confidence_score + profile['r2_score'] * 0.1)

            # 调整预测区间
            range_size = base_prediction.prediction_range[1] - base_prediction.prediction_range[0]
            base_prediction.prediction_range = (
                adjusted_tdee - range_size/2,
                adjusted_tdee + range_size/2
            )

            self.logger.debug(f"应用用户{user_id}的个性化调整: {profile['adjustment_slope']:.3f}")

        return base_prediction

    @CacheUtils.cached(ttl=3600)  # 缓存1小时
    def get_model_summary(self) -> Dict[str, Any]:
        """获取模型摘要信息"""
        summary = {
            "model_name": self.model_name,
            "is_trained": self.is_trained,
            "last_training_date": self.last_training_date.isoformat() if self.last_training_date else None,
            "ensemble_models": list(self.ensemble_models.keys()),
            "ensemble_weights": self.ensemble_weights,
            "prediction_history_count": len(self.prediction_history),
            "user_profiles_count": len(self.user_metabolic_profiles),
            "feature_importance": self.feature_importance,
        }

        # 添加准确性统计
        if self.accuracy_metrics:
            all_errors = []
            for user_metrics in self.accuracy_metrics.values():
                all_errors.extend([m['relative_error'] for m in user_metrics])

            if all_errors:
                summary["accuracy_stats"] = {
                    "mean_relative_error": float(np.mean(all_errors)),
                    "median_relative_error": float(np.median(all_errors)),
                    "error_std": float(np.std(all_errors)),
                    "samples_count": len(all_errors)
                }

        return summary

    def save_model(self, file_path: str) -> bool:
        """保存模型到文件"""
        try:
            model_data = {
                'ensemble_models': self.ensemble_models,
                'scaler': self.scaler,
                'label_encoders': self.label_encoders,
                'user_metabolic_profiles': self.user_metabolic_profiles,
                'accuracy_metrics': self.accuracy_metrics,
                'feature_importance': self.feature_importance,
                'is_trained': self.is_trained,
                'last_training_date': self.last_training_date,
                'ensemble_weights': self.ensemble_weights,
                'model_version': '1.0.0'
            }

            joblib.dump(model_data, file_path, compress=3)
            self.logger.info(f"TDEE模型已保存到: {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"保存TDEE模型失败: {e}")
            return False

    def load_model(self, file_path: str) -> bool:
        """从文件加载模型"""
        try:
            model_data = joblib.load(file_path)

            self.ensemble_models = model_data.get('ensemble_models', {})
            self.scaler = model_data.get('scaler', StandardScaler())
            self.label_encoders = model_data.get('label_encoders', {})
            self.user_metabolic_profiles = model_data.get('user_metabolic_profiles', {})
            self.accuracy_metrics = model_data.get('accuracy_metrics', {})
            self.feature_importance = model_data.get('feature_importance', {})
            self.is_trained = model_data.get('is_trained', False)
            self.last_training_date = model_data.get('last_training_date')
            self.ensemble_weights = model_data.get('ensemble_weights', self.ensemble_weights)

            self.logger.info(f"TDEE模型已从文件加载: {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"加载TDEE模型失败: {e}")
            return False


# 导出类和函数
__all__ = [
    'TDEEFeatures',
    'TDEEPrediction',
    'TDEECalculatorAI'
]


if __name__ == "__main__":
    # TDEE计算器测试
    print("=== AI智能减脂监控系统 - TDEE计算器测试 ===")

    # 创建TDEE计算器
    calculator = TDEECalculatorAI()

    # 测试特征数据
    test_features = TDEEFeatures(
        weight_kg=70.0,
        height_cm=175.0,
        age=25,
        gender='male',
        body_fat_percentage=15.0,
        exercise_minutes_daily=45.0,
        exercise_intensity_avg=6.0,
        steps_daily=8000,
        job_activity_level='light',
        sleep_hours_daily=7.5,
        stress_level=4.0
    )

    print(f"测试特征: {test_features.weight_kg}kg, {test_features.height_cm}cm, {test_features.age}岁")

    # 传统方法计算
    traditional_tdee = calculator.calculate_traditional_tdee(test_features)
    print(f"传统TDEE计算: {traditional_tdee:.0f} kcal/day")

    # AI预测（未训练状态）
    prediction = calculator.predict(test_features)
    print(f"AI预测TDEE: {prediction.predicted_tdee:.0f} kcal/day")
    print(f"置信度: {prediction.confidence_score:.2%}")
    print(f"预测方法: {prediction.method_used}")
    print(f"BMR估算: {prediction.bmr_estimated:.0f} kcal/day")
    print(f"活动系数: {prediction.activity_factor:.2f}")

    # 显示模型摘要
    summary = calculator.get_model_summary()
    print(f"\n模型状态:")
    print(f"- 已训练: {summary['is_trained']}")
    print(f"- 集成模型: {summary['ensemble_models']}")
    print(f"- 预测历史: {summary['prediction_history_count']} 条")

    print("\nTDEE计算器测试完成！")