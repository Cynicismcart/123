"""
AI智能减脂监控系统 - UI样式模块包初始化
文件位置: src/fitness_tracker/ui/styles/__init__.py

功能特性:
- 苹果设计系统样式的统一管理
- 主题切换和状态维护
- 颜色、字体、间距的全局配置
- 暗色/浅色模式自动切换
- 样式缓存和性能优化
- 自定义主题扩展接口
- 样式组合和应用便利函数
- 动画效果和过渡管理
- 响应式设计支持
- 无障碍访问优化
"""

import sys
import os
import logging
import json
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional, Union, Callable, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime
import weakref

# Qt导入
try:
    from PyQt6.QtCore import (
        QObject, pyqtSignal, QSettings, QTimer,
        QPropertyAnimation, QEasingCurve, QRect
    )
    from PyQt6.QtGui import (
        QColor, QPalette, QFont, QFontDatabase, QPixmap,
        QIcon, QPainter, QBrush, QPen
    )
    from PyQt6.QtWidgets import QApplication, QWidget, QGraphicsDropShadowEffect
except ImportError as e:
    print(f"Warning: PyQt6 not available: {e}")

# 导入核心模块
try:
    from ...core import (
        settings, FitnessTrackerException, CacheUtils,
        get_settings, ThemeConstants
    )
except ImportError:
    # 开发时的相对导入
    try:
        from core import (
            settings, FitnessTrackerException, CacheUtils,
            get_settings, ThemeConstants
        )
    except ImportError:
        print("Warning: Core modules not available")

# 版本和元数据
__version__ = "1.0.0"
__author__ = "UI Design Team"
__description__ = "AI智能减脂监控系统UI样式模块"

# 模块导出
__all__ = [
    # 主题管理
    "ThemeManager",
    "get_theme_manager",
    "current_theme",
    "switch_theme",
    "register_theme_change_callback",

    # 样式类
    "AppleColors",
    "AppleFonts",
    "AppleSpacing",
    "AppleAnimations",
    "AppleShadows",

    # 颜色系统
    "ColorScheme",
    "SystemColors",
    "SemanticColors",
    "StatusColors",
    "get_color",
    "get_semantic_color",

    # 字体系统
    "FontSystem",
    "get_font",
    "get_system_font",
    "install_custom_fonts",

    # 样式应用
    "StyleBuilder",
    "apply_apple_style",
    "create_card_style",
    "create_button_style",
    "create_input_style",

    # 主题枚举
    "ThemeMode",
    "AccentColor",

    # 工具函数
    "hex_to_qcolor",
    "qcolor_to_hex",
    "adjust_color_brightness",
    "create_gradient",
    "interpolate_colors",

    # 动画系统
    "AnimationManager",
    "create_fade_animation",
    "create_slide_animation",
    "create_scale_animation",

    # 响应式设计
    "ResponsiveManager",
    "get_responsive_value",
    "is_mobile_size",
]

# 全局状态
_theme_manager = None
_style_cache = {}
_theme_callbacks = weakref.WeakSet()
_logger = logging.getLogger(__name__)


# ================================
# 主题和样式枚举
# ================================

class ThemeMode(Enum):
    """主题模式"""
    LIGHT = "light"
    DARK = "dark"
    AUTO = "auto"


class AccentColor(Enum):
    """强调色"""
    BLUE = "blue"
    GREEN = "green"
    ORANGE = "orange"
    RED = "red"
    PURPLE = "purple"
    PINK = "pink"


class ResponsiveBreakpoint(Enum):
    """响应式断点"""
    MOBILE = 480
    TABLET = 768
    DESKTOP = 1024
    LARGE = 1440


# ================================
# 主题管理器
# ================================

class ThemeManager(QObject):
    """主题管理器 - 全局样式管理核心"""

    # 信号定义
    theme_changed = pyqtSignal(str)  # 主题改变
    accent_color_changed = pyqtSignal(str)  # 强调色改变
    font_size_changed = pyqtSignal(float)  # 字体大小改变

    def __init__(self, parent=None):
        super().__init__(parent)

        self._current_mode = ThemeMode.LIGHT
        self._accent_color = AccentColor.BLUE
        self._font_scale = 1.0
        self._custom_themes = {}
        self._style_cache = {}
        self._lock = threading.RLock()

        # 导入样式组件
        self._load_style_components()

        # 初始化主题
        self._initialize_theme()

        # 设置系统主题监听（如果支持）
        self._setup_system_theme_detection()

        _logger.info("主题管理器初始化完成")

    def _load_style_components(self):
        """加载样式组件"""
        try:
            from .apple_theme import AppleTheme
            from .colors import ColorSystem
            from .fonts import FontSystem

            self.apple_theme = AppleTheme()
            self.color_system = ColorSystem()
            self.font_system = FontSystem()

            _logger.debug("样式组件加载成功")

        except ImportError as e:
            _logger.error(f"样式组件导入失败: {e}")
            raise FitnessTrackerException(
                f"样式组件初始化失败: {e}",
                user_message="界面样式加载失败，请重启应用"
            )

    def _initialize_theme(self):
        """初始化主题"""
        try:
            # 从设置中读取主题配置
            saved_mode = getattr(settings, 'theme_mode', ThemeMode.LIGHT)
            if isinstance(saved_mode, str):
                saved_mode = ThemeMode(saved_mode)

            self._current_mode = saved_mode

            # 应用主题
            self._apply_current_theme()

        except Exception as e:
            _logger.warning(f"主题初始化失败，使用默认主题: {e}")
            self._current_mode = ThemeMode.LIGHT
            self._apply_current_theme()

    def _setup_system_theme_detection(self):
        """设置系统主题检测"""
        if hasattr(QApplication, 'instance') and QApplication.instance():
            app = QApplication.instance()

            # 监听系统调色板变化
            app.paletteChanged.connect(self._on_system_palette_changed)

            # 定时检查系统主题（备用方案）
            self._system_check_timer = QTimer()
            self._system_check_timer.timeout.connect(self._check_system_theme)
            self._system_check_timer.start(5000)  # 每5秒检查一次

    def _on_system_palette_changed(self, palette: QPalette):
        """系统调色板改变时的处理"""
        if self._current_mode == ThemeMode.AUTO:
            self._detect_and_apply_system_theme()

    def _check_system_theme(self):
        """检查系统主题（定时任务）"""
        if self._current_mode == ThemeMode.AUTO:
            self._detect_and_apply_system_theme()

    def _detect_and_apply_system_theme(self):
        """检测并应用系统主题"""
        try:
            if hasattr(QApplication, 'instance') and QApplication.instance():
                app = QApplication.instance()
                palette = app.palette()

                # 通过背景色亮度判断主题
                bg_color = palette.color(QPalette.ColorRole.Window)
                brightness = (bg_color.red() + bg_color.green() + bg_color.blue()) / 3

                detected_theme = ThemeMode.DARK if brightness < 128 else ThemeMode.LIGHT

                if self._get_effective_theme() != detected_theme:
                    self._apply_theme(detected_theme, emit_signal=True)

        except Exception as e:
            _logger.warning(f"系统主题检测失败: {e}")

    def _get_effective_theme(self) -> ThemeMode:
        """获取有效的主题模式"""
        if self._current_mode == ThemeMode.AUTO:
            # 自动检测系统主题
            return self._detect_system_theme()
        return self._current_mode

    def _detect_system_theme(self) -> ThemeMode:
        """检测系统主题"""
        try:
            if sys.platform == "darwin":  # macOS
                import subprocess
                result = subprocess.run([
                    "defaults", "read", "-g", "AppleInterfaceStyle"
                ], capture_output=True, text=True)
                return ThemeMode.DARK if "Dark" in result.stdout else ThemeMode.LIGHT

            elif sys.platform == "win32":  # Windows
                import winreg
                try:
                    registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
                    key = winreg.OpenKey(
                        registry,
                        r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
                    )
                    value = winreg.QueryValueEx(key, "AppsUseLightTheme")[0]
                    return ThemeMode.LIGHT if value else ThemeMode.DARK
                except:
                    pass

            # 默认使用Qt调色板判断
            if hasattr(QApplication, 'instance') and QApplication.instance():
                app = QApplication.instance()
                palette = app.palette()
                bg_color = palette.color(QPalette.ColorRole.Window)
                brightness = (bg_color.red() + bg_color.green() + bg_color.blue()) / 3
                return ThemeMode.DARK if brightness < 128 else ThemeMode.LIGHT

        except Exception as e:
            _logger.debug(f"系统主题检测失败: {e}")

        return ThemeMode.LIGHT  # 默认浅色主题

    def _apply_current_theme(self):
        """应用当前主题"""
        effective_theme = self._get_effective_theme()
        self._apply_theme(effective_theme)

    def _apply_theme(self, theme: ThemeMode, emit_signal: bool = True):
        """应用指定主题"""
        try:
            with self._lock:
                # 清除样式缓存
                self._style_cache.clear()

                # 更新颜色系统
                self.color_system.set_theme_mode(theme)

                # 更新字体系统
                self.font_system.set_theme_mode(theme)

                # 更新苹果主题
                self.apple_theme.set_theme_mode(theme)

                # 应用到Qt应用程序
                self._apply_qt_theme(theme)

                if emit_signal:
                    self.theme_changed.emit(theme.value)

                _logger.info(f"主题切换完成: {theme.value}")

        except Exception as e:
            _logger.error(f"主题应用失败: {e}")
            raise

    def _apply_qt_theme(self, theme: ThemeMode):
        """将主题应用到Qt应用程序"""
        if not (hasattr(QApplication, 'instance') and QApplication.instance()):
            return

        app = QApplication.instance()

        # 创建调色板
        palette = QPalette()

        if theme == ThemeMode.DARK:
            # 暗色主题调色板
            palette.setColor(QPalette.ColorRole.Window, QColor("#1C1C1E"))
            palette.setColor(QPalette.ColorRole.WindowText, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.Base, QColor("#2C2C2E"))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#3A3A3C"))
            palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#000000"))
            palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.Text, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.Button, QColor("#48484A"))
            palette.setColor(QPalette.ColorRole.ButtonText, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.BrightText, QColor("#FF453A"))
            palette.setColor(QPalette.ColorRole.Link, QColor("#0A84FF"))
            palette.setColor(QPalette.ColorRole.Highlight, QColor("#0A84FF"))
            palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
        else:
            # 浅色主题调色板
            palette.setColor(QPalette.ColorRole.Window, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.WindowText, QColor("#000000"))
            palette.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#F2F2F7"))
            palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#FFFFE1"))
            palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#000000"))
            palette.setColor(QPalette.ColorRole.Text, QColor("#000000"))
            palette.setColor(QPalette.ColorRole.Button, QColor("#E5E5EA"))
            palette.setColor(QPalette.ColorRole.ButtonText, QColor("#000000"))
            palette.setColor(QPalette.ColorRole.BrightText, QColor("#FF3B30"))
            palette.setColor(QPalette.ColorRole.Link, QColor("#007AFF"))
            palette.setColor(QPalette.ColorRole.Highlight, QColor("#007AFF"))
            palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))

        app.setPalette(palette)

    # 公共接口方法
    def get_current_theme(self) -> ThemeMode:
        """获取当前主题模式"""
        return self._current_mode

    def get_effective_theme(self) -> ThemeMode:
        """获取有效主题模式"""
        return self._get_effective_theme()

    def set_theme_mode(self, mode: Union[ThemeMode, str]):
        """设置主题模式"""
        if isinstance(mode, str):
            mode = ThemeMode(mode)

        if mode != self._current_mode:
            self._current_mode = mode
            self._apply_current_theme()

            # 保存到设置
            try:
                settings.theme_mode = mode
                settings.save_to_file()
            except Exception as e:
                _logger.warning(f"保存主题设置失败: {e}")

    def get_accent_color(self) -> AccentColor:
        """获取强调色"""
        return self._accent_color

    def set_accent_color(self, color: Union[AccentColor, str]):
        """设置强调色"""
        if isinstance(color, str):
            color = AccentColor(color)

        if color != self._accent_color:
            self._accent_color = color
            self.color_system.set_accent_color(color)
            self._style_cache.clear()
            self.accent_color_changed.emit(color.value)

    def get_font_scale(self) -> float:
        """获取字体缩放比例"""
        return self._font_scale

    def set_font_scale(self, scale: float):
        """设置字体缩放比例"""
        if 0.5 <= scale <= 2.0 and scale != self._font_scale:
            self._font_scale = scale
            self.font_system.set_font_scale(scale)
            self._style_cache.clear()
            self.font_size_changed.emit(scale)

    def register_custom_theme(self, name: str, theme_data: Dict[str, Any]):
        """注册自定义主题"""
        self._custom_themes[name] = theme_data
        _logger.info(f"注册自定义主题: {name}")

    def get_custom_theme(self, name: str) -> Optional[Dict[str, Any]]:
        """获取自定义主题"""
        return self._custom_themes.get(name)

    def get_style(self, style_name: str, **kwargs) -> str:
        """获取样式（带缓存）"""
        cache_key = f"{style_name}_{self._get_effective_theme().value}_{hash(frozenset(kwargs.items()))}"

        if cache_key in self._style_cache:
            return self._style_cache[cache_key]

        # 生成样式
        style = self._generate_style(style_name, **kwargs)
        self._style_cache[cache_key] = style

        return style

    def _generate_style(self, style_name: str, **kwargs) -> str:
        """生成具体样式"""
        if hasattr(self.apple_theme, f"get_{style_name}_style"):
            method = getattr(self.apple_theme, f"get_{style_name}_style")
            return method(**kwargs)

        _logger.warning(f"样式 {style_name} 不存在")
        return ""

    def clear_cache(self):
        """清除样式缓存"""
        with self._lock:
            self._style_cache.clear()
            CacheUtils.clear_cache("ui_styles")


# ================================
# 全局主题管理器实例
# ================================

def get_theme_manager() -> ThemeManager:
    """获取全局主题管理器实例"""
    global _theme_manager

    if _theme_manager is None:
        _theme_manager = ThemeManager()

    return _theme_manager


def current_theme() -> ThemeMode:
    """获取当前主题"""
    return get_theme_manager().get_effective_theme()


def switch_theme(mode: Union[ThemeMode, str]):
    """切换主题"""
    get_theme_manager().set_theme_mode(mode)


def register_theme_change_callback(callback: Callable[[str], None]):
    """注册主题变更回调"""
    manager = get_theme_manager()
    manager.theme_changed.connect(callback)
    _theme_callbacks.add(callback)


# ================================
# 颜色系统便利函数
# ================================

def get_color(color_name: str, theme: Optional[ThemeMode] = None) -> str:
    """获取颜色值"""
    manager = get_theme_manager()
    if theme is None:
        theme = manager.get_effective_theme()

    return manager.color_system.get_color(color_name, theme)


def get_semantic_color(semantic: str, theme: Optional[ThemeMode] = None) -> str:
    """获取语义化颜色"""
    manager = get_theme_manager()
    if theme is None:
        theme = manager.get_effective_theme()

    return manager.color_system.get_semantic_color(semantic, theme)


def hex_to_qcolor(hex_color: str) -> QColor:
    """十六进制颜色转QColor"""
    return QColor(hex_color)


def qcolor_to_hex(color: QColor) -> str:
    """QColor转十六进制颜色"""
    return color.name()


def adjust_color_brightness(color: str, factor: float) -> str:
    """调整颜色亮度"""
    qcolor = QColor(color)
    h, s, l, a = qcolor.getHsl()

    # 调整亮度
    new_l = max(0, min(255, int(l * factor)))
    qcolor.setHsl(h, s, new_l, a)

    return qcolor.name()


def interpolate_colors(color1: str, color2: str, factor: float) -> str:
    """插值两个颜色"""
    qcolor1 = QColor(color1)
    qcolor2 = QColor(color2)

    r = int(qcolor1.red() + (qcolor2.red() - qcolor1.red()) * factor)
    g = int(qcolor1.green() + (qcolor2.green() - qcolor1.green()) * factor)
    b = int(qcolor1.blue() + (qcolor2.blue() - qcolor1.blue()) * factor)
    a = int(qcolor1.alpha() + (qcolor2.alpha() - qcolor1.alpha()) * factor)

    return QColor(r, g, b, a).name()


def create_gradient(color1: str, color2: str, steps: int = 10) -> List[str]:
    """创建颜色渐变"""
    gradient = []
    for i in range(steps):
        factor = i / (steps - 1)
        gradient.append(interpolate_colors(color1, color2, factor))
    return gradient


# ================================
# 字体系统便利函数
# ================================

def get_font(font_type: str, size: Optional[int] = None) -> QFont:
    """获取字体"""
    manager = get_theme_manager()
    return manager.font_system.get_font(font_type, size)


def get_system_font() -> QFont:
    """获取系统字体"""
    manager = get_theme_manager()
    return manager.font_system.get_system_font()


def install_custom_fonts():
    """安装自定义字体"""
    manager = get_theme_manager()
    return manager.font_system.install_custom_fonts()


# ================================
# 样式构建器
# ================================

class StyleBuilder:
    """样式构建器 - 用于动态构建复杂样式"""

    def __init__(self, widget_type: str = "QWidget"):
        self.widget_type = widget_type
        self.properties = {}
        self.pseudo_states = {}
        self.child_selectors = {}

    def set_property(self, property_name: str, value: str) -> 'StyleBuilder':
        """设置CSS属性"""
        self.properties[property_name] = value
        return self

    def background_color(self, color: str) -> 'StyleBuilder':
        """设置背景色"""
        return self.set_property("background-color", color)

    def border(self, width: int = 1, style: str = "solid", color: str = "#E5E5EA") -> 'StyleBuilder':
        """设置边框"""
        return self.set_property("border", f"{width}px {style} {color}")

    def border_radius(self, radius: int) -> 'StyleBuilder':
        """设置圆角"""
        return self.set_property("border-radius", f"{radius}px")

    def padding(self, top: int = None, right: int = None,
                bottom: int = None, left: int = None) -> 'StyleBuilder':
        """设置内边距"""
        if all(v is None for v in [top, right, bottom, left]):
            return self

        if all(v is not None for v in [top, right, bottom, left]):
            padding_str = f"{top}px {right}px {bottom}px {left}px"
        elif right is None and bottom is None and left is None:
            padding_str = f"{top}px"
        else:
            padding_str = f"{top or 0}px {right or 0}px {bottom or 0}px {left or 0}px"

        return self.set_property("padding", padding_str)

    def margin(self, top: int = None, right: int = None,
               bottom: int = None, left: int = None) -> 'StyleBuilder':
        """设置外边距"""
        if all(v is None for v in [top, right, bottom, left]):
            return self

        if all(v is not None for v in [top, right, bottom, left]):
            margin_str = f"{top}px {right}px {bottom}px {left}px"
        elif right is None and bottom is None and left is None:
            margin_str = f"{top}px"
        else:
            margin_str = f"{top or 0}px {right or 0}px {bottom or 0}px {left or 0}px"

        return self.set_property("margin", margin_str)

    def font(self, family: str = None, size: int = None,
             weight: str = None) -> 'StyleBuilder':
        """设置字体"""
        if family:
            self.set_property("font-family", f'"{family}"')
        if size:
            self.set_property("font-size", f"{size}px")
        if weight:
            self.set_property("font-weight", weight)
        return self

    def color(self, color: str) -> 'StyleBuilder':
        """设置文字颜色"""
        return self.set_property("color", color)

    def hover(self, **properties) -> 'StyleBuilder':
        """设置悬停状态样式"""
        self.pseudo_states["hover"] = properties
        return self

    def pressed(self, **properties) -> 'StyleBuilder':
        """设置按下状态样式"""
        self.pseudo_states["pressed"] = properties
        return self

    def disabled(self, **properties) -> 'StyleBuilder':
        """设置禁用状态样式"""
        self.pseudo_states["disabled"] = properties
        return self

    def child(self, selector: str, **properties) -> 'StyleBuilder':
        """设置子元素样式"""
        self.child_selectors[selector] = properties
        return self

    def build(self) -> str:
        """构建最终样式字符串"""
        style_parts = []

        # 主样式
        if self.properties:
            properties_str = "; ".join([f"{k}: {v}" for k, v in self.properties.items()])
            style_parts.append(f"{self.widget_type} {{ {properties_str}; }}")

        # 伪状态样式
        for pseudo_state, properties in self.pseudo_states.items():
            if properties:
                properties_str = "; ".join([f"{k}: {v}" for k, v in properties.items()])
                style_parts.append(f"{self.widget_type}:{pseudo_state} {{ {properties_str}; }}")

        # 子元素样式
        for selector, properties in self.child_selectors.items():
            if properties:
                properties_str = "; ".join([f"{k}: {v}" for k, v in properties.items()])
                style_parts.append(f"{self.widget_type} {selector} {{ {properties_str}; }}")

        return "\n".join(style_parts)


# ================================
# 预设样式函数
# ================================

def apply_apple_style(widget: QWidget, style_type: str = "card", **kwargs):
    """应用苹果风格样式"""
    manager = get_theme_manager()
    style = manager.get_style(style_type, **kwargs)
    widget.setStyleSheet(style)


def create_card_style(
    background_color: Optional[str] = None,
    border_radius: int = 12,
    padding: int = 16,
    shadow: bool = True
) -> str:
    """创建卡片样式"""
    manager = get_theme_manager()
    theme = manager.get_effective_theme()

    if background_color is None:
        background_color = get_color("secondary_system_background", theme)

    builder = StyleBuilder("QWidget")
    builder.background_color(background_color)
    builder.border_radius(border_radius)
    builder.padding(padding)

    if shadow and theme == ThemeMode.LIGHT:
        builder.set_property("border", "1px solid #E5E5EA")

    return builder.build()


def create_button_style(
    variant: str = "primary",
    size: str = "medium",
    **kwargs
) -> str:
    """创建按钮样式"""
    manager = get_theme_manager()
    return manager.get_style("button", variant=variant, size=size, **kwargs)


def create_input_style(**kwargs) -> str:
    """创建输入框样式"""
    manager = get_theme_manager()
    return manager.get_style("input", **kwargs)


# ================================
# 动画管理器
# ================================

class AnimationManager:
    """动画管理器"""

    @staticmethod
    def create_fade_animation(
        widget: QWidget,
        duration: int = 250,
        start_opacity: float = 0.0,
        end_opacity: float = 1.0
    ) -> QPropertyAnimation:
        """创建淡入淡出动画"""
        animation = QPropertyAnimation(widget, b"windowOpacity")
        animation.setDuration(duration)
        animation.setStartValue(start_opacity)
        animation.setEndValue(end_opacity)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        return animation

    @staticmethod
    def create_slide_animation(
        widget: QWidget,
        start_pos: Tuple[int, int],
        end_pos: Tuple[int, int],
        duration: int = 300
    ) -> QPropertyAnimation:
        """创建滑动动画"""
        animation = QPropertyAnimation(widget, b"pos")
        animation.setDuration(duration)
        animation.setStartValue(start_pos)
        animation.setEndValue(end_pos)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        return animation

    @staticmethod
    def create_scale_animation(
        widget: QWidget,
        start_scale: float = 0.8,
        end_scale: float = 1.0,
        duration: int = 200
    ) -> QPropertyAnimation:
        """创建缩放动画"""
        # 这里需要自定义属性或使用transform
        # 简化实现，使用几何变化
        start_rect = widget.geometry()
        end_rect = QRect(
            int(start_rect.x() + start_rect.width() * (1 - start_scale) / 2),
            int(start_rect.y() + start_rect.height() * (1 - start_scale) / 2),
            int(start_rect.width() * start_scale),
            int(start_rect.height() * start_scale)
        )

        animation = QPropertyAnimation(widget, b"geometry")
        animation.setDuration(duration)
        animation.setStartValue(end_rect)
        animation.setEndValue(start_rect)
        animation.setEasingCurve(QEasingCurve.Type.OutBack)
        return animation


# ================================
# 响应式设计管理器
# ================================

class ResponsiveManager:
    """响应式设计管理器"""

    @staticmethod
    def get_current_breakpoint() -> ResponsiveBreakpoint:
        """获取当前断点"""
        if hasattr(QApplication, 'instance') and QApplication.instance():
            # 获取主窗口尺寸
            primary_screen = QApplication.primaryScreen()
            if primary_screen:
                size = primary_screen.size()
                width = size.width()

                if width >= ResponsiveBreakpoint.LARGE.value:
                    return ResponsiveBreakpoint.LARGE
                elif width >= ResponsiveBreakpoint.DESKTOP.value:
                    return ResponsiveBreakpoint.DESKTOP
                elif width >= ResponsiveBreakpoint.TABLET.value:
                    return ResponsiveBreakpoint.TABLET
                else:
                    return ResponsiveBreakpoint.MOBILE

        return ResponsiveBreakpoint.DESKTOP

    @staticmethod
    def get_responsive_value(
        mobile: Any,
        tablet: Any = None,
        desktop: Any = None,
        large: Any = None
    ) -> Any:
        """根据当前断点获取响应式值"""
        breakpoint = ResponsiveManager.get_current_breakpoint()

        if breakpoint == ResponsiveBreakpoint.LARGE and large is not None:
            return large
        elif breakpoint == ResponsiveBreakpoint.DESKTOP and desktop is not None:
            return desktop
        elif breakpoint == ResponsiveBreakpoint.TABLET and tablet is not None:
            return tablet
        else:
            return mobile

    @staticmethod
    def is_mobile_size() -> bool:
        """是否为移动端尺寸"""
        return ResponsiveManager.get_current_breakpoint() == ResponsiveBreakpoint.MOBILE


def get_responsive_value(mobile: Any, tablet: Any = None, desktop: Any = None, large: Any = None) -> Any:
    """响应式值获取的便利函数"""
    return ResponsiveManager.get_responsive_value(mobile, tablet, desktop, large)


def is_mobile_size() -> bool:
    """移动端尺寸检查的便利函数"""
    return ResponsiveManager.is_mobile_size()


# ================================
# 便利动画函数
# ================================

def create_fade_animation(widget: QWidget, duration: int = 250, **kwargs) -> QPropertyAnimation:
    """创建淡入淡出动画的便利函数"""
    return AnimationManager.create_fade_animation(widget, duration, **kwargs)


def create_slide_animation(widget: QWidget, start_pos: Tuple[int, int],
                          end_pos: Tuple[int, int], duration: int = 300) -> QPropertyAnimation:
    """创建滑动动画的便利函数"""
    return AnimationManager.create_slide_animation(widget, start_pos, end_pos, duration)


def create_scale_animation(widget: QWidget, duration: int = 200, **kwargs) -> QPropertyAnimation:
    """创建缩放动画的便利函数"""
    return AnimationManager.create_scale_animation(widget, duration=duration, **kwargs)


# ================================
# 模块初始化
# ================================

def _initialize_styles_module():
    """初始化样式模块"""
    try:
        # 获取主题管理器（触发初始化）
        manager = get_theme_manager()

        # 安装自定义字体
        install_custom_fonts()

        _logger.info("UI样式模块初始化完成")
        return True

    except Exception as e:
        _logger.error(f"UI样式模块初始化失败: {e}")
        return False


def cleanup_styles_module():
    """清理样式模块"""
    global _theme_manager, _style_cache, _theme_callbacks

    try:
        # 清理缓存
        _style_cache.clear()

        # 清理回调
        _theme_callbacks.clear()

        # 清理主题管理器
        if _theme_manager:
            _theme_manager.clear_cache()
            _theme_manager = None

        _logger.info("UI样式模块清理完成")

    except Exception as e:
        _logger.warning(f"UI样式模块清理失败: {e}")


# 自动初始化
_module_initialized = _initialize_styles_module()

# 注册清理函数
import atexit
atexit.register(cleanup_styles_module)


# ================================
# 导入样式组件（延迟导入）
# ================================

def _lazy_import_style_components():
    """延迟导入样式组件"""
    global AppleColors, AppleFonts, AppleSpacing, AppleAnimations, AppleShadows
    global ColorScheme, SystemColors, SemanticColors, StatusColors, FontSystem

    try:
        from .apple_theme import (
            AppleSpacing, AppleAnimations, AppleShadows
        )
        from .colors import (
            ColorScheme, SystemColors, SemanticColors, StatusColors
        )
        from .fonts import FontSystem

        # 从主题管理器获取AppleColors和AppleFonts
        manager = get_theme_manager()
        AppleColors = manager.color_system
        AppleFonts = manager.font_system

        return True

    except Exception as e:
        _logger.warning(f"样式组件延迟导入失败: {e}")
        return False


# 执行延迟导入
_lazy_import_style_components()


if __name__ == "__main__":
    # 样式模块测试
    print("=== AI智能减脂监控系统 - UI样式模块测试 ===")
    print(f"版本: {__version__}")
    print(f"描述: {__description__}")
    print()

    # 测试主题管理器
    manager = get_theme_manager()
    print(f"当前主题: {manager.get_effective_theme().value}")
    print(f"强调色: {manager.get_accent_color().value}")
    print(f"字体缩放: {manager.get_font_scale()}")

    # 测试颜色系统
    primary_color = get_color("system_blue")
    print(f"主色调: {primary_color}")

    # 测试样式构建器
    style = (StyleBuilder("QPushButton")
             .background_color("#007AFF")
             .border_radius(8)
             .padding(12, 24)
             .color("#FFFFFF")
             .hover(background_color="#0056D6")
             .build())

    print(f"样式示例:\n{style}")

    # 测试响应式
    breakpoint = ResponsiveManager.get_current_breakpoint()
    print(f"当前断点: {breakpoint.name}")

    print("\nUI样式模块测试完成！")