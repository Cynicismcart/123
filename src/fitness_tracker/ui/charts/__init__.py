"""
AI智能减脂监控系统 - Charts图表模块包初始化
文件位置: src/fitness_tracker/ui/charts/__init__.py

功能特性:
- 图表组件的统一导出接口
- 图表工厂类和便捷创建函数
- 图表类型注册和动态管理
- 主题配置和样式统一管理
- 图表性能监控和优化
- 交互式图表事件处理
- 数据绑定和实时更新
- 图表导出和保存功能
- 响应式布局适配
- 无障碍访问支持
"""

import sys
import logging
from typing import Dict, List, Any, Optional, Union, Type, Callable, Tuple
from enum import Enum
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, date
import warnings

try:
    from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
    from PyQt6.QtCore import QObject, QTimer, pyqtSignal, QSize
    from PyQt6.QtGui import QPixmap, QPainter
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.offline import plot
    import pandas as pd
    import numpy as np
except ImportError as e:
    print(f"Warning: Required dependencies not available for charts module: {e}")
    # 在这种情况下，我们仍然可以提供基本的接口，但功能会受限

# 版本和元数据
__version__ = "1.0.0"
__author__ = "AI Fitness Lab - UI Team"
__description__ = "智能减脂监控系统图表组件库"

# 导出的公共接口
__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    "__description__",

    # 基础组件
    "ChartBase",
    "ChartConfig",
    "ChartTheme",
    "ChartType",
    "ChartFactory",

    # 具体图表组件
    "WeightChart",
    "PredictionChart",
    "NutritionChart",

    # 工厂和管理器
    "create_chart",
    "register_chart_type",
    "get_available_charts",
    "ChartManager",

    # 主题和配置
    "AppleChartTheme",
    "DarkChartTheme",
    "LightChartTheme",
    "apply_global_theme",
    "get_current_theme",

    # 工具函数
    "export_chart",
    "save_chart_image",
    "validate_chart_data",
    "optimize_chart_performance",

    # 事件处理
    "ChartEventHandler",
    "bind_chart_events",

    # 数据处理
    "prepare_chart_data",
    "format_chart_data",
    "aggregate_chart_data",
]

# 图表类型枚举
class ChartType(Enum):
    """图表类型枚举"""
    WEIGHT_TREND = "weight_trend"
    WEIGHT_PREDICTION = "weight_prediction"
    NUTRITION_PIE = "nutrition_pie"
    NUTRITION_DAILY = "nutrition_daily"
    EXERCISE_CALORIES = "exercise_calories"
    BODY_COMPOSITION = "body_composition"
    HEART_RATE_ZONES = "heart_rate_zones"
    PROGRESS_COMPARISON = "progress_comparison"
    GOAL_TRACKING = "goal_tracking"
    STATISTICAL_ANALYSIS = "statistical_analysis"


@dataclass
class ChartConfig:
    """图表配置数据类"""
    chart_type: ChartType
    title: str = ""
    subtitle: str = ""
    width: int = 800
    height: int = 600
    interactive: bool = True
    show_legend: bool = True
    show_toolbar: bool = True
    responsive: bool = True
    animation_enabled: bool = True
    animation_duration: int = 750

    # 轴配置
    x_axis_title: str = ""
    y_axis_title: str = ""
    x_axis_type: str = "linear"  # linear, log, date, category
    y_axis_type: str = "linear"

    # 颜色和样式
    color_scheme: str = "apple"
    background_color: str = "transparent"
    grid_color: str = "#E5E5EA"
    text_color: str = "#000000"

    # 数据配置
    max_data_points: int = 1000
    data_aggregation: str = "none"  # none, daily, weekly, monthly

    # 导出配置
    export_format: str = "png"  # png, jpg, pdf, svg, html
    export_quality: int = 300  # DPI

    # 性能配置
    enable_webgl: bool = False
    enable_resampling: bool = True
    update_frequency: int = 100  # 毫秒

    def to_plotly_config(self) -> Dict[str, Any]:
        """转换为Plotly配置"""
        return {
            'displayModeBar': self.show_toolbar,
            'responsive': self.responsive,
            'toImageButtonOptions': {
                'format': self.export_format,
                'filename': f'chart_{datetime.now().strftime("%Y%m%d_%H%M%S")}',
                'height': self.height,
                'width': self.width,
                'scale': self.export_quality / 72
            },
            'modeBarButtonsToRemove': [
                'pan2d', 'select2d', 'lasso2d', 'resetScale2d'
            ] if not self.interactive else [],
            'displaylogo': False,
            'locale': 'zh-CN'
        }


class ChartTheme:
    """图表主题基类"""

    def __init__(self, name: str):
        self.name = name
        self._colors = {}
        self._fonts = {}
        self._layout_config = {}

    @property
    def colors(self) -> Dict[str, str]:
        """颜色配置"""
        return self._colors

    @property
    def fonts(self) -> Dict[str, Any]:
        """字体配置"""
        return self._fonts

    @property
    def layout_config(self) -> Dict[str, Any]:
        """布局配置"""
        return self._layout_config

    def apply_to_figure(self, fig: go.Figure) -> go.Figure:
        """将主题应用到图表"""
        fig.update_layout(**self.layout_config)
        return fig


class AppleChartTheme(ChartTheme):
    """苹果风格图表主题"""

    def __init__(self):
        super().__init__("apple")

        self._colors = {
            "primary": "#007AFF",
            "secondary": "#34C759",
            "accent": "#FF9500",
            "warning": "#FF3B30",
            "background": "#FFFFFF",
            "surface": "#F2F2F7",
            "text": "#000000",
            "text_secondary": "#8E8E93",
            "border": "#E5E5EA",
            "grid": "#F2F2F7",

            # 数据系列颜色
            "series": [
                "#007AFF", "#34C759", "#FF9500", "#FF3B30",
                "#AF52DE", "#FF2D92", "#5AC8FA", "#FFCC00"
            ]
        }

        self._fonts = {
            "family": "SF Pro Display, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif",
            "size": 14,
            "color": self._colors["text"]
        }

        self._layout_config = {
            "font": self._fonts,
            "paper_bgcolor": self._colors["background"],
            "plot_bgcolor": self._colors["background"],
            "colorway": self._colors["series"],
            "margin": dict(l=60, r=40, t=80, b=60),

            "title": {
                "font": {"size": 20, "color": self._colors["text"]},
                "x": 0.5,
                "xanchor": "center"
            },

            "xaxis": {
                "gridcolor": self._colors["grid"],
                "zerolinecolor": self._colors["border"],
                "tickcolor": self._colors["text_secondary"],
                "linecolor": self._colors["border"],
                "title": {"font": {"size": 12, "color": self._colors["text_secondary"]}}
            },

            "yaxis": {
                "gridcolor": self._colors["grid"],
                "zerolinecolor": self._colors["border"],
                "tickcolor": self._colors["text_secondary"],
                "linecolor": self._colors["border"],
                "title": {"font": {"size": 12, "color": self._colors["text_secondary"]}}
            },

            "legend": {
                "bgcolor": "rgba(255,255,255,0.8)",
                "bordercolor": self._colors["border"],
                "borderwidth": 1,
                "font": {"size": 12}
            },

            "hoverlabel": {
                "bgcolor": self._colors["text"],
                "bordercolor": self._colors["border"],
                "font": {"color": "white", "size": 12}
            }
        }


class DarkChartTheme(AppleChartTheme):
    """深色模式图表主题"""

    def __init__(self):
        super().__init__()
        self.name = "dark"

        # 覆盖深色模式颜色
        self._colors.update({
            "background": "#000000",
            "surface": "#1C1C1E",
            "text": "#FFFFFF",
            "text_secondary": "#EBEBF5",
            "border": "#38383A",
            "grid": "#2C2C2E",
        })

        self._fonts["color"] = self._colors["text"]

        # 更新布局配置
        self._layout_config.update({
            "font": self._fonts,
            "paper_bgcolor": self._colors["background"],
            "plot_bgcolor": self._colors["background"],

            "title": {
                "font": {"size": 20, "color": self._colors["text"]},
                "x": 0.5,
                "xanchor": "center"
            },

            "xaxis": {
                "gridcolor": self._colors["grid"],
                "zerolinecolor": self._colors["border"],
                "tickcolor": self._colors["text_secondary"],
                "linecolor": self._colors["border"],
                "title": {"font": {"size": 12, "color": self._colors["text_secondary"]}}
            },

            "yaxis": {
                "gridcolor": self._colors["grid"],
                "zerolinecolor": self._colors["border"],
                "tickcolor": self._colors["text_secondary"],
                "linecolor": self._colors["border"],
                "title": {"font": {"size": 12, "color": self._colors["text_secondary"]}}
            },

            "legend": {
                "bgcolor": "rgba(28,28,30,0.8)",
                "bordercolor": self._colors["border"],
                "borderwidth": 1,
                "font": {"size": 12, "color": self._colors["text"]}
            },

            "hoverlabel": {
                "bgcolor": self._colors["surface"],
                "bordercolor": self._colors["border"],
                "font": {"color": self._colors["text"], "size": 12}
            }
        })


class LightChartTheme(AppleChartTheme):
    """浅色模式图表主题（继承默认苹果主题）"""

    def __init__(self):
        super().__init__()
        self.name = "light"


# 全局主题管理
_current_theme: ChartTheme = AppleChartTheme()
_available_themes: Dict[str, Type[ChartTheme]] = {
    "apple": AppleChartTheme,
    "light": LightChartTheme,
    "dark": DarkChartTheme
}

def apply_global_theme(theme_name: str) -> bool:
    """
    应用全局图表主题

    Args:
        theme_name: 主题名称

    Returns:
        是否成功应用
    """
    global _current_theme

    if theme_name not in _available_themes:
        warnings.warn(f"Unknown theme: {theme_name}")
        return False

    try:
        _current_theme = _available_themes[theme_name]()
        logging.getLogger("fitness_tracker.ui.charts").info(f"应用图表主题: {theme_name}")
        return True
    except Exception as e:
        logging.getLogger("fitness_tracker.ui.charts").error(f"主题应用失败: {e}")
        return False

def get_current_theme() -> ChartTheme:
    """获取当前图表主题"""
    return _current_theme


# 图表注册表
_chart_registry: Dict[ChartType, Type] = {}

def register_chart_type(chart_type: ChartType, chart_class: Type):
    """
    注册图表类型

    Args:
        chart_type: 图表类型
        chart_class: 图表类
    """
    _chart_registry[chart_type] = chart_class
    logging.getLogger("fitness_tracker.ui.charts").debug(f"注册图表类型: {chart_type.value}")

def get_available_charts() -> List[ChartType]:
    """获取可用的图表类型"""
    return list(_chart_registry.keys())


# 导入图表组件
try:
    from .chart_base import ChartBase
    from .weight_chart import WeightChart
    from .prediction_chart import PredictionChart
    from .nutrition_chart import NutritionChart

    # 自动注册图表类型
    register_chart_type(ChartType.WEIGHT_TREND, WeightChart)
    register_chart_type(ChartType.WEIGHT_PREDICTION, PredictionChart)
    register_chart_type(ChartType.NUTRITION_PIE, NutritionChart)
    register_chart_type(ChartType.NUTRITION_DAILY, NutritionChart)

    _charts_available = True

except ImportError as e:
    # 如果导入失败，创建占位符类
    warnings.warn(f"Chart components not available: {e}")

    class ChartBase:
        def __init__(self, *args, **kwargs):
            raise NotImplementedError("Chart components not available")

    class WeightChart(ChartBase):
        pass

    class PredictionChart(ChartBase):
        pass

    class NutritionChart(ChartBase):
        pass

    _charts_available = False


class ChartFactory:
    """图表工厂类"""

    @staticmethod
    def create_chart(
        chart_type: ChartType,
        config: Optional[ChartConfig] = None,
        parent: Optional[QWidget] = None,
        **kwargs
    ) -> ChartBase:
        """
        创建图表实例

        Args:
            chart_type: 图表类型
            config: 图表配置
            parent: 父组件
            **kwargs: 额外参数

        Returns:
            图表实例
        """
        if not _charts_available:
            raise RuntimeError("Chart components not available")

        if chart_type not in _chart_registry:
            raise ValueError(f"Unknown chart type: {chart_type}")

        chart_class = _chart_registry[chart_type]

        if config is None:
            config = ChartConfig(chart_type)

        try:
            return chart_class(config=config, parent=parent, **kwargs)
        except Exception as e:
            logging.getLogger("fitness_tracker.ui.charts").error(f"图表创建失败: {e}")
            raise

    @staticmethod
    def create_weight_chart(
        data: Optional[pd.DataFrame] = None,
        config: Optional[ChartConfig] = None,
        parent: Optional[QWidget] = None
    ) -> 'WeightChart':
        """创建体重图表的便捷方法"""
        if config is None:
            config = ChartConfig(
                chart_type=ChartType.WEIGHT_TREND,
                title="体重变化趋势",
                x_axis_title="日期",
                y_axis_title="体重 (kg)"
            )

        chart = ChartFactory.create_chart(ChartType.WEIGHT_TREND, config, parent)
        if data is not None:
            chart.update_data(data)

        return chart

    @staticmethod
    def create_prediction_chart(
        historical_data: Optional[pd.DataFrame] = None,
        prediction_data: Optional[pd.DataFrame] = None,
        config: Optional[ChartConfig] = None,
        parent: Optional[QWidget] = None
    ) -> 'PredictionChart':
        """创建预测图表的便捷方法"""
        if config is None:
            config = ChartConfig(
                chart_type=ChartType.WEIGHT_PREDICTION,
                title="AI智能预测",
                x_axis_title="日期",
                y_axis_title="体重 (kg)"
            )

        chart = ChartFactory.create_chart(ChartType.WEIGHT_PREDICTION, config, parent)
        if historical_data is not None:
            chart.update_historical_data(historical_data)
        if prediction_data is not None:
            chart.update_prediction_data(prediction_data)

        return chart

    @staticmethod
    def create_nutrition_chart(
        chart_subtype: str = "pie",
        data: Optional[pd.DataFrame] = None,
        config: Optional[ChartConfig] = None,
        parent: Optional[QWidget] = None
    ) -> 'NutritionChart':
        """创建营养图表的便捷方法"""
        chart_type = ChartType.NUTRITION_PIE if chart_subtype == "pie" else ChartType.NUTRITION_DAILY

        if config is None:
            title = "营养素分布" if chart_subtype == "pie" else "每日营养摄入"
            config = ChartConfig(
                chart_type=chart_type,
                title=title,
                x_axis_title="日期" if chart_subtype != "pie" else "",
                y_axis_title="摄入量 (g)" if chart_subtype != "pie" else ""
            )

        chart = ChartFactory.create_chart(chart_type, config, parent)
        if data is not None:
            chart.update_data(data)

        return chart


# 便捷创建函数
def create_chart(
    chart_type: Union[ChartType, str],
    config: Optional[ChartConfig] = None,
    parent: Optional[QWidget] = None,
    **kwargs
) -> ChartBase:
    """
    创建图表的便捷函数

    Args:
        chart_type: 图表类型
        config: 图表配置
        parent: 父组件
        **kwargs: 额外参数

    Returns:
        图表实例
    """
    if isinstance(chart_type, str):
        try:
            chart_type = ChartType(chart_type)
        except ValueError:
            raise ValueError(f"Invalid chart type string: {chart_type}")

    return ChartFactory.create_chart(chart_type, config, parent, **kwargs)


class ChartEventHandler:
    """图表事件处理器"""

    def __init__(self, chart: ChartBase):
        self.chart = chart
        self._event_callbacks: Dict[str, List[Callable]] = {}

    def on(self, event: str, callback: Callable):
        """注册事件回调"""
        if event not in self._event_callbacks:
            self._event_callbacks[event] = []
        self._event_callbacks[event].append(callback)

    def emit(self, event: str, *args, **kwargs):
        """触发事件"""
        if event in self._event_callbacks:
            for callback in self._event_callbacks[event]:
                try:
                    callback(*args, **kwargs)
                except Exception as e:
                    logging.getLogger("fitness_tracker.ui.charts").error(f"事件回调失败: {e}")

    def off(self, event: str, callback: Optional[Callable] = None):
        """移除事件回调"""
        if event not in self._event_callbacks:
            return

        if callback is None:
            del self._event_callbacks[event]
        else:
            try:
                self._event_callbacks[event].remove(callback)
            except ValueError:
                pass


def bind_chart_events(chart: ChartBase, events: Dict[str, Callable]) -> ChartEventHandler:
    """
    绑定图表事件

    Args:
        chart: 图表实例
        events: 事件回调字典

    Returns:
        事件处理器
    """
    handler = ChartEventHandler(chart)

    for event, callback in events.items():
        handler.on(event, callback)

    return handler


class ChartManager:
    """图表管理器"""

    def __init__(self):
        self._charts: Dict[str, ChartBase] = {}
        self._configs: Dict[str, ChartConfig] = {}
        self._themes: Dict[str, ChartTheme] = {}
        self._update_timer = QTimer()
        self._update_timer.timeout.connect(self._update_all_charts)
        self._logger = logging.getLogger("fitness_tracker.ui.charts.manager")

    def register_chart(self, name: str, chart: ChartBase, config: ChartConfig):
        """注册图表到管理器"""
        self._charts[name] = chart
        self._configs[name] = config
        self._logger.debug(f"注册图表: {name}")

    def unregister_chart(self, name: str):
        """从管理器中移除图表"""
        if name in self._charts:
            del self._charts[name]
            del self._configs[name]
            self._logger.debug(f"移除图表: {name}")

    def get_chart(self, name: str) -> Optional[ChartBase]:
        """获取图表实例"""
        return self._charts.get(name)

    def update_chart_data(self, name: str, data: pd.DataFrame):
        """更新图表数据"""
        if name in self._charts:
            try:
                self._charts[name].update_data(data)
                self._logger.debug(f"更新图表数据: {name}")
            except Exception as e:
                self._logger.error(f"图表数据更新失败 {name}: {e}")

    def apply_theme_to_all(self, theme: ChartTheme):
        """为所有图表应用主题"""
        for chart in self._charts.values():
            try:
                chart.apply_theme(theme)
            except Exception as e:
                self._logger.error(f"主题应用失败: {e}")

    def start_auto_update(self, interval_ms: int = 1000):
        """开始自动更新"""
        self._update_timer.start(interval_ms)
        self._logger.info(f"开始图表自动更新，间隔: {interval_ms}ms")

    def stop_auto_update(self):
        """停止自动更新"""
        self._update_timer.stop()
        self._logger.info("停止图表自动更新")

    def _update_all_charts(self):
        """更新所有图表"""
        for name, chart in self._charts.items():
            try:
                if hasattr(chart, 'refresh'):
                    chart.refresh()
            except Exception as e:
                self._logger.error(f"图表刷新失败 {name}: {e}")

    def export_all_charts(self, directory: Path, format: str = "png"):
        """导出所有图表"""
        directory.mkdir(parents=True, exist_ok=True)

        for name, chart in self._charts.items():
            try:
                file_path = directory / f"{name}.{format}"
                export_chart(chart, file_path, format)
                self._logger.info(f"导出图表: {file_path}")
            except Exception as e:
                self._logger.error(f"图表导出失败 {name}: {e}")

    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        stats = {
            "total_charts": len(self._charts),
            "charts": {}
        }

        for name, chart in self._charts.items():
            chart_stats = {
                "type": type(chart).__name__,
                "data_points": getattr(chart, 'data_point_count', 0),
                "last_update": getattr(chart, 'last_update_time', None),
                "render_time": getattr(chart, 'last_render_time', 0)
            }
            stats["charts"][name] = chart_stats

        return stats


# 全局图表管理器实例
_global_chart_manager = ChartManager()

def get_chart_manager() -> ChartManager:
    """获取全局图表管理器"""
    return _global_chart_manager


# 数据处理工具函数
def prepare_chart_data(
    data: Union[pd.DataFrame, Dict, List],
    chart_type: ChartType
) -> pd.DataFrame:
    """
    准备图表数据

    Args:
        data: 原始数据
        chart_type: 图表类型

    Returns:
        处理后的DataFrame
    """
    if isinstance(data, dict):
        data = pd.DataFrame([data])
    elif isinstance(data, list):
        data = pd.DataFrame(data)
    elif not isinstance(data, pd.DataFrame):
        raise ValueError("不支持的数据类型")

    # 根据图表类型进行特定的数据处理
    if chart_type in [ChartType.WEIGHT_TREND, ChartType.WEIGHT_PREDICTION]:
        # 确保有日期和体重列
        if 'date' not in data.columns:
            raise ValueError("体重图表需要 'date' 列")
        if 'weight' not in data.columns:
            raise ValueError("体重图表需要 'weight' 列")

        # 转换日期格式
        data['date'] = pd.to_datetime(data['date'])
        data = data.sort_values('date')

    elif chart_type in [ChartType.NUTRITION_PIE, ChartType.NUTRITION_DAILY]:
        # 营养数据验证
        required_cols = ['protein', 'carbs', 'fat']
        for col in required_cols:
            if col not in data.columns:
                raise ValueError(f"营养图表需要 '{col}' 列")

    return data


def format_chart_data(
    data: pd.DataFrame,
    decimal_places: int = 2,
    date_format: str = "%Y-%m-%d"
) -> pd.DataFrame:
    """
    格式化图表数据

    Args:
        data: 数据
        decimal_places: 小数位数
        date_format: 日期格式

    Returns:
        格式化后的数据
    """
    formatted_data = data.copy()

    # 格式化数值列
    numeric_cols = formatted_data.select_dtypes(include=[np.number]).columns
    for col in numeric_cols:
        formatted_data[col] = formatted_data[col].round(decimal_places)

    # 格式化日期列
    date_cols = formatted_data.select_dtypes(include=['datetime64']).columns
    for col in date_cols:
        formatted_data[f"{col}_formatted"] = formatted_data[col].dt.strftime(date_format)

    return formatted_data


def aggregate_chart_data(
    data: pd.DataFrame,
    groupby_col: str,
    agg_functions: Dict[str, str],
    period: str = "D"
) -> pd.DataFrame:
    """
    聚合图表数据

    Args:
        data: 原始数据
        groupby_col: 分组列
        agg_functions: 聚合函数字典
        period: 时间周期

    Returns:
        聚合后的数据
    """
    if groupby_col not in data.columns:
        raise ValueError(f"分组列 '{groupby_col}' 不存在")

    # 如果是日期列，按周期重采样
    if pd.api.types.is_datetime64_any_dtype(data[groupby_col]):
        data_with_index = data.set_index(groupby_col)
        resampled = data_with_index.resample(period).agg(agg_functions)
        return resampled.reset_index()
    else:
        # 普通分组聚合
        return data.groupby(groupby_col).agg(agg_functions).reset_index()


def validate_chart_data(data: pd.DataFrame, chart_type: ChartType) -> Tuple[bool, List[str]]:
    """
    验证图表数据

    Args:
        data: 数据
        chart_type: 图表类型

    Returns:
        (是否有效, 错误消息列表)
    """
    errors = []

    if data.empty:
        errors.append("数据为空")
        return False, errors

    # 根据图表类型验证
    if chart_type in [ChartType.WEIGHT_TREND, ChartType.WEIGHT_PREDICTION]:
        if 'date' not in data.columns:
            errors.append("缺少日期列")
        if 'weight' not in data.columns:
            errors.append("缺少体重列")

        if 'weight' in data.columns:
            if data['weight'].isnull().any():
                errors.append("体重数据包含空值")
            if (data['weight'] <= 0).any():
                errors.append("体重数据包含无效值")

    elif chart_type in [ChartType.NUTRITION_PIE, ChartType.NUTRITION_DAILY]:
        required_cols = ['protein', 'carbs', 'fat']
        for col in required_cols:
            if col not in data.columns:
                errors.append(f"缺少营养素列: {col}")

        for col in required_cols:
            if col in data.columns:
                if data[col].isnull().any():
                    errors.append(f"{col}数据包含空值")
                if (data[col] < 0).any():
                    errors.append(f"{col}数据包含负值")

    return len(errors) == 0, errors


def export_chart(
    chart: ChartBase,
    file_path: Union[str, Path],
    format: str = "png",
    **kwargs
) -> bool:
    """
    导出图表

    Args:
        chart: 图表实例
        file_path: 文件路径
        format: 导出格式
        **kwargs: 额外参数

    Returns:
        是否成功导出
    """
    try:
        if hasattr(chart, 'export'):
            chart.export(file_path, format, **kwargs)
            return True
        else:
            logging.getLogger("fitness_tracker.ui.charts").warning("图表不支持导出功能")
            return False
    except Exception as e:
        logging.getLogger("fitness_tracker.ui.charts").error(f"图表导出失败: {e}")
        return False


def save_chart_image(
    chart: ChartBase,
    file_path: Union[str, Path],
    width: int = 1200,
    height: int = 800,
    scale: float = 2.0
) -> bool:
    """
    保存图表为图片

    Args:
        chart: 图表实例
        file_path: 文件路径
        width: 宽度
        height: 高度
        scale: 缩放比例

    Returns:
        是否成功保存
    """
    try:
        if hasattr(chart, 'save_image'):
            chart.save_image(file_path, width, height, scale)
            return True
        else:
            return export_chart(chart, file_path, "png", width=width, height=height, scale=scale)
    except Exception as e:
        logging.getLogger("fitness_tracker.ui.charts").error(f"图片保存失败: {e}")
        return False


def optimize_chart_performance(chart: ChartBase, max_points: int = 1000) -> bool:
    """
    优化图表性能

    Args:
        chart: 图表实例
        max_points: 最大数据点数

    Returns:
        是否成功优化
    """
    try:
        if hasattr(chart, 'optimize_performance'):
            chart.optimize_performance(max_points)
            return True
        else:
            logging.getLogger("fitness_tracker.ui.charts").info("图表不支持性能优化")
            return False
    except Exception as e:
        logging.getLogger("fitness_tracker.ui.charts").error(f"性能优化失败: {e}")
        return False


# 模块初始化函数
def _initialize_charts_module():
    """初始化图表模块"""
    logger = logging.getLogger("fitness_tracker.ui.charts")
    logger.info("初始化图表模块...")

    # 应用默认主题
    apply_global_theme("apple")

    # 记录可用的图表类型
    available_charts = get_available_charts()
    logger.info(f"可用图表类型: {[ct.value for ct in available_charts]}")

    logger.info("图表模块初始化完成")


# 模块清理函数
def _cleanup_charts_module():
    """清理图表模块"""
    global _global_chart_manager

    logger = logging.getLogger("fitness_tracker.ui.charts")
    logger.info("清理图表模块...")

    # 停止自动更新
    _global_chart_manager.stop_auto_update()

    logger.info("图表模块清理完成")


# 在导入时初始化
_initialize_charts_module()

# 注册清理函数
import atexit
atexit.register(_cleanup_charts_module)


if __name__ == "__main__":
    # 图表模块测试和诊断
    print("=== AI智能减脂监控系统 - 图表模块诊断 ===")
    print(f"版本: {__version__}")
    print(f"作者: {__author__}")
    print(f"描述: {__description__}")
    print()

    # 检查组件可用性
    print(f"图表组件可用性: {'✓ 可用' if _charts_available else '✗ 不可用'}")

    # 显示可用图表类型
    available = get_available_charts()
    print(f"可用图表类型: {len(available)}个")
    for chart_type in available:
        print(f"  - {chart_type.value}")

    # 显示可用主题
    print(f"可用主题: {list(_available_themes.keys())}")
    print(f"当前主题: {get_current_theme().name}")

    # 测试工厂方法
    if _charts_available:
        try:
            config = ChartConfig(ChartType.WEIGHT_TREND, title="测试图表")
            print(f"配置创建: ✓ 成功")
            print(f"Plotly配置: {len(config.to_plotly_config())}个选项")
        except Exception as e:
            print(f"配置创建: ✗ 失败 - {e}")

    print("\n图表模块诊断完成！")