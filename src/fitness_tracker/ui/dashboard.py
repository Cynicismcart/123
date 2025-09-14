"""
AI智能减脂监控系统 - 智能仪表板主界面
文件位置: src/fitness_tracker/ui/dashboard.py

功能特性:
- 苹果风格的现代化仪表板界面
- 实时数据展示和智能分析
- 交互式图表和可视化组件
- AI预测结果和个性化建议
- 目标进度追踪和成就系统
- 健康指标综合监控
- 流畅的动画效果和用户体验
- 响应式布局和自适应设计
- 数据刷新和自动更新机制
- 个性化定制和设置选项
"""

import sys
import asyncio
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass
from enum import Enum
import logging

# PyQt6 imports
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QScrollArea,
    QLabel, QPushButton, QProgressBar, QFrame, QSplitter,
    QSpacerItem, QSizePolicy, QApplication, QMessageBox,
    QMenu, QToolTip, QGraphicsOpacityEffect, QButtonGroup
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, QPropertyAnimation, QEasingCurve,
    pyqtSignal, QRect, QSize, QPoint, QParallelAnimationGroup,
    QSequentialAnimationGroup, QVariantAnimation, QAbstractAnimation
)
from PyQt6.QtGui import (
    QFont, QPalette, QColor, QPainter, QPaintEvent, QResizeEvent,
    QMouseEvent, QEnterEvent, QLeaveEvent, QPixmap, QIcon,
    QLinearGradient, QRadialGradient, QBrush, QPen
)

# 项目内部导入
try:
    from ..core import (
        settings, FitnessCalculator, DataFormatter, DateTimeUtils,
        StatsUtils, UXUtils, FitnessTrackerException, ValidationError,
        get_settings
    )
    from ..services import (
        DataService, CalculationService, AIService, NutritionService
    )
    from ..models import User, HealthMetrics, Nutrition, Exercise
    from .styles import AppleStyleSheet, AppleColors, AppleFonts
    from .widgets import (
        AppleCard, AppleButton, ProgressRing, MetricDisplay, InputField
    )
    from .charts import (
        WeightChart, NutritionChart, PredictionChart
    )
except ImportError as e:
    print(f"Import error in dashboard.py: {e}")
    sys.exit(1)


# ================================
# 数据类和枚举
# ================================

class DashboardSection(Enum):
    """仪表板区域枚举"""
    OVERVIEW = "overview"
    PROGRESS = "progress"
    NUTRITION = "nutrition"
    EXERCISE = "exercise"
    PREDICTIONS = "predictions"
    RECOMMENDATIONS = "recommendations"


class RefreshInterval(Enum):
    """刷新间隔枚举"""
    REAL_TIME = 1000      # 1秒
    FAST = 5000          # 5秒
    NORMAL = 15000       # 15秒
    SLOW = 60000         # 1分钟


@dataclass
class DashboardData:
    """仪表板数据结构"""
    user_profile: Optional[User] = None
    today_metrics: Optional[HealthMetrics] = None
    today_nutrition: Optional[Nutrition] = None
    recent_exercises: List[Exercise] = None
    weight_trend: List[Tuple[date, float]] = None
    predictions: Dict[str, Any] = None
    recommendations: List[str] = None
    goals_progress: Dict[str, float] = None
    achievements: List[Dict[str, Any]] = None
    health_score: float = 0.0
    last_updated: Optional[datetime] = None

    def __post_init__(self):
        if self.recent_exercises is None:
            self.recent_exercises = []
        if self.weight_trend is None:
            self.weight_trend = []
        if self.predictions is None:
            self.predictions = {}
        if self.recommendations is None:
            self.recommendations = []
        if self.goals_progress is None:
            self.goals_progress = {}
        if self.achievements is None:
            self.achievements = []


# ================================
# 数据加载线程
# ================================

class DashboardDataLoader(QThread):
    """仪表板数据加载线程"""

    data_loaded = pyqtSignal(DashboardData)
    error_occurred = pyqtSignal(str)
    progress_updated = pyqtSignal(int, str)

    def __init__(self, user_id: int, date_range: int = 30):
        super().__init__()
        self.user_id = user_id
        self.date_range = date_range
        self.data_service = DataService()
        self.calculation_service = CalculationService()
        self.ai_service = AIService()
        self.nutrition_service = NutritionService()
        self.logger = logging.getLogger(__name__)

    def run(self):
        """运行数据加载流程"""
        try:
            dashboard_data = DashboardData()
            total_steps = 8

            # 1. 加载用户资料
            self.progress_updated.emit(10, "加载用户资料...")
            dashboard_data.user_profile = self.data_service.get_user_profile(self.user_id)

            if not dashboard_data.user_profile:
                raise ValidationError("用户资料不存在")

            # 2. 加载今日健康指标
            self.progress_updated.emit(25, "加载今日健康数据...")
            today = date.today()
            dashboard_data.today_metrics = self.data_service.get_health_metrics_by_date(
                self.user_id, today
            )

            # 3. 加载今日营养数据
            self.progress_updated.emit(35, "加载营养数据...")
            dashboard_data.today_nutrition = self.data_service.get_nutrition_by_date(
                self.user_id, today
            )

            # 4. 加载最近运动记录
            self.progress_updated.emit(45, "加载运动记录...")
            end_date = today
            start_date = today - timedelta(days=7)
            dashboard_data.recent_exercises = self.data_service.get_exercises_by_date_range(
                self.user_id, start_date, end_date
            )

            # 5. 加载体重趋势数据
            self.progress_updated.emit(55, "分析体重趋势...")
            weight_start = today - timedelta(days=self.date_range)
            weight_data = self.data_service.get_weight_history(
                self.user_id, weight_start, end_date
            )
            dashboard_data.weight_trend = [(record.date, record.weight) for record in weight_data]

            # 6. 生成AI预测
            self.progress_updated.emit(70, "生成AI预测...")
            try:
                if len(dashboard_data.weight_trend) >= 7:
                    predictions = self.ai_service.generate_weight_predictions(
                        self.user_id, days_ahead=7
                    )
                    dashboard_data.predictions = predictions
                else:
                    dashboard_data.predictions = {
                        "message": "需要至少7天的数据才能生成预测"
                    }
            except Exception as e:
                self.logger.warning(f"AI预测生成失败: {e}")
                dashboard_data.predictions = {"error": "预测暂不可用"}

            # 7. 生成个性化建议
            self.progress_updated.emit(85, "生成个性化建议...")
            try:
                recommendations = self.ai_service.generate_recommendations(self.user_id)
                dashboard_data.recommendations = recommendations
            except Exception as e:
                self.logger.warning(f"建议生成失败: {e}")
                dashboard_data.recommendations = ["继续保持良好的健身习惯！"]

            # 8. 计算目标进度和健康分数
            self.progress_updated.emit(95, "计算目标进度...")
            dashboard_data.goals_progress = self._calculate_goals_progress(dashboard_data)
            dashboard_data.health_score = self._calculate_health_score(dashboard_data)
            dashboard_data.achievements = self._check_achievements(dashboard_data)
            dashboard_data.last_updated = datetime.now()

            self.progress_updated.emit(100, "数据加载完成!")
            self.data_loaded.emit(dashboard_data)

        except Exception as e:
            self.logger.error(f"数据加载失败: {e}", exc_info=True)
            self.error_occurred.emit(str(e))

    def _calculate_goals_progress(self, data: DashboardData) -> Dict[str, float]:
        """计算目标进度"""
        progress = {}

        try:
            if data.user_profile and data.today_metrics:
                # 体重目标进度
                if data.user_profile.goal_weight:
                    current_weight = data.today_metrics.weight
                    start_weight = data.user_profile.current_weight
                    goal_weight = data.user_profile.goal_weight

                    if start_weight != goal_weight:
                        completed = abs(start_weight - current_weight)
                        total = abs(start_weight - goal_weight)
                        progress["weight"] = min(100, (completed / total) * 100)
                    else:
                        progress["weight"] = 100

            # 营养目标进度
            if data.today_nutrition and data.user_profile:
                calc = CalculationService()
                daily_calories = calc.calculate_daily_calories(data.user_profile.id)

                if daily_calories > 0:
                    calorie_progress = (data.today_nutrition.calories / daily_calories) * 100
                    progress["calories"] = min(100, calorie_progress)

                # 蛋白质目标
                protein_goal = calc.calculate_protein_needs(data.user_profile.id)
                if protein_goal > 0:
                    protein_progress = (data.today_nutrition.protein / protein_goal) * 100
                    progress["protein"] = min(100, protein_progress)

            # 运动目标进度
            if data.recent_exercises:
                weekly_goal = 150  # 分钟
                this_week_minutes = sum(ex.duration for ex in data.recent_exercises[-7:])
                progress["exercise"] = min(100, (this_week_minutes / weekly_goal) * 100)

        except Exception as e:
            self.logger.error(f"目标进度计算失败: {e}")

        return progress

    def _calculate_health_score(self, data: DashboardData) -> float:
        """计算综合健康分数"""
        try:
            score_components = []

            # BMI健康度 (25%)
            if data.today_metrics and data.user_profile:
                bmi = FitnessCalculator.calculate_bmi(
                    data.today_metrics.weight, data.user_profile.height
                )
                if 18.5 <= bmi <= 24.9:
                    bmi_score = 100
                elif 17 <= bmi < 18.5 or 25 <= bmi <= 27:
                    bmi_score = 80
                elif 16 <= bmi < 17 or 27 < bmi <= 30:
                    bmi_score = 60
                else:
                    bmi_score = 40
                score_components.append(bmi_score * 0.25)

            # 营养均衡度 (25%)
            if data.today_nutrition:
                total_calories = data.today_nutrition.calories
                if total_calories > 0:
                    protein_ratio = (data.today_nutrition.protein * 4) / total_calories
                    carb_ratio = (data.today_nutrition.carbohydrates * 4) / total_calories
                    fat_ratio = (data.today_nutrition.fat * 9) / total_calories

                    # 理想比例: 蛋白质25%, 碳水50%, 脂肪25%
                    protein_score = 100 - abs(protein_ratio - 0.25) * 400
                    carb_score = 100 - abs(carb_ratio - 0.50) * 200
                    fat_score = 100 - abs(fat_ratio - 0.25) * 400

                    nutrition_score = (protein_score + carb_score + fat_score) / 3
                    score_components.append(max(0, nutrition_score) * 0.25)

            # 运动活跃度 (25%)
            if data.recent_exercises:
                weekly_minutes = sum(ex.duration for ex in data.recent_exercises[-7:])
                if weekly_minutes >= 150:
                    exercise_score = 100
                elif weekly_minutes >= 75:
                    exercise_score = 80
                elif weekly_minutes >= 30:
                    exercise_score = 60
                else:
                    exercise_score = weekly_minutes / 30 * 60
                score_components.append(exercise_score * 0.25)

            # 趋势稳定性 (25%)
            if len(data.weight_trend) >= 7:
                weights = [w[1] for w in data.weight_trend[-7:]]
                trend = StatsUtils.calculate_trend(weights)
                if trend == "稳定":
                    trend_score = 100
                elif data.user_profile and data.user_profile.goal_weight:
                    current_weight = weights[-1]
                    goal_weight = data.user_profile.goal_weight
                    if (trend == "下降" and current_weight > goal_weight) or \
                       (trend == "上升" and current_weight < goal_weight):
                        trend_score = 90
                    else:
                        trend_score = 70
                else:
                    trend_score = 80
                score_components.append(trend_score * 0.25)

            # 计算总分
            if score_components:
                total_score = sum(score_components)
                return round(total_score, 1)

        except Exception as e:
            self.logger.error(f"健康分数计算失败: {e}")

        return 75.0  # 默认分数

    def _check_achievements(self, data: DashboardData) -> List[Dict[str, Any]]:
        """检查成就"""
        achievements = []

        try:
            # 连续记录成就
            if data.weight_trend:
                consecutive_days = len(data.weight_trend)
                if consecutive_days >= 30:
                    achievements.append({
                        "title": "坚持记录30天",
                        "description": "恭喜你坚持记录体重30天！",
                        "icon": "🏆",
                        "level": "gold"
                    })
                elif consecutive_days >= 7:
                    achievements.append({
                        "title": "坚持记录7天",
                        "description": "很好的开始！",
                        "icon": "🥉",
                        "level": "bronze"
                    })

            # 体重目标成就
            if data.goals_progress.get("weight", 0) >= 25:
                achievements.append({
                    "title": "减脂进展",
                    "description": f"已完成{data.goals_progress['weight']:.0f}%的体重目标",
                    "icon": "⚖️",
                    "level": "silver"
                })

            # 营养均衡成就
            if data.goals_progress.get("protein", 0) >= 90:
                achievements.append({
                    "title": "蛋白质达标",
                    "description": "今日蛋白质摄入充足！",
                    "icon": "💪",
                    "level": "bronze"
                })

            # 运动成就
            if data.goals_progress.get("exercise", 0) >= 100:
                achievements.append({
                    "title": "运动目标完成",
                    "description": "本周运动量达标！",
                    "icon": "🏃‍♂️",
                    "level": "silver"
                })

        except Exception as e:
            self.logger.error(f"成就检查失败: {e}")

        return achievements


# ================================
# 仪表板子组件
# ================================

class QuickStatsWidget(AppleCard):
    """快速统计卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(120)
        self.setup_ui()
        self.stats_data = {}

    def setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(20)

        # 创建统计项
        self.weight_display = self.create_stat_item("体重", "-- kg", "⚖️")
        self.calories_display = self.create_stat_item("热量", "-- kcal", "🔥")
        self.exercise_display = self.create_stat_item("运动", "-- min", "🏃‍♂️")
        self.score_display = self.create_stat_item("健康分", "-- 分", "❤️")

        layout.addWidget(self.weight_display)
        layout.addWidget(self.create_divider())
        layout.addWidget(self.calories_display)
        layout.addWidget(self.create_divider())
        layout.addWidget(self.exercise_display)
        layout.addWidget(self.create_divider())
        layout.addWidget(self.score_display)

    def create_stat_item(self, title: str, value: str, icon: str) -> QWidget:
        """创建统计项"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # 图标和标题行
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        icon_label = QLabel(icon)
        icon_label.setFont(QFont(AppleFonts.system_font_family[0], 16))

        title_label = QLabel(title)
        title_label.setFont(QFont(AppleFonts.system_font_family[0], 12))
        title_label.setStyleSheet(f"color: {AppleColors.label_secondary};")

        header_layout.addWidget(icon_label)
        header_layout.addWidget(title_label)
        header_layout.addStretch()

        # 数值显示
        value_label = QLabel(value)
        value_label.setFont(QFont(AppleFonts.system_font_family[0], 20, QFont.Weight.DemiBold))
        value_label.setStyleSheet(f"color: {AppleColors.label_primary};")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addLayout(header_layout)
        layout.addWidget(value_label)
        layout.addStretch()

        # 保存引用以便更新
        widget.value_label = value_label

        return widget

    def create_divider(self) -> QFrame:
        """创建分隔线"""
        line = QFrame()
        line.setFrameShape(QFrame.Shape.VLine)
        line.setStyleSheet(f"QFrame {{ color: {AppleColors.separator}; }}")
        return line

    def update_stats(self, data: DashboardData):
        """更新统计数据"""
        try:
            # 更新体重
            if data.today_metrics:
                weight_text = DataFormatter.format_weight(
                    data.today_metrics.weight,
                    decimal_places=1
                )
                self.weight_display.value_label.setText(weight_text)

            # 更新热量
            if data.today_nutrition:
                calories_text = DataFormatter.format_calories(data.today_nutrition.calories)
                self.calories_display.value_label.setText(calories_text)

            # 更新运动时长
            if data.recent_exercises:
                today_exercises = [ex for ex in data.recent_exercises
                                 if ex.date == date.today()]
                total_minutes = sum(ex.duration for ex in today_exercises)
                exercise_text = f"{total_minutes} 分钟"
                self.exercise_display.value_label.setText(exercise_text)

            # 更新健康分数
            if data.health_score > 0:
                score_text = f"{data.health_score:.0f} 分"
                self.score_display.value_label.setText(score_text)

                # 根据分数设置颜色
                if data.health_score >= 90:
                    color = AppleColors.system_green
                elif data.health_score >= 70:
                    color = AppleColors.system_orange
                else:
                    color = AppleColors.system_red

                self.score_display.value_label.setStyleSheet(f"color: {color};")

        except Exception as e:
            logging.getLogger(__name__).error(f"统计数据更新失败: {e}")


class ProgressOverviewWidget(AppleCard):
    """进度概览卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(200)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # 标题
        title_label = QLabel("今日目标进度")
        title_label.setFont(QFont(AppleFonts.system_font_family[0], 18, QFont.Weight.DemiBold))
        title_label.setStyleSheet(f"color: {AppleColors.label_primary};")
        layout.addWidget(title_label)

        # 进度环容器
        rings_layout = QHBoxLayout()
        rings_layout.setSpacing(30)

        # 体重进度环
        self.weight_ring = ProgressRing(
            size=80,
            progress=0,
            color=AppleColors.system_blue,
            parent=self
        )
        self.weight_ring.set_center_text("体重\n目标")

        # 卡路里进度环
        self.calories_ring = ProgressRing(
            size=80,
            progress=0,
            color=AppleColors.system_green,
            parent=self
        )
        self.calories_ring.set_center_text("卡路里\n摄入")

        # 蛋白质进度环
        self.protein_ring = ProgressRing(
            size=80,
            progress=0,
            color=AppleColors.system_orange,
            parent=self
        )
        self.protein_ring.set_center_text("蛋白质\n摄入")

        # 运动进度环
        self.exercise_ring = ProgressRing(
            size=80,
            progress=0,
            color=AppleColors.system_red,
            parent=self
        )
        self.exercise_ring.set_center_text("运动\n时长")

        rings_layout.addWidget(self.weight_ring)
        rings_layout.addWidget(self.calories_ring)
        rings_layout.addWidget(self.protein_ring)
        rings_layout.addWidget(self.exercise_ring)
        rings_layout.addStretch()

        layout.addLayout(rings_layout)

    def update_progress(self, progress_data: Dict[str, float]):
        """更新进度数据"""
        try:
            # 使用动画更新进度环
            self.weight_ring.set_progress_animated(
                progress_data.get("weight", 0), duration=1000
            )
            self.calories_ring.set_progress_animated(
                progress_data.get("calories", 0), duration=1200
            )
            self.protein_ring.set_progress_animated(
                progress_data.get("protein", 0), duration=1400
            )
            self.exercise_ring.set_progress_animated(
                progress_data.get("exercise", 0), duration=1600
            )

        except Exception as e:
            logging.getLogger(__name__).error(f"进度更新失败: {e}")


class RecommendationsWidget(AppleCard):
    """个性化建议卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # 标题
        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(0, 0, 0, 0)

        title_label = QLabel("🤖 AI智能建议")
        title_label.setFont(QFont(AppleFonts.system_font_family[0], 16, QFont.Weight.DemiBold))
        title_label.setStyleSheet(f"color: {AppleColors.label_primary};")

        refresh_button = AppleButton("刷新", size="small")
        refresh_button.clicked.connect(self.refresh_recommendations)

        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(refresh_button)

        layout.addLayout(title_layout)

        # 建议内容容器
        self.recommendations_container = QVBoxLayout()
        self.recommendations_container.setSpacing(8)
        layout.addLayout(self.recommendations_container)

        layout.addStretch()

    def update_recommendations(self, recommendations: List[str]):
        """更新建议内容"""
        try:
            # 清除现有建议
            self.clear_recommendations()

            # 添加新建议
            for i, recommendation in enumerate(recommendations[:3]):  # 最多显示3条
                rec_widget = self.create_recommendation_item(recommendation, i)
                self.recommendations_container.addWidget(rec_widget)

                # 添加渐入动画
                self.animate_item_in(rec_widget, i * 100)

        except Exception as e:
            logging.getLogger(__name__).error(f"建议更新失败: {e}")

    def create_recommendation_item(self, text: str, index: int) -> QWidget:
        """创建建议项"""
        widget = QFrame()
        widget.setStyleSheet(f"""
            QFrame {{
                background-color: {AppleColors.tertiary_system_background};
                border-radius: 8px;
                padding: 12px;
            }}
        """)

        layout = QHBoxLayout(widget)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)

        # 建议图标
        icons = ["💡", "🎯", "⚡"]
        icon_label = QLabel(icons[index % len(icons)])
        icon_label.setFont(QFont(AppleFonts.system_font_family[0], 16))
        icon_label.setFixedSize(24, 24)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 建议文本
        text_label = QLabel(text)
        text_label.setFont(QFont(AppleFonts.system_font_family[0], 13))
        text_label.setStyleSheet(f"color: {AppleColors.label_primary};")
        text_label.setWordWrap(True)

        layout.addWidget(icon_label)
        layout.addWidget(text_label)

        # 初始隐藏，用于动画
        widget.setStyleSheet(widget.styleSheet() + "QFrame { opacity: 0; }")

        return widget

    def clear_recommendations(self):
        """清除建议"""
        while self.recommendations_container.count():
            child = self.recommendations_container.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

    def animate_item_in(self, widget: QWidget, delay: int):
        """建议项渐入动画"""
        try:
            # 创建透明度动画
            self.opacity_effect = QGraphicsOpacityEffect()
            widget.setGraphicsEffect(self.opacity_effect)

            self.opacity_animation = QPropertyAnimation(self.opacity_effect, b"opacity")
            self.opacity_animation.setStartValue(0.0)
            self.opacity_animation.setEndValue(1.0)
            self.opacity_animation.setDuration(500)
            self.opacity_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

            # 延迟启动动画
            QTimer.singleShot(delay, self.opacity_animation.start)

        except Exception as e:
            logging.getLogger(__name__).error(f"动画创建失败: {e}")

    def refresh_recommendations(self):
        """刷新建议"""
        # 这里可以触发重新获取建议的信号
        pass


class AchievementsWidget(AppleCard):
    """成就展示卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(120)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(8)

        # 标题
        title_label = QLabel("🏆 最近成就")
        title_label.setFont(QFont(AppleFonts.system_font_family[0], 14, QFont.Weight.DemiBold))
        title_label.setStyleSheet(f"color: {AppleColors.label_primary};")
        layout.addWidget(title_label)

        # 成就容器
        self.achievements_layout = QHBoxLayout()
        self.achievements_layout.setSpacing(12)
        layout.addLayout(self.achievements_layout)

        layout.addStretch()

    def update_achievements(self, achievements: List[Dict[str, Any]]):
        """更新成就"""
        try:
            # 清除现有成就
            self.clear_achievements()

            # 显示最多4个成就
            for achievement in achievements[:4]:
                achievement_item = self.create_achievement_item(achievement)
                self.achievements_layout.addWidget(achievement_item)

            self.achievements_layout.addStretch()

        except Exception as e:
            logging.getLogger(__name__).error(f"成就更新失败: {e}")

    def create_achievement_item(self, achievement: Dict[str, Any]) -> QWidget:
        """创建成就项"""
        widget = QFrame()
        widget.setFixedSize(60, 60)

        # 根据等级设置颜色
        level_colors = {
            "gold": AppleColors.system_yellow,
            "silver": AppleColors.system_gray,
            "bronze": AppleColors.system_orange
        }
        color = level_colors.get(achievement.get("level", "bronze"), AppleColors.system_blue)

        widget.setStyleSheet(f"""
            QFrame {{
                background-color: {color};
                border-radius: 30px;
                border: 2px solid {AppleColors.separator};
            }}
        """)

        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # 成就图标
        icon_label = QLabel(achievement.get("icon", "🏆"))
        icon_label.setFont(QFont(AppleFonts.system_font_family[0], 20))
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        # 设置工具提示
        tooltip = f"{achievement.get('title', '')}\n{achievement.get('description', '')}"
        widget.setToolTip(tooltip)

        return widget

    def clear_achievements(self):
        """清除成就"""
        while self.achievements_layout.count():
            child = self.achievements_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()


# ================================
# 主仪表板界面
# ================================

class DashboardWidget(QWidget):
    """主仪表板界面"""

    # 信号定义
    data_refresh_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    detail_view_requested = pyqtSignal(str)  # 请求详细视图

    def __init__(self, user_id: int, parent=None):
        super().__init__(parent)
        self.user_id = user_id
        self.dashboard_data = DashboardData()
        self.data_loader = None
        self.auto_refresh_timer = QTimer()
        self.logger = logging.getLogger(__name__)

        # 设置样式
        self.setStyleSheet(AppleStyleSheet.get_dashboard_style())

        self.setup_ui()
        self.setup_connections()
        self.setup_auto_refresh()

        # 初始加载数据
        self.refresh_data()

    def setup_ui(self):
        """设置用户界面"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)

        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet("QScrollArea { background-color: transparent; }")

        # 滚动内容容器
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(16)

        # 1. 标题栏
        header_layout = self.create_header()
        scroll_layout.addLayout(header_layout)

        # 2. 快速统计
        self.quick_stats = QuickStatsWidget()
        scroll_layout.addWidget(self.quick_stats)

        # 3. 主要内容区域
        content_layout = QGridLayout()
        content_layout.setSpacing(16)

        # 进度概览 (左上)
        self.progress_overview = ProgressOverviewWidget()
        content_layout.addWidget(self.progress_overview, 0, 0)

        # 体重趋势图表 (右上)
        self.weight_chart = WeightChart()
        self.weight_chart.setMinimumHeight(200)
        content_layout.addWidget(self.weight_chart, 0, 1)

        # AI建议 (左下)
        self.recommendations_widget = RecommendationsWidget()
        content_layout.addWidget(self.recommendations_widget, 1, 0)

        # 营养分析图表 (右下)
        self.nutrition_chart = NutritionChart()
        self.nutrition_chart.setMinimumHeight(200)
        content_layout.addWidget(self.nutrition_chart, 1, 1)

        scroll_layout.addLayout(content_layout)

        # 4. 成就展示
        self.achievements_widget = AchievementsWidget()
        scroll_layout.addWidget(self.achievements_widget)

        # 5. 预测分析 (可选展示)
        self.prediction_chart = PredictionChart()
        self.prediction_chart.setMinimumHeight(180)
        self.prediction_chart.hide()  # 默认隐藏，有数据时显示
        scroll_layout.addWidget(self.prediction_chart)

        scroll_layout.addStretch()

        # 设置滚动区域
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area)

        # 加载指示器
        self.loading_overlay = self.create_loading_overlay()
        self.loading_overlay.hide()

    def create_header(self) -> QHBoxLayout:
        """创建标题栏"""
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # 欢迎文本
        welcome_layout = QVBoxLayout()
        welcome_layout.setSpacing(4)

        # 主标题
        current_time = datetime.now()
        if current_time.hour < 12:
            greeting = "早上好"
        elif current_time.hour < 18:
            greeting = "下午好"
        else:
            greeting = "晚上好"

        self.greeting_label = QLabel(f"{greeting}！")
        self.greeting_label.setFont(QFont(AppleFonts.system_font_family[0], 24, QFont.Weight.Bold))
        self.greeting_label.setStyleSheet(f"color: {AppleColors.label_primary};")

        # 副标题
        today_str = DateTimeUtils.get_relative_date_string(date.today())
        self.date_label = QLabel(f"今天是 {today_str}")
        self.date_label.setFont(QFont(AppleFonts.system_font_family[0], 14))
        self.date_label.setStyleSheet(f"color: {AppleColors.label_secondary};")

        welcome_layout.addWidget(self.greeting_label)
        welcome_layout.addWidget(self.date_label)

        # 操作按钮
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(12)

        # 刷新按钮
        self.refresh_button = AppleButton("刷新数据", icon="🔄")
        self.refresh_button.clicked.connect(self.refresh_data)

        # 设置按钮
        self.settings_button = AppleButton("设置", icon="⚙️")
        self.settings_button.clicked.connect(self.settings_requested.emit)

        actions_layout.addWidget(self.refresh_button)
        actions_layout.addWidget(self.settings_button)

        layout.addLayout(welcome_layout)
        layout.addStretch()
        layout.addLayout(actions_layout)

        return layout

    def create_loading_overlay(self) -> QWidget:
        """创建加载覆盖层"""
        overlay = QWidget(self)
        overlay.setStyleSheet(f"""
            QWidget {{
                background-color: rgba(255, 255, 255, 200);
                border-radius: 12px;
            }}
        """)

        layout = QVBoxLayout(overlay)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 加载动画 (这里用文本代替，实际可以用QMovie)
        self.loading_label = QLabel("正在加载数据...")
        self.loading_label.setFont(QFont(AppleFonts.system_font_family[0], 16))
        self.loading_label.setStyleSheet(f"color: {AppleColors.label_primary};")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet(AppleStyleSheet.get_progress_bar_style())

        layout.addWidget(self.loading_label)
        layout.addSpacing(16)
        layout.addWidget(self.progress_bar)

        return overlay

    def setup_connections(self):
        """设置信号连接"""
        # 图表点击事件
        self.weight_chart.chart_clicked.connect(
            lambda: self.detail_view_requested.emit("weight_analysis")
        )
        self.nutrition_chart.chart_clicked.connect(
            lambda: self.detail_view_requested.emit("nutrition_analysis")
        )
        self.prediction_chart.chart_clicked.connect(
            lambda: self.detail_view_requested.emit("ai_predictions")
        )

    def setup_auto_refresh(self):
        """设置自动刷新"""
        self.auto_refresh_timer.timeout.connect(self.refresh_data)

        # 根据设置确定刷新间隔
        interval = getattr(settings.ui, 'auto_refresh_interval', RefreshInterval.NORMAL.value)
        self.auto_refresh_timer.start(interval)

    def refresh_data(self):
        """刷新数据"""
        if self.data_loader and self.data_loader.isRunning():
            self.logger.warning("数据加载已在进行中")
            return

        try:
            # 显示加载覆盖层
            self.show_loading_overlay()

            # 创建并启动数据加载线程
            self.data_loader = DashboardDataLoader(self.user_id)
            self.data_loader.data_loaded.connect(self.on_data_loaded)
            self.data_loader.error_occurred.connect(self.on_data_error)
            self.data_loader.progress_updated.connect(self.on_progress_updated)
            self.data_loader.finished.connect(self.hide_loading_overlay)

            self.data_loader.start()

        except Exception as e:
            self.logger.error(f"数据刷新启动失败: {e}", exc_info=True)
            self.hide_loading_overlay()
            self.show_error_message("数据刷新失败", str(e))

    def on_data_loaded(self, data: DashboardData):
        """数据加载完成回调"""
        try:
            self.dashboard_data = data
            self.update_all_widgets()
            self.logger.info("仪表板数据更新完成")

        except Exception as e:
            self.logger.error(f"数据更新失败: {e}", exc_info=True)
            self.show_error_message("数据更新失败", str(e))

    def on_data_error(self, error_message: str):
        """数据加载错误回调"""
        self.logger.error(f"数据加载错误: {error_message}")
        self.show_error_message("数据加载失败", error_message)

    def on_progress_updated(self, progress: int, status: str):
        """进度更新回调"""
        self.progress_bar.setValue(progress)
        self.loading_label.setText(status)

    def update_all_widgets(self):
        """更新所有部件"""
        try:
            # 更新快速统计
            self.quick_stats.update_stats(self.dashboard_data)

            # 更新进度概览
            self.progress_overview.update_progress(self.dashboard_data.goals_progress)

            # 更新图表
            if self.dashboard_data.weight_trend:
                self.weight_chart.update_data(self.dashboard_data.weight_trend)

            if self.dashboard_data.today_nutrition:
                nutrition_data = {
                    'protein': self.dashboard_data.today_nutrition.protein,
                    'carbs': self.dashboard_data.today_nutrition.carbohydrates,
                    'fat': self.dashboard_data.today_nutrition.fat
                }
                self.nutrition_chart.update_data(nutrition_data)

            # 更新建议
            self.recommendations_widget.update_recommendations(
                self.dashboard_data.recommendations
            )

            # 更新成就
            self.achievements_widget.update_achievements(
                self.dashboard_data.achievements
            )

            # 更新预测图表 (如果有预测数据)
            if self.dashboard_data.predictions and 'predictions' in self.dashboard_data.predictions:
                self.prediction_chart.update_predictions(
                    self.dashboard_data.predictions['predictions']
                )
                self.prediction_chart.show()
            else:
                self.prediction_chart.hide()

        except Exception as e:
            self.logger.error(f"部件更新失败: {e}", exc_info=True)

    def show_loading_overlay(self):
        """显示加载覆盖层"""
        self.loading_overlay.resize(self.size())
        self.loading_overlay.move(0, 0)
        self.loading_overlay.show()
        self.loading_overlay.raise_()

        # 禁用刷新按钮
        self.refresh_button.setEnabled(False)

    def hide_loading_overlay(self):
        """隐藏加载覆盖层"""
        self.loading_overlay.hide()
        self.refresh_button.setEnabled(True)

    def show_error_message(self, title: str, message: str):
        """显示错误消息"""
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()

    def resizeEvent(self, event: QResizeEvent):
        """窗口大小改变事件"""
        super().resizeEvent(event)

        # 调整加载覆盖层大小
        if hasattr(self, 'loading_overlay'):
            self.loading_overlay.resize(self.size())

    def closeEvent(self, event):
        """关闭事件"""
        # 停止自动刷新
        self.auto_refresh_timer.stop()

        # 停止数据加载线程
        if self.data_loader and self.data_loader.isRunning():
            self.data_loader.terminate()
            self.data_loader.wait(3000)  # 等待3秒

        super().closeEvent(event)


# ================================
# 导出
# ================================

__all__ = [
    'DashboardWidget',
    'DashboardData',
    'DashboardSection',
    'RefreshInterval',
    'QuickStatsWidget',
    'ProgressOverviewWidget',
    'RecommendationsWidget',
    'AchievementsWidget'
]


if __name__ == "__main__":
    # 测试代码
    app = QApplication(sys.argv)

    # 创建测试窗口
    dashboard = DashboardWidget(user_id=1)
    dashboard.show()

    sys.exit(app.exec())