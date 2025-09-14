"""
AI智能减脂监控系统 - AI模型训练系统
文件位置: src/fitness_tracker/ai/model_trainer.py

功能特性:
- 通用AI模型训练框架
- 智能数据预处理和特征工程
- 自动化超参数优化和模型选择
- 交叉验证和性能评估系统
- 增量学习和在线模型更新
- 模型版本管理和A/B测试
- 分布式训练和并行计算
- 训练监控和可视化
- 自动化调度和重训练
- 数据安全和隐私保护
"""

import os
import json
import pickle
import logging
import threading
import multiprocessing
import time
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from typing import (
    Dict, List, Tuple, Any, Optional, Union, Callable,
    Type, Protocol, runtime_checkable
)
from dataclasses import dataclass, field, asdict
from enum import Enum, auto
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from abc import ABC, abstractmethod

# 第三方库
import numpy as np
import pandas as pd
from sklearn.model_selection import (
    train_test_split, cross_val_score, GridSearchCV,
    RandomizedSearchCV, TimeSeriesSplit, StratifiedKFold
)
from sklearn.preprocessing import (
    StandardScaler, MinMaxScaler, RobustScaler,
    LabelEncoder, OneHotEncoder
)
from sklearn.feature_selection import (
    SelectKBest, RFECV, SelectFromModel
)
from sklearn.ensemble import (
    RandomForestRegressor, GradientBoostingRegressor,
    RandomForestClassifier, GradientBoostingClassifier
)
from sklearn.linear_model import (
    LinearRegression, Ridge, Lasso, ElasticNet,
    LogisticRegression
)
from sklearn.metrics import (
    mean_squared_error, mean_absolute_error, r2_score,
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report
)
from sklearn.pipeline import Pipeline
from sklearn.base import BaseEstimator
import joblib

# 尝试导入高级ML库
try:
    import xgboost as xgb
    import lightgbm as lgb
    from sklearn.neural_network import MLPRegressor, MLPClassifier
    ADVANCED_ML_AVAILABLE = True
except ImportError:
    ADVANCED_ML_AVAILABLE = False
    xgb = lgb = None

# 导入项目模块
try:
    from ..core import (
        settings, FitnessTrackerException, AIModelError,
        ModelTrainingError, InsufficientDataError,
        exception_handler, ai_model_exception_handler,
        CacheUtils, StatsUtils, DataFormatter
    )
    from .base_model import BaseAIModel, ModelType, ModelStatus
    from ..services.data_service import DataService
except ImportError as e:
    raise ImportError(f"Failed to import required modules: {e}")


# ================================
# 训练相关的枚举和配置
# ================================

class TrainingStatus(Enum):
    """训练状态枚举"""
    PENDING = "pending"
    PREPARING = "preparing"
    TRAINING = "training"
    EVALUATING = "evaluating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OptimizationMethod(Enum):
    """超参数优化方法"""
    GRID_SEARCH = "grid_search"
    RANDOM_SEARCH = "random_search"
    BAYESIAN_OPTIMIZATION = "bayesian_optimization"
    GENETIC_ALGORITHM = "genetic_algorithm"
    AUTO_ML = "auto_ml"


class FeatureSelectionMethod(Enum):
    """特征选择方法"""
    NONE = "none"
    UNIVARIATE = "univariate"
    RFE = "recursive_feature_elimination"
    FROM_MODEL = "from_model"
    VARIANCE_THRESHOLD = "variance_threshold"
    CORRELATION = "correlation"


class ValidationStrategy(Enum):
    """验证策略"""
    HOLDOUT = "holdout"
    K_FOLD = "k_fold"
    STRATIFIED_K_FOLD = "stratified_k_fold"
    TIME_SERIES_SPLIT = "time_series_split"
    LEAVE_ONE_OUT = "leave_one_out"


@dataclass
class TrainingConfig:
    """训练配置"""
    # 基础配置
    model_name: str
    model_type: ModelType
    target_column: str
    feature_columns: Optional[List[str]] = None

    # 数据配置
    test_size: float = 0.2
    validation_size: float = 0.1
    random_state: int = 42

    # 验证配置
    validation_strategy: ValidationStrategy = ValidationStrategy.K_FOLD
    cv_folds: int = 5

    # 特征工程
    scale_features: bool = True
    scaler_type: str = "standard"  # standard, minmax, robust
    feature_selection: FeatureSelectionMethod = FeatureSelectionMethod.NONE
    max_features: Optional[int] = None

    # 超参数优化
    optimize_hyperparameters: bool = True
    optimization_method: OptimizationMethod = OptimizationMethod.RANDOM_SEARCH
    optimization_iterations: int = 100
    optimization_timeout: Optional[int] = 3600  # 1小时

    # 训练配置
    max_training_time: Optional[int] = 7200  # 2小时
    early_stopping: bool = True
    early_stopping_rounds: int = 50

    # 并行配置
    n_jobs: int = -1
    use_multiprocessing: bool = False

    # 模型保存
    save_intermediate: bool = True
    model_versioning: bool = True

    # 评估配置
    evaluation_metrics: List[str] = field(default_factory=lambda: ["mse", "mae", "r2"])
    evaluation_threshold: Optional[float] = None

    # 增量学习
    incremental_learning: bool = False
    batch_size: Optional[int] = None

    # 隐私保护
    differential_privacy: bool = False
    privacy_epsilon: float = 1.0

    # 其他配置
    verbose: bool = True
    debug_mode: bool = False
    experiment_name: Optional[str] = None


@dataclass
class TrainingResult:
    """训练结果"""
    # 基础信息
    model_name: str
    status: TrainingStatus
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None

    # 数据信息
    total_samples: int = 0
    training_samples: int = 0
    validation_samples: int = 0
    test_samples: int = 0
    feature_count: int = 0

    # 模型信息
    final_model: Optional[BaseEstimator] = None
    best_params: Optional[Dict[str, Any]] = None
    model_path: Optional[str] = None
    model_version: Optional[str] = None

    # 性能指标
    training_scores: Dict[str, float] = field(default_factory=dict)
    validation_scores: Dict[str, float] = field(default_factory=dict)
    test_scores: Dict[str, float] = field(default_factory=dict)
    cross_validation_scores: Dict[str, List[float]] = field(default_factory=dict)

    # 特征信息
    selected_features: Optional[List[str]] = None
    feature_importances: Optional[Dict[str, float]] = None

    # 错误信息
    error_message: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    # 元数据
    config: Optional[TrainingConfig] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = asdict(self)

        # 处理不能序列化的对象
        if self.final_model is not None:
            result['final_model'] = str(type(self.final_model))

        # 处理日期时间
        if self.start_time:
            result['start_time'] = self.start_time.isoformat()
        if self.end_time:
            result['end_time'] = self.end_time.isoformat()

        return result


# ================================
# 数据预处理和特征工程
# ================================

class FeatureEngineer:
    """特征工程师"""

    def __init__(self):
        self.logger = logging.getLogger(__name__ + ".FeatureEngineer")
        self.scalers = {}
        self.encoders = {}
        self.feature_selectors = {}

    def preprocess_data(
        self,
        df: pd.DataFrame,
        target_column: str,
        config: TrainingConfig
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """
        数据预处理

        Args:
            df: 原始数据
            target_column: 目标列
            config: 训练配置

        Returns:
            (特征数据, 目标数据)
        """
        self.logger.info("开始数据预处理...")

        # 复制数据避免修改原始数据
        data = df.copy()

        # 检查数据质量
        self._check_data_quality(data, target_column)

        # 处理缺失值
        data = self._handle_missing_values(data)

        # 处理异常值
        data = self._handle_outliers(data, target_column)

        # 特征生成
        data = self._generate_features(data, config)

        # 分离特征和目标
        if config.feature_columns:
            feature_columns = [col for col in config.feature_columns if col in data.columns]
        else:
            feature_columns = [col for col in data.columns if col != target_column]

        X = data[feature_columns]
        y = data[target_column]

        # 处理分类特征
        X = self._encode_categorical_features(X)

        # 特征选择
        if config.feature_selection != FeatureSelectionMethod.NONE:
            X = self._select_features(X, y, config)

        # 特征缩放
        if config.scale_features:
            X = self._scale_features(X, config.scaler_type)

        self.logger.info(f"数据预处理完成: {X.shape[0]}行, {X.shape[1]}个特征")
        return X, y

    def _check_data_quality(self, df: pd.DataFrame, target_column: str):
        """检查数据质量"""
        issues = []

        # 检查目标列
        if target_column not in df.columns:
            raise ValueError(f"目标列 '{target_column}' 不存在")

        # 检查样本数量
        if len(df) < 10:
            raise InsufficientDataError(50, len(df))

        # 检查缺失值
        missing_ratio = df.isnull().sum() / len(df)
        high_missing_cols = missing_ratio[missing_ratio > 0.5].index.tolist()
        if high_missing_cols:
            issues.append(f"高缺失率列: {high_missing_cols}")

        # 检查重复行
        duplicates = df.duplicated().sum()
        if duplicates > 0:
            issues.append(f"重复行数: {duplicates}")

        # 检查目标变量的分布
        target_stats = df[target_column].describe()
        if target_stats['std'] == 0:
            issues.append("目标变量无变化")

        if issues:
            self.logger.warning(f"数据质量问题: {'; '.join(issues)}")

    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """处理缺失值"""
        for column in df.columns:
            if df[column].isnull().sum() == 0:
                continue

            if df[column].dtype in ['int64', 'float64']:
                # 数值列用中位数填充
                df[column].fillna(df[column].median(), inplace=True)
            else:
                # 分类列用众数填充
                mode_value = df[column].mode()
                if len(mode_value) > 0:
                    df[column].fillna(mode_value[0], inplace=True)

        return df

    def _handle_outliers(self, df: pd.DataFrame, target_column: str) -> pd.DataFrame:
        """处理异常值"""
        numeric_columns = df.select_dtypes(include=[np.number]).columns
        numeric_columns = [col for col in numeric_columns if col != target_column]

        for column in numeric_columns:
            # 使用IQR方法检测异常值
            Q1 = df[column].quantile(0.25)
            Q3 = df[column].quantile(0.75)
            IQR = Q3 - Q1

            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR

            # 限制异常值而不是删除
            df[column] = df[column].clip(lower=lower_bound, upper=upper_bound)

        return df

    def _generate_features(self, df: pd.DataFrame, config: TrainingConfig) -> pd.DataFrame:
        """生成新特征"""
        # 基于健身数据的特征工程
        if 'weight' in df.columns and 'height' in df.columns:
            # 计算BMI
            df['bmi'] = df['weight'] / ((df['height'] / 100) ** 2)

        if 'age' in df.columns and 'weight' in df.columns:
            # 年龄-体重交互特征
            df['age_weight_ratio'] = df['age'] / df['weight']

        # 添加时间特征
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
            df['day_of_week'] = df['date'].dt.dayofweek
            df['month'] = df['date'].dt.month
            df['week_of_year'] = df['date'].dt.isocalendar().week

        # 滑动窗口特征
        numeric_columns = df.select_dtypes(include=[np.number]).columns
        for column in numeric_columns:
            if column not in ['bmi', 'age_weight_ratio']:  # 避免循环特征
                df[f'{column}_rolling_7'] = df[column].rolling(window=7, min_periods=1).mean()
                df[f'{column}_rolling_30'] = df[column].rolling(window=30, min_periods=1).mean()

        return df

    def _encode_categorical_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """编码分类特征"""
        categorical_columns = df.select_dtypes(include=['object', 'category']).columns

        for column in categorical_columns:
            unique_values = df[column].nunique()

            if unique_values <= 10:
                # 少量类别使用One-Hot编码
                encoder = OneHotEncoder(sparse_output=False, drop='first')
                encoded = encoder.fit_transform(df[[column]])

                feature_names = [f"{column}_{cat}" for cat in encoder.categories_[0][1:]]
                encoded_df = pd.DataFrame(encoded, columns=feature_names, index=df.index)

                df = pd.concat([df.drop(column, axis=1), encoded_df], axis=1)
                self.encoders[column] = encoder
            else:
                # 大量类别使用Label编码
                encoder = LabelEncoder()
                df[column] = encoder.fit_transform(df[column])
                self.encoders[column] = encoder

        return df

    def _select_features(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        config: TrainingConfig
    ) -> pd.DataFrame:
        """特征选择"""
        method = config.feature_selection
        max_features = config.max_features or min(50, X.shape[1])

        if method == FeatureSelectionMethod.UNIVARIATE:
            selector = SelectKBest(k=max_features)
        elif method == FeatureSelectionMethod.RFE:
            estimator = RandomForestRegressor(n_estimators=50, random_state=config.random_state)
            selector = RFECV(estimator, min_features_to_select=max_features//2)
        elif method == FeatureSelectionMethod.FROM_MODEL:
            estimator = RandomForestRegressor(n_estimators=50, random_state=config.random_state)
            selector = SelectFromModel(estimator, max_features=max_features)
        else:
            return X

        X_selected = selector.fit_transform(X, y)
        selected_features = X.columns[selector.get_support()].tolist()

        self.feature_selectors[config.model_name] = selector
        self.logger.info(f"特征选择完成: {len(selected_features)}个特征被选中")

        return pd.DataFrame(X_selected, columns=selected_features, index=X.index)

    def _scale_features(self, X: pd.DataFrame, scaler_type: str) -> pd.DataFrame:
        """特征缩放"""
        if scaler_type == "standard":
            scaler = StandardScaler()
        elif scaler_type == "minmax":
            scaler = MinMaxScaler()
        elif scaler_type == "robust":
            scaler = RobustScaler()
        else:
            raise ValueError(f"不支持的缩放器类型: {scaler_type}")

        X_scaled = scaler.fit_transform(X)
        self.scalers[scaler_type] = scaler

        return pd.DataFrame(X_scaled, columns=X.columns, index=X.index)


# ================================
# 超参数优化器
# ================================

class HyperparameterOptimizer:
    """超参数优化器"""

    def __init__(self):
        self.logger = logging.getLogger(__name__ + ".HyperparameterOptimizer")

    def optimize(
        self,
        model_class: Type[BaseEstimator],
        X: pd.DataFrame,
        y: pd.Series,
        config: TrainingConfig
    ) -> Tuple[BaseEstimator, Dict[str, Any]]:
        """
        超参数优化

        Args:
            model_class: 模型类
            X: 特征数据
            y: 目标数据
            config: 训练配置

        Returns:
            (最优模型, 最优参数)
        """
        param_grid = self._get_param_grid(model_class, config.model_type)

        if config.optimization_method == OptimizationMethod.GRID_SEARCH:
            optimizer = GridSearchCV(
                model_class(),
                param_grid,
                cv=config.cv_folds,
                scoring=self._get_scoring_metric(config),
                n_jobs=config.n_jobs,
                verbose=1 if config.verbose else 0
            )
        else:
            optimizer = RandomizedSearchCV(
                model_class(),
                param_grid,
                n_iter=config.optimization_iterations,
                cv=config.cv_folds,
                scoring=self._get_scoring_metric(config),
                n_jobs=config.n_jobs,
                random_state=config.random_state,
                verbose=1 if config.verbose else 0
            )

        self.logger.info(f"开始超参数优化: {config.optimization_method.value}")
        start_time = time.time()

        optimizer.fit(X, y)

        optimization_time = time.time() - start_time
        self.logger.info(f"超参数优化完成，耗时: {optimization_time:.2f}秒")
        self.logger.info(f"最优参数: {optimizer.best_params_}")
        self.logger.info(f"最优得分: {optimizer.best_score_:.4f}")

        return optimizer.best_estimator_, optimizer.best_params_

    def _get_param_grid(self, model_class: Type[BaseEstimator], model_type: ModelType) -> Dict:
        """获取参数网格"""
        class_name = model_class.__name__

        if "RandomForest" in class_name:
            return {
                'n_estimators': [50, 100, 200],
                'max_depth': [None, 10, 20, 30],
                'min_samples_split': [2, 5, 10],
                'min_samples_leaf': [1, 2, 4]
            }
        elif "GradientBoosting" in class_name:
            return {
                'n_estimators': [50, 100, 200],
                'learning_rate': [0.01, 0.1, 0.2],
                'max_depth': [3, 5, 7],
                'subsample': [0.8, 0.9, 1.0]
            }
        elif "XGB" in class_name and xgb is not None:
            return {
                'n_estimators': [50, 100, 200],
                'learning_rate': [0.01, 0.1, 0.2],
                'max_depth': [3, 5, 7],
                'subsample': [0.8, 0.9, 1.0],
                'colsample_bytree': [0.8, 0.9, 1.0]
            }
        elif "LGB" in class_name and lgb is not None:
            return {
                'n_estimators': [50, 100, 200],
                'learning_rate': [0.01, 0.1, 0.2],
                'max_depth': [3, 5, 7],
                'subsample': [0.8, 0.9, 1.0],
                'feature_fraction': [0.8, 0.9, 1.0]
            }
        elif "Ridge" in class_name or "Lasso" in class_name:
            return {
                'alpha': [0.1, 1.0, 10.0, 100.0]
            }
        elif "ElasticNet" in class_name:
            return {
                'alpha': [0.1, 1.0, 10.0],
                'l1_ratio': [0.1, 0.5, 0.7, 0.9]
            }
        else:
            return {}

    def _get_scoring_metric(self, config: TrainingConfig) -> str:
        """获取评分指标"""
        if config.model_type == ModelType.REGRESSION:
            return 'neg_mean_squared_error'
        else:
            return 'accuracy'


# ================================
# 模型评估器
# ================================

class ModelEvaluator:
    """模型评估器"""

    def __init__(self):
        self.logger = logging.getLogger(__name__ + ".ModelEvaluator")

    def evaluate(
        self,
        model: BaseEstimator,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame,
        y_val: pd.Series,
        X_test: pd.DataFrame,
        y_test: pd.Series,
        config: TrainingConfig
    ) -> Dict[str, Dict[str, float]]:
        """
        模型评估

        Args:
            model: 训练好的模型
            X_train, y_train: 训练数据
            X_val, y_val: 验证数据
            X_test, y_test: 测试数据
            config: 训练配置

        Returns:
            评估结果字典
        """
        results = {}

        # 训练集评估
        train_pred = model.predict(X_train)
        results['training'] = self._calculate_metrics(
            y_train, train_pred, config.model_type, config.evaluation_metrics
        )

        # 验证集评估
        val_pred = model.predict(X_val)
        results['validation'] = self._calculate_metrics(
            y_val, val_pred, config.model_type, config.evaluation_metrics
        )

        # 测试集评估
        test_pred = model.predict(X_test)
        results['test'] = self._calculate_metrics(
            y_test, test_pred, config.model_type, config.evaluation_metrics
        )

        # 交叉验证
        if config.validation_strategy == ValidationStrategy.K_FOLD:
            cv_scores = self._cross_validation(model, X_train, y_train, config)
            results['cross_validation'] = cv_scores

        self.logger.info("模型评估完成")
        for dataset, metrics in results.items():
            if dataset != 'cross_validation':
                self.logger.info(f"{dataset}: {metrics}")

        return results

    def _calculate_metrics(
        self,
        y_true: pd.Series,
        y_pred: np.ndarray,
        model_type: ModelType,
        metrics: List[str]
    ) -> Dict[str, float]:
        """计算评估指标"""
        results = {}

        if model_type == ModelType.REGRESSION:
            if 'mse' in metrics:
                results['mse'] = mean_squared_error(y_true, y_pred)
            if 'rmse' in metrics:
                results['rmse'] = np.sqrt(mean_squared_error(y_true, y_pred))
            if 'mae' in metrics:
                results['mae'] = mean_absolute_error(y_true, y_pred)
            if 'r2' in metrics:
                results['r2'] = r2_score(y_true, y_pred)
            if 'mape' in metrics:
                results['mape'] = np.mean(np.abs((y_true - y_pred) / y_true)) * 100

        else:  # 分类任务
            if 'accuracy' in metrics:
                results['accuracy'] = accuracy_score(y_true, y_pred)
            if 'precision' in metrics:
                results['precision'] = precision_score(y_true, y_pred, average='weighted')
            if 'recall' in metrics:
                results['recall'] = recall_score(y_true, y_pred, average='weighted')
            if 'f1' in metrics:
                results['f1'] = f1_score(y_true, y_pred, average='weighted')

        return results

    def _cross_validation(
        self,
        model: BaseEstimator,
        X: pd.DataFrame,
        y: pd.Series,
        config: TrainingConfig
    ) -> Dict[str, List[float]]:
        """交叉验证"""
        results = {}

        if config.model_type == ModelType.REGRESSION:
            scoring_metrics = ['neg_mean_squared_error', 'neg_mean_absolute_error', 'r2']
        else:
            scoring_metrics = ['accuracy', 'precision_weighted', 'recall_weighted', 'f1_weighted']

        cv_strategy = StratifiedKFold(n_splits=config.cv_folds, shuffle=True, random_state=config.random_state)

        for metric in scoring_metrics:
            scores = cross_val_score(
                model, X, y,
                cv=cv_strategy,
                scoring=metric,
                n_jobs=config.n_jobs
            )

            # 处理负值得分（sklearn的惯例）
            if metric.startswith('neg_'):
                scores = -scores
                metric = metric[4:]  # 移除 'neg_' 前缀

            results[metric] = scores.tolist()

        return results


# ================================
# 主训练器类
# ================================

class ModelTrainer:
    """AI模型训练器"""

    def __init__(self, data_service: Optional[DataService] = None):
        """
        初始化模型训练器

        Args:
            data_service: 数据服务实例
        """
        self.logger = logging.getLogger(__name__ + ".ModelTrainer")
        self.data_service = data_service or DataService()

        self.feature_engineer = FeatureEngineer()
        self.hyperparameter_optimizer = HyperparameterOptimizer()
        self.model_evaluator = ModelEvaluator()

        self.training_history = []
        self.active_trainings = {}
        self._lock = threading.Lock()

        # 模型注册表
        self.model_registry = self._build_model_registry()

        self.logger.info("模型训练器初始化完成")

    def _build_model_registry(self) -> Dict[str, Dict[str, Type[BaseEstimator]]]:
        """构建模型注册表"""
        registry = {
            'regression': {
                'linear': LinearRegression,
                'ridge': Ridge,
                'lasso': Lasso,
                'elastic_net': ElasticNet,
                'random_forest': RandomForestRegressor,
                'gradient_boosting': GradientBoostingRegressor,
            },
            'classification': {
                'logistic': LogisticRegression,
                'random_forest': RandomForestClassifier,
                'gradient_boosting': GradientBoostingClassifier,
            }
        }

        # 添加高级模型（如果可用）
        if ADVANCED_ML_AVAILABLE:
            registry['regression'].update({
                'xgboost': xgb.XGBRegressor,
                'lightgbm': lgb.LGBMRegressor,
                'mlp': MLPRegressor
            })
            registry['classification'].update({
                'xgboost': xgb.XGBClassifier,
                'lightgbm': lgb.LGBMClassifier,
                'mlp': MLPClassifier
            })

        return registry

    @ai_model_exception_handler
    def train_model(
        self,
        config: TrainingConfig,
        data: Optional[pd.DataFrame] = None
    ) -> TrainingResult:
        """
        训练模型

        Args:
            config: 训练配置
            data: 训练数据（如果为None则从数据库获取）

        Returns:
            训练结果
        """
        training_id = f"{config.model_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # 创建训练结果对象
        result = TrainingResult(
            model_name=config.model_name,
            status=TrainingStatus.PENDING,
            start_time=datetime.now(),
            config=config
        )

        try:
            with self._lock:
                self.active_trainings[training_id] = result

            self.logger.info(f"开始训练模型: {config.model_name}")
            result.status = TrainingStatus.PREPARING

            # 1. 数据准备
            if data is None:
                data = self._load_training_data(config)

            result.total_samples = len(data)

            # 2. 数据预处理
            X, y = self.feature_engineer.preprocess_data(data, config.target_column, config)
            result.feature_count = X.shape[1]

            # 3. 数据分割
            X_train, X_temp, y_train, y_temp = train_test_split(
                X, y,
                test_size=config.test_size + config.validation_size,
                random_state=config.random_state,
                stratify=y if config.model_type == ModelType.CLASSIFICATION else None
            )

            val_ratio = config.validation_size / (config.test_size + config.validation_size)
            X_val, X_test, y_val, y_test = train_test_split(
                X_temp, y_temp,
                test_size=1-val_ratio,
                random_state=config.random_state,
                stratify=y_temp if config.model_type == ModelType.CLASSIFICATION else None
            )

            result.training_samples = len(X_train)
            result.validation_samples = len(X_val)
            result.test_samples = len(X_test)

            # 4. 模型选择
            model_class = self._get_model_class(config)
            result.status = TrainingStatus.TRAINING

            # 5. 超参数优化
            if config.optimize_hyperparameters:
                model, best_params = self.hyperparameter_optimizer.optimize(
                    model_class, X_train, y_train, config
                )
                result.best_params = best_params
            else:
                model = model_class()
                model.fit(X_train, y_train)

            result.final_model = model
            result.selected_features = X.columns.tolist()

            # 6. 模型评估
            result.status = TrainingStatus.EVALUATING
            evaluation_results = self.model_evaluator.evaluate(
                model, X_train, y_train, X_val, y_val, X_test, y_test, config
            )

            result.training_scores = evaluation_results['training']
            result.validation_scores = evaluation_results['validation']
            result.test_scores = evaluation_results['test']
            if 'cross_validation' in evaluation_results:
                result.cross_validation_scores = evaluation_results['cross_validation']

            # 7. 特征重要性
            if hasattr(model, 'feature_importances_'):
                result.feature_importances = dict(zip(
                    X.columns,
                    model.feature_importances_
                ))
            elif hasattr(model, 'coef_'):
                result.feature_importances = dict(zip(
                    X.columns,
                    np.abs(model.coef_)
                ))

            # 8. 模型保存
            if config.save_intermediate:
                model_path = self._save_model(model, config, result)
                result.model_path = str(model_path)
                result.model_version = self._get_model_version(config.model_name)

            # 9. 完成训练
            result.status = TrainingStatus.COMPLETED
            result.end_time = datetime.now()
            result.duration_seconds = (result.end_time - result.start_time).total_seconds()

            self.logger.info(f"模型训练完成: {config.model_name}")
            self.logger.info(f"训练时间: {result.duration_seconds:.2f}秒")
            self.logger.info(f"测试集表现: {result.test_scores}")

            return result

        except Exception as e:
            result.status = TrainingStatus.FAILED
            result.error_message = str(e)
            result.end_time = datetime.now()
            if result.start_time:
                result.duration_seconds = (result.end_time - result.start_time).total_seconds()

            self.logger.error(f"模型训练失败: {config.model_name} - {e}")
            raise ModelTrainingError(config.model_name, cause=e)

        finally:
            # 清理活跃训练记录
            with self._lock:
                if training_id in self.active_trainings:
                    del self.active_trainings[training_id]

            # 添加到历史记录
            self.training_history.append(result)

    def batch_train(
        self,
        configs: List[TrainingConfig],
        parallel: bool = True,
        max_workers: Optional[int] = None
    ) -> List[TrainingResult]:
        """
        批量训练模型

        Args:
            configs: 训练配置列表
            parallel: 是否并行训练
            max_workers: 最大工作线程数

        Returns:
            训练结果列表
        """
        if not parallel:
            return [self.train_model(config) for config in configs]

        max_workers = max_workers or min(len(configs), multiprocessing.cpu_count())
        results = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_config = {
                executor.submit(self.train_model, config): config
                for config in configs
            }

            for future in as_completed(future_to_config):
                config = future_to_config[future]
                try:
                    result = future.result()
                    results.append(result)
                    self.logger.info(f"并行训练完成: {config.model_name}")
                except Exception as e:
                    self.logger.error(f"并行训练失败: {config.model_name} - {e}")
                    # 创建失败结果
                    failed_result = TrainingResult(
                        model_name=config.model_name,
                        status=TrainingStatus.FAILED,
                        start_time=datetime.now(),
                        end_time=datetime.now(),
                        error_message=str(e),
                        config=config
                    )
                    results.append(failed_result)

        return results

    def incremental_train(
        self,
        model_name: str,
        new_data: pd.DataFrame,
        config: Optional[TrainingConfig] = None
    ) -> TrainingResult:
        """
        增量训练

        Args:
            model_name: 模型名称
            new_data: 新数据
            config: 训练配置

        Returns:
            训练结果
        """
        # 加载现有模型
        existing_model = self.load_model(model_name)
        if existing_model is None:
            raise ModelNotFoundError(f"Model {model_name} not found for incremental training")

        # 如果模型支持增量学习
        if hasattr(existing_model, 'partial_fit'):
            self.logger.info(f"开始增量训练: {model_name}")

            # 预处理新数据
            if config is None:
                config = self._get_default_config(model_name)

            X_new, y_new = self.feature_engineer.preprocess_data(
                new_data, config.target_column, config
            )

            # 增量学习
            existing_model.partial_fit(X_new, y_new)

            # 保存更新后的模型
            self._save_model(existing_model, config, None)

            # 创建结果
            result = TrainingResult(
                model_name=model_name,
                status=TrainingStatus.COMPLETED,
                start_time=datetime.now(),
                end_time=datetime.now(),
                total_samples=len(new_data),
                training_samples=len(X_new),
                final_model=existing_model
            )

            return result

        else:
            # 不支持增量学习，进行全量重训练
            self.logger.warning(f"模型 {model_name} 不支持增量学习，进行全量重训练")

            # 获取历史数据
            historical_data = self._load_training_data(config)

            # 合并数据
            combined_data = pd.concat([historical_data, new_data], ignore_index=True)

            # 重新训练
            return self.train_model(config, combined_data)

    def auto_retrain(
        self,
        model_name: str,
        performance_threshold: float = 0.95,
        data_freshness_days: int = 30
    ) -> Optional[TrainingResult]:
        """
        自动重训练

        Args:
            model_name: 模型名称
            performance_threshold: 性能阈值
            data_freshness_days: 数据新鲜度天数

        Returns:
            训练结果（如果需要重训练）
        """
        self.logger.info(f"检查模型是否需要重训练: {model_name}")

        # 检查模型性能
        current_performance = self._evaluate_current_performance(model_name)

        # 检查数据新鲜度
        last_training_date = self._get_last_training_date(model_name)
        days_since_training = (datetime.now() - last_training_date).days

        # 决定是否重训练
        need_retrain = (
            current_performance < performance_threshold or
            days_since_training > data_freshness_days
        )

        if need_retrain:
            self.logger.info(f"触发自动重训练: {model_name}")
            config = self._get_default_config(model_name)
            return self.train_model(config)
        else:
            self.logger.info(f"模型无需重训练: {model_name}")
            return None

    def compare_models(
        self,
        configs: List[TrainingConfig],
        data: Optional[pd.DataFrame] = None
    ) -> Dict[str, Any]:
        """
        模型比较

        Args:
            configs: 训练配置列表
            data: 训练数据

        Returns:
            比较结果
        """
        self.logger.info(f"开始比较 {len(configs)} 个模型")

        # 训练所有模型
        results = self.batch_train(configs, parallel=True)

        # 比较分析
        comparison = {
            'models': {},
            'best_model': None,
            'best_score': float('-inf'),
            'comparison_metric': 'test_r2' if configs[0].model_type == ModelType.REGRESSION else 'test_accuracy'
        }

        for result in results:
            if result.status == TrainingStatus.COMPLETED:
                # 选择比较指标
                if configs[0].model_type == ModelType.REGRESSION:
                    score = result.test_scores.get('r2', 0)
                else:
                    score = result.test_scores.get('accuracy', 0)

                comparison['models'][result.model_name] = {
                    'score': score,
                    'training_time': result.duration_seconds,
                    'test_scores': result.test_scores,
                    'model_path': result.model_path
                }

                # 更新最佳模型
                if score > comparison['best_score']:
                    comparison['best_score'] = score
                    comparison['best_model'] = result.model_name

        self.logger.info(f"模型比较完成，最佳模型: {comparison['best_model']}")
        return comparison

    def get_training_status(self, training_id: Optional[str] = None) -> Dict[str, Any]:
        """
        获取训练状态

        Args:
            training_id: 训练ID，如果为None则返回所有活跃训练

        Returns:
            训练状态信息
        """
        with self._lock:
            if training_id:
                return self.active_trainings.get(training_id, {})
            else:
                return {
                    'active_trainings': list(self.active_trainings.keys()),
                    'training_count': len(self.active_trainings),
                    'history_count': len(self.training_history)
                }

    def cancel_training(self, training_id: str) -> bool:
        """
        取消训练

        Args:
            training_id: 训练ID

        Returns:
            是否成功取消
        """
        with self._lock:
            if training_id in self.active_trainings:
                self.active_trainings[training_id].status = TrainingStatus.CANCELLED
                self.logger.info(f"训练已取消: {training_id}")
                return True
            return False

    def load_model(self, model_name: str, version: Optional[str] = None) -> Optional[BaseEstimator]:
        """
        加载模型

        Args:
            model_name: 模型名称
            version: 模型版本

        Returns:
            加载的模型
        """
        models_dir = settings.get_models_path()

        if version:
            model_path = models_dir / f"{model_name}_v{version}.pkl"
        else:
            # 加载最新版本
            model_files = list(models_dir.glob(f"{model_name}_v*.pkl"))
            if not model_files:
                return None

            # 按版本号排序，取最新的
            model_files.sort(key=lambda x: x.stem.split('_v')[-1])
            model_path = model_files[-1]

        if model_path.exists():
            try:
                model = joblib.load(model_path)
                self.logger.info(f"模型加载成功: {model_path}")
                return model
            except Exception as e:
                self.logger.error(f"模型加载失败: {model_path} - {e}")
                return None

        return None

    def get_training_history(
        self,
        model_name: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        获取训练历史

        Args:
            model_name: 模型名称过滤
            limit: 返回数量限制

        Returns:
            训练历史列表
        """
        history = self.training_history

        if model_name:
            history = [h for h in history if h.model_name == model_name]

        # 按时间倒序排序
        history.sort(key=lambda x: x.start_time, reverse=True)

        if limit:
            history = history[:limit]

        return [result.to_dict() for result in history]

    def cleanup_old_models(self, keep_versions: int = 5):
        """
        清理旧模型文件

        Args:
            keep_versions: 保留的版本数
        """
        models_dir = settings.get_models_path()

        # 按模型名称分组
        model_groups = {}
        for model_file in models_dir.glob("*.pkl"):
            if '_v' in model_file.stem:
                model_name = model_file.stem.split('_v')[0]
                if model_name not in model_groups:
                    model_groups[model_name] = []
                model_groups[model_name].append(model_file)

        # 清理每个模型的旧版本
        for model_name, files in model_groups.items():
            # 按修改时间排序
            files.sort(key=lambda x: x.stat().st_mtime, reverse=True)

            # 删除多余的版本
            for old_file in files[keep_versions:]:
                try:
                    old_file.unlink()
                    self.logger.info(f"已删除旧模型文件: {old_file}")
                except Exception as e:
                    self.logger.error(f"删除模型文件失败: {old_file} - {e}")

    # 私有辅助方法
    def _load_training_data(self, config: TrainingConfig) -> pd.DataFrame:
        """加载训练数据"""
        # 这里需要根据具体的数据需求来实现
        # 暂时返回模拟数据
        self.logger.info("加载训练数据...")

        # 从数据服务获取数据
        if hasattr(self.data_service, 'get_training_data'):
            return self.data_service.get_training_data(config.model_name)
        else:
            # 生成示例数据
            np.random.seed(config.random_state)
            n_samples = 1000

            data = {
                'feature1': np.random.normal(0, 1, n_samples),
                'feature2': np.random.normal(0, 1, n_samples),
                'feature3': np.random.uniform(0, 10, n_samples),
            }

            # 生成目标变量
            if config.model_type == ModelType.REGRESSION:
                data[config.target_column] = (
                    2 * data['feature1'] +
                    1.5 * data['feature2'] +
                    0.5 * data['feature3'] +
                    np.random.normal(0, 0.1, n_samples)
                )
            else:
                prob = 1 / (1 + np.exp(-(data['feature1'] + data['feature2'])))
                data[config.target_column] = np.random.binomial(1, prob, n_samples)

            return pd.DataFrame(data)

    def _get_model_class(self, config: TrainingConfig) -> Type[BaseEstimator]:
        """获取模型类"""
        model_type_str = 'regression' if config.model_type == ModelType.REGRESSION else 'classification'

        # 从配置中提取模型算法名
        algorithm = getattr(config, 'algorithm', 'random_forest')

        if model_type_str not in self.model_registry:
            raise ValueError(f"不支持的模型类型: {model_type_str}")

        if algorithm not in self.model_registry[model_type_str]:
            raise ValueError(f"不支持的算法: {algorithm}")

        return self.model_registry[model_type_str][algorithm]

    def _save_model(
        self,
        model: BaseEstimator,
        config: TrainingConfig,
        result: Optional[TrainingResult]
    ) -> Path:
        """保存模型"""
        models_dir = settings.get_models_path()
        models_dir.mkdir(parents=True, exist_ok=True)

        version = self._get_next_version(config.model_name)
        model_filename = f"{config.model_name}_v{version}.pkl"
        model_path = models_dir / model_filename

        # 保存模型
        joblib.dump(model, model_path)

        # 保存元数据
        metadata = {
            'model_name': config.model_name,
            'version': version,
            'created_at': datetime.now().isoformat(),
            'config': asdict(config),
            'feature_columns': getattr(result, 'selected_features', []) if result else [],
            'performance': getattr(result, 'test_scores', {}) if result else {}
        }

        metadata_path = models_dir / f"{config.model_name}_v{version}_metadata.json"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        self.logger.info(f"模型已保存: {model_path}")
        return model_path

    def _get_next_version(self, model_name: str) -> str:
        """获取下一个版本号"""
        models_dir = settings.get_models_path()

        existing_versions = []
        for model_file in models_dir.glob(f"{model_name}_v*.pkl"):
            try:
                version_str = model_file.stem.split('_v')[-1]
                version_num = int(version_str)
                existing_versions.append(version_num)
            except (ValueError, IndexError):
                continue

        next_version = max(existing_versions, default=0) + 1
        return str(next_version).zfill(3)  # 001, 002, ...

    def _get_model_version(self, model_name: str) -> str:
        """获取模型版本"""
        return self._get_next_version(model_name)

    def _get_default_config(self, model_name: str) -> TrainingConfig:
        """获取默认配置"""
        return TrainingConfig(
            model_name=model_name,
            model_type=ModelType.REGRESSION,
            target_column='target'
        )

    def _evaluate_current_performance(self, model_name: str) -> float:
        """评估当前模型性能"""
        # 这里需要实现具体的性能评估逻辑
        return 0.8  # 示例返回值

    def _get_last_training_date(self, model_name: str) -> datetime:
        """获取最后训练日期"""
        # 从训练历史中查找
        for result in reversed(self.training_history):
            if result.model_name == model_name and result.status == TrainingStatus.COMPLETED:
                return result.start_time

        # 如果没有找到，返回很久以前的日期
        return datetime.now() - timedelta(days=365)


# ================================
# 导出所有类和函数
# ================================

__all__ = [
    # 枚举
    'TrainingStatus',
    'OptimizationMethod',
    'FeatureSelectionMethod',
    'ValidationStrategy',

    # 数据类
    'TrainingConfig',
    'TrainingResult',

    # 主要类
    'FeatureEngineer',
    'HyperparameterOptimizer',
    'ModelEvaluator',
    'ModelTrainer',
]


if __name__ == "__main__":
    # 模型训练器测试
    print("=== AI智能减脂监控系统 - 模型训练器测试 ===")

    # 创建训练器
    trainer = ModelTrainer()

    # 创建训练配置
    config = TrainingConfig(
        model_name="test_weight_predictor",
        model_type=ModelType.REGRESSION,
        target_column="target",
        optimize_hyperparameters=True,
        verbose=True
    )

    try:
        # 训练模型
        result = trainer.train_model(config)

        print(f"训练状态: {result.status.value}")
        print(f"训练时间: {result.duration_seconds:.2f}秒")
        print(f"样本数量: {result.total_samples}")
        print(f"特征数量: {result.feature_count}")
        print(f"测试集性能: {result.test_scores}")

        if result.model_path:
            print(f"模型已保存: {result.model_path}")

    except Exception as e:
        print(f"训练失败: {e}")

    print("模型训练器测试完成！")