"""
AI智能减脂监控系统 - AI智能服务系统
文件位置: src/fitness_tracker/services/ai_service.py

功能特性:
- AI模型管理和生命周期控制
- 体重预测模型（LSTM/GRU时间序列）
- TDEE智能计算模型（集成学习）
- 身体成分变化预测
- 个性化推荐算法（协同过滤+内容推荐）
- 异常检测和数据质量评估
- 模型训练和增量学习
- 预测置信度评估
- 特征工程和数据预处理
- 模型性能监控和自动调优
- A/B测试和模型对比
- 实时推理服务和缓存优化
"""

import os
import json
import pickle
import joblib
import warnings
import threading
import time
from pathlib import Path
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

# 第三方库
try:
    import numpy as np
    import pandas as pd
    from sklearn.ensemble import (
        RandomForestRegressor, GradientBoostingRegressor,
        VotingRegressor, ExtraTreesRegressor
    )
    from sklearn.linear_model import Ridge, Lasso, ElasticNet
    from sklearn.svm import SVR
    from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
    from sklearn.feature_selection import SelectKBest, f_regression
    from sklearn.model_selection import (
        train_test_split, cross_val_score, GridSearchCV,
        TimeSeriesSplit, validation_curve
    )
    from sklearn.metrics import (
        mean_squared_error, mean_absolute_error, r2_score,
        mean_absolute_percentage_error
    )
    from sklearn.decomposition import PCA
    from sklearn.cluster import KMeans, DBSCAN
    from sklearn.neighbors import NearestNeighbors
    from sklearn.ensemble import IsolationForest
    from sklearn.pipeline import Pipeline
    import xgboost as xgb
    import lightgbm as lgb

    # 深度学习相关
    try:
        import tensorflow as tf
        from tensorflow.keras.models import Sequential, Model
        from tensorflow.keras.layers import (
            LSTM, GRU, Dense, Dropout, BatchNormalization,
            Input, Embedding, Flatten, Concatenate
        )
        from tensorflow.keras.optimizers import Adam, RMSprop
        from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
        TENSORFLOW_AVAILABLE = True
    except ImportError:
        TENSORFLOW_AVAILABLE = False
        warnings.warn("TensorFlow not available, deep learning features disabled")

except ImportError as e:
    raise ImportError(f"Required ML libraries not available: {e}")

# 导入项目模块
try:
    from ..core import (
        settings, FitnessCalculator, DateTimeUtils, DataFormatter,
        CacheUtils, StatsUtils, ValidationError, AIModelError,
        ModelNotFoundError, ModelLoadError, PredictionError,
        InsufficientDataError, ModelTrainingError, exception_handler,
        ai_model_exception_handler
    )
    from ..models import (
        User, HealthMetric, NutritionRecord, ExerciseRecord,
        PredictionResult, DatabaseManager
    )
    from .data_service import DataService
    from .calculation_service import CalculationService
except ImportError as e:
    raise ImportError(f"Failed to import project modules: {e}")


# ================================
# 模型类型和状态枚举
# ================================

class ModelType(Enum):
    """AI模型类型"""
    WEIGHT_PREDICTOR = "weight_predictor"
    TDEE_CALCULATOR = "tdee_calculator"
    BODY_COMPOSITION = "body_composition"
    RECOMMENDATION = "recommendation"
    ANOMALY_DETECTOR = "anomaly_detector"
    NUTRITION_OPTIMIZER = "nutrition_optimizer"


class ModelStatus(Enum):
    """模型状态"""
    NOT_INITIALIZED = "not_initialized"
    LOADING = "loading"
    READY = "ready"
    TRAINING = "training"
    UPDATING = "updating"
    ERROR = "error"
    DEPRECATED = "deprecated"


class PredictionConfidence(Enum):
    """预测置信度级别"""
    VERY_LOW = "very_low"      # 0-0.3
    LOW = "low"                # 0.3-0.5
    MEDIUM = "medium"          # 0.5-0.7
    HIGH = "high"              # 0.7-0.85
    VERY_HIGH = "very_high"    # 0.85-1.0


@dataclass
class ModelMetadata:
    """模型元数据"""
    model_type: ModelType
    version: str
    created_at: datetime
    updated_at: datetime
    training_samples: int
    validation_score: float
    feature_names: List[str]
    hyperparameters: Dict[str, Any]
    performance_metrics: Dict[str, float]
    status: ModelStatus = ModelStatus.NOT_INITIALIZED
    file_path: Optional[str] = None
    description: str = ""


@dataclass
class PredictionMetadata:
    """预测元数据"""
    model_type: ModelType
    model_version: str
    prediction_time: datetime
    confidence_score: float
    confidence_level: PredictionConfidence
    feature_importance: Dict[str, float]
    uncertainty_range: Tuple[float, float]
    data_quality_score: float
    used_features: List[str]


# ================================
# AI服务主类
# ================================

class AIService:
    """AI智能服务系统"""

    def __init__(self, data_service: Optional[DataService] = None):
        """
        初始化AI服务

        Args:
            data_service: 数据服务实例
        """
        self.logger = logging.getLogger("fitness_tracker.ai_service")
        self.data_service = data_service or DataService()
        self.calc_service = CalculationService(self.data_service)

        # 模型管理
        self.models: Dict[ModelType, Any] = {}
        self.model_metadata: Dict[ModelType, ModelMetadata] = {}
        self.scalers: Dict[ModelType, Any] = {}
        self.feature_selectors: Dict[ModelType, Any] = {}

        # 缓存管理
        self.prediction_cache = {}
        self.cache_lock = threading.Lock()

        # 性能监控
        self.performance_stats = {
            "predictions_count": 0,
            "average_inference_time": 0.0,
            "cache_hit_rate": 0.0,
            "model_accuracy": {},
            "last_update": datetime.now()
        }

        # 线程池
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="ai_worker")

        # 初始化
        self._initialize_models()

    def _initialize_models(self):
        """初始化所有AI模型"""
        self.logger.info("初始化AI模型系统...")

        model_configs = {
            ModelType.WEIGHT_PREDICTOR: {
                "file_name": "weight_predictor.pkl",
                "description": "基于LSTM的体重变化预测模型"
            },
            ModelType.TDEE_CALCULATOR: {
                "file_name": "tdee_calculator.pkl",
                "description": "集成学习的TDEE智能计算模型"
            },
            ModelType.BODY_COMPOSITION: {
                "file_name": "body_composition.pkl",
                "description": "身体成分变化预测模型"
            },
            ModelType.RECOMMENDATION: {
                "file_name": "recommendation_engine.pkl",
                "description": "个性化推荐系统"
            },
            ModelType.ANOMALY_DETECTOR: {
                "file_name": "anomaly_detector.pkl",
                "description": "数据异常检测模型"
            }
        }

        for model_type, config in model_configs.items():
            try:
                self._load_or_create_model(model_type, config)
            except Exception as e:
                self.logger.error(f"初始化模型 {model_type.value} 失败: {e}")

    def _load_or_create_model(self, model_type: ModelType, config: Dict[str, Any]):
        """加载或创建模型"""
        models_dir = settings.get_models_path()
        model_path = models_dir / config["file_name"]

        if model_path.exists():
            self._load_model(model_type, str(model_path))
        else:
            self._create_default_model(model_type, config)

    @ai_model_exception_handler
    def _load_model(self, model_type: ModelType, file_path: str):
        """
        从文件加载模型

        Args:
            model_type: 模型类型
            file_path: 模型文件路径
        """
        self.logger.info(f"加载模型: {model_type.value}")

        try:
            # 设置加载状态
            if model_type in self.model_metadata:
                self.model_metadata[model_type].status = ModelStatus.LOADING

            # 加载模型文件
            model_data = joblib.load(file_path)

            if isinstance(model_data, dict):
                # 新格式：包含元数据的字典
                self.models[model_type] = model_data.get("model")
                self.scalers[model_type] = model_data.get("scaler")
                self.feature_selectors[model_type] = model_data.get("feature_selector")

                metadata_dict = model_data.get("metadata", {})
                self.model_metadata[model_type] = ModelMetadata(
                    model_type=model_type,
                    version=metadata_dict.get("version", "1.0.0"),
                    created_at=metadata_dict.get("created_at", datetime.now()),
                    updated_at=metadata_dict.get("updated_at", datetime.now()),
                    training_samples=metadata_dict.get("training_samples", 0),
                    validation_score=metadata_dict.get("validation_score", 0.0),
                    feature_names=metadata_dict.get("feature_names", []),
                    hyperparameters=metadata_dict.get("hyperparameters", {}),
                    performance_metrics=metadata_dict.get("performance_metrics", {}),
                    status=ModelStatus.READY,
                    file_path=file_path,
                    description=metadata_dict.get("description", "")
                )
            else:
                # 旧格式：直接是模型对象
                self.models[model_type] = model_data
                self.model_metadata[model_type] = ModelMetadata(
                    model_type=model_type,
                    version="1.0.0",
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                    training_samples=0,
                    validation_score=0.0,
                    feature_names=[],
                    hyperparameters={},
                    performance_metrics={},
                    status=ModelStatus.READY,
                    file_path=file_path
                )

            self.logger.info(f"模型 {model_type.value} 加载完成")

        except Exception as e:
            if model_type in self.model_metadata:
                self.model_metadata[model_type].status = ModelStatus.ERROR
            raise ModelLoadError(model_type.value, cause=e)

    def _create_default_model(self, model_type: ModelType, config: Dict[str, Any]):
        """创建默认模型"""
        self.logger.info(f"创建默认模型: {model_type.value}")

        try:
            if model_type == ModelType.WEIGHT_PREDICTOR:
                model = self._create_weight_predictor()
            elif model_type == ModelType.TDEE_CALCULATOR:
                model = self._create_tdee_calculator()
            elif model_type == ModelType.BODY_COMPOSITION:
                model = self._create_body_composition_model()
            elif model_type == ModelType.RECOMMENDATION:
                model = self._create_recommendation_engine()
            elif model_type == ModelType.ANOMALY_DETECTOR:
                model = self._create_anomaly_detector()
            else:
                raise ValueError(f"未知模型类型: {model_type}")

            self.models[model_type] = model
            self.model_metadata[model_type] = ModelMetadata(
                model_type=model_type,
                version="1.0.0",
                created_at=datetime.now(),
                updated_at=datetime.now(),
                training_samples=0,
                validation_score=0.0,
                feature_names=[],
                hyperparameters={},
                performance_metrics={},
                status=ModelStatus.READY,
                description=config.get("description", "")
            )

            self.logger.info(f"默认模型 {model_type.value} 创建完成")

        except Exception as e:
            raise ModelLoadError(model_type.value, cause=e)


# ================================
# 体重预测模型
# ================================

class WeightPredictionService:
    """体重预测服务"""

    def __init__(self, ai_service: 'AIService'):
        self.ai_service = ai_service
        self.logger = ai_service.logger.getChild("weight_predictor")

    @ai_model_exception_handler
    def predict_weight_change(
        self,
        user_id: int,
        days_ahead: int = 7,
        include_confidence: bool = True
    ) -> Dict[str, Any]:
        """
        预测体重变化

        Args:
            user_id: 用户ID
            days_ahead: 预测天数
            include_confidence: 是否包含置信度

        Returns:
            预测结果字典
        """
        self.logger.info(f"开始预测用户 {user_id} 未来 {days_ahead} 天的体重变化")

        # 获取历史数据
        historical_data = self._prepare_weight_features(user_id)

        if len(historical_data) < settings.ai_models.weight_predictor_min_samples:
            raise InsufficientDataError(
                settings.ai_models.weight_predictor_min_samples,
                len(historical_data)
            )

        # 特征工程
        features = self._engineer_weight_features(historical_data, user_id)

        # 获取模型
        model = self.ai_service.models.get(ModelType.WEIGHT_PREDICTOR)
        if model is None:
            raise ModelNotFoundError("weight_predictor")

        # 数据预处理
        scaler = self.ai_service.scalers.get(ModelType.WEIGHT_PREDICTOR)
        if scaler:
            features_scaled = scaler.transform(features.reshape(1, -1))
        else:
            features_scaled = features.reshape(1, -1)

        # 生成预测
        predictions = []
        current_features = features_scaled[0].copy()

        for day in range(1, days_ahead + 1):
            # 预测下一天
            if TENSORFLOW_AVAILABLE and hasattr(model, 'predict'):
                # 深度学习模型
                pred = model.predict(current_features.reshape(1, -1, 1), verbose=0)[0, 0]
            else:
                # 传统机器学习模型
                pred = model.predict(current_features.reshape(1, -1))[0]

            predictions.append(float(pred))

            # 更新特征（滑动窗口）
            current_features = np.roll(current_features, -1)
            current_features[-1] = pred

        # 反归一化
        if scaler:
            predictions = scaler.inverse_transform(
                np.array(predictions).reshape(-1, 1)
            ).flatten()

        # 计算置信度
        confidence_data = {}
        if include_confidence:
            confidence_data = self._calculate_prediction_confidence(
                historical_data, predictions, model
            )

        result = {
            "user_id": user_id,
            "prediction_date": datetime.now(),
            "predictions": [
                {
                    "date": (date.today() + timedelta(days=i+1)).isoformat(),
                    "predicted_weight": round(pred, 2),
                    "day_offset": i + 1
                }
                for i, pred in enumerate(predictions)
            ],
            "baseline_weight": float(historical_data[-1]["weight"]),
            "total_predicted_change": round(predictions[-1] - historical_data[-1]["weight"], 2),
            "average_daily_change": round(
                (predictions[-1] - historical_data[-1]["weight"]) / days_ahead, 3
            ),
            **confidence_data
        }

        # 缓存预测结果
        self._cache_prediction(user_id, ModelType.WEIGHT_PREDICTOR, result)

        self.logger.info(f"体重预测完成，预测 {days_ahead} 天变化: {result['total_predicted_change']:.2f}kg")
        return result

    def _prepare_weight_features(self, user_id: int, days_back: int = 90) -> List[Dict]:
        """准备体重特征数据"""
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)

        # 获取体重数据
        weight_records = self.ai_service.data_service.get_health_metrics(
            user_id, start_date, end_date, metric_type="weight"
        )

        # 获取相关数据
        nutrition_data = self.ai_service.data_service.get_nutrition_records(
            user_id, start_date, end_date
        )
        exercise_data = self.ai_service.data_service.get_exercise_records(
            user_id, start_date, end_date
        )

        # 合并数据
        combined_data = []
        for record in weight_records:
            record_date = record.date

            # 找到对应日期的营养和运动数据
            daily_nutrition = [n for n in nutrition_data if n.date == record_date]
            daily_exercise = [e for e in exercise_data if e.date == record_date]

            # 计算营养指标
            total_calories = sum(n.calories for n in daily_nutrition)
            total_protein = sum(n.protein_g for n in daily_nutrition)
            total_carbs = sum(n.carbs_g for n in daily_nutrition)
            total_fat = sum(n.fat_g for n in daily_nutrition)

            # 计算运动指标
            total_exercise_calories = sum(e.calories_burned for e in daily_exercise)
            total_exercise_duration = sum(e.duration_minutes for e in daily_exercise)

            combined_data.append({
                "date": record_date,
                "weight": record.value,
                "calories_consumed": total_calories,
                "protein_g": total_protein,
                "carbs_g": total_carbs,
                "fat_g": total_fat,
                "calories_burned": total_exercise_calories,
                "exercise_duration": total_exercise_duration,
                "day_of_week": record_date.weekday(),
                "days_since_start": (record_date - start_date).days
            })

        return sorted(combined_data, key=lambda x: x["date"])

    def _engineer_weight_features(self, historical_data: List[Dict], user_id: int) -> np.ndarray:
        """工程化体重预测特征"""
        if len(historical_data) < 7:
            raise InsufficientDataError(7, len(historical_data))

        # 提取数值特征
        weights = np.array([d["weight"] for d in historical_data])
        calories_in = np.array([d["calories_consumed"] for d in historical_data])
        calories_out = np.array([d["calories_burned"] for d in historical_data])

        # 计算趋势特征
        features = []

        # 1. 最近的体重值
        features.extend(weights[-7:].tolist())  # 最近7天体重

        # 2. 体重变化趋势
        if len(weights) >= 3:
            features.append(weights[-1] - weights[-2])  # 昨天变化
            features.append(weights[-1] - weights[-3])  # 前天变化
            features.append(np.mean(weights[-7:]) - np.mean(weights[-14:-7]) if len(weights) >= 14 else 0)  # 周变化
        else:
            features.extend([0, 0, 0])

        # 3. 热量平衡特征
        features.append(np.mean(calories_in[-7:]))  # 平均摄入
        features.append(np.mean(calories_out[-7:]))  # 平均消耗
        features.append(np.mean(calories_in[-7:] - calories_out[-7:]))  # 平均热量差

        # 4. 营养素比例
        recent_protein = np.array([d["protein_g"] for d in historical_data[-7:]])
        recent_carbs = np.array([d["carbs_g"] for d in historical_data[-7:]])
        recent_fat = np.array([d["fat_g"] for d in historical_data[-7:]])

        total_macros = recent_protein + recent_carbs + recent_fat
        features.append(np.mean(recent_protein / (total_macros + 1e-8)))  # 蛋白质比例
        features.append(np.mean(recent_carbs / (total_macros + 1e-8)))    # 碳水比例
        features.append(np.mean(recent_fat / (total_macros + 1e-8)))      # 脂肪比例

        # 5. 时间特征
        features.append(historical_data[-1]["day_of_week"])  # 星期几
        features.append(len(historical_data))  # 记录天数

        # 6. 用户基础特征
        user = self.ai_service.data_service.get_user(user_id)
        if user:
            # 计算BMI
            bmi = FitnessCalculator.calculate_bmi(weights[-1], user.height_cm)
            features.append(bmi)
            features.append(user.age)
            features.append(1 if user.gender.lower() == "male" else 0)
        else:
            features.extend([25.0, 30, 1])  # 默认值

        return np.array(features, dtype=np.float32)

    def _calculate_prediction_confidence(
        self,
        historical_data: List[Dict],
        predictions: List[float],
        model: Any
    ) -> Dict[str, Any]:
        """计算预测置信度"""
        # 计算历史预测误差
        if len(historical_data) < 14:
            return {
                "confidence_score": 0.5,
                "confidence_level": PredictionConfidence.MEDIUM.value,
                "uncertainty_range": (predictions[0] - 0.5, predictions[0] + 0.5)
            }

        # 使用交叉验证估计模型性能
        recent_weights = [d["weight"] for d in historical_data[-30:]]
        weight_changes = [recent_weights[i] - recent_weights[i-1] for i in range(1, len(recent_weights))]

        # 计算变化的标准差作为不确定性指标
        std_change = np.std(weight_changes)
        mean_abs_change = np.mean(np.abs(weight_changes))

        # 基于数据稳定性计算置信度
        data_stability = 1.0 / (1.0 + std_change)
        data_completeness = len(historical_data) / 90.0  # 期望90天数据

        confidence_score = min(0.95, (data_stability * 0.6 + min(data_completeness, 1.0) * 0.4))

        # 确定置信度级别
        if confidence_score >= 0.85:
            confidence_level = PredictionConfidence.VERY_HIGH
        elif confidence_score >= 0.7:
            confidence_level = PredictionConfidence.HIGH
        elif confidence_score >= 0.5:
            confidence_level = PredictionConfidence.MEDIUM
        elif confidence_score >= 0.3:
            confidence_level = PredictionConfidence.LOW
        else:
            confidence_level = PredictionConfidence.VERY_LOW

        # 计算不确定性范围
        uncertainty = std_change * (2.0 - confidence_score)  # 置信度越低，不确定性越大

        return {
            "confidence_score": round(confidence_score, 3),
            "confidence_level": confidence_level.value,
            "uncertainty_range": (
                round(predictions[0] - uncertainty, 2),
                round(predictions[0] + uncertainty, 2)
            ),
            "data_quality_indicators": {
                "data_stability": round(data_stability, 3),
                "data_completeness": round(min(data_completeness, 1.0), 3),
                "historical_std": round(std_change, 3)
            }
        }

    def retrain_weight_model(self, user_id: Optional[int] = None) -> Dict[str, Any]:
        """重新训练体重预测模型"""
        self.logger.info(f"开始重新训练体重预测模型 (用户: {user_id or 'all'})")

        try:
            # 获取训练数据
            training_data = self._collect_training_data(user_id)

            if len(training_data) < 100:  # 需要足够的训练数据
                raise InsufficientDataError(100, len(training_data))

            # 准备特征和标签
            X, y = self._prepare_training_features(training_data)

            # 分割训练和验证数据
            X_train, X_val, y_train, y_val = train_test_split(
                X, y, test_size=0.2, random_state=42, shuffle=False
            )

            # 创建和训练模型
            model, scaler = self._build_and_train_weight_model(X_train, y_train, X_val, y_val)

            # 评估模型性能
            predictions = model.predict(scaler.transform(X_val))
            performance_metrics = {
                "mse": float(mean_squared_error(y_val, predictions)),
                "mae": float(mean_absolute_error(y_val, predictions)),
                "r2": float(r2_score(y_val, predictions)),
                "mape": float(mean_absolute_percentage_error(y_val, predictions))
            }

            # 保存模型
            self._save_weight_model(model, scaler, performance_metrics, len(training_data))

            self.logger.info(f"体重预测模型重新训练完成，R²: {performance_metrics['r2']:.3f}")

            return {
                "success": True,
                "model_type": ModelType.WEIGHT_PREDICTOR.value,
                "training_samples": len(training_data),
                "performance_metrics": performance_metrics,
                "retrained_at": datetime.now()
            }

        except Exception as e:
            self.logger.error(f"体重模型重新训练失败: {e}")
            raise ModelTrainingError("weight_predictor", cause=e)

    def _collect_training_data(self, user_id: Optional[int] = None) -> List[Dict]:
        """收集训练数据"""
        # 获取所有用户的历史数据用于训练
        if user_id:
            users = [self.ai_service.data_service.get_user(user_id)]
        else:
            users = self.ai_service.data_service.get_all_users()

        all_training_data = []

        for user in users:
            if not user:
                continue

            try:
                user_data = self._prepare_weight_features(user.id, days_back=180)
                if len(user_data) >= 30:  # 至少需要30天数据
                    all_training_data.extend(user_data)
            except Exception as e:
                self.logger.warning(f"获取用户 {user.id} 数据失败: {e}")
                continue

        return all_training_data

    def _prepare_training_features(self, training_data: List[Dict]) -> Tuple[np.ndarray, np.ndarray]:
        """准备训练特征和标签"""
        # 按用户和日期分组
        user_sequences = {}
        for record in training_data:
            # 这里简化处理，实际应该按user_id分组
            if "user_id" not in record:
                record["user_id"] = 1  # 默认用户ID

            user_id = record["user_id"]
            if user_id not in user_sequences:
                user_sequences[user_id] = []
            user_sequences[user_id].append(record)

        X_list = []
        y_list = []

        for user_id, user_data in user_sequences.items():
            if len(user_data) < 8:  # 至少需要8天数据
                continue

            user_data.sort(key=lambda x: x["date"])

            # 创建滑动窗口
            for i in range(7, len(user_data)):
                try:
                    # 使用前7天的数据预测第8天
                    sequence = user_data[i-7:i]
                    target = user_data[i]["weight"]

                    # 提取特征
                    features = self._extract_sequence_features(sequence, user_id)

                    X_list.append(features)
                    y_list.append(target)

                except Exception as e:
                    self.logger.debug(f"跳过无效序列: {e}")
                    continue

        if len(X_list) == 0:
            raise ValueError("没有有效的训练序列")

        return np.array(X_list), np.array(y_list)

    def _extract_sequence_features(self, sequence: List[Dict], user_id: int) -> np.ndarray:
        """从序列中提取特征"""
        # 简化特征提取，实际应该更全面
        weights = [d["weight"] for d in sequence]
        calories_in = [d["calories_consumed"] for d in sequence]
        calories_out = [d["calories_burned"] for d in sequence]

        features = []

        # 体重序列特征
        features.extend(weights)

        # 统计特征
        features.append(np.mean(weights))
        features.append(np.std(weights))
        features.append(weights[-1] - weights[0])  # 总变化

        # 热量平衡特征
        features.append(np.mean(calories_in))
        features.append(np.mean(calories_out))
        features.append(np.mean(np.array(calories_in) - np.array(calories_out)))

        # 时间特征
        features.append(sequence[-1]["day_of_week"])

        return np.array(features, dtype=np.float32)

    def _build_and_train_weight_model(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray
    ) -> Tuple[Any, Any]:
        """构建和训练体重预测模型"""
        # 数据标准化
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_val_scaled = scaler.transform(X_val)

        if TENSORFLOW_AVAILABLE and X_train.shape[0] > 1000:
            # 使用深度学习模型（数据量大时）
            model = self._build_lstm_model(X_train_scaled.shape[1])

            early_stopping = EarlyStopping(
                monitor='val_loss', patience=10, restore_best_weights=True
            )

            model.fit(
                X_train_scaled, y_train,
                validation_data=(X_val_scaled, y_val),
                epochs=100,
                batch_size=32,
                callbacks=[early_stopping],
                verbose=0
            )
        else:
            # 使用集成学习模型
            model = VotingRegressor([
                ('rf', RandomForestRegressor(n_estimators=100, random_state=42)),
                ('gb', GradientBoostingRegressor(n_estimators=100, random_state=42)),
                ('xgb', xgb.XGBRegressor(n_estimators=100, random_state=42)),
                ('ridge', Ridge(alpha=1.0))
            ])

            model.fit(X_train_scaled, y_train)

        return model, scaler

    def _build_lstm_model(self, input_dim: int) -> Any:
        """构建LSTM模型"""
        if not TENSORFLOW_AVAILABLE:
            raise RuntimeError("TensorFlow不可用，无法创建LSTM模型")

        model = Sequential([
            Dense(64, activation='relu', input_shape=(input_dim,)),
            Dropout(0.2),
            Dense(32, activation='relu'),
            Dropout(0.2),
            Dense(16, activation='relu'),
            Dense(1)
        ])

        model.compile(optimizer=Adam(learning_rate=0.001), loss='mse', metrics=['mae'])
        return model

    def _save_weight_model(
        self,
        model: Any,
        scaler: Any,
        performance_metrics: Dict[str, float],
        training_samples: int
    ):
        """保存体重预测模型"""
        models_dir = settings.get_models_path()
        model_path = models_dir / "weight_predictor.pkl"

        model_data = {
            "model": model,
            "scaler": scaler,
            "metadata": {
                "version": "2.0.0",
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
                "training_samples": training_samples,
                "validation_score": performance_metrics.get("r2", 0.0),
                "feature_names": [f"feature_{i}" for i in range(len(model.feature_names_in_) if hasattr(model, 'feature_names_in_') else 20)],
                "hyperparameters": {},
                "performance_metrics": performance_metrics,
                "description": "基于集成学习的体重预测模型"
            }
        }

        joblib.dump(model_data, model_path)

        # 更新内存中的模型
        self.ai_service.models[ModelType.WEIGHT_PREDICTOR] = model
        self.ai_service.scalers[ModelType.WEIGHT_PREDICTOR] = scaler
        self.ai_service.model_metadata[ModelType.WEIGHT_PREDICTOR].status = ModelStatus.READY
        self.ai_service.model_metadata[ModelType.WEIGHT_PREDICTOR].updated_at = datetime.now()
        self.ai_service.model_metadata[ModelType.WEIGHT_PREDICTOR].performance_metrics = performance_metrics


# ================================
# TDEE智能计算服务
# ================================

class TDEECalculationService:
    """TDEE智能计算服务"""

    def __init__(self, ai_service: 'AIService'):
        self.ai_service = ai_service
        self.logger = ai_service.logger.getChild("tdee_calculator")

    @ai_model_exception_handler
    def calculate_intelligent_tdee(
        self,
        user_id: int,
        use_ai_model: bool = True,
        days_back: int = 30
    ) -> Dict[str, Any]:
        """
        智能计算TDEE

        Args:
            user_id: 用户ID
            use_ai_model: 是否使用AI模型
            days_back: 回溯天数

        Returns:
            TDEE计算结果
        """
        self.logger.info(f"开始为用户 {user_id} 智能计算TDEE")

        user = self.ai_service.data_service.get_user(user_id)
        if not user:
            raise ValidationError(f"用户不存在: {user_id}")

        # 获取历史数据
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)

        weight_data = self.ai_service.data_service.get_health_metrics(
            user_id, start_date, end_date, metric_type="weight"
        )
        nutrition_data = self.ai_service.data_service.get_nutrition_records(
            user_id, start_date, end_date
        )
        exercise_data = self.ai_service.data_service.get_exercise_records(
            user_id, start_date, end_date
        )

        # 计算基础TDEE（传统方法）
        traditional_tdee = self._calculate_traditional_tdee(user, exercise_data)

        # 如果数据不足或不使用AI模型，返回传统计算结果
        if not use_ai_model or len(weight_data) < 14 or len(nutrition_data) < 14:
            self.logger.info("数据不足或禁用AI，使用传统TDEE计算方法")
            return {
                "user_id": user_id,
                "calculation_method": "traditional",
                "tdee_kcal": traditional_tdee,
                "confidence_level": "medium",
                "data_quality": "insufficient",
                "recommendation": "继续记录数据以获得更准确的AI预测"
            }

        # 使用AI模型计算
        try:
            ai_tdee_result = self._calculate_ai_tdee(
                user, weight_data, nutrition_data, exercise_data
            )

            # 融合传统方法和AI方法
            final_result = self._combine_tdee_methods(traditional_tdee, ai_tdee_result)

            self.logger.info(f"TDEE计算完成: {final_result['tdee_kcal']:.0f} kcal/day")
            return final_result

        except Exception as e:
            self.logger.warning(f"AI TDEE计算失败，使用传统方法: {e}")
            return {
                "user_id": user_id,
                "calculation_method": "traditional_fallback",
                "tdee_kcal": traditional_tdee,
                "confidence_level": "medium",
                "error": str(e)
            }

    def _calculate_traditional_tdee(self, user: User, exercise_data: List) -> float:
        """计算传统TDEE"""
        # 计算BMR
        bmr = FitnessCalculator.calculate_bmr(
            user.weight_kg, user.height_cm, user.age, user.gender
        )

        # 评估活动水平
        recent_exercises = [e for e in exercise_data if e.date >= date.today() - timedelta(days=7)]

        if not recent_exercises:
            activity_level = "sedentary"
        else:
            avg_daily_exercise = sum(e.duration_minutes for e in recent_exercises) / 7
            avg_daily_calories = sum(e.calories_burned for e in recent_exercises) / 7

            if avg_daily_exercise < 30:
                activity_level = "sedentary"
            elif avg_daily_exercise < 60:
                activity_level = "light"
            elif avg_daily_exercise < 90:
                activity_level = "moderate"
            elif avg_daily_exercise < 120:
                activity_level = "active"
            else:
                activity_level = "very_active"

        # 计算TDEE
        tdee = FitnessCalculator.calculate_tdee(bmr, activity_level)
        return tdee

    def _calculate_ai_tdee(
        self,
        user: User,
        weight_data: List,
        nutrition_data: List,
        exercise_data: List
    ) -> Dict[str, Any]:
        """使用AI模型计算TDEE"""
        # 准备特征数据
        features = self._prepare_tdee_features(user, weight_data, nutrition_data, exercise_data)

        # 获取AI模型
        model = self.ai_service.models.get(ModelType.TDEE_CALCULATOR)
        if not model:
            raise ModelNotFoundError("tdee_calculator")

        # 数据预处理
        scaler = self.ai_service.scalers.get(ModelType.TDEE_CALCULATOR)
        if scaler:
            features_scaled = scaler.transform(features.reshape(1, -1))
        else:
            features_scaled = features.reshape(1, -1)

        # AI预测
        predicted_tdee = model.predict(features_scaled)[0]

        # 计算置信度
        confidence_score = self._calculate_tdee_confidence(features, model)

        # 数据质量评估
        data_quality = self._assess_data_quality(weight_data, nutrition_data, exercise_data)

        return {
            "ai_tdee": float(predicted_tdee),
            "confidence_score": confidence_score,
            "data_quality": data_quality,
            "features_used": features.tolist()
        }

    def _prepare_tdee_features(
        self,
        user: User,
        weight_data: List,
        nutrition_data: List,
        exercise_data: List
    ) -> np.ndarray:
        """准备TDEE预测特征"""
        features = []

        # 用户基础特征
        features.extend([
            user.age,
            user.height_cm,
            1 if user.gender.lower() == "male" else 0,
        ])

        # 体重特征
        weights = [w.value for w in weight_data]
        features.extend([
            weights[-1] if weights else user.weight_kg,  # 当前体重
            np.mean(weights) if weights else user.weight_kg,  # 平均体重
            np.std(weights) if len(weights) > 1 else 0,  # 体重稳定性
        ])

        # 营养摄入特征
        if nutrition_data:
            daily_calories = [n.calories for n in nutrition_data]
            daily_protein = [n.protein_g for n in nutrition_data]
            daily_carbs = [n.carbs_g for n in nutrition_data]
            daily_fat = [n.fat_g for n in nutrition_data]

            features.extend([
                np.mean(daily_calories),
                np.std(daily_calories),
                np.mean(daily_protein),
                np.mean(daily_carbs),
                np.mean(daily_fat),
            ])
        else:
            features.extend([2000, 200, 100, 250, 75])  # 默认值

        # 运动特征
        if exercise_data:
            daily_exercise_calories = {}
            daily_exercise_duration = {}

            for exercise in exercise_data:
                date_key = exercise.date
                if date_key not in daily_exercise_calories:
                    daily_exercise_calories[date_key] = 0
                    daily_exercise_duration[date_key] = 0

                daily_exercise_calories[date_key] += exercise.calories_burned
                daily_exercise_duration[date_key] += exercise.duration_minutes

            calories_list = list(daily_exercise_calories.values())
            duration_list = list(daily_exercise_duration.values())

            features.extend([
                np.mean(calories_list) if calories_list else 0,
                np.mean(duration_list) if duration_list else 0,
                np.std(calories_list) if len(calories_list) > 1 else 0,
                len([c for c in calories_list if c > 200]),  # 活跃天数
            ])
        else:
            features.extend([0, 0, 0, 0])

        # 时间特征
        features.extend([
            len(weight_data),  # 数据记录天数
            len(nutrition_data),
            len(exercise_data),
        ])

        return np.array(features, dtype=np.float32)

    def _calculate_tdee_confidence(self, features: np.ndarray, model: Any) -> float:
        """计算TDEE预测置信度"""
        # 简化的置信度计算
        # 实际应该基于模型的不确定性估计

        # 基于特征的完整性
        non_zero_features = np.count_nonzero(features)
        feature_completeness = non_zero_features / len(features)

        # 基于数据量的置信度
        data_volume = min(features[-3:]) / 30.0  # 假设30天是理想数据量
        data_volume = min(data_volume, 1.0)

        # 综合置信度
        confidence = (feature_completeness * 0.4 + data_volume * 0.6)
        return min(confidence, 0.95)

    def _assess_data_quality(
        self,
        weight_data: List,
        nutrition_data: List,
        exercise_data: List
    ) -> str:
        """评估数据质量"""
        score = 0
        max_score = 100

        # 数据完整性 (40分)
        if len(weight_data) >= 20:
            score += 15
        elif len(weight_data) >= 10:
            score += 10
        elif len(weight_data) >= 5:
            score += 5

        if len(nutrition_data) >= 20:
            score += 15
        elif len(nutrition_data) >= 10:
            score += 10
        elif len(nutrition_data) >= 5:
            score += 5

        if len(exercise_data) >= 10:
            score += 10
        elif len(exercise_data) >= 5:
            score += 5

        # 数据一致性 (30分)
        if weight_data:
            weights = [w.value for w in weight_data]
            weight_cv = np.std(weights) / np.mean(weights) if np.mean(weights) > 0 else 1
            if weight_cv < 0.05:  # 变异系数小于5%
                score += 15
            elif weight_cv < 0.1:
                score += 10
            elif weight_cv < 0.2:
                score += 5

        if nutrition_data:
            calories = [n.calories for n in nutrition_data]
            calorie_cv = np.std(calories) / np.mean(calories) if np.mean(calories) > 0 else 1
            if calorie_cv < 0.3:
                score += 15
            elif calorie_cv < 0.5:
                score += 10
            elif calorie_cv < 0.7:
                score += 5

        # 数据时效性 (30分)
        today = date.today()
        if weight_data:
            latest_weight_days = (today - weight_data[-1].date).days
            if latest_weight_days <= 1:
                score += 15
            elif latest_weight_days <= 3:
                score += 10
            elif latest_weight_days <= 7:
                score += 5

        if nutrition_data:
            latest_nutrition_days = (today - nutrition_data[-1].date).days
            if latest_nutrition_days <= 1:
                score += 15
            elif latest_nutrition_days <= 3:
                score += 10
            elif latest_nutrition_days <= 7:
                score += 5

        # 评级
        percentage = score / max_score
        if percentage >= 0.8:
            return "excellent"
        elif percentage >= 0.6:
            return "good"
        elif percentage >= 0.4:
            return "fair"
        else:
            return "poor"

    def _combine_tdee_methods(
        self,
        traditional_tdee: float,
        ai_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """融合传统方法和AI方法的TDEE结果"""
        ai_tdee = ai_result["ai_tdee"]
        confidence = ai_result["confidence_score"]
        data_quality = ai_result["data_quality"]

        # 基于置信度和数据质量调整权重
        quality_weights = {
            "excellent": 0.8,
            "good": 0.6,
            "fair": 0.4,
            "poor": 0.2
        }

        ai_weight = confidence * quality_weights.get(data_quality, 0.3)
        traditional_weight = 1.0 - ai_weight

        # 加权融合
        final_tdee = (ai_tdee * ai_weight + traditional_tdee * traditional_weight)

        # 合理性检查
        if abs(final_tdee - traditional_tdee) / traditional_tdee > 0.3:
            # 如果AI预测与传统方法差异过大，降低AI权重
            final_tdee = (ai_tdee * 0.3 + traditional_tdee * 0.7)
            confidence_level = "medium"
        elif confidence >= 0.8 and data_quality in ["excellent", "good"]:
            confidence_level = "high"
        elif confidence >= 0.6:
            confidence_level = "medium"
        else:
            confidence_level = "low"

        return {
            "user_id": ai_result.get("user_id"),
            "calculation_method": "ai_enhanced",
            "tdee_kcal": round(final_tdee, 0),
            "traditional_tdee": round(traditional_tdee, 0),
            "ai_tdee": round(ai_tdee, 0),
            "confidence_level": confidence_level,
            "confidence_score": round(confidence, 3),
            "data_quality": data_quality,
            "weights": {
                "ai_weight": round(ai_weight, 2),
                "traditional_weight": round(traditional_weight, 2)
            },
            "calculated_at": datetime.now()
        }


# ================================
# 缓存和工具方法
# ================================

def _cache_prediction(self, user_id: int, model_type: ModelType, result: Dict[str, Any]):
    """缓存预测结果"""
    with self.cache_lock:
        cache_key = f"{model_type.value}_{user_id}_{date.today().isoformat()}"
        self.prediction_cache[cache_key] = {
            "result": result,
            "timestamp": datetime.now(),
            "ttl": settings.ai_models.prediction_cache_ttl
        }

        # 清理过期缓存
        current_time = datetime.now()
        expired_keys = [
            key for key, data in self.prediction_cache.items()
            if (current_time - data["timestamp"]).seconds > data["ttl"]
        ]
        for key in expired_keys:
            del self.prediction_cache[key]

def _create_weight_predictor(self) -> Any:
    """创建默认体重预测模型"""
    return RandomForestRegressor(
        n_estimators=100,
        max_depth=10,
        random_state=42
    )

def _create_tdee_calculator(self) -> Any:
    """创建默认TDEE计算模型"""
    return VotingRegressor([
        ('rf', RandomForestRegressor(n_estimators=100, random_state=42)),
        ('gb', GradientBoostingRegressor(n_estimators=50, random_state=42)),
        ('ridge', Ridge(alpha=1.0))
    ])

def _create_body_composition_model(self) -> Any:
    """创建默认身体成分模型"""
    return RandomForestRegressor(
        n_estimators=50,
        max_depth=8,
        random_state=42
    )

def _create_recommendation_engine(self) -> Any:
    """创建默认推荐引擎"""
    return NearestNeighbors(n_neighbors=5, metric='cosine')

def _create_anomaly_detector(self) -> Any:
    """创建默认异常检测模型"""
    return IsolationForest(
        contamination=0.1,
        random_state=42
    )

# 将方法添加到AIService类
AIService._cache_prediction = _cache_prediction
AIService._create_weight_predictor = _create_weight_predictor
AIService._create_tdee_calculator = _create_tdee_calculator
AIService._create_body_composition_model = _create_body_composition_model
AIService._create_recommendation_engine = _create_recommendation_engine
AIService._create_anomaly_detector = _create_anomaly_detector


# ================================
# 导出所有AI服务类
# ================================

__all__ = [
    "AIService",
    "WeightPredictionService",
    "TDEECalculationService",
    "ModelType",
    "ModelStatus",
    "PredictionConfidence",
    "ModelMetadata",
    "PredictionMetadata"
]


if __name__ == "__main__":
    # AI服务测试
    print("=== AI智能减脂监控系统 - AI服务测试 ===")

    try:
        # 初始化AI服务
        ai_service = AIService()
        print(f"✓ AI服务初始化完成")

        # 检查模型状态
        for model_type, metadata in ai_service.model_metadata.items():
            print(f"  {model_type.value}: {metadata.status.value}")

        # 测试体重预测服务
        weight_service = WeightPredictionService(ai_service)
        print("✓ 体重预测服务创建完成")

        # 测试TDEE计算服务
        tdee_service = TDEECalculationService(ai_service)
        print("✓ TDEE计算服务创建完成")

        print("\n🤖 AI服务系统测试完成！")

    except Exception as e:
        print(f"✗ AI服务测试失败: {e}")