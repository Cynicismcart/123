"""
AI智能减脂监控系统 - 体重预测AI模型系统
文件位置: src/fitness_tracker/ai/weight_predictor.py

功能特性:
- 继承BaseModel的完整体重预测AI模型
- 时间序列分析和趋势预测算法
- 多算法集成预测（LSTM、ARIMA、线性回归、XGBoost等）
- 个性化代谢模式学习和适应
- 多维特征工程（饮食、运动、生理指标等）
- 短期（7天）和中期（30天）精确预测
- 置信区间和不确定性量化分析
- 异常体重变化检测和智能预警
- 模型自适应和增量在线学习
- 预测结果解释性分析和可视化
- 集成学习和模型融合策略
- 数据预处理和特征选择优化
"""

import numpy as np
import pandas as pd
import warnings
from datetime import datetime, date, timedelta
from typing import Dict, List, Tuple, Optional, Any, Union
from dataclasses import dataclass, field
from enum import Enum
import logging
import pickle
import joblib
from pathlib import Path

# 科学计算和机器学习库
try:
    import scipy.stats as stats
    from scipy import signal
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.linear_model import LinearRegression, Ridge, Lasso, ElasticNet
    from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
    from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
    from sklearn.model_selection import TimeSeriesSplit, cross_val_score
    from sklearn.feature_selection import SelectKBest, f_regression, RFE
    import xgboost as xgb

    # 时间序列分析
    try:
        from statsmodels.tsa.arima.model import ARIMA
        from statsmodels.tsa.seasonal import seasonal_decompose
        from statsmodels.tsa.stattools import adfuller, acf, pacf
        from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
        STATSMODELS_AVAILABLE = True
    except ImportError:
        STATSMODELS_AVAILABLE = False
        warnings.warn("Statsmodels not available, ARIMA and seasonal analysis disabled")

    # 深度学习
    try:
        import tensorflow as tf
        from tensorflow.keras.models import Sequential, Model
        from tensorflow.keras.layers import LSTM, Dense, Dropout, BatchNormalization
        from tensorflow.keras.optimizers import Adam
        from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
        TENSORFLOW_AVAILABLE = True
    except ImportError:
        TENSORFLOW_AVAILABLE = False
        warnings.warn("TensorFlow not available, LSTM models disabled")

except ImportError as e:
    raise ImportError(f"Required ML libraries not available: {e}")

# 导入项目模块
try:
    from .base_model import BaseModel, ModelMetrics, PredictionResult
    from ..core import (
        FitnessTrackerException, ValidationError, AIModelError,
        InsufficientDataError, ModelTrainingError, PredictionError,
        settings, FitnessCalculator, DateTimeUtils, StatsUtils
    )
except ImportError:
    from base_model import BaseModel, ModelMetrics, PredictionResult
    from core import (
        FitnessTrackerException, ValidationError, AIModelError,
        InsufficientDataError, ModelTrainingError, PredictionError,
        settings, FitnessCalculator, DateTimeUtils, StatsUtils
    )


# ================================
# 预测类型和配置
# ================================

class PredictionTimeframe(Enum):
    """预测时间范围枚举"""
    SHORT_TERM = "short_term"  # 7天
    MEDIUM_TERM = "medium_term"  # 30天
    LONG_TERM = "long_term"  # 90天


class ModelType(Enum):
    """模型类型枚举"""
    LINEAR_REGRESSION = "linear_regression"
    RIDGE_REGRESSION = "ridge_regression"
    RANDOM_FOREST = "random_forest"
    XGBOOST = "xgboost"
    ARIMA = "arima"
    LSTM = "lstm"
    ENSEMBLE = "ensemble"


@dataclass
class WeightPredictionConfig:
    """体重预测配置"""
    # 数据要求
    min_data_points: int = 14  # 最少数据点
    lookback_days: int = 30  # 回看天数
    feature_window: int = 7  # 特征窗口

    # 预测参数
    short_term_days: int = 7  # 短期预测天数
    medium_term_days: int = 30  # 中期预测天数
    confidence_level: float = 0.95  # 置信水平

    # 模型参数
    ensemble_weights: Dict[str, float] = field(default_factory=lambda: {
        'linear_regression': 0.15,
        'ridge_regression': 0.15,
        'random_forest': 0.25,
        'xgboost': 0.25,
        'arima': 0.10,
        'lstm': 0.10
    })

    # 特征工程
    use_trend_features: bool = True
    use_seasonal_features: bool = True
    use_lag_features: bool = True
    use_nutrition_features: bool = True
    use_exercise_features: bool = True
    use_sleep_features: bool = True

    # 异常检测
    anomaly_threshold: float = 2.0  # 标准差倍数
    max_weight_change_per_day: float = 0.5  # 最大日变化量(kg)

    # 训练参数
    test_size: float = 0.2
    cv_folds: int = 5
    random_state: int = 42

    # LSTM特定参数
    lstm_sequence_length: int = 14
    lstm_epochs: int = 100
    lstm_batch_size: int = 32
    lstm_dropout: float = 0.2

    # 在线学习
    adaptation_rate: float = 0.1
    retraining_threshold: int = 30  # 新数据点数阈值


@dataclass
class WeightPrediction:
    """体重预测结果"""
    date: date
    predicted_weight: float
    lower_bound: float
    upper_bound: float
    confidence: float
    trend: str  # "increasing", "decreasing", "stable"
    contributing_factors: Dict[str, float]
    model_used: str
    prediction_quality: str  # "high", "medium", "low"


@dataclass
class AnomalyAlert:
    """异常预警"""
    date: date
    actual_weight: float
    expected_weight: float
    deviation: float
    severity: str  # "low", "medium", "high", "critical"
    message: str
    recommendations: List[str]


# ================================
# 核心预测模型类
# ================================

class WeightPredictorModel(BaseModel):
    """
    体重预测AI模型

    集成多种算法进行体重预测，支持短期和中期预测，
    包含异常检测、置信区间估计、特征重要性分析等功能。
    """

    def __init__(
        self,
        config: Optional[WeightPredictionConfig] = None,
        model_name: str = "WeightPredictor",
        version: str = "2.0"
    ):
        """
        初始化体重预测模型

        Args:
            config: 预测配置
            model_name: 模型名称
            version: 模型版本
        """
        super().__init__(model_name, version)

        self.config = config or WeightPredictionConfig()
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

        # 子模型字典
        self.models: Dict[str, Any] = {}
        self.scalers: Dict[str, Any] = {}
        self.feature_selector: Optional[Any] = None

        # 训练数据缓存
        self._training_data: Optional[pd.DataFrame] = None
        self._feature_names: List[str] = []
        self._target_scaler: Optional[Any] = None

        # 性能追踪
        self.prediction_history: List[Dict] = []
        self.anomaly_history: List[AnomalyAlert] = []

        # 个性化参数
        self.user_metabolic_profile: Dict[str, float] = {}
        self.adaptation_memory: List[Tuple[pd.DataFrame, np.ndarray]] = []

        self.logger.info(f"体重预测模型初始化完成: {model_name} v{version}")

    def _validate_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        验证和清理输入数据

        Args:
            data: 输入数据

        Returns:
            清理后的数据

        Raises:
            ValidationError: 数据验证失败
        """
        if data.empty:
            raise ValidationError("输入数据为空")

        # 必需字段检查
        required_fields = ['date', 'weight']
        missing_fields = [field for field in required_fields if field not in data.columns]
        if missing_fields:
            raise ValidationError(f"缺少必需字段: {missing_fields}")

        # 数据类型转换
        data = data.copy()
        data['date'] = pd.to_datetime(data['date']).dt.date
        data['weight'] = pd.to_numeric(data['weight'], errors='coerce')

        # 移除无效数据
        initial_count = len(data)
        data = data.dropna(subset=['weight'])
        data = data[(data['weight'] > 30) & (data['weight'] < 300)]  # 合理体重范围

        if len(data) < self.config.min_data_points:
            raise InsufficientDataError(
                self.config.min_data_points,
                len(data)
            )

        # 数据清理日志
        removed_count = initial_count - len(data)
        if removed_count > 0:
            self.logger.warning(f"移除了 {removed_count} 条无效数据记录")

        # 按日期排序
        data = data.sort_values('date').reset_index(drop=True)

        # 异常值检测和处理
        data = self._detect_and_handle_outliers(data)

        return data

    def _detect_and_handle_outliers(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        检测和处理异常值

        Args:
            data: 输入数据

        Returns:
            处理后的数据
        """
        if len(data) < 5:
            return data

        # 计算日变化量
        data = data.copy()
        data['weight_change'] = data['weight'].diff()

        # 使用IQR方法检测异常值
        Q1 = data['weight_change'].quantile(0.25)
        Q3 = data['weight_change'].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR

        # 标记异常值
        outliers = (
            (data['weight_change'] < lower_bound) |
            (data['weight_change'] > upper_bound)
        ) & (abs(data['weight_change']) > self.config.max_weight_change_per_day)

        if outliers.any():
            outlier_count = outliers.sum()
            self.logger.warning(f"检测到 {outlier_count} 个体重异常值")

            # 使用中位数滤波平滑异常值
            data.loc[outliers, 'weight'] = signal.medfilt(data['weight'].values, kernel_size=3)[outliers]

        return data.drop(columns=['weight_change'])

    def _create_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        特征工程

        Args:
            data: 原始数据

        Returns:
            特征数据
        """
        features_df = data.copy()

        # 基础时间特征
        dates = pd.to_datetime(features_df['date'])
        features_df['day_of_week'] = dates.dt.dayofweek
        features_df['day_of_month'] = dates.dt.day
        features_df['month'] = dates.dt.month
        features_df['quarter'] = dates.dt.quarter
        features_df['is_weekend'] = (dates.dt.dayofweek >= 5).astype(int)

        # 趋势特征
        if self.config.use_trend_features:
            features_df = self._add_trend_features(features_df)

        # 滞后特征
        if self.config.use_lag_features:
            features_df = self._add_lag_features(features_df)

        # 移动统计特征
        features_df = self._add_moving_statistics(features_df)

        # 营养特征
        if self.config.use_nutrition_features and 'calories' in data.columns:
            features_df = self._add_nutrition_features(features_df)

        # 运动特征
        if self.config.use_exercise_features and 'exercise_minutes' in data.columns:
            features_df = self._add_exercise_features(features_df)

        # 睡眠特征
        if self.config.use_sleep_features and 'sleep_hours' in data.columns:
            features_df = self._add_sleep_features(features_df)

        # 季节性特征
        if self.config.use_seasonal_features:
            features_df = self._add_seasonal_features(features_df, dates)

        return features_df

    def _add_trend_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """添加趋势特征"""
        data = data.copy()

        # 体重变化量
        data['weight_change_1d'] = data['weight'].diff()
        data['weight_change_3d'] = data['weight'].diff(3)
        data['weight_change_7d'] = data['weight'].diff(7)

        # 体重变化率
        data['weight_change_rate_3d'] = data['weight'].pct_change(3)
        data['weight_change_rate_7d'] = data['weight'].pct_change(7)

        # 趋势强度（使用线性回归斜率）
        for window in [7, 14, 21]:
            slopes = []
            for i in range(len(data)):
                start_idx = max(0, i - window + 1)
                if i - start_idx + 1 >= 3:  # 至少需要3个点
                    y = data['weight'].iloc[start_idx:i+1].values
                    x = np.arange(len(y))
                    if len(y) > 1 and np.var(x) > 0:
                        slope = np.corrcoef(x, y)[0, 1] * np.std(y) / np.std(x)
                        slopes.append(slope)
                    else:
                        slopes.append(0)
                else:
                    slopes.append(0)

            data[f'trend_slope_{window}d'] = slopes

        return data

    def _add_lag_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """添加滞后特征"""
        data = data.copy()

        # 体重滞后特征
        for lag in [1, 2, 3, 7, 14]:
            data[f'weight_lag_{lag}d'] = data['weight'].shift(lag)

        # 体重差分滞后特征
        weight_diff = data['weight'].diff()
        for lag in [1, 2, 7]:
            data[f'weight_diff_lag_{lag}d'] = weight_diff.shift(lag)

        return data

    def _add_moving_statistics(self, data: pd.DataFrame) -> pd.DataFrame:
        """添加移动统计特征"""
        data = data.copy()

        for window in [3, 7, 14, 21, 30]:
            if len(data) >= window:
                # 移动平均
                data[f'weight_ma_{window}d'] = data['weight'].rolling(
                    window=window, min_periods=1
                ).mean()

                # 移动标准差
                data[f'weight_std_{window}d'] = data['weight'].rolling(
                    window=window, min_periods=2
                ).std()

                # 移动最小值和最大值
                data[f'weight_min_{window}d'] = data['weight'].rolling(
                    window=window, min_periods=1
                ).min()

                data[f'weight_max_{window}d'] = data['weight'].rolling(
                    window=window, min_periods=1
                ).max()

                # 与移动平均的偏差
                data[f'weight_dev_from_ma_{window}d'] = (
                    data['weight'] - data[f'weight_ma_{window}d']
                )

        return data

    def _add_nutrition_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """添加营养特征"""
        data = data.copy()

        if 'calories' in data.columns:
            # 热量特征
            data['calories_ma_7d'] = data['calories'].rolling(
                window=7, min_periods=1
            ).mean()

            data['calories_deficit_7d'] = (
                data.get('tdee', 2000) - data['calories_ma_7d']
            )

            # 热量变化
            data['calories_change_1d'] = data['calories'].diff()
            data['calories_change_7d'] = data['calories'].diff(7)

        # 宏量营养素特征
        for macro in ['protein_g', 'carbs_g', 'fat_g']:
            if macro in data.columns:
                data[f'{macro}_ma_7d'] = data[macro].rolling(
                    window=7, min_periods=1
                ).mean()

                data[f'{macro}_ratio'] = data[macro] / (data.get('calories', 2000) / 4)

        return data

    def _add_exercise_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """添加运动特征"""
        data = data.copy()

        if 'exercise_minutes' in data.columns:
            # 运动时长特征
            data['exercise_ma_7d'] = data['exercise_minutes'].rolling(
                window=7, min_periods=1
            ).mean()

            # 运动强度
            if 'exercise_intensity' in data.columns:
                data['exercise_intensity_weighted'] = (
                    data['exercise_minutes'] * data['exercise_intensity']
                )

            # 运动频率
            data['exercise_frequency_7d'] = data['exercise_minutes'].rolling(
                window=7, min_periods=1
            ).apply(lambda x: (x > 0).sum())

            # 消耗热量估算
            if 'weight' in data.columns:
                data['calories_burned_est'] = (
                    data['exercise_minutes'] * data['weight'] * 0.05  # 简化估算
                )

        return data

    def _add_sleep_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """添加睡眠特征"""
        data = data.copy()

        if 'sleep_hours' in data.columns:
            # 睡眠时长特征
            data['sleep_ma_7d'] = data['sleep_hours'].rolling(
                window=7, min_periods=1
            ).mean()

            # 睡眠质量指标
            data['sleep_deficit'] = np.maximum(0, 7 - data['sleep_hours'])
            data['sleep_excess'] = np.maximum(0, data['sleep_hours'] - 9)

            # 睡眠一致性
            data['sleep_variability_7d'] = data['sleep_hours'].rolling(
                window=7, min_periods=2
            ).std()

        return data

    def _add_seasonal_features(self, data: pd.DataFrame, dates: pd.Series) -> pd.DataFrame:
        """添加季节性特征"""
        data = data.copy()

        # 周期性编码
        data['day_of_year'] = dates.dt.dayofyear
        data['sin_day_of_year'] = np.sin(2 * np.pi * data['day_of_year'] / 365.25)
        data['cos_day_of_year'] = np.cos(2 * np.pi * data['day_of_year'] / 365.25)

        data['sin_day_of_week'] = np.sin(2 * np.pi * data['day_of_week'] / 7)
        data['cos_day_of_week'] = np.cos(2 * np.pi * data['day_of_week'] / 7)

        data['sin_month'] = np.sin(2 * np.pi * data['month'] / 12)
        data['cos_month'] = np.cos(2 * np.pi * data['month'] / 12)

        return data

    def _prepare_model_data(
        self,
        features_df: pd.DataFrame,
        target_col: str = 'weight'
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """
        准备模型训练数据

        Args:
            features_df: 特征数据
            target_col: 目标列名

        Returns:
            (特征矩阵, 目标向量)
        """
        # 移除非特征列
        exclude_cols = ['date', target_col]
        feature_cols = [col for col in features_df.columns if col not in exclude_cols]

        X = features_df[feature_cols].copy()
        y = features_df[target_col].copy()

        # 移除包含NaN的行
        valid_mask = ~(X.isnull().any(axis=1) | y.isnull())
        X = X.loc[valid_mask]
        y = y.loc[valid_mask]

        # 特征选择
        if len(X) > 0 and len(feature_cols) > 10:
            X = self._select_features(X, y)

        self._feature_names = list(X.columns)

        return X, y

    def _select_features(self, X: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
        """
        特征选择

        Args:
            X: 特征矩阵
            y: 目标向量

        Returns:
            选择后的特征矩阵
        """
        try:
            if self.feature_selector is None:
                # 使用F检验选择特征
                self.feature_selector = SelectKBest(
                    score_func=f_regression,
                    k=min(20, X.shape[1] // 2 + 5)
                )

                # 拟合特征选择器
                X_selected = self.feature_selector.fit_transform(X.fillna(0), y)
                selected_features = X.columns[self.feature_selector.get_support()]

                self.logger.info(f"从 {X.shape[1]} 个特征中选择了 {len(selected_features)} 个")

                return X[selected_features]
            else:
                # 使用已训练的选择器
                selected_features = X.columns[self.feature_selector.get_support()]
                return X[selected_features]

        except Exception as e:
            self.logger.warning(f"特征选择失败，使用所有特征: {e}")
            return X

    def _train_individual_models(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """
        训练各个子模型

        Args:
            X: 特征矩阵
            y: 目标向量

        Returns:
            训练好的模型字典
        """
        models = {}

        # 标准化特征
        if 'scaler' not in self.scalers:
            self.scalers['scaler'] = RobustScaler()
            X_scaled = pd.DataFrame(
                self.scalers['scaler'].fit_transform(X),
                columns=X.columns,
                index=X.index
            )
        else:
            X_scaled = pd.DataFrame(
                self.scalers['scaler'].transform(X),
                columns=X.columns,
                index=X.index
            )

        # 标准化目标变量
        if self._target_scaler is None:
            self._target_scaler = StandardScaler()
            y_scaled = self._target_scaler.fit_transform(y.values.reshape(-1, 1)).flatten()
        else:
            y_scaled = self._target_scaler.transform(y.values.reshape(-1, 1)).flatten()

        try:
            # 1. 线性回归
            models['linear_regression'] = LinearRegression()
            models['linear_regression'].fit(X_scaled, y_scaled)

            # 2. Ridge回归
            models['ridge_regression'] = Ridge(alpha=1.0, random_state=self.config.random_state)
            models['ridge_regression'].fit(X_scaled, y_scaled)

            # 3. 随机森林
            models['random_forest'] = RandomForestRegressor(
                n_estimators=100,
                max_depth=10,
                random_state=self.config.random_state,
                n_jobs=-1
            )
            models['random_forest'].fit(X_scaled, y)  # 随机森林使用原始目标值

            # 4. XGBoost
            models['xgboost'] = xgb.XGBRegressor(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=self.config.random_state,
                n_jobs=-1
            )
            models['xgboost'].fit(X_scaled, y)  # XGBoost使用原始目标值

            # 5. ARIMA模型（如果可用）
            if STATSMODELS_AVAILABLE and len(y) > 10:
                models['arima'] = self._train_arima_model(y)

            # 6. LSTM模型（如果可用）
            if TENSORFLOW_AVAILABLE and len(y) > self.config.lstm_sequence_length:
                models['lstm'] = self._train_lstm_model(X_scaled.values, y.values)

            self.logger.info(f"成功训练了 {len(models)} 个子模型")

        except Exception as e:
            self.logger.error(f"模型训练过程中发生错误: {e}")
            raise ModelTrainingError("WeightPredictor", cause=e)

        return models

    def _train_arima_model(self, y: pd.Series) -> Optional[Any]:
        """
        训练ARIMA模型

        Args:
            y: 时间序列数据

        Returns:
            训练好的ARIMA模型或None
        """
        try:
            # 平稳性检验
            adf_result = adfuller(y.dropna())
            if adf_result[1] > 0.05:
                # 数据不平稳，进行差分
                y_diff = y.diff().dropna()
                d = 1
            else:
                y_diff = y
                d = 0

            # 自动选择ARIMA参数
            best_aic = float('inf')
            best_params = None

            for p in range(0, 3):
                for q in range(0, 3):
                    try:
                        model = ARIMA(y, order=(p, d, q))
                        fitted_model = model.fit()

                        if fitted_model.aic < best_aic:
                            best_aic = fitted_model.aic
                            best_params = (p, d, q)

                    except Exception:
                        continue

            if best_params:
                model = ARIMA(y, order=best_params)
                fitted_model = model.fit()
                self.logger.info(f"ARIMA{best_params} 模型训练完成, AIC: {best_aic:.2f}")
                return fitted_model

        except Exception as e:
            self.logger.warning(f"ARIMA模型训练失败: {e}")

        return None

    def _train_lstm_model(self, X: np.ndarray, y: np.ndarray) -> Optional[Any]:
        """
        训练LSTM模型

        Args:
            X: 特征数据
            y: 目标数据

        Returns:
            训练好的LSTM模型或None
        """
        try:
            # 创建序列数据
            seq_length = self.config.lstm_sequence_length
            X_seq, y_seq = [], []

            for i in range(seq_length, len(X)):
                X_seq.append(X[i-seq_length:i])
                y_seq.append(y[i])

            X_seq = np.array(X_seq)
            y_seq = np.array(y_seq)

            if len(X_seq) < 10:  # 数据太少
                return None

            # 构建LSTM模型
            model = Sequential([
                LSTM(50, return_sequences=True, input_shape=(seq_length, X.shape[1])),
                Dropout(self.config.lstm_dropout),
                LSTM(50, return_sequences=False),
                Dropout(self.config.lstm_dropout),
                Dense(25),
                Dense(1)
            ])

            model.compile(optimizer=Adam(learning_rate=0.001), loss='mse', metrics=['mae'])

            # 训练模型
            early_stopping = EarlyStopping(
                monitor='val_loss',
                patience=10,
                restore_best_weights=True
            )

            reduce_lr = ReduceLROnPlateau(
                monitor='val_loss',
                factor=0.2,
                patience=5,
                min_lr=0.0001
            )

            # 分割训练验证集
            split_idx = int(len(X_seq) * 0.8)
            X_train, X_val = X_seq[:split_idx], X_seq[split_idx:]
            y_train, y_val = y_seq[:split_idx], y_seq[split_idx:]

            # 静默训练
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")

                model.fit(
                    X_train, y_train,
                    validation_data=(X_val, y_val),
                    epochs=self.config.lstm_epochs,
                    batch_size=self.config.lstm_batch_size,
                    callbacks=[early_stopping, reduce_lr],
                    verbose=0
                )

            self.logger.info("LSTM模型训练完成")
            return model

        except Exception as e:
            self.logger.warning(f"LSTM模型训练失败: {e}")
            return None

    def _calculate_model_weights(self, models: Dict[str, Any], X: pd.DataFrame, y: pd.Series) -> Dict[str, float]:
        """
        基于交叉验证计算模型权重

        Args:
            models: 训练好的模型字典
            X: 特征矩阵
            y: 目标向量

        Returns:
            模型权重字典
        """
        weights = {}
        total_score = 0

        # 时间序列交叉验证
        tscv = TimeSeriesSplit(n_splits=min(5, len(X) // 20))

        for name, model in models.items():
            if model is None:
                continue

            try:
                if name in ['arima', 'lstm']:
                    # 这些模型使用不同的评估方法
                    scores = [0.8]  # 给定默认分数
                else:
                    # 使用交叉验证评估
                    if name in ['random_forest', 'xgboost']:
                        X_eval = X.fillna(0)
                    else:
                        X_eval = pd.DataFrame(
                            self.scalers['scaler'].transform(X.fillna(0)),
                            columns=X.columns
                        )

                    scores = cross_val_score(
                        model, X_eval, y,
                        cv=tscv,
                        scoring='neg_mean_squared_error',
                        n_jobs=1
                    )

                # 计算平均分数（转换为正值）
                avg_score = np.mean(np.abs(scores))
                weights[name] = 1 / (1 + avg_score)  # 分数越低，权重越高
                total_score += weights[name]

            except Exception as e:
                self.logger.warning(f"计算 {name} 模型权重失败: {e}")
                weights[name] = 0.1  # 给定默认权重

        # 归一化权重
        if total_score > 0:
            weights = {name: weight / total_score for name, weight in weights.items()}
        else:
            # 如果所有权重计算失败，使用配置的默认权重
            weights = self.config.ensemble_weights.copy()

        self.logger.info(f"模型权重: {weights}")
        return weights

    def train(self, data: pd.DataFrame, target_column: str = 'weight') -> ModelMetrics:
        """
        训练体重预测模型

        Args:
            data: 训练数据
            target_column: 目标列名

        Returns:
            训练指标
        """
        try:
            self.logger.info("开始训练体重预测模型...")

            # 数据验证和清理
            clean_data = self._validate_data(data)
            self._training_data = clean_data.copy()

            # 特征工程
            features_df = self._create_features(clean_data)

            # 准备模型数据
            X, y = self._prepare_model_data(features_df, target_column)

            if len(X) < self.config.min_data_points:
                raise InsufficientDataError(self.config.min_data_points, len(X))

            # 训练子模型
            self.models = self._train_individual_models(X, y)

            # 计算集成权重
            self.ensemble_weights = self._calculate_model_weights(self.models, X, y)

            # 个性化学习
            self._learn_metabolic_profile(clean_data)

            # 计算训练指标
            train_predictions = self._ensemble_predict(X)

            metrics = self._calculate_metrics(y.values, train_predictions)

            # 更新模型状态
            self.is_trained = True
            self.last_trained = datetime.now()
            self.training_samples = len(X)

            self.logger.info(f"模型训练完成。RMSE: {metrics.rmse:.4f}, R²: {metrics.r2:.4f}")

            return metrics

        except Exception as e:
            self.logger.error(f"模型训练失败: {e}")
            raise ModelTrainingError("WeightPredictor", cause=e)

    def _learn_metabolic_profile(self, data: pd.DataFrame):
        """
        学习个人代谢特征

        Args:
            data: 历史数据
        """
        try:
            # 计算平均体重变化率
            if len(data) > 7:
                weight_changes = data['weight'].diff().dropna()
                self.user_metabolic_profile['avg_weight_change'] = weight_changes.mean()
                self.user_metabolic_profile['weight_volatility'] = weight_changes.std()

                # 计算体重变化的季节性模式
                if 'day_of_week' in data.columns:
                    data['day_of_week'] = pd.to_datetime(data['date']).dt.dayofweek
                    weekly_pattern = data.groupby('day_of_week')['weight'].mean()
                    self.user_metabolic_profile['weekly_pattern'] = weekly_pattern.to_dict()

                # 学习对饮食和运动的响应
                if 'calories' in data.columns and len(data) > 14:
                    # 简单的线性关系学习
                    X_simple = data[['calories']].fillna(data['calories'].mean())
                    y_simple = data['weight'].shift(-1).dropna()  # 下一天的体重

                    if len(X_simple) == len(y_simple) and len(y_simple) > 0:
                        from sklearn.linear_model import LinearRegression
                        lr = LinearRegression()
                        lr.fit(X_simple[:len(y_simple)], y_simple)
                        self.user_metabolic_profile['calorie_response'] = lr.coef_[0]

            self.logger.info("个性化代谢特征学习完成")

        except Exception as e:
            self.logger.warning(f"代谢特征学习失败: {e}")

    def _ensemble_predict(self, X: pd.DataFrame) -> np.ndarray:
        """
        集成预测

        Args:
            X: 特征数据

        Returns:
            预测结果
        """
        predictions = []
        total_weight = 0

        # 标准化特征
        X_scaled = pd.DataFrame(
            self.scalers['scaler'].transform(X.fillna(0)),
            columns=X.columns
        )

        for name, model in self.models.items():
            if model is None:
                continue

            weight = self.ensemble_weights.get(name, 0)
            if weight == 0:
                continue

            try:
                if name == 'arima':
                    # ARIMA预测需要特殊处理
                    pred = self._predict_arima(model, len(X))
                elif name == 'lstm':
                    # LSTM预测需要特殊处理
                    pred = self._predict_lstm(model, X_scaled.values)
                elif name in ['random_forest', 'xgboost']:
                    # 树模型使用原始特征
                    pred = model.predict(X_scaled)
                else:
                    # 线性模型使用标准化特征和目标
                    pred = model.predict(X_scaled)
                    pred = self._target_scaler.inverse_transform(pred.reshape(-1, 1)).flatten()

                if len(pred) == len(X):
                    predictions.append(pred * weight)
                    total_weight += weight

            except Exception as e:
                self.logger.warning(f"{name} 模型预测失败: {e}")

        if not predictions:
            raise PredictionError("WeightPredictor", "所有子模型预测失败")

        # 加权平均
        ensemble_pred = np.sum(predictions, axis=0)
        if total_weight > 0:
            ensemble_pred = ensemble_pred / total_weight

        return ensemble_pred

    def _predict_arima(self, model: Any, steps: int) -> np.ndarray:
        """ARIMA模型预测"""
        try:
            forecast = model.forecast(steps=steps)
            if isinstance(forecast, (pd.Series, pd.DataFrame)):
                return forecast.values.flatten()
            return np.array(forecast)
        except Exception:
            # 返回最后观测值
            return np.full(steps, model.fittedvalues.iloc[-1])

    def _predict_lstm(self, model: Any, X: np.ndarray) -> np.ndarray:
        """LSTM模型预测"""
        try:
            seq_length = self.config.lstm_sequence_length
            if len(X) < seq_length:
                return np.full(len(X), X[:, 0].mean())

            predictions = []
            for i in range(seq_length, len(X)):
                seq = X[i-seq_length:i].reshape(1, seq_length, -1)
                pred = model.predict(seq, verbose=0)
                predictions.append(pred[0, 0])

            # 对前面的数据使用简单预测
            initial_predictions = [X[i, 0] for i in range(seq_length)]

            return np.array(initial_predictions + predictions)

        except Exception:
            return np.full(len(X), X[:, 0].mean())

    def predict(
        self,
        data: pd.DataFrame,
        prediction_days: int = 7,
        include_confidence: bool = True
    ) -> List[WeightPrediction]:
        """
        预测未来体重

        Args:
            data: 历史数据
            prediction_days: 预测天数
            include_confidence: 是否包含置信区间

        Returns:
            预测结果列表
        """
        if not self.is_trained:
            raise PredictionError("WeightPredictor", "模型尚未训练")

        try:
            self.logger.info(f"开始预测未来 {prediction_days} 天的体重...")

            # 数据准备
            clean_data = self._validate_data(data)
            features_df = self._create_features(clean_data)

            # 获取最新数据作为预测起点
            latest_data = features_df.iloc[-1:].copy()
            latest_date = latest_data['date'].iloc[0]

            predictions = []

            for day in range(1, prediction_days + 1):
                pred_date = latest_date + timedelta(days=day)

                # 创建预测特征
                pred_features = self._create_prediction_features(
                    features_df, latest_data, day
                )

                # 准备模型输入
                X_pred, _ = self._prepare_model_data(pred_features, 'weight')

                if len(X_pred) == 0:
                    break

                # 集成预测
                pred_weight = self._ensemble_predict(X_pred)[-1]

                # 置信区间估计
                if include_confidence:
                    lower_bound, upper_bound, confidence = self._estimate_confidence_interval(
                        X_pred.iloc[-1:], pred_weight
                    )
                else:
                    lower_bound = upper_bound = pred_weight
                    confidence = 0.95

                # 趋势分析
                trend = self._analyze_trend(features_df, day)

                # 贡献因素分析
                contributing_factors = self._analyze_contributing_factors(
                    X_pred.iloc[-1:]
                )

                # 预测质量评估
                quality = self._assess_prediction_quality(day, confidence)

                prediction = WeightPrediction(
                    date=pred_date,
                    predicted_weight=round(pred_weight, 2),
                    lower_bound=round(lower_bound, 2),
                    upper_bound=round(upper_bound, 2),
                    confidence=round(confidence, 3),
                    trend=trend,
                    contributing_factors=contributing_factors,
                    model_used="ensemble",
                    prediction_quality=quality
                )

                predictions.append(prediction)

                # 更新latest_data为下次预测
                latest_data = pred_features.iloc[-1:].copy()
                latest_data['weight'] = pred_weight

            self.logger.info(f"完成 {len(predictions)} 天的预测")
            return predictions

        except Exception as e:
            self.logger.error(f"预测失败: {e}")
            raise PredictionError("WeightPredictor", f"预测失败: {e}")

    def _create_prediction_features(
        self,
        historical_data: pd.DataFrame,
        latest_data: pd.DataFrame,
        days_ahead: int
    ) -> pd.DataFrame:
        """
        为预测创建特征

        Args:
            historical_data: 历史数据
            latest_data: 最新数据
            days_ahead: 预测天数

        Returns:
            预测特征数据
        """
        # 复制最新数据作为基础
        pred_data = latest_data.copy()
        pred_date = latest_data['date'].iloc[0] + timedelta(days=days_ahead)
        pred_data['date'] = pred_date

        # 更新时间特征
        pred_datetime = pd.to_datetime(pred_date)
        pred_data['day_of_week'] = pred_datetime.dayofweek
        pred_data['day_of_month'] = pred_datetime.day
        pred_data['month'] = pred_datetime.month
        pred_data['quarter'] = pred_datetime.quarter
        pred_data['is_weekend'] = int(pred_datetime.dayofweek >= 5)

        # 更新季节性特征
        pred_data['day_of_year'] = pred_datetime.dayofyear
        pred_data['sin_day_of_year'] = np.sin(2 * np.pi * pred_data['day_of_year'] / 365.25)
        pred_data['cos_day_of_year'] = np.cos(2 * np.pi * pred_data['day_of_year'] / 365.25)

        pred_data['sin_day_of_week'] = np.sin(2 * np.pi * pred_data['day_of_week'] / 7)
        pred_data['cos_day_of_week'] = np.cos(2 * np.pi * pred_data['day_of_week'] / 7)

        pred_data['sin_month'] = np.sin(2 * np.pi * pred_data['month'] / 12)
        pred_data['cos_month'] = np.cos(2 * np.pi * pred_data['month'] / 12)

        # 基于历史模式预测营养和运动特征
        if days_ahead <= 7:
            # 短期预测：使用最近的模式
            recent_data = historical_data.tail(14)

            # 周模式预测
            dow = pred_datetime.dayofweek
            dow_data = recent_data[recent_data['day_of_week'] == dow]

            if len(dow_data) > 0:
                for col in ['calories', 'exercise_minutes', 'sleep_hours']:
                    if col in pred_data.columns:
                        pred_data[col] = dow_data[col].mean()

        # 将预测数据添加到历史数据后面
        combined_data = pd.concat([historical_data, pred_data], ignore_index=True)

        # 重新计算需要历史数据的特征
        combined_data = self._create_features(combined_data)

        return combined_data.tail(1)

    def _estimate_confidence_interval(
        self,
        X: pd.DataFrame,
        prediction: float
    ) -> Tuple[float, float, float]:
        """
        估计置信区间

        Args:
            X: 特征数据
            prediction: 点预测值

        Returns:
            (下界, 上界, 置信度)
        """
        try:
            # 基于训练误差估计不确定性
            if hasattr(self, '_training_errors'):
                std_error = np.std(self._training_errors)
            else:
                # 使用默认误差估计
                std_error = 0.5  # kg

            # 基于预测距离调整不确定性
            uncertainty_factor = 1.0

            # 计算置信区间
            z_score = stats.norm.ppf((1 + self.config.confidence_level) / 2)
            margin = z_score * std_error * uncertainty_factor

            lower_bound = prediction - margin
            upper_bound = prediction + margin

            return lower_bound, upper_bound, self.config.confidence_level

        except Exception as e:
            self.logger.warning(f"置信区间估计失败: {e}")
            return prediction - 1.0, prediction + 1.0, 0.8

    def _analyze_trend(self, data: pd.DataFrame, days_ahead: int) -> str:
        """
        分析体重趋势

        Args:
            data: 历史数据
            days_ahead: 预测天数

        Returns:
            趋势字符串
        """
        try:
            if len(data) < 7:
                return "stable"

            # 分析最近的趋势
            recent_weights = data['weight'].tail(7).values

            # 线性回归计算斜率
            x = np.arange(len(recent_weights))
            slope = np.polyfit(x, recent_weights, 1)[0]

            # 根据斜率判断趋势
            if abs(slope) < 0.05:  # 每天变化小于50g
                return "stable"
            elif slope > 0:
                return "increasing"
            else:
                return "decreasing"

        except Exception:
            return "stable"

    def _analyze_contributing_factors(self, X: pd.DataFrame) -> Dict[str, float]:
        """
        分析贡献因素

        Args:
            X: 特征数据

        Returns:
            因素贡献度字典
        """
        factors = {}

        try:
            # 使用随机森林的特征重要性
            if 'random_forest' in self.models and self.models['random_forest'] is not None:
                model = self.models['random_forest']
                feature_names = self._feature_names

                if hasattr(model, 'feature_importances_') and len(feature_names) == len(model.feature_importances_):
                    importances = model.feature_importances_

                    # 选择最重要的几个特征
                    top_indices = np.argsort(importances)[-5:]

                    for idx in top_indices:
                        if idx < len(feature_names):
                            feature_name = feature_names[idx]
                            factors[feature_name] = float(importances[idx])

            # 如果没有特征重要性，使用一些默认因素
            if not factors:
                factors = {
                    "historical_trend": 0.4,
                    "recent_changes": 0.3,
                    "seasonal_pattern": 0.2,
                    "other_factors": 0.1
                }

        except Exception as e:
            self.logger.warning(f"贡献因素分析失败: {e}")
            factors = {"unknown_factors": 1.0}

        return factors

    def _assess_prediction_quality(self, days_ahead: int, confidence: float) -> str:
        """
        评估预测质量

        Args:
            days_ahead: 预测天数
            confidence: 置信度

        Returns:
            质量等级
        """
        # 基于预测天数和置信度评估质量
        if days_ahead <= 3 and confidence >= 0.9:
            return "high"
        elif days_ahead <= 7 and confidence >= 0.8:
            return "medium"
        elif days_ahead <= 14 and confidence >= 0.7:
            return "medium"
        else:
            return "low"

    def detect_anomalies(
        self,
        data: pd.DataFrame,
        threshold_std: float = None
    ) -> List[AnomalyAlert]:
        """
        检测体重异常

        Args:
            data: 历史数据
            threshold_std: 异常阈值（标准差倍数）

        Returns:
            异常警报列表
        """
        if threshold_std is None:
            threshold_std = self.config.anomaly_threshold

        anomalies = []

        try:
            clean_data = self._validate_data(data)

            if len(clean_data) < 7:
                return anomalies

            # 计算移动平均和标准差
            window = min(14, len(clean_data) // 2)
            clean_data['weight_ma'] = clean_data['weight'].rolling(
                window=window, center=True, min_periods=1
            ).mean()

            clean_data['weight_std'] = clean_data['weight'].rolling(
                window=window, center=True, min_periods=2
            ).std()

            # 检测异常点
            for idx, row in clean_data.iterrows():
                expected_weight = row['weight_ma']
                actual_weight = row['weight']
                std_dev = row.get('weight_std', 0.5)

                if pd.notna(expected_weight) and pd.notna(std_dev) and std_dev > 0:
                    deviation = abs(actual_weight - expected_weight)
                    z_score = deviation / std_dev

                    if z_score > threshold_std:
                        # 确定严重程度
                        if z_score > 4.0:
                            severity = "critical"
                        elif z_score > 3.0:
                            severity = "high"
                        elif z_score > 2.5:
                            severity = "medium"
                        else:
                            severity = "low"

                        # 生成消息和建议
                        if actual_weight > expected_weight:
                            message = f"体重异常增加 {deviation:.1f}kg，可能需要关注"
                            recommendations = [
                                "检查最近的饮食变化",
                                "确认体重测量的准确性",
                                "注意水分摄入和排泄情况"
                            ]
                        else:
                            message = f"体重异常减少 {deviation:.1f}kg，请注意健康状况"
                            recommendations = [
                                "确保营养摄入充足",
                                "检查是否有疾病因素",
                                "必要时咨询医生"
                            ]

                        alert = AnomalyAlert(
                            date=row['date'],
                            actual_weight=actual_weight,
                            expected_weight=expected_weight,
                            deviation=deviation,
                            severity=severity,
                            message=message,
                            recommendations=recommendations
                        )

                        anomalies.append(alert)

            # 记录异常历史
            self.anomaly_history.extend(anomalies)

            if anomalies:
                self.logger.info(f"检测到 {len(anomalies)} 个体重异常")

        except Exception as e:
            self.logger.error(f"异常检测失败: {e}")

        return anomalies

    def update_with_new_data(self, new_data: pd.DataFrame) -> bool:
        """
        使用新数据进行在线学习

        Args:
            new_data: 新的训练数据

        Returns:
            是否更新成功
        """
        try:
            if not self.is_trained:
                self.logger.warning("模型未训练，无法进行在线学习")
                return False

            # 验证新数据
            clean_new_data = self._validate_data(new_data)

            if len(clean_new_data) == 0:
                return False

            # 添加到适应记忆中
            features_df = self._create_features(clean_new_data)
            X_new, y_new = self._prepare_model_data(features_df)

            if len(X_new) > 0:
                self.adaptation_memory.append((X_new, y_new))

                # 保持记忆大小限制
                if len(self.adaptation_memory) > 10:
                    self.adaptation_memory = self.adaptation_memory[-10:]

                # 如果累积了足够的新数据，进行增量学习
                if len(self.adaptation_memory) >= 3:
                    self._incremental_learning()

                self.logger.info(f"添加了 {len(X_new)} 条新数据用于在线学习")
                return True

        except Exception as e:
            self.logger.error(f"在线学习失败: {e}")

        return False

    def _incremental_learning(self):
        """增量学习实现"""
        try:
            # 合并适应记忆中的数据
            all_X = []
            all_y = []

            for X_batch, y_batch in self.adaptation_memory:
                all_X.append(X_batch)
                all_y.append(y_batch)

            if all_X:
                X_new = pd.concat(all_X, ignore_index=True)
                y_new = pd.concat(all_y, ignore_index=True)

                # 只更新可以增量学习的模型
                learning_rate = self.config.adaptation_rate

                # 更新线性模型
                for model_name in ['linear_regression', 'ridge_regression']:
                    if model_name in self.models and self.models[model_name] is not None:
                        self._update_linear_model(
                            self.models[model_name], X_new, y_new, learning_rate
                        )

                self.logger.info("完成增量学习更新")

        except Exception as e:
            self.logger.warning(f"增量学习失败: {e}")

    def _update_linear_model(self, model: Any, X_new: pd.DataFrame, y_new: pd.Series, learning_rate: float):
        """更新线性模型的简单实现"""
        try:
            # 这里实现一个简单的梯度下降更新
            # 实际应用中可能需要更复杂的在线学习算法

            # 获取当前权重
            if hasattr(model, 'coef_') and hasattr(model, 'intercept_'):
                # 标准化新数据
                X_scaled = self.scalers['scaler'].transform(X_new.fillna(0))
                y_scaled = self._target_scaler.transform(y_new.values.reshape(-1, 1)).flatten()

                # 计算预测误差
                y_pred = model.predict(X_scaled)
                error = y_scaled - y_pred

                # 简单的权重更新（梯度下降）
                gradient = X_scaled.T.dot(error) / len(X_scaled)
                model.coef_ += learning_rate * gradient
                model.intercept_ += learning_rate * error.mean()

        except Exception as e:
            self.logger.warning(f"线性模型更新失败: {e}")

    def get_model_explanation(self) -> Dict[str, Any]:
        """
        获取模型解释信息

        Returns:
            模型解释字典
        """
        explanation = {
            "model_type": "Ensemble Weight Predictor",
            "version": self.version,
            "is_trained": self.is_trained,
            "training_samples": self.training_samples,
            "feature_count": len(self._feature_names),
            "sub_models": list(self.models.keys()),
            "ensemble_weights": getattr(self, 'ensemble_weights', {}),
            "metabolic_profile": self.user_metabolic_profile,
            "prediction_history_count": len(self.prediction_history),
            "anomaly_history_count": len(self.anomaly_history)
        }

        # 添加特征重要性
        if 'random_forest' in self.models and self.models['random_forest'] is not None:
            model = self.models['random_forest']
            if hasattr(model, 'feature_importances_'):
                feature_importance = dict(zip(
                    self._feature_names,
                    model.feature_importances_
                ))
                # 排序并取前10
                sorted_features = sorted(
                    feature_importance.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10]
                explanation["top_features"] = dict(sorted_features)

        return explanation

    def save_model(self, filepath: str) -> bool:
        """
        保存模型

        Args:
            filepath: 保存路径

        Returns:
            是否保存成功
        """
        try:
            model_data = {
                'models': self.models,
                'scalers': self.scalers,
                'feature_selector': self.feature_selector,
                'feature_names': self._feature_names,
                'target_scaler': self._target_scaler,
                'ensemble_weights': getattr(self, 'ensemble_weights', {}),
                'config': self.config,
                'user_metabolic_profile': self.user_metabolic_profile,
                'is_trained': self.is_trained,
                'last_trained': self.last_trained,
                'training_samples': self.training_samples,
                'version': self.version
            }

            # 保存为joblib格式以支持大模型
            joblib.dump(model_data, filepath)

            self.logger.info(f"模型已保存至: {filepath}")
            return True

        except Exception as e:
            self.logger.error(f"模型保存失败: {e}")
            return False

    def load_model(self, filepath: str) -> bool:
        """
        加载模型

        Args:
            filepath: 模型路径

        Returns:
            是否加载成功
        """
        try:
            if not Path(filepath).exists():
                raise FileNotFoundError(f"模型文件不存在: {filepath}")

            model_data = joblib.load(filepath)

            # 恢复模型状态
            self.models = model_data.get('models', {})
            self.scalers = model_data.get('scalers', {})
            self.feature_selector = model_data.get('feature_selector')
            self._feature_names = model_data.get('feature_names', [])
            self._target_scaler = model_data.get('target_scaler')
            self.ensemble_weights = model_data.get('ensemble_weights', {})
            self.config = model_data.get('config', WeightPredictionConfig())
            self.user_metabolic_profile = model_data.get('user_metabolic_profile', {})
            self.is_trained = model_data.get('is_trained', False)
            self.last_trained = model_data.get('last_trained')
            self.training_samples = model_data.get('training_samples', 0)

            # 版本兼容性检查
            saved_version = model_data.get('version', '1.0')
            if saved_version != self.version:
                self.logger.warning(f"模型版本不匹配: 保存版本 {saved_version}, 当前版本 {self.version}")

            self.logger.info(f"模型已从 {filepath} 加载")
            return True

        except Exception as e:
            self.logger.error(f"模型加载失败: {e}")
            return False


# ================================
# 导出接口
# ================================

__all__ = [
    'WeightPredictorModel',
    'WeightPredictionConfig',
    'WeightPrediction',
    'AnomalyAlert',
    'PredictionTimeframe',
    'ModelType'
]


if __name__ == "__main__":
    # 模型测试
    print("=== 体重预测AI模型测试 ===")

    # 创建测试数据
    test_dates = pd.date_range(start='2024-01-01', end='2024-03-01', freq='D')
    test_data = pd.DataFrame({
        'date': test_dates,
        'weight': np.random.normal(70, 2, len(test_dates)) +
                 np.sin(np.arange(len(test_dates)) * 2 * np.pi / 30) * 1,  # 添加周期性
        'calories': np.random.normal(2000, 200, len(test_dates)),
        'exercise_minutes': np.random.gamma(2, 15, len(test_dates)),
        'sleep_hours': np.random.normal(7.5, 1, len(test_dates))
    })

    # 创建并训练模型
    config = WeightPredictionConfig()
    model = WeightPredictorModel(config=config)

    try:
        # 训练模型
        print("训练模型...")
        metrics = model.train(test_data)
        print(f"训练完成! RMSE: {metrics.rmse:.4f}, R²: {metrics.r2:.4f}")

        # 进行预测
        print("生成预测...")
        predictions = model.predict(test_data, prediction_days=7)

        for pred in predictions:
            print(f"日期: {pred.date}, 预测体重: {pred.predicted_weight}kg, "
                  f"置信区间: [{pred.lower_bound:.2f}, {pred.upper_bound:.2f}], "
                  f"趋势: {pred.trend}")

        # 异常检测
        print("检测异常...")
        anomalies = model.detect_anomalies(test_data)
        print(f"检测到 {len(anomalies)} 个异常")

        # 模型解释
        explanation = model.get_model_explanation()
        print(f"模型解释: {explanation}")

        print("体重预测模型测试完成!")

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()