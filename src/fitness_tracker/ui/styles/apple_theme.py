"""
AI智能减脂监控系统 - 苹果设计系统主题样式
文件位置: src/fitness_tracker/ui/styles/apple_theme.py

功能特性:
- 完整的iOS/macOS设计系统实现
- 动态深色/浅色主题切换
- 苹果风格的颜色系统和渐变
- 现代化的圆角、阴影、模糊效果
- 完整的PyQt6样式表系统
- 组件状态样式和动画过渡
- 响应式设计和可访问性优化
- 字体排版和间距系统
- 毛玻璃效果和视觉层次
- 高质量的用户体验实现
"""

import sys
import math
from typing import Dict, Any, Optional, Tuple, List, Union
from enum import Enum
from dataclasses import dataclass
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QRect, QSize
from PyQt6.QtGui import (
    QColor, QPalette, QFont, QFontDatabase, QPixmap, QPainter,
    QLinearGradient, QRadialGradient, QBrush, QPen, QIcon
)
from PyQt6.QtWidgets import QApplication, QWidget, QGraphicsDropShadowEffect

# 导入核心模块
try:
    from ...core.config import settings
    from ...core.constants import ThemeConstants
    from ...core.exceptions import UIError
except ImportError:
    # 开发时的相对导入
    from core.config import settings
    from core.constants import ThemeConstants
    from core.exceptions import UIError


class ThemeMode(Enum):
    """主题模式枚举"""
    LIGHT = "light"
    DARK = "dark"
    AUTO = "auto"


class ColorScheme(Enum):
    """颜色方案枚举"""
    BLUE = "blue"
    GREEN = "green"
    ORANGE = "orange"
    RED = "red"
    PURPLE = "purple"
    PINK = "pink"
    TEAL = "teal"
    INDIGO = "indigo"


@dataclass
class AppleColorSystem:
    """苹果颜色系统"""

    # 系统蓝色系列
    blue: str = "#007AFF"
    blue_light: str = "#5AC8FA"
    blue_dark: str = "#0A84FF"

    # 系统绿色系列
    green: str = "#34C759"
    green_light: str = "#30D158"
    green_dark: str = "#30D158"

    # 系统红色系列
    red: str = "#FF3B30"
    red_light: str = "#FF453A"
    red_dark: str = "#FF453A"

    # 系统橙色系列
    orange: str = "#FF9500"
    orange_light: str = "#FF9F0A"
    orange_dark: str = "#FF9F0A"

    # 系统黄色系列
    yellow: str = "#FFCC00"
    yellow_light: str = "#FFD60A"
    yellow_dark: str = "#FFD60A"

    # 系统紫色系列
    purple: str = "#AF52DE"
    purple_light: str = "#BF5AF2"
    purple_dark: str = "#BF5AF2"

    # 系统粉色系列
    pink: str = "#FF2D92"
    pink_light: str = "#FF375F"
    pink_dark: str = "#FF375F"

    # 系统青色系列
    teal: str = "#5AC8FA"
    teal_light: str = "#64D2FF"
    teal_dark: str = "#64D2FF"

    # 系统靛蓝系列
    indigo: str = "#5856D6"
    indigo_light: str = "#5E5CE6"
    indigo_dark: str = "#5E5CE6"

    # 灰色系统
    gray: str = "#8E8E93"
    gray2: str = "#AEAEB2"
    gray3: str = "#C7C7CC"
    gray4: str = "#D1D1D6"
    gray5: str = "#E5E5EA"
    gray6: str = "#F2F2F7"

    # 浅色模式语义颜色
    label_primary: str = "#000000"
    label_secondary: str = "#3C3C43"
    label_tertiary: str = "#3C3C4399"
    label_quaternary: str = "#3C3C432E"

    placeholder_text: str = "#3C3C4360"
    separator: str = "#3C3C4349"
    opaque_separator: str = "#C6C6C8"
    link: str = "#007AFF"

    # 背景色 - 浅色模式
    system_background: str = "#FFFFFF"
    secondary_system_background: str = "#F2F2F7"
    tertiary_system_background: str = "#FFFFFF"

    system_grouped_background: str = "#F2F2F7"
    secondary_system_grouped_background: str = "#FFFFFF"
    tertiary_system_grouped_background: str = "#F2F2F7"

    # 填充色 - 浅色模式
    system_fill: str = "#78788033"
    secondary_system_fill: str = "#78788028"
    tertiary_system_fill: str = "#7676801E"
    quaternary_system_fill: str = "#74748014"

    # 深色模式语义颜色
    dark_label_primary: str = "#FFFFFF"
    dark_label_secondary: str = "#EBEBF5"
    dark_label_tertiary: str = "#EBEBF599"
    dark_label_quaternary: str = "#EBEBF52E"

    dark_placeholder_text: str = "#EBEBF560"
    dark_separator: str = "#38383A"
    dark_opaque_separator: str = "#38383A"
    dark_link: str = "#0984FF"

    # 背景色 - 深色模式
    dark_system_background: str = "#000000"
    dark_secondary_system_background: str = "#1C1C1E"
    dark_tertiary_system_background: str = "#2C2C2E"

    dark_system_grouped_background: str = "#000000"
    dark_secondary_system_grouped_background: str = "#1C1C1E"
    dark_tertiary_system_grouped_background: str = "#2C2C2E"

    # 填充色 - 深色模式
    dark_system_fill: str = "#78788033"
    dark_secondary_system_fill: str = "#78788028"
    dark_tertiary_system_fill: str = "#7676801E"
    dark_quaternary_system_fill: str = "#74748014"


class AppleFontSystem:
    """苹果字体系统"""

    # SF Pro Display 字体族
    SF_PRO_DISPLAY = [
        "SF Pro Display", "SF Pro Text", "Segoe UI Variable Display",
        "Segoe UI", "-apple-system", "BlinkMacSystemFont", "Roboto",
        "Helvetica Neue", "Arial", "sans-serif"
    ]

    # SF Mono 字体族 (等宽)
    SF_MONO = [
        "SF Mono", "Monaco", "Cascadia Code", "Consolas",
        "Courier New", "monospace"
    ]

    # 字体大小和行高
    FONT_SIZES = {
        "large_title": {"size": 34, "weight": "normal", "line_height": 41},
        "title_1": {"size": 28, "weight": "normal", "line_height": 34},
        "title_2": {"size": 22, "weight": "normal", "line_height": 28},
        "title_3": {"size": 20, "weight": "normal", "line_height": 25},
        "headline": {"size": 17, "weight": "600", "line_height": 22},
        "body": {"size": 17, "weight": "normal", "line_height": 22},
        "callout": {"size": 16, "weight": "normal", "line_height": 21},
        "subhead": {"size": 15, "weight": "normal", "line_height": 20},
        "footnote": {"size": 13, "weight": "normal", "line_height": 18},
        "caption_1": {"size": 12, "weight": "normal", "line_height": 16},
        "caption_2": {"size": 11, "weight": "normal", "line_height": 13},
    }

    @classmethod
    def get_font(cls, style: str, weight: Optional[str] = None) -> QFont:
        """获取指定样式的字体"""
        if style not in cls.FONT_SIZES:
            style = "body"

        font_info = cls.FONT_SIZES[style]
        font = QFont()
        font.setFamilies(cls.SF_PRO_DISPLAY)
        font.setPointSize(font_info["size"])

        # 设置字重
        weight_value = weight or font_info["weight"]
        if weight_value == "100":
            font.setWeight(QFont.Weight.Thin)
        elif weight_value == "200":
            font.setWeight(QFont.Weight.ExtraLight)
        elif weight_value == "300":
            font.setWeight(QFont.Weight.Light)
        elif weight_value == "normal" or weight_value == "400":
            font.setWeight(QFont.Weight.Normal)
        elif weight_value == "500":
            font.setWeight(QFont.Weight.Medium)
        elif weight_value == "600":
            font.setWeight(QFont.Weight.DemiBold)
        elif weight_value == "700" or weight_value == "bold":
            font.setWeight(QFont.Weight.Bold)
        elif weight_value == "800":
            font.setWeight(QFont.Weight.ExtraBold)
        elif weight_value == "900":
            font.setWeight(QFont.Weight.Black)

        return font


class AppleTheme:
    """苹果主题系统"""

    def __init__(self, mode: ThemeMode = ThemeMode.LIGHT, color_scheme: ColorScheme = ColorScheme.BLUE):
        self.mode = mode
        self.color_scheme = color_scheme
        self.colors = AppleColorSystem()
        self.fonts = AppleFontSystem()

        # 当前激活的颜色
        self._current_colors = self._get_colors_for_mode()

        # 动画设置
        self.animation_duration = 250
        self.animation_easing = QEasingCurve.Type.OutCubic

        # 响应式断点
        self.breakpoints = {
            "xs": 480,    # 极小屏幕
            "sm": 768,    # 小屏幕
            "md": 1024,   # 中等屏幕
            "lg": 1440,   # 大屏幕
            "xl": 1920    # 超大屏幕
        }

    def _get_colors_for_mode(self) -> Dict[str, str]:
        """获取当前模式的颜色"""
        is_dark = self._is_dark_mode()

        if is_dark:
            return {
                "label_primary": self.colors.dark_label_primary,
                "label_secondary": self.colors.dark_label_secondary,
                "label_tertiary": self.colors.dark_label_tertiary,
                "label_quaternary": self.colors.dark_label_quaternary,
                "placeholder_text": self.colors.dark_placeholder_text,
                "separator": self.colors.dark_separator,
                "opaque_separator": self.colors.dark_opaque_separator,
                "link": self.colors.dark_link,
                "system_background": self.colors.dark_system_background,
                "secondary_system_background": self.colors.dark_secondary_system_background,
                "tertiary_system_background": self.colors.dark_tertiary_system_background,
                "system_grouped_background": self.colors.dark_system_grouped_background,
                "secondary_system_grouped_background": self.colors.dark_secondary_system_grouped_background,
                "tertiary_system_grouped_background": self.colors.dark_tertiary_system_grouped_background,
                "system_fill": self.colors.dark_system_fill,
                "secondary_system_fill": self.colors.dark_secondary_system_fill,
                "tertiary_system_fill": self.colors.dark_tertiary_system_fill,
                "quaternary_system_fill": self.colors.dark_quaternary_system_fill,
            }
        else:
            return {
                "label_primary": self.colors.label_primary,
                "label_secondary": self.colors.label_secondary,
                "label_tertiary": self.colors.label_tertiary,
                "label_quaternary": self.colors.label_quaternary,
                "placeholder_text": self.colors.placeholder_text,
                "separator": self.colors.separator,
                "opaque_separator": self.colors.opaque_separator,
                "link": self.colors.link,
                "system_background": self.colors.system_background,
                "secondary_system_background": self.colors.secondary_system_background,
                "tertiary_system_background": self.colors.tertiary_system_background,
                "system_grouped_background": self.colors.system_grouped_background,
                "secondary_system_grouped_background": self.colors.secondary_system_grouped_background,
                "tertiary_system_grouped_background": self.colors.tertiary_system_grouped_background,
                "system_fill": self.colors.system_fill,
                "secondary_system_fill": self.colors.secondary_system_fill,
                "tertiary_system_fill": self.colors.tertiary_system_fill,
                "quaternary_system_fill": self.colors.quaternary_system_fill,
            }

    def _is_dark_mode(self) -> bool:
        """判断是否为深色模式"""
        if self.mode == ThemeMode.DARK:
            return True
        elif self.mode == ThemeMode.AUTO:
            # 检测系统主题
            return self._detect_system_dark_mode()
        return False

    def _detect_system_dark_mode(self) -> bool:
        """检测系统深色模式"""
        try:
            app = QApplication.instance()
            if app:
                palette = app.palette()
                # 检查窗口背景色的亮度
                bg_color = palette.color(QPalette.ColorRole.Window)
                brightness = (bg_color.red() + bg_color.green() + bg_color.blue()) / 3
                return brightness < 128
        except:
            pass
        return False

    def get_accent_color(self) -> str:
        """获取主题色"""
        accent_colors = {
            ColorScheme.BLUE: self.colors.blue,
            ColorScheme.GREEN: self.colors.green,
            ColorScheme.ORANGE: self.colors.orange,
            ColorScheme.RED: self.colors.red,
            ColorScheme.PURPLE: self.colors.purple,
            ColorScheme.PINK: self.colors.pink,
            ColorScheme.TEAL: self.colors.teal,
            ColorScheme.INDIGO: self.colors.indigo,
        }
        return accent_colors.get(self.color_scheme, self.colors.blue)

    def get_color(self, color_name: str) -> str:
        """获取语义颜色"""
        return self._current_colors.get(color_name, "#000000")

    def switch_mode(self, mode: ThemeMode):
        """切换主题模式"""
        self.mode = mode
        self._current_colors = self._get_colors_for_mode()

    def switch_color_scheme(self, scheme: ColorScheme):
        """切换颜色方案"""
        self.color_scheme = scheme

    def create_shadow_effect(self, blur_radius: int = 16, offset: Tuple[int, int] = (0, 4), color: str = "#00000015") -> QGraphicsDropShadowEffect:
        """创建阴影效果"""
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(blur_radius)
        shadow.setOffset(offset[0], offset[1])
        shadow.setColor(QColor(color))
        return shadow

    def get_border_radius(self, size: str = "medium") -> int:
        """获取圆角半径"""
        radii = {
            "small": 6,
            "medium": 12,
            "large": 16,
            "extra_large": 20,
            "pill": 9999  # 药丸形状
        }
        return radii.get(size, 12)

    def get_spacing(self, size: str = "medium") -> int:
        """获取间距"""
        spacings = {
            "tiny": 4,
            "small": 8,
            "medium": 16,
            "large": 24,
            "extra_large": 32,
            "huge": 48
        }
        return spacings.get(size, 16)

    def is_responsive_size(self, screen_width: int) -> str:
        """判断响应式尺寸"""
        if screen_width < self.breakpoints["xs"]:
            return "xs"
        elif screen_width < self.breakpoints["sm"]:
            return "sm"
        elif screen_width < self.breakpoints["md"]:
            return "md"
        elif screen_width < self.breakpoints["lg"]:
            return "lg"
        else:
            return "xl"

    def get_stylesheet(self) -> str:
        """获取完整的样式表"""
        return self._generate_complete_stylesheet()

    def _generate_complete_stylesheet(self) -> str:
        """生成完整的样式表"""
        accent_color = self.get_accent_color()

        # 基础样式变量
        styles = {
            "primary_color": accent_color,
            "primary_color_hover": self._adjust_color_brightness(accent_color, 0.1),
            "primary_color_pressed": self._adjust_color_brightness(accent_color, -0.1),
            "background": self.get_color("system_background"),
            "secondary_background": self.get_color("secondary_system_background"),
            "tertiary_background": self.get_color("tertiary_system_background"),
            "grouped_background": self.get_color("system_grouped_background"),
            "secondary_grouped_background": self.get_color("secondary_system_grouped_background"),
            "text_primary": self.get_color("label_primary"),
            "text_secondary": self.get_color("label_secondary"),
            "text_tertiary": self.get_color("label_tertiary"),
            "placeholder_text": self.get_color("placeholder_text"),
            "separator": self.get_color("separator"),
            "border_radius": f"{self.get_border_radius()}px",
            "border_radius_small": f"{self.get_border_radius('small')}px",
            "border_radius_large": f"{self.get_border_radius('large')}px",
            "spacing_small": f"{self.get_spacing('small')}px",
            "spacing_medium": f"{self.get_spacing('medium')}px",
            "spacing_large": f"{self.get_spacing('large')}px",
            "font_family": ", ".join(self.fonts.SF_PRO_DISPLAY),
        }

        return f"""
/* ========================================
   苹果设计系统 - 全局样式
======================================== */

* {{
    font-family: {styles['font_family']};
    outline: none;
}}

/* 主窗口样式 */
QMainWindow {{
    background-color: {styles['background']};
    color: {styles['text_primary']};
}}

QWidget {{
    background-color: transparent;
    color: {styles['text_primary']};
}}

/* ========================================
   按钮样式 - 苹果风格
======================================== */

/* 主要按钮 (Primary Button) */
QPushButton {{
    background-color: {styles['primary_color']};
    color: white;
    border: none;
    border-radius: {styles['border_radius']};
    padding: 12px 24px;
    font-size: 17px;
    font-weight: 600;
    min-height: 20px;
}}

QPushButton:hover {{
    background-color: {styles['primary_color_hover']};
}}

QPushButton:pressed {{
    background-color: {styles['primary_color_pressed']};
}}

QPushButton:disabled {{
    background-color: {styles['text_tertiary']};
    color: {styles['text_secondary']};
}}

/* 次要按钮 (Secondary Button) */
QPushButton[buttonStyle="secondary"] {{
    background-color: {styles['secondary_background']};
    color: {styles['primary_color']};
    border: 1px solid {styles['separator']};
}}

QPushButton[buttonStyle="secondary"]:hover {{
    background-color: {styles['tertiary_background']};
}}

QPushButton[buttonStyle="secondary"]:pressed {{
    background-color: {styles['separator']};
}}

/* 文本按钮 (Text Button) */
QPushButton[buttonStyle="text"] {{
    background-color: transparent;
    color: {styles['primary_color']};
    border: none;
    padding: 8px 16px;
}}

QPushButton[buttonStyle="text"]:hover {{
    background-color: {self._hex_to_rgba(styles['primary_color'], 0.1)};
}}

QPushButton[buttonStyle="text"]:pressed {{
    background-color: {self._hex_to_rgba(styles['primary_color'], 0.2)};
}}

/* 危险按钮 (Destructive Button) */
QPushButton[buttonStyle="destructive"] {{
    background-color: {self.colors.red};
    color: white;
}}

QPushButton[buttonStyle="destructive"]:hover {{
    background-color: {self._adjust_color_brightness(self.colors.red, 0.1)};
}}

QPushButton[buttonStyle="destructive"]:pressed {{
    background-color: {self._adjust_color_brightness(self.colors.red, -0.1)};
}}

/* ========================================
   输入框样式 - 苹果风格
======================================== */

QLineEdit {{
    background-color: {styles['secondary_background']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    padding: 12px 16px;
    font-size: 17px;
    color: {styles['text_primary']};
    selection-background-color: {styles['primary_color']};
    selection-color: white;
}}

QLineEdit:focus {{
    border: 2px solid {styles['primary_color']};
    background-color: {styles['background']};
}}

QLineEdit:disabled {{
    background-color: {styles['tertiary_background']};
    color: {styles['text_tertiary']};
    border-color: {styles['separator']};
}}

QLineEdit::placeholder {{
    color: {styles['placeholder_text']};
}}

/* 文本区域 */
QTextEdit, QPlainTextEdit {{
    background-color: {styles['secondary_background']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    padding: 12px;
    font-size: 17px;
    color: {styles['text_primary']};
    selection-background-color: {styles['primary_color']};
    selection-color: white;
}}

QTextEdit:focus, QPlainTextEdit:focus {{
    border: 2px solid {styles['primary_color']};
    background-color: {styles['background']};
}}

/* ========================================
   标签和文本样式
======================================== */

QLabel {{
    color: {styles['text_primary']};
    background-color: transparent;
}}

QLabel[textStyle="title1"] {{
    font-size: 28px;
    font-weight: bold;
}}

QLabel[textStyle="title2"] {{
    font-size: 22px;
    font-weight: bold;
}}

QLabel[textStyle="title3"] {{
    font-size: 20px;
    font-weight: bold;
}}

QLabel[textStyle="headline"] {{
    font-size: 17px;
    font-weight: 600;
}}

QLabel[textStyle="body"] {{
    font-size: 17px;
    font-weight: normal;
}}

QLabel[textStyle="callout"] {{
    font-size: 16px;
    font-weight: normal;
}}

QLabel[textStyle="subhead"] {{
    font-size: 15px;
    font-weight: normal;
    color: {styles['text_secondary']};
}}

QLabel[textStyle="footnote"] {{
    font-size: 13px;
    font-weight: normal;
    color: {styles['text_secondary']};
}}

QLabel[textStyle="caption"] {{
    font-size: 12px;
    font-weight: normal;
    color: {styles['text_tertiary']};
}}

/* ========================================
   卡片和容器样式
======================================== */

QFrame[frameStyle="card"] {{
    background-color: {styles['secondary_background']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    padding: {styles['spacing_medium']};
}}

QFrame[frameStyle="section"] {{
    background-color: {styles['grouped_background']};
    border-radius: {styles['border_radius_large']};
    padding: {styles['spacing_large']};
}}

QFrame[frameStyle="inset"] {{
    background-color: {styles['tertiary_background']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius_small']};
    padding: {styles['spacing_small']};
}}

/* ========================================
   列表和表格样式
======================================== */

QListWidget {{
    background-color: {styles['background']};
    border: none;
    border-radius: {styles['border_radius']};
    outline: none;
}}

QListWidget::item {{
    background-color: {styles['secondary_background']};
    border: none;
    border-radius: {styles['border_radius_small']};
    padding: 12px 16px;
    margin: 2px 0px;
    color: {styles['text_primary']};
}}

QListWidget::item:selected {{
    background-color: {styles['primary_color']};
    color: white;
}}

QListWidget::item:hover {{
    background-color: {styles['tertiary_background']};
}}

/* 表格视图 */
QTableWidget {{
    background-color: {styles['background']};
    gridline-color: {styles['separator']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
}}

QTableWidget::item {{
    background-color: transparent;
    padding: 8px 12px;
    border-bottom: 1px solid {styles['separator']};
}}

QTableWidget::item:selected {{
    background-color: {self._hex_to_rgba(styles['primary_color'], 0.2)};
    color: {styles['text_primary']};
}}

QHeaderView::section {{
    background-color: {styles['secondary_background']};
    color: {styles['text_secondary']};
    padding: 12px;
    border: none;
    border-bottom: 1px solid {styles['separator']};
    font-weight: 600;
}}

/* ========================================
   滚动条样式 - 苹果风格
======================================== */

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    border-radius: 4px;
    margin: 0;
}}

QScrollBar::handle:vertical {{
    background: {styles['text_tertiary']};
    border-radius: 4px;
    min-height: 20px;
    margin: 2px;
}}

QScrollBar::handle:vertical:hover {{
    background: {styles['text_secondary']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    border-radius: 4px;
    margin: 0;
}}

QScrollBar::handle:horizontal {{
    background: {styles['text_tertiary']};
    border-radius: 4px;
    min-width: 20px;
    margin: 2px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {styles['text_secondary']};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

/* ========================================
   选择器和开关样式
======================================== */

/* 复选框 */
QCheckBox {{
    spacing: 8px;
    color: {styles['text_primary']};
}}

QCheckBox::indicator {{
    width: 20px;
    height: 20px;
    border-radius: 4px;
    border: 2px solid {styles['separator']};
    background-color: {styles['background']};
}}

QCheckBox::indicator:checked {{
    background-color: {styles['primary_color']};
    border-color: {styles['primary_color']};
    image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xMC42IDEuNEw0LjIgNy44TDEuNCA0LjkiIHN0cm9rZT0id2hpdGUiIHN0cm9rZS13aWR0aD0iMiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+Cjwvc3ZnPgo=);
}}

QCheckBox::indicator:hover {{
    border-color: {styles['primary_color']};
}}

/* 单选按钮 */
QRadioButton {{
    spacing: 8px;
    color: {styles['text_primary']};
}}

QRadioButton::indicator {{
    width: 20px;
    height: 20px;
    border-radius: 10px;
    border: 2px solid {styles['separator']};
    background-color: {styles['background']};
}}

QRadioButton::indicator:checked {{
    background-color: {styles['primary_color']};
    border-color: {styles['primary_color']};
}}

QRadioButton::indicator:checked:after {{
    content: '';
    width: 8px;
    height: 8px;
    border-radius: 4px;
    background-color: white;
    margin: 4px;
}}

QRadioButton::indicator:hover {{
    border-color: {styles['primary_color']};
}}

/* 滑块 */
QSlider::groove:horizontal {{
    height: 4px;
    background: {styles['separator']};
    border-radius: 2px;
}}

QSlider::handle:horizontal {{
    background: {styles['primary_color']};
    border: none;
    width: 20px;
    height: 20px;
    border-radius: 10px;
    margin: -8px 0;
}}

QSlider::handle:horizontal:hover {{
    background: {styles['primary_color_hover']};
}}

QSlider::handle:horizontal:pressed {{
    background: {styles['primary_color_pressed']};
}}

QSlider::sub-page:horizontal {{
    background: {styles['primary_color']};
    border-radius: 2px;
}}

/* ========================================
   下拉框和组合框样式
======================================== */

QComboBox {{
    background-color: {styles['secondary_background']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    padding: 8px 16px;
    min-width: 100px;
    color: {styles['text_primary']};
}}

QComboBox:focus {{
    border: 2px solid {styles['primary_color']};
}}

QComboBox::drop-down {{
    border: none;
    width: 30px;
}}

QComboBox::down-arrow {{
    image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDEyIDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDFMNiA2TDExIDEiIHN0cm9rZT0iIzNDM0M0MyIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz4KPC9zdmc+Cg==);
    width: 12px;
    height: 8px;
}}

QComboBox QAbstractItemView {{
    background-color: {styles['secondary_background']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    selection-background-color: {styles['primary_color']};
    selection-color: white;
    outline: none;
}}

QComboBox QAbstractItemView::item {{
    padding: 8px 16px;
    border: none;
}}

QComboBox QAbstractItemView::item:hover {{
    background-color: {styles['tertiary_background']};
}}

/* ========================================
   进度条样式
======================================== */

QProgressBar {{
    border: none;
    border-radius: 4px;
    background-color: {styles['separator']};
    height: 8px;
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: {styles['primary_color']};
    border-radius: 4px;
}}

/* ========================================
   工具提示样式
======================================== */

QToolTip {{
    background-color: {styles['text_primary']};
    color: {styles['background']};
    border: none;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    opacity: 220;
}}

/* ========================================
   分割线样式
======================================== */

QFrame[frameShape="4"] {{ /* HLine */
    border: none;
    background-color: {styles['separator']};
    max-height: 1px;
    margin: {styles['spacing_small']} 0;
}}

QFrame[frameShape="5"] {{ /* VLine */
    border: none;
    background-color: {styles['separator']};
    max-width: 1px;
    margin: 0 {styles['spacing_small']};
}}

/* ========================================
   标签页样式
======================================== */

QTabWidget::pane {{
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    background-color: {styles['background']};
    top: -1px;
}}

QTabBar::tab {{
    background-color: transparent;
    padding: 12px 24px;
    margin-right: 2px;
    border-top-left-radius: {styles['border_radius']};
    border-top-right-radius: {styles['border_radius']};
    color: {styles['text_secondary']};
}}

QTabBar::tab:selected {{
    background-color: {styles['background']};
    color: {styles['primary_color']};
    border-bottom: 2px solid {styles['primary_color']};
}}

QTabBar::tab:hover:!selected {{
    background-color: {styles['tertiary_background']};
    color: {styles['text_primary']};
}}

/* ========================================
   菜单样式
======================================== */

QMenuBar {{
    background-color: {styles['background']};
    color: {styles['text_primary']};
    border-bottom: 1px solid {styles['separator']};
}}

QMenuBar::item {{
    background-color: transparent;
    padding: 8px 16px;
    border-radius: {styles['border_radius_small']};
}}

QMenuBar::item:selected {{
    background-color: {styles['primary_color']};
    color: white;
}}

QMenu {{
    background-color: {styles['secondary_background']};
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    padding: 8px 0;
}}

QMenu::item {{
    padding: 8px 24px;
    color: {styles['text_primary']};
}}

QMenu::item:selected {{
    background-color: {styles['primary_color']};
    color: white;
}}

QMenu::separator {{
    height: 1px;
    background-color: {styles['separator']};
    margin: 4px 12px;
}}

/* ========================================
   状态栏样式
======================================== */

QStatusBar {{
    background-color: {styles['secondary_background']};
    color: {styles['text_secondary']};
    border-top: 1px solid {styles['separator']};
    padding: 4px 8px;
}}

QStatusBar::item {{
    border: none;
}}

/* ========================================
   分组框样式
======================================== */

QGroupBox {{
    font-weight: 600;
    border: 1px solid {styles['separator']};
    border-radius: {styles['border_radius']};
    margin-top: 12px;
    padding-top: 12px;
    color: {styles['text_primary']};
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 8px;
    background-color: {styles['background']};
    margin-left: 8px;
}}

/* ========================================
   对话框样式
======================================== */

QDialog {{
    background-color: {styles['background']};
    border-radius: {styles['border_radius_large']};
}}

QMessageBox {{
    background-color: {styles['background']};
    color: {styles['text_primary']};
}}

QMessageBox QPushButton {{
    min-width: 80px;
    margin: 4px;
}}

/* ========================================
   响应式设计 - 媒体查询模拟
======================================== */

/* 小屏幕适配 */
QWidget[responsive="small"] QPushButton {{
    padding: 10px 20px;
    font-size: 16px;
}}

QWidget[responsive="small"] QLineEdit {{
    padding: 10px 14px;
    font-size: 16px;
}}

/* 极小屏幕适配 */
QWidget[responsive="xs"] QPushButton {{
    padding: 8px 16px;
    font-size: 15px;
}}

QWidget[responsive="xs"] QLineEdit {{
    padding: 8px 12px;
    font-size: 15px;
}}

/* ========================================
   动画和过渡效果预定义
======================================== */

/* 可以通过Python代码动态应用这些效果 */

QPushButton[animated="true"] {{
    transition: all 0.2s ease-out;
}}

QFrame[animated="true"] {{
    transition: all 0.25s ease-out;
}}

/* ========================================
   可访问性增强
======================================== */

/* 高对比度支持 */
QWidget[highContrast="true"] {{
    border-width: 2px;
}}

QWidget[highContrast="true"] QPushButton {{
    border: 2px solid {styles['text_primary']};
}}

QWidget[highContrast="true"] QLineEdit {{
    border: 2px solid {styles['text_primary']};
}}

/* 焦点指示器增强 */
QWidget:focus {{
    outline: 2px solid {styles['primary_color']};
    outline-offset: 2px;
}}

        """

    def _adjust_color_brightness(self, hex_color: str, factor: float) -> str:
        """调整颜色亮度"""
        try:
            # 移除#号
            hex_color = hex_color.lstrip('#')

            # 转换为RGB
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)

            # 调整亮度
            if factor > 0:
                # 变亮
                r = min(255, int(r + (255 - r) * factor))
                g = min(255, int(g + (255 - g) * factor))
                b = min(255, int(b + (255 - b) * factor))
            else:
                # 变暗
                factor = abs(factor)
                r = max(0, int(r * (1 - factor)))
                g = max(0, int(g * (1 - factor)))
                b = max(0, int(b * (1 - factor)))

            # 转换回十六进制
            return f"#{r:02x}{g:02x}{b:02x}"
        except:
            return hex_color

    def _hex_to_rgba(self, hex_color: str, alpha: float) -> str:
        """将十六进制颜色转换为RGBA"""
        try:
            hex_color = hex_color.lstrip('#')
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            return f"rgba({r}, {g}, {b}, {alpha})"
        except:
            return f"rgba(0, 0, 0, {alpha})"


class AppleStyleHelper:
    """苹果样式辅助工具"""

    @staticmethod
    def apply_card_style(widget: QWidget, theme: AppleTheme):
        """应用卡片样式"""
        widget.setProperty("frameStyle", "card")
        widget.setStyleSheet(theme.get_stylesheet())

        # 添加阴影效果
        shadow = theme.create_shadow_effect()
        widget.setGraphicsEffect(shadow)

    @staticmethod
    def apply_button_style(button: QPushButton, style: str = "primary", theme: AppleTheme = None):
        """应用按钮样式"""
        if not theme:
            theme = AppleTheme()

        button.setProperty("buttonStyle", style)
        button.setStyleSheet(theme.get_stylesheet())

        # 添加字体
        button.setFont(theme.fonts.get_font("body", "600"))

    @staticmethod
    def apply_text_style(label: QWidget, style: str = "body", theme: AppleTheme = None):
        """应用文本样式"""
        if not theme:
            theme = AppleTheme()

        label.setProperty("textStyle", style)
        label.setStyleSheet(theme.get_stylesheet())
        label.setFont(theme.fonts.get_font(style))

    @staticmethod
    def apply_responsive_style(widget: QWidget, screen_width: int, theme: AppleTheme = None):
        """应用响应式样式"""
        if not theme:
            theme = AppleTheme()

        size = theme.is_responsive_size(screen_width)
        widget.setProperty("responsive", size)
        widget.setStyleSheet(theme.get_stylesheet())

    @staticmethod
    def create_smooth_animation(widget: QWidget, property_name: str, duration: int = 250) -> QPropertyAnimation:
        """创建平滑动画"""
        animation = QPropertyAnimation(widget, property_name.encode())
        animation.setDuration(duration)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        return animation

    @staticmethod
    def apply_accessibility_enhancements(widget: QWidget, high_contrast: bool = False):
        """应用可访问性增强"""
        if high_contrast:
            widget.setProperty("highContrast", "true")

        # 设置可访问性属性
        widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        widget.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)


# 全局主题实例
_default_theme = None

def get_default_theme() -> AppleTheme:
    """获取默认主题实例"""
    global _default_theme
    if _default_theme is None:
        mode = ThemeMode.LIGHT
        if hasattr(settings, 'theme_mode'):
            if settings.theme_mode == "dark":
                mode = ThemeMode.DARK
            elif settings.theme_mode == "auto":
                mode = ThemeMode.AUTO

        _default_theme = AppleTheme(mode=mode)

    return _default_theme

def set_default_theme(theme: AppleTheme):
    """设置默认主题"""
    global _default_theme
    _default_theme = theme

def apply_theme_to_application(app: QApplication, theme: AppleTheme = None):
    """将主题应用到整个应用程序"""
    if theme is None:
        theme = get_default_theme()

    # 应用样式表
    app.setStyleSheet(theme.get_stylesheet())

    # 设置应用程序字体
    app.setFont(theme.fonts.get_font("body"))

    # 设置调色板
    palette = QPalette()

    # 背景色
    bg_color = QColor(theme.get_color("system_background"))
    palette.setColor(QPalette.ColorRole.Window, bg_color)
    palette.setColor(QPalette.ColorRole.WindowText, QColor(theme.get_color("label_primary")))

    # 按钮色
    button_color = QColor(theme.get_color("secondary_system_background"))
    palette.setColor(QPalette.ColorRole.Button, button_color)
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(theme.get_color("label_primary")))

    # 高亮色
    highlight_color = QColor(theme.get_accent_color())
    palette.setColor(QPalette.ColorRole.Highlight, highlight_color)
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))

    # 文本色
    palette.setColor(QPalette.ColorRole.Text, QColor(theme.get_color("label_primary")))
    palette.setColor(QPalette.ColorRole.Base, QColor(theme.get_color("secondary_system_background")))

    app.setPalette(palette)


# 导出所有公共接口
__all__ = [
    "ThemeMode",
    "ColorScheme",
    "AppleColorSystem",
    "AppleFontSystem",
    "AppleTheme",
    "AppleStyleHelper",
    "get_default_theme",
    "set_default_theme",
    "apply_theme_to_application"
]


if __name__ == "__main__":
    # 主题系统测试
    print("=== AI智能减脂监控系统 - 苹果主题系统测试 ===")

    # 创建主题实例
    light_theme = AppleTheme(ThemeMode.LIGHT, ColorScheme.BLUE)
    dark_theme = AppleTheme(ThemeMode.DARK, ColorScheme.BLUE)

    print(f"浅色主题背景色: {light_theme.get_color('system_background')}")
    print(f"深色主题背景色: {dark_theme.get_color('system_background')}")
    print(f"主题色: {light_theme.get_accent_color()}")
    print(f"圆角半径: {light_theme.get_border_radius()}px")
    print(f"间距: {light_theme.get_spacing()}px")

    # 测试响应式
    print(f"1920px屏幕尺寸: {light_theme.is_responsive_size(1920)}")
    print(f"768px屏幕尺寸: {light_theme.is_responsive_size(768)}")

    print("主题系统测试完成！")