"""
AI智能减脂监控系统 - 图表基类组件
文件位置: src/fitness_tracker/ui/charts/chart_base.py

功能特性:
- 所有图表组件的基础抽象类
- Plotly图表在PyQt6中的完整集成
- 苹果设计风格的图表主题系统
- 响应式交互和手势支持
- 高性能数据渲染和更新
- 图表导出和截图功能
- 自适应布局和主题切换
- 动画效果和过渡管理
- 数据缓存和优化策略
- 无障碍访问和国际化支持
"""

import sys
import json
import os
import tempfile
import threading
import time
from abc import ABC, abstractmethod
from datetime import datetime, date, timedelta
from typing import (
    Dict, List, Any, Optional, Union, Callable, Tuple,
    Protocol, TypeVar, Generic
)
from dataclasses import dataclass, field
from enum import Enum
import logging

# PyQt6 imports
try:
    from PyQt6.QtCore import (
        QObject, QTimer, QPropertyAnimation, QEasingCurve,
        QParallelAnimationGroup, QSequentialAnimationGroup,
        pyqtSignal, pyqtSlot, QThread, QMutex, QWaitCondition,
        QSize, QRect, QPoint, QPointF, QRectF
    )
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
        QToolButton, QFrame, QSizePolicy, QApplication, QMenu,
        QAction, QActionGroup, QProgressBar, QMessageBox,
        QFileDialog, QSlider, QCheckBox, QComboBox, QSpinBox
    )
    from PyQt6.QtGui import (
        QPainter, QPaintEvent, QResizeEvent, QMouseEvent,
        QWheelEvent, QKeyEvent, QContextMenuEvent, QPixmap,
        QFont, QFontMetrics, QPen, QBrush, QColor, QPalette,
        QIcon, QCursor, QAction as QGuiAction, QScreen
    )
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWebChannel import QWebChannel
except ImportError as e:
    print(f"PyQt6 import error: {e}")
    sys.exit(1)

# Plotly imports
try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    import plotly.io as pio
    from plotly.offline import plot
except ImportError as e:
    print(f"Plotly import error: {e}")
    sys.exit(1)

# Data processing imports
try:
    import pandas as pd
    import numpy as np
except ImportError as e:
    print(f"Data processing import error: {e}")
    sys.exit(1)

# 导入项目模块
try:
    from ...core import (
        settings, FitnessTrackerException, ValidationError,
        DataFormatter, DateTimeUtils, CacheUtils, StatsUtils
    )
    from ..styles import AppleTheme, get_theme_colors
except ImportError:
    # 开发时备用导入
    pass


# ================================
# 类型定义和协议
# ================================

ChartData = TypeVar('ChartData')

class ChartDataProtocol(Protocol):
    """图表数据协议"""
    def to_dict(self) -> Dict[str, Any]: ...
    def is_valid(self) -> bool: ...

@dataclass
class ChartPoint:
    """图表数据点"""
    x: Union[float, str, datetime, date]
    y: Union[float, int]
    label: Optional[str] = None
    color: Optional[str] = None
    size: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ChartSeries:
    """图表数据系列"""
    name: str
    data: List[ChartPoint]
    color: Optional[str] = None
    line_style: str = "solid"
    marker_style: str = "circle"
    visible: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

class ChartType(Enum):
    """图表类型枚举"""
    LINE = "line"
    SCATTER = "scatter"
    BAR = "bar"
    PIE = "pie"
    HISTOGRAM = "histogram"
    BOX = "box"
    HEATMAP = "heatmap"
    CANDLESTICK = "candlestick"
    FUNNEL = "funnel"
    GAUGE = "gauge"

class ChartTheme(Enum):
    """图表主题枚举"""
    APPLE_LIGHT = "apple_light"
    APPLE_DARK = "apple_dark"
    MINIMAL = "minimal"
    COLORFUL = "colorful"
    BUSINESS = "business"

class AnimationType(Enum):
    """动画类型枚举"""
    NONE = "none"
    FADE = "fade"
    SLIDE = "slide"
    GROW = "grow"
    BOUNCE = "bounce"

class ExportFormat(Enum):
    """导出格式枚举"""
    PNG = "png"
    JPEG = "jpeg"
    SVG = "svg"
    PDF = "pdf"
    HTML = "html"
    JSON = "json"


# ================================
# 图表配置和样式
# ================================

@dataclass
class ChartConfig:
    """图表配置"""
    # 基本配置
    chart_type: ChartType = ChartType.LINE
    theme: ChartTheme = ChartTheme.APPLE_LIGHT
    title: str = ""
    subtitle: str = ""

    # 尺寸和布局
    width: int = 800
    height: int = 400
    margin: Dict[str, int] = field(default_factory=lambda: {
        "top": 80, "right": 60, "bottom": 80, "left": 80
    })

    # 坐标轴配置
    x_axis_title: str = ""
    y_axis_title: str = ""
    x_axis_type: str = "linear"  # linear, log, date, category
    y_axis_type: str = "linear"
    show_grid: bool = True
    grid_alpha: float = 0.1

    # 交互配置
    enable_zoom: bool = True
    enable_pan: bool = True
    enable_selection: bool = True
    enable_hover: bool = True
    enable_crossfilter: bool = False

    # 动画配置
    animation_type: AnimationType = AnimationType.FADE
    animation_duration: int = 500
    animation_easing: str = "cubic-in-out"

    # 数据配置
    max_data_points: int = 10000
    data_sampling: bool = True
    auto_update_interval: int = 0  # 0表示不自动更新

    # 样式配置
    background_color: str = "transparent"
    plot_background_color: str = "#FFFFFF"
    font_family: str = "SF Pro Display, -apple-system, system-ui"
    font_size: int = 14
    color_palette: List[str] = field(default_factory=lambda: [
        "#007AFF", "#34C759", "#FF9500", "#FF3B30",
        "#AF52DE", "#5AC8FA", "#FFCC00", "#FF2D92"
    ])

    # 高级配置
    responsive: bool = True
    retina_scaling: bool = True
    hardware_acceleration: bool = True
    memory_efficient: bool = True

class AppleChartTheme:
    """苹果风格图表主题"""

    @staticmethod
    def get_light_theme() -> Dict[str, Any]:
        """获取浅色主题"""
        return {
            "layout": {
                "font": {
                    "family": "SF Pro Display, -apple-system, BlinkMacSystemFont, sans-serif",
                    "size": 14,
                    "color": "#1D1D1F"
                },
                "paper_bgcolor": "rgba(0,0,0,0)",
                "plot_bgcolor": "#FFFFFF",
                "colorway": [
                    "#007AFF", "#34C759", "#FF9500", "#FF3B30",
                    "#AF52DE", "#5AC8FA", "#FFCC00", "#FF2D92"
                ],
                "margin": {"t": 80, "r": 60, "b": 80, "l": 80},
                "title": {
                    "font": {"size": 24, "color": "#1D1D1F"},
                    "x": 0.05,
                    "xanchor": "left"
                },
                "xaxis": {
                    "gridcolor": "#E5E5EA",
                    "gridwidth": 1,
                    "zeroline": False,
                    "tickcolor": "#C7C7CC",
                    "linecolor": "#C7C7CC",
                    "titlefont": {"color": "#8E8E93"},
                    "tickfont": {"color": "#8E8E93"}
                },
                "yaxis": {
                    "gridcolor": "#E5E5EA",
                    "gridwidth": 1,
                    "zeroline": False,
                    "tickcolor": "#C7C7CC",
                    "linecolor": "#C7C7CC",
                    "titlefont": {"color": "#8E8E93"},
                    "tickfont": {"color": "#8E8E93"}
                },
                "legend": {
                    "bgcolor": "rgba(255,255,255,0.8)",
                    "bordercolor": "#E5E5EA",
                    "borderwidth": 1,
                    "font": {"color": "#1D1D1F"}
                }
            }
        }

    @staticmethod
    def get_dark_theme() -> Dict[str, Any]:
        """获取深色主题"""
        light_theme = AppleChartTheme.get_light_theme()
        dark_theme = light_theme.copy()

        # 更新深色主题颜色
        dark_theme["layout"].update({
            "font": {"family": light_theme["layout"]["font"]["family"],
                    "size": 14, "color": "#FFFFFF"},
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "#1C1C1E",
            "title": {"font": {"size": 24, "color": "#FFFFFF"},
                     "x": 0.05, "xanchor": "left"},
            "xaxis": {
                "gridcolor": "#38383A",
                "gridwidth": 1,
                "zeroline": False,
                "tickcolor": "#48484A",
                "linecolor": "#48484A",
                "titlefont": {"color": "#AEAEB2"},
                "tickfont": {"color": "#AEAEB2"}
            },
            "yaxis": {
                "gridcolor": "#38383A",
                "gridwidth": 1,
                "zeroline": False,
                "tickcolor": "#48484A",
                "linecolor": "#48484A",
                "titlefont": {"color": "#AEAEB2"},
                "tickfont": {"color": "#AEAEB2"}
            },
            "legend": {
                "bgcolor": "rgba(28,28,30,0.8)",
                "bordercolor": "#38383A",
                "borderwidth": 1,
                "font": {"color": "#FFFFFF"}
            }
        })

        return dark_theme


# ================================
# 数据处理和优化
# ================================

class ChartDataProcessor:
    """图表数据处理器"""

    @staticmethod
    def optimize_data(
        data: List[ChartPoint],
        max_points: int = 1000,
        algorithm: str = "lttb"  # largest-triangle-three-buckets
    ) -> List[ChartPoint]:
        """
        优化数据点数量，保持关键特征

        Args:
            data: 原始数据点
            max_points: 最大点数
            algorithm: 优化算法

        Returns:
            优化后的数据点
        """
        if len(data) <= max_points:
            return data

        if algorithm == "lttb":
            return ChartDataProcessor._lttb_downsample(data, max_points)
        elif algorithm == "uniform":
            return ChartDataProcessor._uniform_sample(data, max_points)
        else:
            return data[:max_points]

    @staticmethod
    def _lttb_downsample(data: List[ChartPoint], target_points: int) -> List[ChartPoint]:
        """
        Largest-Triangle-Three-Buckets算法下采样
        保持数据的视觉特征
        """
        if len(data) <= target_points:
            return data

        # 转换为数值数据进行处理
        numeric_data = []
        for i, point in enumerate(data):
            x_val = i if isinstance(point.x, (str, date, datetime)) else float(point.x)
            y_val = float(point.y)
            numeric_data.append((x_val, y_val, i))

        # 实现LTTB算法
        bucket_size = (len(numeric_data) - 2) / (target_points - 2)
        sampled_indices = [0]  # 总是包含第一个点

        for i in range(1, target_points - 1):
            # 计算桶的范围
            bucket_start = int(i * bucket_size) + 1
            bucket_end = min(int((i + 1) * bucket_size) + 1, len(numeric_data))

            # 前一个已选择的点
            prev_point = numeric_data[sampled_indices[-1]]

            # 下一个桶的平均点（用于计算三角形面积）
            next_bucket_start = min(bucket_end, len(numeric_data) - 1)
            next_bucket_end = min(int((i + 2) * bucket_size) + 1, len(numeric_data))

            if next_bucket_start < next_bucket_end:
                avg_x = sum(p[0] for p in numeric_data[next_bucket_start:next_bucket_end]) / (next_bucket_end - next_bucket_start)
                avg_y = sum(p[1] for p in numeric_data[next_bucket_start:next_bucket_end]) / (next_bucket_end - next_bucket_start)
            else:
                avg_x, avg_y = numeric_data[-1][0], numeric_data[-1][1]

            # 在当前桶中找到形成最大三角形面积的点
            max_area = -1
            selected_idx = bucket_start

            for j in range(bucket_start, bucket_end):
                area = abs(
                    (prev_point[0] - avg_x) * (numeric_data[j][1] - prev_point[1]) -
                    (prev_point[0] - numeric_data[j][0]) * (avg_y - prev_point[1])
                ) * 0.5

                if area > max_area:
                    max_area = area
                    selected_idx = j

            sampled_indices.append(selected_idx)

        sampled_indices.append(len(numeric_data) - 1)  # 总是包含最后一个点

        # 返回采样后的原始数据点
        return [data[numeric_data[i][2]] for i in sampled_indices]

    @staticmethod
    def _uniform_sample(data: List[ChartPoint], target_points: int) -> List[ChartPoint]:
        """均匀采样"""
        if len(data) <= target_points:
            return data

        step = len(data) / target_points
        indices = [int(i * step) for i in range(target_points)]
        indices[-1] = len(data) - 1  # 确保包含最后一个点

        return [data[i] for i in indices]

    @staticmethod
    def detect_outliers(
        data: List[ChartPoint],
        method: str = "iqr",
        threshold: float = 1.5
    ) -> Tuple[List[ChartPoint], List[int]]:
        """
        检测异常值

        Args:
            data: 数据点
            method: 检测方法 ("iqr", "zscore", "isolation")
            threshold: 阈值

        Returns:
            (正常数据点, 异常值索引)
        """
        if len(data) < 4:
            return data, []

        y_values = [float(point.y) for point in data]
        outlier_indices = []

        if method == "iqr":
            q1 = np.percentile(y_values, 25)
            q3 = np.percentile(y_values, 75)
            iqr = q3 - q1
            lower_bound = q1 - threshold * iqr
            upper_bound = q3 + threshold * iqr

            for i, value in enumerate(y_values):
                if value < lower_bound or value > upper_bound:
                    outlier_indices.append(i)

        elif method == "zscore":
            mean = np.mean(y_values)
            std = np.std(y_values)

            for i, value in enumerate(y_values):
                z_score = abs((value - mean) / std) if std > 0 else 0
                if z_score > threshold:
                    outlier_indices.append(i)

        # 返回非异常值的数据
        normal_data = [data[i] for i in range(len(data)) if i not in outlier_indices]
        return normal_data, outlier_indices

    @staticmethod
    def smooth_data(
        data: List[ChartPoint],
        method: str = "moving_average",
        window: int = 5
    ) -> List[ChartPoint]:
        """
        数据平滑处理

        Args:
            data: 原始数据
            method: 平滑方法
            window: 窗口大小

        Returns:
            平滑后的数据
        """
        if len(data) < window:
            return data

        y_values = [float(point.y) for point in data]

        if method == "moving_average":
            smoothed_values = []
            for i in range(len(y_values)):
                start_idx = max(0, i - window // 2)
                end_idx = min(len(y_values), i + window // 2 + 1)
                avg_value = sum(y_values[start_idx:end_idx]) / (end_idx - start_idx)
                smoothed_values.append(avg_value)

        elif method == "exponential":
            alpha = 2.0 / (window + 1)
            smoothed_values = [y_values[0]]
            for value in y_values[1:]:
                smoothed_value = alpha * value + (1 - alpha) * smoothed_values[-1]
                smoothed_values.append(smoothed_value)

        else:
            return data

        # 创建平滑后的数据点
        smoothed_data = []
        for i, point in enumerate(data):
            smoothed_point = ChartPoint(
                x=point.x,
                y=smoothed_values[i],
                label=point.label,
                color=point.color,
                size=point.size,
                metadata=point.metadata.copy()
            )
            smoothed_data.append(smoothed_point)

        return smoothed_data


# ================================
# 性能监控和优化
# ================================

class ChartPerformanceMonitor:
    """图表性能监控器"""

    def __init__(self):
        self.render_times = []
        self.update_times = []
        self.data_processing_times = []
        self.memory_usage = []
        self.fps_counter = 0
        self.last_fps_time = time.time()

    def record_render_time(self, duration: float):
        """记录渲染时间"""
        self.render_times.append(duration)
        if len(self.render_times) > 100:
            self.render_times.pop(0)

    def record_update_time(self, duration: float):
        """记录更新时间"""
        self.update_times.append(duration)
        if len(self.update_times) > 100:
            self.update_times.pop(0)

    def record_data_processing_time(self, duration: float):
        """记录数据处理时间"""
        self.data_processing_times.append(duration)
        if len(self.data_processing_times) > 100:
            self.data_processing_times.pop(0)

    def update_fps(self):
        """更新FPS计数"""
        self.fps_counter += 1
        current_time = time.time()
        if current_time - self.last_fps_time >= 1.0:
            self.last_fps_time = current_time
            self.fps_counter = 0

    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        return {
            "avg_render_time": np.mean(self.render_times) if self.render_times else 0,
            "max_render_time": max(self.render_times) if self.render_times else 0,
            "avg_update_time": np.mean(self.update_times) if self.update_times else 0,
            "max_update_time": max(self.update_times) if self.update_times else 0,
            "avg_processing_time": np.mean(self.data_processing_times) if self.data_processing_times else 0,
            "current_fps": self.fps_counter,
            "memory_usage_mb": self.get_memory_usage()
        }

    def get_memory_usage(self) -> float:
        """获取内存使用情况（MB）"""
        try:
            import psutil
            process = psutil.Process()
            return process.memory_info().rss / 1024 / 1024
        except:
            return 0.0


# ================================
# 图表基类
# ================================

class BaseChart(QWidget):
    """
    图表基类 - 所有图表组件的抽象基类

    提供统一的图表接口和通用功能：
    - Plotly图表集成
    - 苹果风格主题
    - 数据处理和优化
    - 交互功能
    - 导出功能
    - 性能监控
    """

    # 信号定义
    dataChanged = pyqtSignal()
    chartClicked = pyqtSignal(dict)  # 点击事件，传递点击的数据
    chartHovered = pyqtSignal(dict)  # 悬停事件
    chartZoomed = pyqtSignal(dict)   # 缩放事件
    chartPanned = pyqtSignal(dict)   # 平移事件
    exportFinished = pyqtSignal(bool, str)  # 导出完成信号

    def __init__(self, parent: Optional[QWidget] = None, config: Optional[ChartConfig] = None):
        super().__init__(parent)

        # 基础配置
        self.config = config or ChartConfig()
        self._data_series: List[ChartSeries] = []
        self._figure: Optional[go.Figure] = None
        self._theme_colors = get_theme_colors()

        # 性能监控
        self.performance_monitor = ChartPerformanceMonitor()

        # 状态管理
        self._is_updating = False
        self._needs_refresh = False
        self._data_cache = {}
        self._render_lock = QMutex()

        # UI组件
        self._web_view: Optional[QWebEngineView] = None
        self._toolbar: Optional[QWidget] = None
        self._status_bar: Optional[QWidget] = None

        # 定时器
        self._update_timer = QTimer(self)
        self._update_timer.timeout.connect(self._on_update_timer)

        # 动画
        self._animation_group = QParallelAnimationGroup(self)

        # 初始化UI
        self._setup_ui()
        self._setup_web_view()
        self._setup_toolbar()
        self._setup_connections()

        # 应用主题
        self.apply_theme(self.config.theme)

        # 启动自动更新（如果配置了）
        if self.config.auto_update_interval > 0:
            self._update_timer.start(self.config.auto_update_interval)

    def _setup_ui(self):
        """设置UI布局"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 工具栏（可选）
        self._toolbar = self._create_toolbar()
        if self._toolbar:
            layout.addWidget(self._toolbar)

        # Web视图容器
        web_container = QFrame()
        web_container.setFrameStyle(QFrame.Shape.NoFrame)
        web_layout = QVBoxLayout(web_container)
        web_layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(web_container, 1)  # 主要空间给图表

        # 状态栏（可选）
        self._status_bar = self._create_status_bar()
        if self._status_bar:
            layout.addWidget(self._status_bar)

        # 存储布局引用
        self._web_layout = web_layout

    def _setup_web_view(self):
        """设置Web视图"""
        self._web_view = QWebEngineView(self)
        self._web_view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # 设置Web视图属性
        settings = self._web_view.settings()
        settings.setAttribute(settings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(settings.WebAttribute.LocalContentCanAccessFileUrls, True)

        # 添加到布局
        self._web_layout.addWidget(self._web_view)

        # 设置加载完成回调
        self._web_view.loadFinished.connect(self._on_web_view_loaded)

    def _create_toolbar(self) -> Optional[QWidget]:
        """创建工具栏"""
        toolbar = QFrame()
        toolbar.setFixedHeight(44)  # 苹果风格的工具栏高度
        toolbar.setStyleSheet(f"""
            QFrame {{
                background-color: {self._theme_colors['secondary_system_background']};
                border-bottom: 1px solid {self._theme_colors['separator']};
            }}
        """)

        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(8)

        # 图表标题
        self._title_label = QLabel(self.config.title)
        self._title_label.setStyleSheet(f"""
            QLabel {{
                color: {self._theme_colors['label_primary']};
                font-size: 18px;
                font-weight: 600;
                background: transparent;
                border: none;
            }}
        """)
        layout.addWidget(self._title_label)

        layout.addStretch()

        # 功能按钮
        self._create_toolbar_buttons(layout)

        return toolbar

    def _create_toolbar_buttons(self, layout: QHBoxLayout):
        """创建工具栏按钮"""
        button_style = f"""
            QToolButton {{
                background-color: transparent;
                border: none;
                border-radius: 6px;
                padding: 6px;
                color: {self._theme_colors['label_secondary']};
            }}
            QToolButton:hover {{
                background-color: {self._theme_colors['system_gray6']};
            }}
            QToolButton:pressed {{
                background-color: {self._theme_colors['system_gray5']};
            }}
        """

        # 刷新按钮
        refresh_btn = QToolButton()
        refresh_btn.setText("🔄")
        refresh_btn.setToolTip("刷新图表")
        refresh_btn.setStyleSheet(button_style)
        refresh_btn.clicked.connect(self.refresh)
        layout.addWidget(refresh_btn)

        # 导出按钮
        export_btn = QToolButton()
        export_btn.setText("📤")
        export_btn.setToolTip("导出图表")
        export_btn.setStyleSheet(button_style)
        export_btn.clicked.connect(self._show_export_menu)
        layout.addWidget(export_btn)

        # 设置按钮
        settings_btn = QToolButton()
        settings_btn.setText("⚙️")
        settings_btn.setToolTip("图表设置")
        settings_btn.setStyleSheet(button_style)
        settings_btn.clicked.connect(self._show_settings_dialog)
        layout.addWidget(settings_btn)

    def _create_status_bar(self) -> Optional[QWidget]:
        """创建状态栏"""
        status_bar = QFrame()
        status_bar.setFixedHeight(28)
        status_bar.setStyleSheet(f"""
            QFrame {{
                background-color: {self._theme_colors['tertiary_system_background']};
                border-top: 1px solid {self._theme_colors['separator']};
            }}
        """)

        layout = QHBoxLayout(status_bar)
        layout.setContentsMargins(16, 4, 16, 4)
        layout.setSpacing(8)

        # 状态标签
        self._status_label = QLabel("就绪")
        self._status_label.setStyleSheet(f"""
            QLabel {{
                color: {self._theme_colors['label_tertiary']};
                font-size: 12px;
                background: transparent;
                border: none;
            }}
        """)
        layout.addWidget(self._status_label)

        layout.addStretch()

        # 性能指示器
        self._perf_label = QLabel()
        self._perf_label.setStyleSheet(f"""
            QLabel {{
                color: {self._theme_colors['label_tertiary']};
                font-size: 11px;
                background: transparent;
                border: none;
            }}
        """)
        layout.addWidget(self._perf_label)

        return status_bar

    def _setup_connections(self):
        """设置信号连接"""
        # 数据变化时自动刷新
        self.dataChanged.connect(self._on_data_changed)

        # 主题变化监听
        if hasattr(settings, 'theme_mode'):
            # 这里可以连接主题变化信号
            pass

    # ================================
    # 抽象方法 - 子类必须实现
    # ================================

    @abstractmethod
    def create_figure(self) -> go.Figure:
        """
        创建Plotly图表对象
        子类必须实现此方法

        Returns:
            Plotly Figure对象
        """
        pass

    @abstractmethod
    def process_data(self) -> List[ChartSeries]:
        """
        处理和格式化数据
        子类必须实现此方法

        Returns:
            处理后的数据系列
        """
        pass

    def validate_data(self, data: Any) -> bool:
        """
        验证数据有效性
        子类可以重写此方法

        Args:
            data: 要验证的数据

        Returns:
            数据是否有效
        """
        return data is not None

    # ================================
    # 公共接口方法
    # ================================

    def set_data(self, data: Union[List[ChartSeries], List[ChartPoint], pd.DataFrame, Any]):
        """
        设置图表数据

        Args:
            data: 图表数据
        """
        if not self.validate_data(data):
            raise ValidationError("无效的图表数据")

        start_time = time.time()

        try:
            # 数据格式转换
            if isinstance(data, pd.DataFrame):
                data = self._convert_dataframe(data)
            elif isinstance(data, list) and data and isinstance(data[0], ChartPoint):
                # 将ChartPoint列表转换为ChartSeries
                data = [ChartSeries(name="数据", data=data)]

            # 数据优化
            if isinstance(data, list) and data and isinstance(data[0], ChartSeries):
                for series in data:
                    if len(series.data) > self.config.max_data_points:
                        series.data = ChartDataProcessor.optimize_data(
                            series.data, self.config.max_data_points
                        )

                self._data_series = data

            # 清除缓存
            self._data_cache.clear()

            # 触发数据变化信号
            self.dataChanged.emit()

        finally:
            processing_time = time.time() - start_time
            self.performance_monitor.record_data_processing_time(processing_time)

    def add_series(self, series: ChartSeries):
        """添加数据系列"""
        self._data_series.append(series)
        self.dataChanged.emit()

    def remove_series(self, name: str) -> bool:
        """
        移除指定名称的数据系列

        Args:
            name: 系列名称

        Returns:
            是否成功移除
        """
        for i, series in enumerate(self._data_series):
            if series.name == name:
                del self._data_series[i]
                self.dataChanged.emit()
                return True
        return False

    def clear_data(self):
        """清空所有数据"""
        self._data_series.clear()
        self._data_cache.clear()
        self.dataChanged.emit()

    def refresh(self):
        """刷新图表"""
        start_time = time.time()

        try:
            with QMutexLocker(self._render_lock):
                if self._is_updating:
                    self._needs_refresh = True
                    return

                self._is_updating = True
                self._update_status("正在更新图表...")

                # 重新处理数据
                if self._data_series:
                    processed_data = self.process_data()
                    if processed_data != self._data_series:
                        self._data_series = processed_data

                # 创建新的图表
                self._figure = self.create_figure()

                # 应用主题
                self._apply_theme_to_figure(self._figure)

                # 渲染到Web视图
                self._render_to_web_view(self._figure)

                self._update_status("图表更新完成")

        except Exception as e:
            self._update_status(f"更新失败: {str(e)}")
            logging.error(f"Chart refresh error: {e}")

        finally:
            self._is_updating = False
            if self._needs_refresh:
                self._needs_refresh = False
                QTimer.singleShot(100, self.refresh)  # 延迟重试

            render_time = time.time() - start_time
            self.performance_monitor.record_render_time(render_time)

    def apply_theme(self, theme: ChartTheme):
        """
        应用图表主题

        Args:
            theme: 主题类型
        """
        self.config.theme = theme

        # 更新主题颜色
        self._theme_colors = get_theme_colors()

        # 更新UI样式
        self._update_widget_styles()

        # 如果图表已存在，重新渲染
        if self._figure:
            self._apply_theme_to_figure(self._figure)
            self._render_to_web_view(self._figure)

    def export_chart(
        self,
        filename: str,
        format: ExportFormat = ExportFormat.PNG,
        width: int = 1200,
        height: int = 800,
        scale: float = 2.0
    ) -> bool:
        """
        导出图表

        Args:
            filename: 导出文件名
            format: 导出格式
            width: 图像宽度
            height: 图像高度
            scale: 缩放比例

        Returns:
            导出是否成功
        """
        if not self._figure:
            self.exportFinished.emit(False, "没有可导出的图表")
            return False

        try:
            self._update_status("正在导出图表...")

            if format == ExportFormat.PNG:
                self._figure.write_image(filename, format="png", width=width, height=height, scale=scale)
            elif format == ExportFormat.JPEG:
                self._figure.write_image(filename, format="jpeg", width=width, height=height, scale=scale)
            elif format == ExportFormat.SVG:
                self._figure.write_image(filename, format="svg", width=width, height=height)
            elif format == ExportFormat.PDF:
                self._figure.write_image(filename, format="pdf", width=width, height=height)
            elif format == ExportFormat.HTML:
                self._figure.write_html(filename, include_plotlyjs=True)
            elif format == ExportFormat.JSON:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(self._figure.to_dict(), f, indent=2, ensure_ascii=False)

            self._update_status("导出完成")
            self.exportFinished.emit(True, f"图表已导出到: {filename}")
            return True

        except Exception as e:
            error_msg = f"导出失败: {str(e)}"
            self._update_status(error_msg)
            self.exportFinished.emit(False, error_msg)
            logging.error(f"Chart export error: {e}")
            return False

    def get_performance_info(self) -> Dict[str, Any]:
        """获取性能信息"""
        stats = self.performance_monitor.get_performance_stats()
        stats.update({
            "data_points": sum(len(series.data) for series in self._data_series),
            "data_series": len(self._data_series),
            "cache_size": len(self._data_cache),
            "is_updating": self._is_updating
        })
        return stats

    # ================================
    # 内部实现方法
    # ================================

    def _convert_dataframe(self, df: pd.DataFrame) -> List[ChartSeries]:
        """将DataFrame转换为ChartSeries"""
        series_list = []

        if len(df.columns) >= 2:
            x_col = df.columns[0]

            for col in df.columns[1:]:
                data_points = []
                for index, row in df.iterrows():
                    point = ChartPoint(
                        x=row[x_col],
                        y=row[col],
                        label=f"{col}: {row[col]}"
                    )
                    data_points.append(point)

                series = ChartSeries(name=col, data=data_points)
                series_list.append(series)

        return series_list

    def _apply_theme_to_figure(self, figure: go.Figure):
        """将主题应用到Plotly图表"""
        if self.config.theme == ChartTheme.APPLE_LIGHT:
            theme_dict = AppleChartTheme.get_light_theme()
        elif self.config.theme == ChartTheme.APPLE_DARK:
            theme_dict = AppleChartTheme.get_dark_theme()
        else:
            theme_dict = AppleChartTheme.get_light_theme()

        figure.update_layout(**theme_dict["layout"])

        # 应用配置中的自定义设置
        figure.update_layout(
            title=self.config.title,
            width=self.config.width,
            height=self.config.height,
            font_family=self.config.font_family,
            font_size=self.config.font_size
        )

    def _render_to_web_view(self, figure: go.Figure):
        """将图表渲染到Web视图"""
        if not self._web_view:
            return

        # 配置Plotly
        config = {
            'displayModeBar': True,
            'displaylogo': False,
            'modeBarButtonsToRemove': ['pan2d', 'select2d', 'lasso2d'],
            'responsive': self.config.responsive,
            'doubleClick': 'reset+autosize',
            'showTips': True,
            'locale': 'zh-cn'
        }

        # 生成HTML
        html_content = figure.to_html(
            include_plotlyjs=True,
            config=config,
            div_id="chart"
        )

        # 添加自定义CSS和JavaScript
        html_content = self._inject_custom_scripts(html_content)

        # 加载到Web视图
        self._web_view.setHtml(html_content)

    def _inject_custom_scripts(self, html_content: str) -> str:
        """注入自定义脚本和样式"""
        custom_css = """
        <style>
            body {
                margin: 0;
                padding: 0;
                background: transparent;
                overflow: hidden;
            }
            .plotly-graph-div {
                height: 100vh !important;
                width: 100vw !important;
            }
            .modebar {
                background: rgba(255,255,255,0.8) !important;
                border-radius: 8px !important;
                margin: 8px !important;
            }
        </style>
        """

        custom_js = """
        <script>
            // 自定义交互事件处理
            document.addEventListener('DOMContentLoaded', function() {
                var gd = document.getElementById('chart');
                
                // 点击事件
                gd.on('plotly_click', function(data) {
                    console.log('Chart clicked:', data);
                    // 这里可以通过Qt的Web Channel与Python通信
                });
                
                // 悬停事件
                gd.on('plotly_hover', function(data) {
                    console.log('Chart hovered:', data);
                });
                
                // 缩放事件
                gd.on('plotly_relayout', function(data) {
                    console.log('Chart relayout:', data);
                });
                
                // 自适应大小
                window.addEventListener('resize', function() {
                    Plotly.Plots.resize(gd);
                });
            });
        </script>
        """

        # 在head标签前插入自定义样式和脚本
        head_end = html_content.find('</head>')
        if head_end != -1:
            html_content = (
                html_content[:head_end] +
                custom_css + custom_js +
                html_content[head_end:]
            )

        return html_content

    def _update_widget_styles(self):
        """更新控件样式"""
        # 这里可以根据主题更新各种控件的样式
        if self._toolbar:
            self._toolbar.setStyleSheet(f"""
                QFrame {{
                    background-color: {self._theme_colors['secondary_system_background']};
                    border-bottom: 1px solid {self._theme_colors['separator']};
                }}
            """)

    def _update_status(self, message: str):
        """更新状态栏消息"""
        if self._status_label:
            self._status_label.setText(message)

    def _update_performance_display(self):
        """更新性能显示"""
        if self._perf_label:
            stats = self.performance_monitor.get_performance_stats()
            fps = stats.get('current_fps', 0)
            memory = stats.get('memory_usage_mb', 0)
            self._perf_label.setText(f"FPS: {fps} | 内存: {memory:.1f}MB")

    # ================================
    # 事件处理方法
    # ================================

    def _on_data_changed(self):
        """数据变化处理"""
        if not self._is_updating:
            QTimer.singleShot(50, self.refresh)  # 延迟刷新，避免频繁更新

    def _on_update_timer(self):
        """定时更新处理"""
        if not self._is_updating:
            self.refresh()

    def _on_web_view_loaded(self, success: bool):
        """Web视图加载完成处理"""
        if success:
            self._update_status("图表加载完成")
        else:
            self._update_status("图表加载失败")

    def _show_export_menu(self):
        """显示导出菜单"""
        menu = QMenu(self)

        formats = [
            ("PNG图像", ExportFormat.PNG),
            ("JPEG图像", ExportFormat.JPEG),
            ("SVG矢量图", ExportFormat.SVG),
            ("PDF文档", ExportFormat.PDF),
            ("HTML网页", ExportFormat.HTML),
            ("JSON数据", ExportFormat.JSON)
        ]

        for name, format_type in formats:
            action = menu.addAction(name)
            action.triggered.connect(lambda checked, fmt=format_type: self._export_with_dialog(fmt))

        # 在按钮下方显示菜单
        sender = self.sender()
        if isinstance(sender, QToolButton):
            menu.exec(sender.mapToGlobal(QPoint(0, sender.height())))

    def _export_with_dialog(self, format: ExportFormat):
        """通过对话框导出"""
        extensions = {
            ExportFormat.PNG: "PNG图像 (*.png)",
            ExportFormat.JPEG: "JPEG图像 (*.jpg *.jpeg)",
            ExportFormat.SVG: "SVG矢量图 (*.svg)",
            ExportFormat.PDF: "PDF文档 (*.pdf)",
            ExportFormat.HTML: "HTML网页 (*.html)",
            ExportFormat.JSON: "JSON数据 (*.json)"
        }

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "导出图表",
            f"chart.{format.value}",
            extensions.get(format, "所有文件 (*.*)")
        )

        if filename:
            self.export_chart(filename, format)

    def _show_settings_dialog(self):
        """显示设置对话框"""
        # 这里可以实现一个图表设置对话框
        # 暂时显示一个简单的消息框
        QMessageBox.information(self, "图表设置", "图表设置功能开发中...")

    # ================================
    # Qt事件重写
    # ================================

    def resizeEvent(self, event: QResizeEvent):
        """窗口大小变化事件"""
        super().resizeEvent(event)

        # 更新图表尺寸配置
        new_size = event.size()
        self.config.width = new_size.width()
        self.config.height = new_size.height()

        # 如果启用响应式，重新渲染图表
        if self.config.responsive and self._figure:
            QTimer.singleShot(100, self.refresh)

    def showEvent(self, event):
        """显示事件"""
        super().showEvent(event)

        # 首次显示时刷新图表
        if not self._figure and self._data_series:
            QTimer.singleShot(100, self.refresh)

    def closeEvent(self, event):
        """关闭事件"""
        # 停止定时器
        self._update_timer.stop()

        # 清理资源
        if self._web_view:
            self._web_view.setHtml("")

        super().closeEvent(event)


# ================================
# 工具类和辅助函数
# ================================

class QMutexLocker:
    """上下文管理器形式的互斥锁"""
    def __init__(self, mutex: QMutex):
        self.mutex = mutex

    def __enter__(self):
        self.mutex.lock()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.mutex.unlock()


def create_sample_data(count: int = 30) -> List[ChartPoint]:
    """创建示例数据"""
    import random
    from datetime import datetime, timedelta

    data = []
    base_date = datetime.now() - timedelta(days=count)
    base_value = 70.0

    for i in range(count):
        date_val = base_date + timedelta(days=i)
        # 添加一些随机波动
        value = base_value + random.uniform(-2, 2) + (i * 0.1)  # 轻微上升趋势

        point = ChartPoint(
            x=date_val.date(),
            y=round(value, 2),
            label=f"第{i+1}天: {value:.2f}"
        )
        data.append(point)

    return data


# ================================
# 导出符号
# ================================

__all__ = [
    "BaseChart",
    "ChartConfig",
    "ChartPoint",
    "ChartSeries",
    "ChartType",
    "ChartTheme",
    "AnimationType",
    "ExportFormat",
    "AppleChartTheme",
    "ChartDataProcessor",
    "ChartPerformanceMonitor",
    "create_sample_data"
]


if __name__ == "__main__":
    # 基础测试
    app = QApplication(sys.argv)

    # 创建示例图表类
    class TestChart(BaseChart):
        def create_figure(self) -> go.Figure:
            fig = go.Figure()

            if self._data_series:
                for series in self._data_series:
                    x_vals = [point.x for point in series.data]
                    y_vals = [point.y for point in series.data]

                    fig.add_trace(go.Scatter(
                        x=x_vals,
                        y=y_vals,
                        mode='lines+markers',
                        name=series.name
                    ))

            return fig

        def process_data(self) -> List[ChartSeries]:
            return self._data_series

    # 创建测试窗口
    chart = TestChart()
    chart.setWindowTitle("图表基类测试")
    chart.resize(1000, 600)

    # 设置示例数据
    sample_data = create_sample_data(30)
    series = ChartSeries(name="体重变化", data=sample_data)
    chart.set_data([series])

    chart.show()

    sys.exit(app.exec())