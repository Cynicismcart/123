"""
AI智能减脂监控系统 - 苹果风格指标显示组件
文件位置: src/fitness_tracker/ui/widgets/metric_display.py

功能特性:
- 多种健身指标展示（体重、BMI、体脂率、热量等）
- 苹果设计语言的视觉呈现
- 趋势变化可视化（上升/下降/稳定指示器）
- 目标进度显示和对比分析
- 智能颜色编码（健康/警告/危险状态）
- 流畅动画和过渡效果
- 响应式布局适配
- 多种显示模式（紧凑/标准/详细）
- 数据格式化和本地化
- 可访问性支持
- 实时数据更新
- 自定义样式主题
"""

import sys
import math
from typing import Dict, Any, Optional, Union, List, Callable
from enum import Enum, auto
from dataclasses import dataclass
from datetime import datetime, timedelta

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QFrame, QGraphicsDropShadowEffect, QSizePolicy,
    QApplication, QStyleOption, QStyle, QGridLayout, QSpacerItem
)
from PyQt6.QtCore import (
    Qt, pyqtSignal, QPropertyAnimation, QEasingCurve, QTimer,
    QRect, QSize, QPoint, pyqtProperty, QParallelAnimationGroup,
    QSequentialAnimationGroup, QAbstractAnimation
)
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QFontMetrics, QPainterPath,
    QLinearGradient, QRadialGradient, QPalette, QPixmap, QIcon
)

try:
    from ...core import (
        FitnessCalculator, DataFormatter, UnitConverter,
        AppleColors, AppleFonts, ThemeConstants, ValidationRules
    )
except ImportError:
    # 开发时的备用导入
    pass


class MetricType(Enum):
    """指标类型枚举"""
    WEIGHT = auto()
    BMI = auto()
    BODY_FAT = auto()
    MUSCLE_MASS = auto()
    CALORIES_CONSUMED = auto()
    CALORIES_BURNED = auto()
    CALORIES_REMAINING = auto()
    PROTEIN = auto()
    CARBS = auto()
    FAT = auto()
    WATER_INTAKE = auto()
    SLEEP_HOURS = auto()
    STEPS = auto()
    HEART_RATE = auto()
    BLOOD_PRESSURE = auto()
    CUSTOM = auto()


class TrendDirection(Enum):
    """趋势方向枚举"""
    UP = "up"
    DOWN = "down"
    STABLE = "stable"
    UNKNOWN = "unknown"


class HealthStatus(Enum):
    """健康状态枚举"""
    EXCELLENT = "excellent"
    GOOD = "good"
    NORMAL = "normal"
    WARNING = "warning"
    DANGER = "danger"
    UNKNOWN = "unknown"


class DisplayMode(Enum):
    """显示模式枚举"""
    COMPACT = "compact"        # 紧凑模式
    STANDARD = "standard"      # 标准模式
    DETAILED = "detailed"      # 详细模式
    CARD = "card"             # 卡片模式
    MINI = "mini"             # 迷你模式


@dataclass
class MetricData:
    """指标数据类"""
    value: Union[float, int]
    unit: str
    label: str
    metric_type: MetricType
    target_value: Optional[Union[float, int]] = None
    previous_value: Optional[Union[float, int]] = None
    trend_direction: TrendDirection = TrendDirection.UNKNOWN
    health_status: HealthStatus = HealthStatus.UNKNOWN
    progress_percentage: Optional[float] = None
    timestamp: Optional[datetime] = None
    description: Optional[str] = None
    icon_name: Optional[str] = None
    custom_color: Optional[QColor] = None
    format_decimals: int = 1
    show_trend: bool = True
    show_progress: bool = False
    is_goal_type: bool = False  # 是否是目标类型（如热量摄入）


class AppleMetricWidget(QWidget):
    """苹果风格指标显示组件"""

    # 信号定义
    metric_clicked = pyqtSignal(MetricType, object)  # 指标点击信号
    target_reached = pyqtSignal(MetricType, float)   # 目标达成信号
    status_changed = pyqtSignal(MetricType, HealthStatus)  # 状态变化信号

    def __init__(
        self,
        metric_data: MetricData,
        display_mode: DisplayMode = DisplayMode.STANDARD,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)

        self.metric_data = metric_data
        self.display_mode = display_mode

        # 动画属性
        self._animation_value = 0.0
        self._highlight_opacity = 0.0
        self._trend_scale = 1.0

        # 动画组
        self.value_animation = QPropertyAnimation(self, b"animationValue")
        self.highlight_animation = QPropertyAnimation(self, b"highlightOpacity")
        self.trend_animation = QPropertyAnimation(self, b"trendScale")

        # 状态追踪
        self.previous_status = self.metric_data.health_status
        self.is_animating = False
        self.last_update_time = datetime.now()

        # 颜色配置
        self.colors = AppleColors()
        self.setup_colors()

        # 字体配置
        self.setup_fonts()

        # UI初始化
        self.init_ui()
        self.setup_animations()
        self.update_display()

        # 自动更新定时器
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.refresh_display)

        # 使组件可点击
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setup_colors(self):
        """设置颜色主题"""
        self.color_scheme = {
            HealthStatus.EXCELLENT: QColor(self.colors.system_green),
            HealthStatus.GOOD: QColor(self.colors.system_blue),
            HealthStatus.NORMAL: QColor(self.colors.system_gray),
            HealthStatus.WARNING: QColor(self.colors.system_orange),
            HealthStatus.DANGER: QColor(self.colors.system_red),
            HealthStatus.UNKNOWN: QColor(self.colors.system_gray2)
        }

        self.trend_colors = {
            TrendDirection.UP: QColor(self.colors.system_green),
            TrendDirection.DOWN: QColor(self.colors.system_red),
            TrendDirection.STABLE: QColor(self.colors.system_gray),
            TrendDirection.UNKNOWN: QColor(self.colors.system_gray2)
        }

        # 背景色
        self.background_color = QColor(self.colors.secondary_system_background)
        self.hover_color = QColor(self.colors.tertiary_system_background)

        # 文字色
        self.primary_text_color = QColor(self.colors.label_primary)
        self.secondary_text_color = QColor(self.colors.label_secondary)
        self.tertiary_text_color = QColor(self.colors.label_tertiary)

    def setup_fonts(self):
        """设置字体"""
        self.fonts = AppleFonts()

        # 根据显示模式调整字体大小
        if self.display_mode == DisplayMode.MINI:
            self.value_font_size = self.fonts.footnote
            self.label_font_size = self.fonts.caption_2
            self.unit_font_size = self.fonts.caption_2
        elif self.display_mode == DisplayMode.COMPACT:
            self.value_font_size = self.fonts.callout
            self.label_font_size = self.fonts.footnote
            self.unit_font_size = self.fonts.caption_1
        elif self.display_mode == DisplayMode.DETAILED:
            self.value_font_size = self.fonts.title_2
            self.label_font_size = self.fonts.headline
            self.unit_font_size = self.fonts.body
        else:  # STANDARD, CARD
            self.value_font_size = self.fonts.title_3
            self.label_font_size = self.fonts.body
            self.unit_font_size = self.fonts.callout

        # 创建字体对象
        self.value_font = QFont()
        self.value_font.setFamilies(self.fonts.system_font_family)
        self.value_font.setPointSize(self.value_font_size)
        self.value_font.setWeight(QFont.Weight.Bold)

        self.label_font = QFont()
        self.label_font.setFamilies(self.fonts.system_font_family)
        self.label_font.setPointSize(self.label_font_size)
        self.label_font.setWeight(QFont.Weight.Normal)

        self.unit_font = QFont()
        self.unit_font.setFamilies(self.fonts.system_font_family)
        self.unit_font.setPointSize(self.unit_font_size)
        self.unit_font.setWeight(QFont.Weight.Medium)

    def init_ui(self):
        """初始化UI布局"""
        # 设置基础属性
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        # 根据显示模式设置最小尺寸
        if self.display_mode == DisplayMode.MINI:
            self.setMinimumSize(120, 60)
            self.setMaximumSize(150, 80)
        elif self.display_mode == DisplayMode.COMPACT:
            self.setMinimumSize(150, 80)
        elif self.display_mode == DisplayMode.DETAILED:
            self.setMinimumSize(200, 120)
        else:  # STANDARD, CARD
            self.setMinimumSize(180, 100)

        # 设置样式
        self.setup_style()

        # 添加阴影效果
        if self.display_mode in [DisplayMode.CARD, DisplayMode.DETAILED]:
            self.add_shadow_effect()

    def setup_style(self):
        """设置组件样式"""
        border_radius = ThemeConstants.BORDER_RADIUS_MEDIUM
        if self.display_mode == DisplayMode.MINI:
            border_radius = ThemeConstants.BORDER_RADIUS_SMALL
        elif self.display_mode == DisplayMode.DETAILED:
            border_radius = ThemeConstants.BORDER_RADIUS_LARGE

        background_color = self.background_color.name()

        style = f"""
        AppleMetricWidget {{
            background-color: {background_color};
            border-radius: {border_radius}px;
            border: 1px solid {self.colors.separator};
            padding: {ThemeConstants.SPACING_MEDIUM}px;
        }}
        
        AppleMetricWidget:hover {{
            background-color: {self.hover_color.name()};
            border-color: {self.colors.system_blue};
        }}
        """

        self.setStyleSheet(style)

    def add_shadow_effect(self):
        """添加阴影效果"""
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(ThemeConstants.SPACING_SMALL)
        shadow.setXOffset(0)
        shadow.setYOffset(2)
        shadow.setColor(QColor(0, 0, 0, 25))
        self.setGraphicsEffect(shadow)

    def setup_animations(self):
        """设置动画"""
        # 数值变化动画
        self.value_animation.setDuration(ThemeConstants.ANIMATION_NORMAL)
        self.value_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        # 高亮动画
        self.highlight_animation.setDuration(ThemeConstants.ANIMATION_FAST)
        self.highlight_animation.setEasingCurve(QEasingCurve.Type.InOutQuad)

        # 趋势指示器动画
        self.trend_animation.setDuration(ThemeConstants.ANIMATION_SLOW)
        self.trend_animation.setEasingCurve(QEasingCurve.Type.OutElastic)

    def paintEvent(self, event):
        """绘制组件"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 绘制背景
        self.draw_background(painter)

        # 绘制内容
        self.draw_content(painter)

        # 绘制进度指示器
        if self.metric_data.show_progress and self.metric_data.progress_percentage is not None:
            self.draw_progress_indicator(painter)

        # 绘制趋势指示器
        if self.metric_data.show_trend:
            self.draw_trend_indicator(painter)

        # 绘制高亮效果
        if self._highlight_opacity > 0:
            self.draw_highlight_effect(painter)

    def draw_background(self, painter: QPainter):
        """绘制背景"""
        rect = self.rect()

        # 绘制圆角背景
        path = QPainterPath()
        radius = ThemeConstants.BORDER_RADIUS_MEDIUM
        if self.display_mode == DisplayMode.MINI:
            radius = ThemeConstants.BORDER_RADIUS_SMALL
        elif self.display_mode == DisplayMode.DETAILED:
            radius = ThemeConstants.BORDER_RADIUS_LARGE

        path.addRoundedRect(rect, radius, radius)

        # 背景渐变
        gradient = QLinearGradient(0, 0, 0, rect.height())
        gradient.setColorAt(0, self.background_color)
        gradient.setColorAt(1, self.background_color.darker(105))

        painter.fillPath(path, QBrush(gradient))

    def draw_content(self, painter: QPainter):
        """绘制内容"""
        rect = self.rect()

        # 计算布局区域
        content_rect = rect.adjusted(
            ThemeConstants.SPACING_MEDIUM,
            ThemeConstants.SPACING_MEDIUM,
            -ThemeConstants.SPACING_MEDIUM,
            -ThemeConstants.SPACING_MEDIUM
        )

        if self.display_mode == DisplayMode.MINI:
            self.draw_mini_content(painter, content_rect)
        elif self.display_mode == DisplayMode.COMPACT:
            self.draw_compact_content(painter, content_rect)
        elif self.display_mode == DisplayMode.DETAILED:
            self.draw_detailed_content(painter, content_rect)
        else:  # STANDARD, CARD
            self.draw_standard_content(painter, content_rect)

    def draw_mini_content(self, painter: QPainter, rect: QRect):
        """绘制迷你模式内容"""
        painter.setPen(QPen(self.primary_text_color))
        painter.setFont(self.value_font)

        # 只显示数值和单位
        value_text = self.format_value()

        # 居中显示
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, value_text)

    def draw_compact_content(self, painter: QPainter, rect: QRect):
        """绘制紧凑模式内容"""
        # 上半部分：标签
        label_rect = QRect(rect.left(), rect.top(), rect.width(), rect.height() // 3)
        painter.setPen(QPen(self.secondary_text_color))
        painter.setFont(self.label_font)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self.metric_data.label)

        # 下半部分：数值
        value_rect = QRect(rect.left(), rect.top() + rect.height() // 3,
                          rect.width(), rect.height() * 2 // 3)
        painter.setPen(QPen(self.get_status_color()))
        painter.setFont(self.value_font)
        value_text = self.format_value()
        painter.drawText(value_rect, Qt.AlignmentFlag.AlignCenter, value_text)

    def draw_standard_content(self, painter: QPainter, rect: QRect):
        """绘制标准模式内容"""
        # 标签区域（顶部）
        label_height = 20
        label_rect = QRect(rect.left(), rect.top(), rect.width(), label_height)
        painter.setPen(QPen(self.secondary_text_color))
        painter.setFont(self.label_font)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        self.metric_data.label)

        # 数值区域（中央）
        value_y = rect.top() + label_height + ThemeConstants.SPACING_TINY
        value_height = 40
        value_rect = QRect(rect.left(), value_y, rect.width(), value_height)

        # 分离数值和单位显示
        value_str = DataFormatter.format_number(
            self.metric_data.value,
            self.metric_data.format_decimals
        )

        painter.setPen(QPen(self.get_status_color()))
        painter.setFont(self.value_font)

        # 计算文本宽度以便对齐
        value_metrics = QFontMetrics(self.value_font)
        unit_metrics = QFontMetrics(self.unit_font)

        value_width = value_metrics.horizontalAdvance(value_str)
        unit_width = unit_metrics.horizontalAdvance(self.metric_data.unit)
        total_width = value_width + unit_width + ThemeConstants.SPACING_TINY

        # 居中对齐
        start_x = rect.center().x() - total_width // 2

        # 绘制数值
        value_pos = QPoint(start_x, value_rect.center().y() + value_metrics.ascent() // 2)
        painter.drawText(value_pos, value_str)

        # 绘制单位
        painter.setPen(QPen(self.tertiary_text_color))
        painter.setFont(self.unit_font)
        unit_pos = QPoint(start_x + value_width + ThemeConstants.SPACING_TINY,
                         value_rect.center().y() + unit_metrics.ascent() // 2)
        painter.drawText(unit_pos, self.metric_data.unit)

        # 目标或前值比较（底部）
        if self.metric_data.target_value is not None or self.metric_data.previous_value is not None:
            comparison_y = value_y + value_height + ThemeConstants.SPACING_TINY
            comparison_rect = QRect(rect.left(), comparison_y,
                                  rect.width(), rect.bottom() - comparison_y)
            self.draw_comparison_text(painter, comparison_rect)

    def draw_detailed_content(self, painter: QPainter, rect: QRect):
        """绘制详细模式内容"""
        current_y = rect.top()

        # 标题行
        title_height = 25
        title_rect = QRect(rect.left(), current_y, rect.width(), title_height)
        painter.setPen(QPen(self.primary_text_color))
        painter.setFont(self.label_font)
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        self.metric_data.label)

        current_y += title_height + ThemeConstants.SPACING_SMALL

        # 主数值行
        value_height = 50
        value_rect = QRect(rect.left(), current_y, rect.width(), value_height)

        # 数值和单位
        value_str = DataFormatter.format_number(
            self.metric_data.value,
            self.metric_data.format_decimals
        )

        painter.setPen(QPen(self.get_status_color()))
        painter.setFont(self.value_font)

        value_metrics = QFontMetrics(self.value_font)
        unit_metrics = QFontMetrics(self.unit_font)

        # 左对齐显示数值
        value_pos = QPoint(rect.left(), current_y + value_metrics.ascent())
        painter.drawText(value_pos, value_str)

        # 单位显示在数值右侧
        painter.setPen(QPen(self.secondary_text_color))
        painter.setFont(self.unit_font)
        unit_x = rect.left() + value_metrics.horizontalAdvance(value_str) + ThemeConstants.SPACING_SMALL
        unit_pos = QPoint(unit_x, current_y + unit_metrics.ascent())
        painter.drawText(unit_pos, self.metric_data.unit)

        current_y += value_height + ThemeConstants.SPACING_SMALL

        # 状态描述
        if self.metric_data.description:
            desc_height = 20
            desc_rect = QRect(rect.left(), current_y, rect.width(), desc_height)
            painter.setPen(QPen(self.tertiary_text_color))
            painter.setFont(self.unit_font)

            # 文本可能需要换行
            elided_text = painter.fontMetrics().elidedText(
                self.metric_data.description,
                Qt.TextElideMode.ElideRight,
                desc_rect.width()
            )
            painter.drawText(desc_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                           elided_text)

            current_y += desc_height + ThemeConstants.SPACING_TINY

        # 比较信息
        remaining_height = rect.bottom() - current_y
        if remaining_height > 20 and (self.metric_data.target_value is not None or
                                     self.metric_data.previous_value is not None):
            comparison_rect = QRect(rect.left(), current_y, rect.width(), remaining_height)
            self.draw_comparison_text(painter, comparison_rect)

    def draw_comparison_text(self, painter: QPainter, rect: QRect):
        """绘制对比文本"""
        painter.setPen(QPen(self.tertiary_text_color))
        painter.setFont(self.unit_font)

        comparison_text = ""

        if self.metric_data.target_value is not None:
            target_str = DataFormatter.format_number(
                self.metric_data.target_value,
                self.metric_data.format_decimals
            )
            difference = self.metric_data.value - self.metric_data.target_value

            if self.metric_data.is_goal_type:
                # 对于目标类型（如卡路里摄入），显示剩余量
                remaining = self.metric_data.target_value - self.metric_data.value
                if remaining > 0:
                    comparison_text = f"还需 {DataFormatter.format_number(remaining, 0)}"
                else:
                    comparison_text = f"已超出目标 {DataFormatter.format_number(abs(remaining), 0)}"
            else:
                comparison_text = f"目标: {target_str} {self.metric_data.unit}"

        elif self.metric_data.previous_value is not None:
            difference = self.metric_data.value - self.metric_data.previous_value
            change_str = DataFormatter.format_number(abs(difference), self.metric_data.format_decimals)

            if difference > 0:
                comparison_text = f"↑ +{change_str} {self.metric_data.unit}"
                painter.setPen(QPen(self.trend_colors[TrendDirection.UP]))
            elif difference < 0:
                comparison_text = f"↓ -{change_str} {self.metric_data.unit}"
                painter.setPen(QPen(self.trend_colors[TrendDirection.DOWN]))
            else:
                comparison_text = "无变化"

        if comparison_text:
            painter.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           comparison_text)

    def draw_progress_indicator(self, painter: QPainter):
        """绘制进度指示器"""
        if self.metric_data.progress_percentage is None:
            return

        rect = self.rect()

        # 底部进度条
        progress_height = 3
        progress_rect = QRect(
            rect.left() + ThemeConstants.SPACING_MEDIUM,
            rect.bottom() - progress_height - ThemeConstants.SPACING_SMALL,
            rect.width() - 2 * ThemeConstants.SPACING_MEDIUM,
            progress_height
        )

        # 背景
        painter.setBrush(QBrush(self.colors.system_gray5))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(progress_rect, progress_height // 2, progress_height // 2)

        # 进度
        progress_width = int(progress_rect.width() * min(self.metric_data.progress_percentage / 100, 1.0))
        if progress_width > 0:
            filled_rect = QRect(
                progress_rect.left(),
                progress_rect.top(),
                progress_width,
                progress_height
            )

            painter.setBrush(QBrush(self.get_status_color()))
            painter.drawRoundedRect(filled_rect, progress_height // 2, progress_height // 2)

    def draw_trend_indicator(self, painter: QPainter):
        """绘制趋势指示器"""
        if self.metric_data.trend_direction == TrendDirection.UNKNOWN:
            return

        rect = self.rect()

        # 趋势指示器位置（右上角）
        indicator_size = 16
        indicator_rect = QRect(
            rect.right() - indicator_size - ThemeConstants.SPACING_SMALL,
            rect.top() + ThemeConstants.SPACING_SMALL,
            indicator_size,
            indicator_size
        )

        # 应用缩放动画
        if self._trend_scale != 1.0:
            center = indicator_rect.center()
            scaled_size = int(indicator_size * self._trend_scale)
            indicator_rect = QRect(
                center.x() - scaled_size // 2,
                center.y() - scaled_size // 2,
                scaled_size,
                scaled_size
            )

        painter.setBrush(QBrush(self.trend_colors[self.metric_data.trend_direction]))
        painter.setPen(Qt.PenStyle.NoPen)

        # 绘制趋势箭头
        path = QPainterPath()
        center = indicator_rect.center()
        arrow_size = indicator_size // 3

        if self.metric_data.trend_direction == TrendDirection.UP:
            # 向上箭头
            path.moveTo(center.x(), center.y() - arrow_size)
            path.lineTo(center.x() - arrow_size // 2, center.y())
            path.lineTo(center.x() + arrow_size // 2, center.y())
            path.closeSubpath()
        elif self.metric_data.trend_direction == TrendDirection.DOWN:
            # 向下箭头
            path.moveTo(center.x(), center.y() + arrow_size)
            path.lineTo(center.x() - arrow_size // 2, center.y())
            path.lineTo(center.x() + arrow_size // 2, center.y())
            path.closeSubpath()
        else:  # STABLE
            # 水平线
            painter.setPen(QPen(self.trend_colors[TrendDirection.STABLE], 2))
            painter.drawLine(
                center.x() - arrow_size,
                center.y(),
                center.x() + arrow_size,
                center.y()
            )
            return

        painter.drawPath(path)

    def draw_highlight_effect(self, painter: QPainter):
        """绘制高亮效果"""
        if self._highlight_opacity <= 0:
            return

        rect = self.rect()

        # 高亮渐变
        gradient = QRadialGradient(rect.center(), rect.width() / 2)
        highlight_color = QColor(self.colors.system_blue)
        highlight_color.setAlpha(int(50 * self._highlight_opacity))

        gradient.setColorAt(0, highlight_color)
        gradient.setColorAt(1, QColor(255, 255, 255, 0))

        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRect(rect)

    def format_value(self) -> str:
        """格式化数值显示"""
        value_str = DataFormatter.format_number(
            self.metric_data.value,
            self.metric_data.format_decimals
        )

        if self.display_mode == DisplayMode.MINI:
            return f"{value_str}{self.metric_data.unit}"
        else:
            return value_str

    def get_status_color(self) -> QColor:
        """获取状态对应的颜色"""
        if self.metric_data.custom_color:
            return self.metric_data.custom_color

        return self.color_scheme.get(
            self.metric_data.health_status,
            self.color_scheme[HealthStatus.UNKNOWN]
        )

    def update_metric_data(self, new_data: MetricData, animate: bool = True):
        """更新指标数据"""
        old_value = self.metric_data.value
        old_status = self.metric_data.health_status

        # 计算趋势
        if new_data.previous_value is None and old_value is not None:
            new_data.previous_value = old_value

        if new_data.previous_value is not None:
            difference = new_data.value - new_data.previous_value
            threshold = abs(new_data.value * 0.01)  # 1%阈值

            if abs(difference) <= threshold:
                new_data.trend_direction = TrendDirection.STABLE
            elif difference > 0:
                new_data.trend_direction = TrendDirection.UP
            else:
                new_data.trend_direction = TrendDirection.DOWN

        # 更新数据
        self.metric_data = new_data
        self.last_update_time = datetime.now()

        # 检查状态变化
        if old_status != new_data.health_status:
            self.status_changed.emit(new_data.metric_type, new_data.health_status)

        # 检查目标达成
        if (new_data.target_value is not None and
            new_data.progress_percentage is not None and
            new_data.progress_percentage >= 100):
            self.target_reached.emit(new_data.metric_type, new_data.value)

        # 动画更新
        if animate:
            self.animate_value_change(old_value, new_data.value)
            if old_status != new_data.health_status:
                self.animate_status_change()
        else:
            self.update()

    def animate_value_change(self, old_value: float, new_value: float):
        """动画化数值变化"""
        if self.is_animating:
            return

        self.is_animating = True

        # 设置动画参数
        self.value_animation.setStartValue(0.0)
        self.value_animation.setEndValue(1.0)

        # 保存原始值用于插值
        self._animation_old_value = old_value
        self._animation_new_value = new_value

        self.value_animation.finished.connect(self._on_value_animation_finished)
        self.value_animation.start()

    def animate_status_change(self):
        """动画化状态变化"""
        # 高亮动画
        self.highlight_animation.setStartValue(0.0)
        self.highlight_animation.setEndValue(1.0)
        self.highlight_animation.finished.connect(self._on_highlight_finished)
        self.highlight_animation.start()

        # 趋势指示器弹跳动画
        if self.metric_data.show_trend:
            self.trend_animation.setStartValue(1.0)
            self.trend_animation.setEndValue(1.3)
            trend_back = QPropertyAnimation(self, b"trendScale")
            trend_back.setDuration(ThemeConstants.ANIMATION_NORMAL)
            trend_back.setStartValue(1.3)
            trend_back.setEndValue(1.0)
            trend_back.setEasingCurve(QEasingCurve.Type.OutBounce)

            # 顺序动画
            self.trend_sequence = QSequentialAnimationGroup()
            self.trend_sequence.addAnimation(self.trend_animation)
            self.trend_sequence.addAnimation(trend_back)
            self.trend_sequence.start()

    def refresh_display(self):
        """刷新显示"""
        self.update()

    def start_auto_refresh(self, interval_ms: int = 60000):
        """启动自动刷新"""
        self.update_timer.start(interval_ms)

    def stop_auto_refresh(self):
        """停止自动刷新"""
        self.update_timer.stop()

    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.metric_clicked.emit(self.metric_data.metric_type, self.metric_data)
        super().mousePressEvent(event)

    def enterEvent(self, event):
        """鼠标进入事件"""
        self.setStyleSheet(self.styleSheet().replace(
            f"background-color: {self.background_color.name()}",
            f"background-color: {self.hover_color.name()}"
        ))
        super().enterEvent(event)

    def leaveEvent(self, event):
        """鼠标离开事件"""
        self.setStyleSheet(self.styleSheet().replace(
            f"background-color: {self.hover_color.name()}",
            f"background-color: {self.background_color.name()}"
        ))
        super().leaveEvent(event)

    # 动画属性
    @pyqtProperty(float)
    def animationValue(self):
        return self._animation_value

    @animationValue.setter
    def animationValue(self, value):
        self._animation_value = value

        # 插值计算当前显示值
        if hasattr(self, '_animation_old_value'):
            interpolated = (
                self._animation_old_value +
                (self._animation_new_value - self._animation_old_value) * value
            )
            # 临时更新显示值
            original_value = self.metric_data.value
            self.metric_data.value = interpolated
            self.update()
            self.metric_data.value = original_value

    @pyqtProperty(float)
    def highlightOpacity(self):
        return self._highlight_opacity

    @highlightOpacity.setter
    def highlightOpacity(self, opacity):
        self._highlight_opacity = opacity
        self.update()

    @pyqtProperty(float)
    def trendScale(self):
        return self._trend_scale

    @trendScale.setter
    def trendScale(self, scale):
        self._trend_scale = scale
        self.update()

    def _on_value_animation_finished(self):
        """数值动画完成回调"""
        self.is_animating = False
        self.value_animation.finished.disconnect()
        delattr(self, '_animation_old_value')
        delattr(self, '_animation_new_value')
        self.update()

    def _on_highlight_finished(self):
        """高亮动画完成回调"""
        # 淡出高亮
        fade_out = QPropertyAnimation(self, b"highlightOpacity")
        fade_out.setDuration(ThemeConstants.ANIMATION_NORMAL)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.0)
        fade_out.start()

        self.highlight_animation.finished.disconnect()


class MetricGridWidget(QWidget):
    """指标网格布局组件"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.metrics: List[AppleMetricWidget] = []
        self.init_ui()

    def init_ui(self):
        """初始化UI"""
        self.layout = QGridLayout(self)
        self.layout.setSpacing(ThemeConstants.SPACING_MEDIUM)
        self.layout.setContentsMargins(0, 0, 0, 0)

        self.setLayout(self.layout)

    def add_metric(
        self,
        metric_data: MetricData,
        row: int,
        col: int,
        row_span: int = 1,
        col_span: int = 1,
        display_mode: DisplayMode = DisplayMode.STANDARD
    ):
        """添加指标到网格"""
        metric_widget = AppleMetricWidget(metric_data, display_mode)
        self.layout.addWidget(metric_widget, row, col, row_span, col_span)
        self.metrics.append(metric_widget)
        return metric_widget

    def remove_metric(self, metric_widget: AppleMetricWidget):
        """从网格中移除指标"""
        if metric_widget in self.metrics:
            self.layout.removeWidget(metric_widget)
            self.metrics.remove(metric_widget)
            metric_widget.deleteLater()

    def clear_metrics(self):
        """清除所有指标"""
        for metric in self.metrics[:]:
            self.remove_metric(metric)

    def update_all_metrics(self, metrics_data: List[MetricData]):
        """批量更新所有指标"""
        for i, data in enumerate(metrics_data):
            if i < len(self.metrics):
                self.metrics[i].update_metric_data(data)


# 便利函数
def create_weight_metric(
    weight_kg: float,
    target_kg: Optional[float] = None,
    previous_kg: Optional[float] = None
) -> MetricData:
    """创建体重指标"""
    # 计算BMI状态
    if hasattr(weight_kg, '__len__'):  # 假设传入了身高信息
        bmi = FitnessCalculator.calculate_bmi(weight_kg, 175)  # 假设175cm
        status = HealthStatus.NORMAL if 18.5 <= bmi <= 24.9 else HealthStatus.WARNING
    else:
        status = HealthStatus.NORMAL

    progress = None
    if target_kg:
        if target_kg < weight_kg:  # 减重目标
            progress = max(0, min(100, (weight_kg - target_kg) / (weight_kg * 0.1) * 100))
        else:  # 增重目标
            progress = max(0, min(100, (target_kg - weight_kg) / (target_kg * 0.1) * 100))

    return MetricData(
        value=weight_kg,
        unit="kg",
        label="体重",
        metric_type=MetricType.WEIGHT,
        target_value=target_kg,
        previous_value=previous_kg,
        health_status=status,
        progress_percentage=progress,
        format_decimals=2,
        show_progress=target_kg is not None,
        icon_name="scale"
    )


def create_calorie_metric(
    consumed: int,
    target: int,
    burned: int = 0
) -> MetricData:
    """创建热量指标"""
    remaining = target - consumed
    progress = min(100, (consumed / target) * 100) if target > 0 else 0

    if remaining > 200:
        status = HealthStatus.GOOD
    elif remaining > 0:
        status = HealthStatus.NORMAL
    elif remaining > -200:
        status = HealthStatus.WARNING
    else:
        status = HealthStatus.DANGER

    return MetricData(
        value=consumed,
        unit="kcal",
        label="已摄入热量",
        metric_type=MetricType.CALORIES_CONSUMED,
        target_value=target,
        health_status=status,
        progress_percentage=progress,
        format_decimals=0,
        show_progress=True,
        is_goal_type=True,
        description=f"还需 {remaining} 大卡" if remaining > 0 else f"已超出 {abs(remaining)} 大卡",
        icon_name="flame"
    )


if __name__ == "__main__":
    """组件测试"""
    app = QApplication(sys.argv)

    # 测试窗口
    window = QWidget()
    window.setWindowTitle("指标显示组件测试")
    window.setGeometry(100, 100, 800, 600)

    layout = QVBoxLayout(window)

    # 创建网格布局
    grid = MetricGridWidget()

    # 添加测试指标
    weight_data = create_weight_metric(72.5, 70.0, 73.0)
    weight_widget = grid.add_metric(weight_data, 0, 0)

    calorie_data = create_calorie_metric(1850, 2100)
    calorie_widget = grid.add_metric(calorie_data, 0, 1)

    # BMI指标
    bmi_data = MetricData(
        value=23.5,
        unit="",
        label="BMI",
        metric_type=MetricType.BMI,
        target_value=22.0,
        health_status=HealthStatus.GOOD,
        format_decimals=1,
        description="正常范围"
    )
    bmi_widget = grid.add_metric(bmi_data, 1, 0, display_mode=DisplayMode.COMPACT)

    # 体脂率指标
    bodyfat_data = MetricData(
        value=15.2,
        unit="%",
        label="体脂率",
        metric_type=MetricType.BODY_FAT,
        health_status=HealthStatus.EXCELLENT,
        trend_direction=TrendDirection.DOWN,
        format_decimals=1
    )
    bodyfat_widget = grid.add_metric(bodyfat_data, 1, 1, display_mode=DisplayMode.DETAILED)

    layout.addWidget(grid)

    # 连接信号
    def on_metric_clicked(metric_type, data):
        print(f"点击了指标: {metric_type.name}, 值: {data.value}")

    for widget in [weight_widget, calorie_widget, bmi_widget, bodyfat_widget]:
        widget.metric_clicked.connect(on_metric_clicked)

    window.show()

    # 测试数据更新
    def update_test_data():
        import random

        # 更新体重
        new_weight = weight_data.value + random.uniform(-0.2, 0.2)
        weight_data.value = new_weight
        weight_widget.update_metric_data(weight_data)

        # 更新热量
        new_calories = calorie_data.value + random.randint(-50, 100)
        calorie_data.value = new_calories
        calorie_widget.update_metric_data(calorie_data)

    # 定时更新测试
    update_timer = QTimer()
    update_timer.timeout.connect(update_test_data)
    update_timer.start(3000)  # 每3秒更新一次

    sys.exit(app.exec())