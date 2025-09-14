"""
AI智能减脂监控系统 - 颜色系统和调色板管理
文件位置: src/fitness_tracker/ui/styles/colors.py

功能特性:
- 完整的Apple设计系统颜色定义
- 语义化颜色命名和动态主题支持
- 颜色空间转换和数学计算
- 对比度计算和可访问性验证
- 动态颜色生成和主题色变体
- 渐变色定义和动画过渡支持
- 品牌色和功能色系统
- 颜色调试和测试工具
- 自适应颜色算法
- 颜色心理学优化建议
"""

import re
import math
import colorsys
import random
from typing import Dict, List, Tuple, Optional, Union, NamedTuple, Callable
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import logging

# 第三方库
try:
    import numpy as np
    from PyQt6.QtGui import QColor, QPalette
    from PyQt6.QtCore import QPropertyAnimation, QEasingCurve
except ImportError as e:
    print(f"Warning: Some color dependencies not available: {e}")

# 导入项目模块
try:
    from ...core.exceptions import ValidationError, UIError
    from ...core.constants import ThemeConstants
except ImportError:
    # 开发时的相对导入
    print("Warning: Using fallback imports for development")


# ================================
# 颜色空间和数据结构
# ================================

class ColorSpace(Enum):
    """颜色空间枚举"""
    RGB = "rgb"
    HSL = "hsl"
    HSV = "hsv"
    LAB = "lab"
    XYZ = "xyz"
    HEX = "hex"


class ColorFormat(Enum):
    """颜色格式枚举"""
    HEX = "hex"           # #FF0000
    HEX_SHORT = "hex3"    # #F00
    RGB = "rgb"           # rgb(255, 0, 0)
    RGBA = "rgba"         # rgba(255, 0, 0, 1.0)
    HSL = "hsl"           # hsl(0, 100%, 50%)
    HSLA = "hsla"         # hsla(0, 100%, 50%, 1.0)
    HSV = "hsv"           # hsv(0, 100%, 100%)
    NAME = "name"         # red


@dataclass(frozen=True)
class RGB:
    """RGB颜色数据类"""
    r: int
    g: int
    b: int
    a: float = 1.0

    def __post_init__(self):
        """验证RGB值范围"""
        if not (0 <= self.r <= 255):
            raise ValidationError(f"红色值超出范围 (0-255): {self.r}")
        if not (0 <= self.g <= 255):
            raise ValidationError(f"绿色值超出范围 (0-255): {self.g}")
        if not (0 <= self.b <= 255):
            raise ValidationError(f"蓝色值超出范围 (0-255): {self.b}")
        if not (0.0 <= self.a <= 1.0):
            raise ValidationError(f"透明度值超出范围 (0.0-1.0): {self.a}")

    @property
    def normalized(self) -> Tuple[float, float, float, float]:
        """返回归一化的RGB值 (0.0-1.0)"""
        return (self.r / 255.0, self.g / 255.0, self.b / 255.0, self.a)

    def to_hex(self) -> str:
        """转换为十六进制格式"""
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"

    def to_hex_with_alpha(self) -> str:
        """转换为带透明度的十六进制格式"""
        alpha = int(self.a * 255)
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}{alpha:02X}"


@dataclass(frozen=True)
class HSL:
    """HSL颜色数据类"""
    h: float  # 色相 0-360
    s: float  # 饱和度 0-100
    l: float  # 亮度 0-100
    a: float = 1.0

    def __post_init__(self):
        """验证HSL值范围"""
        if not (0.0 <= self.h <= 360.0):
            raise ValidationError(f"色相值超出范围 (0-360): {self.h}")
        if not (0.0 <= self.s <= 100.0):
            raise ValidationError(f"饱和度值超出范围 (0-100): {self.s}")
        if not (0.0 <= self.l <= 100.0):
            raise ValidationError(f"亮度值超出范围 (0-100): {self.l}")
        if not (0.0 <= self.a <= 1.0):
            raise ValidationError(f"透明度值超出范围 (0.0-1.0): {self.a}")

    @property
    def normalized(self) -> Tuple[float, float, float, float]:
        """返回归一化的HSL值"""
        return (self.h / 360.0, self.s / 100.0, self.l / 100.0, self.a)


@dataclass(frozen=True)
class HSV:
    """HSV颜色数据类"""
    h: float  # 色相 0-360
    s: float  # 饱和度 0-100
    v: float  # 明度 0-100
    a: float = 1.0

    def __post_init__(self):
        """验证HSV值范围"""
        if not (0.0 <= self.h <= 360.0):
            raise ValidationError(f"色相值超出范围 (0-360): {self.h}")
        if not (0.0 <= self.s <= 100.0):
            raise ValidationError(f"饱和度值超出范围 (0-100): {self.s}")
        if not (0.0 <= self.v <= 100.0):
            raise ValidationError(f"明度值超出范围 (0-100): {self.v}")
        if not (0.0 <= self.a <= 1.0):
            raise ValidationError(f"透明度值超出范围 (0.0-1.0): {self.a}")


# ================================
# Apple设计系统颜色定义
# ================================

class AppleSystemColors:
    """Apple系统颜色定义"""

    # 主色调
    BLUE = "#007AFF"
    GREEN = "#34C759"
    INDIGO = "#5856D6"
    ORANGE = "#FF9500"
    PINK = "#FF2D92"
    PURPLE = "#AF52DE"
    RED = "#FF3B30"
    TEAL = "#5AC8FA"
    YELLOW = "#FFCC00"

    # 灰色系统 - 浅色模式
    GRAY = "#8E8E93"
    GRAY_2 = "#AEAEB2"
    GRAY_3 = "#C7C7CC"
    GRAY_4 = "#D1D1D6"
    GRAY_5 = "#E5E5EA"
    GRAY_6 = "#F2F2F7"

    # 灰色系统 - 深色模式
    DARK_GRAY = "#8E8E93"
    DARK_GRAY_2 = "#636366"
    DARK_GRAY_3 = "#48484A"
    DARK_GRAY_4 = "#3A3A3C"
    DARK_GRAY_5 = "#2C2C2E"
    DARK_GRAY_6 = "#1C1C1E"

    # 标签颜色 - 浅色模式
    LABEL_PRIMARY = "#000000"
    LABEL_SECONDARY = "#3C3C43"
    LABEL_TERTIARY = "#3C3C4399"  # 60% opacity
    LABEL_QUATERNARY = "#3C3C432E"  # 18% opacity

    # 标签颜色 - 深色模式
    DARK_LABEL_PRIMARY = "#FFFFFF"
    DARK_LABEL_SECONDARY = "#EBEBF5"
    DARK_LABEL_TERTIARY = "#EBEBF599"  # 60% opacity
    DARK_LABEL_QUATERNARY = "#EBEBF52E"  # 18% opacity

    # 背景颜色 - 浅色模式
    SYSTEM_BACKGROUND = "#FFFFFF"
    SECONDARY_SYSTEM_BACKGROUND = "#F2F2F7"
    TERTIARY_SYSTEM_BACKGROUND = "#FFFFFF"

    # 背景颜色 - 深色模式
    DARK_SYSTEM_BACKGROUND = "#000000"
    DARK_SECONDARY_SYSTEM_BACKGROUND = "#1C1C1E"
    DARK_TERTIARY_SYSTEM_BACKGROUND = "#2C2C2E"

    # 分组背景 - 浅色模式
    SYSTEM_GROUPED_BACKGROUND = "#F2F2F7"
    SECONDARY_SYSTEM_GROUPED_BACKGROUND = "#FFFFFF"
    TERTIARY_SYSTEM_GROUPED_BACKGROUND = "#F2F2F7"

    # 分组背景 - 深色模式
    DARK_SYSTEM_GROUPED_BACKGROUND = "#000000"
    DARK_SECONDARY_SYSTEM_GROUPED_BACKGROUND = "#1C1C1E"
    DARK_TERTIARY_SYSTEM_GROUPED_BACKGROUND = "#2C2C2E"

    # 分隔符
    SEPARATOR = "#3C3C4349"  # 29% opacity
    OPAQUE_SEPARATOR = "#C6C6C8"
    DARK_SEPARATOR = "#38383A"
    DARK_OPAQUE_SEPARATOR = "#38383A"

    # 链接颜色
    LINK = "#007AFF"
    DARK_LINK = "#0984FF"

    # 填充颜色 - 浅色模式
    SYSTEM_FILL = "#78788033"  # 20% opacity
    SECONDARY_SYSTEM_FILL = "#78788029"  # 16% opacity
    TERTIARY_SYSTEM_FILL = "#7878801F"  # 12% opacity
    QUATERNARY_SYSTEM_FILL = "#78788014"  # 8% opacity

    # 填充颜色 - 深色模式
    DARK_SYSTEM_FILL = "#78788052"  # 32% opacity
    DARK_SECONDARY_SYSTEM_FILL = "#78788047"  # 28% opacity
    DARK_TERTIARY_SYSTEM_FILL = "#7878803D"  # 24% opacity
    DARK_QUATERNARY_SYSTEM_FILL = "#78788033"  # 20% opacity


class FitnessColors:
    """健身应用专用颜色"""

    # 主品牌色
    PRIMARY = "#007AFF"
    PRIMARY_DARK = "#0056CC"
    PRIMARY_LIGHT = "#4DA3FF"

    # 次要品牌色
    SECONDARY = "#5AC8FA"
    SECONDARY_DARK = "#32AEE7"
    SECONDARY_LIGHT = "#8DD6FC"

    # 功能色彩
    SUCCESS = "#34C759"
    WARNING = "#FF9500"
    ERROR = "#FF3B30"
    INFO = "#5856D6"

    # 健身数据颜色
    WEIGHT_COLOR = "#FF6B6B"
    BODY_FAT_COLOR = "#4ECDC4"
    MUSCLE_MASS_COLOR = "#45B7D1"
    BMI_COLOR = "#96CEB4"
    CALORIES_COLOR = "#FECA57"
    PROTEIN_COLOR = "#FF9500"
    CARBS_COLOR = "#A8E6CF"
    FAT_COLOR = "#FFD93D"

    # 运动类型颜色
    CARDIO_COLOR = "#FF6B6B"
    STRENGTH_COLOR = "#4ECDC4"
    FLEXIBILITY_COLOR = "#45B7D1"
    SPORTS_COLOR = "#96CEB4"

    # 心率区间颜色
    HR_ZONE_1 = "#A8E6CF"  # 恢复区 - 浅绿
    HR_ZONE_2 = "#7FDBFF"  # 有氧基础 - 浅蓝
    HR_ZONE_3 = "#39CCCC"  # 有氧区 - 青色
    HR_ZONE_4 = "#FF851B"  # 无氧阈值 - 橙色
    HR_ZONE_5 = "#FF4136"  # 无氧区 - 红色

    # 进度和状态颜色
    PROGRESS_EMPTY = "#E5E5EA"
    PROGRESS_QUARTER = "#FFD93D"
    PROGRESS_HALF = "#FF9500"
    PROGRESS_THREE_QUARTER = "#34C759"
    PROGRESS_FULL = "#007AFF"

    # 图表颜色组合
    CHART_COLORS = [
        "#007AFF", "#34C759", "#FF9500", "#FF3B30",
        "#5AC8FA", "#AF52DE", "#FFCC00", "#FF2D92"
    ]

    # 渐变色定义
    GRADIENTS = {
        "primary": ["#007AFF", "#5AC8FA"],
        "success": ["#34C759", "#A8E6CF"],
        "warning": ["#FF9500", "#FFD93D"],
        "error": ["#FF3B30", "#FF6B6B"],
        "sunset": ["#FF9500", "#FF3B30", "#FF2D92"],
        "ocean": ["#007AFF", "#5AC8FA", "#34C759"],
        "fitness": ["#4ECDC4", "#45B7D1", "#96CEB4"]
    }


# ================================
# 颜色转换和计算工具
# ================================

class ColorConverter:
    """颜色空间转换工具"""

    @staticmethod
    def hex_to_rgb(hex_color: str) -> RGB:
        """十六进制转RGB"""
        hex_color = hex_color.lstrip('#')

        if len(hex_color) == 3:
            # 短格式 #RGB 转 #RRGGBB
            hex_color = ''.join([c*2 for c in hex_color])
        elif len(hex_color) == 8:
            # 包含透明度 #RRGGBBAA
            alpha = int(hex_color[6:8], 16) / 255.0
            hex_color = hex_color[:6]
            r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
            return RGB(r, g, b, alpha)

        if len(hex_color) != 6:
            raise ValidationError(f"无效的十六进制颜色格式: {hex_color}")

        try:
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            return RGB(r, g, b)
        except ValueError as e:
            raise ValidationError(f"无法解析十六进制颜色: {hex_color}") from e

    @staticmethod
    def rgb_to_hex(rgb: RGB) -> str:
        """RGB转十六进制"""
        return rgb.to_hex()

    @staticmethod
    def rgb_to_hsl(rgb: RGB) -> HSL:
        """RGB转HSL"""
        r, g, b = rgb.normalized[:3]
        h, l, s = colorsys.rgb_to_hls(r, g, b)

        return HSL(
            h=h * 360.0,
            s=s * 100.0,
            l=l * 100.0,
            a=rgb.a
        )

    @staticmethod
    def hsl_to_rgb(hsl: HSL) -> RGB:
        """HSL转RGB"""
        h, l, s = hsl.normalized[:3]
        r, g, b = colorsys.hls_to_rgb(h, l, s)

        return RGB(
            r=int(r * 255),
            g=int(g * 255),
            b=int(b * 255),
            a=hsl.a
        )

    @staticmethod
    def rgb_to_hsv(rgb: RGB) -> HSV:
        """RGB转HSV"""
        r, g, b = rgb.normalized[:3]
        h, s, v = colorsys.rgb_to_hsv(r, g, b)

        return HSV(
            h=h * 360.0,
            s=s * 100.0,
            v=v * 100.0,
            a=rgb.a
        )

    @staticmethod
    def hsv_to_rgb(hsv: HSV) -> RGB:
        """HSV转RGB"""
        h, s, v = hsv.h / 360.0, hsv.s / 100.0, hsv.v / 100.0
        r, g, b = colorsys.hsv_to_rgb(h, s, v)

        return RGB(
            r=int(r * 255),
            g=int(g * 255),
            b=int(b * 255),
            a=hsv.a
        )

    @staticmethod
    def parse_color(color_str: str) -> RGB:
        """解析多种格式的颜色字符串"""
        color_str = color_str.strip()

        # 十六进制格式
        if color_str.startswith('#'):
            return ColorConverter.hex_to_rgb(color_str)

        # RGB格式
        rgb_match = re.match(r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+))?\s*\)', color_str)
        if rgb_match:
            r, g, b = int(rgb_match.group(1)), int(rgb_match.group(2)), int(rgb_match.group(3))
            a = float(rgb_match.group(4)) if rgb_match.group(4) else 1.0
            return RGB(r, g, b, a)

        # HSL格式
        hsl_match = re.match(r'hsla?\(\s*([\d.]+)\s*,\s*([\d.]+)%\s*,\s*([\d.]+)%\s*(?:,\s*([\d.]+))?\s*\)', color_str)
        if hsl_match:
            h = float(hsl_match.group(1))
            s = float(hsl_match.group(2))
            l = float(hsl_match.group(3))
            a = float(hsl_match.group(4)) if hsl_match.group(4) else 1.0
            hsl = HSL(h, s, l, a)
            return ColorConverter.hsl_to_rgb(hsl)

        # 命名颜色
        named_colors = {
            'red': '#FF0000',
            'green': '#008000',
            'blue': '#0000FF',
            'white': '#FFFFFF',
            'black': '#000000',
            'gray': '#808080',
            'transparent': '#00000000'
        }

        if color_str.lower() in named_colors:
            return ColorConverter.hex_to_rgb(named_colors[color_str.lower()])

        raise ValidationError(f"无法解析颜色格式: {color_str}")


class ColorMath:
    """颜色数学计算工具"""

    @staticmethod
    def luminance(rgb: RGB) -> float:
        """计算颜色的相对亮度 (0.0-1.0)"""
        r, g, b = rgb.normalized[:3]

        # 应用gamma校正
        def gamma_correct(c):
            if c <= 0.03928:
                return c / 12.92
            else:
                return ((c + 0.055) / 1.055) ** 2.4

        r_linear = gamma_correct(r)
        g_linear = gamma_correct(g)
        b_linear = gamma_correct(b)

        # 使用ITU-R BT.709标准权重
        return 0.2126 * r_linear + 0.7152 * g_linear + 0.0722 * b_linear

    @staticmethod
    def contrast_ratio(color1: RGB, color2: RGB) -> float:
        """计算两个颜色之间的对比度比例"""
        lum1 = ColorMath.luminance(color1)
        lum2 = ColorMath.luminance(color2)

        # 确保较亮的颜色在分子上
        if lum1 < lum2:
            lum1, lum2 = lum2, lum1

        return (lum1 + 0.05) / (lum2 + 0.05)

    @staticmethod
    def is_accessible_contrast(
        foreground: RGB,
        background: RGB,
        level: str = "AA",
        large_text: bool = False
    ) -> bool:
        """检查颜色组合是否符合WCAG可访问性标准"""
        contrast = ColorMath.contrast_ratio(foreground, background)

        if level == "AAA":
            threshold = 4.5 if large_text else 7.0
        else:  # AA
            threshold = 3.0 if large_text else 4.5

        return contrast >= threshold

    @staticmethod
    def mix_colors(color1: RGB, color2: RGB, ratio: float = 0.5) -> RGB:
        """混合两个颜色"""
        if not 0.0 <= ratio <= 1.0:
            raise ValidationError(f"混合比例必须在0.0-1.0之间: {ratio}")

        r = int(color1.r * (1 - ratio) + color2.r * ratio)
        g = int(color1.g * (1 - ratio) + color2.g * ratio)
        b = int(color1.b * (1 - ratio) + color2.b * ratio)
        a = color1.a * (1 - ratio) + color2.a * ratio

        return RGB(r, g, b, a)

    @staticmethod
    def lighten(color: RGB, amount: float) -> RGB:
        """提亮颜色"""
        if not 0.0 <= amount <= 1.0:
            raise ValidationError(f"提亮量必须在0.0-1.0之间: {amount}")

        white = RGB(255, 255, 255, color.a)
        return ColorMath.mix_colors(color, white, amount)

    @staticmethod
    def darken(color: RGB, amount: float) -> RGB:
        """加深颜色"""
        if not 0.0 <= amount <= 1.0:
            raise ValidationError(f"加深量必须在0.0-1.0之间: {amount}")

        black = RGB(0, 0, 0, color.a)
        return ColorMath.mix_colors(color, black, amount)

    @staticmethod
    def saturate(color: RGB, amount: float) -> RGB:
        """增加饱和度"""
        hsl = ColorConverter.rgb_to_hsl(color)
        new_saturation = min(100.0, hsl.s + amount * 100.0)
        new_hsl = HSL(hsl.h, new_saturation, hsl.l, hsl.a)
        return ColorConverter.hsl_to_rgb(new_hsl)

    @staticmethod
    def desaturate(color: RGB, amount: float) -> RGB:
        """降低饱和度"""
        hsl = ColorConverter.rgb_to_hsl(color)
        new_saturation = max(0.0, hsl.s - amount * 100.0)
        new_hsl = HSL(hsl.h, new_saturation, hsl.l, hsl.a)
        return ColorConverter.hsl_to_rgb(new_hsl)

    @staticmethod
    def adjust_hue(color: RGB, degrees: float) -> RGB:
        """调整色相"""
        hsl = ColorConverter.rgb_to_hsl(color)
        new_hue = (hsl.h + degrees) % 360.0
        new_hsl = HSL(new_hue, hsl.s, hsl.l, hsl.a)
        return ColorConverter.hsl_to_rgb(new_hsl)

    @staticmethod
    def complement(color: RGB) -> RGB:
        """获取补色"""
        return ColorMath.adjust_hue(color, 180.0)

    @staticmethod
    def triadic(color: RGB) -> Tuple[RGB, RGB]:
        """获取三色调和色"""
        color1 = ColorMath.adjust_hue(color, 120.0)
        color2 = ColorMath.adjust_hue(color, 240.0)
        return (color1, color2)

    @staticmethod
    def analogous(color: RGB, angle: float = 30.0) -> Tuple[RGB, RGB]:
        """获取相邻色"""
        color1 = ColorMath.adjust_hue(color, -angle)
        color2 = ColorMath.adjust_hue(color, angle)
        return (color1, color2)

    @staticmethod
    def split_complementary(color: RGB, angle: float = 30.0) -> Tuple[RGB, RGB]:
        """获取分裂补色"""
        complement = ColorMath.complement(color)
        color1 = ColorMath.adjust_hue(complement, -angle)
        color2 = ColorMath.adjust_hue(complement, angle)
        return (color1, color2)


# ================================
# 动态颜色生成器
# ================================

class ColorGenerator:
    """动态颜色生成器"""

    @staticmethod
    def generate_palette(
        base_color: RGB,
        count: int = 5,
        method: str = "monochromatic"
    ) -> List[RGB]:
        """生成调色板"""
        if count < 1:
            raise ValidationError("调色板颜色数量必须大于0")

        colors = []

        if method == "monochromatic":
            # 单色调色板 - 不同明度
            hsl = ColorConverter.rgb_to_hsl(base_color)
            for i in range(count):
                lightness = 20 + (80 / (count - 1)) * i if count > 1 else hsl.l
                new_hsl = HSL(hsl.h, hsl.s, lightness, hsl.a)
                colors.append(ColorConverter.hsl_to_rgb(new_hsl))

        elif method == "analogous":
            # 相邻色调色板
            angle_step = 60.0 / (count - 1) if count > 1 else 0
            start_angle = -30.0
            for i in range(count):
                hue_shift = start_angle + angle_step * i
                colors.append(ColorMath.adjust_hue(base_color, hue_shift))

        elif method == "complementary":
            # 补色调色板
            colors.append(base_color)
            complement = ColorMath.complement(base_color)
            colors.append(complement)

            # 填充中间色
            for i in range(2, count):
                ratio = i / (count - 1)
                mixed = ColorMath.mix_colors(base_color, complement, ratio)
                colors.append(mixed)

        elif method == "triadic":
            # 三色调和调色板
            colors.append(base_color)
            triadic_colors = ColorMath.triadic(base_color)
            colors.extend(triadic_colors[:count-1])

            # 如果需要更多颜色，生成变体
            while len(colors) < count:
                base = colors[len(colors) % 3]
                variant = ColorMath.lighten(base, 0.2)
                colors.append(variant)

        elif method == "split_complementary":
            # 分裂补色调色板
            colors.append(base_color)
            split_colors = ColorMath.split_complementary(base_color)
            colors.extend(split_colors[:count-1])

            # 填充额外颜色
            while len(colors) < count:
                base = colors[-1]
                variant = ColorMath.saturate(base, 0.1)
                colors.append(variant)

        elif method == "tetradic":
            # 四色调和调色板
            colors.append(base_color)
            colors.append(ColorMath.adjust_hue(base_color, 90.0))
            colors.append(ColorMath.complement(base_color))
            colors.append(ColorMath.adjust_hue(base_color, 270.0))

            # 截取到所需数量
            colors = colors[:count]

        else:
            raise ValidationError(f"不支持的调色板生成方法: {method}")

        return colors[:count]

    @staticmethod
    def generate_gradient(
        start_color: RGB,
        end_color: RGB,
        steps: int = 10
    ) -> List[RGB]:
        """生成渐变色"""
        if steps < 2:
            raise ValidationError("渐变步数必须至少为2")

        colors = []
        for i in range(steps):
            ratio = i / (steps - 1)
            mixed_color = ColorMath.mix_colors(start_color, end_color, ratio)
            colors.append(mixed_color)

        return colors

    @staticmethod
    def generate_random_color(
        hue_range: Optional[Tuple[float, float]] = None,
        saturation_range: Tuple[float, float] = (20.0, 100.0),
        lightness_range: Tuple[float, float] = (20.0, 80.0)
    ) -> RGB:
        """生成随机颜色"""
        if hue_range is None:
            hue = random.uniform(0.0, 360.0)
        else:
            hue = random.uniform(hue_range[0], hue_range[1])

        saturation = random.uniform(saturation_range[0], saturation_range[1])
        lightness = random.uniform(lightness_range[0], lightness_range[1])

        hsl = HSL(hue, saturation, lightness)
        return ColorConverter.hsl_to_rgb(hsl)

    @staticmethod
    def generate_chart_colors(count: int, distinct: bool = True) -> List[RGB]:
        """生成图表颜色"""
        if count <= 0:
            return []

        colors = []

        if distinct:
            # 生成视觉上区别明显的颜色
            golden_angle = 137.508  # 黄金角度，用于生成均匀分布的色相

            for i in range(count):
                hue = (i * golden_angle) % 360
                # 使用固定的饱和度和明度以确保一致性
                saturation = 70.0 + (i % 3) * 10.0  # 70%, 80%, 90%
                lightness = 45.0 + (i % 2) * 10.0   # 45%, 55%

                hsl = HSL(hue, saturation, lightness)
                colors.append(ColorConverter.hsl_to_rgb(hsl))
        else:
            # 使用预定义的图表颜色
            predefined = [
                ColorConverter.hex_to_rgb(color)
                for color in FitnessColors.CHART_COLORS
            ]

            # 循环使用预定义颜色
            for i in range(count):
                colors.append(predefined[i % len(predefined)])

        return colors


# ================================
# 渐变和动画支持
# ================================

@dataclass
class Gradient:
    """渐变定义"""
    colors: List[RGB]
    stops: Optional[List[float]] = None
    direction: str = "linear"  # linear, radial
    angle: float = 0.0  # 渐变角度（度）

    def __post_init__(self):
        if len(self.colors) < 2:
            raise ValidationError("渐变至少需要2个颜色")

        if self.stops is None:
            # 均匀分布色标
            count = len(self.colors)
            self.stops = [i / (count - 1) for i in range(count)]
        elif len(self.stops) != len(self.colors):
            raise ValidationError("色标数量必须与颜色数量匹配")

    def to_css(self) -> str:
        """转换为CSS渐变"""
        if self.direction == "linear":
            gradient_stops = []
            for color, stop in zip(self.colors, self.stops):
                gradient_stops.append(f"{color.to_hex()} {stop*100:.1f}%")
            stops_str = ", ".join(gradient_stops)
            return f"linear-gradient({self.angle}deg, {stops_str})"

        elif self.direction == "radial":
            gradient_stops = []
            for color, stop in zip(self.colors, self.stops):
                gradient_stops.append(f"{color.to_hex()} {stop*100:.1f}%")
            stops_str = ", ".join(gradient_stops)
            return f"radial-gradient(circle, {stops_str})"

        else:
            raise ValidationError(f"不支持的渐变类型: {self.direction}")

    def sample_at(self, position: float) -> RGB:
        """在指定位置采样渐变颜色"""
        if not 0.0 <= position <= 1.0:
            raise ValidationError(f"采样位置必须在0.0-1.0之间: {position}")

        # 找到相邻的色标
        for i in range(len(self.stops) - 1):
            if self.stops[i] <= position <= self.stops[i + 1]:
                # 计算在这两个色标间的相对位置
                local_ratio = (position - self.stops[i]) / (self.stops[i + 1] - self.stops[i])
                return ColorMath.mix_colors(self.colors[i], self.colors[i + 1], local_ratio)

        # 边界情况
        if position <= self.stops[0]:
            return self.colors[0]
        else:
            return self.colors[-1]


class ColorAnimator:
    """颜色动画工具"""

    @staticmethod
    def interpolate_colors(
        start_color: RGB,
        end_color: RGB,
        progress: float,
        easing: str = "linear"
    ) -> RGB:
        """在两个颜色之间插值"""
        if not 0.0 <= progress <= 1.0:
            progress = max(0.0, min(1.0, progress))

        # 应用缓动函数
        eased_progress = ColorAnimator._apply_easing(progress, easing)

        return ColorMath.mix_colors(start_color, end_color, eased_progress)

    @staticmethod
    def _apply_easing(progress: float, easing: str) -> float:
        """应用缓动函数"""
        if easing == "linear":
            return progress
        elif easing == "ease_in":
            return progress * progress
        elif easing == "ease_out":
            return 1 - (1 - progress) * (1 - progress)
        elif easing == "ease_in_out":
            if progress < 0.5:
                return 2 * progress * progress
            else:
                return 1 - 2 * (1 - progress) * (1 - progress)
        elif easing == "bounce":
            if progress < 1/2.75:
                return 7.5625 * progress * progress
            elif progress < 2/2.75:
                progress -= 1.5/2.75
                return 7.5625 * progress * progress + 0.75
            elif progress < 2.5/2.75:
                progress -= 2.25/2.75
                return 7.5625 * progress * progress + 0.9375
            else:
                progress -= 2.625/2.75
                return 7.5625 * progress * progress + 0.984375
        else:
            return progress

    @staticmethod
    def create_color_sequence(
        colors: List[RGB],
        duration_per_color: float = 1.0,
        loop: bool = True
    ) -> Callable[[float], RGB]:
        """创建颜色序列动画函数"""
        total_duration = len(colors) * duration_per_color

        def animate(time: float) -> RGB:
            if loop:
                time = time % total_duration
            else:
                time = max(0.0, min(total_duration, time))

            # 确定当前应该在哪个颜色段
            segment_index = int(time // duration_per_color)
            segment_progress = (time % duration_per_color) / duration_per_color

            if segment_index >= len(colors) - 1:
                return colors[-1]

            start_color = colors[segment_index]
            end_color = colors[segment_index + 1]

            return ColorAnimator.interpolate_colors(
                start_color, end_color, segment_progress, "ease_in_out"
            )

        return animate


# ================================
# 颜色主题管理器
# ================================

class ColorTheme:
    """颜色主题"""

    def __init__(self, name: str, is_dark: bool = False):
        self.name = name
        self.is_dark = is_dark
        self.colors: Dict[str, RGB] = {}
        self.gradients: Dict[str, Gradient] = {}
        self._setup_base_colors()

    def _setup_base_colors(self):
        """设置基础颜色"""
        if self.is_dark:
            # 深色主题
            self.colors.update({
                "primary": ColorConverter.hex_to_rgb(AppleSystemColors.BLUE),
                "background": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_SYSTEM_BACKGROUND),
                "surface": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_SECONDARY_SYSTEM_BACKGROUND),
                "surface_variant": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_TERTIARY_SYSTEM_BACKGROUND),
                "on_primary": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_LABEL_PRIMARY),
                "on_background": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_LABEL_PRIMARY),
                "on_surface": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_LABEL_PRIMARY),
                "secondary_text": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_LABEL_SECONDARY),
                "tertiary_text": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_LABEL_TERTIARY),
                "separator": ColorConverter.hex_to_rgb(AppleSystemColors.DARK_SEPARATOR),
            })
        else:
            # 浅色主题
            self.colors.update({
                "primary": ColorConverter.hex_to_rgb(AppleSystemColors.BLUE),
                "background": ColorConverter.hex_to_rgb(AppleSystemColors.SYSTEM_BACKGROUND),
                "surface": ColorConverter.hex_to_rgb(AppleSystemColors.SECONDARY_SYSTEM_BACKGROUND),
                "surface_variant": ColorConverter.hex_to_rgb(AppleSystemColors.TERTIARY_SYSTEM_BACKGROUND),
                "on_primary": ColorConverter.hex_to_rgb(AppleSystemColors.SYSTEM_BACKGROUND),
                "on_background": ColorConverter.hex_to_rgb(AppleSystemColors.LABEL_PRIMARY),
                "on_surface": ColorConverter.hex_to_rgb(AppleSystemColors.LABEL_PRIMARY),
                "secondary_text": ColorConverter.hex_to_rgb(AppleSystemColors.LABEL_SECONDARY),
                "tertiary_text": ColorConverter.hex_to_rgb(AppleSystemColors.LABEL_TERTIARY),
                "separator": ColorConverter.hex_to_rgb(AppleSystemColors.SEPARATOR),
            })

        # 添加通用功能色
        self.colors.update({
            "success": ColorConverter.hex_to_rgb(FitnessColors.SUCCESS),
            "warning": ColorConverter.hex_to_rgb(FitnessColors.WARNING),
            "error": ColorConverter.hex_to_rgb(FitnessColors.ERROR),
            "info": ColorConverter.hex_to_rgb(FitnessColors.INFO),
        })

        # 添加健身数据颜色
        self.colors.update({
            "weight": ColorConverter.hex_to_rgb(FitnessColors.WEIGHT_COLOR),
            "body_fat": ColorConverter.hex_to_rgb(FitnessColors.BODY_FAT_COLOR),
            "muscle_mass": ColorConverter.hex_to_rgb(FitnessColors.MUSCLE_MASS_COLOR),
            "calories": ColorConverter.hex_to_rgb(FitnessColors.CALORIES_COLOR),
            "protein": ColorConverter.hex_to_rgb(FitnessColors.PROTEIN_COLOR),
            "carbs": ColorConverter.hex_to_rgb(FitnessColors.CARBS_COLOR),
            "fat": ColorConverter.hex_to_rgb(FitnessColors.FAT_COLOR),
        })

    def get_color(self, key: str) -> RGB:
        """获取主题颜色"""
        if key not in self.colors:
            raise ValidationError(f"主题中不存在颜色: {key}")
        return self.colors[key]

    def set_color(self, key: str, color: Union[RGB, str]):
        """设置主题颜色"""
        if isinstance(color, str):
            color = ColorConverter.parse_color(color)
        self.colors[key] = color

    def get_gradient(self, key: str) -> Gradient:
        """获取主题渐变"""
        if key not in self.gradients:
            raise ValidationError(f"主题中不存在渐变: {key}")
        return self.gradients[key]

    def set_gradient(self, key: str, gradient: Gradient):
        """设置主题渐变"""
        self.gradients[key] = gradient

    def generate_variants(self, base_key: str) -> Dict[str, RGB]:
        """为基础颜色生成变体"""
        if base_key not in self.colors:
            raise ValidationError(f"基础颜色不存在: {base_key}")

        base_color = self.colors[base_key]
        variants = {}

        variants[f"{base_key}_light"] = ColorMath.lighten(base_color, 0.2)
        variants[f"{base_key}_dark"] = ColorMath.darken(base_color, 0.2)
        variants[f"{base_key}_muted"] = ColorMath.desaturate(base_color, 0.3)
        variants[f"{base_key}_vibrant"] = ColorMath.saturate(base_color, 0.3)

        # 添加到主题中
        self.colors.update(variants)

        return variants

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "name": self.name,
            "is_dark": self.is_dark,
            "colors": {key: color.to_hex() for key, color in self.colors.items()},
            "gradients": {key: {
                "colors": [c.to_hex() for c in gradient.colors],
                "stops": gradient.stops,
                "direction": gradient.direction,
                "angle": gradient.angle
            } for key, gradient in self.gradients.items()}
        }


class ThemeManager:
    """主题管理器"""

    def __init__(self):
        self.themes: Dict[str, ColorTheme] = {}
        self.current_theme: Optional[ColorTheme] = None
        self._setup_default_themes()

    def _setup_default_themes(self):
        """设置默认主题"""
        # 浅色主题
        light_theme = ColorTheme("light", is_dark=False)
        self.add_theme(light_theme)

        # 深色主题
        dark_theme = ColorTheme("dark", is_dark=True)
        self.add_theme(dark_theme)

        # 设置默认主题
        self.current_theme = light_theme

    def add_theme(self, theme: ColorTheme):
        """添加主题"""
        self.themes[theme.name] = theme

    def get_theme(self, name: str) -> ColorTheme:
        """获取主题"""
        if name not in self.themes:
            raise ValidationError(f"主题不存在: {name}")
        return self.themes[name]

    def set_current_theme(self, name: str):
        """设置当前主题"""
        self.current_theme = self.get_theme(name)

    def get_current_color(self, key: str) -> RGB:
        """获取当前主题的颜色"""
        if self.current_theme is None:
            raise ValidationError("未设置当前主题")
        return self.current_theme.get_color(key)

    def list_themes(self) -> List[str]:
        """列出所有主题名称"""
        return list(self.themes.keys())


# ================================
# 颜色测试和调试工具
# ================================

class ColorTester:
    """颜色测试工具"""

    @staticmethod
    def test_color_conversion(hex_color: str) -> Dict[str, str]:
        """测试颜色转换"""
        try:
            rgb = ColorConverter.hex_to_rgb(hex_color)
            hsl = ColorConverter.rgb_to_hsl(rgb)
            hsv = ColorConverter.rgb_to_hsv(rgb)

            return {
                "original_hex": hex_color,
                "rgb": f"rgb({rgb.r}, {rgb.g}, {rgb.b})",
                "hsl": f"hsl({hsl.h:.1f}, {hsl.s:.1f}%, {hsl.l:.1f}%)",
                "hsv": f"hsv({hsv.h:.1f}, {hsv.s:.1f}%, {hsv.v:.1f}%)",
                "back_to_hex": rgb.to_hex(),
                "luminance": f"{ColorMath.luminance(rgb):.3f}",
            }
        except Exception as e:
            return {"error": str(e)}

    @staticmethod
    def test_contrast_combinations(colors: List[str]) -> List[Dict[str, Any]]:
        """测试颜色对比度组合"""
        results = []

        for i, fg_hex in enumerate(colors):
            for j, bg_hex in enumerate(colors):
                if i != j:
                    try:
                        fg_rgb = ColorConverter.hex_to_rgb(fg_hex)
                        bg_rgb = ColorConverter.hex_to_rgb(bg_hex)

                        contrast = ColorMath.contrast_ratio(fg_rgb, bg_rgb)

                        results.append({
                            "foreground": fg_hex,
                            "background": bg_hex,
                            "contrast_ratio": round(contrast, 2),
                            "wcag_aa": ColorMath.is_accessible_contrast(fg_rgb, bg_rgb, "AA"),
                            "wcag_aaa": ColorMath.is_accessible_contrast(fg_rgb, bg_rgb, "AAA"),
                            "wcag_aa_large": ColorMath.is_accessible_contrast(fg_rgb, bg_rgb, "AA", True),
                        })
                    except Exception as e:
                        results.append({
                            "foreground": fg_hex,
                            "background": bg_hex,
                            "error": str(e)
                        })

        return sorted(results, key=lambda x: x.get("contrast_ratio", 0), reverse=True)

    @staticmethod
    def generate_accessibility_report(theme: ColorTheme) -> Dict[str, Any]:
        """生成可访问性报告"""
        report = {
            "theme_name": theme.name,
            "is_dark": theme.is_dark,
            "total_colors": len(theme.colors),
            "contrast_issues": [],
            "recommendations": []
        }

        # 检查常见的文本/背景组合
        text_bg_combinations = [
            ("on_background", "background"),
            ("on_surface", "surface"),
            ("secondary_text", "background"),
            ("tertiary_text", "background"),
        ]

        for fg_key, bg_key in text_bg_combinations:
            if fg_key in theme.colors and bg_key in theme.colors:
                fg_color = theme.colors[fg_key]
                bg_color = theme.colors[bg_key]

                contrast = ColorMath.contrast_ratio(fg_color, bg_color)
                aa_pass = ColorMath.is_accessible_contrast(fg_color, bg_color, "AA")
                aaa_pass = ColorMath.is_accessible_contrast(fg_color, bg_color, "AAA")

                if not aa_pass:
                    report["contrast_issues"].append({
                        "combination": f"{fg_key} on {bg_key}",
                        "contrast_ratio": round(contrast, 2),
                        "required_aa": 4.5,
                        "status": "FAIL"
                    })

                    # 生成修复建议
                    if ColorMath.luminance(fg_color) > ColorMath.luminance(bg_color):
                        suggestion = f"建议加深 {fg_key} 或提亮 {bg_key}"
                    else:
                        suggestion = f"建议提亮 {fg_key} 或加深 {bg_key}"

                    report["recommendations"].append(suggestion)

        report["accessibility_score"] = max(0, 100 - len(report["contrast_issues"]) * 20)

        return report


# ================================
# 全局实例和便捷函数
# ================================

# 创建全局主题管理器
theme_manager = ThemeManager()

def get_current_color(key: str) -> RGB:
    """获取当前主题颜色的便捷函数"""
    return theme_manager.get_current_color(key)

def set_theme(theme_name: str):
    """设置主题的便捷函数"""
    theme_manager.set_current_theme(theme_name)

def parse_color(color_str: str) -> RGB:
    """解析颜色字符串的便捷函数"""
    return ColorConverter.parse_color(color_str)

def mix_colors(color1: Union[str, RGB], color2: Union[str, RGB], ratio: float = 0.5) -> RGB:
    """混合颜色的便捷函数"""
    if isinstance(color1, str):
        color1 = ColorConverter.parse_color(color1)
    if isinstance(color2, str):
        color2 = ColorConverter.parse_color(color2)

    return ColorMath.mix_colors(color1, color2, ratio)


# ================================
# 导出所有颜色类和函数
# ================================

__all__ = [
    # 数据结构
    "RGB", "HSL", "HSV", "ColorSpace", "ColorFormat", "Gradient",

    # 颜色定义
    "AppleSystemColors", "FitnessColors",

    # 核心工具类
    "ColorConverter", "ColorMath", "ColorGenerator", "ColorAnimator",

    # 主题管理
    "ColorTheme", "ThemeManager", "theme_manager",

    # 测试工具
    "ColorTester",

    # 便捷函数
    "get_current_color", "set_theme", "parse_color", "mix_colors",
]


if __name__ == "__main__":
    # 颜色系统测试
    print("=== AI智能减脂监控系统 - 颜色系统测试 ===")

    # 测试颜色转换
    test_color = "#007AFF"
    conversion_result = ColorTester.test_color_conversion(test_color)
    print("颜色转换测试:")
    for key, value in conversion_result.items():
        print(f"  {key}: {value}")
    print()

    # 测试调色板生成
    base_rgb = ColorConverter.hex_to_rgb(FitnessColors.PRIMARY)
    palette = ColorGenerator.generate_palette(base_rgb, 5, "analogous")
    print("调色板生成测试:")
    for i, color in enumerate(palette):
        print(f"  颜色 {i+1}: {color.to_hex()}")
    print()

    # 测试对比度计算
    white = ColorConverter.hex_to_rgb("#FFFFFF")
    blue = ColorConverter.hex_to_rgb("#007AFF")
    contrast = ColorMath.contrast_ratio(white, blue)
    accessible = ColorMath.is_accessible_contrast(white, blue, "AA")
    print(f"对比度测试: 白色 vs 蓝色")
    print(f"  对比度比例: {contrast:.2f}")
    print(f"  WCAG AA标准: {'通过' if accessible else '不通过'}")
    print()

    # 测试主题系统
    current_theme = theme_manager.current_theme
    print(f"当前主题: {current_theme.name}")
    print(f"主题颜色数量: {len(current_theme.colors)}")

    # 测试可访问性报告
    accessibility_report = ColorTester.generate_accessibility_report(current_theme)
    print(f"可访问性评分: {accessibility_report['accessibility_score']}/100")

    print("\n颜色系统测试完成！")