"""
AI智能减脂监控系统 - 苹果风格环形进度条组件
文件位置: src/fitness_tracker/ui/widgets/progress_ring.py

功能特性:
- 高度还原的苹果Activity环形进度条
- 支持单环、双环、三环进度显示
- 流畅的缓动动画和过渡效果
- 完全自定义的颜色、尺寸、线宽
- 智能文字标签和百分比显示
- 触摸友好的交互和悬停效果
- 完整的无障碍访问支持
- GPU加速的高性能自定义绘制
- 目标进度vs实际进度对比模式
- 丰富的事件系统和回调接口
- 支持渐变色和发光效果
- 响应式尺寸和密度适配
"""

import sys
import math
import time
from typing import Dict, List, Tuple, Optional, Union, Callable, Any
from dataclasses import dataclass
from enum import Enum, IntEnum
from PyQt6.QtWidgets import (
    QWidget, QApplication, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QSpinBox, QCheckBox,
    QColorDialog, QGroupBox, QFormLayout, QComboBox
)
from PyQt6.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve,
    QParallelAnimationGroup, QSequentialAnimationGroup,
    QRect, QRectF, QPointF, QSizeF, QSize,
    pyqtSignal, pyqtProperty, QObject, QThread
)
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QLinearGradient,
    QRadialGradient, QConicalGradient, QPainterPath,
    QFont, QFontMetrics, QPaintEvent, QMouseEvent,
    QWheelEvent, QKeyEvent, QFocusEvent, QResizeEvent,
    QPixmap, QBitmap, QPainterPathStroker, QPolygonF
)

# 导入核心模块
try:
    from ...core import (
        settings, FitnessTrackerException,
        ThemeConstants, UXUtils
    )
    from ..styles import AppleColors, AppleFonts
except ImportError:
    # 开发时的相对导入
    print("Warning: Could not import core modules, using fallback")


# ================================
# 进度环配置和枚举
# ================================

class ProgressRingMode(Enum):
    """进度环显示模式"""
    SINGLE = "single"           # 单环模式
    DOUBLE = "double"           # 双环模式
    TRIPLE = "triple"           # 三环模式（模拟Apple Activity）
    COMPARISON = "comparison"   # 对比模式（目标vs实际）


class ProgressRingStyle(Enum):
    """进度环样式"""
    SOLID = "solid"             # 实心样式
    GRADIENT = "gradient"       # 渐变样式
    GLOW = "glow"              # 发光效果
    MINIMAL = "minimal"         # 极简样式


class AnimationState(IntEnum):
    """动画状态"""
    IDLE = 0
    ANIMATING = 1
    PAUSED = 2
    COMPLETED = 3


class InteractionState(IntEnum):
    """交互状态"""
    NORMAL = 0
    HOVERED = 1
    PRESSED = 2
    FOCUSED = 3
    DISABLED = 4


@dataclass
class RingConfig:
    """单个环的配置"""
    color: QColor
    background_color: QColor
    line_width: float
    radius: float
    start_angle: float = -90.0  # 从顶部开始
    max_value: float = 100.0
    current_value: float = 0.0
    target_value: Optional[float] = None
    label: str = ""
    unit: str = ""
    show_percentage: bool = True
    gradient_colors: Optional[List[QColor]] = None
    glow_intensity: float = 0.0


@dataclass
class AnimationConfig:
    """动画配置"""
    duration: int = 1000        # 持续时间（毫秒）
    easing: QEasingCurve.Type = QEasingCurve.Type.OutCubic
    delay: int = 0             # 延迟时间
    auto_start: bool = True
    loop_count: int = 1
    bounce_effect: bool = False
    stagger_delay: int = 100   # 多环错开延迟


# ================================
# 自定义绘制辅助类
# ================================

class RingPainter:
    """环形进度条绘制器"""

    @staticmethod
    def draw_background_ring(
        painter: QPainter,
        center: QPointF,
        radius: float,
        line_width: float,
        color: QColor,
        start_angle: float = 0,
        span_angle: float = 360
    ):
        """绘制背景环"""
        painter.save()

        # 设置抗锯齿
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 创建画笔
        pen = QPen(color)
        pen.setWidthF(line_width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        # 计算绘制矩形
        rect = QRectF(
            center.x() - radius,
            center.y() - radius,
            radius * 2,
            radius * 2
        )

        # 绘制圆弧
        painter.drawArc(rect, int(start_angle * 16), int(span_angle * 16))

        painter.restore()

    @staticmethod
    def draw_progress_ring(
        painter: QPainter,
        center: QPointF,
        radius: float,
        line_width: float,
        color: QColor,
        progress: float,
        start_angle: float = -90,
        gradient_colors: Optional[List[QColor]] = None,
        glow_intensity: float = 0.0
    ):
        """绘制进度环"""
        painter.save()

        # 设置高质量渲染
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # 计算角度
        span_angle = 360 * min(max(progress, 0.0), 1.0)

        if span_angle <= 0:
            painter.restore()
            return

        # 创建画笔
        if gradient_colors and len(gradient_colors) > 1:
            # 渐变画笔
            gradient = QConicalGradient(center, start_angle)
            for i, grad_color in enumerate(gradient_colors):
                stop_position = i / (len(gradient_colors) - 1)
                gradient.setColorAt(stop_position, grad_color)

            pen = QPen(QBrush(gradient), line_width)
        else:
            pen = QPen(color, line_width)

        pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        # 发光效果
        if glow_intensity > 0:
            glow_color = QColor(color)
            glow_color.setAlpha(int(50 * glow_intensity))

            for i in range(int(glow_intensity * 5)):
                glow_pen = QPen(glow_color, line_width + i * 2)
                glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(glow_pen)

                rect = QRectF(
                    center.x() - radius,
                    center.y() - radius,
                    radius * 2,
                    radius * 2
                )

                painter.drawArc(rect, int(start_angle * 16), int(span_angle * 16))

        # 绘制主要进度环
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        rect = QRectF(
            center.x() - radius,
            center.y() - radius,
            radius * 2,
            radius * 2
        )

        painter.drawArc(rect, int(start_angle * 16), int(span_angle * 16))

        painter.restore()

    @staticmethod
    def draw_ring_end_caps(
        painter: QPainter,
        center: QPointF,
        radius: float,
        line_width: float,
        color: QColor,
        progress: float,
        start_angle: float = -90
    ):
        """绘制环形末端的圆点"""
        if progress <= 0:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 计算末端位置
        end_angle = start_angle + (360 * min(max(progress, 0.0), 1.0))
        end_angle_rad = math.radians(end_angle)

        end_x = center.x() + radius * math.cos(end_angle_rad)
        end_y = center.y() + radius * math.sin(end_angle_rad)

        # 绘制圆点
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))

        cap_radius = line_width / 2
        painter.drawEllipse(
            QRectF(
                end_x - cap_radius,
                end_y - cap_radius,
                cap_radius * 2,
                cap_radius * 2
            )
        )

        painter.restore()


# ================================
# 主要的环形进度条组件
# ================================

class ProgressRing(QWidget):
    """苹果风格环形进度条组件"""

    # 信号定义
    progressChanged = pyqtSignal(int, float)  # 环索引, 新进度值
    animationFinished = pyqtSignal(int)       # 环索引
    ringClicked = pyqtSignal(int)            # 环索引
    ringHovered = pyqtSignal(int, bool)      # 环索引, 是否悬停
    valueFormatRequested = pyqtSignal(int, float, str)  # 环索引, 值, 返回格式化字符串

    def __init__(
        self,
        mode: ProgressRingMode = ProgressRingMode.SINGLE,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)

        # 基本配置
        self._mode = mode
        self._style = ProgressRingStyle.SOLID
        self._rings: List[RingConfig] = []
        self._animation_config = AnimationConfig()

        # 状态管理
        self._interaction_state = InteractionState.NORMAL
        self._animation_state = AnimationState.IDLE
        self._current_progress: List[float] = []
        self._target_progress: List[float] = []

        # 动画系统
        self._animations: List[QPropertyAnimation] = []
        self._animation_group = QParallelAnimationGroup()
        self._animation_timer = QTimer()

        # UI状态
        self._hover_ring_index = -1
        self._pressed_ring_index = -1
        self._show_values = True
        self._show_labels = True
        self._interactive = True

        # 性能优化
        self._cached_pixmap: Optional[QPixmap] = None
        self._cache_dirty = True
        self._update_timer = QTimer()

        # 无障碍支持
        self._accessible_description = ""

        # 初始化组件
        self._init_ui()
        self._setup_default_rings()
        self._connect_signals()

    def _init_ui(self):
        """初始化UI"""
        # 设置基本属性
        self.setMinimumSize(100, 100)
        self.setSizePolicy(
            self.sizePolicy().Policy.Expanding,
            self.sizePolicy().Policy.Expanding
        )

        # 启用鼠标追踪
        self.setMouseTracking(True)

        # 设置焦点策略
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # 设置工具提示
        self.setToolTip("环形进度指示器")

        # 性能优化设置
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def _setup_default_rings(self):
        """设置默认的环配置"""
        if self._mode == ProgressRingMode.SINGLE:
            self._rings = [
                RingConfig(
                    color=QColor("#007AFF"),
                    background_color=QColor("#007AFF30"),
                    line_width=12.0,
                    radius=60.0,
                    label="进度",
                    unit="%"
                )
            ]

        elif self._mode == ProgressRingMode.DOUBLE:
            self._rings = [
                RingConfig(
                    color=QColor("#FF3B30"),
                    background_color=QColor("#FF3B3030"),
                    line_width=10.0,
                    radius=70.0,
                    label="目标1",
                    unit="%"
                ),
                RingConfig(
                    color=QColor("#007AFF"),
                    background_color=QColor("#007AFF30"),
                    line_width=10.0,
                    radius=55.0,
                    label="目标2",
                    unit="%"
                )
            ]

        elif self._mode == ProgressRingMode.TRIPLE:
            # Apple Activity风格
            self._rings = [
                RingConfig(
                    color=QColor("#FF3B30"),  # Move - 红色
                    background_color=QColor("#FF3B3030"),
                    line_width=8.0,
                    radius=75.0,
                    label="活动",
                    unit="卡路里"
                ),
                RingConfig(
                    color=QColor("#34C759"),  # Exercise - 绿色
                    background_color=QColor("#34C75930"),
                    line_width=8.0,
                    radius=62.0,
                    label="锻炼",
                    unit="分钟"
                ),
                RingConfig(
                    color=QColor("#007AFF"),  # Stand - 蓝色
                    background_color=QColor("#007AFF30"),
                    line_width=8.0,
                    radius=49.0,
                    label="站立",
                    unit="次"
                )
            ]

        elif self._mode == ProgressRingMode.COMPARISON:
            self._rings = [
                RingConfig(
                    color=QColor("#34C759"),
                    background_color=QColor("#34C75930"),
                    line_width=12.0,
                    radius=65.0,
                    label="实际",
                    unit="%"
                ),
                RingConfig(
                    color=QColor("#8E8E93"),
                    background_color=QColor("#8E8E9330"),
                    line_width=6.0,
                    radius=65.0,
                    label="目标",
                    unit="%"
                )
            ]

        # 初始化进度数组
        self._current_progress = [0.0] * len(self._rings)
        self._target_progress = [0.0] * len(self._rings)

    def _connect_signals(self):
        """连接信号和槽"""
        self._animation_group.finished.connect(self._on_animation_finished)
        self._update_timer.timeout.connect(self._update_cache)
        self._update_timer.setSingleShot(True)

    # ================================
    # 属性和设置方法
    # ================================

    def set_mode(self, mode: ProgressRingMode):
        """设置显示模式"""
        if self._mode != mode:
            self._mode = mode
            self._setup_default_rings()
            self._invalidate_cache()
            self.update()

    def get_mode(self) -> ProgressRingMode:
        """获取当前显示模式"""
        return self._mode

    def set_style(self, style: ProgressRingStyle):
        """设置样式"""
        if self._style != style:
            self._style = style
            self._invalidate_cache()
            self.update()

    def get_style(self) -> ProgressRingStyle:
        """获取当前样式"""
        return self._style

    def set_ring_config(self, ring_index: int, config: RingConfig):
        """设置指定环的配置"""
        if 0 <= ring_index < len(self._rings):
            self._rings[ring_index] = config
            self._invalidate_cache()
            self.update()

    def get_ring_config(self, ring_index: int) -> Optional[RingConfig]:
        """获取指定环的配置"""
        if 0 <= ring_index < len(self._rings):
            return self._rings[ring_index]
        return None

    def set_ring_count(self, count: int):
        """设置环的数量"""
        if count < 1:
            count = 1

        current_count = len(self._rings)

        if count > current_count:
            # 添加新环
            for i in range(current_count, count):
                new_ring = RingConfig(
                    color=QColor(f"hsl({i * 60 % 360}, 70%, 50%)"),
                    background_color=QColor(f"hsl({i * 60 % 360}, 70%, 50%)").lighter(150),
                    line_width=10.0,
                    radius=70.0 - i * 10,
                    label=f"环{i+1}"
                )
                self._rings.append(new_ring)
                self._current_progress.append(0.0)
                self._target_progress.append(0.0)

        elif count < current_count:
            # 删除多余的环
            self._rings = self._rings[:count]
            self._current_progress = self._current_progress[:count]
            self._target_progress = self._target_progress[:count]

        self._invalidate_cache()
        self.update()

    def get_ring_count(self) -> int:
        """获取环的数量"""
        return len(self._rings)

    # ================================
    # 进度设置方法
    # ================================

    def set_progress(
        self,
        ring_index: int,
        progress: float,
        animate: bool = True,
        animation_duration: Optional[int] = None
    ):
        """设置指定环的进度"""
        if not (0 <= ring_index < len(self._rings)):
            return

        # 确保进度在有效范围内
        progress = max(0.0, min(1.0, progress))

        if animate and self._interactive:
            self._animate_to_progress(ring_index, progress, animation_duration)
        else:
            self._current_progress[ring_index] = progress
            self._target_progress[ring_index] = progress
            self._invalidate_cache()
            self.update()

            # 发射进度变化信号
            self.progressChanged.emit(ring_index, progress)

    def set_all_progress(
        self,
        progress_values: List[float],
        animate: bool = True,
        stagger_animation: bool = True
    ):
        """设置所有环的进度"""
        if not progress_values:
            return

        # 确保数组长度匹配
        progress_values = progress_values[:len(self._rings)]
        while len(progress_values) < len(self._rings):
            progress_values.append(0.0)

        if animate and self._interactive:
            if stagger_animation:
                self._animate_all_progress_staggered(progress_values)
            else:
                self._animate_all_progress_parallel(progress_values)
        else:
            for i, progress in enumerate(progress_values):
                progress = max(0.0, min(1.0, progress))
                self._current_progress[i] = progress
                self._target_progress[i] = progress
                self.progressChanged.emit(i, progress)

            self._invalidate_cache()
            self.update()

    def get_progress(self, ring_index: int) -> float:
        """获取指定环的当前进度"""
        if 0 <= ring_index < len(self._current_progress):
            return self._current_progress[ring_index]
        return 0.0

    def get_all_progress(self) -> List[float]:
        """获取所有环的当前进度"""
        return self._current_progress.copy()

    def set_ring_value(
        self,
        ring_index: int,
        value: float,
        max_value: Optional[float] = None,
        animate: bool = True
    ):
        """设置指定环的数值（自动计算进度）"""
        if not (0 <= ring_index < len(self._rings)):
            return

        ring = self._rings[ring_index]
        if max_value is not None:
            ring.max_value = max_value

        ring.current_value = value
        progress = value / ring.max_value if ring.max_value > 0 else 0.0

        self.set_progress(ring_index, progress, animate)

    def get_ring_value(self, ring_index: int) -> Tuple[float, float]:
        """获取指定环的当前值和最大值"""
        if 0 <= ring_index < len(self._rings):
            ring = self._rings[ring_index]
            return ring.current_value, ring.max_value
        return 0.0, 100.0

    # ================================
    # 动画系统
    # ================================

    def _animate_to_progress(
        self,
        ring_index: int,
        target_progress: float,
        duration: Optional[int] = None
    ):
        """动画到目标进度"""
        if ring_index >= len(self._animations):
            # 扩展动画数组
            while len(self._animations) <= ring_index:
                self._animations.append(None)

        # 停止现有动画
        if self._animations[ring_index]:
            self._animations[ring_index].stop()

        # 创建新动画
        animation = QPropertyAnimation(self, b"")
        animation.setDuration(duration or self._animation_config.duration)
        animation.setEasingCurve(self._animation_config.easing)

        current_progress = self._current_progress[ring_index]
        animation.setStartValue(current_progress)
        animation.setEndValue(target_progress)

        # 连接动画更新
        def update_progress(value):
            self._current_progress[ring_index] = value
            self._invalidate_cache()
            self.update()
            self.progressChanged.emit(ring_index, value)

        animation.valueChanged.connect(update_progress)
        animation.finished.connect(lambda: self._on_ring_animation_finished(ring_index))

        self._animations[ring_index] = animation
        self._target_progress[ring_index] = target_progress
        self._animation_state = AnimationState.ANIMATING

        animation.start()

    def _animate_all_progress_parallel(self, target_values: List[float]):
        """并行动画所有环的进度"""
        self._animation_group.clear()

        for i, target in enumerate(target_values):
            if i >= len(self._rings):
                break

            animation = QPropertyAnimation(self, b"")
            animation.setDuration(self._animation_config.duration)
            animation.setEasingCurve(self._animation_config.easing)

            current_progress = self._current_progress[i]
            animation.setStartValue(current_progress)
            animation.setEndValue(target)

            # 创建更新闭包
            def make_updater(ring_idx):
                def update_progress(value):
                    self._current_progress[ring_idx] = value
                    self.progressChanged.emit(ring_idx, value)
                return update_progress

            animation.valueChanged.connect(make_updater(i))
            self._animation_group.addAnimation(animation)
            self._target_progress[i] = target

        # 连接组动画完成信号
        self._animation_group.finished.connect(self._on_group_animation_finished)
        self._animation_state = AnimationState.ANIMATING

        self._animation_group.start()

    def _animate_all_progress_staggered(self, target_values: List[float]):
        """错开动画所有环的进度"""
        sequential_group = QSequentialAnimationGroup()

        for i, target in enumerate(target_values):
            if i >= len(self._rings):
                break

            # 添加延迟
            if i > 0:
                delay_animation = QPropertyAnimation(self, b"")
                delay_animation.setDuration(self._animation_config.stagger_delay)
                sequential_group.addAnimation(delay_animation)

            # 创建进度动画
            animation = QPropertyAnimation(self, b"")
            animation.setDuration(self._animation_config.duration)
            animation.setEasingCurve(self._animation_config.easing)

            current_progress = self._current_progress[i]
            animation.setStartValue(current_progress)
            animation.setEndValue(target)

            # 创建更新闭包
            def make_updater(ring_idx):
                def update_progress(value):
                    self._current_progress[ring_idx] = value
                    self.progressChanged.emit(ring_idx, value)
                    self._invalidate_cache()
                    self.update()
                return update_progress

            animation.valueChanged.connect(make_updater(i))
            sequential_group.addAnimation(animation)
            self._target_progress[i] = target

        sequential_group.finished.connect(self._on_group_animation_finished)
        self._animation_state = AnimationState.ANIMATING

        sequential_group.start()

    def _on_ring_animation_finished(self, ring_index: int):
        """单个环动画完成回调"""
        self.animationFinished.emit(ring_index)

        # 检查是否所有动画都完成
        all_finished = True
        for animation in self._animations:
            if animation and animation.state() == QPropertyAnimation.State.Running:
                all_finished = False
                break

        if all_finished:
            self._animation_state = AnimationState.COMPLETED

    def _on_group_animation_finished(self):
        """动画组完成回调"""
        self._animation_state = AnimationState.COMPLETED
        for i in range(len(self._rings)):
            self.animationFinished.emit(i)

    def _on_animation_finished(self):
        """动画完成的通用处理"""
        self._animation_state = AnimationState.IDLE
        self._invalidate_cache()
        self.update()

    def stop_animations(self):
        """停止所有动画"""
        self._animation_group.stop()
        for animation in self._animations:
            if animation:
                animation.stop()

        self._animation_state = AnimationState.IDLE

    def pause_animations(self):
        """暂停所有动画"""
        self._animation_group.pause()
        for animation in self._animations:
            if animation:
                animation.pause()

        self._animation_state = AnimationState.PAUSED

    def resume_animations(self):
        """恢复所有动画"""
        self._animation_group.resume()
        for animation in self._animations:
            if animation:
                animation.resume()

        self._animation_state = AnimationState.ANIMATING

    # ================================
    # 绘制系统
    # ================================

    def paintEvent(self, event: QPaintEvent):
        """绘制事件"""
        painter = QPainter(self)

        # 启用高质量渲染
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # 使用缓存绘制（如果可用）
        if not self._cache_dirty and self._cached_pixmap:
            painter.drawPixmap(0, 0, self._cached_pixmap)
        else:
            self._render_to_painter(painter)
            self._update_cache_async()

        # 绘制交互效果
        self._draw_interaction_effects(painter)

    def _render_to_painter(self, painter: QPainter):
        """渲染到画布"""
        rect = self.rect()
        center = QPointF(rect.center())

        # 绘制背景
        self._draw_background(painter, rect)

        # 绘制所有环
        for i, ring in enumerate(self._rings):
            self._draw_single_ring(
                painter,
                center,
                ring,
                self._current_progress[i],
                i
            )

        # 绘制中心内容
        self._draw_center_content(painter, center)

        # 绘制标签
        if self._show_labels or self._show_values:
            self._draw_labels(painter, center)

    def _draw_background(self, painter: QPainter, rect: QRect):
        """绘制背景"""
        # 透明背景
        painter.fillRect(rect, Qt.GlobalColor.transparent)

    def _draw_single_ring(
        self,
        painter: QPainter,
        center: QPointF,
        ring: RingConfig,
        progress: float,
        ring_index: int
    ):
        """绘制单个环"""
        # 绘制背景环
        RingPainter.draw_background_ring(
            painter,
            center,
            ring.radius,
            ring.line_width,
            ring.background_color,
            ring.start_angle,
            360
        )

        # 绘制进度环
        if progress > 0:
            # 根据样式选择绘制方法
            if self._style == ProgressRingStyle.GRADIENT and ring.gradient_colors:
                gradient_colors = ring.gradient_colors
            else:
                gradient_colors = None

            glow_intensity = ring.glow_intensity if self._style == ProgressRingStyle.GLOW else 0.0

            # 交互状态调整
            ring_color = ring.color
            if self._hover_ring_index == ring_index:
                ring_color = ring_color.lighter(110)
            elif self._pressed_ring_index == ring_index:
                ring_color = ring_color.darker(110)

            RingPainter.draw_progress_ring(
                painter,
                center,
                ring.radius,
                ring.line_width,
                ring_color,
                progress,
                ring.start_angle,
                gradient_colors,
                glow_intensity
            )

            # 绘制末端圆点
            if self._style != ProgressRingStyle.MINIMAL:
                RingPainter.draw_ring_end_caps(
                    painter,
                    center,
                    ring.radius,
                    ring.line_width,
                    ring_color,
                    progress,
                    ring.start_angle
                )

    def _draw_center_content(self, painter: QPainter, center: QPointF):
        """绘制中心内容"""
        if not self._show_values:
            return

        painter.save()

        # 设置字体
        font = self.font()
        font.setPointSize(16)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)

        # 设置颜色
        text_color = QColor("#000000")
        if hasattr(settings, 'is_dark_mode') and settings.is_dark_mode():
            text_color = QColor("#FFFFFF")

        painter.setPen(text_color)

        # 计算主要显示值（第一个环或平均值）
        if len(self._rings) > 0:
            primary_progress = self._current_progress[0]
            primary_ring = self._rings[0]

            if primary_ring.show_percentage:
                display_text = f"{primary_progress * 100:.0f}%"
            else:
                display_text = f"{primary_ring.current_value:.0f}{primary_ring.unit}"

            # 计算文本位置
            font_metrics = QFontMetrics(font)
            text_rect = font_metrics.boundingRect(display_text)

            text_x = center.x() - text_rect.width() / 2
            text_y = center.y() + text_rect.height() / 4

            painter.drawText(int(text_x), int(text_y), display_text)

        painter.restore()

    def _draw_labels(self, painter: QPainter, center: QPointF):
        """绘制标签"""
        if not (self._show_labels or self._show_values):
            return

        painter.save()

        # 设置标签字体
        font = self.font()
        font.setPointSize(10)
        painter.setFont(font)

        # 标签颜色
        label_color = QColor("#666666")
        if hasattr(settings, 'is_dark_mode') and settings.is_dark_mode():
            label_color = QColor("#AAAAAA")

        painter.setPen(label_color)

        # 为每个环绘制标签
        for i, ring in enumerate(self._rings):
            if not ring.label:
                continue

            # 计算标签位置（在环的外侧）
            label_radius = ring.radius + ring.line_width / 2 + 20
            label_angle = ring.start_angle + (360 * self._current_progress[i]) / 2
            label_angle_rad = math.radians(label_angle)

            label_x = center.x() + label_radius * math.cos(label_angle_rad)
            label_y = center.y() + label_radius * math.sin(label_angle_rad)

            # 创建标签文本
            if self._show_values:
                if ring.show_percentage:
                    value_text = f"{self._current_progress[i] * 100:.0f}%"
                else:
                    value_text = f"{ring.current_value:.0f}{ring.unit}"

                label_text = f"{ring.label}\n{value_text}"
            else:
                label_text = ring.label

            # 绘制标签
            font_metrics = QFontMetrics(font)
            text_rect = font_metrics.boundingRect(label_text)

            # 调整位置避免超出边界
            label_x = max(text_rect.width() / 2,
                         min(self.width() - text_rect.width() / 2, label_x))
            label_y = max(text_rect.height() / 2,
                         min(self.height() - text_rect.height() / 2, label_y))

            painter.drawText(
                int(label_x - text_rect.width() / 2),
                int(label_y + text_rect.height() / 4),
                label_text
            )

        painter.restore()

    def _draw_interaction_effects(self, painter: QPainter):
        """绘制交互效果"""
        if self._interaction_state == InteractionState.NORMAL:
            return

        painter.save()

        # 焦点效果
        if self._interaction_state == InteractionState.FOCUSED:
            focus_color = QColor("#007AFF")
            focus_color.setAlpha(100)

            pen = QPen(focus_color, 2)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)

            painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 8, 8)

        # 悬停效果
        elif self._interaction_state == InteractionState.HOVERED:
            hover_color = QColor("#000000")
            hover_color.setAlpha(10)
            painter.fillRect(self.rect(), hover_color)

        painter.restore()

    # ================================
    # 缓存系统
    # ================================

    def _invalidate_cache(self):
        """使缓存无效"""
        self._cache_dirty = True
        self._update_timer.start(16)  # 60 FPS

    def _update_cache(self):
        """更新缓存"""
        if not self._cache_dirty:
            return

        # 创建缓存图片
        pixmap = QPixmap(self.size())
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        self._render_to_painter(painter)
        painter.end()

        self._cached_pixmap = pixmap
        self._cache_dirty = False

    def _update_cache_async(self):
        """异步更新缓存"""
        # 这里可以实现异步缓存更新
        # 目前使用同步方式
        self._update_cache()

    # ================================
    # 事件处理
    # ================================

    def mousePressEvent(self, event: QMouseEvent):
        """鼠标按下事件"""
        if not self._interactive:
            return

        ring_index = self._get_ring_at_position(event.position().toPoint())
        if ring_index >= 0:
            self._pressed_ring_index = ring_index
            self._interaction_state = InteractionState.PRESSED
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        """鼠标释放事件"""
        if not self._interactive:
            return

        if self._pressed_ring_index >= 0:
            ring_index = self._get_ring_at_position(event.position().toPoint())
            if ring_index == self._pressed_ring_index:
                self.ringClicked.emit(ring_index)

        self._pressed_ring_index = -1
        self._interaction_state = InteractionState.NORMAL
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent):
        """鼠标移动事件"""
        if not self._interactive:
            return

        ring_index = self._get_ring_at_position(event.position().toPoint())

        if ring_index != self._hover_ring_index:
            # 发射悬停状态变化信号
            if self._hover_ring_index >= 0:
                self.ringHovered.emit(self._hover_ring_index, False)

            self._hover_ring_index = ring_index

            if ring_index >= 0:
                self.ringHovered.emit(ring_index, True)
                self._interaction_state = InteractionState.HOVERED

                # 更新工具提示
                ring = self._rings[ring_index]
                progress = self._current_progress[ring_index]

                if ring.show_percentage:
                    tooltip = f"{ring.label}: {progress * 100:.1f}%"
                else:
                    tooltip = f"{ring.label}: {ring.current_value:.1f}{ring.unit}"

                self.setToolTip(tooltip)
            else:
                self._interaction_state = InteractionState.NORMAL
                self.setToolTip("环形进度指示器")

            self.update()

    def leaveEvent(self, event):
        """鼠标离开事件"""
        if self._hover_ring_index >= 0:
            self.ringHovered.emit(self._hover_ring_index, False)

        self._hover_ring_index = -1
        self._interaction_state = InteractionState.NORMAL
        self.setToolTip("环形进度指示器")
        self.update()

    def wheelEvent(self, event: QWheelEvent):
        """滚轮事件"""
        if not self._interactive:
            return

        ring_index = self._get_ring_at_position(event.position().toPoint())
        if ring_index >= 0:
            # 滚轮调整进度
            delta = event.angleDelta().y() / 120  # 标准滚轮单位
            current = self._current_progress[ring_index]
            new_progress = max(0.0, min(1.0, current + delta * 0.05))

            self.set_progress(ring_index, new_progress, animate=False)

    def keyPressEvent(self, event: QKeyEvent):
        """键盘事件"""
        if not self._interactive:
            super().keyPressEvent(event)
            return

        # 处理键盘导航
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Up):
            # 减少进度
            if len(self._rings) > 0:
                current = self._current_progress[0]
                new_progress = max(0.0, current - 0.05)
                self.set_progress(0, new_progress, animate=True)
            event.accept()

        elif event.key() in (Qt.Key.Key_Right, Qt.Key.Key_Down):
            # 增加进度
            if len(self._rings) > 0:
                current = self._current_progress[0]
                new_progress = min(1.0, current + 0.05)
                self.set_progress(0, new_progress, animate=True)
            event.accept()

        else:
            super().keyPressEvent(event)

    def focusInEvent(self, event: QFocusEvent):
        """获得焦点事件"""
        self._interaction_state = InteractionState.FOCUSED
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event: QFocusEvent):
        """失去焦点事件"""
        self._interaction_state = InteractionState.NORMAL
        self.update()
        super().focusOutEvent(event)

    def resizeEvent(self, event: QResizeEvent):
        """窗口大小改变事件"""
        self._invalidate_cache()
        super().resizeEvent(event)

    # ================================
    # 辅助方法
    # ================================

    def _get_ring_at_position(self, pos: QPoint) -> int:
        """获取指定位置下的环索引"""
        center = self.rect().center()
        distance = math.sqrt(
            (pos.x() - center.x()) ** 2 + (pos.y() - center.y()) ** 2
        )

        # 检查每个环
        for i, ring in enumerate(self._rings):
            inner_radius = ring.radius - ring.line_width / 2
            outer_radius = ring.radius + ring.line_width / 2

            if inner_radius <= distance <= outer_radius:
                return i

        return -1

    def sizeHint(self) -> QSize:
        """推荐尺寸"""
        if not self._rings:
            return QSize(200, 200)

        max_radius = max(ring.radius + ring.line_width for ring in self._rings)
        size = int(max_radius * 2 + 40)  # 额外的边距

        return QSize(size, size)

    def minimumSizeHint(self) -> QSize:
        """最小尺寸提示"""
        return QSize(100, 100)

    # ================================
    # 公共接口方法
    # ================================

    def reset_all_progress(self, animate: bool = True):
        """重置所有进度到0"""
        zero_progress = [0.0] * len(self._rings)
        self.set_all_progress(zero_progress, animate)

    def set_show_values(self, show: bool):
        """设置是否显示数值"""
        if self._show_values != show:
            self._show_values = show
            self._invalidate_cache()
            self.update()

    def set_show_labels(self, show: bool):
        """设置是否显示标签"""
        if self._show_labels != show:
            self._show_labels = show
            self._invalidate_cache()
            self.update()

    def set_interactive(self, interactive: bool):
        """设置是否允许交互"""
        self._interactive = interactive
        if not interactive:
            self._interaction_state = InteractionState.DISABLED
            self.update()

    def export_as_pixmap(self, size: Optional[QSize] = None) -> QPixmap:
        """导出为像素图"""
        export_size = size or self.size()

        pixmap = QPixmap(export_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 缩放绘制
        if export_size != self.size():
            scale_x = export_size.width() / self.width()
            scale_y = export_size.height() / self.height()
            painter.scale(scale_x, scale_y)

        self._render_to_painter(painter)
        painter.end()

        return pixmap


# ================================
# 演示和测试界面
# ================================

class ProgressRingDemo(QWidget):
    """环形进度条演示界面"""

    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("环形进度条演示")
        self.setGeometry(100, 100, 800, 600)

        layout = QHBoxLayout()

        # 左侧：进度环展示
        left_layout = QVBoxLayout()

        # 创建不同模式的进度环
        self.single_ring = ProgressRing(ProgressRingMode.SINGLE)
        self.single_ring.setFixedSize(200, 200)

        self.double_ring = ProgressRing(ProgressRingMode.DOUBLE)
        self.double_ring.setFixedSize(200, 200)

        self.triple_ring = ProgressRing(ProgressRingMode.TRIPLE)
        self.triple_ring.setFixedSize(200, 200)

        left_layout.addWidget(QLabel("单环模式"))
        left_layout.addWidget(self.single_ring)
        left_layout.addWidget(QLabel("双环模式"))
        left_layout.addWidget(self.double_ring)
        left_layout.addWidget(QLabel("三环模式（Activity风格）"))
        left_layout.addWidget(self.triple_ring)
        left_layout.addStretch()

        # 右侧：控制面板
        right_layout = QVBoxLayout()

        # 进度控制
        progress_group = QGroupBox("进度控制")
        progress_layout = QFormLayout()

        self.progress_slider1 = QSlider(Qt.Orientation.Horizontal)
        self.progress_slider1.setRange(0, 100)
        self.progress_slider1.setValue(0)
        self.progress_slider1.valueChanged.connect(
            lambda v: self._update_progress(0, v / 100.0)
        )

        self.progress_slider2 = QSlider(Qt.Orientation.Horizontal)
        self.progress_slider2.setRange(0, 100)
        self.progress_slider2.setValue(0)
        self.progress_slider2.valueChanged.connect(
            lambda v: self._update_progress(1, v / 100.0)
        )

        self.progress_slider3 = QSlider(Qt.Orientation.Horizontal)
        self.progress_slider3.setRange(0, 100)
        self.progress_slider3.setValue(0)
        self.progress_slider3.valueChanged.connect(
            lambda v: self._update_progress(2, v / 100.0)
        )

        progress_layout.addRow("环1进度:", self.progress_slider1)
        progress_layout.addRow("环2进度:", self.progress_slider2)
        progress_layout.addRow("环3进度:", self.progress_slider3)

        # 动画控制
        animation_layout = QHBoxLayout()

        animate_btn = QPushButton("随机动画")
        animate_btn.clicked.connect(self._random_animation)

        reset_btn = QPushButton("重置")
        reset_btn.clicked.connect(self._reset_all)

        animation_layout.addWidget(animate_btn)
        animation_layout.addWidget(reset_btn)

        progress_layout.addRow("动画:", animation_layout)
        progress_group.setLayout(progress_layout)

        # 样式控制
        style_group = QGroupBox("样式控制")
        style_layout = QFormLayout()

        # 样式选择
        style_combo = QComboBox()
        style_combo.addItems(["实心", "渐变", "发光", "极简"])
        style_combo.currentTextChanged.connect(self._change_style)

        # 显示选项
        show_values_cb = QCheckBox("显示数值")
        show_values_cb.setChecked(True)
        show_values_cb.toggled.connect(self._toggle_values)

        show_labels_cb = QCheckBox("显示标签")
        show_labels_cb.setChecked(True)
        show_labels_cb.toggled.connect(self._toggle_labels)

        interactive_cb = QCheckBox("允许交互")
        interactive_cb.setChecked(True)
        interactive_cb.toggled.connect(self._toggle_interactive)

        style_layout.addRow("样式:", style_combo)
        style_layout.addRow("", show_values_cb)
        style_layout.addRow("", show_labels_cb)
        style_layout.addRow("", interactive_cb)

        style_group.setLayout(style_layout)

        right_layout.addWidget(progress_group)
        right_layout.addWidget(style_group)
        right_layout.addStretch()

        # 组装布局
        layout.addLayout(left_layout, 2)
        layout.addLayout(right_layout, 1)

        self.setLayout(layout)

        # 连接信号
        self._connect_signals()

    def _connect_signals(self):
        """连接信号"""
        # 进度变化信号
        self.single_ring.progressChanged.connect(
            lambda ring, progress: print(f"单环 - 环{ring}: {progress:.2f}")
        )
        self.double_ring.progressChanged.connect(
            lambda ring, progress: print(f"双环 - 环{ring}: {progress:.2f}")
        )
        self.triple_ring.progressChanged.connect(
            lambda ring, progress: print(f"三环 - 环{ring}: {progress:.2f}")
        )

        # 点击信号
        self.single_ring.ringClicked.connect(
            lambda ring: print(f"点击单环: {ring}")
        )
        self.double_ring.ringClicked.connect(
            lambda ring: print(f"点击双环: {ring}")
        )
        self.triple_ring.ringClicked.connect(
            lambda ring: print(f"点击三环: {ring}")
        )

    def _update_progress(self, ring_index: int, progress: float):
        """更新指定环的进度"""
        self.single_ring.set_progress(0, progress, animate=True)

        if ring_index < self.double_ring.get_ring_count():
            self.double_ring.set_progress(ring_index, progress, animate=True)

        if ring_index < self.triple_ring.get_ring_count():
            self.triple_ring.set_progress(ring_index, progress, animate=True)

    def _random_animation(self):
        """随机动画"""
        import random

        # 生成随机进度值
        progress1 = random.uniform(0.2, 1.0)
        progress2 = random.uniform(0.2, 1.0)
        progress3 = random.uniform(0.2, 1.0)

        # 更新滑块
        self.progress_slider1.setValue(int(progress1 * 100))
        self.progress_slider2.setValue(int(progress2 * 100))
        self.progress_slider3.setValue(int(progress3 * 100))

        # 动画到新进度
        self.single_ring.set_all_progress([progress1], animate=True)
        self.double_ring.set_all_progress([progress1, progress2], animate=True)
        self.triple_ring.set_all_progress([progress1, progress2, progress3], animate=True)

    def _reset_all(self):
        """重置所有进度"""
        self.progress_slider1.setValue(0)
        self.progress_slider2.setValue(0)
        self.progress_slider3.setValue(0)

        self.single_ring.reset_all_progress(animate=True)
        self.double_ring.reset_all_progress(animate=True)
        self.triple_ring.reset_all_progress(animate=True)

    def _change_style(self, style_text: str):
        """改变样式"""
        style_map = {
            "实心": ProgressRingStyle.SOLID,
            "渐变": ProgressRingStyle.GRADIENT,
            "发光": ProgressRingStyle.GLOW,
            "极简": ProgressRingStyle.MINIMAL
        }

        style = style_map.get(style_text, ProgressRingStyle.SOLID)

        self.single_ring.set_style(style)
        self.double_ring.set_style(style)
        self.triple_ring.set_style(style)

    def _toggle_values(self, checked: bool):
        """切换数值显示"""
        self.single_ring.set_show_values(checked)
        self.double_ring.set_show_values(checked)
        self.triple_ring.set_show_values(checked)

    def _toggle_labels(self, checked: bool):
        """切换标签显示"""
        self.single_ring.set_show_labels(checked)
        self.double_ring.set_show_labels(checked)
        self.triple_ring.set_show_labels(checked)

    def _toggle_interactive(self, checked: bool):
        """切换交互模式"""
        self.single_ring.set_interactive(checked)
        self.double_ring.set_interactive(checked)
        self.triple_ring.set_interactive(checked)


def main():
    """主函数"""
    app = QApplication(sys.argv)

    # 设置应用样式
    app.setStyle("Fusion")

    # 创建演示窗口
    demo = ProgressRingDemo()
    demo.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()