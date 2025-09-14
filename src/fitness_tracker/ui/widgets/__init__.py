"""
AI智能减脂监控系统 - UI控件模块包初始化
文件位置: src/fitness_tracker/ui/widgets/__init__.py

功能特性:
- 统一导出所有自定义UI控件
- 控件工厂函数和便捷创建方法
- 控件主题管理和样式自动应用
- 控件注册系统和自动发现机制
- 控件版本管理和向后兼容性
- 性能优化和懒加载支持
- 控件使用统计和行为分析
- 开发调试和实时预览工具
- 控件文档自动生成和示例集成
- 苹果设计系统完整实现
"""

import sys
import os
import logging
import inspect
import weakref
from pathlib import Path
from typing import Dict, List, Any, Optional, Union, Type, Callable, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import threading
import time

# PyQt6 核心导入
try:
    from PyQt6.QtWidgets import QWidget, QApplication
    from PyQt6.QtCore import QObject, QTimer, pyqtSignal, QThread
    from PyQt6.QtGui import QPalette, QFont
except ImportError as e:
    print(f"PyQt6 import error: {e}")
    raise ImportError("PyQt6 is required for UI widgets")

# 版本和元数据
__version__ = "1.0.0"
__author__ = "AI Fitness Lab UI Team"
__description__ = "苹果风格UI控件库"

# 控件模块日志器
logger = logging.getLogger(__name__)

# 全局控件注册表和管理器
_widget_registry = {}
_widget_instances = weakref.WeakSet()
_widget_stats = {}
_theme_manager = None
_factory_manager = None
_preview_manager = None

# 控件加载状态追踪
_loaded_widgets = {}
_loading_lock = threading.Lock()


class WidgetCategory(Enum):
    """控件分类枚举"""
    BUTTON = "button"
    INPUT = "input"
    DISPLAY = "display"
    LAYOUT = "layout"
    NAVIGATION = "navigation"
    FEEDBACK = "feedback"
    MEDIA = "media"
    CHART = "chart"
    UTILITY = "utility"


class WidgetLoadStatus(Enum):
    """控件加载状态"""
    NOT_LOADED = "not_loaded"
    LOADING = "loading"
    LOADED = "loaded"
    FAILED = "failed"


@dataclass
class WidgetMetadata:
    """控件元数据"""
    name: str
    category: WidgetCategory
    version: str
    description: str
    author: str
    dependencies: List[str] = field(default_factory=list)
    examples: List[str] = field(default_factory=list)
    documentation: str = ""
    creation_date: datetime = field(default_factory=datetime.now)
    last_modified: datetime = field(default_factory=datetime.now)
    usage_count: int = 0
    performance_score: float = 1.0
    compatibility_version: str = "1.0.0"


@dataclass
class WidgetUsageStats:
    """控件使用统计"""
    widget_name: str
    creation_count: int = 0
    total_lifetime_ms: float = 0.0
    average_lifetime_ms: float = 0.0
    error_count: int = 0
    last_used: Optional[datetime] = None
    peak_instances: int = 0
    current_instances: int = 0


class WidgetThemeManager:
    """控件主题管理器"""

    def __init__(self):
        self._themes = {}
        self._current_theme = "apple_light"
        self._theme_callbacks = []
        self._auto_apply = True

        # 加载默认主题
        self._load_default_themes()

    def _load_default_themes(self):
        """加载默认主题"""
        try:
            # 导入样式模块
            from ..styles import AppleTheme, ColorPalette, FontManager

            # 创建苹果浅色主题
            self._themes["apple_light"] = {
                "colors": ColorPalette.LIGHT_THEME,
                "fonts": FontManager.get_system_fonts(),
                "spacing": AppleTheme.SPACING,
                "shadows": AppleTheme.SHADOWS,
                "animations": AppleTheme.ANIMATIONS
            }

            # 创建苹果深色主题
            self._themes["apple_dark"] = {
                "colors": ColorPalette.DARK_THEME,
                "fonts": FontManager.get_system_fonts(),
                "spacing": AppleTheme.SPACING,
                "shadows": AppleTheme.SHADOWS_DARK,
                "animations": AppleTheme.ANIMATIONS
            }

            logger.debug("默认主题加载完成")

        except ImportError as e:
            logger.warning(f"无法加载样式模块: {e}")
            # 创建基础主题作为后备
            self._create_fallback_themes()

    def _create_fallback_themes(self):
        """创建后备主题"""
        basic_theme = {
            "colors": {
                "primary": "#007AFF",
                "secondary": "#8E8E93",
                "background": "#FFFFFF",
                "surface": "#F2F2F7",
                "text": "#000000"
            },
            "fonts": {"system": "System"},
            "spacing": {"small": 8, "medium": 16, "large": 24},
            "shadows": {"light": "0 1px 3px rgba(0,0,0,0.12)"},
            "animations": {"duration": 250}
        }

        self._themes["apple_light"] = basic_theme.copy()
        self._themes["apple_dark"] = basic_theme.copy()
        self._themes["apple_dark"]["colors"]["background"] = "#000000"
        self._themes["apple_dark"]["colors"]["text"] = "#FFFFFF"

    def register_theme(self, name: str, theme_config: Dict[str, Any]):
        """注册新主题"""
        self._themes[name] = theme_config.copy()
        logger.debug(f"主题已注册: {name}")

    def set_theme(self, theme_name: str):
        """设置当前主题"""
        if theme_name not in self._themes:
            raise ValueError(f"未知主题: {theme_name}")

        old_theme = self._current_theme
        self._current_theme = theme_name

        logger.info(f"主题切换: {old_theme} -> {theme_name}")

        # 通知所有监听器
        self._notify_theme_change(old_theme, theme_name)

    def get_current_theme(self) -> Dict[str, Any]:
        """获取当前主题配置"""
        return self._themes.get(self._current_theme, {}).copy()

    def get_theme_names(self) -> List[str]:
        """获取所有可用主题名称"""
        return list(self._themes.keys())

    def apply_theme_to_widget(self, widget: QWidget, theme_override: Optional[Dict] = None):
        """将主题应用到控件"""
        if not self._auto_apply:
            return

        theme = self.get_current_theme()
        if theme_override:
            theme.update(theme_override)

        try:
            # 如果控件有apply_theme方法，调用它
            if hasattr(widget, 'apply_theme'):
                widget.apply_theme(theme)
            else:
                # 否则应用基础样式
                self._apply_basic_theme(widget, theme)

        except Exception as e:
            logger.error(f"主题应用失败: {e}")

    def _apply_basic_theme(self, widget: QWidget, theme: Dict[str, Any]):
        """应用基础主题样式"""
        colors = theme.get("colors", {})
        fonts = theme.get("fonts", {})

        # 基础样式字符串
        style_parts = []

        if "background" in colors:
            style_parts.append(f"background-color: {colors['background']};")

        if "text" in colors:
            style_parts.append(f"color: {colors['text']};")

        if style_parts:
            widget.setStyleSheet("".join(style_parts))

        # 应用字体
        if "system" in fonts:
            font = QFont(fonts["system"])
            widget.setFont(font)

    def register_theme_callback(self, callback: Callable[[str, str], None]):
        """注册主题变更回调"""
        self._theme_callbacks.append(callback)

    def _notify_theme_change(self, old_theme: str, new_theme: str):
        """通知主题变更"""
        for callback in self._theme_callbacks:
            try:
                callback(old_theme, new_theme)
            except Exception as e:
                logger.error(f"主题回调执行失败: {e}")


class WidgetFactory:
    """控件工厂管理器"""

    def __init__(self, theme_manager: WidgetThemeManager):
        self._factories = {}
        self._theme_manager = theme_manager
        self._default_configs = {}
        self._creation_hooks = []

    def register_factory(
        self,
        widget_name: str,
        factory_func: Callable,
        default_config: Optional[Dict] = None
    ):
        """注册控件工厂函数"""
        self._factories[widget_name] = factory_func
        if default_config:
            self._default_configs[widget_name] = default_config.copy()

        logger.debug(f"控件工厂已注册: {widget_name}")

    def create_widget(
        self,
        widget_name: str,
        parent: Optional[QWidget] = None,
        config: Optional[Dict] = None,
        apply_theme: bool = True
    ) -> QWidget:
        """创建控件实例"""
        if widget_name not in self._factories:
            raise ValueError(f"未注册的控件: {widget_name}")

        # 合并配置
        final_config = self._default_configs.get(widget_name, {}).copy()
        if config:
            final_config.update(config)

        # 记录创建开始时间
        start_time = time.perf_counter()

        try:
            # 调用工厂函数创建控件
            factory_func = self._factories[widget_name]

            # 根据函数签名决定传参方式
            sig = inspect.signature(factory_func)
            if 'parent' in sig.parameters and 'config' in sig.parameters:
                widget = factory_func(parent=parent, config=final_config)
            elif 'parent' in sig.parameters:
                widget = factory_func(parent=parent)
            else:
                widget = factory_func()

            # 记录统计信息
            creation_time = (time.perf_counter() - start_time) * 1000
            self._update_creation_stats(widget_name, creation_time)

            # 应用主题
            if apply_theme:
                self._theme_manager.apply_theme_to_widget(widget)

            # 注册实例
            _widget_instances.add(widget)

            # 执行创建钩子
            self._execute_creation_hooks(widget, widget_name, final_config)

            logger.debug(f"控件创建成功: {widget_name} (耗时: {creation_time:.2f}ms)")
            return widget

        except Exception as e:
            self._update_error_stats(widget_name)
            logger.error(f"控件创建失败: {widget_name}, 错误: {e}")
            raise

    def _update_creation_stats(self, widget_name: str, creation_time: float):
        """更新创建统计"""
        if widget_name not in _widget_stats:
            _widget_stats[widget_name] = WidgetUsageStats(widget_name)

        stats = _widget_stats[widget_name]
        stats.creation_count += 1
        stats.total_lifetime_ms += creation_time
        stats.average_lifetime_ms = stats.total_lifetime_ms / stats.creation_count
        stats.last_used = datetime.now()
        stats.current_instances += 1
        stats.peak_instances = max(stats.peak_instances, stats.current_instances)

    def _update_error_stats(self, widget_name: str):
        """更新错误统计"""
        if widget_name not in _widget_stats:
            _widget_stats[widget_name] = WidgetUsageStats(widget_name)

        _widget_stats[widget_name].error_count += 1

    def register_creation_hook(self, hook: Callable[[QWidget, str, Dict], None]):
        """注册控件创建钩子"""
        self._creation_hooks.append(hook)

    def _execute_creation_hooks(self, widget: QWidget, widget_name: str, config: Dict):
        """执行创建钩子"""
        for hook in self._creation_hooks:
            try:
                hook(widget, widget_name, config)
            except Exception as e:
                logger.error(f"创建钩子执行失败: {e}")

    def get_registered_widgets(self) -> List[str]:
        """获取已注册的控件列表"""
        return list(self._factories.keys())


class WidgetRegistry:
    """控件注册表"""

    def __init__(self):
        self._widgets = {}
        self._categories = {}
        self._load_status = {}

    def register_widget(
        self,
        widget_class: Type[QWidget],
        metadata: WidgetMetadata,
        lazy_load: bool = True
    ):
        """注册控件"""
        name = metadata.name

        self._widgets[name] = {
            "class": widget_class if not lazy_load else None,
            "module_path": widget_class.__module__ if hasattr(widget_class, '__module__') else None,
            "class_name": widget_class.__name__ if hasattr(widget_class, '__name__') else None,
            "metadata": metadata,
            "lazy_load": lazy_load
        }

        # 分类管理
        category = metadata.category
        if category not in self._categories:
            self._categories[category] = []
        self._categories[category].append(name)

        # 设置加载状态
        self._load_status[name] = WidgetLoadStatus.NOT_LOADED if lazy_load else WidgetLoadStatus.LOADED

        logger.debug(f"控件已注册: {name} (分类: {category.value})")

    def get_widget_class(self, name: str) -> Type[QWidget]:
        """获取控件类（支持懒加载）"""
        if name not in self._widgets:
            raise ValueError(f"未注册的控件: {name}")

        widget_info = self._widgets[name]

        # 如果已经加载，直接返回
        if widget_info["class"] is not None:
            return widget_info["class"]

        # 懒加载
        if widget_info["lazy_load"]:
            return self._lazy_load_widget(name)

        raise RuntimeError(f"控件类未找到: {name}")

    def _lazy_load_widget(self, name: str) -> Type[QWidget]:
        """懒加载控件"""
        with _loading_lock:
            widget_info = self._widgets[name]

            # 双重检查锁定
            if widget_info["class"] is not None:
                return widget_info["class"]

            if self._load_status[name] == WidgetLoadStatus.LOADING:
                # 等待其他线程完成加载
                while self._load_status[name] == WidgetLoadStatus.LOADING:
                    time.sleep(0.01)
                return widget_info["class"]

            self._load_status[name] = WidgetLoadStatus.LOADING

            try:
                # 动态导入模块
                module_path = widget_info["module_path"]
                class_name = widget_info["class_name"]

                if not module_path or not class_name:
                    raise ImportError(f"缺少模块路径或类名: {name}")

                module = __import__(module_path, fromlist=[class_name])
                widget_class = getattr(module, class_name)

                # 缓存类引用
                widget_info["class"] = widget_class
                self._load_status[name] = WidgetLoadStatus.LOADED

                logger.debug(f"控件懒加载成功: {name}")
                return widget_class

            except Exception as e:
                self._load_status[name] = WidgetLoadStatus.FAILED
                logger.error(f"控件懒加载失败: {name}, 错误: {e}")
                raise

    def get_widgets_by_category(self, category: WidgetCategory) -> List[str]:
        """按分类获取控件"""
        return self._categories.get(category, [])

    def get_widget_metadata(self, name: str) -> WidgetMetadata:
        """获取控件元数据"""
        if name not in self._widgets:
            raise ValueError(f"未注册的控件: {name}")

        return self._widgets[name]["metadata"]

    def get_all_widgets(self) -> List[str]:
        """获取所有已注册控件"""
        return list(self._widgets.keys())

    def get_load_status(self, name: str) -> WidgetLoadStatus:
        """获取控件加载状态"""
        return self._load_status.get(name, WidgetLoadStatus.NOT_LOADED)


class WidgetPreviewManager:
    """控件预览管理器"""

    def __init__(self, factory: WidgetFactory, registry: WidgetRegistry):
        self._factory = factory
        self._registry = registry
        self._preview_windows = {}

    def create_preview(self, widget_name: str, config: Optional[Dict] = None) -> QWidget:
        """创建控件预览"""
        try:
            # 创建预览窗口
            from PyQt6.QtWidgets import QMainWindow, QVBoxLayout, QWidget, QLabel, QPushButton

            preview_window = QMainWindow()
            preview_window.setWindowTitle(f"控件预览 - {widget_name}")
            preview_window.setFixedSize(400, 300)

            central_widget = QWidget()
            layout = QVBoxLayout(central_widget)

            # 添加标题
            title_label = QLabel(f"控件预览: {widget_name}")
            title_label.setStyleSheet("font-size: 18px; font-weight: bold; margin: 10px;")
            layout.addWidget(title_label)

            # 创建控件实例
            widget_instance = self._factory.create_widget(widget_name, central_widget, config)
            layout.addWidget(widget_instance)

            # 添加控制按钮
            close_button = QPushButton("关闭预览")
            close_button.clicked.connect(preview_window.close)
            layout.addWidget(close_button)

            preview_window.setCentralWidget(central_widget)

            # 缓存预览窗口
            self._preview_windows[widget_name] = preview_window

            return preview_window

        except Exception as e:
            logger.error(f"创建控件预览失败: {widget_name}, 错误: {e}")
            raise

    def show_preview(self, widget_name: str, config: Optional[Dict] = None):
        """显示控件预览"""
        if widget_name in self._preview_windows:
            window = self._preview_windows[widget_name]
            if window and not window.isVisible():
                window.show()
                return

        try:
            preview_window = self.create_preview(widget_name, config)
            preview_window.show()
        except Exception as e:
            logger.error(f"显示控件预览失败: {e}")

    def close_preview(self, widget_name: str):
        """关闭控件预览"""
        if widget_name in self._preview_windows:
            window = self._preview_windows[widget_name]
            if window:
                window.close()
                del self._preview_windows[widget_name]


# 全局管理器初始化
def _initialize_managers():
    """初始化全局管理器"""
    global _theme_manager, _factory_manager, _preview_manager

    if _theme_manager is None:
        _theme_manager = WidgetThemeManager()
        logger.debug("主题管理器初始化完成")

    if _factory_manager is None:
        _factory_manager = WidgetFactory(_theme_manager)
        logger.debug("工厂管理器初始化完成")

    if _preview_manager is None:
        _preview_manager = WidgetPreviewManager(_factory_manager, _widget_registry)
        logger.debug("预览管理器初始化完成")


# 控件自动注册函数
def _auto_register_widgets():
    """自动注册所有控件"""
    try:
        # 注册苹果按钮
        from .apple_button import AppleButton
        register_widget(
            AppleButton,
            WidgetMetadata(
                name="AppleButton",
                category=WidgetCategory.BUTTON,
                version="1.0.0",
                description="苹果风格按钮组件，支持多种样式和动画效果",
                author="AI Fitness Lab",
                examples=["basic_button", "primary_button", "secondary_button"],
                documentation="苹果风格的现代化按钮控件"
            )
        )

        # 注册苹果卡片
        from .apple_card import AppleCard
        register_widget(
            AppleCard,
            WidgetMetadata(
                name="AppleCard",
                category=WidgetCategory.DISPLAY,
                version="1.0.0",
                description="苹果风格卡片组件，用于展示结构化内容",
                author="AI Fitness Lab",
                examples=["info_card", "metric_card", "action_card"],
                documentation="具有圆角、阴影和现代化设计的卡片容器"
            )
        )

        # 注册环形进度条
        from .progress_ring import ProgressRing
        register_widget(
            ProgressRing,
            WidgetMetadata(
                name="ProgressRing",
                category=WidgetCategory.FEEDBACK,
                version="1.0.0",
                description="苹果风格环形进度条，支持动画和渐变效果",
                author="AI Fitness Lab",
                examples=["simple_progress", "animated_progress", "gradient_progress"],
                documentation="环形进度指示器，具有流畅的动画效果"
            )
        )

        # 注册指标显示组件
        from .metric_display import MetricDisplay
        register_widget(
            MetricDisplay,
            WidgetMetadata(
                name="MetricDisplay",
                category=WidgetCategory.DISPLAY,
                version="1.0.0",
                description="苹果风格指标显示组件，用于展示数值和趋势",
                author="AI Fitness Lab",
                examples=["weight_metric", "calorie_metric", "trend_metric"],
                documentation="专业的数据指标展示控件"
            )
        )

        # 注册输入框组件
        from .input_field import InputField
        register_widget(
            InputField,
            WidgetMetadata(
                name="InputField",
                category=WidgetCategory.INPUT,
                version="1.0.0",
                description="苹果风格输入框组件，支持验证和格式化",
                author="AI Fitness Lab",
                examples=["text_input", "number_input", "password_input"],
                documentation="现代化的文本输入控件，具有验证功能"
            )
        )

        logger.info("控件自动注册完成")

    except ImportError as e:
        logger.error(f"控件自动注册失败: {e}")
    except Exception as e:
        logger.error(f"控件注册过程中发生错误: {e}")


# 公共API函数
def register_widget(
    widget_class: Type[QWidget],
    metadata: WidgetMetadata,
    factory_func: Optional[Callable] = None,
    lazy_load: bool = True
) -> bool:
    """
    注册控件到系统

    Args:
        widget_class: 控件类
        metadata: 控件元数据
        factory_func: 自定义工厂函数
        lazy_load: 是否懒加载

    Returns:
        注册是否成功
    """
    try:
        # 确保管理器已初始化
        _initialize_managers()

        # 注册到注册表
        if metadata.name not in _widget_registry:
            _widget_registry[metadata.name] = WidgetRegistry()

        registry = _widget_registry[metadata.name]
        registry.register_widget(widget_class, metadata, lazy_load)

        # 注册工厂函数
        if factory_func:
            _factory_manager.register_factory(metadata.name, factory_func)
        else:
            # 使用默认工厂函数
            def default_factory(parent=None, config=None):
                return widget_class(parent)

            _factory_manager.register_factory(metadata.name, default_factory)

        logger.debug(f"控件注册成功: {metadata.name}")
        return True

    except Exception as e:
        logger.error(f"控件注册失败: {metadata.name}, 错误: {e}")
        return False


def create_widget(
    widget_name: str,
    parent: Optional[QWidget] = None,
    config: Optional[Dict] = None,
    theme: Optional[str] = None
) -> QWidget:
    """
    创建控件实例

    Args:
        widget_name: 控件名称
        parent: 父控件
        config: 配置参数
        theme: 主题名称

    Returns:
        创建的控件实例
    """
    _initialize_managers()

    # 临时切换主题
    original_theme = None
    if theme:
        original_theme = _theme_manager._current_theme
        _theme_manager.set_theme(theme)

    try:
        widget = _factory_manager.create_widget(widget_name, parent, config)
        return widget
    finally:
        # 恢复原主题
        if original_theme:
            _theme_manager.set_theme(original_theme)


def set_theme(theme_name: str):
    """设置全局主题"""
    _initialize_managers()
    _theme_manager.set_theme(theme_name)


def get_current_theme() -> Dict[str, Any]:
    """获取当前主题配置"""
    _initialize_managers()
    return _theme_manager.get_current_theme()


def get_available_widgets() -> List[str]:
    """获取所有可用控件列表"""
    _initialize_managers()
    return _factory_manager.get_registered_widgets()


def get_widgets_by_category(category: WidgetCategory) -> List[str]:
    """按分类获取控件列表"""
    widgets = []
    for registry in _widget_registry.values():
        widgets.extend(registry.get_widgets_by_category(category))
    return list(set(widgets))


def get_widget_stats() -> Dict[str, WidgetUsageStats]:
    """获取控件使用统计"""
    return _widget_stats.copy()


def preview_widget(widget_name: str, config: Optional[Dict] = None):
    """预览控件"""
    _initialize_managers()
    _preview_manager.show_preview(widget_name, config)


def register_theme_callback(callback: Callable[[str, str], None]):
    """注册主题变更回调"""
    _initialize_managers()
    _theme_manager.register_theme_callback(callback)


def register_creation_hook(hook: Callable[[QWidget, str, Dict], None]):
    """注册控件创建钩子"""
    _initialize_managers()
    _factory_manager.register_creation_hook(hook)


def get_widget_documentation(widget_name: str) -> str:
    """获取控件文档"""
    for registry in _widget_registry.values():
        try:
            metadata = registry.get_widget_metadata(widget_name)
            return metadata.documentation
        except ValueError:
            continue

    return f"控件 '{widget_name}' 的文档未找到"


def validate_widget_config(widget_name: str, config: Dict) -> Tuple[bool, List[str]]:
    """验证控件配置"""
    errors = []

    # 基础验证逻辑
    if not isinstance(config, dict):
        errors.append("配置必须是字典类型")
        return False, errors

    # TODO: 实现具体的配置验证逻辑
    # 这里可以根据控件类型添加特定的验证规则

    return len(errors) == 0, errors


def get_module_info() -> Dict[str, Any]:
    """获取模块信息"""
    _initialize_managers()

    return {
        "version": __version__,
        "description": __description__,
        "registered_widgets": len(_factory_manager.get_registered_widgets()) if _factory_manager else 0,
        "current_theme": _theme_manager._current_theme if _theme_manager else "unknown",
        "active_instances": len(_widget_instances),
        "total_widget_stats": len(_widget_stats),
        "available_themes": _theme_manager.get_theme_names() if _theme_manager else [],
    }


def cleanup_widgets():
    """清理控件资源"""
    global _widget_registry, _widget_instances, _widget_stats
    global _theme_manager, _factory_manager, _preview_manager

    try:
        # 关闭所有预览窗口
        if _preview_manager:
            for window in _preview_manager._preview_windows.values():
                if window:
                    window.close()

        # 清理管理器
        _theme_manager = None
        _factory_manager = None
        _preview_manager = None

        # 清理注册表和统计
        _widget_registry.clear()
        _widget_instances.clear()
        _widget_stats.clear()

        logger.info("控件模块清理完成")

    except Exception as e:
        logger.error(f"控件模块清理失败: {e}")


# 导出所有公共接口
__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    "__description__",

    # 枚举类
    "WidgetCategory",
    "WidgetLoadStatus",

    # 数据类
    "WidgetMetadata",
    "WidgetUsageStats",

    # 管理器类
    "WidgetThemeManager",
    "WidgetFactory",
    "WidgetRegistry",
    "WidgetPreviewManager",

    # 公共API函数
    "register_widget",
    "create_widget",
    "set_theme",
    "get_current_theme",
    "get_available_widgets",
    "get_widgets_by_category",
    "get_widget_stats",
    "preview_widget",
    "register_theme_callback",
    "register_creation_hook",
    "get_widget_documentation",
    "validate_widget_config",
    "get_module_info",
    "cleanup_widgets",

    # 具体控件类 (懒加载)
    "AppleButton",
    "AppleCard",
    "ProgressRing",
    "MetricDisplay",
    "InputField",
]

# 懒加载控件类
def __getattr__(name: str):
    """实现懒加载的属性访问"""
    widget_mapping = {
        "AppleButton": "apple_button.AppleButton",
        "AppleCard": "apple_card.AppleCard",
        "ProgressRing": "progress_ring.ProgressRing",
        "MetricDisplay": "metric_display.MetricDisplay",
        "InputField": "input_field.InputField",
    }

    if name in widget_mapping:
        module_path, class_name = widget_mapping[name].rsplit(".", 1)
        try:
            module = __import__(f".{module_path}", package=__name__, fromlist=[class_name])
            widget_class = getattr(module, class_name)

            # 缓存到模块中避免重复导入
            globals()[name] = widget_class
            return widget_class

        except ImportError as e:
            logger.error(f"懒加载控件失败: {name}, 错误: {e}")
            raise AttributeError(f"module '{__name__}' has no attribute '{name}'") from e

    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


# 模块级别初始化
def _module_initialization():
    """模块级别的初始化"""
    try:
        # 设置日志级别
        logger.setLevel(logging.DEBUG)

        # 初始化管理器
        _initialize_managers()

        # 自动注册控件
        _auto_register_widgets()

        logger.info(f"UI控件模块初始化完成 (版本: {__version__})")

    except Exception as e:
        logger.error(f"UI控件模块初始化失败: {e}")


# 在导入时执行初始化
_module_initialization()

# 注册清理函数
import atexit
atexit.register(cleanup_widgets)


if __name__ == "__main__":
    # 模块测试和诊断
    print("=== AI智能减脂监控系统 - UI控件模块诊断 ===")
    print(f"版本: {__version__}")
    print(f"描述: {__description__}")
    print()

    # 显示可用控件
    widgets = get_available_widgets()
    print(f"可用控件 ({len(widgets)}个):")
    for widget in widgets:
        print(f"  - {widget}")
    print()

    # 显示主题信息
    themes = _theme_manager.get_theme_names() if _theme_manager else []
    print(f"可用主题 ({len(themes)}个): {', '.join(themes)}")
    print(f"当前主题: {_theme_manager._current_theme if _theme_manager else 'unknown'}")
    print()

    # 显示模块统计
    info = get_module_info()
    print("模块统计:")
    for key, value in info.items():
        print(f"  {key}: {value}")

    print("\nUI控件模块诊断完成！")