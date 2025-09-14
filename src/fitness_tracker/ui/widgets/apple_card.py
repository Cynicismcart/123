"""
AI智能减脂监控系统 - 苹果风格卡片组件
文件位置: src/fitness_tracker/ui/widgets/apple_card.py

功能特性:
- 完整的苹果设计语言卡片实现
- 多种卡片类型和样式变体
- 流畅的动画和交互效果
- 响应式布局和自适应尺寸
- 丰富的内容展示选项
- 完整的事件处理系统
- 无障碍访问支持
- 高性能渲染优化
- 主题适配和深色模式
- 可定制的样式属性
"""

import sys
from typing import Optional, Dict, Any, List, Callable, Union, Tuple
from enum import Enum
from datetime import datetime

# PyQt6 imports
try:
    from PyQt6.QtCore import (
        Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect, QSize,
        QPoint, QRectF, pyqtSignal, pyqtProperty, QObject, QEvent,
        QParallelAnimationGroup, QSequentialAnimationGroup, QVariant
    )
    from PyQt6.QtGui import (
        QPainter, QPen, QBrush, QColor, QFont, QFontMetrics, QPalette,
        QPixmap, QIcon, QGradient, QLinearGradient, QRadialGradient,
        QPainterPath, QTransform, QPolygonF, QTextOption, QKeySequence,
        QAction, QCursor, QMovie
    )
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
        QPushButton, QFrame, QSizePolicy, QGraphicsDropShadowEffect,
        QGraphicsOpacityEffect, QGraphicsBlurEffect, QSpacerItem,
        QApplication, QToolTip, QMenu, QProgressBar, QButtonGroup
    )
except ImportError as e:
    print(f"Error importing PyQt6: {e}")
    sys.exit(1)

# 导入项目模块
try:
    from ..styles.apple_theme import AppleTheme
    from ..styles.colors import AppleColors, ColorManager
    from ..styles.fonts import AppleFonts
    from ...core.exceptions import UIError
    from ...core.utils import UXUtils, DataFormatter
except ImportError:
    # 开发时的相对导入
    try:
        from apple_theme import AppleTheme
        from colors import AppleColors, ColorManager
        from fonts import AppleFonts
    except ImportError:
        print("Warning: Could not import theme modules")


class CardType(Enum):
    """卡片类型枚举"""
    PRIMARY = "primary"           # 主要卡片
    SECONDARY = "secondary"       # 次要卡片
    SUCCESS = "success"          # 成功状态卡片
    WARNING = "warning"          # 警告状态卡片
    ERROR = "error"              # 错误状态卡片
    INFO = "info"                # 信息卡片
    METRIC = "metric"            # 指标展示卡片
    CHART = "chart"              # 图表容器卡片
    FEATURE = "feature"          # 功能特性卡片
    NOTIFICATION = "notification" # 通知卡片


class CardSize(Enum):
    """卡片尺寸枚举"""
    SMALL = "small"              # 小尺寸 (200x120)
    MEDIUM = "medium"            # 中尺寸 (300x180)
    LARGE = "large"              # 大尺寸 (400x240)
    EXTRA_LARGE = "extra_large"  # 超大尺寸 (500x300)
    CUSTOM = "custom"            # 自定义尺寸


class CardStyle(Enum):
    """卡片样式枚举"""
    FILLED = "filled"            # 填充样式
    OUTLINED = "outlined"        # 边框样式
    ELEVATED = "elevated"        # 提升样式（带阴影）
    FLAT = "flat"                # 扁平样式
    GLASS = "glass"              # 毛玻璃样式
    GRADIENT = "gradient"        # 渐变样式


class CardAnimation(QObject):
    """卡片动画管理器"""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.parent_widget = parent
        self.animations = {}
        self.animation_groups = {}

    def create_hover_animation(self, duration: int = 200) -> QPropertyAnimation:
        """创建悬停动画"""
        animation = QPropertyAnimation(self.parent_widget, b"geometry")
        animation.setDuration(duration)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animations['hover'] = animation
        return animation

    def create_scale_animation(self, start_scale: float = 1.0, end_scale: float = 1.02) -> QPropertyAnimation:
        """创建缩放动画"""
        # 由于PyQt6中没有直接的scale属性，我们使用几何变换
        animation = QPropertyAnimation(self.parent_widget, b"geometry")
        animation.setDuration(150)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        # 保存原始几何信息用于动画
        self.original_geometry = self.parent_widget.geometry()
        self.animations['scale'] = animation
        return animation

    def create_fade_animation(self, start_opacity: float = 1.0, end_opacity: float = 0.8) -> QPropertyAnimation:
        """创建淡入淡出动画"""
        opacity_effect = QGraphicsOpacityEffect()
        self.parent_widget.setGraphicsEffect(opacity_effect)

        animation = QPropertyAnimation(opacity_effect, b"opacity")
        animation.setDuration(200)
        animation.setStartValue(start_opacity)
        animation.setEndValue(end_opacity)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.animations['fade'] = animation
        return animation

    def create_press_animation(self) -> QSequentialAnimationGroup:
        """创建按压动画序列"""
        press_group = QSequentialAnimationGroup()

        # 按下动画
        press_down = QPropertyAnimation(self.parent_widget, b"geometry")
        press_down.setDuration(100)
        press_down.setEasingCurve(QEasingCurve.Type.OutCubic)

        # 释放动画
        press_up = QPropertyAnimation(self.parent_widget, b"geometry")
        press_up.setDuration(150)
        press_up.setEasingCurve(QEasingCurve.Type.OutElastic)

        press_group.addAnimation(press_down)
        press_group.addAnimation(press_up)

        self.animation_groups['press'] = press_group
        return press_group

    def animate_entrance(self) -> QParallelAnimationGroup:
        """创建入场动画"""
        entrance_group = QParallelAnimationGroup()

        # 透明度动画
        fade_in = self.create_fade_animation(0.0, 1.0)
        fade_in.setDuration(300)

        # 位移动画
        slide_in = QPropertyAnimation(self.parent_widget, b"pos")
        slide_in.setDuration(300)
        slide_in.setEasingCurve(QEasingCurve.Type.OutCubic)

        entrance_group.addAnimation(fade_in)
        entrance_group.addAnimation(slide_in)

        self.animation_groups['entrance'] = entrance_group
        return entrance_group


class CardMetrics:
    """卡片度量和布局计算器"""

    @staticmethod
    def get_card_size(card_size: CardSize) -> QSize:
        """获取预定义的卡片尺寸"""
        size_mapping = {
            CardSize.SMALL: QSize(200, 120),
            CardSize.MEDIUM: QSize(300, 180),
            CardSize.LARGE: QSize(400, 240),
            CardSize.EXTRA_LARGE: QSize(500, 300)
        }
        return size_mapping.get(card_size, QSize(300, 180))

    @staticmethod
    def calculate_content_area(card_rect: QRect, padding: int = 16) -> QRect:
        """计算内容区域"""
        return card_rect.adjusted(padding, padding, -padding, -padding)

    @staticmethod
    def get_corner_radius(card_size: CardSize) -> int:
        """根据卡片大小获取圆角半径"""
        radius_mapping = {
            CardSize.SMALL: 8,
            CardSize.MEDIUM: 12,
            CardSize.LARGE: 16,
            CardSize.EXTRA_LARGE: 20
        }
        return radius_mapping.get(card_size, 12)

    @staticmethod
    def calculate_shadow_metrics(elevation: int) -> Dict[str, Any]:
        """根据高度计算阴影参数"""
        base_blur = 4
        base_offset = 2

        return {
            "blur_radius": base_blur + (elevation * 2),
            "offset_x": 0,
            "offset_y": base_offset + elevation,
            "color": QColor(0, 0, 0, 20 + (elevation * 5))
        }


class AppleCard(QFrame):
    """
    苹果风格卡片组件

    支持多种卡片类型、样式和交互效果，完全符合Apple设计规范
    """

    # 信号定义
    clicked = pyqtSignal()
    doubleClicked = pyqtSignal()
    hovered = pyqtSignal(bool)  # True = enter, False = leave
    contextMenuRequested = pyqtSignal(QPoint)
    stateChanged = pyqtSignal(str)  # 状态变化信号

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "",
        subtitle: str = "",
        card_type: CardType = CardType.PRIMARY,
        card_size: CardSize = CardSize.MEDIUM,
        card_style: CardStyle = CardStyle.ELEVATED,
        custom_size: Optional[QSize] = None
    ):
        super().__init__(parent)

        # 基本属性
        self._title = title
        self._subtitle = subtitle
        self._card_type = card_type
        self._card_size = card_size
        self._card_style = card_style
        self._custom_size = custom_size

        # 样式属性
        self._corner_radius = CardMetrics.get_corner_radius(card_size)
        self._elevation = 2 if card_style == CardStyle.ELEVATED else 0
        self._padding = 16
        self._spacing = 8

        # 状态属性
        self._is_hovered = False
        self._is_pressed = False
        self._is_selected = False
        self._is_enabled = True
        self._is_clickable = False

        # 内容属性
        self._icon = None
        self._icon_size = QSize(24, 24)
        self._image = None
        self._progress_value = -1  # -1表示不显示进度
        self._badge_text = ""
        self._badge_count = 0

        # 颜色和主题
        self._color_manager = ColorManager()
        self._apple_colors = AppleColors()
        self._current_theme = "light"

        # 布局和控件
        self._main_layout = None
        self._header_layout = None
        self._content_layout = None
        self._footer_layout = None

        self._title_label = None
        self._subtitle_label = None
        self._icon_label = None
        self._image_label = None
        self._progress_bar = None
        self._badge_label = None

        # 动画系统
        self._animation_manager = CardAnimation(self)
        self._hover_animation = None
        self._click_animation = None

        # 菜单和工具提示
        self._context_menu = None
        self._tooltip_text = ""

        # 初始化组件
        self._init_ui()
        self._init_style()
        self._init_events()
        self._init_accessibility()

    def _init_ui(self):
        """初始化用户界面"""
        # 设置基本属性
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))

        # 设置尺寸
        if self._custom_size:
            self.setFixedSize(self._custom_size)
        else:
            size = CardMetrics.get_card_size(self._card_size)
            self.setFixedSize(size)

        # 设置布局策略
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        # 创建主布局
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(self._padding, self._padding, self._padding, self._padding)
        self._main_layout.setSpacing(self._spacing)

        # 创建头部布局
        self._create_header()

        # 创建内容区域
        self._create_content_area()

        # 创建底部区域
        self._create_footer()

        # 应用阴影效果
        if self._elevation > 0:
            self._apply_shadow_effect()

    def _create_header(self):
        """创建头部区域"""
        if not self._title and not self._icon and not self._badge_text:
            return

        self._header_layout = QHBoxLayout()
        self._header_layout.setContentsMargins(0, 0, 0, 0)
        self._header_layout.setSpacing(12)

        # 图标
        if self._icon:
            self._icon_label = QLabel()
            self._icon_label.setPixmap(self._icon.pixmap(self._icon_size))
            self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._icon_label.setFixedSize(self._icon_size)
            self._header_layout.addWidget(self._icon_label)

        # 标题区域
        if self._title or self._subtitle:
            title_container = QVBoxLayout()
            title_container.setContentsMargins(0, 0, 0, 0)
            title_container.setSpacing(2)

            if self._title:
                self._title_label = QLabel(self._title)
                self._title_label.setWordWrap(True)
                title_container.addWidget(self._title_label)

            if self._subtitle:
                self._subtitle_label = QLabel(self._subtitle)
                self._subtitle_label.setWordWrap(True)
                title_container.addWidget(self._subtitle_label)

            self._header_layout.addLayout(title_container)

        # 弹性空间
        self._header_layout.addStretch()

        # 徽章
        if self._badge_text or self._badge_count > 0:
            self._create_badge()

        self._main_layout.addLayout(self._header_layout)

    def _create_content_area(self):
        """创建内容区域"""
        self._content_layout = QVBoxLayout()
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(8)

        # 图片区域
        if self._image:
            self._image_label = QLabel()
            self._image_label.setPixmap(self._image)
            self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._image_label.setScaledContents(True)
            self._content_layout.addWidget(self._image_label)

        # 进度条
        if self._progress_value >= 0:
            self._progress_bar = QProgressBar()
            self._progress_bar.setValue(int(self._progress_value))
            self._progress_bar.setTextVisible(False)
            self._content_layout.addWidget(self._progress_bar)

        self._main_layout.addLayout(self._content_layout)

    def _create_footer(self):
        """创建底部区域"""
        self._footer_layout = QHBoxLayout()
        self._footer_layout.setContentsMargins(0, 0, 0, 0)
        self._footer_layout.setSpacing(8)

        # 默认添加弹性空间，子类可以重写添加按钮等
        self._footer_layout.addStretch()

        self._main_layout.addLayout(self._footer_layout)

    def _create_badge(self):
        """创建徽章"""
        self._badge_label = QLabel()

        if self._badge_count > 0:
            badge_text = str(self._badge_count) if self._badge_count < 100 else "99+"
        else:
            badge_text = self._badge_text

        self._badge_label.setText(badge_text)
        self._badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._badge_label.setFixedSize(24, 16)

        # 徽章样式将在_update_style中设置
        self._header_layout.addWidget(self._badge_label)

    def _init_style(self):
        """初始化样式"""
        self._update_style()

        # 设置字体
        if self._title_label:
            font = AppleFonts.get_font("headline", "medium")
            self._title_label.setFont(font)

        if self._subtitle_label:
            font = AppleFonts.get_font("subhead", "regular")
            self._subtitle_label.setFont(font)

        # 设置进度条样式
        if self._progress_bar:
            self._style_progress_bar()

    def _update_style(self):
        """更新样式"""
        # 获取主题颜色
        theme = self._current_theme
        colors = self._get_theme_colors(theme)

        # 构建样式表
        style_parts = []

        # 基础样式
        style_parts.append(f"""
            AppleCard {{
                background-color: {colors['background']};
                border: {self._get_border_style(colors)};
                border-radius: {self._corner_radius}px;
                {self._get_background_style(colors)}
            }}
        """)

        # 悬停状态
        if self._is_clickable:
            style_parts.append(f"""
                AppleCard:hover {{
                    background-color: {colors['background_hover']};
                    border-color: {colors['border_hover']};
                }}
            """)

        # 按压状态
        style_parts.append(f"""
            AppleCard:pressed {{
                background-color: {colors['background_pressed']};
            }}
        """)

        # 选中状态
        if self._is_selected:
            style_parts.append(f"""
                AppleCard {{
                    border-color: {colors['accent']};
                    border-width: 2px;
                }}
            """)

        # 标题样式
        if self._title_label:
            style_parts.append(f"""
                QLabel#titleLabel {{
                    color: {colors['text_primary']};
                    font-weight: 600;
                }}
            """)
            self._title_label.setObjectName("titleLabel")

        # 副标题样式
        if self._subtitle_label:
            style_parts.append(f"""
                QLabel#subtitleLabel {{
                    color: {colors['text_secondary']};
                }}
            """)
            self._subtitle_label.setObjectName("subtitleLabel")

        # 徽章样式
        if self._badge_label:
            style_parts.append(f"""
                QLabel#badgeLabel {{
                    background-color: {colors['accent']};
                    color: white;
                    border-radius: 8px;
                    font-size: 11px;
                    font-weight: 600;
                    padding: 2px 6px;
                }}
            """)
            self._badge_label.setObjectName("badgeLabel")

        # 应用样式
        combined_style = "\n".join(style_parts)
        self.setStyleSheet(combined_style)

    def _get_theme_colors(self, theme: str) -> Dict[str, str]:
        """根据主题获取颜色"""
        colors = self._apple_colors

        if theme == "dark":
            return {
                'background': colors.dark_secondary_system_background,
                'background_hover': colors.dark_tertiary_system_background,
                'background_pressed': colors.dark_system_background,
                'text_primary': colors.dark_label_primary,
                'text_secondary': colors.dark_label_secondary,
                'border': colors.dark_separator,
                'border_hover': colors.dark_opaque_separator,
                'accent': self._get_accent_color(),
            }
        else:
            return {
                'background': colors.secondary_system_background,
                'background_hover': colors.tertiary_system_background,
                'background_pressed': colors.system_gray6,
                'text_primary': colors.label_primary,
                'text_secondary': colors.label_secondary,
                'border': colors.separator,
                'border_hover': colors.opaque_separator,
                'accent': self._get_accent_color(),
            }

    def _get_accent_color(self) -> str:
        """根据卡片类型获取强调色"""
        colors = self._apple_colors
        accent_mapping = {
            CardType.PRIMARY: colors.system_blue,
            CardType.SECONDARY: colors.system_gray,
            CardType.SUCCESS: colors.system_green,
            CardType.WARNING: colors.system_orange,
            CardType.ERROR: colors.system_red,
            CardType.INFO: colors.system_blue,
            CardType.METRIC: colors.system_purple,
            CardType.CHART: colors.system_indigo,
            CardType.FEATURE: colors.system_teal,
            CardType.NOTIFICATION: colors.system_blue,
        }
        return accent_mapping.get(self._card_type, colors.system_blue)

    def _get_border_style(self, colors: Dict[str, str]) -> str:
        """获取边框样式"""
        if self._card_style == CardStyle.OUTLINED:
            return f"1px solid {colors['border']}"
        elif self._card_style == CardStyle.ELEVATED:
            return "none"
        elif self._card_style == CardStyle.FLAT:
            return "none"
        else:
            return f"1px solid {colors['border']}"

    def _get_background_style(self, colors: Dict[str, str]) -> str:
        """获取背景样式"""
        if self._card_style == CardStyle.GRADIENT:
            accent = self._get_accent_color()
            return f"""
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 {colors['background']},
                    stop: 1 {accent}20
                );
            """
        elif self._card_style == CardStyle.GLASS:
            return f"""
                background-color: {colors['background']}E0;
                backdrop-filter: blur(20px);
            """
        else:
            return ""

    def _style_progress_bar(self):
        """设置进度条样式"""
        if not self._progress_bar:
            return

        accent_color = self._get_accent_color()
        style = f"""
            QProgressBar {{
                border: none;
                border-radius: 4px;
                background-color: {self._apple_colors.system_gray5};
                height: 8px;
            }}
            QProgressBar::chunk {{
                background-color: {accent_color};
                border-radius: 4px;
            }}
        """
        self._progress_bar.setStyleSheet(style)

    def _apply_shadow_effect(self):
        """应用阴影效果"""
        shadow_metrics = CardMetrics.calculate_shadow_metrics(self._elevation)

        shadow_effect = QGraphicsDropShadowEffect()
        shadow_effect.setBlurRadius(shadow_metrics["blur_radius"])
        shadow_effect.setXOffset(shadow_metrics["offset_x"])
        shadow_effect.setYOffset(shadow_metrics["offset_y"])
        shadow_effect.setColor(shadow_metrics["color"])

        self.setGraphicsEffect(shadow_effect)

    def _init_events(self):
        """初始化事件处理"""
        # 创建悬停动画
        if self._is_clickable:
            self._hover_animation = self._animation_manager.create_scale_animation()
            self._click_animation = self._animation_manager.create_press_animation()

    def _init_accessibility(self):
        """初始化无障碍访问"""
        # 设置可访问性属性
        if self._title:
            self.setAccessibleName(self._title)

        if self._subtitle:
            description = self._subtitle
            if self._title:
                description = f"{self._title}: {self._subtitle}"
            self.setAccessibleDescription(description)

        # 设置焦点策略
        if self._is_clickable:
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        else:
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    # ================================
    # 事件处理
    # ================================

    def enterEvent(self, event):
        """鼠标进入事件"""
        if not self._is_enabled:
            return

        self._is_hovered = True
        self.hovered.emit(True)

        if self._is_clickable:
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            # 执行悬停动画
            if self._hover_animation and not self._hover_animation.state():
                original_rect = self.geometry()
                hover_rect = original_rect.adjusted(-2, -2, 2, 2)

                self._hover_animation.setStartValue(original_rect)
                self._hover_animation.setEndValue(hover_rect)
                self._hover_animation.start()

        # 更新样式
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        """鼠标离开事件"""
        if not self._is_enabled:
            return

        self._is_hovered = False
        self.hovered.emit(False)
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))

        # 恢复原始尺寸
        if self._hover_animation and self._hover_animation.state() != QPropertyAnimation.State.Running:
            original_rect = self._animation_manager.original_geometry
            if original_rect:
                self._hover_animation.setStartValue(self.geometry())
                self._hover_animation.setEndValue(original_rect)
                self._hover_animation.start()

        # 更新样式
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        """鼠标按下事件"""
        if not self._is_enabled or not self._is_clickable:
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self._is_pressed = True

            # 执行按压动画
            if self._click_animation:
                self._click_animation.start()

            self.update()

        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """鼠标释放事件"""
        if not self._is_enabled:
            return

        was_pressed = self._is_pressed
        self._is_pressed = False

        if event.button() == Qt.MouseButton.LeftButton and was_pressed:
            # 检查鼠标是否仍在控件内
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()

        self.update()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        """鼠标双击事件"""
        if not self._is_enabled or not self._is_clickable:
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self.doubleClicked.emit()

        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event):
        """右键菜单事件"""
        if self._context_menu:
            self._context_menu.exec(event.globalPos())
        else:
            self.contextMenuRequested.emit(event.pos())

        super().contextMenuEvent(event)

    def keyPressEvent(self, event):
        """按键事件"""
        if not self._is_enabled or not self._is_clickable:
            return

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
            event.accept()
        else:
            super().keyPressEvent(event)

    def focusInEvent(self, event):
        """获得焦点事件"""
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        """失去焦点事件"""
        self.update()
        super().focusOutEvent(event)

    def paintEvent(self, event):
        """绘制事件"""
        # 如果使用样式表，让父类处理
        super().paintEvent(event)

        # 添加自定义绘制
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 绘制焦点指示器
        if self.hasFocus() and self._is_clickable:
            self._draw_focus_indicator(painter)

        # 绘制选中状态
        if self._is_selected:
            self._draw_selection_indicator(painter)

        painter.end()

    def _draw_focus_indicator(self, painter: QPainter):
        """绘制焦点指示器"""
        focus_color = QColor(self._get_accent_color())
        focus_color.setAlpha(100)

        pen = QPen(focus_color, 2)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        focus_rect = self.rect().adjusted(1, 1, -1, -1)
        painter.drawRoundedRect(focus_rect, self._corner_radius, self._corner_radius)

    def _draw_selection_indicator(self, painter: QPainter):
        """绘制选中指示器"""
        selection_color = QColor(self._get_accent_color())
        selection_color.setAlpha(50)

        painter.setBrush(QBrush(selection_color))
        painter.setPen(Qt.PenStyle.NoPen)

        selection_rect = self.rect()
        painter.drawRoundedRect(selection_rect, self._corner_radius, self._corner_radius)

    # ================================
    # 公共API方法
    # ================================

    def set_title(self, title: str):
        """设置标题"""
        self._title = title
        if self._title_label:
            self._title_label.setText(title)
        self.setAccessibleName(title)

    def get_title(self) -> str:
        """获取标题"""
        return self._title

    def set_subtitle(self, subtitle: str):
        """设置副标题"""
        self._subtitle = subtitle
        if self._subtitle_label:
            self._subtitle_label.setText(subtitle)

        # 更新可访问性描述
        description = subtitle
        if self._title:
            description = f"{self._title}: {subtitle}"
        self.setAccessibleDescription(description)

    def get_subtitle(self) -> str:
        """获取副标题"""
        return self._subtitle

    def set_icon(self, icon: Union[QIcon, QPixmap, str], size: Optional[QSize] = None):
        """设置图标"""
        if isinstance(icon, str):
            self._icon = QIcon(icon)
        elif isinstance(icon, QPixmap):
            self._icon = QIcon(icon)
        else:
            self._icon = icon

        if size:
            self._icon_size = size

        if self._icon_label:
            self._icon_label.setPixmap(self._icon.pixmap(self._icon_size))

    def set_image(self, image: Union[QPixmap, str]):
        """设置图片"""
        if isinstance(image, str):
            self._image = QPixmap(image)
        else:
            self._image = image

        if self._image_label:
            self._image_label.setPixmap(self._image)

    def set_progress(self, value: float):
        """设置进度值 (0-100)"""
        self._progress_value = max(0, min(100, value))

        if self._progress_bar:
            self._progress_bar.setValue(int(self._progress_value))
        elif self._progress_value >= 0:
            # 如果没有进度条但设置了进度值，创建一个
            self._progress_bar = QProgressBar()
            self._progress_bar.setValue(int(self._progress_value))
            self._progress_bar.setTextVisible(False)
            self._style_progress_bar()
            self._content_layout.addWidget(self._progress_bar)

    def set_badge(self, text: str = "", count: int = 0):
        """设置徽章"""
        self._badge_text = text
        self._badge_count = count

        if self._badge_label:
            if count > 0:
                badge_text = str(count) if count < 100 else "99+"
            else:
                badge_text = text
            self._badge_label.setText(badge_text)

    def set_clickable(self, clickable: bool):
        """设置是否可点击"""
        self._is_clickable = clickable

        if clickable:
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        else:
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))

        self._init_events()

    def set_selected(self, selected: bool):
        """设置选中状态"""
        if self._is_selected != selected:
            self._is_selected = selected
            self._update_style()
            self.stateChanged.emit("selected" if selected else "normal")

    def is_selected(self) -> bool:
        """获取选中状态"""
        return self._is_selected

    def set_enabled(self, enabled: bool):
        """设置启用状态"""
        self._is_enabled = enabled
        super().setEnabled(enabled)

        # 更新透明度
        opacity_effect = self.graphicsEffect()
        if isinstance(opacity_effect, QGraphicsOpacityEffect):
            opacity_effect.setOpacity(1.0 if enabled else 0.6)
        else:
            opacity_effect = QGraphicsOpacityEffect()
            opacity_effect.setOpacity(1.0 if enabled else 0.6)
            self.setGraphicsEffect(opacity_effect)

    def set_theme(self, theme: str):
        """设置主题"""
        if theme != self._current_theme:
            self._current_theme = theme
            self._update_style()

    def set_context_menu(self, menu: QMenu):
        """设置右键菜单"""
        self._context_menu = menu

    def add_content_widget(self, widget: QWidget):
        """添加内容控件"""
        if self._content_layout:
            self._content_layout.addWidget(widget)

    def add_footer_widget(self, widget: QWidget):
        """添加底部控件"""
        if self._footer_layout:
            # 移除弹性空间
            if self._footer_layout.count() > 0:
                item = self._footer_layout.takeAt(self._footer_layout.count() - 1)
                if item and item.spacerItem():
                    del item

            self._footer_layout.addWidget(widget)
            self._footer_layout.addStretch()  # 重新添加弹性空间

    def clear_content(self):
        """清除内容区域"""
        if self._content_layout:
            while self._content_layout.count():
                item = self._content_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

    def animate_entrance(self):
        """执行入场动画"""
        entrance_animation = self._animation_manager.animate_entrance()
        entrance_animation.start()

    # ================================
    # 属性装饰器
    # ================================

    @pyqtProperty(str)
    def title(self):
        return self._title

    @title.setter
    def title(self, value: str):
        self.set_title(value)

    @pyqtProperty(str)
    def subtitle(self):
        return self._subtitle

    @subtitle.setter
    def subtitle(self, value: str):
        self.set_subtitle(value)

    @pyqtProperty(bool)
    def clickable(self):
        return self._is_clickable

    @clickable.setter
    def clickable(self, value: bool):
        self.set_clickable(value)

    @pyqtProperty(bool)
    def selected(self):
        return self._is_selected

    @selected.setter
    def selected(self, value: bool):
        self.set_selected(value)

    @pyqtProperty(float)
    def progress(self):
        return self._progress_value

    @progress.setter
    def progress(self, value: float):
        self.set_progress(value)


# ================================
# 特化的卡片类型
# ================================

class MetricCard(AppleCard):
    """指标展示卡片"""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "",
        value: str = "",
        unit: str = "",
        change: Optional[float] = None,
        trend: str = "stable"
    ):
        super().__init__(
            parent=parent,
            title=title,
            card_type=CardType.METRIC,
            card_size=CardSize.MEDIUM
        )

        self._value = value
        self._unit = unit
        self._change = change
        self._trend = trend  # "up", "down", "stable"

        self._create_metric_content()

    def _create_metric_content(self):
        """创建指标内容"""
        # 主要数值
        value_layout = QHBoxLayout()
        value_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value_label = QLabel(self._value)
        value_font = AppleFonts.get_font("large_title", "bold")
        value_label.setFont(value_font)
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_layout.addWidget(value_label)

        if self._unit:
            unit_label = QLabel(self._unit)
            unit_font = AppleFonts.get_font("title_2", "medium")
            unit_label.setFont(unit_font)
            unit_label.setAlignment(Qt.AlignmentFlag.AlignBottom)
            value_layout.addWidget(unit_label)

        self.add_content_widget(self._create_layout_widget(value_layout))

        # 变化指示器
        if self._change is not None:
            change_widget = self._create_change_indicator()
            self.add_content_widget(change_widget)

    def _create_change_indicator(self) -> QWidget:
        """创建变化指示器"""
        change_widget = QWidget()
        change_layout = QHBoxLayout(change_widget)
        change_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 趋势图标
        trend_icons = {
            "up": "▲",
            "down": "▼",
            "stable": "●"
        }

        trend_colors = {
            "up": self._apple_colors.system_green,
            "down": self._apple_colors.system_red,
            "stable": self._apple_colors.system_gray
        }

        trend_label = QLabel(trend_icons.get(self._trend, "●"))
        trend_color = trend_colors.get(self._trend, self._apple_colors.system_gray)
        trend_label.setStyleSheet(f"color: {trend_color}; font-weight: bold;")

        # 变化值
        change_text = f"{abs(self._change):.1f}%"
        change_label = QLabel(change_text)
        change_font = AppleFonts.get_font("footnote", "medium")
        change_label.setFont(change_font)
        change_label.setStyleSheet(f"color: {trend_color};")

        change_layout.addWidget(trend_label)
        change_layout.addWidget(change_label)

        return change_widget

    def _create_layout_widget(self, layout: QHBoxLayout) -> QWidget:
        """将布局转换为控件"""
        widget = QWidget()
        widget.setLayout(layout)
        return widget

    def update_metric(self, value: str, change: Optional[float] = None, trend: str = "stable"):
        """更新指标数据"""
        self._value = value
        self._change = change
        self._trend = trend

        # 清除并重新创建内容
        self.clear_content()
        self._create_metric_content()


class NotificationCard(AppleCard):
    """通知卡片"""

    dismissed = pyqtSignal()  # 关闭信号

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "",
        message: str = "",
        notification_type: str = "info",
        auto_dismiss: bool = False,
        dismiss_timeout: int = 5000
    ):
        super().__init__(
            parent=parent,
            title=title,
            subtitle=message,
            card_type=self._get_card_type_from_notification(notification_type),
            card_size=CardSize.LARGE
        )

        self._notification_type = notification_type
        self._auto_dismiss = auto_dismiss
        self._dismiss_timeout = dismiss_timeout

        self._create_notification_content()

        if auto_dismiss:
            self._setup_auto_dismiss()

    def _get_card_type_from_notification(self, notification_type: str) -> CardType:
        """根据通知类型获取卡片类型"""
        type_mapping = {
            "info": CardType.INFO,
            "success": CardType.SUCCESS,
            "warning": CardType.WARNING,
            "error": CardType.ERROR
        }
        return type_mapping.get(notification_type, CardType.INFO)

    def _create_notification_content(self):
        """创建通知内容"""
        # 添加关闭按钮
        close_button = QPushButton("×")
        close_button.setFixedSize(24, 24)
        close_button.setStyleSheet("""
            QPushButton {
                border: none;
                background: transparent;
                color: #666;
                font-size: 18px;
                font-weight: bold;
                border-radius: 12px;
            }
            QPushButton:hover {
                background-color: #f0f0f0;
            }
        """)
        close_button.clicked.connect(self.dismiss)

        self.add_footer_widget(close_button)

    def _setup_auto_dismiss(self):
        """设置自动关闭"""
        self._dismiss_timer = QTimer()
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.dismiss)
        self._dismiss_timer.start(self._dismiss_timeout)

    def dismiss(self):
        """关闭通知"""
        self.dismissed.emit()

        # 执行关闭动画
        fade_animation = self._animation_manager.create_fade_animation(1.0, 0.0)
        fade_animation.finished.connect(self.hide)
        fade_animation.start()


# ================================
# 导出
# ================================

__all__ = [
    "CardType",
    "CardSize",
    "CardStyle",
    "CardAnimation",
    "CardMetrics",
    "AppleCard",
    "MetricCard",
    "NotificationCard"
]


if __name__ == "__main__":
    # 测试代码
    import sys
    from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

    app = QApplication(sys.argv)

    # 创建测试窗口
    window = QWidget()
    window.setWindowTitle("Apple Card Test")
    window.resize(800, 600)

    layout = QVBoxLayout(window)

    # 测试基本卡片
    basic_card = AppleCard(
        title="基本卡片",
        subtitle="这是一个基本的Apple风格卡片",
        card_type=CardType.PRIMARY
    )
    basic_card.set_clickable(True)
    layout.addWidget(basic_card)

    # 测试指标卡片
    metric_card = MetricCard(
        title="体重",
        value="70.5",
        unit="kg",
        change=-2.3,
        trend="down"
    )
    layout.addWidget(metric_card)

    # 测试通知卡片
    notification_card = NotificationCard(
        title="恭喜！",
        message="您已完成今日运动目标",
        notification_type="success"
    )
    layout.addWidget(notification_card)

    window.show()
    sys.exit(app.exec())