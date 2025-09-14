"""
AI智能减脂监控系统 - 苹果风格按钮组件
文件位置: src/fitness_tracker/ui/widgets/apple_button.py

功能特性:
- 完整的苹果设计语言按钮组件
- 多种按钮变体（Primary、Secondary、Tertiary、Destructive）
- 多种尺寸规格（Large、Medium、Small、Compact）
- 完整状态管理（Normal、Hover、Pressed、Disabled、Loading）
- 图标和文字的灵活布局组合
- 自定义颜色主题和圆角支持
- 流畅的动画过渡效果
- 加载状态和进度指示器
- 完整的无障碍访问支持
- 键盘导航和快捷键支持
- 触摸和手势识别
- 多主题自动切换（浅色/深色）
"""

import sys
import math
from typing import Optional, Dict, Any, Union, Callable, List
from enum import Enum, auto
from dataclasses import dataclass
from PyQt6.QtWidgets import (
    QPushButton, QApplication, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QProgressBar, QGraphicsDropShadowEffect, QSizePolicy,
    QMainWindow
)
from PyQt6.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect, QSize,
    QPoint, pyqtSignal, QSequentialAnimationGroup, QParallelAnimationGroup,
    QAbstractAnimation, QVariantAnimation, pyqtProperty
)
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QFontMetrics, QIcon,
    QPalette, QPixmap, QPainterPath, QLinearGradient, QRadialGradient,
    QKeySequence, QAction, QCursor, QMouseEvent, QKeyEvent, QFocusEvent,
    QEnterEvent, QLeaveEvent, QResizeEvent, QPaintEvent
)

# 导入核心模块（假设已经完成）
try:
    from ...core import (
        settings, FitnessTrackerException, ValidationError,
        ThemeConstants, UXUtils
    )
except ImportError:
    # 开发时的模拟导入
    class MockSettings:
        apple_colors = type('Colors', (), {
            'system_blue': '#007AFF',
            'system_green': '#34C759',
            'system_red': '#FF3B30',
            'system_orange': '#FF9500',
            'system_gray': '#8E8E93',
            'system_gray5': '#E5E5EA',
            'system_background': '#FFFFFF',
            'secondary_system_background': '#F2F2F7',
            'label_primary': '#000000',
            'label_secondary': '#3C3C43',
            'dark_system_background': '#000000',
            'dark_secondary_system_background': '#1C1C1E',
            'dark_label_primary': '#FFFFFF',
            'dark_label_secondary': '#EBEBF5'
        })()
        apple_fonts = type('Fonts', (), {
            'system_font_family': ['SF Pro Display', 'Segoe UI', 'Arial'],
            'body': 17,
            'callout': 16,
            'footnote': 13
        })()
        ui = type('UI', (), {
            'corner_radius': 12,
            'animation_duration': 250
        })()

        def is_dark_mode(self):
            return False

    settings = MockSettings()

    class MockException(Exception):
        pass
    FitnessTrackerException = MockException
    ValidationError = MockException

    class MockTheme:
        BORDER_RADIUS_MEDIUM = 8
        ANIMATION_NORMAL = 250
        SHADOW_LIGHT = "0 1px 3px rgba(0,0,0,0.12)"
    ThemeConstants = MockTheme()

    class MockUX:
        @staticmethod
        def create_progress_bar(*args, **kwargs):
            return "Progress"
    UXUtils = MockUX()


# ================================
# 按钮变体和尺寸枚举
# ================================

class AppleButtonVariant(Enum):
    """苹果按钮变体类型"""
    PRIMARY = "primary"           # 主要按钮 - 蓝色填充
    SECONDARY = "secondary"       # 次要按钮 - 灰色边框
    TERTIARY = "tertiary"        # 第三级按钮 - 无边框
    DESTRUCTIVE = "destructive"   # 破坏性按钮 - 红色
    SUCCESS = "success"          # 成功按钮 - 绿色
    WARNING = "warning"          # 警告按钮 - 橙色
    GHOST = "ghost"              # 幽灵按钮 - 透明背景
    LINK = "link"                # 链接按钮 - 仅文字


class AppleButtonSize(Enum):
    """苹果按钮尺寸规格"""
    LARGE = "large"         # 大按钮 - 48px高度
    MEDIUM = "medium"       # 中等按钮 - 40px高度
    SMALL = "small"         # 小按钮 - 32px高度
    COMPACT = "compact"     # 紧凑按钮 - 28px高度


class AppleButtonState(Enum):
    """按钮状态"""
    NORMAL = auto()
    HOVER = auto()
    PRESSED = auto()
    DISABLED = auto()
    LOADING = auto()
    FOCUSED = auto()


class AppleButtonIconPosition(Enum):
    """图标位置"""
    LEFT = "left"
    RIGHT = "right"
    TOP = "top"
    BOTTOM = "bottom"
    ONLY = "only"      # 仅图标


# ================================
# 按钮配置数据类
# ================================

@dataclass
class AppleButtonConfig:
    """按钮配置数据类"""
    # 基础属性
    variant: AppleButtonVariant = AppleButtonVariant.PRIMARY
    size: AppleButtonSize = AppleButtonSize.MEDIUM

    # 内容
    text: str = ""
    icon: Optional[QIcon] = None
    icon_position: AppleButtonIconPosition = AppleButtonIconPosition.LEFT

    # 尺寸
    width: Optional[int] = None
    height: Optional[int] = None
    min_width: Optional[int] = None

    # 样式
    corner_radius: Optional[int] = None
    border_width: int = 1

    # 颜色自定义
    custom_background_color: Optional[str] = None
    custom_text_color: Optional[str] = None
    custom_border_color: Optional[str] = None

    # 动画
    enable_animations: bool = True
    animation_duration: int = 250

    # 状态
    enabled: bool = True
    loading: bool = False

    # 无障碍
    accessible_name: Optional[str] = None
    accessible_description: Optional[str] = None

    # 快捷键
    shortcut: Optional[QKeySequence] = None

    # 自动行为
    auto_repeat: bool = False
    auto_default: bool = False


# ================================
# 苹果风格按钮主组件
# ================================

class AppleButton(QPushButton):
    """
    苹果风格按钮组件

    特性:
    - 完整的苹果设计语言支持
    - 多种变体和尺寸
    - 流畅的动画效果
    - 完整的状态管理
    - 无障碍访问支持
    """

    # 自定义信号
    longPressed = pyqtSignal()
    stateChanged = pyqtSignal(AppleButtonState)
    loadingStarted = pyqtSignal()
    loadingFinished = pyqtSignal()

    def __init__(
        self,
        text: str = "",
        parent: Optional[QWidget] = None,
        config: Optional[AppleButtonConfig] = None
    ):
        """
        初始化苹果按钮

        Args:
            text: 按钮文字
            parent: 父控件
            config: 按钮配置
        """
        super().__init__(parent)

        # 配置
        self._config = config or AppleButtonConfig()
        if text:
            self._config.text = text

        # 状态管理
        self._current_state = AppleButtonState.NORMAL
        self._previous_state = AppleButtonState.NORMAL
        self._mouse_pressed = False
        self._loading = False

        # 动画系统
        self._animations = {}
        self._animation_group = QParallelAnimationGroup(self)
        self._setup_animations()

        # 加载指示器
        self._loading_progress = 0.0
        self._loading_timer = QTimer(self)
        self._loading_timer.timeout.connect(self._update_loading_animation)

        # 长按支持
        self._long_press_timer = QTimer(self)
        self._long_press_timer.setSingleShot(True)
        self._long_press_timer.timeout.connect(self._on_long_press)
        self._long_press_duration = 500  # 500ms

        # 主题追踪
        self._is_dark_mode = settings.is_dark_mode()

        # 颜色缓存
        self._color_cache = {}

        # 初始化UI
        self._setup_ui()
        self._setup_style()
        self._setup_accessibility()
        self._setup_shortcuts()

        # 连接信号
        self._connect_signals()

    def _setup_ui(self):
        """设置用户界面"""
        # 设置基本属性
        self.setText(self._config.text)

        if self._config.icon:
            self.setIcon(self._config.icon)

        # 设置尺寸策略
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

        # 设置焦点策略
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

        # 启用鼠标追踪以支持悬停效果
        self.setMouseTracking(True)

        # 设置游标
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        # 应用尺寸配置
        self._apply_size_config()

    def _setup_style(self):
        """设置按钮样式"""
        # 移除默认样式
        self.setFlat(True)

        # 设置字体
        font = QFont()
        font.setFamilies(settings.apple_fonts.system_font_family)

        # 根据尺寸设置字体大小
        size_font_map = {
            AppleButtonSize.LARGE: settings.apple_fonts.body,
            AppleButtonSize.MEDIUM: settings.apple_fonts.callout,
            AppleButtonSize.SMALL: settings.apple_fonts.footnote,
            AppleButtonSize.COMPACT: settings.apple_fonts.footnote
        }

        font.setPointSize(size_font_map.get(self._config.size, settings.apple_fonts.callout))
        font.setWeight(QFont.Weight.Medium)
        self.setFont(font)

        # 设置阴影效果
        if self._config.variant in [AppleButtonVariant.PRIMARY, AppleButtonVariant.DESTRUCTIVE]:
            shadow = QGraphicsDropShadowEffect()
            shadow.setBlurRadius(8)
            shadow.setOffset(0, 2)
            shadow.setColor(QColor(0, 0, 0, 30))
            self.setGraphicsEffect(shadow)

    def _apply_size_config(self):
        """应用尺寸配置"""
        # 尺寸映射
        size_config = {
            AppleButtonSize.LARGE: {'height': 48, 'min_width': 120, 'padding': (16, 24)},
            AppleButtonSize.MEDIUM: {'height': 40, 'min_width': 100, 'padding': (12, 20)},
            AppleButtonSize.SMALL: {'height': 32, 'min_width': 80, 'padding': (8, 16)},
            AppleButtonSize.COMPACT: {'height': 28, 'min_width': 60, 'padding': (6, 12)}
        }

        config = size_config.get(self._config.size, size_config[AppleButtonSize.MEDIUM])

        # 设置高度
        height = self._config.height or config['height']
        self.setFixedHeight(height)

        # 设置最小宽度
        min_width = self._config.min_width or config['min_width']
        self.setMinimumWidth(min_width)

        if self._config.width:
            self.setFixedWidth(self._config.width)

        # 设置内容边距
        padding_v, padding_h = config['padding']
        self.setContentsMargins(padding_h, padding_v, padding_h, padding_v)

    def _setup_animations(self):
        """设置动画系统"""
        if not self._config.enable_animations:
            return

        # 背景颜色动画
        self._bg_color_animation = QVariantAnimation(self)
        self._bg_color_animation.setDuration(self._config.animation_duration)
        self._bg_color_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._bg_color_animation.valueChanged.connect(self._on_bg_color_changed)

        # 边框颜色动画
        self._border_color_animation = QVariantAnimation(self)
        self._border_color_animation.setDuration(self._config.animation_duration)
        self._border_color_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._border_color_animation.valueChanged.connect(self._on_border_color_changed)

        # 文字颜色动画
        self._text_color_animation = QVariantAnimation(self)
        self._text_color_animation.setDuration(self._config.animation_duration)
        self._text_color_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._text_color_animation.valueChanged.connect(self._on_text_color_changed)

        # 缩放动画（用于按压效果）
        self._scale_animation = QVariantAnimation(self)
        self._scale_animation.setDuration(150)
        self._scale_animation.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._scale_animation.valueChanged.connect(self._on_scale_changed)

        # 将动画添加到组中
        self._animations = {
            'background': self._bg_color_animation,
            'border': self._border_color_animation,
            'text': self._text_color_animation,
            'scale': self._scale_animation
        }

    def _setup_accessibility(self):
        """设置无障碍访问"""
        if self._config.accessible_name:
            self.setAccessibleName(self._config.accessible_name)
        elif self._config.text:
            self.setAccessibleName(self._config.text)

        if self._config.accessible_description:
            self.setAccessibleDescription(self._config.accessible_description)

        # 设置角色
        self.setAccessibleDescription("按钮")

    def _setup_shortcuts(self):
        """设置快捷键"""
        if self._config.shortcut:
            self.setShortcut(self._config.shortcut)

        if self._config.auto_default:
            self.setAutoDefault(True)

    def _connect_signals(self):
        """连接信号"""
        # 基本点击信号已由父类处理
        pass

    # ================================
    # 颜色计算和缓存
    # ================================

    def _get_colors_for_state(self, state: AppleButtonState) -> Dict[str, QColor]:
        """
        获取指定状态的颜色方案

        Args:
            state: 按钮状态

        Returns:
            颜色字典
        """
        cache_key = f"{self._config.variant.value}_{state.name}_{self._is_dark_mode}"

        if cache_key in self._color_cache:
            return self._color_cache[cache_key]

        colors = self._calculate_colors_for_state(state)
        self._color_cache[cache_key] = colors

        return colors

    def _calculate_colors_for_state(self, state: AppleButtonState) -> Dict[str, QColor]:
        """计算指定状态的颜色"""
        variant = self._config.variant
        is_dark = self._is_dark_mode

        # 基础颜色定义
        if is_dark:
            base_bg = settings.apple_colors.dark_system_background
            base_text = settings.apple_colors.dark_label_primary
            secondary_bg = settings.apple_colors.dark_secondary_system_background
            secondary_text = settings.apple_colors.dark_label_secondary
        else:
            base_bg = settings.apple_colors.system_background
            base_text = settings.apple_colors.label_primary
            secondary_bg = settings.apple_colors.secondary_system_background
            secondary_text = settings.apple_colors.label_secondary

        # 变体颜色映射
        variant_colors = {
            AppleButtonVariant.PRIMARY: settings.apple_colors.system_blue,
            AppleButtonVariant.DESTRUCTIVE: settings.apple_colors.system_red,
            AppleButtonVariant.SUCCESS: settings.apple_colors.system_green,
            AppleButtonVariant.WARNING: settings.apple_colors.system_orange,
            AppleButtonVariant.SECONDARY: settings.apple_colors.system_gray5,
            AppleButtonVariant.TERTIARY: 'transparent',
            AppleButtonVariant.GHOST: 'transparent',
            AppleButtonVariant.LINK: 'transparent'
        }

        base_color = variant_colors.get(variant, settings.apple_colors.system_blue)

        # 根据状态调整颜色
        if state == AppleButtonState.NORMAL:
            if variant in [AppleButtonVariant.PRIMARY, AppleButtonVariant.DESTRUCTIVE,
                          AppleButtonVariant.SUCCESS, AppleButtonVariant.WARNING]:
                bg_color = QColor(base_color)
                text_color = QColor('#FFFFFF')
                border_color = bg_color
            elif variant == AppleButtonVariant.SECONDARY:
                bg_color = QColor(base_color)
                text_color = QColor(base_text)
                border_color = QColor(settings.apple_colors.system_gray)
            else:  # TERTIARY, GHOST, LINK
                bg_color = QColor(0, 0, 0, 0)  # 透明
                text_color = QColor(base_color if base_color != 'transparent' else settings.apple_colors.system_blue)
                border_color = QColor(0, 0, 0, 0)

        elif state == AppleButtonState.HOVER:
            if variant in [AppleButtonVariant.PRIMARY, AppleButtonVariant.DESTRUCTIVE,
                          AppleButtonVariant.SUCCESS, AppleButtonVariant.WARNING]:
                bg_color = QColor(base_color)
                bg_color.setAlpha(220)  # 稍微透明
                text_color = QColor('#FFFFFF')
                border_color = bg_color
            elif variant == AppleButtonVariant.SECONDARY:
                bg_color = QColor(settings.apple_colors.system_gray5)
                bg_color.setAlpha(180)
                text_color = QColor(base_text)
                border_color = QColor(settings.apple_colors.system_gray)
            else:
                bg_color = QColor(base_color if base_color != 'transparent' else settings.apple_colors.system_blue)
                bg_color.setAlpha(30)
                text_color = QColor(base_color if base_color != 'transparent' else settings.apple_colors.system_blue)
                border_color = QColor(0, 0, 0, 0)

        elif state == AppleButtonState.PRESSED:
            if variant in [AppleButtonVariant.PRIMARY, AppleButtonVariant.DESTRUCTIVE,
                          AppleButtonVariant.SUCCESS, AppleButtonVariant.WARNING]:
                bg_color = QColor(base_color)
                bg_color = bg_color.darker(110)
                text_color = QColor('#FFFFFF')
                border_color = bg_color
            elif variant == AppleButtonVariant.SECONDARY:
                bg_color = QColor(settings.apple_colors.system_gray5)
                bg_color.setAlpha(120)
                text_color = QColor(base_text)
                border_color = QColor(settings.apple_colors.system_gray)
            else:
                bg_color = QColor(base_color if base_color != 'transparent' else settings.apple_colors.system_blue)
                bg_color.setAlpha(60)
                text_color = QColor(base_color if base_color != 'transparent' else settings.apple_colors.system_blue)
                border_color = QColor(0, 0, 0, 0)

        elif state == AppleButtonState.DISABLED:
            if variant in [AppleButtonVariant.PRIMARY, AppleButtonVariant.DESTRUCTIVE,
                          AppleButtonVariant.SUCCESS, AppleButtonVariant.WARNING]:
                bg_color = QColor(settings.apple_colors.system_gray)
                bg_color.setAlpha(120)
                text_color = QColor(settings.apple_colors.system_gray)
                border_color = bg_color
            else:
                bg_color = QColor(0, 0, 0, 0)
                text_color = QColor(settings.apple_colors.system_gray)
                border_color = QColor(settings.apple_colors.system_gray)
                border_color.setAlpha(60)

        elif state == AppleButtonState.LOADING:
            # 加载状态使用正常状态的颜色但稍微暗一些
            normal_colors = self._calculate_colors_for_state(AppleButtonState.NORMAL)
            bg_color = normal_colors['background']
            bg_color.setAlpha(180)
            text_color = normal_colors['text']
            text_color.setAlpha(180)
            border_color = normal_colors['border']
            border_color.setAlpha(180)

        else:  # FOCUSED
            # 焦点状态基于正常状态
            normal_colors = self._calculate_colors_for_state(AppleButtonState.NORMAL)
            bg_color = normal_colors['background']
            text_color = normal_colors['text']
            border_color = QColor(settings.apple_colors.system_blue)

        # 应用自定义颜色覆盖
        if self._config.custom_background_color:
            bg_color = QColor(self._config.custom_background_color)

        if self._config.custom_text_color:
            text_color = QColor(self._config.custom_text_color)

        if self._config.custom_border_color:
            border_color = QColor(self._config.custom_border_color)

        return {
            'background': bg_color,
            'text': text_color,
            'border': border_color
        }

    # ================================
    # 状态管理
    # ================================

    def _set_state(self, new_state: AppleButtonState):
        """设置按钮状态"""
        if new_state == self._current_state:
            return

        self._previous_state = self._current_state
        self._current_state = new_state

        # 发出状态变更信号
        self.stateChanged.emit(new_state)

        # 更新视觉状态
        self._update_visual_state()

        # 更新无障碍状态
        self._update_accessibility_state()

    def _update_visual_state(self):
        """更新视觉状态"""
        if not self._config.enable_animations:
            self.update()
            return

        # 获取目标颜色
        target_colors = self._get_colors_for_state(self._current_state)
        current_colors = self._get_colors_for_state(self._previous_state)

        # 停止现有动画
        for animation in self._animations.values():
            if animation.state() == QAbstractAnimation.State.Running:
                animation.stop()

        # 启动颜色过渡动画
        self._bg_color_animation.setStartValue(current_colors['background'])
        self._bg_color_animation.setEndValue(target_colors['background'])
        self._bg_color_animation.start()

        self._border_color_animation.setStartValue(current_colors['border'])
        self._border_color_animation.setEndValue(target_colors['border'])
        self._border_color_animation.start()

        self._text_color_animation.setStartValue(current_colors['text'])
        self._text_color_animation.setEndValue(target_colors['text'])
        self._text_color_animation.start()

        # 按压缩放动画
        if self._current_state == AppleButtonState.PRESSED:
            self._scale_animation.setStartValue(1.0)
            self._scale_animation.setEndValue(0.96)
            self._scale_animation.start()
        else:
            self._scale_animation.setStartValue(0.96)
            self._scale_animation.setEndValue(1.0)
            self._scale_animation.start()

    def _update_accessibility_state(self):
        """更新无障碍状态"""
        state_descriptions = {
            AppleButtonState.NORMAL: "",
            AppleButtonState.HOVER: "",
            AppleButtonState.PRESSED: "按下",
            AppleButtonState.DISABLED: "禁用",
            AppleButtonState.LOADING: "加载中",
            AppleButtonState.FOCUSED: "获得焦点"
        }

        description = state_descriptions.get(self._current_state, "")
        if description:
            current_desc = self.accessibleDescription()
            base_desc = current_desc.split(" - ")[0] if " - " in current_desc else current_desc
            self.setAccessibleDescription(f"{base_desc} - {description}")

    # ================================
    # 动画回调函数
    # ================================

    def _on_bg_color_changed(self, color: QColor):
        """背景颜色动画回调"""
        self._current_bg_color = color
        self.update()

    def _on_border_color_changed(self, color: QColor):
        """边框颜色动画回调"""
        self._current_border_color = color
        self.update()

    def _on_text_color_changed(self, color: QColor):
        """文字颜色动画回调"""
        self._current_text_color = color
        self.update()

    def _on_scale_changed(self, scale: float):
        """缩放动画回调"""
        self._current_scale = scale
        self.update()

    # ================================
    # 加载状态管理
    # ================================

    def start_loading(self):
        """开始加载状态"""
        if self._loading:
            return

        self._loading = True
        self._set_state(AppleButtonState.LOADING)

        # 启动加载动画
        self._loading_progress = 0.0
        self._loading_timer.start(50)  # 20 FPS

        # 发出信号
        self.loadingStarted.emit()

        # 禁用点击
        self.setEnabled(False)

    def stop_loading(self):
        """停止加载状态"""
        if not self._loading:
            return

        self._loading = False
        self._loading_timer.stop()

        # 恢复正常状态
        self.setEnabled(self._config.enabled)
        self._set_state(AppleButtonState.NORMAL)

        # 发出信号
        self.loadingFinished.emit()

    def _update_loading_animation(self):
        """更新加载动画"""
        self._loading_progress += 0.1
        if self._loading_progress > 1.0:
            self._loading_progress = 0.0

        self.update()

    # ================================
    # 事件处理
    # ================================

    def enterEvent(self, event: QEnterEvent):
        """鼠标进入事件"""
        super().enterEvent(event)
        if self.isEnabled() and not self._loading:
            self._set_state(AppleButtonState.HOVER)

    def leaveEvent(self, event: QLeaveEvent):
        """鼠标离开事件"""
        super().leaveEvent(event)
        if self.isEnabled() and not self._loading:
            if self.hasFocus():
                self._set_state(AppleButtonState.FOCUSED)
            else:
                self._set_state(AppleButtonState.NORMAL)

    def mousePressEvent(self, event: QMouseEvent):
        """鼠标按下事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self._mouse_pressed = True
            if self.isEnabled() and not self._loading:
                self._set_state(AppleButtonState.PRESSED)

                # 启动长按计时器
                self._long_press_timer.start(self._long_press_duration)

        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """鼠标释放事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self._mouse_pressed = False
            self._long_press_timer.stop()

            if self.isEnabled() and not self._loading:
                if self.rect().contains(event.pos()):
                    self._set_state(AppleButtonState.HOVER)
                else:
                    self._set_state(AppleButtonState.NORMAL)

        super().mouseReleaseEvent(event)

    def focusInEvent(self, event: QFocusEvent):
        """获得焦点事件"""
        super().focusInEvent(event)
        if self.isEnabled() and not self._loading:
            self._set_state(AppleButtonState.FOCUSED)

    def focusOutEvent(self, event: QFocusEvent):
        """失去焦点事件"""
        super().focusOutEvent(event)
        if self.isEnabled() and not self._loading:
            self._set_state(AppleButtonState.NORMAL)

    def keyPressEvent(self, event: QKeyEvent):
        """按键事件"""
        if event.key() in [Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space]:
            if self.isEnabled() and not self._loading:
                self._set_state(AppleButtonState.PRESSED)

        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent):
        """按键释放事件"""
        if event.key() in [Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space]:
            if self.isEnabled() and not self._loading:
                self._set_state(AppleButtonState.FOCUSED)

        super().keyReleaseEvent(event)

    def changeEvent(self, event):
        """状态改变事件"""
        super().changeEvent(event)

        if event.type() == event.Type.EnabledChange:
            if self.isEnabled():
                self._set_state(AppleButtonState.NORMAL)
            else:
                self._set_state(AppleButtonState.DISABLED)

        elif event.type() == event.Type.ApplicationPaletteChange:
            # 主题改变时清除颜色缓存
            self._is_dark_mode = settings.is_dark_mode()
            self._color_cache.clear()
            self.update()

    def _on_long_press(self):
        """长按事件处理"""
        if self._mouse_pressed and self.isEnabled():
            self.longPressed.emit()

    # ================================
    # 绘制系统
    # ================================

    def paintEvent(self, event: QPaintEvent):
        """绘制事件"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # 获取绘制区域
        rect = self.rect()

        # 应用缩放变换
        if hasattr(self, '_current_scale') and self._current_scale != 1.0:
            center = rect.center()
            painter.translate(center)
            painter.scale(self._current_scale, self._current_scale)
            painter.translate(-center)

        # 绘制背景和边框
        self._draw_background(painter, rect)

        # 绘制内容
        if self._loading:
            self._draw_loading_content(painter, rect)
        else:
            self._draw_normal_content(painter, rect)

        # 绘制焦点指示器
        if self._current_state == AppleButtonState.FOCUSED:
            self._draw_focus_indicator(painter, rect)

    def _draw_background(self, painter: QPainter, rect: QRect):
        """绘制背景和边框"""
        # 获取当前颜色
        if hasattr(self, '_current_bg_color'):
            bg_color = self._current_bg_color
        else:
            colors = self._get_colors_for_state(self._current_state)
            bg_color = colors['background']

        if hasattr(self, '_current_border_color'):
            border_color = self._current_border_color
        else:
            colors = self._get_colors_for_state(self._current_state)
            border_color = colors['border']

        # 计算圆角半径
        corner_radius = self._config.corner_radius or settings.ui.corner_radius

        # 创建路径
        path = QPainterPath()
        path.addRoundedRect(rect, corner_radius, corner_radius)

        # 绘制背景
        if bg_color.alpha() > 0:
            painter.fillPath(path, QBrush(bg_color))

        # 绘制边框
        if border_color.alpha() > 0 and self._config.border_width > 0:
            painter.strokePath(path, QPen(border_color, self._config.border_width))

    def _draw_normal_content(self, painter: QPainter, rect: QRect):
        """绘制正常内容"""
        # 获取文字颜色
        if hasattr(self, '_current_text_color'):
            text_color = self._current_text_color
        else:
            colors = self._get_colors_for_state(self._current_state)
            text_color = colors['text']

        painter.setPen(QPen(text_color))
        painter.setFont(self.font())

        # 计算内容布局
        content_rect = rect.adjusted(
            self.contentsMargins().left(),
            self.contentsMargins().top(),
            -self.contentsMargins().right(),
            -self.contentsMargins().bottom()
        )

        # 绘制图标和文字
        if self._config.icon and self._config.text:
            self._draw_icon_and_text(painter, content_rect, text_color)
        elif self._config.icon:
            self._draw_icon_only(painter, content_rect, text_color)
        elif self._config.text:
            self._draw_text_only(painter, content_rect, text_color)

    def _draw_icon_and_text(self, painter: QPainter, rect: QRect, color: QColor):
        """绘制图标和文字组合"""
        icon_size = QSize(16, 16)  # 默认图标大小
        spacing = 8  # 图标和文字间距

        # 根据尺寸调整图标大小
        size_icon_map = {
            AppleButtonSize.LARGE: QSize(20, 20),
            AppleButtonSize.MEDIUM: QSize(16, 16),
            AppleButtonSize.SMALL: QSize(14, 14),
            AppleButtonSize.COMPACT: QSize(12, 12)
        }

        icon_size = size_icon_map.get(self._config.size, QSize(16, 16))

        # 计算文字大小
        font_metrics = QFontMetrics(self.font())
        text_size = font_metrics.size(Qt.TextFlag.TextSingleLine, self._config.text)

        # 根据图标位置布局
        if self._config.icon_position == AppleButtonIconPosition.LEFT:
            total_width = icon_size.width() + spacing + text_size.width()
            start_x = rect.center().x() - total_width // 2

            # 绘制图标
            icon_rect = QRect(start_x, rect.center().y() - icon_size.height() // 2,
                            icon_size.width(), icon_size.height())
            self._config.icon.paint(painter, icon_rect)

            # 绘制文字
            text_rect = QRect(start_x + icon_size.width() + spacing,
                            rect.center().y() - text_size.height() // 2,
                            text_size.width(), text_size.height())
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self._config.text)

        elif self._config.icon_position == AppleButtonIconPosition.RIGHT:
            total_width = text_size.width() + spacing + icon_size.width()
            start_x = rect.center().x() - total_width // 2

            # 绘制文字
            text_rect = QRect(start_x, rect.center().y() - text_size.height() // 2,
                            text_size.width(), text_size.height())
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self._config.text)

            # 绘制图标
            icon_rect = QRect(start_x + text_size.width() + spacing,
                            rect.center().y() - icon_size.height() // 2,
                            icon_size.width(), icon_size.height())
            self._config.icon.paint(painter, icon_rect)

        elif self._config.icon_position == AppleButtonIconPosition.TOP:
            total_height = icon_size.height() + spacing + text_size.height()
            start_y = rect.center().y() - total_height // 2

            # 绘制图标
            icon_rect = QRect(rect.center().x() - icon_size.width() // 2,
                            start_y, icon_size.width(), icon_size.height())
            self._config.icon.paint(painter, icon_rect)

            # 绘制文字
            text_rect = QRect(rect.center().x() - text_size.width() // 2,
                            start_y + icon_size.height() + spacing,
                            text_size.width(), text_size.height())
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self._config.text)

        elif self._config.icon_position == AppleButtonIconPosition.BOTTOM:
            total_height = text_size.height() + spacing + icon_size.height()
            start_y = rect.center().y() - total_height // 2

            # 绘制文字
            text_rect = QRect(rect.center().x() - text_size.width() // 2,
                            start_y, text_size.width(), text_size.height())
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self._config.text)

            # 绘制图标
            icon_rect = QRect(rect.center().x() - icon_size.width() // 2,
                            start_y + text_size.height() + spacing,
                            icon_size.width(), icon_size.height())
            self._config.icon.paint(painter, icon_rect)

    def _draw_icon_only(self, painter: QPainter, rect: QRect, color: QColor):
        """绘制仅图标"""
        icon_size = QSize(20, 20)

        # 根据尺寸调整
        size_icon_map = {
            AppleButtonSize.LARGE: QSize(24, 24),
            AppleButtonSize.MEDIUM: QSize(20, 20),
            AppleButtonSize.SMALL: QSize(16, 16),
            AppleButtonSize.COMPACT: QSize(14, 14)
        }

        icon_size = size_icon_map.get(self._config.size, QSize(20, 20))

        # 居中绘制
        icon_rect = QRect(rect.center().x() - icon_size.width() // 2,
                         rect.center().y() - icon_size.height() // 2,
                         icon_size.width(), icon_size.height())

        self._config.icon.paint(painter, icon_rect)

    def _draw_text_only(self, painter: QPainter, rect: QRect, color: QColor):
        """绘制仅文字"""
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._config.text)

    def _draw_loading_content(self, painter: QPainter, rect: QRect):
        """绘制加载状态内容"""
        # 获取文字颜色（稍微透明）
        colors = self._get_colors_for_state(AppleButtonState.LOADING)
        text_color = colors['text']

        painter.setPen(QPen(text_color))
        painter.setFont(self.font())

        # 计算内容区域
        content_rect = rect.adjusted(
            self.contentsMargins().left(),
            self.contentsMargins().top(),
            -self.contentsMargins().right(),
            -self.contentsMargins().bottom()
        )

        # 绘制加载指示器
        self._draw_loading_indicator(painter, content_rect)

        # 如果有文字，在指示器旁边显示
        if self._config.text:
            loading_text = "加载中..."
            painter.drawText(content_rect, Qt.AlignmentFlag.AlignCenter, loading_text)

    def _draw_loading_indicator(self, painter: QPainter, rect: QRect):
        """绘制加载指示器"""
        center = rect.center()
        radius = min(rect.width(), rect.height()) // 6

        painter.save()
        painter.translate(center)

        # 绘制旋转的圆弧
        angle = self._loading_progress * 360
        painter.rotate(angle)

        # 绘制圆弧
        arc_rect = QRect(-radius, -radius, radius * 2, radius * 2)
        painter.drawArc(arc_rect, 0, 270 * 16)  # 270度圆弧

        painter.restore()

    def _draw_focus_indicator(self, painter: QPainter, rect: QRect):
        """绘制焦点指示器"""
        # 使用系统蓝色绘制焦点环
        focus_color = QColor(settings.apple_colors.system_blue)
        focus_color.setAlpha(100)

        painter.setPen(QPen(focus_color, 2))
        painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))

        # 绘制外围的焦点环
        focus_rect = rect.adjusted(-2, -2, 2, 2)
        corner_radius = (self._config.corner_radius or settings.ui.corner_radius) + 2

        path = QPainterPath()
        path.addRoundedRect(focus_rect, corner_radius, corner_radius)
        painter.drawPath(path)

    # ================================
    # 公共方法和属性
    # ================================

    @property
    def config(self) -> AppleButtonConfig:
        """获取按钮配置"""
        return self._config

    @config.setter
    def config(self, config: AppleButtonConfig):
        """设置按钮配置"""
        self._config = config
        self._color_cache.clear()  # 清除颜色缓存
        self._setup_ui()
        self._setup_style()
        self._apply_size_config()
        self.update()

    @property
    def current_state(self) -> AppleButtonState:
        """获取当前状态"""
        return self._current_state

    @property
    def is_loading(self) -> bool:
        """是否处于加载状态"""
        return self._loading

    def set_variant(self, variant: AppleButtonVariant):
        """设置按钮变体"""
        self._config.variant = variant
        self._color_cache.clear()
        self.update()

    def set_size(self, size: AppleButtonSize):
        """设置按钮尺寸"""
        self._config.size = size
        self._apply_size_config()
        self.update()

    def set_icon(self, icon: QIcon, position: AppleButtonIconPosition = AppleButtonIconPosition.LEFT):
        """设置图标"""
        self._config.icon = icon
        self._config.icon_position = position
        self.update()

    def set_custom_colors(
        self,
        background: Optional[str] = None,
        text: Optional[str] = None,
        border: Optional[str] = None
    ):
        """设置自定义颜色"""
        if background:
            self._config.custom_background_color = background
        if text:
            self._config.custom_text_color = text
        if border:
            self._config.custom_border_color = border

        self._color_cache.clear()
        self.update()

    def pulse(self, duration: int = 500):
        """脉冲动画效果"""
        if not self._config.enable_animations:
            return

        pulse_animation = QVariantAnimation(self)
        pulse_animation.setDuration(duration)
        pulse_animation.setLoopCount(2)
        pulse_animation.setEasingCurve(QEasingCurve.Type.InOutSine)

        def on_pulse_value_changed(value):
            self._current_scale = value
            self.update()

        pulse_animation.valueChanged.connect(on_pulse_value_changed)
        pulse_animation.setStartValue(1.0)
        pulse_animation.setEndValue(1.05)
        pulse_animation.start()

    def glow(self, color: str = None, duration: int = 1000):
        """发光动画效果"""
        if not self._config.enable_animations:
            return

        glow_color = QColor(color or settings.apple_colors.system_blue)

        # 这里可以实现发光效果的逻辑
        # 由于复杂性，这里仅提供接口
        pass

    # 便利的静态工厂方法
    @staticmethod
    def create_primary(text: str, parent: QWidget = None) -> 'AppleButton':
        """创建主要按钮"""
        config = AppleButtonConfig(
            variant=AppleButtonVariant.PRIMARY,
            text=text
        )
        return AppleButton(parent=parent, config=config)

    @staticmethod
    def create_secondary(text: str, parent: QWidget = None) -> 'AppleButton':
        """创建次要按钮"""
        config = AppleButtonConfig(
            variant=AppleButtonVariant.SECONDARY,
            text=text
        )
        return AppleButton(parent=parent, config=config)

    @staticmethod
    def create_destructive(text: str, parent: QWidget = None) -> 'AppleButton':
        """创建破坏性按钮"""
        config = AppleButtonConfig(
            variant=AppleButtonVariant.DESTRUCTIVE,
            text=text
        )
        return AppleButton(parent=parent, config=config)

    @staticmethod
    def create_icon_button(icon: QIcon, parent: QWidget = None) -> 'AppleButton':
        """创建图标按钮"""
        config = AppleButtonConfig(
            variant=AppleButtonVariant.TERTIARY,
            icon=icon,
            icon_position=AppleButtonIconPosition.ONLY,
            size=AppleButtonSize.COMPACT
        )
        return AppleButton(parent=parent, config=config)


# ================================
# 演示和测试窗口
# ================================

class AppleButtonDemo(QMainWindow):
    """苹果按钮演示窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Apple Button Demo")
        self.setGeometry(100, 100, 800, 600)

        self._setup_ui()

    def _setup_ui(self):
        """设置演示界面"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)
        layout.setSpacing(20)
        layout.setContentsMargins(40, 40, 40, 40)

        # 标题
        title = QLabel("Apple Button Components Demo")
        title.setFont(QFont("SF Pro Display", 24, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # 按钮变体演示
        self._create_variant_section(layout)

        # 按钮尺寸演示
        self._create_size_section(layout)

        # 交互演示
        self._create_interaction_section(layout)

        layout.addStretch()

    def _create_variant_section(self, layout: QVBoxLayout):
        """创建变体演示区域"""
        section_title = QLabel("Button Variants")
        section_title.setFont(QFont("SF Pro Display", 18, QFont.Weight.Medium))
        layout.addWidget(section_title)

        # 变体按钮行
        variant_layout = QHBoxLayout()

        variants = [
            (AppleButtonVariant.PRIMARY, "Primary"),
            (AppleButtonVariant.SECONDARY, "Secondary"),
            (AppleButtonVariant.TERTIARY, "Tertiary"),
            (AppleButtonVariant.DESTRUCTIVE, "Delete"),
            (AppleButtonVariant.SUCCESS, "Success"),
            (AppleButtonVariant.WARNING, "Warning")
        ]

        for variant, text in variants:
            config = AppleButtonConfig(variant=variant, text=text)
            button = AppleButton(config=config)
            button.clicked.connect(lambda: print(f"Clicked {text}"))
            variant_layout.addWidget(button)

        layout.addLayout(variant_layout)

    def _create_size_section(self, layout: QVBoxLayout):
        """创建尺寸演示区域"""
        section_title = QLabel("Button Sizes")
        section_title.setFont(QFont("SF Pro Display", 18, QFont.Weight.Medium))
        layout.addWidget(section_title)

        # 尺寸按钮行
        size_layout = QHBoxLayout()

        sizes = [
            (AppleButtonSize.LARGE, "Large"),
            (AppleButtonSize.MEDIUM, "Medium"),
            (AppleButtonSize.SMALL, "Small"),
            (AppleButtonSize.COMPACT, "Compact")
        ]

        for size, text in sizes:
            config = AppleButtonConfig(
                variant=AppleButtonVariant.PRIMARY,
                size=size,
                text=text
            )
            button = AppleButton(config=config)
            size_layout.addWidget(button)

        layout.addLayout(size_layout)

    def _create_interaction_section(self, layout: QVBoxLayout):
        """创建交互演示区域"""
        section_title = QLabel("Interactive Features")
        section_title.setFont(QFont("SF Pro Display", 18, QFont.Weight.Medium))
        layout.addWidget(section_title)

        # 交互按钮行
        interaction_layout = QHBoxLayout()

        # 加载按钮
        loading_btn = AppleButton.create_primary("Start Loading")
        loading_btn.clicked.connect(self._demo_loading)
        interaction_layout.addWidget(loading_btn)

        # 脉冲按钮
        pulse_btn = AppleButton.create_secondary("Pulse Effect")
        pulse_btn.clicked.connect(lambda: pulse_btn.pulse())
        interaction_layout.addWidget(pulse_btn)

        # 长按按钮
        long_press_btn = AppleButton.create_secondary("Long Press Me")
        long_press_btn.longPressed.connect(
            lambda: print("Long press detected!")
        )
        interaction_layout.addWidget(long_press_btn)

        # 禁用按钮
        disabled_btn = AppleButton.create_primary("Disabled")
        disabled_btn.setEnabled(False)
        interaction_layout.addWidget(disabled_btn)

        layout.addLayout(interaction_layout)

        # 保存加载按钮引用
        self._loading_btn = loading_btn

    def _demo_loading(self):
        """演示加载功能"""
        self._loading_btn.start_loading()

        # 3秒后停止加载
        QTimer.singleShot(3000, self._loading_btn.stop_loading)


if __name__ == "__main__":
    app = QApplication(sys.argv)

    # 设置应用程序样式
    app.setStyle("Fusion")

    # 创建并显示演示窗口
    demo = AppleButtonDemo()
    demo.show()

    sys.exit(app.exec())