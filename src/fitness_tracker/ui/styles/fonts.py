"""
AI智能减脂监控系统 - 字体系统管理
文件位置: src/fitness_tracker/ui/styles/fonts.py

功能特性:
- 苹果设计系统字体完整实现
- 跨平台字体兼容性处理
- 动态字体加载和缓存
- 响应式字体缩放系统
- 字体权重和样式管理
- 自定义字体资源加载
- 字体渲染性能优化
- 文本排版和间距计算
- 多语言字体支持
- 字体回退机制
- 无障碍字体支持
- 字体质量检测和监控
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union, Any
from enum import Enum, IntEnum
from dataclasses import dataclass, field
import json
import logging
from functools import lru_cache
import threading
import weakref

# Qt字体相关导入
try:
    from PyQt6.QtGui import (
        QFont, QFontDatabase, QFontInfo, QFontMetrics, QFontMetricsF,
        QTextCharFormat, QPalette, QPixelFormat
    )
    from PyQt6.QtCore import QSettings, QStandardPaths, QTimer, QObject, pyqtSignal
    from PyQt6.QtWidgets import QApplication
except ImportError as e:
    print(f"Warning: PyQt6 not available: {e}")
    # 提供模拟类用于测试
    class QFont: pass
    class QFontDatabase: pass

# 导入核心模块
try:
    from ...core.config import settings
    from ...core.constants import ThemeConstants
    from ...core.exceptions import UIError, FileOperationError
    from ...core.utils import FileUtils, CacheUtils
except ImportError:
    print("Warning: Core modules not available, using fallback")


# ================================
# 字体系统枚举和常量
# ================================

class FontWeight(IntEnum):
    """字体权重枚举（对应CSS font-weight）"""
    THIN = 100          # Ultra Light
    EXTRA_LIGHT = 200   # Extra Light
    LIGHT = 300         # Light
    NORMAL = 400        # Regular/Normal
    MEDIUM = 500        # Medium
    SEMI_BOLD = 600     # Semi Bold
    BOLD = 700          # Bold
    EXTRA_BOLD = 800    # Extra Bold
    BLACK = 900         # Black/Heavy


class FontStyle(Enum):
    """字体样式枚举"""
    NORMAL = "normal"
    ITALIC = "italic"
    OBLIQUE = "oblique"


class FontStretch(Enum):
    """字体拉伸枚举"""
    ULTRA_CONDENSED = "ultra-condensed"
    EXTRA_CONDENSED = "extra-condensed"
    CONDENSED = "condensed"
    SEMI_CONDENSED = "semi-condensed"
    NORMAL = "normal"
    SEMI_EXPANDED = "semi-expanded"
    EXPANDED = "expanded"
    EXTRA_EXPANDED = "extra-expanded"
    ULTRA_EXPANDED = "ultra-expanded"


class TextRole(Enum):
    """文本角色枚举（基于Apple设计规范）"""
    LARGE_TITLE = "large_title"      # 34pt
    TITLE_1 = "title_1"             # 28pt
    TITLE_2 = "title_2"             # 22pt
    TITLE_3 = "title_3"             # 20pt
    HEADLINE = "headline"            # 17pt bold
    BODY = "body"                    # 17pt
    CALLOUT = "callout"             # 16pt
    SUBHEADLINE = "subheadline"     # 15pt
    FOOTNOTE = "footnote"           # 13pt
    CAPTION_1 = "caption_1"        # 12pt
    CAPTION_2 = "caption_2"        # 11pt


class ScaleFactor(Enum):
    """字体缩放系数"""
    EXTRA_SMALL = 0.8
    SMALL = 0.9
    NORMAL = 1.0
    LARGE = 1.1
    EXTRA_LARGE = 1.2
    ACCESSIBILITY = 1.5  # 无障碍大字体


# ================================
# 字体配置数据类
# ================================

@dataclass
class FontMetrics:
    """字体度量信息"""
    family: str
    size: float
    weight: FontWeight
    style: FontStyle
    line_height: float
    letter_spacing: float
    ascent: float = 0.0
    descent: float = 0.0
    cap_height: float = 0.0
    x_height: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            'family': self.family,
            'size': self.size,
            'weight': self.weight.value,
            'style': self.style.value,
            'line_height': self.line_height,
            'letter_spacing': self.letter_spacing,
            'ascent': self.ascent,
            'descent': self.descent,
            'cap_height': self.cap_height,
            'x_height': self.x_height
        }


@dataclass
class FontFamily:
    """字体族配置"""
    name: str
    display_name: str
    weights: List[FontWeight] = field(default_factory=list)
    styles: List[FontStyle] = field(default_factory=list)
    fallbacks: List[str] = field(default_factory=list)
    is_system_font: bool = True
    font_files: Dict[str, str] = field(default_factory=dict)
    license_info: Optional[str] = None
    supported_languages: List[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.weights:
            self.weights = [FontWeight.NORMAL]
        if not self.styles:
            self.styles = [FontStyle.NORMAL]


@dataclass
class TypographyScale:
    """排版比例系统"""
    base_size: float = 17.0  # Apple系统基准字体大小
    scale_ratio: float = 1.25  # 大调和比例

    def get_size(self, level: int) -> float:
        """获取指定层级的字体大小"""
        return self.base_size * (self.scale_ratio ** level)

    def get_sizes(self) -> Dict[TextRole, float]:
        """获取所有文本角色的字体大小"""
        return {
            TextRole.LARGE_TITLE: 34.0,
            TextRole.TITLE_1: 28.0,
            TextRole.TITLE_2: 22.0,
            TextRole.TITLE_3: 20.0,
            TextRole.HEADLINE: 17.0,
            TextRole.BODY: 17.0,
            TextRole.CALLOUT: 16.0,
            TextRole.SUBHEADLINE: 15.0,
            TextRole.FOOTNOTE: 13.0,
            TextRole.CAPTION_1: 12.0,
            TextRole.CAPTION_2: 11.0,
        }


# ================================
# 字体管理器核心类
# ================================

class FontManager(QObject):
    """字体管理器 - 负责字体的加载、缓存和管理"""

    # Qt信号
    font_loaded = pyqtSignal(str)  # 字体加载完成
    font_load_failed = pyqtSignal(str, str)  # 字体加载失败
    fonts_changed = pyqtSignal()  # 字体配置改变

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        """单例模式实现"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'):
            return

        super().__init__()
        self._initialized = True
        self.logger = logging.getLogger(__name__)

        # 字体数据库
        self.font_db = QFontDatabase()

        # 字体缓存
        self._font_cache: Dict[str, QFont] = {}
        self._metrics_cache: Dict[str, QFontMetrics] = {}
        self._family_cache: Dict[str, FontFamily] = {}

        # 配置
        self._scale_factor = ScaleFactor.NORMAL.value
        self._typography_scale = TypographyScale()

        # 字体查找弱引用，避免内存泄漏
        self._font_refs: weakref.WeakSet = weakref.WeakSet()

        # 初始化字体系统
        self._initialize_font_system()

    def _initialize_font_system(self):
        """初始化字体系统"""
        try:
            self.logger.info("正在初始化字体系统...")

            # 加载系统字体
            self._load_system_fonts()

            # 加载自定义字体
            self._load_custom_fonts()

            # 设置默认字体族
            self._setup_default_families()

            # 验证字体可用性
            self._validate_fonts()

            self.logger.info("字体系统初始化完成")

        except Exception as e:
            self.logger.error(f"字体系统初始化失败: {e}")
            raise UIError(f"Font system initialization failed: {e}")

    def _load_system_fonts(self):
        """加载系统字体"""
        system_families = {
            # Apple系统字体
            "SF Pro Display": FontFamily(
                name="SF Pro Display",
                display_name="SF Pro Display",
                weights=[FontWeight.LIGHT, FontWeight.NORMAL, FontWeight.MEDIUM,
                        FontWeight.SEMI_BOLD, FontWeight.BOLD, FontWeight.BLACK],
                styles=[FontStyle.NORMAL, FontStyle.ITALIC],
                fallbacks=["Segoe UI", "Roboto", "Arial", "sans-serif"],
                supported_languages=["en", "zh", "ja", "ko", "ar", "he"]
            ),

            "SF Pro Text": FontFamily(
                name="SF Pro Text",
                display_name="SF Pro Text",
                weights=[FontWeight.LIGHT, FontWeight.NORMAL, FontWeight.MEDIUM,
                        FontWeight.SEMI_BOLD, FontWeight.BOLD],
                styles=[FontStyle.NORMAL, FontStyle.ITALIC],
                fallbacks=["Segoe UI", "Roboto", "Arial", "sans-serif"]
            ),

            "SF Mono": FontFamily(
                name="SF Mono",
                display_name="SF Mono",
                weights=[FontWeight.LIGHT, FontWeight.NORMAL, FontWeight.MEDIUM,
                        FontWeight.SEMI_BOLD, FontWeight.BOLD],
                styles=[FontStyle.NORMAL, FontStyle.ITALIC],
                fallbacks=["Consolas", "Monaco", "Courier New", "monospace"]
            ),

            # Windows系统字体
            "Segoe UI": FontFamily(
                name="Segoe UI",
                display_name="Segoe UI",
                weights=[FontWeight.LIGHT, FontWeight.NORMAL, FontWeight.SEMI_BOLD, FontWeight.BOLD],
                styles=[FontStyle.NORMAL, FontStyle.ITALIC],
                fallbacks=["Roboto", "Arial", "sans-serif"]
            ),

            # 通用字体
            "Roboto": FontFamily(
                name="Roboto",
                display_name="Roboto",
                weights=[FontWeight.THIN, FontWeight.LIGHT, FontWeight.NORMAL,
                        FontWeight.MEDIUM, FontWeight.BOLD, FontWeight.BLACK],
                styles=[FontStyle.NORMAL, FontStyle.ITALIC],
                fallbacks=["Arial", "Helvetica", "sans-serif"]
            ),

            # 中文字体
            "PingFang SC": FontFamily(
                name="PingFang SC",
                display_name="苹方-简",
                weights=[FontWeight.THIN, FontWeight.LIGHT, FontWeight.NORMAL,
                        FontWeight.MEDIUM, FontWeight.SEMI_BOLD],
                fallbacks=["Microsoft YaHei", "SimHei", "sans-serif"],
                supported_languages=["zh"]
            ),

            "Microsoft YaHei": FontFamily(
                name="Microsoft YaHei",
                display_name="微软雅黑",
                weights=[FontWeight.NORMAL, FontWeight.BOLD],
                fallbacks=["SimHei", "sans-serif"],
                supported_languages=["zh"]
            )
        }

        # 检查系统中实际可用的字体
        available_families = self.font_db.families()

        for family_name, font_family in system_families.items():
            if family_name in available_families:
                self._family_cache[family_name] = font_family
                self.logger.debug(f"系统字体可用: {family_name}")
            else:
                # 检查回退字体
                for fallback in font_family.fallbacks:
                    if fallback in available_families:
                        # 使用回退字体创建映射
                        fallback_family = FontFamily(
                            name=fallback,
                            display_name=fallback,
                            weights=font_family.weights,
                            styles=font_family.styles,
                            fallbacks=font_family.fallbacks[1:],
                            supported_languages=font_family.supported_languages
                        )
                        self._family_cache[family_name] = fallback_family
                        self.logger.info(f"使用回退字体: {family_name} -> {fallback}")
                        break
                else:
                    self.logger.warning(f"字体族不可用: {family_name}")

    def _load_custom_fonts(self):
        """加载自定义字体文件"""
        try:
            # 字体资源目录
            font_dirs = [
                Path("resources/fonts"),
                Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.FontsLocation)),
                settings.data_dir / "fonts" if hasattr(settings, 'data_dir') else Path("fonts")
            ]

            loaded_fonts = []

            for font_dir in font_dirs:
                if not font_dir.exists():
                    continue

                # 支持的字体格式
                font_extensions = ['.ttf', '.otf', '.woff', '.woff2', '.eot']

                for font_file in font_dir.rglob('*'):
                    if font_file.suffix.lower() in font_extensions:
                        try:
                            # 加载字体文件
                            font_id = self.font_db.addApplicationFont(str(font_file))

                            if font_id != -1:
                                families = self.font_db.applicationFontFamilies(font_id)
                                for family in families:
                                    # 创建自定义字体族
                                    custom_family = FontFamily(
                                        name=family,
                                        display_name=family,
                                        is_system_font=False,
                                        font_files={family: str(font_file)}
                                    )

                                    # 检测可用的权重和样式
                                    custom_family.weights = self._detect_font_weights(family)
                                    custom_family.styles = self._detect_font_styles(family)

                                    self._family_cache[family] = custom_family
                                    loaded_fonts.append(family)

                                    self.font_loaded.emit(family)

                                self.logger.info(f"成功加载自定义字体: {font_file.name} -> {families}")
                            else:
                                self.logger.warning(f"无法加载字体文件: {font_file}")

                        except Exception as e:
                            self.logger.error(f"加载字体文件失败 {font_file}: {e}")
                            self.font_load_failed.emit(str(font_file), str(e))

            if loaded_fonts:
                self.logger.info(f"共加载 {len(loaded_fonts)} 个自定义字体")

        except Exception as e:
            self.logger.error(f"自定义字体加载过程失败: {e}")

    def _detect_font_weights(self, family: str) -> List[FontWeight]:
        """检测字体族支持的权重"""
        weights = []
        styles = self.font_db.styles(family)

        for style in styles:
            # 根据样式名推断权重
            style_lower = style.lower()

            if any(w in style_lower for w in ['thin', 'hairline', 'ultralight']):
                weights.append(FontWeight.THIN)
            elif any(w in style_lower for w in ['extralight', 'ultralight']):
                weights.append(FontWeight.EXTRA_LIGHT)
            elif 'light' in style_lower:
                weights.append(FontWeight.LIGHT)
            elif any(w in style_lower for w in ['medium']):
                weights.append(FontWeight.MEDIUM)
            elif any(w in style_lower for w in ['semibold', 'demibold']):
                weights.append(FontWeight.SEMI_BOLD)
            elif 'bold' in style_lower:
                weights.append(FontWeight.BOLD)
            elif any(w in style_lower for w in ['extrabold', 'ultrabold']):
                weights.append(FontWeight.EXTRA_BOLD)
            elif any(w in style_lower for w in ['black', 'heavy']):
                weights.append(FontWeight.BLACK)
            else:
                weights.append(FontWeight.NORMAL)

        # 去重并排序
        weights = sorted(list(set(weights)), key=lambda x: x.value)
        return weights if weights else [FontWeight.NORMAL]

    def _detect_font_styles(self, family: str) -> List[FontStyle]:
        """检测字体族支持的样式"""
        styles = []
        font_styles = self.font_db.styles(family)

        for style in font_styles:
            style_lower = style.lower()

            if 'italic' in style_lower:
                styles.append(FontStyle.ITALIC)
            elif 'oblique' in style_lower:
                styles.append(FontStyle.OBLIQUE)
            else:
                styles.append(FontStyle.NORMAL)

        # 去重
        styles = list(set(styles))
        return styles if styles else [FontStyle.NORMAL]

    def _setup_default_families(self):
        """设置默认字体族"""
        # 检测系统平台并设置默认字体
        platform_defaults = self._get_platform_defaults()

        for role, family_name in platform_defaults.items():
            if family_name not in self._family_cache:
                # 如果首选字体不可用，使用回退方案
                for fallback in self._get_fallback_chain(family_name):
                    if fallback in self._family_cache:
                        self.logger.info(f"{role} 使用回退字体: {fallback}")
                        break

    def _get_platform_defaults(self) -> Dict[str, str]:
        """获取平台默认字体"""
        import platform
        system = platform.system().lower()

        if system == "darwin":  # macOS
            return {
                "ui": "SF Pro Display",
                "text": "SF Pro Text",
                "mono": "SF Mono",
                "chinese": "PingFang SC"
            }
        elif system == "windows":
            return {
                "ui": "Segoe UI",
                "text": "Segoe UI",
                "mono": "Consolas",
                "chinese": "Microsoft YaHei"
            }
        else:  # Linux等
            return {
                "ui": "Roboto",
                "text": "Roboto",
                "mono": "DejaVu Sans Mono",
                "chinese": "Noto Sans CJK SC"
            }

    def _get_fallback_chain(self, family_name: str) -> List[str]:
        """获取字体回退链"""
        fallback_chains = {
            "SF Pro Display": ["Segoe UI", "Roboto", "Arial", "sans-serif"],
            "SF Pro Text": ["Segoe UI", "Roboto", "Arial", "sans-serif"],
            "SF Mono": ["Consolas", "Monaco", "Courier New", "monospace"],
            "Segoe UI": ["Roboto", "Arial", "Helvetica", "sans-serif"],
            "PingFang SC": ["Microsoft YaHei", "SimHei", "sans-serif"],
        }

        return fallback_chains.get(family_name, ["Arial", "sans-serif"])

    def _validate_fonts(self):
        """验证字体可用性"""
        required_roles = ["ui", "text", "mono"]
        missing_roles = []

        for role in required_roles:
            if not self.get_default_font_family(role):
                missing_roles.append(role)

        if missing_roles:
            self.logger.warning(f"缺少必要的字体角色: {missing_roles}")

    # ================================
    # 公共API方法
    # ================================

    def get_font(
        self,
        family: Optional[str] = None,
        size: Optional[float] = None,
        weight: FontWeight = FontWeight.NORMAL,
        style: FontStyle = FontStyle.NORMAL,
        role: Optional[TextRole] = None,
        scale_factor: Optional[float] = None
    ) -> QFont:
        """
        获取配置好的QFont对象

        Args:
            family: 字体族名称
            size: 字体大小
            weight: 字体权重
            style: 字体样式
            role: 文本角色（会覆盖size参数）
            scale_factor: 缩放系数

        Returns:
            配置好的QFont对象
        """
        # 生成缓存键
        cache_key = self._generate_font_cache_key(
            family, size, weight, style, role, scale_factor
        )

        # 检查缓存
        if cache_key in self._font_cache:
            font = self._font_cache[cache_key]
            # 创建新的QFont实例避免共享状态问题
            new_font = QFont(font)
            self._font_refs.add(new_font)
            return new_font

        # 确定字体族
        if family is None:
            family = self.get_default_font_family("ui")

        # 确定字体大小
        if role is not None:
            size = self._typography_scale.get_sizes()[role]
        elif size is None:
            size = self._typography_scale.base_size

        # 应用缩放
        if scale_factor is None:
            scale_factor = self._scale_factor

        final_size = size * scale_factor

        # 创建QFont对象
        font = QFont()

        # 设置字体族（带回退）
        font_family = self._resolve_font_family(family)
        font.setFamily(font_family.name)

        # 设置字体大小
        font.setPointSizeF(final_size)

        # 设置字体权重
        qt_weight = self._convert_weight_to_qt(weight)
        font.setWeight(qt_weight)

        # 设置字体样式
        if style == FontStyle.ITALIC:
            font.setItalic(True)
        elif style == FontStyle.OBLIQUE:
            font.setItalic(True)  # Qt中oblique通常映射为italic

        # 优化字体渲染
        font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)

        # 缓存字体
        self._font_cache[cache_key] = QFont(font)

        # 添加到弱引用集合
        self._font_refs.add(font)

        return font

    def get_font_metrics(self, font: QFont) -> FontMetrics:
        """获取字体度量信息"""
        cache_key = f"metrics_{font.key()}"

        if cache_key in self._metrics_cache:
            qt_metrics = self._metrics_cache[cache_key]
        else:
            qt_metrics = QFontMetrics(font)
            self._metrics_cache[cache_key] = qt_metrics

        # 创建自定义度量对象
        font_info = QFontInfo(font)

        metrics = FontMetrics(
            family=font_info.family(),
            size=font_info.pointSizeF(),
            weight=self._convert_qt_weight_to_enum(font.weight()),
            style=FontStyle.ITALIC if font.italic() else FontStyle.NORMAL,
            line_height=qt_metrics.height(),
            letter_spacing=font.letterSpacing(),
            ascent=qt_metrics.ascent(),
            descent=qt_metrics.descent(),
            cap_height=qt_metrics.capHeight(),
            x_height=qt_metrics.xHeight()
        )

        return metrics

    def get_default_font_family(self, role: str) -> Optional[str]:
        """获取默认字体族"""
        platform_defaults = self._get_platform_defaults()
        family_name = platform_defaults.get(role)

        if family_name and family_name in self._family_cache:
            return family_name

        # 查找回退字体
        if family_name:
            for fallback in self._get_fallback_chain(family_name):
                if fallback in self._family_cache:
                    return fallback

        # 最后的回退
        if self._family_cache:
            return next(iter(self._family_cache.keys()))

        return None

    def get_available_families(self) -> List[str]:
        """获取可用的字体族列表"""
        return list(self._family_cache.keys())

    def get_family_info(self, family_name: str) -> Optional[FontFamily]:
        """获取字体族信息"""
        return self._family_cache.get(family_name)

    def set_scale_factor(self, factor: float):
        """设置全局字体缩放系数"""
        if 0.5 <= factor <= 3.0:  # 合理的缩放范围
            self._scale_factor = factor
            self._clear_font_cache()
            self.fonts_changed.emit()
            self.logger.info(f"字体缩放系数已设置为: {factor}")
        else:
            raise ValueError(f"字体缩放系数超出有效范围: {factor}")

    def get_scale_factor(self) -> float:
        """获取当前字体缩放系数"""
        return self._scale_factor

    def register_custom_family(self, family: FontFamily):
        """注册自定义字体族"""
        self._family_cache[family.name] = family
        self.logger.info(f"注册自定义字体族: {family.name}")
        self.fonts_changed.emit()

    # ================================
    # 工具和辅助方法
    # ================================

    def _generate_font_cache_key(
        self, family, size, weight, style, role, scale_factor
    ) -> str:
        """生成字体缓存键"""
        role_str = role.value if role else "none"
        return f"{family}_{size}_{weight.value}_{style.value}_{role_str}_{scale_factor}"

    def _resolve_font_family(self, family_name: str) -> FontFamily:
        """解析字体族，处理回退"""
        if family_name in self._family_cache:
            return self._family_cache[family_name]

        # 查找回退字体
        for fallback in self._get_fallback_chain(family_name):
            if fallback in self._family_cache:
                return self._family_cache[fallback]

        # 使用默认字体
        default_family = self.get_default_font_family("ui")
        if default_family:
            return self._family_cache[default_family]

        # 创建最基本的回退
        return FontFamily(name="Arial", display_name="Arial")

    def _convert_weight_to_qt(self, weight: FontWeight) -> int:
        """将FontWeight转换为Qt字体权重"""
        weight_mapping = {
            FontWeight.THIN: 100,
            FontWeight.EXTRA_LIGHT: 200,
            FontWeight.LIGHT: 300,
            FontWeight.NORMAL: 400,
            FontWeight.MEDIUM: 500,
            FontWeight.SEMI_BOLD: 600,
            FontWeight.BOLD: 700,
            FontWeight.EXTRA_BOLD: 800,
            FontWeight.BLACK: 900
        }
        return weight_mapping.get(weight, 400)

    def _convert_qt_weight_to_enum(self, qt_weight: int) -> FontWeight:
        """将Qt字体权重转换为FontWeight枚举"""
        if qt_weight <= 150:
            return FontWeight.THIN
        elif qt_weight <= 250:
            return FontWeight.EXTRA_LIGHT
        elif qt_weight <= 350:
            return FontWeight.LIGHT
        elif qt_weight <= 450:
            return FontWeight.NORMAL
        elif qt_weight <= 550:
            return FontWeight.MEDIUM
        elif qt_weight <= 650:
            return FontWeight.SEMI_BOLD
        elif qt_weight <= 750:
            return FontWeight.BOLD
        elif qt_weight <= 850:
            return FontWeight.EXTRA_BOLD
        else:
            return FontWeight.BLACK

    def _clear_font_cache(self):
        """清理字体缓存"""
        self._font_cache.clear()
        self._metrics_cache.clear()
        self.logger.debug("字体缓存已清理")

    def get_memory_usage(self) -> Dict[str, int]:
        """获取字体系统内存使用情况"""
        return {
            "cached_fonts": len(self._font_cache),
            "cached_metrics": len(self._metrics_cache),
            "font_families": len(self._family_cache),
            "active_font_refs": len(self._font_refs)
        }

    def cleanup(self):
        """清理资源"""
        self._clear_font_cache()
        self._family_cache.clear()
        self._font_refs.clear()
        self.logger.info("字体管理器资源已清理")


# ================================
# 字体工具函数
# ================================

class FontUtils:
    """字体工具函数集合"""

    @staticmethod
    def calculate_text_size(text: str, font: QFont) -> Tuple[int, int]:
        """计算文本渲染尺寸"""
        metrics = QFontMetrics(font)
        width = metrics.horizontalAdvance(text)
        height = metrics.height()
        return (width, height)

    @staticmethod
    def fit_text_to_width(text: str, font: QFont, max_width: int) -> str:
        """将文本适配到指定宽度，必要时截断"""
        metrics = QFontMetrics(font)

        if metrics.horizontalAdvance(text) <= max_width:
            return text

        # 二分查找最合适的长度
        left, right = 0, len(text)
        result = ""

        while left <= right:
            mid = (left + right) // 2
            test_text = text[:mid] + "..."

            if metrics.horizontalAdvance(test_text) <= max_width:
                result = test_text
                left = mid + 1
            else:
                right = mid - 1

        return result

    @staticmethod
    def get_optimal_line_height(font: QFont, content_type: str = "body") -> float:
        """获取最佳行高"""
        metrics = QFontMetrics(font)
        base_height = metrics.height()

        # 根据内容类型调整行高
        multipliers = {
            "title": 1.1,      # 标题较紧凑
            "body": 1.4,       # 正文舒适阅读
            "caption": 1.2,    # 说明文字
            "code": 1.3        # 代码文本
        }

        multiplier = multipliers.get(content_type, 1.4)
        return base_height * multiplier

    @staticmethod
    def create_text_format(
        font: QFont,
        color: str = "#000000",
        background_color: Optional[str] = None
    ) -> QTextCharFormat:
        """创建文本格式"""
        format = QTextCharFormat()
        format.setFont(font)

        # 设置文本颜色
        from PyQt6.QtGui import QColor
        format.setForeground(QColor(color))

        # 设置背景色
        if background_color:
            format.setBackground(QColor(background_color))

        return format

    @staticmethod
    def is_font_monospace(font: QFont) -> bool:
        """检查字体是否为等宽字体"""
        metrics = QFontMetrics(font)

        # 比较不同字符的宽度
        test_chars = "iIlL1|mMwW"
        widths = [metrics.horizontalAdvance(char) for char in test_chars]

        # 如果所有字符宽度相同，则为等宽字体
        return len(set(widths)) == 1

    @staticmethod
    def get_font_rendering_quality(font: QFont) -> str:
        """评估字体渲染质量"""
        font_info = QFontInfo(font)

        # 检查是否使用了正确的字体
        requested_family = font.family()
        actual_family = font_info.family()

        if requested_family.lower() != actual_family.lower():
            return "fallback_used"

        # 检查字体大小是否准确
        requested_size = font.pointSizeF()
        actual_size = font_info.pointSizeF()

        if abs(requested_size - actual_size) > 0.5:
            return "size_approximated"

        return "optimal"


# ================================
# 高级字体特性
# ================================

class AdvancedFontFeatures:
    """高级字体特性管理"""

    @staticmethod
    def enable_opentype_features(font: QFont, features: Dict[str, bool]) -> QFont:
        """启用OpenType特性"""
        enhanced_font = QFont(font)

        # OpenType特性映射
        feature_mapping = {
            "ligatures": "liga",
            "kerning": "kern",
            "old_style_nums": "onum",
            "small_caps": "smcp",
            "stylistic_alternates": "salt"
        }

        for feature, enabled in features.items():
            if feature in feature_mapping:
                # Qt6中需要使用setStyleHint等方法
                if feature == "ligatures" and enabled:
                    enhanced_font.setStyleHint(QFont.StyleHint.SansSerif)
                elif feature == "kerning":
                    enhanced_font.setKerning(enabled)

        return enhanced_font

    @staticmethod
    def create_font_with_features(
        base_font: QFont,
        letter_spacing: float = 0,
        word_spacing: float = 0,
        stretch: int = 100
    ) -> QFont:
        """创建带高级特性的字体"""
        enhanced_font = QFont(base_font)

        # 设置字母间距
        if letter_spacing != 0:
            enhanced_font.setLetterSpacing(
                QFont.SpacingType.AbsoluteSpacing, letter_spacing
            )

        # 设置词间距
        if word_spacing != 0:
            enhanced_font.setWordSpacing(word_spacing)

        # 设置字体拉伸
        if stretch != 100:
            enhanced_font.setStretch(stretch)

        return enhanced_font


# ================================
# 响应式字体系统
# ================================

class ResponsiveFontSystem:
    """响应式字体系统"""

    def __init__(self, font_manager: FontManager):
        self.font_manager = font_manager
        self.breakpoints = {
            "xs": 480,    # 极小屏幕
            "sm": 768,    # 小屏幕
            "md": 1024,   # 中等屏幕
            "lg": 1440,   # 大屏幕
            "xl": 1920    # 超大屏幕
        }

        self.scale_factors = {
            "xs": 0.85,
            "sm": 0.9,
            "md": 1.0,
            "lg": 1.1,
            "xl": 1.15
        }

    def get_responsive_font(
        self,
        screen_width: int,
        base_role: TextRole,
        **kwargs
    ) -> QFont:
        """根据屏幕宽度获取响应式字体"""
        # 确定当前断点
        breakpoint = self._get_current_breakpoint(screen_width)
        scale_factor = self.scale_factors[breakpoint]

        # 获取字体
        return self.font_manager.get_font(
            role=base_role,
            scale_factor=scale_factor,
            **kwargs
        )

    def _get_current_breakpoint(self, width: int) -> str:
        """获取当前屏幕断点"""
        if width <= self.breakpoints["xs"]:
            return "xs"
        elif width <= self.breakpoints["sm"]:
            return "sm"
        elif width <= self.breakpoints["md"]:
            return "md"
        elif width <= self.breakpoints["lg"]:
            return "lg"
        else:
            return "xl"


# ================================
# 全局字体管理器实例
# ================================

# 全局字体管理器实例
_font_manager_instance = None

def get_font_manager() -> FontManager:
    """获取全局字体管理器实例"""
    global _font_manager_instance
    if _font_manager_instance is None:
        _font_manager_instance = FontManager()
    return _font_manager_instance

def cleanup_font_system():
    """清理字体系统"""
    global _font_manager_instance
    if _font_manager_instance:
        _font_manager_instance.cleanup()
        _font_manager_instance = None


# ================================
# 便利函数
# ================================

def create_font(
    role: TextRole = TextRole.BODY,
    family: Optional[str] = None,
    weight: FontWeight = FontWeight.NORMAL,
    style: FontStyle = FontStyle.NORMAL,
    scale_factor: Optional[float] = None
) -> QFont:
    """便利函数：创建字体"""
    font_manager = get_font_manager()
    return font_manager.get_font(
        family=family,
        weight=weight,
        style=style,
        role=role,
        scale_factor=scale_factor
    )

def get_system_font(role: str = "ui") -> QFont:
    """便利函数：获取系统字体"""
    font_manager = get_font_manager()
    family = font_manager.get_default_font_family(role)
    return font_manager.get_font(family=family)

def set_app_font_scale(scale_factor: float):
    """便利函数：设置应用字体缩放"""
    font_manager = get_font_manager()
    font_manager.set_scale_factor(scale_factor)

@lru_cache(maxsize=128)
def get_text_metrics(text: str, role: TextRole) -> Tuple[int, int]:
    """便利函数：获取文本度量（带缓存）"""
    font = create_font(role=role)
    return FontUtils.calculate_text_size(text, font)


# ================================
# 导出接口
# ================================

__all__ = [
    # 枚举
    "FontWeight",
    "FontStyle",
    "FontStretch",
    "TextRole",
    "ScaleFactor",

    # 数据类
    "FontMetrics",
    "FontFamily",
    "TypographyScale",

    # 核心类
    "FontManager",
    "FontUtils",
    "AdvancedFontFeatures",
    "ResponsiveFontSystem",

    # 全局函数
    "get_font_manager",
    "cleanup_font_system",
    "create_font",
    "get_system_font",
    "set_app_font_scale",
    "get_text_metrics",
]


if __name__ == "__main__":
    # 字体系统测试
    print("=== AI智能减脂监控系统 - 字体系统测试 ===")

    # 初始化Qt应用（测试需要）
    import sys
    if QApplication.instance() is None:
        app = QApplication(sys.argv)

    try:
        # 获取字体管理器
        font_manager = get_font_manager()
        print(f"字体管理器初始化: ✓")

        # 测试可用字体族
        families = font_manager.get_available_families()
        print(f"可用字体族数量: {len(families)}")
        print(f"主要字体族: {families[:5]}")

        # 测试字体创建
        title_font = create_font(TextRole.TITLE_1, weight=FontWeight.BOLD)
        body_font = create_font(TextRole.BODY)
        code_font = get_system_font("mono")

        print(f"标题字体: {title_font.family()} {title_font.pointSizeF()}pt")
        print(f"正文字体: {body_font.family()} {body_font.pointSizeF()}pt")
        print(f"代码字体: {code_font.family()} {code_font.pointSizeF()}pt")

        # 测试文本度量
        test_text = "Hello, 健身追踪器!"
        width, height = get_text_metrics(test_text, TextRole.BODY)
        print(f"文本 '{test_text}' 渲染尺寸: {width}x{height}")

        # 测试字体缩放
        set_app_font_scale(1.2)
        scaled_font = create_font(TextRole.BODY)
        print(f"缩放后字体大小: {scaled_font.pointSizeF()}pt")

        # 内存使用情况
        memory_info = font_manager.get_memory_usage()
        print(f"字体系统内存使用: {memory_info}")

        print("字体系统测试完成！")

    except Exception as e:
        print(f"字体系统测试失败: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 清理
        cleanup_font_system()