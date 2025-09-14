"""
AI智能减脂监控系统 - AI预测图表组件
文件位置: src/fitness_tracker/ui/charts/prediction_chart.py

功能特性:
- AI模型预测结果可视化
- 多时间线预测展示（短期/中期/长期）
- 历史数据与预测数据对比
- 置信区间和不确定性显示
- 多种预测场景（乐观/现实/保守）
- 苹果风格的现代化设计
- 交互式数据探索功能
- 实时数据更新和动画
- 预测精度指标显示
- 目标追踪和达成预测
- 智能数据标注和洞察
- 高性能渲染和优化
"""

import sys
from typing import Dict, List, Optional, Tuple, Any, Union, Callable
from datetime import datetime, date, timedelta
from dataclasses import dataclass
from enum import Enum
import math
import numpy as np
import pandas as pd

# PyQt6 imports
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QButtonGroup, QFrame, QScrollArea, QSizePolicy, QSpacerItem,
    QToolTip, QMenu, QActionGroup, QComboBox, QCheckBox,
    QSlider, QSpinBox
)
from PyQt6.QtCore import (
    Qt, pyqtSignal, QTimer, QPropertyAnimation, QEasingCurve,
    QParallelAnimationGroup, QSequentialAnimationGroup, QRect,
    QThread, QObject, pyqtSlot, QSize
)
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QFontMetrics,
    QPalette, QPixmap, QIcon, QAction, QCursor
)

# Plotly imports
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.express as px

# 自定义模块导入
from ..styles.apple_theme import AppleTheme
from ..widgets.apple_card import AppleCard
from .chart_base import ChartBase
from ...core import (
    settings, FitnessCalculator, DataFormatter, DateTimeUtils,
    ValidationError, UIError, exception_handler
)


class PredictionType(Enum):
    """预测类型枚举"""
    WEIGHT = "weight"
    BODY_FAT = "body_fat"
    TDEE = "tdee"
    CALORIES_BURNED = "calories_burned"
    MUSCLE_MASS = "muscle_mass"
    BODY_COMPOSITION = "body_composition"


class PredictionMode(Enum):
    """预测模式枚举"""
    CONSERVATIVE = "conservative"  # 保守预测
    REALISTIC = "realistic"       # 现实预测
    OPTIMISTIC = "optimistic"     # 乐观预测


class TimeHorizon(Enum):
    """时间跨度枚举"""
    SHORT_TERM = "short_term"     # 7天
    MEDIUM_TERM = "medium_term"   # 30天
    LONG_TERM = "long_term"       # 90天


@dataclass
class PredictionData:
    """预测数据结构"""
    dates: List[date]
    values: List[float]
    confidence_upper: List[float]
    confidence_lower: List[float]
    accuracy_score: float
    model_name: str
    prediction_mode: PredictionMode
    metadata: Dict[str, Any]


@dataclass
class PredictionInsight:
    """预测洞察数据"""
    title: str
    description: str
    confidence: float
    trend: str  # "improving", "stable", "declining"
    icon: str
    color: str
    action_suggestion: Optional[str] = None


class PredictionChart(ChartBase):
    """
    AI预测图表组件

    提供多种AI预测结果的可视化展示，包括体重预测、体脂率预测等
    """

    # 信号定义
    prediction_updated = pyqtSignal(str, dict)  # 预测类型, 数据
    time_horizon_changed = pyqtSignal(str)      # 时间跨度变更
    mode_changed = pyqtSignal(str)              # 模式变更
    target_reached_predicted = pyqtSignal(str, date)  # 目标达成预测
    insight_clicked = pyqtSignal(dict)          # 洞察点击

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PredictionChart")

        # 数据存储
        self._prediction_data: Dict[str, PredictionData] = {}
        self._historical_data: Dict[str, List[Tuple[date, float]]] = {}
        self._target_values: Dict[str, float] = {}
        self._current_prediction_type = PredictionType.WEIGHT
        self._current_time_horizon = TimeHorizon.MEDIUM_TERM
        self._current_mode = PredictionMode.REALISTIC

        # 显示设置
        self._show_confidence_interval = True
        self._show_historical_data = True
        self._show_target_line = True
        self._show_insights = True

        # 动画系统
        self._animations_enabled = True
        self._update_animation: Optional[QPropertyAnimation] = None

        # 初始化UI
        self._setup_ui()
        self._setup_chart()
        self._apply_apple_style()

        # 设置定时器用于定期数据更新
        self._update_timer = QTimer()
        self._update_timer.timeout.connect(self._periodic_update)
        self._update_timer.start(60000)  # 每分钟检查一次

    def _setup_ui(self):
        """设置用户界面"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # 标题和控制栏
        self._create_header()

        # 主图表容器
        self._create_chart_container()

        # 洞察面板
        self._create_insights_panel()

        # 底部控制面板
        self._create_bottom_controls()

    def _create_header(self):
        """创建标题栏"""
        header_card = AppleCard(self)
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(20, 16, 20, 16)

        # 标题
        title_label = QLabel("AI预测分析")
        title_label.setFont(AppleTheme.font(18, AppleTheme.FontWeight.SEMIBOLD))
        title_label.setStyleSheet(f"color: {AppleTheme.Colors.LABEL_PRIMARY};")
        header_layout.addWidget(title_label)

        header_layout.addStretch()

        # 预测类型选择
        type_combo = QComboBox()
        type_combo.addItems([
            "体重预测", "体脂率预测", "TDEE预测",
            "热量消耗", "肌肉量", "身体成分"
        ])
        type_combo.setCurrentIndex(0)
        type_combo.currentTextChanged.connect(self._on_prediction_type_changed)
        AppleTheme.style_combo_box(type_combo)
        header_layout.addWidget(type_combo)

        # 时间跨度按钮组
        time_group = QButtonGroup(self)
        time_layout = QHBoxLayout()
        time_layout.setSpacing(8)

        for i, (horizon, text) in enumerate([
            (TimeHorizon.SHORT_TERM, "7天"),
            (TimeHorizon.MEDIUM_TERM, "30天"),
            (TimeHorizon.LONG_TERM, "90天")
        ]):
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setChecked(i == 1)  # 默认选择30天
            btn.clicked.connect(lambda checked, h=horizon: self._set_time_horizon(h))
            AppleTheme.style_button(btn, AppleTheme.ButtonStyle.SEGMENTED)
            time_group.addButton(btn, i)
            time_layout.addWidget(btn)

        time_widget = QWidget()
        time_widget.setLayout(time_layout)
        header_layout.addWidget(time_widget)

        # 模式选择
        mode_combo = QComboBox()
        mode_combo.addItems(["保守预测", "现实预测", "乐观预测"])
        mode_combo.setCurrentIndex(1)  # 默认现实预测
        mode_combo.currentTextChanged.connect(self._on_prediction_mode_changed)
        AppleTheme.style_combo_box(mode_combo)
        header_layout.addWidget(mode_combo)

        self.layout().addWidget(header_card)

    def _create_chart_container(self):
        """创建图表容器"""
        # 主图表卡片
        self._chart_card = AppleCard(self)
        self._chart_card.setMinimumHeight(400)

        chart_layout = QVBoxLayout(self._chart_card)
        chart_layout.setContentsMargins(20, 20, 20, 20)

        # 图表标题栏
        chart_title_layout = QHBoxLayout()

        self._chart_title = QLabel("体重预测趋势")
        self._chart_title.setFont(AppleTheme.font(16, AppleTheme.FontWeight.MEDIUM))
        self._chart_title.setStyleSheet(f"color: {AppleTheme.Colors.LABEL_PRIMARY};")
        chart_title_layout.addWidget(self._chart_title)

        chart_title_layout.addStretch()

        # 精度指标
        self._accuracy_label = QLabel("预测精度: 94.2%")
        self._accuracy_label.setFont(AppleTheme.font(13))
        self._accuracy_label.setStyleSheet(f"color: {AppleTheme.Colors.SYSTEM_GREEN};")
        chart_title_layout.addWidget(self._accuracy_label)

        chart_layout.addLayout(chart_title_layout)

        # 图表容器
        self._chart_container = QWidget()
        self._chart_container.setMinimumHeight(320)
        chart_layout.addWidget(self._chart_container)

        # 图例和选项
        legend_layout = QHBoxLayout()

        # 显示选项复选框
        options = [
            ("历史数据", self._show_historical_data, self._toggle_historical_data),
            ("置信区间", self._show_confidence_interval, self._toggle_confidence_interval),
            ("目标线", self._show_target_line, self._toggle_target_line)
        ]

        for text, checked, callback in options:
            checkbox = QCheckBox(text)
            checkbox.setChecked(checked)
            checkbox.toggled.connect(callback)
            AppleTheme.style_checkbox(checkbox)
            legend_layout.addWidget(checkbox)

        legend_layout.addStretch()

        # 导出按钮
        export_btn = QPushButton("导出数据")
        export_btn.clicked.connect(self._export_prediction_data)
        AppleTheme.style_button(export_btn, AppleTheme.ButtonStyle.SECONDARY)
        legend_layout.addWidget(export_btn)

        chart_layout.addLayout(legend_layout)

        self.layout().addWidget(self._chart_card)

    def _create_insights_panel(self):
        """创建洞察面板"""
        insights_card = AppleCard(self)
        insights_layout = QVBoxLayout(insights_card)
        insights_layout.setContentsMargins(20, 16, 20, 16)

        # 标题
        insights_title = QLabel("🔮 AI洞察")
        insights_title.setFont(AppleTheme.font(15, AppleTheme.FontWeight.MEDIUM))
        insights_title.setStyleSheet(f"color: {AppleTheme.Colors.LABEL_PRIMARY};")
        insights_layout.addWidget(insights_title)

        # 洞察内容滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setMaximumHeight(150)
        AppleTheme.style_scroll_area(scroll_area)

        self._insights_container = QWidget()
        self._insights_layout = QVBoxLayout(self._insights_container)
        self._insights_layout.setContentsMargins(0, 0, 0, 0)
        self._insights_layout.setSpacing(8)

        scroll_area.setWidget(self._insights_container)
        insights_layout.addWidget(scroll_area)

        self.layout().addWidget(insights_card)

    def _create_bottom_controls(self):
        """创建底部控制面板"""
        controls_card = AppleCard(self)
        controls_layout = QHBoxLayout(controls_card)
        controls_layout.setContentsMargins(20, 12, 20, 12)

        # 刷新按钮
        refresh_btn = QPushButton("🔄 刷新预测")
        refresh_btn.clicked.connect(self._refresh_predictions)
        AppleTheme.style_button(refresh_btn, AppleTheme.ButtonStyle.SECONDARY)
        controls_layout.addWidget(refresh_btn)

        controls_layout.addStretch()

        # 预测设置
        settings_btn = QPushButton("⚙️ 预测设置")
        settings_btn.clicked.connect(self._show_prediction_settings)
        AppleTheme.style_button(settings_btn, AppleTheme.ButtonStyle.SECONDARY)
        controls_layout.addWidget(settings_btn)

        # 帮助按钮
        help_btn = QPushButton("❓ 帮助")
        help_btn.clicked.connect(self._show_help)
        AppleTheme.style_button(help_btn, AppleTheme.ButtonStyle.SECONDARY)
        controls_layout.addWidget(help_btn)

        self.layout().addWidget(controls_card)

    def _setup_chart(self):
        """设置图表"""
        # 创建图表实例
        self._figure = make_subplots(
            rows=1, cols=1,
            subplot_titles=[],
            specs=[[{"secondary_y": False}]]
        )

        # 应用苹果风格主题
        self._figure.update_layout(
            template="plotly_white",
            font=dict(
                family="SF Pro Display, -apple-system, BlinkMacSystemFont, sans-serif",
                size=13,
                color=AppleTheme.Colors.LABEL_PRIMARY
            ),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=40, r=40, t=40, b=40),
            height=320,
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            ),
            hovermode="x unified",
            dragmode="pan"
        )

        # 更新坐标轴样式
        self._figure.update_xaxes(
            showgrid=True,
            gridwidth=1,
            gridcolor=AppleTheme.Colors.SEPARATOR,
            showline=True,
            linewidth=1,
            linecolor=AppleTheme.Colors.SEPARATOR,
            tickfont=dict(size=12, color=AppleTheme.Colors.LABEL_SECONDARY)
        )

        self._figure.update_yaxes(
            showgrid=True,
            gridwidth=1,
            gridcolor=AppleTheme.Colors.SEPARATOR,
            showline=True,
            linewidth=1,
            linecolor=AppleTheme.Colors.SEPARATOR,
            tickfont=dict(size=12, color=AppleTheme.Colors.LABEL_SECONDARY)
        )

        # 将Plotly图表嵌入到Qt容器中
        self._embed_plotly_chart()

    def _embed_plotly_chart(self):
        """将Plotly图表嵌入Qt容器"""
        try:
            from PyQt6.QtWebEngineWidgets import QWebEngineView

            self._web_view = QWebEngineView(self._chart_container)

            # 设置图表容器布局
            container_layout = QVBoxLayout(self._chart_container)
            container_layout.setContentsMargins(0, 0, 0, 0)
            container_layout.addWidget(self._web_view)

            # 初始化显示空图表
            self._update_chart_display()

        except ImportError:
            # 如果没有WebEngine，使用静态图像
            self._setup_static_chart()

    def _setup_static_chart(self):
        """设置静态图表（备用方案）"""
        # 使用matplotlib作为备用
        try:
            import matplotlib.pyplot as plt
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg

            self._figure_canvas = FigureCanvasQTAgg(plt.figure(figsize=(10, 6)))

            container_layout = QVBoxLayout(self._chart_container)
            container_layout.setContentsMargins(0, 0, 0, 0)
            container_layout.addWidget(self._figure_canvas)

        except ImportError:
            # 最后的备用方案：显示占位符
            placeholder = QLabel("图表功能需要安装额外依赖")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            placeholder.setStyleSheet(f"""
                QLabel {{
                    color: {AppleTheme.Colors.LABEL_SECONDARY};
                    font-size: 14px;
                    background-color: {AppleTheme.Colors.SYSTEM_GRAY6};
                    border-radius: 8px;
                    padding: 40px;
                }}
            """)

            container_layout = QVBoxLayout(self._chart_container)
            container_layout.setContentsMargins(0, 0, 0, 0)
            container_layout.addWidget(placeholder)

    def set_prediction_data(
        self,
        prediction_type: PredictionType,
        data: PredictionData
    ):
        """
        设置预测数据

        Args:
            prediction_type: 预测类型
            data: 预测数据
        """
        self._prediction_data[prediction_type.value] = data

        if prediction_type == self._current_prediction_type:
            self._update_chart()
            self._update_insights()

        # 发送信号
        self.prediction_updated.emit(prediction_type.value, data.__dict__)

    def set_historical_data(
        self,
        data_type: str,
        data: List[Tuple[date, float]]
    ):
        """
        设置历史数据

        Args:
            data_type: 数据类型
            data: 历史数据列表 [(日期, 值), ...]
        """
        self._historical_data[data_type] = data

        if data_type == self._current_prediction_type.value:
            self._update_chart()

    def set_target_value(self, data_type: str, target: float):
        """
        设置目标值

        Args:
            data_type: 数据类型
            target: 目标值
        """
        self._target_values[data_type] = target

        if data_type == self._current_prediction_type.value:
            self._update_chart()
            self._check_target_achievement()

    def _update_chart(self):
        """更新图表显示"""
        if not hasattr(self, '_figure'):
            return

        # 清除现有数据
        self._figure.data = []

        current_type = self._current_prediction_type.value

        # 添加历史数据
        if self._show_historical_data and current_type in self._historical_data:
            self._add_historical_trace()

        # 添加预测数据
        if current_type in self._prediction_data:
            self._add_prediction_trace()

        # 添加目标线
        if self._show_target_line and current_type in self._target_values:
            self._add_target_line()

        # 更新图表标题和标签
        self._update_chart_labels()

        # 刷新显示
        self._update_chart_display()

    def _add_historical_trace(self):
        """添加历史数据轨迹"""
        current_type = self._current_prediction_type.value
        historical_data = self._historical_data[current_type]

        if not historical_data:
            return

        dates = [item[0] for item in historical_data]
        values = [item[1] for item in historical_data]

        # 获取单位
        unit = self._get_unit_for_type(current_type)

        self._figure.add_trace(go.Scatter(
            x=dates,
            y=values,
            mode='lines+markers',
            name='历史数据',
            line=dict(
                color=AppleTheme.Colors.SYSTEM_BLUE,
                width=2
            ),
            marker=dict(
                size=4,
                color=AppleTheme.Colors.SYSTEM_BLUE
            ),
            hovertemplate=f'<b>历史数据</b><br>日期: %{{x}}<br>数值: %{{y}}{unit}<extra></extra>'
        ))

    def _add_prediction_trace(self):
        """添加预测数据轨迹"""
        current_type = self._current_prediction_type.value
        prediction_data = self._prediction_data[current_type]

        # 获取单位
        unit = self._get_unit_for_type(current_type)

        # 预测线
        self._figure.add_trace(go.Scatter(
            x=prediction_data.dates,
            y=prediction_data.values,
            mode='lines+markers',
            name=f'{prediction_data.prediction_mode.value}预测',
            line=dict(
                color=AppleTheme.Colors.SYSTEM_GREEN,
                width=3,
                dash='solid'
            ),
            marker=dict(
                size=5,
                color=AppleTheme.Colors.SYSTEM_GREEN,
                symbol='circle'
            ),
            hovertemplate=f'<b>预测数据</b><br>日期: %{{x}}<br>预测值: %{{y}}{unit}<br>模型: {prediction_data.model_name}<extra></extra>'
        ))

        # 置信区间
        if self._show_confidence_interval:
            # 上边界
            self._figure.add_trace(go.Scatter(
                x=prediction_data.dates,
                y=prediction_data.confidence_upper,
                mode='lines',
                name='置信区间上限',
                line=dict(
                    color='rgba(52, 199, 89, 0.3)',
                    width=0
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

            # 下边界（填充区域）
            self._figure.add_trace(go.Scatter(
                x=prediction_data.dates,
                y=prediction_data.confidence_lower,
                mode='lines',
                name='置信区间',
                line=dict(
                    color='rgba(52, 199, 89, 0.3)',
                    width=0
                ),
                fill='tonexty',
                fillcolor='rgba(52, 199, 89, 0.2)',
                hovertemplate=f'<b>置信区间</b><br>日期: %{{x}}<br>下限: %{{y}}{unit}<extra></extra>'
            ))

    def _add_target_line(self):
        """添加目标线"""
        current_type = self._current_prediction_type.value
        target_value = self._target_values[current_type]

        # 获取日期范围
        if current_type in self._prediction_data:
            dates = self._prediction_data[current_type].dates
            x_range = [dates[0], dates[-1]]
        elif current_type in self._historical_data:
            historical_dates = [item[0] for item in self._historical_data[current_type]]
            x_range = [historical_dates[0], historical_dates[-1]]
        else:
            return

        # 获取单位
        unit = self._get_unit_for_type(current_type)

        self._figure.add_trace(go.Scatter(
            x=x_range,
            y=[target_value, target_value],
            mode='lines',
            name='目标值',
            line=dict(
                color=AppleTheme.Colors.SYSTEM_ORANGE,
                width=2,
                dash='dash'
            ),
            hovertemplate=f'<b>目标值</b><br>数值: {target_value}{unit}<extra></extra>'
        ))

    def _get_unit_for_type(self, data_type: str) -> str:
        """获取数据类型对应的单位"""
        units = {
            "weight": "kg",
            "body_fat": "%",
            "tdee": "kcal",
            "calories_burned": "kcal",
            "muscle_mass": "kg",
            "body_composition": "%"
        }
        return units.get(data_type, "")

    def _update_chart_labels(self):
        """更新图表标签"""
        current_type = self._current_prediction_type.value

        # 标题映射
        titles = {
            "weight": "体重预测趋势",
            "body_fat": "体脂率预测趋势",
            "tdee": "TDEE预测趋势",
            "calories_burned": "热量消耗预测",
            "muscle_mass": "肌肉量预测趋势",
            "body_composition": "身体成分预测"
        }

        title = titles.get(current_type, "预测趋势")
        self._chart_title.setText(title)

        # Y轴标签
        y_labels = {
            "weight": "体重 (kg)",
            "body_fat": "体脂率 (%)",
            "tdee": "TDEE (kcal)",
            "calories_burned": "热量消耗 (kcal)",
            "muscle_mass": "肌肉量 (kg)",
            "body_composition": "身体成分 (%)"
        }

        y_label = y_labels.get(current_type, "数值")

        self._figure.update_yaxes(title_text=y_label)
        self._figure.update_xaxes(title_text="日期")

        # 更新精度标签
        if current_type in self._prediction_data:
            accuracy = self._prediction_data[current_type].accuracy_score
            self._accuracy_label.setText(f"预测精度: {accuracy:.1f}%")

            # 根据精度设置颜色
            if accuracy >= 90:
                color = AppleTheme.Colors.SYSTEM_GREEN
            elif accuracy >= 80:
                color = AppleTheme.Colors.SYSTEM_ORANGE
            else:
                color = AppleTheme.Colors.SYSTEM_RED

            self._accuracy_label.setStyleSheet(f"color: {color};")

    def _update_chart_display(self):
        """更新图表显示"""
        if hasattr(self, '_web_view'):
            # 生成HTML
            html = self._figure.to_html(
                include_plotlyjs='cdn',
                div_id='prediction-chart',
                config={
                    'displayModeBar': False,
                    'responsive': True,
                    'doubleClick': 'reset',
                    'scrollZoom': True,
                    'showTips': True
                }
            )

            # 添加自定义CSS
            html = html.replace('<head>', f'''
                <head>
                <style>
                    body {{ 
                        margin: 0; 
                        padding: 8px;
                        font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', sans-serif;
                        background: transparent;
                    }}
                    .js-plotly-plot {{ 
                        border-radius: 8px;
                    }}
                </style>
            ''')

            self._web_view.setHtml(html)

        elif hasattr(self, '_figure_canvas'):
            # 使用matplotlib更新
            self._update_matplotlib_chart()

    def _update_matplotlib_chart(self):
        """更新matplotlib图表"""
        try:
            import matplotlib.pyplot as plt

            fig = self._figure_canvas.figure
            fig.clear()
            ax = fig.add_subplot(111)

            current_type = self._current_prediction_type.value

            # 绘制历史数据
            if self._show_historical_data and current_type in self._historical_data:
                historical_data = self._historical_data[current_type]
                dates = [item[0] for item in historical_data]
                values = [item[1] for item in historical_data]

                ax.plot(dates, values, 'o-', color='#007AFF', label='历史数据', linewidth=2)

            # 绘制预测数据
            if current_type in self._prediction_data:
                pred_data = self._prediction_data[current_type]
                ax.plot(pred_data.dates, pred_data.values, 'o-',
                       color='#34C759', label='预测数据', linewidth=3)

                # 置信区间
                if self._show_confidence_interval:
                    ax.fill_between(pred_data.dates,
                                   pred_data.confidence_lower,
                                   pred_data.confidence_upper,
                                   alpha=0.2, color='#34C759', label='置信区间')

            # 目标线
            if self._show_target_line and current_type in self._target_values:
                target = self._target_values[current_type]
                ax.axhline(y=target, color='#FF9500', linestyle='--',
                          linewidth=2, label='目标值')

            ax.legend()
            ax.grid(True, alpha=0.3)
            ax.set_title(f"{current_type}预测趋势")

            self._figure_canvas.draw()

        except Exception as e:
            print(f"matplotlib图表更新失败: {e}")

    def _update_insights(self):
        """更新洞察面板"""
        # 清除现有洞察
        for i in reversed(range(self._insights_layout.count())):
            self._insights_layout.itemAt(i).widget().setParent(None)

        current_type = self._current_prediction_type.value

        if current_type not in self._prediction_data:
            return

        prediction_data = self._prediction_data[current_type]
        insights = self._generate_insights(prediction_data)

        for insight in insights:
            self._add_insight_widget(insight)

    def _generate_insights(self, prediction_data: PredictionData) -> List[PredictionInsight]:
        """生成AI洞察"""
        insights = []

        # 趋势分析
        values = prediction_data.values
        if len(values) >= 2:
            trend_value = values[-1] - values[0]
            trend_percent = (trend_value / values[0]) * 100

            if abs(trend_percent) < 1:
                trend = "stable"
                trend_text = "保持稳定"
                icon = "📊"
                color = AppleTheme.Colors.SYSTEM_BLUE
            elif trend_percent > 0:
                trend = "improving" if prediction_data.prediction_type == PredictionType.WEIGHT else "declining"
                trend_text = f"呈上升趋势 (+{abs(trend_percent):.1f}%)"
                icon = "📈"
                color = AppleTheme.Colors.SYSTEM_GREEN if trend == "improving" else AppleTheme.Colors.SYSTEM_RED
            else:
                trend = "declining" if prediction_data.prediction_type == PredictionType.WEIGHT else "improving"
                trend_text = f"呈下降趋势 ({trend_percent:.1f}%)"
                icon = "📉"
                color = AppleTheme.Colors.SYSTEM_RED if trend == "declining" else AppleTheme.Colors.SYSTEM_GREEN

            insights.append(PredictionInsight(
                title="趋势分析",
                description=f"根据AI模型分析，您的数据{trend_text}",
                confidence=prediction_data.accuracy_score,
                trend=trend,
                icon=icon,
                color=color
            ))

        # 达成时间预测
        current_type = self._current_prediction_type.value
        if current_type in self._target_values:
            target = self._target_values[current_type]
            achievement_date = self._predict_target_achievement(target, prediction_data)

            if achievement_date:
                days_to_target = (achievement_date - date.today()).days

                if days_to_target > 0:
                    insights.append(PredictionInsight(
                        title="目标达成预测",
                        description=f"预计在 {days_to_target} 天后达成目标",
                        confidence=prediction_data.accuracy_score * 0.9,  # 略微降低置信度
                        trend="improving",
                        icon="🎯",
                        color=AppleTheme.Colors.SYSTEM_GREEN,
                        action_suggestion="保持当前节奏继续努力"
                    ))
                else:
                    insights.append(PredictionInsight(
                        title="目标达成预测",
                        description="恭喜！您已经达到或超越了目标",
                        confidence=95.0,
                        trend="improving",
                        icon="🎉",
                        color=AppleTheme.Colors.SYSTEM_GREEN,
                        action_suggestion="考虑设定新的挑战目标"
                    ))

        # 模型质量评估
        if prediction_data.accuracy_score < 85:
            insights.append(PredictionInsight(
                title="数据质量提醒",
                description="预测精度偏低，建议增加数据记录频率",
                confidence=prediction_data.accuracy_score,
                trend="stable",
                icon="⚠️",
                color=AppleTheme.Colors.SYSTEM_ORANGE,
                action_suggestion="连续记录更多天数据以提高精度"
            ))

        return insights

    def _predict_target_achievement(
        self,
        target: float,
        prediction_data: PredictionData
    ) -> Optional[date]:
        """预测目标达成日期"""
        values = prediction_data.values
        dates = prediction_data.dates

        # 简单线性插值预测
        for i, value in enumerate(values):
            if len(values) > i + 1:
                next_value = values[i + 1]

                # 检查目标值是否在这两个点之间
                if (value <= target <= next_value) or (next_value <= target <= value):
                    # 线性插值计算日期
                    ratio = (target - value) / (next_value - value) if next_value != value else 0
                    days_diff = (dates[i + 1] - dates[i]).days
                    target_date = dates[i] + timedelta(days=int(days_diff * ratio))
                    return target_date

        return None

    def _add_insight_widget(self, insight: PredictionInsight):
        """添加洞察小部件"""
        insight_widget = QWidget()
        insight_widget.setStyleSheet(f"""
            QWidget {{
                background-color: rgba(255, 255, 255, 0.8);
                border: 1px solid {AppleTheme.Colors.SEPARATOR};
                border-radius: 8px;
                padding: 12px;
            }}
            QWidget:hover {{
                background-color: rgba(255, 255, 255, 1.0);
                border-color: {insight.color};
            }}
        """)
        insight_widget.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        layout = QHBoxLayout(insight_widget)
        layout.setContentsMargins(8, 8, 8, 8)

        # 图标
        icon_label = QLabel(insight.icon)
        icon_label.setFont(AppleTheme.font(16))
        layout.addWidget(icon_label)

        # 内容
        content_layout = QVBoxLayout()
        content_layout.setSpacing(4)

        # 标题
        title_label = QLabel(insight.title)
        title_label.setFont(AppleTheme.font(13, AppleTheme.FontWeight.MEDIUM))
        title_label.setStyleSheet(f"color: {AppleTheme.Colors.LABEL_PRIMARY};")
        content_layout.addWidget(title_label)

        # 描述
        desc_label = QLabel(insight.description)
        desc_label.setFont(AppleTheme.font(11))
        desc_label.setStyleSheet(f"color: {AppleTheme.Colors.LABEL_SECONDARY};")
        desc_label.setWordWrap(True)
        content_layout.addWidget(desc_label)

        layout.addLayout(content_layout)

        # 置信度
        confidence_label = QLabel(f"{insight.confidence:.0f}%")
        confidence_label.setFont(AppleTheme.font(11, AppleTheme.FontWeight.MEDIUM))
        confidence_label.setStyleSheet(f"color: {insight.color};")
        layout.addWidget(confidence_label)

        # 添加点击事件
        def on_click():
            self.insight_clicked.emit(insight.__dict__)

        insight_widget.mousePressEvent = lambda e: on_click()

        self._insights_layout.addWidget(insight_widget)

    @pyqtSlot(str)
    def _on_prediction_type_changed(self, text: str):
        """预测类型变更处理"""
        type_mapping = {
            "体重预测": PredictionType.WEIGHT,
            "体脂率预测": PredictionType.BODY_FAT,
            "TDEE预测": PredictionType.TDEE,
            "热量消耗": PredictionType.CALORIES_BURNED,
            "肌肉量": PredictionType.MUSCLE_MASS,
            "身体成分": PredictionType.BODY_COMPOSITION
        }

        new_type = type_mapping.get(text, PredictionType.WEIGHT)
        if new_type != self._current_prediction_type:
            self._current_prediction_type = new_type
            self._update_chart()
            self._update_insights()

    @pyqtSlot(str)
    def _on_prediction_mode_changed(self, text: str):
        """预测模式变更处理"""
        mode_mapping = {
            "保守预测": PredictionMode.CONSERVATIVE,
            "现实预测": PredictionMode.REALISTIC,
            "乐观预测": PredictionMode.OPTIMISTIC
        }

        new_mode = mode_mapping.get(text, PredictionMode.REALISTIC)
        if new_mode != self._current_mode:
            self._current_mode = new_mode
            self.mode_changed.emit(new_mode.value)
            # 触发重新预测
            self._refresh_predictions()

    def _set_time_horizon(self, horizon: TimeHorizon):
        """设置时间跨度"""
        if horizon != self._current_time_horizon:
            self._current_time_horizon = horizon
            self.time_horizon_changed.emit(horizon.value)
            # 触发重新预测
            self._refresh_predictions()

    def _toggle_historical_data(self, checked: bool):
        """切换历史数据显示"""
        self._show_historical_data = checked
        self._update_chart()

    def _toggle_confidence_interval(self, checked: bool):
        """切换置信区间显示"""
        self._show_confidence_interval = checked
        self._update_chart()

    def _toggle_target_line(self, checked: bool):
        """切换目标线显示"""
        self._show_target_line = checked
        self._update_chart()

    def _refresh_predictions(self):
        """刷新预测数据"""
        # 这里应该调用AI服务重新生成预测
        # 现在先生成模拟数据
        self._generate_sample_prediction()

    def _generate_sample_prediction(self):
        """生成示例预测数据（用于演示）"""
        import random

        current_type = self._current_prediction_type

        # 生成日期范围
        horizon_days = {
            TimeHorizon.SHORT_TERM: 7,
            TimeHorizon.MEDIUM_TERM: 30,
            TimeHorizon.LONG_TERM: 90
        }

        days = horizon_days[self._current_time_horizon]
        dates = [date.today() + timedelta(days=i) for i in range(1, days + 1)]

        # 生成模拟预测值
        base_values = {
            PredictionType.WEIGHT: 70.0,
            PredictionType.BODY_FAT: 15.0,
            PredictionType.TDEE: 2200.0,
            PredictionType.CALORIES_BURNED: 300.0,
            PredictionType.MUSCLE_MASS: 55.0,
            PredictionType.BODY_COMPOSITION: 25.0
        }

        base_value = base_values[current_type]

        # 生成趋势数据
        trend_factor = {
            PredictionMode.CONSERVATIVE: 0.5,
            PredictionMode.REALISTIC: 1.0,
            PredictionMode.OPTIMISTIC: 1.5
        }[self._current_mode]

        values = []
        confidence_upper = []
        confidence_lower = []

        for i, _ in enumerate(dates):
            # 生成基础趋势
            if current_type == PredictionType.WEIGHT:
                # 体重下降趋势
                trend_value = base_value - (i * 0.1 * trend_factor)
            else:
                # 其他指标改善趋势
                trend_value = base_value + (i * 0.05 * trend_factor)

            # 添加随机噪声
            noise = random.uniform(-0.5, 0.5)
            predicted_value = trend_value + noise

            values.append(predicted_value)

            # 置信区间
            confidence_range = predicted_value * 0.05  # 5%的置信区间
            confidence_upper.append(predicted_value + confidence_range)
            confidence_lower.append(predicted_value - confidence_range)

        # 创建预测数据
        prediction_data = PredictionData(
            dates=dates,
            values=values,
            confidence_upper=confidence_upper,
            confidence_lower=confidence_lower,
            accuracy_score=random.uniform(85, 98),
            model_name="XGBoost Ensemble",
            prediction_mode=self._current_mode,
            metadata={
                "features_used": ["历史数据", "运动记录", "饮食记录", "睡眠数据"],
                "training_samples": random.randint(500, 1500),
                "model_version": "2.1.0"
            }
        )

        self.set_prediction_data(current_type, prediction_data)

    def _export_prediction_data(self):
        """导出预测数据"""
        try:
            current_type = self._current_prediction_type.value

            if current_type not in self._prediction_data:
                return

            data = self._prediction_data[current_type]

            # 创建DataFrame
            df = pd.DataFrame({
                '日期': data.dates,
                '预测值': data.values,
                '置信区间上限': data.confidence_upper,
                '置信区间下限': data.confidence_lower
            })

            # 保存到文件
            filename = f"{current_type}_prediction_{date.today()}.csv"
            file_path = settings.data_dir / "exports" / filename

            # 确保目录存在
            file_path.parent.mkdir(parents=True, exist_ok=True)

            df.to_csv(file_path, index=False, encoding='utf-8-sig')

            # 显示成功消息
            self._show_export_success(str(file_path))

        except Exception as e:
            print(f"导出失败: {e}")

    def _show_export_success(self, file_path: str):
        """显示导出成功消息"""
        # 这里可以显示一个临时提示
        QToolTip.showText(
            self.mapToGlobal(self.rect().center()),
            f"数据已导出到: {file_path}",
            self,
            self.rect(),
            3000
        )

    def _show_prediction_settings(self):
        """显示预测设置对话框"""
        # 这里应该打开设置对话框
        pass

    def _show_help(self):
        """显示帮助信息"""
        # 这里应该显示帮助对话框
        pass

    def _periodic_update(self):
        """定期更新"""
        # 检查是否需要更新预测
        if self._should_refresh_prediction():
            self._refresh_predictions()

    def _should_refresh_prediction(self) -> bool:
        """判断是否需要刷新预测"""
        # 简单的刷新逻辑：每小时刷新一次
        return True  # 临时返回True用于演示

    def _check_target_achievement(self):
        """检查目标达成情况"""
        current_type = self._current_prediction_type.value

        if (current_type in self._prediction_data and
            current_type in self._target_values):

            prediction_data = self._prediction_data[current_type]
            target = self._target_values[current_type]

            # 预测目标达成日期
            achievement_date = self._predict_target_achievement(target, prediction_data)

            if achievement_date:
                self.target_reached_predicted.emit(current_type, achievement_date)

    def _apply_apple_style(self):
        """应用苹果风格样式"""
        self.setStyleSheet(f"""
            PredictionChart {{
                background-color: {AppleTheme.Colors.SYSTEM_BACKGROUND};
            }}
        """)

    def get_current_prediction_data(self) -> Optional[PredictionData]:
        """获取当前显示的预测数据"""
        current_type = self._current_prediction_type.value
        return self._prediction_data.get(current_type)

    def get_prediction_summary(self) -> Dict[str, Any]:
        """获取预测摘要"""
        summary = {
            "current_type": self._current_prediction_type.value,
            "time_horizon": self._current_time_horizon.value,
            "mode": self._current_mode.value,
            "has_data": len(self._prediction_data) > 0,
            "accuracy_scores": {}
        }

        for pred_type, data in self._prediction_data.items():
            summary["accuracy_scores"][pred_type] = data.accuracy_score

        return summary


if __name__ == "__main__":
    from PyQt6.QtWidgets import QApplication
    import sys

    app = QApplication(sys.argv)

    # 创建预测图表
    chart = PredictionChart()
    chart.show()

    # 生成示例数据进行测试
    chart._generate_sample_prediction()

    sys.exit(app.exec())