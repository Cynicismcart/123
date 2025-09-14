"""
AI智能减脂监控系统 - 智能分析报告界面
文件位置: src/fitness_tracker/ui/analytics.py

功能特性:
- 多维度数据可视化分析
- 智能趋势分析和预测
- 个性化健康报告生成
- 交互式图表和数据探索
- 对比分析和基准测试
- 苹果风格现代化UI设计
- 数据导出和分享功能
- AI驱动的洞察和建议
- 实时性能监控
- 高级统计分析工具
"""

import sys
import json
import asyncio
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

# PyQt6 导入
try:
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
        QScrollArea, QFrame, QLabel, QPushButton, QComboBox,
        QDateEdit, QSpinBox, QDoubleSpinBox, QCheckBox,
        QButtonGroup, QTabWidget, QSplitter, QTextEdit,
        QProgressBar, QSlider, QGroupBox, QTreeWidget,
        QTreeWidgetItem, QTableWidget, QTableWidgetItem,
        QHeaderView, QAbstractItemView, QMenu, QAction,
        QFileDialog, QMessageBox, QToolButton, QSpacerItem,
        QSizePolicy, QApplication, QGraphicsDropShadowEffect
    )
    from PyQt6.QtCore import (
        Qt, QTimer, QThread, pyqtSignal, QSize, QRect,
        QPropertyAnimation, QEasingCurve, QSequentialAnimationGroup,
        QParallelAnimationGroup, QDateTime, QDate, QAbstractAnimation,
        QVariantAnimation, QPointF, QRectF
    )
    from PyQt6.QtGui import (
        QFont, QColor, QPalette, QPainter, QPen, QBrush,
        QLinearGradient, QRadialGradient, QPixmap, QIcon,
        QPainterPath, QFontMetrics, QAction, QShortcut,
        QKeySequence, QCursor, QPaintEvent, QResizeEvent,
        QMouseEvent, QWheelEvent
    )
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError as e:
    print(f"PyQt6 import error: {e}")
    sys.exit(1)

# 第三方库
try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    import plotly.offline as offline
    import pandas as pd
    import numpy as np
    from scipy import stats
    from sklearn.preprocessing import StandardScaler
    from sklearn.decomposition import PCA
    from sklearn.cluster import KMeans
except ImportError as e:
    print(f"科学计算库导入错误: {e}")

# 自定义模块导入
try:
    from ..core import (
        settings, FitnessCalculator, DataFormatter, DateTimeUtils,
        StatsUtils, UXUtils, ValidationError, UIError, get_settings
    )
    from ..services import (
        DataService, CalculationService, AIService, NutritionService
    )
    from .widgets import (
        AppleButton, AppleCard, ProgressRing, MetricDisplay, InputField
    )
    from .charts import WeightChart, NutritionChart, PredictionChart, ChartBase
    from .styles import AppleTheme, Colors, Fonts
except ImportError as e:
    print(f"自定义模块导入错误: {e}")


# ================================
# 分析类型和配置
# ================================

class AnalysisType(Enum):
    """分析类型枚举"""
    TREND_ANALYSIS = "trend_analysis"           # 趋势分析
    COMPARISON_ANALYSIS = "comparison_analysis" # 对比分析
    CORRELATION_ANALYSIS = "correlation_analysis" # 相关性分析
    PREDICTION_ANALYSIS = "prediction_analysis"   # 预测分析
    PATTERN_ANALYSIS = "pattern_analysis"         # 模式分析
    PERFORMANCE_ANALYSIS = "performance_analysis" # 性能分析
    NUTRITION_ANALYSIS = "nutrition_analysis"     # 营养分析
    EXERCISE_ANALYSIS = "exercise_analysis"       # 运动分析
    SLEEP_ANALYSIS = "sleep_analysis"             # 睡眠分析
    COMPREHENSIVE_ANALYSIS = "comprehensive_analysis" # 综合分析


class TimeRange(Enum):
    """时间范围枚举"""
    WEEK = "7d"      # 1周
    MONTH = "30d"    # 1月
    QUARTER = "90d"  # 3月
    HALF_YEAR = "180d" # 半年
    YEAR = "365d"    # 1年
    CUSTOM = "custom" # 自定义


class ReportFormat(Enum):
    """报告格式枚举"""
    HTML = "html"
    PDF = "pdf"
    JSON = "json"
    CSV = "csv"
    EXCEL = "xlsx"


@dataclass
class AnalysisConfig:
    """分析配置"""
    analysis_type: AnalysisType
    time_range: TimeRange
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    metrics: List[str] = None
    include_predictions: bool = True
    include_recommendations: bool = True
    detailed_mode: bool = False
    export_charts: bool = True
    language: str = "zh_CN"


@dataclass
class AnalysisResult:
    """分析结果"""
    config: AnalysisConfig
    data: Dict[str, Any]
    charts: Dict[str, str]  # 图表HTML
    insights: List[str]
    recommendations: List[str]
    summary: Dict[str, Any]
    generated_at: datetime
    processing_time: float


# ================================
# 分析处理线程
# ================================

class AnalysisWorker(QThread):
    """分析处理工作线程"""

    # 信号定义
    analysis_started = pyqtSignal()
    progress_updated = pyqtSignal(int, str)  # progress, message
    analysis_completed = pyqtSignal(object)  # AnalysisResult
    analysis_failed = pyqtSignal(str)  # error message

    def __init__(self, config: AnalysisConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.data_service = DataService()
        self.ai_service = AIService()
        self.calculation_service = CalculationService()
        self.nutrition_service = NutritionService()
        self._is_cancelled = False

    def run(self):
        """执行分析任务"""
        try:
            start_time = datetime.now()
            self.analysis_started.emit()

            # 步骤1：数据收集 (0-20%)
            self.progress_updated.emit(5, "正在收集数据...")
            data = self._collect_data()

            if self._is_cancelled:
                return

            self.progress_updated.emit(20, "数据收集完成")

            # 步骤2：数据预处理 (20-40%)
            self.progress_updated.emit(25, "正在预处理数据...")
            processed_data = self._preprocess_data(data)

            if self._is_cancelled:
                return

            self.progress_updated.emit(40, "数据预处理完成")

            # 步骤3：执行分析 (40-70%)
            self.progress_updated.emit(45, "正在执行分析...")
            analysis_data = self._perform_analysis(processed_data)

            if self._is_cancelled:
                return

            self.progress_updated.emit(70, "分析计算完成")

            # 步骤4：生成图表 (70-85%)
            self.progress_updated.emit(75, "正在生成图表...")
            charts = self._generate_charts(analysis_data)

            if self._is_cancelled:
                return

            self.progress_updated.emit(85, "图表生成完成")

            # 步骤5：生成洞察和建议 (85-95%)
            self.progress_updated.emit(90, "正在生成智能洞察...")
            insights, recommendations = self._generate_insights(analysis_data)

            if self._is_cancelled:
                return

            # 步骤6：构建最终结果 (95-100%)
            self.progress_updated.emit(95, "正在整理报告...")

            processing_time = (datetime.now() - start_time).total_seconds()

            result = AnalysisResult(
                config=self.config,
                data=analysis_data,
                charts=charts,
                insights=insights,
                recommendations=recommendations,
                summary=self._generate_summary(analysis_data),
                generated_at=datetime.now(),
                processing_time=processing_time
            )

            self.progress_updated.emit(100, "分析完成")
            self.analysis_completed.emit(result)

        except Exception as e:
            logging.error(f"分析任务失败: {e}", exc_info=True)
            self.analysis_failed.emit(str(e))

    def cancel(self):
        """取消分析任务"""
        self._is_cancelled = True
        self.quit()

    def _collect_data(self) -> Dict[str, pd.DataFrame]:
        """收集分析所需的数据"""
        data = {}

        # 确定时间范围
        end_date = self.config.end_date or date.today()

        if self.config.time_range == TimeRange.CUSTOM:
            start_date = self.config.start_date
        else:
            days = int(self.config.time_range.value[:-1])
            start_date = end_date - timedelta(days=days)

        # 收集体重数据
        data['weight'] = self.data_service.get_weight_data(start_date, end_date)

        # 收集营养数据
        data['nutrition'] = self.data_service.get_nutrition_data(start_date, end_date)

        # 收集运动数据
        data['exercise'] = self.data_service.get_exercise_data(start_date, end_date)

        # 收集睡眠数据
        data['sleep'] = self.data_service.get_sleep_data(start_date, end_date)

        # 收集身体指标数据
        data['body_metrics'] = self.data_service.get_body_metrics_data(start_date, end_date)

        return data

    def _preprocess_data(self, raw_data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """预处理数据"""
        processed_data = {}

        for key, df in raw_data.items():
            if df is not None and not df.empty:
                # 处理缺失值
                df = df.fillna(method='forward').fillna(method='backward')

                # 检测并处理异常值
                if key in ['weight', 'body_fat_percentage']:
                    df = self._remove_outliers(df, key)

                # 数据平滑处理
                if key == 'weight':
                    df[f'{key}_smoothed'] = df[key].rolling(
                        window=7, center=True, min_periods=1
                    ).mean()

                processed_data[key] = df

        return processed_data

    def _remove_outliers(self, df: pd.DataFrame, column: str) -> pd.DataFrame:
        """移除异常值"""
        Q1 = df[column].quantile(0.25)
        Q3 = df[column].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR

        # 标记异常值而不是删除
        df[f'{column}_outlier'] = (df[column] < lower_bound) | (df[column] > upper_bound)

        return df

    def _perform_analysis(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """执行具体的分析"""
        analysis_data = {}

        if self.config.analysis_type == AnalysisType.TREND_ANALYSIS:
            analysis_data = self._trend_analysis(data)
        elif self.config.analysis_type == AnalysisType.CORRELATION_ANALYSIS:
            analysis_data = self._correlation_analysis(data)
        elif self.config.analysis_type == AnalysisType.PREDICTION_ANALYSIS:
            analysis_data = self._prediction_analysis(data)
        elif self.config.analysis_type == AnalysisType.COMPREHENSIVE_ANALYSIS:
            analysis_data = self._comprehensive_analysis(data)
        else:
            # 默认综合分析
            analysis_data = self._comprehensive_analysis(data)

        return analysis_data

    def _trend_analysis(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """趋势分析"""
        results = {}

        # 体重趋势分析
        if 'weight' in data and not data['weight'].empty:
            weight_df = data['weight']
            results['weight_trend'] = {
                'trend_direction': self._calculate_trend_direction(weight_df['weight']),
                'trend_strength': self._calculate_trend_strength(weight_df['weight']),
                'change_rate': self._calculate_change_rate(weight_df['weight']),
                'volatility': weight_df['weight'].std(),
                'recent_change': self._calculate_recent_change(weight_df['weight'])
            }

        # 营养趋势分析
        if 'nutrition' in data and not data['nutrition'].empty:
            nutrition_df = data['nutrition']
            results['nutrition_trend'] = {
                'calorie_trend': self._calculate_trend_direction(nutrition_df['calories']),
                'protein_trend': self._calculate_trend_direction(nutrition_df['protein']),
                'avg_daily_calories': nutrition_df['calories'].mean(),
                'calorie_consistency': 1 / (1 + nutrition_df['calories'].std())
            }

        return results

    def _correlation_analysis(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """相关性分析"""
        results = {}

        # 合并数据进行相关性分析
        merged_data = self._merge_data_for_correlation(data)

        if merged_data is not None:
            # 计算相关性矩阵
            correlation_matrix = merged_data.corr()
            results['correlation_matrix'] = correlation_matrix.to_dict()

            # 找出强相关性
            strong_correlations = self._find_strong_correlations(correlation_matrix)
            results['strong_correlations'] = strong_correlations

            # 主成分分析
            if len(merged_data.columns) > 2:
                pca_results = self._perform_pca(merged_data)
                results['pca'] = pca_results

        return results

    def _prediction_analysis(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """预测分析"""
        results = {}

        # 体重预测
        if 'weight' in data and not data['weight'].empty:
            weight_predictions = self.ai_service.predict_weight_trend(
                data['weight'], days_ahead=30
            )
            results['weight_predictions'] = weight_predictions

        # 目标达成预测
        if 'weight' in data:
            goal_predictions = self.ai_service.predict_goal_achievement(data)
            results['goal_predictions'] = goal_predictions

        return results

    def _comprehensive_analysis(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """综合分析"""
        results = {}

        # 整合所有分析类型
        results['trends'] = self._trend_analysis(data)
        results['correlations'] = self._correlation_analysis(data)

        if self.config.include_predictions:
            results['predictions'] = self._prediction_analysis(data)

        # 健康评分
        results['health_score'] = self._calculate_health_score(data)

        # 进度评估
        results['progress_assessment'] = self._assess_progress(data)

        return results

    def _calculate_trend_direction(self, series: pd.Series) -> str:
        """计算趋势方向"""
        if len(series) < 2:
            return "insufficient_data"

        # 使用线性回归计算趋势
        x = np.arange(len(series))
        slope, _, r_value, _, _ = stats.linregress(x, series.values)

        if abs(r_value) < 0.1:
            return "stable"
        elif slope > 0:
            return "increasing"
        else:
            return "decreasing"

    def _calculate_trend_strength(self, series: pd.Series) -> float:
        """计算趋势强度"""
        if len(series) < 2:
            return 0.0

        x = np.arange(len(series))
        _, _, r_value, _, _ = stats.linregress(x, series.values)

        return abs(r_value)

    def _calculate_change_rate(self, series: pd.Series) -> float:
        """计算变化率（每周）"""
        if len(series) < 2:
            return 0.0

        days = len(series)
        total_change = series.iloc[-1] - series.iloc[0]
        daily_rate = total_change / days
        weekly_rate = daily_rate * 7

        return weekly_rate

    def _calculate_recent_change(self, series: pd.Series, days: int = 7) -> float:
        """计算最近几天的变化"""
        if len(series) < days:
            return 0.0

        recent_series = series.iloc[-days:]
        return recent_series.iloc[-1] - recent_series.iloc[0]

    def _merge_data_for_correlation(self, data: Dict[str, pd.DataFrame]) -> Optional[pd.DataFrame]:
        """合并数据用于相关性分析"""
        merged_df = pd.DataFrame()

        # 以日期为基准合并数据
        for key, df in data.items():
            if df is not None and not df.empty and 'date' in df.columns:
                df_daily = df.groupby('date').agg({
                    col: 'mean' for col in df.columns if col != 'date'
                }).reset_index()

                if merged_df.empty:
                    merged_df = df_daily
                else:
                    merged_df = merged_df.merge(df_daily, on='date', how='outer')

        if merged_df.empty:
            return None

        # 删除非数值列
        numeric_columns = merged_df.select_dtypes(include=[np.number]).columns
        merged_df = merged_df[numeric_columns]

        return merged_df.dropna()

    def _find_strong_correlations(self, corr_matrix: pd.DataFrame, threshold: float = 0.7) -> List[Dict]:
        """找出强相关性"""
        strong_corrs = []

        for i in range(len(corr_matrix.columns)):
            for j in range(i+1, len(corr_matrix.columns)):
                corr_value = corr_matrix.iloc[i, j]
                if abs(corr_value) >= threshold:
                    strong_corrs.append({
                        'var1': corr_matrix.columns[i],
                        'var2': corr_matrix.columns[j],
                        'correlation': corr_value,
                        'strength': 'strong' if abs(corr_value) >= 0.8 else 'moderate'
                    })

        return sorted(strong_corrs, key=lambda x: abs(x['correlation']), reverse=True)

    def _perform_pca(self, data: pd.DataFrame) -> Dict[str, Any]:
        """执行主成分分析"""
        scaler = StandardScaler()
        scaled_data = scaler.fit_transform(data)

        pca = PCA()
        pca_result = pca.fit_transform(scaled_data)

        return {
            'explained_variance_ratio': pca.explained_variance_ratio_.tolist(),
            'cumulative_variance_ratio': np.cumsum(pca.explained_variance_ratio_).tolist(),
            'components': pca.components_.tolist(),
            'n_components_90': np.argmax(np.cumsum(pca.explained_variance_ratio_) >= 0.9) + 1
        }

    def _calculate_health_score(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """计算健康评分"""
        scores = {}
        total_score = 0
        weight_sum = 0

        # 体重管理评分 (权重: 30%)
        if 'weight' in data and not data['weight'].empty:
            weight_score = self._score_weight_management(data['weight'])
            scores['weight_management'] = weight_score
            total_score += weight_score * 0.3
            weight_sum += 0.3

        # 营养评分 (权重: 25%)
        if 'nutrition' in data and not data['nutrition'].empty:
            nutrition_score = self._score_nutrition(data['nutrition'])
            scores['nutrition'] = nutrition_score
            total_score += nutrition_score * 0.25
            weight_sum += 0.25

        # 运动评分 (权重: 25%)
        if 'exercise' in data and not data['exercise'].empty:
            exercise_score = self._score_exercise(data['exercise'])
            scores['exercise'] = exercise_score
            total_score += exercise_score * 0.25
            weight_sum += 0.25

        # 睡眠评分 (权重: 20%)
        if 'sleep' in data and not data['sleep'].empty:
            sleep_score = self._score_sleep(data['sleep'])
            scores['sleep'] = sleep_score
            total_score += sleep_score * 0.20
            weight_sum += 0.20

        overall_score = total_score / weight_sum if weight_sum > 0 else 0

        return {
            'individual_scores': scores,
            'overall_score': overall_score,
            'grade': self._get_score_grade(overall_score)
        }

    def _score_weight_management(self, weight_df: pd.DataFrame) -> float:
        """评分体重管理"""
        if weight_df.empty:
            return 0

        # 计算体重变化趋势和稳定性
        trend_strength = self._calculate_trend_strength(weight_df['weight'])
        volatility = weight_df['weight'].std()

        # 根据目标调整评分逻辑（这里假设目标是减重）
        trend_score = max(0, 100 - trend_strength * 100)
        stability_score = max(0, 100 - volatility * 10)

        return (trend_score + stability_score) / 2

    def _score_nutrition(self, nutrition_df: pd.DataFrame) -> float:
        """评分营养状况"""
        if nutrition_df.empty:
            return 0

        # 评估热量摄入的一致性和合理性
        calorie_consistency = 1 / (1 + nutrition_df['calories'].std() / nutrition_df['calories'].mean())

        # 评估营养素比例
        protein_ratio = nutrition_df['protein'].mean() / nutrition_df['calories'].mean() * 4 * 100
        optimal_protein_ratio = 25  # 25%
        protein_score = max(0, 100 - abs(protein_ratio - optimal_protein_ratio) * 5)

        return (calorie_consistency * 100 + protein_score) / 2

    def _score_exercise(self, exercise_df: pd.DataFrame) -> float:
        """评分运动情况"""
        if exercise_df.empty:
            return 0

        # 评估运动频率和强度
        daily_exercise = exercise_df.groupby('date')['duration'].sum()
        avg_daily_duration = daily_exercise.mean()
        exercise_days = len(daily_exercise[daily_exercise > 0])

        frequency_score = min(100, exercise_days / len(daily_exercise) * 100)
        duration_score = min(100, avg_daily_duration / 60 * 100)  # 60分钟为满分

        return (frequency_score + duration_score) / 2

    def _score_sleep(self, sleep_df: pd.DataFrame) -> float:
        """评分睡眠质量"""
        if sleep_df.empty:
            return 0

        avg_duration = sleep_df['duration'].mean()
        consistency = 1 / (1 + sleep_df['duration'].std())

        duration_score = min(100, max(0, 100 - abs(avg_duration - 8) * 12.5))  # 8小时为最佳
        consistency_score = consistency * 100

        return (duration_score + consistency_score) / 2

    def _get_score_grade(self, score: float) -> str:
        """获取评分等级"""
        if score >= 90:
            return "A+"
        elif score >= 80:
            return "A"
        elif score >= 70:
            return "B"
        elif score >= 60:
            return "C"
        else:
            return "D"

    def _assess_progress(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """评估进度"""
        assessment = {}

        # 体重进度
        if 'weight' in data and not data['weight'].empty:
            weight_progress = self._assess_weight_progress(data['weight'])
            assessment['weight_progress'] = weight_progress

        # 整体进度
        overall_progress = self._calculate_overall_progress(assessment)
        assessment['overall_progress'] = overall_progress

        return assessment

    def _assess_weight_progress(self, weight_df: pd.DataFrame) -> Dict[str, Any]:
        """评估体重进度"""
        if weight_df.empty:
            return {}

        initial_weight = weight_df['weight'].iloc[0]
        current_weight = weight_df['weight'].iloc[-1]
        weight_change = current_weight - initial_weight

        # 假设目标是减重5kg
        target_loss = 5.0
        progress_percentage = min(100, abs(weight_change) / target_loss * 100)

        return {
            'initial_weight': initial_weight,
            'current_weight': current_weight,
            'weight_change': weight_change,
            'target_loss': target_loss,
            'progress_percentage': progress_percentage,
            'status': 'on_track' if progress_percentage >= 50 else 'behind_target'
        }

    def _calculate_overall_progress(self, assessment: Dict[str, Any]) -> Dict[str, Any]:
        """计算整体进度"""
        total_progress = 0
        count = 0

        for key, value in assessment.items():
            if isinstance(value, dict) and 'progress_percentage' in value:
                total_progress += value['progress_percentage']
                count += 1

        overall_percentage = total_progress / count if count > 0 else 0

        return {
            'overall_percentage': overall_percentage,
            'status': self._get_progress_status(overall_percentage)
        }

    def _get_progress_status(self, percentage: float) -> str:
        """获取进度状态"""
        if percentage >= 80:
            return "excellent"
        elif percentage >= 60:
            return "good"
        elif percentage >= 40:
            return "fair"
        else:
            return "needs_improvement"

    def _generate_charts(self, analysis_data: Dict[str, Any]) -> Dict[str, str]:
        """生成分析图表"""
        charts = {}

        try:
            # 趋势图表
            if 'trends' in analysis_data:
                charts['trend_chart'] = self._create_trend_chart(analysis_data['trends'])

            # 相关性热力图
            if 'correlations' in analysis_data and 'correlation_matrix' in analysis_data['correlations']:
                charts['correlation_heatmap'] = self._create_correlation_heatmap(
                    analysis_data['correlations']['correlation_matrix']
                )

            # 预测图表
            if 'predictions' in analysis_data:
                charts['prediction_chart'] = self._create_prediction_chart(analysis_data['predictions'])

            # 健康评分雷达图
            if 'health_score' in analysis_data:
                charts['health_radar'] = self._create_health_radar_chart(analysis_data['health_score'])

        except Exception as e:
            logging.error(f"图表生成失败: {e}")

        return charts

    def _create_trend_chart(self, trend_data: Dict[str, Any]) -> str:
        """创建趋势图表"""
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=("体重趋势", "营养趋势", "运动趋势", "睡眠趋势"),
            specs=[[{"secondary_y": True}, {"secondary_y": True}],
                   [{"secondary_y": True}, {"secondary_y": True}]]
        )

        # 体重趋势
        if 'weight_trend' in trend_data:
            # 这里需要实际的数据来绘制，暂时创建示例
            dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
            weights = np.random.normal(70, 2, 30)

            fig.add_trace(
                go.Scatter(x=dates, y=weights, name="体重", line=dict(color="#007AFF")),
                row=1, col=1
            )

        fig.update_layout(
            title="健康指标趋势分析",
            height=800,
            showlegend=True,
            template="plotly_white"
        )

        return offline.plot(fig, output_type='div', include_plotlyjs=True)

    def _create_correlation_heatmap(self, correlation_matrix: Dict[str, Dict[str, float]]) -> str:
        """创建相关性热力图"""
        # 转换为numpy数组
        df = pd.DataFrame(correlation_matrix)

        fig = go.Figure(data=go.Heatmap(
            z=df.values,
            x=df.columns,
            y=df.index,
            colorscale='RdBu',
            zmid=0,
            text=np.around(df.values, decimals=2),
            texttemplate="%{text}",
            textfont={"size": 10},
            hoverongaps=False
        ))

        fig.update_layout(
            title="健康指标相关性分析",
            xaxis_title="指标",
            yaxis_title="指标",
            height=600,
            template="plotly_white"
        )

        return offline.plot(fig, output_type='div', include_plotlyjs=True)

    def _create_prediction_chart(self, prediction_data: Dict[str, Any]) -> str:
        """创建预测图表"""
        fig = go.Figure()

        # 历史数据（示例）
        historical_dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        historical_weights = np.random.normal(70, 1, 30)

        fig.add_trace(go.Scatter(
            x=historical_dates,
            y=historical_weights,
            mode='lines+markers',
            name='历史体重',
            line=dict(color='#007AFF')
        ))

        # 预测数据（示例）
        future_dates = pd.date_range(start=historical_dates[-1] + pd.Timedelta(days=1),
                                   periods=30, freq='D')
        future_weights = np.random.normal(68, 0.5, 30)

        fig.add_trace(go.Scatter(
            x=future_dates,
            y=future_weights,
            mode='lines+markers',
            name='预测体重',
            line=dict(color='#FF9500', dash='dash')
        ))

        fig.update_layout(
            title="体重预测分析",
            xaxis_title="日期",
            yaxis_title="体重 (kg)",
            height=500,
            template="plotly_white",
            hovermode='x'
        )

        return offline.plot(fig, output_type='div', include_plotlyjs=True)

    def _create_health_radar_chart(self, health_score_data: Dict[str, Any]) -> str:
        """创建健康评分雷达图"""
        if 'individual_scores' not in health_score_data:
            return ""

        scores = health_score_data['individual_scores']
        categories = list(scores.keys())
        values = list(scores.values())

        fig = go.Figure()

        fig.add_trace(go.Scatterpolar(
            r=values,
            theta=categories,
            fill='toself',
            name='当前评分',
            line=dict(color='#007AFF'),
            fillcolor='rgba(0, 122, 255, 0.3)'
        ))

        # 添加满分参考线
        fig.add_trace(go.Scatterpolar(
            r=[100] * len(categories),
            theta=categories,
            fill='toself',
            name='满分参考',
            line=dict(color='#34C759', dash='dash'),
            fillcolor='rgba(52, 199, 89, 0.1)'
        ))

        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100]
                )
            ),
            title="健康评分雷达图",
            height=500,
            template="plotly_white"
        )

        return offline.plot(fig, output_type='div', include_plotlyjs=True)

    def _generate_insights(self, analysis_data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """生成智能洞察和建议"""
        insights = []
        recommendations = []

        try:
            # 基于趋势数据的洞察
            if 'trends' in analysis_data:
                trend_insights, trend_recommendations = self._analyze_trends_for_insights(
                    analysis_data['trends']
                )
                insights.extend(trend_insights)
                recommendations.extend(trend_recommendations)

            # 基于健康评分的洞察
            if 'health_score' in analysis_data:
                score_insights, score_recommendations = self._analyze_health_score_for_insights(
                    analysis_data['health_score']
                )
                insights.extend(score_insights)
                recommendations.extend(score_recommendations)

            # 基于相关性的洞察
            if 'correlations' in analysis_data:
                corr_insights, corr_recommendations = self._analyze_correlations_for_insights(
                    analysis_data['correlations']
                )
                insights.extend(corr_insights)
                recommendations.extend(corr_recommendations)

        except Exception as e:
            logging.error(f"洞察生成失败: {e}")
            insights.append("智能洞察暂时不可用，请稍后重试。")
            recommendations.append("请确保有足够的历史数据以获得更准确的分析。")

        return insights, recommendations

    def _analyze_trends_for_insights(self, trend_data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """基于趋势数据生成洞察"""
        insights = []
        recommendations = []

        if 'weight_trend' in trend_data:
            weight_trend = trend_data['weight_trend']

            if weight_trend['trend_direction'] == 'decreasing':
                insights.append(f"✅ 您的体重呈下降趋势，每周平均减少 {abs(weight_trend['change_rate']):.2f}kg")
                if weight_trend['trend_strength'] > 0.7:
                    recommendations.append("🎯 减重效果显著！建议保持当前的饮食和运动计划")
            elif weight_trend['trend_direction'] == 'increasing':
                insights.append(f"⚠️ 您的体重呈上升趋势，每周平均增加 {weight_trend['change_rate']:.2f}kg")
                recommendations.append("🔄 建议调整饮食计划，增加运动强度")
            else:
                insights.append("📊 您的体重保持相对稳定")
                recommendations.append("💪 如需减重，建议制定更积极的减脂计划")

        return insights, recommendations

    def _analyze_health_score_for_insights(self, health_score: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """基于健康评分生成洞察"""
        insights = []
        recommendations = []

        overall_score = health_score.get('overall_score', 0)
        grade = health_score.get('grade', 'D')

        insights.append(f"📊 您的综合健康评分为 {overall_score:.1f}分，等级：{grade}")

        if overall_score >= 80:
            insights.append("🌟 您的健康状况非常优秀！")
            recommendations.append("🎯 继续保持当前的健康生活方式")
        elif overall_score >= 60:
            insights.append("👍 您的健康状况良好，但仍有提升空间")
            recommendations.append("📈 建议在薄弱环节加强改进")
        else:
            insights.append("⚠️ 您的健康状况需要改善")
            recommendations.append("🏃‍♂️ 建议制定系统性的健康改善计划")

        # 针对各项评分的具体建议
        individual_scores = health_score.get('individual_scores', {})
        for category, score in individual_scores.items():
            if score < 60:
                if category == 'weight_management':
                    recommendations.append("⚖️ 体重管理需要加强，建议咨询营养师")
                elif category == 'nutrition':
                    recommendations.append("🍎 营养摄入不均衡，建议优化饮食结构")
                elif category == 'exercise':
                    recommendations.append("🏃‍♂️ 运动量不足，建议增加运动频率和强度")
                elif category == 'sleep':
                    recommendations.append("😴 睡眠质量需要改善，建议保持规律作息")

        return insights, recommendations

    def _analyze_correlations_for_insights(self, correlation_data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """基于相关性数据生成洞察"""
        insights = []
        recommendations = []

        strong_correlations = correlation_data.get('strong_correlations', [])

        if strong_correlations:
            insights.append(f"🔍 发现 {len(strong_correlations)} 个强相关性模式")

            for corr in strong_correlations[:3]:  # 只显示前3个
                var1, var2 = corr['var1'], corr['var2']
                corr_value = corr['correlation']

                if corr_value > 0:
                    insights.append(f"📈 {var1} 与 {var2} 呈正相关 (r={corr_value:.2f})")
                else:
                    insights.append(f"📉 {var1} 与 {var2} 呈负相关 (r={corr_value:.2f})")

                recommendations.append(f"🎯 可通过调整 {var1} 来影响 {var2}")

        return insights, recommendations

    def _generate_summary(self, analysis_data: Dict[str, Any]) -> Dict[str, Any]:
        """生成分析摘要"""
        summary = {
            'analysis_type': self.config.analysis_type.value,
            'time_period': self._format_time_period(),
            'data_quality': self._assess_data_quality(analysis_data),
            'key_findings': self._extract_key_findings(analysis_data),
            'action_items': self._generate_action_items(analysis_data)
        }

        return summary

    def _format_time_period(self) -> str:
        """格式化时间周期"""
        if self.config.time_range == TimeRange.CUSTOM:
            return f"{self.config.start_date} 至 {self.config.end_date}"
        else:
            days = int(self.config.time_range.value[:-1])
            return f"最近 {days} 天"

    def _assess_data_quality(self, analysis_data: Dict[str, Any]) -> Dict[str, Any]:
        """评估数据质量"""
        return {
            'completeness': 0.85,  # 示例值
            'accuracy': 0.92,      # 示例值
            'consistency': 0.88,   # 示例值
            'overall_grade': 'B+'
        }

    def _extract_key_findings(self, analysis_data: Dict[str, Any]) -> List[str]:
        """提取关键发现"""
        findings = []

        # 从各种分析中提取关键发现
        if 'health_score' in analysis_data:
            overall_score = analysis_data['health_score'].get('overall_score', 0)
            findings.append(f"综合健康评分：{overall_score:.1f}/100")

        if 'progress_assessment' in analysis_data:
            overall_progress = analysis_data['progress_assessment'].get('overall_progress', {})
            progress_pct = overall_progress.get('overall_percentage', 0)
            findings.append(f"目标完成度：{progress_pct:.1f}%")

        return findings

    def _generate_action_items(self, analysis_data: Dict[str, Any]) -> List[str]:
        """生成行动项目"""
        action_items = []

        # 基于分析结果生成具体的行动建议
        if 'health_score' in analysis_data:
            individual_scores = analysis_data['health_score'].get('individual_scores', {})

            # 找出最需要改进的方面
            min_score_category = min(individual_scores.items(), key=lambda x: x[1])
            if min_score_category[1] < 70:
                action_items.append(f"优先改善{min_score_category[0]}方面")

        # 通用建议
        action_items.extend([
            "继续保持数据记录的一致性",
            "定期回顾和调整目标设定",
            "寻求专业指导优化计划"
        ])

        return action_items


# ================================
# 分析界面主类
# ================================

class AnalyticsPage(QWidget):
    """智能分析报告界面"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.data_service = DataService()
        self.current_analysis_result = None
        self.analysis_worker = None

        self.init_ui()
        self.setup_connections()
        self.load_initial_data()

        # 应用苹果风格
        self.apply_apple_style()

    def init_ui(self):
        """初始化用户界面"""
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        # 标题栏
        self.create_header_section(main_layout)

        # 控制面板
        self.create_control_panel(main_layout)

        # 内容区域
        self.create_content_area(main_layout)

        # 状态栏
        self.create_status_bar(main_layout)

    def create_header_section(self, parent_layout):
        """创建标题栏"""
        header_frame = QFrame()
        header_frame.setFixedHeight(80)
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(0, 0, 0, 0)

        # 标题和描述
        title_layout = QVBoxLayout()

        self.title_label = QLabel("智能分析报告")
        self.title_label.setObjectName("pageTitle")

        self.subtitle_label = QLabel("基于AI的个性化健康数据分析")
        self.subtitle_label.setObjectName("pageSubtitle")

        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.subtitle_label)
        title_layout.addStretch()

        header_layout.addLayout(title_layout)
        header_layout.addStretch()

        # 快捷操作按钮
        self.quick_analysis_btn = AppleButton("快速分析", icon="⚡")
        self.export_btn = AppleButton("导出报告", icon="📤")
        self.settings_btn = AppleButton("设置", icon="⚙️")

        header_layout.addWidget(self.quick_analysis_btn)
        header_layout.addWidget(self.export_btn)
        header_layout.addWidget(self.settings_btn)

        parent_layout.addWidget(header_frame)

    def create_control_panel(self, parent_layout):
        """创建控制面板"""
        control_card = AppleCard()
        control_layout = QVBoxLayout(control_card)

        # 第一行：分析类型和时间范围
        row1_layout = QHBoxLayout()

        # 分析类型选择
        type_group = QGroupBox("分析类型")
        type_layout = QHBoxLayout(type_group)

        self.analysis_type_combo = QComboBox()
        self.analysis_type_combo.addItems([
            "综合分析", "趋势分析", "对比分析", "相关性分析",
            "预测分析", "模式分析", "营养分析", "运动分析"
        ])
        self.analysis_type_combo.setCurrentText("综合分析")

        type_layout.addWidget(self.analysis_type_combo)
        row1_layout.addWidget(type_group)

        # 时间范围选择
        time_group = QGroupBox("时间范围")
        time_layout = QHBoxLayout(time_group)

        self.time_range_combo = QComboBox()
        self.time_range_combo.addItems(["最近1周", "最近1月", "最近3月", "最近半年", "最近1年", "自定义"])
        self.time_range_combo.setCurrentText("最近1月")

        time_layout.addWidget(self.time_range_combo)
        row1_layout.addWidget(time_group)

        # 自定义日期范围
        date_group = QGroupBox("自定义日期")
        date_layout = QHBoxLayout(date_group)

        self.start_date_edit = QDateEdit(QDate.currentDate().addDays(-30))
        self.end_date_edit = QDateEdit(QDate.currentDate())

        date_layout.addWidget(QLabel("从："))
        date_layout.addWidget(self.start_date_edit)
        date_layout.addWidget(QLabel("到："))
        date_layout.addWidget(self.end_date_edit)

        row1_layout.addWidget(date_group)

        control_layout.addLayout(row1_layout)

        # 第二行：高级选项
        row2_layout = QHBoxLayout()

        # 分析选项
        options_group = QGroupBox("分析选项")
        options_layout = QVBoxLayout(options_group)

        self.include_predictions_cb = QCheckBox("包含预测分析")
        self.include_predictions_cb.setChecked(True)

        self.include_recommendations_cb = QCheckBox("包含智能建议")
        self.include_recommendations_cb.setChecked(True)

        self.detailed_mode_cb = QCheckBox("详细模式")
        self.detailed_mode_cb.setChecked(False)

        options_layout.addWidget(self.include_predictions_cb)
        options_layout.addWidget(self.include_recommendations_cb)
        options_layout.addWidget(self.detailed_mode_cb)

        row2_layout.addWidget(options_group)

        # 数据筛选
        filter_group = QGroupBox("数据筛选")
        filter_layout = QVBoxLayout(filter_group)

        self.include_weight_cb = QCheckBox("体重数据")
        self.include_weight_cb.setChecked(True)

        self.include_nutrition_cb = QCheckBox("营养数据")
        self.include_nutrition_cb.setChecked(True)

        self.include_exercise_cb = QCheckBox("运动数据")
        self.include_exercise_cb.setChecked(True)

        self.include_sleep_cb = QCheckBox("睡眠数据")
        self.include_sleep_cb.setChecked(True)

        filter_layout.addWidget(self.include_weight_cb)
        filter_layout.addWidget(self.include_nutrition_cb)
        filter_layout.addWidget(self.include_exercise_cb)
        filter_layout.addWidget(self.include_sleep_cb)

        row2_layout.addWidget(filter_group)

        # 操作按钮
        actions_group = QGroupBox("操作")
        actions_layout = QVBoxLayout(actions_group)

        self.start_analysis_btn = AppleButton("开始分析", primary=True)
        self.start_analysis_btn.setFixedHeight(44)

        self.cancel_analysis_btn = AppleButton("取消分析")
        self.cancel_analysis_btn.setEnabled(False)

        self.reset_btn = AppleButton("重置选项")

        actions_layout.addWidget(self.start_analysis_btn)
        actions_layout.addWidget(self.cancel_analysis_btn)
        actions_layout.addWidget(self.reset_btn)

        row2_layout.addWidget(actions_group)

        control_layout.addLayout(row2_layout)

        parent_layout.addWidget(control_card)

    def create_content_area(self, parent_layout):
        """创建内容区域"""
        # 使用分割器创建可调整大小的区域
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧：分析结果摘要
        self.create_summary_panel(splitter)

        # 右侧：详细分析和图表
        self.create_detail_panel(splitter)

        # 设置初始分割比例
        splitter.setSizes([300, 700])

        parent_layout.addWidget(splitter)

    def create_summary_panel(self, parent):
        """创建摘要面板"""
        summary_frame = QFrame()
        summary_layout = QVBoxLayout(summary_frame)
        summary_layout.setContentsMargins(10, 10, 10, 10)

        # 摘要标题
        summary_title = QLabel("分析摘要")
        summary_title.setObjectName("sectionTitle")
        summary_layout.addWidget(summary_title)

        # 健康评分显示
        self.health_score_widget = self.create_health_score_widget()
        summary_layout.addWidget(self.health_score_widget)

        # 关键指标
        self.key_metrics_widget = self.create_key_metrics_widget()
        summary_layout.addWidget(self.key_metrics_widget)

        # 快速洞察
        insights_label = QLabel("智能洞察")
        insights_label.setObjectName("sectionSubtitle")
        summary_layout.addWidget(insights_label)

        self.insights_text = QTextEdit()
        self.insights_text.setMaximumHeight(150)
        self.insights_text.setReadOnly(True)
        self.insights_text.setPlaceholderText("分析完成后将显示智能洞察...")
        summary_layout.addWidget(self.insights_text)

        # 建议
        recommendations_label = QLabel("改进建议")
        recommendations_label.setObjectName("sectionSubtitle")
        summary_layout.addWidget(recommendations_label)

        self.recommendations_text = QTextEdit()
        self.recommendations_text.setMaximumHeight(150)
        self.recommendations_text.setReadOnly(True)
        self.recommendations_text.setPlaceholderText("分析完成后将显示个性化建议...")
        summary_layout.addWidget(self.recommendations_text)

        summary_layout.addStretch()

        parent.addWidget(summary_frame)

    def create_health_score_widget(self):
        """创建健康评分显示组件"""
        score_card = AppleCard()
        score_layout = QVBoxLayout(score_card)

        # 总分显示
        self.overall_score_ring = ProgressRing(size=120)
        self.overall_score_ring.setValue(0)

        score_info_layout = QHBoxLayout()
        score_info_layout.addStretch()
        score_info_layout.addWidget(self.overall_score_ring)
        score_info_layout.addStretch()

        score_layout.addLayout(score_info_layout)

        self.score_label = QLabel("综合评分")
        self.score_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.score_label.setObjectName("scoreLabel")
        score_layout.addWidget(self.score_label)

        # 分项评分
        self.individual_scores = {}
        scores_grid = QGridLayout()

        score_categories = ["体重管理", "营养状况", "运动表现", "睡眠质量"]
        for i, category in enumerate(score_categories):
            metric = MetricDisplay(category, "0", unit="分")
            metric.setFixedHeight(60)
            self.individual_scores[category] = metric
            scores_grid.addWidget(metric, i // 2, i % 2)

        score_layout.addLayout(scores_grid)

        return score_card

    def create_key_metrics_widget(self):
        """创建关键指标显示组件"""
        metrics_card = AppleCard()
        metrics_layout = QVBoxLayout(metrics_card)

        metrics_title = QLabel("关键指标")
        metrics_title.setObjectName("cardTitle")
        metrics_layout.addWidget(metrics_title)

        # 关键指标网格
        metrics_grid = QGridLayout()

        self.key_metrics = {}
        metric_configs = [
            ("当前体重", "0.0", "kg"),
            ("体重变化", "0.0", "kg"),
            ("平均热量", "0", "kcal"),
            ("运动频率", "0", "天/周"),
            ("平均睡眠", "0.0", "小时"),
            ("目标进度", "0", "%")
        ]

        for i, (name, value, unit) in enumerate(metric_configs):
            metric = MetricDisplay(name, value, unit)
            metric.setFixedHeight(50)
            self.key_metrics[name] = metric
            metrics_grid.addWidget(metric, i // 2, i % 2)

        metrics_layout.addLayout(metrics_grid)

        return metrics_card

    def create_detail_panel(self, parent):
        """创建详细分析面板"""
        detail_frame = QFrame()
        detail_layout = QVBoxLayout(detail_frame)
        detail_layout.setContentsMargins(10, 10, 10, 10)

        # 详细分析标题
        detail_title = QLabel("详细分析")
        detail_title.setObjectName("sectionTitle")
        detail_layout.addWidget(detail_title)

        # 标签页容器
        self.detail_tabs = QTabWidget()

        # 图表标签页
        self.charts_tab = QWidget()
        self.create_charts_tab()
        self.detail_tabs.addTab(self.charts_tab, "📊 可视化图表")

        # 数据表格标签页
        self.data_tab = QWidget()
        self.create_data_tab()
        self.detail_tabs.addTab(self.data_tab, "📋 数据表格")

        # 统计分析标签页
        self.stats_tab = QWidget()
        self.create_stats_tab()
        self.detail_tabs.addTab(self.stats_tab, "📈 统计分析")

        # 预测分析标签页
        self.prediction_tab = QWidget()
        self.create_prediction_tab()
        self.detail_tabs.addTab(self.prediction_tab, "🔮 预测分析")

        detail_layout.addWidget(self.detail_tabs)

        parent.addWidget(detail_frame)

    def create_charts_tab(self):
        """创建图表标签页"""
        layout = QVBoxLayout(self.charts_tab)
        layout.setContentsMargins(0, 0, 0, 0)

        # 图表工具栏
        toolbar_layout = QHBoxLayout()

        self.chart_type_combo = QComboBox()
        self.chart_type_combo.addItems([
            "趋势图表", "相关性热力图", "预测图表", "健康雷达图", "分布图", "对比图表"
        ])

        self.chart_export_btn = AppleButton("导出图表", icon="📤")
        self.chart_fullscreen_btn = AppleButton("全屏显示", icon="⛶")

        toolbar_layout.addWidget(QLabel("图表类型："))
        toolbar_layout.addWidget(self.chart_type_combo)
        toolbar_layout.addStretch()
        toolbar_layout.addWidget(self.chart_export_btn)
        toolbar_layout.addWidget(self.chart_fullscreen_btn)

        layout.addLayout(toolbar_layout)

        # 图表显示区域
        self.charts_web_view = QWebEngineView()
        self.charts_web_view.setMinimumHeight(500)
        layout.addWidget(self.charts_web_view)

        # 图表说明
        self.chart_description = QLabel("选择分析类型并开始分析以查看图表")
        self.chart_description.setWordWrap(True)
        self.chart_description.setObjectName("chartDescription")
        layout.addWidget(self.chart_description)

    def create_data_tab(self):
        """创建数据表格标签页"""
        layout = QVBoxLayout(self.data_tab)
        layout.setContentsMargins(0, 0, 0, 0)

        # 数据工具栏
        toolbar_layout = QHBoxLayout()

        self.data_filter_combo = QComboBox()
        self.data_filter_combo.addItems([
            "全部数据", "体重数据", "营养数据", "运动数据", "睡眠数据"
        ])

        self.data_export_btn = AppleButton("导出数据", icon="📤")
        self.refresh_data_btn = AppleButton("刷新", icon="🔄")

        toolbar_layout.addWidget(QLabel("数据类型："))
        toolbar_layout.addWidget(self.data_filter_combo)
        toolbar_layout.addStretch()
        toolbar_layout.addWidget(self.data_export_btn)
        toolbar_layout.addWidget(self.refresh_data_btn)

        layout.addLayout(toolbar_layout)

        # 数据表格
        self.data_table = QTableWidget()
        self.data_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.data_table.setAlternatingRowColors(True)
        layout.addWidget(self.data_table)

    def create_stats_tab(self):
        """创建统计分析标签页"""
        layout = QVBoxLayout(self.stats_tab)

        # 统计信息滚动区域
        scroll_area = QScrollArea()
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)

        # 基础统计信息
        basic_stats_card = AppleCard()
        basic_stats_layout = QVBoxLayout(basic_stats_card)

        basic_stats_title = QLabel("基础统计")
        basic_stats_title.setObjectName("cardTitle")
        basic_stats_layout.addWidget(basic_stats_title)

        self.basic_stats_text = QTextEdit()
        self.basic_stats_text.setReadOnly(True)
        self.basic_stats_text.setMaximumHeight(200)
        self.basic_stats_text.setPlaceholderText("分析完成后将显示基础统计信息...")
        basic_stats_layout.addWidget(self.basic_stats_text)

        scroll_layout.addWidget(basic_stats_card)

        # 高级统计信息
        advanced_stats_card = AppleCard()
        advanced_stats_layout = QVBoxLayout(advanced_stats_card)

        advanced_stats_title = QLabel("高级统计")
        advanced_stats_title.setObjectName("cardTitle")
        advanced_stats_layout.addWidget(advanced_stats_title)

        self.advanced_stats_text = QTextEdit()
        self.advanced_stats_text.setReadOnly(True)
        self.advanced_stats_text.setMaximumHeight(200)
        self.advanced_stats_text.setPlaceholderText("分析完成后将显示高级统计信息...")
        advanced_stats_layout.addWidget(self.advanced_stats_text)

        scroll_layout.addWidget(advanced_stats_card)

        scroll_area.setWidget(scroll_widget)
        scroll_area.setWidgetResizable(True)
        layout.addWidget(scroll_area)

    def create_prediction_tab(self):
        """创建预测分析标签页"""
        layout = QVBoxLayout(self.prediction_tab)

        # 预测配置
        config_card = AppleCard()
        config_layout = QHBoxLayout(config_card)

        config_layout.addWidget(QLabel("预测周期："))

        self.prediction_period_combo = QComboBox()
        self.prediction_period_combo.addItems(["1周", "2周", "1个月", "3个月"])
        self.prediction_period_combo.setCurrentText("1个月")
        config_layout.addWidget(self.prediction_period_combo)

        config_layout.addStretch()

        self.update_prediction_btn = AppleButton("更新预测", primary=True)
        config_layout.addWidget(self.update_prediction_btn)

        layout.addWidget(config_card)

        # 预测图表显示
        self.prediction_web_view = QWebEngineView()
        self.prediction_web_view.setMinimumHeight(400)
        layout.addWidget(self.prediction_web_view)

        # 预测说明
        prediction_info_card = AppleCard()
        prediction_info_layout = QVBoxLayout(prediction_info_card)

        prediction_info_title = QLabel("预测说明")
        prediction_info_title.setObjectName("cardTitle")
        prediction_info_layout.addWidget(prediction_info_title)

        self.prediction_info_text = QTextEdit()
        self.prediction_info_text.setReadOnly(True)
        self.prediction_info_text.setMaximumHeight(150)
        self.prediction_info_text.setPlaceholderText("预测分析完成后将显示详细说明...")
        prediction_info_layout.addWidget(self.prediction_info_text)

        layout.addWidget(prediction_info_card)

    def create_status_bar(self, parent_layout):
        """创建状态栏"""
        status_frame = QFrame()
        status_frame.setFixedHeight(40)
        status_layout = QHBoxLayout(status_frame)
        status_layout.setContentsMargins(10, 5, 10, 5)

        # 状态信息
        self.status_label = QLabel("就绪")
        status_layout.addWidget(self.status_label)

        status_layout.addStretch()

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedWidth(200)
        status_layout.addWidget(self.progress_bar)

        # 最后分析时间
        self.last_analysis_label = QLabel("从未分析")
        self.last_analysis_label.setObjectName("statusInfo")
        status_layout.addWidget(self.last_analysis_label)

        parent_layout.addWidget(status_frame)

    def setup_connections(self):
        """设置信号连接"""
        # 控制按钮连接
        self.start_analysis_btn.clicked.connect(self.start_analysis)
        self.cancel_analysis_btn.clicked.connect(self.cancel_analysis)
        self.reset_btn.clicked.connect(self.reset_options)

        # 快捷按钮连接
        self.quick_analysis_btn.clicked.connect(self.quick_analysis)
        self.export_btn.clicked.connect(self.export_report)
        self.settings_btn.clicked.connect(self.show_settings)

        # 选项变化连接
        self.time_range_combo.currentTextChanged.connect(self.on_time_range_changed)
        self.analysis_type_combo.currentTextChanged.connect(self.on_analysis_type_changed)

        # 图表控制连接
        self.chart_type_combo.currentTextChanged.connect(self.on_chart_type_changed)
        self.chart_export_btn.clicked.connect(self.export_chart)
        self.chart_fullscreen_btn.clicked.connect(self.show_chart_fullscreen)

        # 数据表格连接
        self.data_filter_combo.currentTextChanged.connect(self.filter_data_table)
        self.data_export_btn.clicked.connect(self.export_data)
        self.refresh_data_btn.clicked.connect(self.refresh_data_table)

        # 预测相关连接
        self.update_prediction_btn.clicked.connect(self.update_predictions)
        self.prediction_period_combo.currentTextChanged.connect(self.on_prediction_period_changed)

    def load_initial_data(self):
        """加载初始数据"""
        try:
            # 设置默认日期范围
            self.update_date_controls()

            # 加载示例数据到表格
            self.load_sample_data()

        except Exception as e:
            logging.error(f"初始数据加载失败: {e}")

    def apply_apple_style(self):
        """应用苹果风格样式"""
        apple_style = f"""
        QWidget {{
            background-color: {Colors.SYSTEM_BACKGROUND};
            color: {Colors.LABEL_PRIMARY};
            font-family: {Fonts.SYSTEM_FONT};
        }}
        
        QLabel#pageTitle {{
            font-size: 24px;
            font-weight: 600;
            color: {Colors.LABEL_PRIMARY};
            margin-bottom: 4px;
        }}
        
        QLabel#pageSubtitle {{
            font-size: 14px;
            color: {Colors.LABEL_SECONDARY};
            margin-bottom: 0px;
        }}
        
        QLabel#sectionTitle {{
            font-size: 18px;
            font-weight: 600;
            color: {Colors.LABEL_PRIMARY};
            margin: 10px 0px 8px 0px;
        }}
        
        QLabel#sectionSubtitle {{
            font-size: 16px;
            font-weight: 500;
            color: {Colors.LABEL_PRIMARY};
            margin: 8px 0px 4px 0px;
        }}
        
        QLabel#cardTitle {{
            font-size: 16px;
            font-weight: 600;
            color: {Colors.LABEL_PRIMARY};
            margin-bottom: 8px;
        }}
        
        QLabel#scoreLabel {{
            font-size: 14px;
            color: {Colors.LABEL_SECONDARY};
            margin-top: 8px;
        }}
        
        QLabel#chartDescription {{
            font-size: 13px;
            color: {Colors.LABEL_TERTIARY};
            padding: 10px;
            background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
            border-radius: 8px;
            margin-top: 10px;
        }}
        
        QLabel#statusInfo {{
            font-size: 12px;
            color: {Colors.LABEL_SECONDARY};
        }}
        
        QGroupBox {{
            font-size: 14px;
            font-weight: 500;
            color: {Colors.LABEL_PRIMARY};
            border: 1px solid {Colors.SEPARATOR};
            border-radius: 8px;
            margin-top: 8px;
            padding-top: 10px;
        }}
        
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 8px 0 8px;
            background-color: {Colors.SYSTEM_BACKGROUND};
        }}
        
        QComboBox {{
            border: 1px solid {Colors.SEPARATOR};
            border-radius: 8px;
            padding: 6px 12px;
            background-color: {Colors.SYSTEM_BACKGROUND};
            font-size: 14px;
            min-width: 120px;
        }}
        
        QComboBox:hover {{
            border-color: {Colors.SYSTEM_BLUE};
        }}
        
        QComboBox::drop-down {{
            border: none;
            width: 20px;
        }}
        
        QComboBox::down-arrow {{
            image: none;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 5px solid {Colors.LABEL_SECONDARY};
            margin-right: 5px;
        }}
        
        QDateEdit {{
            border: 1px solid {Colors.SEPARATOR};
            border-radius: 8px;
            padding: 6px 12px;
            background-color: {Colors.SYSTEM_BACKGROUND};
            font-size: 14px;
            min-width: 120px;
        }}
        
        QDateEdit:hover {{
            border-color: {Colors.SYSTEM_BLUE};
        }}
        
        QCheckBox {{
            spacing: 8px;
            font-size: 14px;
            color: {Colors.LABEL_PRIMARY};
        }}
        
        QCheckBox::indicator {{
            width: 18px;
            height: 18px;
            border-radius: 9px;
            border: 2px solid {Colors.SEPARATOR};
            background-color: {Colors.SYSTEM_BACKGROUND};
        }}
        
        QCheckBox::indicator:hover {{
            border-color: {Colors.SYSTEM_BLUE};
        }}
        
        QCheckBox::indicator:checked {{
            background-color: {Colors.SYSTEM_BLUE};
            border-color: {Colors.SYSTEM_BLUE};
        }}
        
        QCheckBox::indicator:checked::before {{
            content: "✓";
            color: white;
            font-size: 12px;
            font-weight: bold;
        }}
        
        QTextEdit {{
            border: 1px solid {Colors.SEPARATOR};
            border-radius: 8px;
            padding: 8px 12px;
            background-color: {Colors.SYSTEM_BACKGROUND};
            font-size: 14px;
            line-height: 1.4;
        }}
        
        QTextEdit:focus {{
            border-color: {Colors.SYSTEM_BLUE};
        }}
        
        QTableWidget {{
            border: 1px solid {Colors.SEPARATOR};
            border-radius: 8px;
            background-color: {Colors.SYSTEM_BACKGROUND};
            alternate-background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
            gridline-color: {Colors.SEPARATOR};
            font-size: 13px;
        }}
        
        QTableWidget::item {{
            padding: 8px 12px;
            border: none;
        }}
        
        QTableWidget::item:selected {{
            background-color: {Colors.SYSTEM_BLUE};
            color: white;
        }}
        
        QHeaderView::section {{
            background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
            color: {Colors.LABEL_PRIMARY};
            padding: 8px 12px;
            border: none;
            font-weight: 600;
            font-size: 13px;
        }}
        
        QTabWidget::pane {{
            border: 1px solid {Colors.SEPARATOR};
            border-radius: 8px;
            background-color: {Colors.SYSTEM_BACKGROUND};
            margin-top: -1px;
        }}
        
        QTabBar::tab {{
            background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
            color: {Colors.LABEL_SECONDARY};
            padding: 8px 16px;
            margin-right: 2px;
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
            font-size: 14px;
        }}
        
        QTabBar::tab:selected {{
            background-color: {Colors.SYSTEM_BACKGROUND};
            color: {Colors.LABEL_PRIMARY};
            border-bottom: 2px solid {Colors.SYSTEM_BLUE};
        }}
        
        QTabBar::tab:hover:!selected {{
            background-color: {Colors.TERTIARY_SYSTEM_BACKGROUND};
            color: {Colors.LABEL_PRIMARY};
        }}
        
        QProgressBar {{
            border: none;
            border-radius: 4px;
            background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
            height: 8px;
        }}
        
        QProgressBar::chunk {{
            background-color: {Colors.SYSTEM_BLUE};
            border-radius: 4px;
        }}
        
        QSplitter::handle {{
            background-color: {Colors.SEPARATOR};
            width: 1px;
            height: 1px;
        }}
        
        QSplitter::handle:hover {{
            background-color: {Colors.SYSTEM_BLUE};
        }}
        """

        self.setStyleSheet(apple_style)

    # 事件处理方法
    def on_time_range_changed(self, text):
        """时间范围变化处理"""
        is_custom = text == "自定义"
        self.start_date_edit.setEnabled(is_custom)
        self.end_date_edit.setEnabled(is_custom)

        if not is_custom:
            self.update_date_controls()

    def update_date_controls(self):
        """更新日期控件"""
        time_range_text = self.time_range_combo.currentText()
        end_date = QDate.currentDate()

        if time_range_text == "最近1周":
            start_date = end_date.addDays(-7)
        elif time_range_text == "最近1月":
            start_date = end_date.addDays(-30)
        elif time_range_text == "最近3月":
            start_date = end_date.addDays(-90)
        elif time_range_text == "最近半年":
            start_date = end_date.addDays(-180)
        elif time_range_text == "最近1年":
            start_date = end_date.addDays(-365)
        else:
            return

        self.start_date_edit.setDate(start_date)
        self.end_date_edit.setDate(end_date)

    def on_analysis_type_changed(self, text):
        """分析类型变化处理"""
        # 根据分析类型调整可用选项
        analysis_type = text

        if analysis_type == "预测分析":
            self.include_predictions_cb.setChecked(True)
            self.include_predictions_cb.setEnabled(False)
        else:
            self.include_predictions_cb.setEnabled(True)

        # 更新图表类型选项
        self.update_chart_type_options(analysis_type)

    def update_chart_type_options(self, analysis_type):
        """更新图表类型选项"""
        self.chart_type_combo.clear()

        if analysis_type == "趋势分析":
            self.chart_type_combo.addItems(["趋势图表", "移动平均图", "变化率图"])
        elif analysis_type == "相关性分析":
            self.chart_type_combo.addItems(["相关性热力图", "散点图矩阵", "主成分分析图"])
        elif analysis_type == "预测分析":
            self.chart_type_combo.addItems(["预测图表", "置信区间图", "模型评估图"])
        else:
            self.chart_type_combo.addItems([
                "趋势图表", "相关性热力图", "预测图表", "健康雷达图"
            ])

    def on_chart_type_changed(self, text):
        """图表类型变化处理"""
        if self.current_analysis_result:
            self.update_chart_display(text)

    def on_prediction_period_changed(self, text):
        """预测周期变化处理"""
        # 预测周期改变时，如果有分析结果，重新生成预测
        if self.current_analysis_result:
            self.update_predictions()

    def start_analysis(self):
        """开始分析"""
        try:
            # 创建分析配置
            config = self.create_analysis_config()

            # 验证配置
            if not self.validate_analysis_config(config):
                return

            # 创建并启动分析工作线程
            self.analysis_worker = AnalysisWorker(config)

            # 连接信号
            self.analysis_worker.analysis_started.connect(self.on_analysis_started)
            self.analysis_worker.progress_updated.connect(self.on_analysis_progress)
            self.analysis_worker.analysis_completed.connect(self.on_analysis_completed)
            self.analysis_worker.analysis_failed.connect(self.on_analysis_failed)

            # 启动分析
            self.analysis_worker.start()

        except Exception as e:
            self.show_error_message("分析启动失败", str(e))

    def create_analysis_config(self) -> AnalysisConfig:
        """创建分析配置"""
        # 分析类型映射
        type_mapping = {
            "综合分析": AnalysisType.COMPREHENSIVE_ANALYSIS,
            "趋势分析": AnalysisType.TREND_ANALYSIS,
            "对比分析": AnalysisType.COMPARISON_ANALYSIS,
            "相关性分析": AnalysisType.CORRELATION_ANALYSIS,
            "预测分析": AnalysisType.PREDICTION_ANALYSIS,
            "模式分析": AnalysisType.PATTERN_ANALYSIS,
            "营养分析": AnalysisType.NUTRITION_ANALYSIS,
            "运动分析": AnalysisType.EXERCISE_ANALYSIS
        }

        # 时间范围映射
        range_mapping = {
            "最近1周": TimeRange.WEEK,
            "最近1月": TimeRange.MONTH,
            "最近3月": TimeRange.QUARTER,
            "最近半年": TimeRange.HALF_YEAR,
            "最近1年": TimeRange.YEAR,
            "自定义": TimeRange.CUSTOM
        }

        analysis_type = type_mapping.get(
            self.analysis_type_combo.currentText(),
            AnalysisType.COMPREHENSIVE_ANALYSIS
        )

        time_range = range_mapping.get(
            self.time_range_combo.currentText(),
            TimeRange.MONTH
        )

        # 收集选中的指标
        metrics = []
        if self.include_weight_cb.isChecked():
            metrics.append("weight")
        if self.include_nutrition_cb.isChecked():
            metrics.append("nutrition")
        if self.include_exercise_cb.isChecked():
            metrics.append("exercise")
        if self.include_sleep_cb.isChecked():
            metrics.append("sleep")

        config = AnalysisConfig(
            analysis_type=analysis_type,
            time_range=time_range,
            start_date=self.start_date_edit.date().toPython() if time_range == TimeRange.CUSTOM else None,
            end_date=self.end_date_edit.date().toPython() if time_range == TimeRange.CUSTOM else None,
            metrics=metrics,
            include_predictions=self.include_predictions_cb.isChecked(),
            include_recommendations=self.include_recommendations_cb.isChecked(),
            detailed_mode=self.detailed_mode_cb.isChecked(),
            export_charts=True,
            language="zh_CN"
        )

        return config

    def validate_analysis_config(self, config: AnalysisConfig) -> bool:
        """验证分析配置"""
        if not config.metrics:
            self.show_warning_message("配置错误", "请至少选择一种数据类型进行分析")
            return False

        if config.time_range == TimeRange.CUSTOM:
            if not config.start_date or not config.end_date:
                self.show_warning_message("配置错误", "自定义时间范围需要设置开始和结束日期")
                return False

            if config.start_date >= config.end_date:
                self.show_warning_message("配置错误", "开始日期必须早于结束日期")
                return False

        return True

    def cancel_analysis(self):
        """取消分析"""
        if self.analysis_worker and self.analysis_worker.isRunning():
            self.analysis_worker.cancel()
            self.on_analysis_cancelled()

    def reset_options(self):
        """重置选项"""
        # 重置为默认值
        self.analysis_type_combo.setCurrentText("综合分析")
        self.time_range_combo.setCurrentText("最近1月")

        self.include_predictions_cb.setChecked(True)
        self.include_recommendations_cb.setChecked(True)
        self.detailed_mode_cb.setChecked(False)

        self.include_weight_cb.setChecked(True)
        self.include_nutrition_cb.setChecked(True)
        self.include_exercise_cb.setChecked(True)
        self.include_sleep_cb.setChecked(True)

        self.update_date_controls()

    def quick_analysis(self):
        """快速分析"""
        # 设置为快速分析模式
        self.analysis_type_combo.setCurrentText("综合分析")
        self.time_range_combo.setCurrentText("最近1周")
        self.detailed_mode_cb.setChecked(False)

        # 立即开始分析
        self.start_analysis()

    def export_report(self):
        """导出报告"""
        if not self.current_analysis_result:
            self.show_warning_message("导出错误", "没有可导出的分析结果")
            return

        # 选择导出格式
        formats = ["HTML 报告 (*.html)", "PDF 报告 (*.pdf)", "JSON 数据 (*.json)"]
        format_filter = ";;".join(formats)

        file_path, selected_format = QFileDialog.getSaveFileName(
            self, "导出分析报告", f"fitness_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            format_filter
        )

        if file_path:
            try:
                self.export_analysis_result(file_path, selected_format)
                self.show_success_message("导出成功", f"报告已导出到: {file_path}")
            except Exception as e:
                self.show_error_message("导出失败", str(e))

    def show_settings(self):
        """显示设置对话框"""
        # TODO: 实现设置对话框
        self.show_info_message("设置", "设置功能正在开发中...")

    # 分析状态回调方法
    def on_analysis_started(self):
        """分析开始回调"""
        self.start_analysis_btn.setEnabled(False)
        self.cancel_analysis_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("正在分析...")

        # 清空之前的结果
        self.clear_analysis_results()

    def on_analysis_progress(self, progress: int, message: str):
        """分析进度回调"""
        self.progress_bar.setValue(progress)
        self.status_label.setText(message)

    def on_analysis_completed(self, result: AnalysisResult):
        """分析完成回调"""
        self.current_analysis_result = result

        # 更新UI状态
        self.start_analysis_btn.setEnabled(True)
        self.cancel_analysis_btn.setEnabled(False)
        self.progress_bar.setVisible(False)

        completion_time = result.generated_at.strftime("%Y-%m-%d %H:%M:%S")
        self.status_label.setText(f"分析完成 (耗时: {result.processing_time:.2f}s)")
        self.last_analysis_label.setText(f"最后分析: {completion_time}")

        # 更新分析结果显示
        self.update_analysis_results(result)

        # 显示完成通知
        self.show_success_message("分析完成", f"分析已完成，耗时 {result.processing_time:.2f} 秒")

    def on_analysis_failed(self, error_message: str):
        """分析失败回调"""
        self.start_analysis_btn.setEnabled(True)
        self.cancel_analysis_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.status_label.setText("分析失败")

        self.show_error_message("分析失败", error_message)

    def on_analysis_cancelled(self):
        """分析取消回调"""
        self.start_analysis_btn.setEnabled(True)
        self.cancel_analysis_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.status_label.setText("分析已取消")

    def clear_analysis_results(self):
        """清空分析结果"""
        # 重置健康评分
        self.overall_score_ring.setValue(0)
        self.score_label.setText("正在分析...")

        for metric in self.individual_scores.values():
            metric.setValue("--")

        for metric in self.key_metrics.values():
            metric.setValue("--")

        # 清空文本内容
        self.insights_text.clear()
        self.recommendations_text.clear()
        self.basic_stats_text.clear()
        self.advanced_stats_text.clear()
        self.prediction_info_text.clear()

        # 清空图表
        self.charts_web_view.setHtml("<html><body><p>正在生成图表...</p></body></html>")
        self.prediction_web_view.setHtml("<html><body><p>正在生成预测...</p></body></html>")

    def update_analysis_results(self, result: AnalysisResult):
        """更新分析结果显示"""
        try:
            # 更新健康评分
            self.update_health_scores(result)

            # 更新关键指标
            self.update_key_metrics(result)

            # 更新洞察和建议
            self.update_insights_recommendations(result)

            # 更新图表
            self.update_charts(result)

            # 更新统计信息
            self.update_statistics(result)

            # 更新数据表格
            self.update_data_tables(result)

        except Exception as e:
            logging.error(f"更新分析结果失败: {e}")

    def update_health_scores(self, result: AnalysisResult):
        """更新健康评分显示"""
        health_score_data = result.data.get('health_score', {})

        # 更新总评分
        overall_score = health_score_data.get('overall_score', 0)
        grade = health_score_data.get('grade', 'N/A')

        self.overall_score_ring.setValue(int(overall_score))
        self.score_label.setText(f"综合评分: {overall_score:.1f}/100 ({grade})")

        # 更新分项评分
        individual_scores = health_score_data.get('individual_scores', {})
        score_mapping = {
            "体重管理": individual_scores.get('weight_management', 0),
            "营养状况": individual_scores.get('nutrition', 0),
            "运动表现": individual_scores.get('exercise', 0),
            "睡眠质量": individual_scores.get('sleep', 0)
        }

        for category, score in score_mapping.items():
            if category in self.individual_scores:
                self.individual_scores[category].setValue(f"{score:.1f}")

    def update_key_metrics(self, result: AnalysisResult):
        """更新关键指标显示"""
        # 从分析数据中提取关键指标
        data = result.data

        # 体重相关指标
        if 'trends' in data and 'weight_trend' in data['trends']:
            weight_trend = data['trends']['weight_trend']

            # 假设的当前体重和变化（实际应从数据中获取）
            self.key_metrics["当前体重"].setValue("70.0")  # 示例数据
            self.key_metrics["体重变化"].setValue(f"{weight_trend.get('recent_change', 0):.1f}")

        # 营养相关指标
        if 'trends' in data and 'nutrition_trend' in data['trends']:
            nutrition_trend = data['trends']['nutrition_trend']
            avg_calories = nutrition_trend.get('avg_daily_calories', 0)
            self.key_metrics["平均热量"].setValue(f"{avg_calories:.0f}")

        # 进度相关指标
        if 'progress_assessment' in data:
            progress = data['progress_assessment'].get('overall_progress', {})
            progress_pct = progress.get('overall_percentage', 0)
            self.key_metrics["目标进度"].setValue(f"{progress_pct:.0f}")

        # 其他指标（示例数据）
        self.key_metrics["运动频率"].setValue("4")    # 示例：4天/周
        self.key_metrics["平均睡眠"].setValue("7.5")  # 示例：7.5小时

    def update_insights_recommendations(self, result: AnalysisResult):
        """更新洞察和建议"""
        # 更新洞察
        insights_text = "\n".join([f"• {insight}" for insight in result.insights])
        self.insights_text.setPlainText(insights_text)

        # 更新建议
        recommendations_text = "\n".join([f"• {rec}" for rec in result.recommendations])
        self.recommendations_text.setPlainText(recommendations_text)

    def update_charts(self, result: AnalysisResult):
        """更新图表显示"""
        charts = result.charts

        # 显示第一个可用的图表
        if charts:
            chart_name = list(charts.keys())[0]
            chart_html = charts[chart_name]
            self.charts_web_view.setHtml(chart_html)

            # 更新图表说明
            self.chart_description.setText(f"正在显示: {chart_name}")

        # 更新预测图表
        if 'prediction_chart' in charts:
            self.prediction_web_view.setHtml(charts['prediction_chart'])

    def update_chart_display(self, chart_type: str):
        """更新图表显示类型"""
        if not self.current_analysis_result or not self.current_analysis_result.charts:
            return

        charts = self.current_analysis_result.charts

        # 图表类型映射
        chart_mapping = {
            "趋势图表": "trend_chart",
            "相关性热力图": "correlation_heatmap",
            "预测图表": "prediction_chart",
            "健康雷达图": "health_radar"
        }

        chart_key = chart_mapping.get(chart_type)
        if chart_key and chart_key in charts:
            self.charts_web_view.setHtml(charts[chart_key])
            self.chart_description.setText(f"正在显示: {chart_type}")

    def update_statistics(self, result: AnalysisResult):
        """更新统计信息"""
        data = result.data

        # 基础统计
        basic_stats = []
        basic_stats.append(f"分析时间范围: {result.summary.get('time_period', 'N/A')}")
        basic_stats.append(f"数据质量评分: {result.summary.get('data_quality', {}).get('overall_grade', 'N/A')}")
        basic_stats.append(f"分析类型: {result.config.analysis_type.value}")
        basic_stats.append(f"处理时间: {result.processing_time:.2f} 秒")

        self.basic_stats_text.setPlainText("\n".join(basic_stats))

        # 高级统计
        advanced_stats = []

        if 'correlations' in data and 'strong_correlations' in data['correlations']:
            strong_corrs = data['correlations']['strong_correlations']
            advanced_stats.append(f"发现强相关性: {len(strong_corrs)} 个")

            for corr in strong_corrs[:3]:
                advanced_stats.append(
                    f"  • {corr['var1']} ↔ {corr['var2']}: {corr['correlation']:.3f}"
                )

        if 'trends' in data:
            trends = data['trends']
            if 'weight_trend' in trends:
                weight_trend = trends['weight_trend']
                advanced_stats.append(f"体重趋势强度: {weight_trend.get('trend_strength', 0):.3f}")
                advanced_stats.append(f"体重变化率: {weight_trend.get('change_rate', 0):.3f} kg/周")

        self.advanced_stats_text.setPlainText("\n".join(advanced_stats))

    def update_data_tables(self, result: AnalysisResult):
        """更新数据表格"""
        # 这里应该根据实际数据更新表格
        # 暂时显示示例数据
        self.load_sample_data()

    def load_sample_data(self):
        """加载示例数据到表格"""
        # 创建示例数据
        headers = ["日期", "体重(kg)", "热量(kcal)", "蛋白质(g)", "运动时长(分钟)", "睡眠(小时)"]

        sample_data = []
        base_date = date.today()

        for i in range(30):
            current_date = base_date - timedelta(days=i)
            row = [
                current_date.strftime("%Y-%m-%d"),
                f"{70.0 + np.random.normal(0, 0.5):.1f}",
                f"{2000 + np.random.normal(0, 200):.0f}",
                f"{150 + np.random.normal(0, 20):.0f}",
                f"{45 + np.random.normal(0, 15):.0f}",
                f"{7.5 + np.random.normal(0, 0.5):.1f}"
            ]
            sample_data.append(row)

        # 更新表格
        self.data_table.setRowCount(len(sample_data))
        self.data_table.setColumnCount(len(headers))
        self.data_table.setHorizontalHeaderLabels(headers)

        for i, row in enumerate(sample_data):
            for j, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                self.data_table.setItem(i, j, item)

        # 调整列宽
        self.data_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def filter_data_table(self, filter_type: str):
        """过滤数据表格"""
        # 根据选择的数据类型过滤表格内容
        # 这里应该实现实际的过滤逻辑
        pass

    def export_data(self):
        """导出数据"""
        if not self.current_analysis_result:
            self.show_warning_message("导出错误", "没有可导出的数据")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出数据", f"fitness_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV 文件 (*.csv);;Excel 文件 (*.xlsx)"
        )

        if file_path:
            try:
                # 导出表格数据
                self.export_table_data(file_path)
                self.show_success_message("导出成功", f"数据已导出到: {file_path}")
            except Exception as e:
                self.show_error_message("导出失败", str(e))

    def refresh_data_table(self):
        """刷新数据表格"""
        self.load_sample_data()
        self.show_info_message("刷新完成", "数据表格已刷新")

    def update_predictions(self):
        """更新预测"""
        if not self.current_analysis_result:
            return

        try:
            # 根据新的预测周期重新生成预测
            period = self.prediction_period_combo.currentText()

            # 这里应该调用AI服务重新生成预测
            # 暂时显示更新信息
            self.prediction_info_text.setPlainText(f"正在基于 {period} 周期更新预测...")

            # 模拟预测更新
            QTimer.singleShot(2000, self.on_prediction_updated)

        except Exception as e:
            self.show_error_message("预测更新失败", str(e))

    def on_prediction_updated(self):
        """预测更新完成"""
        period = self.prediction_period_combo.currentText()
        self.prediction_info_text.setPlainText(
            f"基于 {period} 的预测分析：\n"
            f"• 预期体重变化：-2.5kg ± 0.5kg\n"
            f"• 目标达成概率：85%\n"
            f"• 建议调整：保持当前计划\n"
            f"• 风险评估：低风险"
        )

    def export_chart(self):
        """导出图表"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出图表", f"chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
            "HTML 文件 (*.html);;PNG 图片 (*.png)"
        )

        if file_path:
            try:
                # 导出当前显示的图表
                current_html = self.charts_web_view.page().toHtml(lambda html: self.save_chart_html(html, file_path))
            except Exception as e:
                self.show_error_message("图表导出失败", str(e))

    def save_chart_html(self, html: str, file_path: str):
        """保存图表HTML"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(html)
            self.show_success_message("导出成功", f"图表已导出到: {file_path}")
        except Exception as e:
            self.show_error_message("保存失败", str(e))

    def show_chart_fullscreen(self):
        """全屏显示图表"""
        # TODO: 实现全屏图表显示
        self.show_info_message("全屏显示", "全屏功能正在开发中...")

    def export_analysis_result(self, file_path: str, format_type: str):
        """导出分析结果"""
        if not self.current_analysis_result:
            return

        result = self.current_analysis_result

        if "html" in format_type.lower():
            self.export_html_report(result, file_path)
        elif "pdf" in format_type.lower():
            self.export_pdf_report(result, file_path)
        elif "json" in format_type.lower():
            self.export_json_report(result, file_path)

    def export_html_report(self, result: AnalysisResult, file_path: str):
        """导出HTML报告"""
        html_content = self.generate_html_report(result)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def export_pdf_report(self, result: AnalysisResult, file_path: str):
        """导出PDF报告"""
        # TODO: 实现PDF导出
        raise NotImplementedError("PDF导出功能正在开发中")

    def export_json_report(self, result: AnalysisResult, file_path: str):
        """导出JSON报告"""
        # 将结果转换为可序列化的字典
        report_data = {
            'config': asdict(result.config),
            'data': result.data,
            'insights': result.insights,
            'recommendations': result.recommendations,
            'summary': result.summary,
            'generated_at': result.generated_at.isoformat(),
            'processing_time': result.processing_time
        }

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2, default=str)

    def generate_html_report(self, result: AnalysisResult) -> str:
        """生成HTML报告"""
        # 简化的HTML报告模板
        html_template = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>AI智能减脂监控系统 - 分析报告</title>
            <style>
                body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; margin: 40px; }}
                .header {{ border-bottom: 2px solid #007AFF; padding-bottom: 20px; margin-bottom: 30px; }}
                .section {{ margin: 20px 0; }}
                .insight {{ background: #F2F2F7; padding: 15px; border-radius: 8px; margin: 10px 0; }}
                .metric {{ display: inline-block; margin: 10px; padding: 15px; background: white; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>AI智能减脂监控系统 - 分析报告</h1>
                <p>生成时间: {result.generated_at.strftime('%Y年%m月%d日 %H:%M:%S')}</p>
                <p>分析类型: {result.config.analysis_type.value}</p>
            </div>
            
            <div class="section">
                <h2>健康评分</h2>
                <div class="metric">
                    <strong>综合评分:</strong> {result.data.get('health_score', {}).get('overall_score', 0):.1f}/100
                </div>
            </div>
            
            <div class="section">
                <h2>智能洞察</h2>
                {''.join([f'<div class="insight">{insight}</div>' for insight in result.insights])}
            </div>
            
            <div class="section">
                <h2>改进建议</h2>
                {''.join([f'<div class="insight">{rec}</div>' for rec in result.recommendations])}
            </div>
            
            <div class="section">
                <h2>分析图表</h2>
                {result.charts.get('trend_chart', '<p>图表生成中...</p>')}
            </div>
        </body>
        </html>
        """

        return html_template

    def export_table_data(self, file_path: str):
        """导出表格数据"""
        # 获取表格数据
        table = self.data_table
        row_count = table.rowCount()
        col_count = table.columnCount()

        # 获取表头
        headers = []
        for col in range(col_count):
            headers.append(table.horizontalHeaderItem(col).text())

        # 获取数据
        data = []
        for row in range(row_count):
            row_data = []
            for col in range(col_count):
                item = table.item(row, col)
                row_data.append(item.text() if item else "")
            data.append(row_data)

        # 根据文件扩展名选择导出格式
        if file_path.endswith('.csv'):
            import csv
            with open(file_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(data)
        elif file_path.endswith('.xlsx'):
            # 需要安装 openpyxl
            try:
                import openpyxl
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.append(headers)
                for row_data in data:
                    ws.append(row_data)
                wb.save(file_path)
            except ImportError:
                raise ImportError("导出Excel文件需要安装 openpyxl: pip install openpyxl")

    # 消息显示方法
    def show_success_message(self, title: str, message: str):
        """显示成功消息"""
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Information)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.exec()

    def show_warning_message(self, title: str, message: str):
        """显示警告消息"""
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.exec()

    def show_error_message(self, title: str, message: str):
        """显示错误消息"""
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.exec()

    def show_info_message(self, title: str, message: str):
        """显示信息消息"""
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Information)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.exec()


# ================================
# 模块导出
# ================================

__all__ = [
    'AnalysisType',
    'TimeRange',
    'ReportFormat',
    'AnalysisConfig',
    'AnalysisResult',
    'AnalysisWorker',
    'AnalyticsPage'
]


if __name__ == "__main__":
    # 测试分析界面
    app = QApplication(sys.argv)

    # 创建分析界面
    analytics_page = AnalyticsPage()
    analytics_page.setWindowTitle("AI智能减脂监控系统 - 分析报告")
    analytics_page.resize(1200, 800)
    analytics_page.show()

    sys.exit(app.exec())