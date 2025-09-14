"""
AI智能减脂监控系统 - 营养数据可视化图表组件
文件位置: src/fitness_tracker/ui/charts/nutrition_chart.py

功能特性:
- 营养数据多维度可视化展示
- 宏量营养素分配饼图（蛋白质/碳水/脂肪）
- 每日营养摄入趋势线图
- 营养目标达成度环形进度图
- 维生素和矿物质摄入雷达图
- 营养时间分布图（早中晚餐分析）
- 营养质量评分可视化
- 食物类别营养贡献分析
- 与推荐摄入量对比展示
- 营养缺口和过量提醒系统
- 苹果风格交互式设计
- 多时间维度分析（日/周/月）
- 实时数据更新和动画效果
"""

import sys
import json
import math
from datetime import datetime, date, timedelta
from typing import Dict, List, Tuple, Any, Optional, Union, Callable
from dataclasses import dataclass, field
from enum import Enum

# Qt相关导入
from PyQt6.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve,
    QParallelAnimationGroup, pyqtSignal, QObject, QThread
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QButtonGroup, QFrame,
    QScrollArea, QSizePolicy, QSpacerItem
)
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPixmap
from PyQt6.QtWebEngineWidgets import QWebEngineView

# 图表库导入
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.io as pio

# 数据处理导入
import pandas as pd
import numpy as np

# 项目模块导入
from ..styles.apple_theme import AppleTheme
from ..styles.colors import AppleColors
from ..widgets.apple_card import AppleCard
from ..widgets.progress_ring import ProgressRing
from ..widgets.metric_display import MetricDisplay
from ...core.config import settings
from ...core.constants import NutritionConstants, TimeConstants
from ...core.utils import DataFormatter, DateTimeUtils, StatsUtils
from ...core.exceptions import UIError, ValidationError
from ...services.nutrition_service import NutritionService


# ================================
# 营养图表类型和配置
# ================================

class NutritionChartType(Enum):
    """营养图表类型"""
    MACRO_PIE = "macro_pie"                    # 宏量营养素饼图
    TREND_LINE = "trend_line"                  # 趋势线图
    PROGRESS_RING = "progress_ring"            # 进度环形图
    RADAR_CHART = "radar_chart"                # 雷达图
    TIME_DISTRIBUTION = "time_distribution"    # 时间分布图
    QUALITY_SCORE = "quality_score"           # 质量评分图
    FOOD_CATEGORY = "food_category"           # 食物类别图
    COMPARISON_BAR = "comparison_bar"         # 对比柱状图
    DEFICIENCY_ALERT = "deficiency_alert"     # 缺口提醒图


class TimeRange(Enum):
    """时间范围"""
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


class MealTime(Enum):
    """用餐时间"""
    BREAKFAST = "breakfast"
    MORNING_SNACK = "morning_snack"
    LUNCH = "lunch"
    AFTERNOON_SNACK = "afternoon_snack"
    DINNER = "dinner"
    EVENING_SNACK = "evening_snack"


@dataclass
class NutritionData:
    """营养数据结构"""
    date: date
    meal_time: MealTime
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float = 0.0
    sugar_g: float = 0.0
    sodium_mg: float = 0.0

    # 维生素 (mg或μg)
    vitamin_a_mcg: float = 0.0
    vitamin_c_mg: float = 0.0
    vitamin_d_mcg: float = 0.0
    vitamin_e_mg: float = 0.0
    vitamin_k_mcg: float = 0.0
    thiamin_mg: float = 0.0
    riboflavin_mg: float = 0.0
    niacin_mg: float = 0.0
    vitamin_b6_mg: float = 0.0
    folate_mcg: float = 0.0
    vitamin_b12_mcg: float = 0.0

    # 矿物质 (mg)
    calcium_mg: float = 0.0
    iron_mg: float = 0.0
    magnesium_mg: float = 0.0
    phosphorus_mg: float = 0.0
    potassium_mg: float = 0.0
    zinc_mg: float = 0.0

    # 食物类别
    food_categories: List[str] = field(default_factory=list)

    # 质量评分
    nutrition_score: float = 0.0

    def get_macro_distribution(self) -> Dict[str, float]:
        """获取宏量营养素分布"""
        protein_cal = self.protein_g * NutritionConstants.PROTEIN_KCAL_PER_GRAM
        carbs_cal = self.carbs_g * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM
        fat_cal = self.fat_g * NutritionConstants.FAT_KCAL_PER_GRAM

        total_macro_cal = protein_cal + carbs_cal + fat_cal

        if total_macro_cal == 0:
            return {"protein": 0, "carbs": 0, "fat": 0}

        return {
            "protein": round((protein_cal / total_macro_cal) * 100, 1),
            "carbs": round((carbs_cal / total_macro_cal) * 100, 1),
            "fat": round((fat_cal / total_macro_cal) * 100, 1)
        }


@dataclass
class NutritionTarget:
    """营养目标"""
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float = 25.0

    # 维生素目标
    vitamin_c_mg: float = 90.0
    vitamin_d_mcg: float = 15.0
    folate_mcg: float = 400.0
    vitamin_b12_mcg: float = 2.4

    # 矿物质目标
    calcium_mg: float = 1000.0
    iron_mg: float = 8.0
    magnesium_mg: float = 400.0
    potassium_mg: float = 3500.0
    zinc_mg: float = 11.0


# ================================
# 营养图表组件基类
# ================================

class NutritionChart(QWidget):
    """营养图表基类"""

    # 信号定义
    dataUpdated = pyqtSignal(dict)
    chartClicked = pyqtSignal(str, dict)
    periodChanged = pyqtSignal(str)

    def __init__(
        self,
        chart_type: NutritionChartType,
        title: str = "",
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)

        self.chart_type = chart_type
        self.title = title
        self.data: List[NutritionData] = []
        self.targets: Optional[NutritionTarget] = None
        self.current_time_range = TimeRange.WEEK

        # 苹果主题
        self.theme = AppleTheme()
        self.colors = AppleColors()

        # 营养服务
        self.nutrition_service = NutritionService()

        # UI组件
        self.web_view: Optional[QWebEngineView] = None
        self.progress_rings: Dict[str, ProgressRing] = {}
        self.metric_displays: Dict[str, MetricDisplay] = {}

        # 动画
        self.animations: List[QPropertyAnimation] = []

        # 数据缓存
        self._chart_cache: Dict[str, str] = {}
        self._last_update_time: Optional[datetime] = None

        self._setup_ui()
        self._setup_plotly_theme()

    def _setup_ui(self):
        """设置用户界面"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 创建主容器卡片
        self.main_card = AppleCard(self)
        self.main_card.set_title(self.title)
        layout.addWidget(self.main_card)

        # 容器内布局
        card_layout = QVBoxLayout(self.main_card.content_widget)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(12)

        # 创建时间范围选择器
        self._create_time_range_selector(card_layout)

        # 创建图表容器
        self._create_chart_container(card_layout)

        # 创建指标显示区域
        self._create_metrics_area(card_layout)

    def _create_time_range_selector(self, parent_layout: QVBoxLayout):
        """创建时间范围选择器"""
        selector_widget = QWidget()
        selector_layout = QHBoxLayout(selector_widget)
        selector_layout.setContentsMargins(0, 0, 0, 0)
        selector_layout.setSpacing(8)

        # 时间范围按钮组
        self.time_range_group = QButtonGroup(self)

        time_ranges = [
            (TimeRange.DAY, "今日"),
            (TimeRange.WEEK, "本周"),
            (TimeRange.MONTH, "本月"),
            (TimeRange.QUARTER, "本季"),
        ]

        for time_range, text in time_ranges:
            button = QPushButton(text)
            button.setCheckable(True)
            button.setProperty("timeRange", time_range)

            # 应用苹果风格
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.colors.system_gray6};
                    border: none;
                    border-radius: 8px;
                    padding: 8px 16px;
                    font-size: 14px;
                    font-weight: 500;
                    color: {self.colors.label_primary};
                }}
                QPushButton:checked {{
                    background-color: {self.colors.system_blue};
                    color: white;
                }}
                QPushButton:hover {{
                    background-color: {self.colors.system_gray5};
                }}
                QPushButton:checked:hover {{
                    background-color: {self.colors.system_blue};
                }}
            """)

            self.time_range_group.addButton(button)
            selector_layout.addWidget(button)

            # 默认选中周视图
            if time_range == TimeRange.WEEK:
                button.setChecked(True)

        # 添加弹性空间
        selector_layout.addStretch()

        # 连接信号
        self.time_range_group.buttonClicked.connect(self._on_time_range_changed)

        parent_layout.addWidget(selector_widget)

    def _create_chart_container(self, parent_layout: QVBoxLayout):
        """创建图表容器"""
        if self.chart_type in [
            NutritionChartType.MACRO_PIE,
            NutritionChartType.TREND_LINE,
            NutritionChartType.RADAR_CHART,
            NutritionChartType.TIME_DISTRIBUTION,
            NutritionChartType.FOOD_CATEGORY,
            NutritionChartType.COMPARISON_BAR
        ]:
            # 使用Web视图显示Plotly图表
            self.web_view = QWebEngineView()
            self.web_view.setMinimumHeight(400)
            parent_layout.addWidget(self.web_view)

        elif self.chart_type == NutritionChartType.PROGRESS_RING:
            # 使用自定义进度环组件
            self._create_progress_rings_layout(parent_layout)

        elif self.chart_type == NutritionChartType.QUALITY_SCORE:
            # 使用质量评分可视化
            self._create_quality_score_layout(parent_layout)

        elif self.chart_type == NutritionChartType.DEFICIENCY_ALERT:
            # 使用缺口提醒布局
            self._create_deficiency_alert_layout(parent_layout)

    def _create_progress_rings_layout(self, parent_layout: QVBoxLayout):
        """创建进度环布局"""
        rings_container = QWidget()
        rings_layout = QGridLayout(rings_container)
        rings_layout.setContentsMargins(16, 16, 16, 16)
        rings_layout.setSpacing(20)

        # 主要营养素进度环
        nutrients = [
            ("calories", "热量", "kcal", self.colors.system_blue),
            ("protein", "蛋白质", "g", self.colors.system_green),
            ("carbs", "碳水化合物", "g", self.colors.system_orange),
            ("fat", "脂肪", "g", self.colors.system_purple)
        ]

        for i, (key, name, unit, color) in enumerate(nutrients):
            row, col = i // 2, i % 2

            ring_widget = QWidget()
            ring_layout = QVBoxLayout(ring_widget)
            ring_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ring_layout.setSpacing(8)

            # 创建进度环
            progress_ring = ProgressRing()
            progress_ring.setFixedSize(120, 120)
            progress_ring.set_ring_color(QColor(color))
            progress_ring.set_background_color(QColor(self.colors.system_gray6))
            progress_ring.set_line_width(12)

            self.progress_rings[key] = progress_ring
            ring_layout.addWidget(progress_ring)

            # 营养素标签
            label = QLabel(name)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet(f"""
                QLabel {{
                    color: {self.colors.label_primary};
                    font-size: 14px;
                    font-weight: 600;
                }}
            """)
            ring_layout.addWidget(label)

            # 数值显示
            value_label = QLabel("0 / 0 " + unit)
            value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value_label.setStyleSheet(f"""
                QLabel {{
                    color: {self.colors.label_secondary};
                    font-size: 12px;
                }}
            """)
            self.metric_displays[key] = value_label
            ring_layout.addWidget(value_label)

            rings_layout.addWidget(ring_widget, row, col)

        parent_layout.addWidget(rings_container)

    def _create_quality_score_layout(self, parent_layout: QVBoxLayout):
        """创建营养质量评分布局"""
        score_container = QWidget()
        score_layout = QVBoxLayout(score_container)
        score_layout.setContentsMargins(20, 20, 20, 20)
        score_layout.setSpacing(16)

        # 总体评分显示
        score_widget = QWidget()
        score_widget_layout = QHBoxLayout(score_widget)
        score_widget_layout.setSpacing(20)

        # 评分环形图
        self.score_ring = ProgressRing()
        self.score_ring.setFixedSize(150, 150)
        self.score_ring.set_ring_color(QColor(self.colors.system_green))
        self.score_ring.set_line_width(15)
        score_widget_layout.addWidget(self.score_ring)

        # 评分详情
        details_widget = QWidget()
        details_layout = QVBoxLayout(details_widget)
        details_layout.setSpacing(8)

        self.score_title = QLabel("营养质量评分")
        self.score_title.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.label_primary};
                font-size: 20px;
                font-weight: 700;
            }}
        """)
        details_layout.addWidget(self.score_title)

        self.score_value = QLabel("85/100")
        self.score_value.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.system_green};
                font-size: 36px;
                font-weight: 800;
            }}
        """)
        details_layout.addWidget(self.score_value)

        self.score_description = QLabel("营养均衡良好")
        self.score_description.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.label_secondary};
                font-size: 14px;
            }}
        """)
        details_layout.addWidget(self.score_description)

        score_widget_layout.addWidget(details_widget)
        score_widget_layout.addStretch()

        score_layout.addWidget(score_widget)

        # 评分组成部分
        components = [
            ("宏量营养素平衡", 25, 22),
            ("维生素充足度", 25, 20),
            ("矿物质充足度", 20, 18),
            ("膳食纤维", 15, 13),
            ("食物多样性", 15, 12)
        ]

        for name, max_score, current_score in components:
            component_widget = self._create_score_component(name, max_score, current_score)
            score_layout.addWidget(component_widget)

        parent_layout.addWidget(score_container)

    def _create_score_component(self, name: str, max_score: int, current_score: int) -> QWidget:
        """创建评分组成部分"""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 名称标签
        name_label = QLabel(name)
        name_label.setFixedWidth(120)
        name_label.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.label_primary};
                font-size: 14px;
                font-weight: 500;
            }}
        """)
        layout.addWidget(name_label)

        # 进度条
        progress_bar = QWidget()
        progress_bar.setFixedHeight(8)
        progress_bar.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors.system_gray5};
                border-radius: 4px;
            }}
        """)
        layout.addWidget(progress_bar)

        # 分数标签
        score_label = QLabel(f"{current_score}/{max_score}")
        score_label.setFixedWidth(40)
        score_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        score_label.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.label_secondary};
                font-size: 12px;
                font-weight: 600;
            }}
        """)
        layout.addWidget(score_label)

        return widget

    def _create_deficiency_alert_layout(self, parent_layout: QVBoxLayout):
        """创建缺口提醒布局"""
        alert_container = QWidget()
        alert_layout = QVBoxLayout(alert_container)
        alert_layout.setContentsMargins(16, 16, 16, 16)
        alert_layout.setSpacing(12)

        # 标题
        title_label = QLabel("营养缺口提醒")
        title_label.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.label_primary};
                font-size: 18px;
                font-weight: 600;
            }}
        """)
        alert_layout.addWidget(title_label)

        # 滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarNever)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setMaximumHeight(300)

        # 提醒列表容器
        self.alerts_widget = QWidget()
        self.alerts_layout = QVBoxLayout(self.alerts_widget)
        self.alerts_layout.setContentsMargins(0, 0, 0, 0)
        self.alerts_layout.setSpacing(8)

        scroll_area.setWidget(self.alerts_widget)
        alert_layout.addWidget(scroll_area)

        parent_layout.addWidget(alert_container)

    def _create_metrics_area(self, parent_layout: QVBoxLayout):
        """创建指标显示区域"""
        if self.chart_type in [
            NutritionChartType.TREND_LINE,
            NutritionChartType.TIME_DISTRIBUTION,
            NutritionChartType.FOOD_CATEGORY
        ]:
            # 添加关键指标摘要
            metrics_container = QWidget()
            metrics_layout = QGridLayout(metrics_container)
            metrics_layout.setContentsMargins(16, 8, 16, 8)
            metrics_layout.setSpacing(16)

            # 创建指标显示
            metrics = [
                ("avg_calories", "平均热量", "kcal"),
                ("avg_protein", "平均蛋白质", "g"),
                ("trend", "营养趋势", ""),
                ("balance_score", "营养平衡", "分")
            ]

            for i, (key, label, unit) in enumerate(metrics):
                row, col = i // 2, i % 2

                metric_display = MetricDisplay()
                metric_display.set_title(label)
                metric_display.set_value("--")
                metric_display.set_unit(unit)

                self.metric_displays[key] = metric_display
                metrics_layout.addWidget(metric_display, row, col)

            parent_layout.addWidget(metrics_container)

    def _setup_plotly_theme(self):
        """设置Plotly主题"""
        # 苹果风格的Plotly主题配置
        self.plotly_theme = {
            "layout": {
                "font": {
                    "family": "SF Pro Display, -apple-system, BlinkMacSystemFont, sans-serif",
                    "size": 12,
                    "color": self.colors.label_primary
                },
                "paper_bgcolor": "rgba(0,0,0,0)",
                "plot_bgcolor": "rgba(0,0,0,0)",
                "margin": {"l": 40, "r": 40, "t": 40, "b": 40},
                "showlegend": True,
                "legend": {
                    "bgcolor": "rgba(255,255,255,0.9)",
                    "bordercolor": self.colors.separator,
                    "borderwidth": 1
                },
                "colorway": [
                    self.colors.system_blue,
                    self.colors.system_green,
                    self.colors.system_orange,
                    self.colors.system_red,
                    self.colors.system_purple,
                    self.colors.system_teal
                ]
            }
        }

    def _on_time_range_changed(self, button: QPushButton):
        """时间范围改变处理"""
        time_range = button.property("timeRange")
        if time_range != self.current_time_range:
            self.current_time_range = time_range
            self.periodChanged.emit(time_range.value)
            self.refresh_data()

    def set_data(self, data: List[NutritionData]):
        """设置营养数据"""
        self.data = data
        self._last_update_time = datetime.now()
        self.update_chart()
        self.dataUpdated.emit({"count": len(data), "updated_at": self._last_update_time})

    def set_targets(self, targets: NutritionTarget):
        """设置营养目标"""
        self.targets = targets
        self.update_chart()

    def update_chart(self):
        """更新图表显示"""
        if not self.data:
            self._show_empty_state()
            return

        try:
            if self.chart_type == NutritionChartType.MACRO_PIE:
                self._update_macro_pie_chart()
            elif self.chart_type == NutritionChartType.TREND_LINE:
                self._update_trend_line_chart()
            elif self.chart_type == NutritionChartType.PROGRESS_RING:
                self._update_progress_rings()
            elif self.chart_type == NutritionChartType.RADAR_CHART:
                self._update_radar_chart()
            elif self.chart_type == NutritionChartType.TIME_DISTRIBUTION:
                self._update_time_distribution_chart()
            elif self.chart_type == NutritionChartType.QUALITY_SCORE:
                self._update_quality_score()
            elif self.chart_type == NutritionChartType.FOOD_CATEGORY:
                self._update_food_category_chart()
            elif self.chart_type == NutritionChartType.COMPARISON_BAR:
                self._update_comparison_bar_chart()
            elif self.chart_type == NutritionChartType.DEFICIENCY_ALERT:
                self._update_deficiency_alerts()

        except Exception as e:
            self._show_error_state(str(e))

    def _update_macro_pie_chart(self):
        """更新宏量营养素饼图"""
        # 计算平均宏量营养素分布
        total_protein = sum(d.protein_g for d in self.data)
        total_carbs = sum(d.carbs_g for d in self.data)
        total_fat = sum(d.fat_g for d in self.data)

        protein_cal = total_protein * NutritionConstants.PROTEIN_KCAL_PER_GRAM
        carbs_cal = total_carbs * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM
        fat_cal = total_fat * NutritionConstants.FAT_KCAL_PER_GRAM

        total_cal = protein_cal + carbs_cal + fat_cal

        if total_cal == 0:
            self._show_empty_state()
            return

        # 创建饼图
        labels = ["蛋白质", "碳水化合物", "脂肪"]
        values = [protein_cal, carbs_cal, fat_cal]
        colors = [self.colors.system_green, self.colors.system_orange, self.colors.system_purple]

        fig = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            marker_colors=colors,
            textinfo='label+percent+value',
            texttemplate='%{label}<br>%{percent}<br>%{value:.0f} kcal',
            hovertemplate='<b>%{label}</b><br>' +
                         '热量: %{value:.0f} kcal<br>' +
                         '占比: %{percent}<br>' +
                         '<extra></extra>',
            hole=0.4,
            textfont=dict(size=12)
        )])

        # 添加中心文字
        fig.add_annotation(
            text=f"<b>总热量</b><br>{total_cal:.0f}<br>kcal",
            x=0.5, y=0.5,
            font_size=16,
            font_color=self.colors.label_primary,
            showarrow=False
        )

        fig.update_layout(
            title={
                'text': f"宏量营养素分布 - {self._get_period_text()}",
                'x': 0.5,
                'font': {'size': 16, 'color': self.colors.label_primary}
            },
            **self.plotly_theme["layout"]
        )

        self._display_plotly_chart(fig)

    def _update_trend_line_chart(self):
        """更新营养摄入趋势线图"""
        if not self.data:
            return

        # 按日期聚合数据
        daily_data = {}
        for item in self.data:
            date_str = item.date.strftime("%Y-%m-%d")
            if date_str not in daily_data:
                daily_data[date_str] = {
                    "date": item.date,
                    "calories": 0,
                    "protein": 0,
                    "carbs": 0,
                    "fat": 0
                }
            daily_data[date_str]["calories"] += item.calories
            daily_data[date_str]["protein"] += item.protein_g
            daily_data[date_str]["carbs"] += item.carbs_g
            daily_data[date_str]["fat"] += item.fat_g

        # 转换为列表并排序
        daily_list = sorted(daily_data.values(), key=lambda x: x["date"])

        dates = [item["date"] for item in daily_list]
        calories = [item["calories"] for item in daily_list]
        protein = [item["protein"] for item in daily_list]
        carbs = [item["carbs"] for item in daily_list]
        fat = [item["fat"] for item in daily_list]

        # 创建子图
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=("每日热量摄入", "蛋白质摄入", "碳水化合物摄入", "脂肪摄入"),
            vertical_spacing=0.1,
            horizontal_spacing=0.1
        )

        # 热量趋势
        fig.add_trace(
            go.Scatter(
                x=dates, y=calories,
                name="热量",
                line=dict(color=self.colors.system_blue, width=3),
                mode='lines+markers',
                hovertemplate='日期: %{x}<br>热量: %{y:.0f} kcal<extra></extra>'
            ),
            row=1, col=1
        )

        # 添加目标线
        if self.targets:
            fig.add_hline(
                y=self.targets.calories,
                line_dash="dash",
                line_color=self.colors.system_gray,
                row=1, col=1
            )

        # 蛋白质趋势
        fig.add_trace(
            go.Scatter(
                x=dates, y=protein,
                name="蛋白质",
                line=dict(color=self.colors.system_green, width=3),
                mode='lines+markers',
                hovertemplate='日期: %{x}<br>蛋白质: %{y:.1f}g<extra></extra>'
            ),
            row=1, col=2
        )

        # 碳水化合物趋势
        fig.add_trace(
            go.Scatter(
                x=dates, y=carbs,
                name="碳水化合物",
                line=dict(color=self.colors.system_orange, width=3),
                mode='lines+markers',
                hovertemplate='日期: %{x}<br>碳水: %{y:.1f}g<extra></extra>'
            ),
            row=2, col=1
        )

        # 脂肪趋势
        fig.add_trace(
            go.Scatter(
                x=dates, y=fat,
                name="脂肪",
                line=dict(color=self.colors.system_purple, width=3),
                mode='lines+markers',
                hovertemplate='日期: %{x}<br>脂肪: %{y:.1f}g<extra></extra>'
            ),
            row=2, col=2
        )

        fig.update_layout(
            title={
                'text': f"营养摄入趋势 - {self._get_period_text()}",
                'x': 0.5,
                'font': {'size': 16, 'color': self.colors.label_primary}
            },
            showlegend=False,
            **self.plotly_theme["layout"]
        )

        self._display_plotly_chart(fig)

        # 更新指标
        self._update_trend_metrics(daily_list)

    def _update_progress_rings(self):
        """更新进度环显示"""
        if not self.data or not self.targets:
            return

        # 计算总摄入量
        total_calories = sum(d.calories for d in self.data)
        total_protein = sum(d.protein_g for d in self.data)
        total_carbs = sum(d.carbs_g for d in self.data)
        total_fat = sum(d.fat_g for d in self.data)

        # 根据时间范围调整目标
        days_count = self._get_days_in_period()
        target_calories = self.targets.calories * days_count
        target_protein = self.targets.protein_g * days_count
        target_carbs = self.targets.carbs_g * days_count
        target_fat = self.targets.fat_g * days_count

        # 更新进度环
        nutrients = [
            ("calories", total_calories, target_calories, "kcal"),
            ("protein", total_protein, target_protein, "g"),
            ("carbs", total_carbs, target_carbs, "g"),
            ("fat", total_fat, target_fat, "g")
        ]

        for key, current, target, unit in nutrients:
            if key in self.progress_rings and key in self.metric_displays:
                # 计算进度百分比
                progress = min((current / target * 100) if target > 0 else 0, 100)

                # 更新进度环
                self.progress_rings[key].set_value(progress)

                # 更新数值标签
                self.metric_displays[key].setText(
                    f"{DataFormatter.format_number(current, 1)} / "
                    f"{DataFormatter.format_number(target, 1)} {unit}"
                )

                # 设置颜色（超出目标时变红）
                if current > target * 1.1:  # 超出10%
                    self.progress_rings[key].set_ring_color(QColor(self.colors.system_red))
                elif current > target:
                    self.progress_rings[key].set_ring_color(QColor(self.colors.system_orange))

    def _update_radar_chart(self):
        """更新维生素矿物质雷达图"""
        if not self.data or not self.targets:
            return

        # 计算维生素矿物质摄入总量
        nutrients = {
            "维生素C": (sum(d.vitamin_c_mg for d in self.data), self.targets.vitamin_c_mg),
            "维生素D": (sum(d.vitamin_d_mcg for d in self.data), self.targets.vitamin_d_mcg),
            "叶酸": (sum(d.folate_mcg for d in self.data), self.targets.folate_mcg),
            "维生素B12": (sum(d.vitamin_b12_mcg for d in self.data), self.targets.vitamin_b12_mcg),
            "钙": (sum(d.calcium_mg for d in self.data), self.targets.calcium_mg),
            "铁": (sum(d.iron_mg for d in self.data), self.targets.iron_mg),
            "镁": (sum(d.magnesium_mg for d in self.data), self.targets.magnesium_mg),
            "钾": (sum(d.potassium_mg for d in self.data), self.targets.potassium_mg),
            "锌": (sum(d.zinc_mg for d in self.data), self.targets.zinc_mg)
        }

        # 计算完成百分比
        days_count = self._get_days_in_period()
        categories = []
        values = []

        for name, (current, daily_target) in nutrients.items():
            target = daily_target * days_count
            percentage = min((current / target * 100) if target > 0 else 0, 150)  # 限制在150%
            categories.append(name)
            values.append(percentage)

        # 创建雷达图
        fig = go.Figure()

        fig.add_trace(go.Scatterpolar(
            r=values,
            theta=categories,
            fill='toself',
            fillcolor=f"rgba{self._hex_to_rgba(self.colors.system_blue, 0.3)}",
            line_color=self.colors.system_blue,
            line_width=2,
            name="实际摄入",
            hovertemplate='%{theta}<br>完成度: %{r:.1f}%<extra></extra>'
        ))

        # 添加目标线
        fig.add_trace(go.Scatterpolar(
            r=[100] * len(categories),
            theta=categories,
            mode='lines',
            line_color=self.colors.system_gray,
            line_dash='dash',
            line_width=1,
            name="目标摄入",
            hoverinfo='skip'
        ))

        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 150],
                    ticksuffix="%",
                    gridcolor=self.colors.system_gray5
                ),
                angularaxis=dict(
                    tickfont_size=12,
                    gridcolor=self.colors.system_gray5
                )
            ),
            title={
                'text': f"维生素矿物质摄入雷达图 - {self._get_period_text()}",
                'x': 0.5,
                'font': {'size': 16, 'color': self.colors.label_primary}
            },
            **self.plotly_theme["layout"]
        )

        self._display_plotly_chart(fig)

    def _update_time_distribution_chart(self):
        """更新营养时间分布图"""
        # 按用餐时间统计
        meal_data = {}
        for item in self.data:
            meal_time = item.meal_time.value
            if meal_time not in meal_data:
                meal_data[meal_time] = {
                    "calories": 0,
                    "protein": 0,
                    "carbs": 0,
                    "fat": 0,
                    "count": 0
                }
            meal_data[meal_time]["calories"] += item.calories
            meal_data[meal_time]["protein"] += item.protein_g
            meal_data[meal_time]["carbs"] += item.carbs_g
            meal_data[meal_time]["fat"] += item.fat_g
            meal_data[meal_time]["count"] += 1

        # 转换为图表数据
        meal_names = {
            "breakfast": "早餐",
            "morning_snack": "上午加餐",
            "lunch": "午餐",
            "afternoon_snack": "下午加餐",
            "dinner": "晚餐",
            "evening_snack": "晚上加餐"
        }

        meals = []
        calories = []
        protein = []
        carbs = []
        fat = []

        for meal_time, data in meal_data.items():
            if data["count"] > 0:  # 只显示有数据的餐次
                meals.append(meal_names.get(meal_time, meal_time))
                calories.append(data["calories"])
                protein.append(data["protein"])
                carbs.append(data["carbs"])
                fat.append(data["fat"])

        if not meals:
            self._show_empty_state()
            return

        # 创建堆叠柱状图
        fig = go.Figure()

        # 添加营养素柱子
        fig.add_trace(go.Bar(
            name='蛋白质',
            x=meals,
            y=[p * NutritionConstants.PROTEIN_KCAL_PER_GRAM for p in protein],
            marker_color=self.colors.system_green,
            hovertemplate='%{x}<br>蛋白质: %{customdata:.1f}g<br>热量: %{y:.0f} kcal<extra></extra>',
            customdata=protein
        ))

        fig.add_trace(go.Bar(
            name='碳水化合物',
            x=meals,
            y=[c * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM for c in carbs],
            marker_color=self.colors.system_orange,
            hovertemplate='%{x}<br>碳水: %{customdata:.1f}g<br>热量: %{y:.0f} kcal<extra></extra>',
            customdata=carbs
        ))

        fig.add_trace(go.Bar(
            name='脂肪',
            x=meals,
            y=[f * NutritionConstants.FAT_KCAL_PER_GRAM for f in fat],
            marker_color=self.colors.system_purple,
            hovertemplate='%{x}<br>脂肪: %{customdata:.1f}g<br>热量: %{y:.0f} kcal<extra></extra>',
            customdata=fat
        ))

        fig.update_layout(
            title={
                'text': f"各餐营养分布 - {self._get_period_text()}",
                'x': 0.5,
                'font': {'size': 16, 'color': self.colors.label_primary}
            },
            barmode='stack',
            xaxis_title="用餐时间",
            yaxis_title="热量 (kcal)",
            **self.plotly_theme["layout"]
        )

        self._display_plotly_chart(fig)

    def _update_quality_score(self):
        """更新营养质量评分"""
        if not self.data:
            return

        # 计算营养质量评分
        score_components = self._calculate_nutrition_score()
        total_score = sum(score_components.values())

        # 更新总评分环形图
        self.score_ring.set_value(total_score)
        self.score_value.setText(f"{total_score:.0f}/100")

        # 设置评分颜色和描述
        if total_score >= 85:
            color = self.colors.system_green
            description = "营养均衡优秀"
        elif total_score >= 70:
            color = self.colors.system_blue
            description = "营养均衡良好"
        elif total_score >= 55:
            color = self.colors.system_orange
            description = "营养需要改善"
        else:
            color = self.colors.system_red
            description = "营养严重不均衡"

        self.score_ring.set_ring_color(QColor(color))
        self.score_description.setText(description)

        # TODO: 更新各个评分组件的进度条
        # 这里可以添加更详细的组件评分可视化

    def _update_food_category_chart(self):
        """更新食物类别营养贡献分析"""
        if not self.data:
            return

        # 统计各食物类别的营养贡献
        category_data = {}
        for item in self.data:
            for category in item.food_categories:
                if category not in category_data:
                    category_data[category] = {
                        "calories": 0,
                        "protein": 0,
                        "carbs": 0,
                        "fat": 0,
                        "count": 0
                    }
                category_data[category]["calories"] += item.calories
                category_data[category]["protein"] += item.protein_g
                category_data[category]["carbs"] += item.carbs_g
                category_data[category]["fat"] += item.fat_g
                category_data[category]["count"] += 1

        if not category_data:
            self._show_empty_state()
            return

        # 转换为图表数据
        categories = list(category_data.keys())
        calories = [category_data[cat]["calories"] for cat in categories]

        # 创建水平柱状图
        fig = go.Figure()

        fig.add_trace(go.Bar(
            y=categories,
            x=calories,
            orientation='h',
            marker_color=self.colors.system_blue,
            hovertemplate='%{y}<br>热量: %{x:.0f} kcal<br>占比: %{customdata:.1f}%<extra></extra>',
            customdata=[cal/sum(calories)*100 for cal in calories]
        ))

        fig.update_layout(
            title={
                'text': f"食物类别热量贡献 - {self._get_period_text()}",
                'x': 0.5,
                'font': {'size': 16, 'color': self.colors.label_primary}
            },
            xaxis_title="热量 (kcal)",
            yaxis_title="食物类别",
            **self.plotly_theme["layout"]
        )

        self._display_plotly_chart(fig)

    def _update_comparison_bar_chart(self):
        """更新与推荐摄入量对比图"""
        if not self.data or not self.targets:
            return

        # 计算实际摄入与推荐摄入的对比
        days_count = self._get_days_in_period()

        nutrients = [
            ("热量", sum(d.calories for d in self.data), self.targets.calories * days_count, "kcal"),
            ("蛋白质", sum(d.protein_g for d in self.data), self.targets.protein_g * days_count, "g"),
            ("碳水", sum(d.carbs_g for d in self.data), self.targets.carbs_g * days_count, "g"),
            ("脂肪", sum(d.fat_g for d in self.data), self.targets.fat_g * days_count, "g"),
            ("纤维", sum(d.fiber_g for d in self.data), self.targets.fiber_g * days_count, "g"),
        ]

        names = [n[0] for n in nutrients]
        actual = [n[1] for n in nutrients]
        recommended = [n[2] for n in nutrients]

        fig = go.Figure()

        fig.add_trace(go.Bar(
            name='实际摄入',
            x=names,
            y=actual,
            marker_color=self.colors.system_blue,
            hovertemplate='%{x}<br>实际: %{y:.1f}<extra></extra>'
        ))

        fig.add_trace(go.Bar(
            name='推荐摄入',
            x=names,
            y=recommended,
            marker_color=self.colors.system_gray,
            hovertemplate='%{x}<br>推荐: %{y:.1f}<extra></extra>'
        ))

        fig.update_layout(
            title={
                'text': f"实际vs推荐摄入量对比 - {self._get_period_text()}",
                'x': 0.5,
                'font': {'size': 16, 'color': self.colors.label_primary}
            },
            barmode='group',
            xaxis_title="营养素",
            yaxis_title="摄入量",
            **self.plotly_theme["layout"]
        )

        self._display_plotly_chart(fig)

    def _update_deficiency_alerts(self):
        """更新营养缺口提醒"""
        if not self.targets:
            return

        # 清空现有提醒
        for i in reversed(range(self.alerts_layout.count())):
            self.alerts_layout.itemAt(i).widget().setParent(None)

        alerts = self._calculate_nutrition_deficiencies()

        if not alerts:
            # 显示无缺口消息
            no_alerts_label = QLabel("✅ 营养摄入均衡，无明显缺口")
            no_alerts_label.setStyleSheet(f"""
                QLabel {{
                    color: {self.colors.system_green};
                    font-size: 14px;
                    font-weight: 500;
                    padding: 16px;
                    background-color: {self.colors.system_gray6};
                    border-radius: 8px;
                }}
            """)
            self.alerts_layout.addWidget(no_alerts_label)
        else:
            # 显示缺口提醒
            for alert in alerts:
                alert_widget = self._create_alert_widget(alert)
                self.alerts_layout.addWidget(alert_widget)

        # 添加弹性空间
        self.alerts_layout.addStretch()

    def _create_alert_widget(self, alert: Dict[str, Any]) -> QWidget:
        """创建提醒控件"""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # 设置背景颜色
        severity_colors = {
            "high": self.colors.system_red,
            "medium": self.colors.system_orange,
            "low": self.colors.system_yellow
        }

        bg_color = severity_colors.get(alert.get("severity", "medium"), self.colors.system_orange)

        widget.setStyleSheet(f"""
            QWidget {{
                background-color: rgba{self._hex_to_rgba(bg_color, 0.1)};
                border: 1px solid rgba{self._hex_to_rgba(bg_color, 0.3)};
                border-radius: 8px;
            }}
        """)

        # 图标
        icon_label = QLabel("⚠️")
        icon_label.setFixedSize(24, 24)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        # 内容
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(4)

        # 标题
        title_label = QLabel(alert["title"])
        title_label.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.label_primary};
                font-size: 14px;
                font-weight: 600;
            }}
        """)
        content_layout.addWidget(title_label)

        # 描述
        desc_label = QLabel(alert["description"])
        desc_label.setStyleSheet(f"""
            QLabel {{
                color: {self.colors.label_secondary};
                font-size: 12px;
            }}
        """)
        desc_label.setWordWrap(True)
        content_layout.addWidget(desc_label)

        layout.addWidget(content_widget)

        # 数值显示
        if "current" in alert and "target" in alert:
            value_label = QLabel(f"{alert['current']:.1f}/{alert['target']:.1f}")
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value_label.setStyleSheet(f"""
                QLabel {{
                    color: {bg_color};
                    font-size: 12px;
                    font-weight: 700;
                    min-width: 60px;
                }}
            """)
            layout.addWidget(value_label)

        return widget

    def _display_plotly_chart(self, fig):
        """显示Plotly图表"""
        if not self.web_view:
            return

        # 生成HTML
        html = fig.to_html(
            include_plotlyjs='cdn',
            div_id='nutrition-chart',
            config={
                'displayModeBar': False,
                'staticPlot': False,
                'responsive': True,
                'toImageButtonOptions': {
                    'format': 'png',
                    'filename': 'nutrition_chart',
                    'height': 500,
                    'width': 700,
                    'scale': 2
                }
            }
        )

        self.web_view.setHtml(html)

    def _show_empty_state(self):
        """显示空状态"""
        if self.web_view:
            empty_html = f"""
            <div style="
                display: flex; 
                flex-direction: column; 
                justify-content: center; 
                align-items: center; 
                height: 400px;
                font-family: -apple-system, BlinkMacSystemFont, sans-serif;
                color: {self.colors.label_secondary};
            ">
                <div style="font-size: 48px; margin-bottom: 16px;">📊</div>
                <div style="font-size: 16px; font-weight: 500; margin-bottom: 8px;">暂无数据</div>
                <div style="font-size: 14px;">请先记录您的饮食数据</div>
            </div>
            """
            self.web_view.setHtml(empty_html)

    def _show_error_state(self, error_message: str):
        """显示错误状态"""
        if self.web_view:
            error_html = f"""
            <div style="
                display: flex; 
                flex-direction: column; 
                justify-content: center; 
                align-items: center; 
                height: 400px;
                font-family: -apple-system, BlinkMacSystemFont, sans-serif;
                color: {self.colors.system_red};
            ">
                <div style="font-size: 48px; margin-bottom: 16px;">⚠️</div>
                <div style="font-size: 16px; font-weight: 500; margin-bottom: 8px;">图表加载失败</div>
                <div style="font-size: 14px; color: {self.colors.label_secondary};">{error_message}</div>
            </div>
            """
            self.web_view.setHtml(error_html)

    def _get_period_text(self) -> str:
        """获取时间段描述文本"""
        period_texts = {
            TimeRange.DAY: "今日",
            TimeRange.WEEK: "本周",
            TimeRange.MONTH: "本月",
            TimeRange.QUARTER: "本季",
            TimeRange.YEAR: "本年"
        }
        return period_texts.get(self.current_time_range, "")

    def _get_days_in_period(self) -> int:
        """获取当前时间段的天数"""
        if self.current_time_range == TimeRange.DAY:
            return 1
        elif self.current_time_range == TimeRange.WEEK:
            return 7
        elif self.current_time_range == TimeRange.MONTH:
            return 30
        elif self.current_time_range == TimeRange.QUARTER:
            return 90
        elif self.current_time_range == TimeRange.YEAR:
            return 365
        return 7

    def _calculate_nutrition_score(self) -> Dict[str, float]:
        """计算营养质量评分"""
        if not self.data or not self.targets:
            return {}

        scores = {}

        # 1. 宏量营养素平衡评分 (25分)
        macro_balance_score = self._calculate_macro_balance_score()
        scores["macro_balance"] = macro_balance_score

        # 2. 维生素充足度评分 (25分)
        vitamin_score = self._calculate_vitamin_score()
        scores["vitamins"] = vitamin_score

        # 3. 矿物质充足度评分 (20分)
        mineral_score = self._calculate_mineral_score()
        scores["minerals"] = mineral_score

        # 4. 膳食纤维评分 (15分)
        fiber_score = self._calculate_fiber_score()
        scores["fiber"] = fiber_score

        # 5. 食物多样性评分 (15分)
        diversity_score = self._calculate_food_diversity_score()
        scores["diversity"] = diversity_score

        return scores

    def _calculate_macro_balance_score(self) -> float:
        """计算宏量营养素平衡评分"""
        if not self.data:
            return 0.0

        # 计算平均宏量营养素比例
        total_protein_cal = sum(d.protein_g * NutritionConstants.PROTEIN_KCAL_PER_GRAM for d in self.data)
        total_carbs_cal = sum(d.carbs_g * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM for d in self.data)
        total_fat_cal = sum(d.fat_g * NutritionConstants.FAT_KCAL_PER_GRAM for d in self.data)

        total_macro_cal = total_protein_cal + total_carbs_cal + total_fat_cal

        if total_macro_cal == 0:
            return 0.0

        protein_ratio = total_protein_cal / total_macro_cal
        carbs_ratio = total_carbs_cal / total_macro_cal
        fat_ratio = total_fat_cal / total_macro_cal

        # 评分标准：越接近推荐比例得分越高
        protein_score = max(0, 10 - abs(protein_ratio - 0.25) * 100) * 8.5  # 满分8.5
        carbs_score = max(0, 10 - abs(carbs_ratio - 0.50) * 100) * 8.5      # 满分8.5
        fat_score = max(0, 10 - abs(fat_ratio - 0.25) * 100) * 8.0          # 满分8.0

        return min(protein_score + carbs_score + fat_score, 25.0)

    def _calculate_vitamin_score(self) -> float:
        """计算维生素评分"""
        if not self.data or not self.targets:
            return 0.0

        days_count = self._get_days_in_period()

        # 重要维生素的摄入评分
        vitamins = [
            (sum(d.vitamin_c_mg for d in self.data), self.targets.vitamin_c_mg * days_count, 6.0),
            (sum(d.vitamin_d_mcg for d in self.data), self.targets.vitamin_d_mcg * days_count, 6.0),
            (sum(d.folate_mcg for d in self.data), self.targets.folate_mcg * days_count, 6.5),
            (sum(d.vitamin_b12_mcg for d in self.data), self.targets.vitamin_b12_mcg * days_count, 6.5)
        ]

        total_score = 0.0
        for current, target, max_score in vitamins:
            if target > 0:
                ratio = min(current / target, 1.0)
                score = ratio * max_score
                total_score += score

        return total_score

    def _calculate_mineral_score(self) -> float:
        """计算矿物质评分"""
        if not self.data or not self.targets:
            return 0.0

        days_count = self._get_days_in_period()

        # 重要矿物质的摄入评分
        minerals = [
            (sum(d.calcium_mg for d in self.data), self.targets.calcium_mg * days_count, 5.0),
            (sum(d.iron_mg for d in self.data), self.targets.iron_mg * days_count, 4.0),
            (sum(d.magnesium_mg for d in self.data), self.targets.magnesium_mg * days_count, 5.5),
            (sum(d.potassium_mg for d in self.data), self.targets.potassium_mg * days_count, 5.5)
        ]

        total_score = 0.0
        for current, target, max_score in minerals:
            if target > 0:
                ratio = min(current / target, 1.0)
                score = ratio * max_score
                total_score += score

        return total_score

    def _calculate_fiber_score(self) -> float:
        """计算膳食纤维评分"""
        if not self.data or not self.targets:
            return 0.0

        days_count = self._get_days_in_period()
        total_fiber = sum(d.fiber_g for d in self.data)
        target_fiber = self.targets.fiber_g * days_count

        if target_fiber > 0:
            ratio = min(total_fiber / target_fiber, 1.0)
            return ratio * 15.0

        return 0.0

    def _calculate_food_diversity_score(self) -> float:
        """计算食物多样性评分"""
        if not self.data:
            return 0.0

        # 统计不同食物类别
        all_categories = set()
        for item in self.data:
            all_categories.update(item.food_categories)

        # 多样性评分：类别越多得分越高
        category_count = len(all_categories)

        if category_count >= 10:
            return 15.0
        elif category_count >= 7:
            return 12.0
        elif category_count >= 5:
            return 9.0
        elif category_count >= 3:
            return 6.0
        else:
            return category_count * 2.0

    def _calculate_nutrition_deficiencies(self) -> List[Dict[str, Any]]:
        """计算营养缺口"""
        if not self.data or not self.targets:
            return []

        alerts = []
        days_count = self._get_days_in_period()

        # 检查主要营养素缺口
        nutrients = [
            ("protein", "蛋白质", sum(d.protein_g for d in self.data), self.targets.protein_g * days_count, "g"),
            ("vitamin_c", "维生素C", sum(d.vitamin_c_mg for d in self.data), self.targets.vitamin_c_mg * days_count, "mg"),
            ("calcium", "钙", sum(d.calcium_mg for d in self.data), self.targets.calcium_mg * days_count, "mg"),
            ("iron", "铁", sum(d.iron_mg for d in self.data), self.targets.iron_mg * days_count, "mg"),
            ("fiber", "膳食纤维", sum(d.fiber_g for d in self.data), self.targets.fiber_g * days_count, "g")
        ]

        for nutrient_key, name, current, target, unit in nutrients:
            if target > 0:
                ratio = current / target
                if ratio < 0.6:  # 低于60%
                    severity = "high" if ratio < 0.4 else "medium"
                    deficit = target - current

                    alerts.append({
                        "title": f"{name}摄入不足",
                        "description": f"当前摄入仅达到推荐量的{ratio*100:.1f}%，建议增加{deficit:.1f}{unit}",
                        "severity": severity,
                        "current": current,
                        "target": target,
                        "nutrient": nutrient_key
                    })
                elif ratio > 1.5:  # 超过150%
                    excess = current - target
                    alerts.append({
                        "title": f"{name}摄入过量",
                        "description": f"当前摄入超过推荐量{(ratio-1)*100:.1f}%，建议减少{excess:.1f}{unit}",
                        "severity": "medium",
                        "current": current,
                        "target": target,
                        "nutrient": nutrient_key
                    })

        return alerts

    def _update_trend_metrics(self, daily_data: List[Dict]):
        """更新趋势指标"""
        if not daily_data:
            return

        # 计算平均值
        avg_calories = sum(d["calories"] for d in daily_data) / len(daily_data)
        avg_protein = sum(d["protein"] for d in daily_data) / len(daily_data)

        # 计算趋势
        calories_values = [d["calories"] for d in daily_data]
        trend = StatsUtils.calculate_trend(calories_values)

        # 计算营养平衡评分
        balance_score = sum(self._calculate_nutrition_score().values())

        # 更新指标显示
        if "avg_calories" in self.metric_displays:
            self.metric_displays["avg_calories"].set_value(f"{avg_calories:.0f}")

        if "avg_protein" in self.metric_displays:
            self.metric_displays["avg_protein"].set_value(f"{avg_protein:.1f}")

        if "trend" in self.metric_displays:
            trend_text = {"上升": "↗️ 上升", "下降": "↘️ 下降", "稳定": "➡️ 稳定"}
            self.metric_displays["trend"].set_value(trend_text.get(trend, trend))

        if "balance_score" in self.metric_displays:
            self.metric_displays["balance_score"].set_value(f"{balance_score:.0f}")

    def _hex_to_rgba(self, hex_color: str, alpha: float) -> str:
        """将十六进制颜色转换为RGBA"""
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return f"({r}, {g}, {b}, {alpha})"

    def refresh_data(self):
        """刷新数据"""
        # 这里应该从数据服务获取最新数据
        # 目前先触发更新现有数据
        self.update_chart()

    def export_chart(self, file_path: str, format: str = "png"):
        """导出图表"""
        if self.web_view and hasattr(self.web_view, 'grab'):
            pixmap = self.web_view.grab()
            pixmap.save(file_path, format.upper())

    def get_chart_data(self) -> Dict[str, Any]:
        """获取图表数据"""
        return {
            "chart_type": self.chart_type.value,
            "time_range": self.current_time_range.value,
            "data_count": len(self.data),
            "last_updated": self._last_update_time.isoformat() if self._last_update_time else None,
            "has_targets": self.targets is not None
        }


# ================================
# 导出类和函数
# ================================

__all__ = [
    "NutritionChart",
    "NutritionChartType",
    "TimeRange",
    "MealTime",
    "NutritionData",
    "NutritionTarget",
]


if __name__ == "__main__":
    # 测试营养图表组件
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv)

    # 创建测试数据
    test_data = [
        NutritionData(
            date=date.today(),
            meal_time=MealTime.BREAKFAST,
            calories=300,
            protein_g=20,
            carbs_g=30,
            fat_g=10,
            food_categories=["谷物", "蛋白质"]
        ),
        NutritionData(
            date=date.today(),
            meal_time=MealTime.LUNCH,
            calories=500,
            protein_g=35,
            carbs_g=45,
            fat_g=18,
            food_categories=["蔬菜", "肉类", "谷物"]
        )
    ]

    test_targets = NutritionTarget(
        calories=2000,
        protein_g=150,
        carbs_g=200,
        fat_g=65
    )

    # 测试不同图表类型
    chart_types = [
        (NutritionChartType.MACRO_PIE, "宏量营养素分配"),
        (NutritionChartType.PROGRESS_RING, "营养目标达成度"),
        (NutritionChartType.QUALITY_SCORE, "营养质量评分")
    ]

    for chart_type, title in chart_types:
        chart = NutritionChart(chart_type, title)
        chart.set_data(test_data)
        chart.set_targets(test_targets)
        chart.show()

        print(f"创建 {title} 图表: {chart.get_chart_data()}")

    print("营养图表组件测试完成！")