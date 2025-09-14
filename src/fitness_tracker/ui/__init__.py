"""
AI智能减脂监控系统 - UI模块包初始化系统
文件位置: src/fitness_tracker/ui/__init__.py

功能特性:
- UI模块的统一导出接口
- PyQt6应用程序生命周期管理
- 苹果风格主题系统自动加载
- 窗口管理器和路由系统
- UI组件注册和依赖注入
- 国际化和本地化支持
- 无障碍功能和可访问性
- UI性能监控和优化
- 事件系统和信号管理
- 动画系统和过渡效果
- 快捷键和手势支持
- UI状态管理和持久化
- 响应式布局系统
- 主题切换和自定义
"""

import sys
import os
import logging
import weakref
import threading
import time
from pathlib import Path
from typing import Dict, List, Any, Optional, Union, Callable, Type, TypeVar
from dataclasses import dataclass, field
from enum import Enum, auto
from datetime import datetime
import json

# PyQt6 导入
try:
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QDialog, QMessageBox,
        QSystemTrayIcon, QMenu, QSplashScreen, QProgressBar, QLabel
    )
    from PyQt6.QtCore import (
        QObject, QThread, QTimer, QSettings, QTranslator, QLocale,
        QEvent, QEventLoop, QPropertyAnimation, QEasingCurve,
        pyqtSignal, pyqtSlot, QRect, QSize, QPoint, QUrl
    )
    from PyQt6.QtGui import (
        QPixmap, QIcon, QFont, QFontDatabase, QPalette, QColor,
        QKeySequence, QShortcut, QAction, QGuiApplication, QScreen
    )
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError as e:
    print(f"Error importing PyQt6: {e}")
    sys.exit(1)

# 导入核心模块
try:
    from ..core import (
        settings, FitnessTrackerException, UIError, get_settings,
        ThemeConstants, AppConstants, ExceptionSeverity
    )
except ImportError:
    from fitness_tracker.core import (
        settings, FitnessTrackerException, UIError, get_settings,
        ThemeConstants, AppConstants, ExceptionSeverity
    )

# 版本和元数据
__version__ = "1.0.0"
__author__ = "AI Fitness Lab UI Team"
__description__ = "AI智能减脂监控系统用户界面模块"

# 导出的公共接口
__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    "__description__",

    # 应用程序管理
    "FitnessTrackerApp",
    "get_app",
    "initialize_ui",
    "cleanup_ui",
    "restart_app",

    # 窗口管理
    "WindowManager",
    "get_window_manager",
    "register_window",
    "show_window",
    "close_window",
    "get_window",

    # 主题系统
    "ThemeManager",
    "get_theme_manager",
    "apply_theme",
    "switch_theme",
    "get_current_theme",

    # UI组件
    "UIComponent",
    "register_component",
    "create_component",
    "get_component",

    # 事件系统
    "UIEventManager",
    "emit_ui_event",
    "subscribe_ui_event",
    "unsubscribe_ui_event",

    # 国际化
    "I18nManager",
    "translate",
    "set_language",
    "get_language",

    # 快捷方式
    "ShortcutManager",
    "register_shortcut",
    "unregister_shortcut",

    # 动画系统
    "AnimationManager",
    "create_animation",
    "play_animation",
    "stop_animation",

    # UI工具
    "show_message",
    "show_error",
    "show_warning",
    "show_info",
    "show_question",
    "show_loading",
    "hide_loading",

    # 便利函数
    "center_window",
    "save_window_state",
    "restore_window_state",
    "screenshot_window",
    "get_screen_info",
]

# 模块级别的全局变量
_app_instance = None
_window_manager = None
_theme_manager = None
_i18n_manager = None
_event_manager = None
_shortcut_manager = None
_animation_manager = None
_ui_logger = None
_splash_screen = None
_loading_dialog = None

# 线程锁
_ui_lock = threading.Lock()


# ================================
# 枚举定义
# ================================

class WindowType(Enum):
    """窗口类型枚举"""
    MAIN = auto()
    DIALOG = auto()
    SPLASH = auto()
    FLOATING = auto()
    MODAL = auto()
    TOOL = auto()


class AnimationType(Enum):
    """动画类型枚举"""
    FADE_IN = auto()
    FADE_OUT = auto()
    SLIDE_IN = auto()
    SLIDE_OUT = auto()
    SCALE_IN = auto()
    SCALE_OUT = auto()
    BOUNCE = auto()
    ELASTIC = auto()


class MessageType(Enum):
    """消息类型枚举"""
    INFO = auto()
    WARNING = auto()
    ERROR = auto()
    QUESTION = auto()
    SUCCESS = auto()


# ================================
# 数据类定义
# ================================

@dataclass
class WindowInfo:
    """窗口信息"""
    widget: QWidget
    window_type: WindowType
    is_visible: bool = False
    created_at: datetime = field(default_factory=datetime.now)
    last_shown: Optional[datetime] = None
    properties: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UIComponent:
    """UI组件信息"""
    name: str
    component_class: Type[QWidget]
    dependencies: List[str] = field(default_factory=list)
    singleton: bool = False
    instance: Optional[QWidget] = None
    created_at: Optional[datetime] = None


@dataclass
class ThemeInfo:
    """主题信息"""
    name: str
    display_name: str
    style_sheet: str
    colors: Dict[str, str]
    fonts: Dict[str, QFont]
    is_dark: bool = False
    author: str = ""
    version: str = "1.0.0"


# ================================
# 应用程序管理器
# ================================

class FitnessTrackerApp(QApplication):
    """
    健身追踪应用程序主类

    继承自QApplication，提供应用程序生命周期管理
    """

    # 自定义信号
    theme_changed = pyqtSignal(str)  # 主题更改
    language_changed = pyqtSignal(str)  # 语言更改
    window_created = pyqtSignal(str, QWidget)  # 窗口创建
    window_closed = pyqtSignal(str)  # 窗口关闭
    app_error = pyqtSignal(Exception)  # 应用程序错误

    def __init__(self, argv: List[str]):
        super().__init__(argv)

        self._setup_app_properties()
        self._setup_error_handling()
        self._setup_event_handling()
        self._setup_system_tray()

        # 应用程序状态
        self._is_initialized = False
        self._startup_time = datetime.now()
        self._main_window = None

        global _ui_logger
        _ui_logger = logging.getLogger("fitness_tracker.ui")
        _ui_logger.info("FitnessTrackerApp 实例创建完成")

    def _setup_app_properties(self):
        """设置应用程序属性"""
        self.setApplicationName(AppConstants.APP_NAME)
        self.setApplicationVersion(__version__)
        self.setOrganizationName(AppConstants.COMPANY_NAME)
        self.setOrganizationDomain("fitness-ai-lab.com")

        # 设置应用程序图标
        icon_path = Path(__file__).parent.parent.parent.parent / "resources" / "icons" / "app_icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        # 设置字体
        self._setup_fonts()

        # 高DPI支持
        self.setAttribute(88)  # Qt.AA_EnableHighDpiScaling
        self.setHighDpiScaleFactorRoundingPolicy(1)  # Qt.HighDpiScaleFactorRoundingPolicy.PassThrough

    def _setup_fonts(self):
        """设置应用程序字体"""
        # 加载自定义字体
        font_db = QFontDatabase()
        fonts_dir = Path(__file__).parent.parent.parent.parent / "resources" / "fonts"

        if fonts_dir.exists():
            for font_file in fonts_dir.glob("*.ttf"):
                font_id = font_db.addApplicationFont(str(font_file))
                if font_id != -1:
                    font_families = font_db.applicationFontFamilies(font_id)
                    _ui_logger.debug(f"加载字体: {font_families}")

        # 设置默认字体
        system_font = settings.get_system_font()
        self.setFont(system_font)

    def _setup_error_handling(self):
        """设置错误处理"""
        # 连接应用程序错误信号
        self.app_error.connect(self._handle_app_error)

        # 设置全局异常处理器
        sys.excepthook = self._global_exception_handler

    def _setup_event_handling(self):
        """设置事件处理"""
        # 安装事件过滤器
        self.installEventFilter(self)

        # 连接应用程序状态变化信号
        self.aboutToQuit.connect(self._on_about_to_quit)
        self.focusChanged.connect(self._on_focus_changed)

    def _setup_system_tray(self):
        """设置系统托盘"""
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon = QSystemTrayIcon(self)

            # 设置托盘图标
            icon_path = Path(__file__).parent.parent.parent.parent / "resources" / "icons" / "app_icon.ico"
            if icon_path.exists():
                self.tray_icon.setIcon(QIcon(str(icon_path)))

            # 创建托盘菜单
            tray_menu = QMenu()

            show_action = QAction("显示主界面", self)
            show_action.triggered.connect(self._show_main_window)
            tray_menu.addAction(show_action)

            tray_menu.addSeparator()

            quit_action = QAction("退出", self)
            quit_action.triggered.connect(self.quit)
            tray_menu.addAction(quit_action)

            self.tray_icon.setContextMenu(tray_menu)
            self.tray_icon.setToolTip(AppConstants.APP_NAME)

            # 连接托盘图标信号
            self.tray_icon.activated.connect(self._on_tray_activated)
        else:
            self.tray_icon = None
            _ui_logger.warning("系统托盘不可用")

    def initialize(self) -> bool:
        """
        初始化应用程序

        Returns:
            初始化是否成功
        """
        try:
            _ui_logger.info("开始初始化UI应用程序...")

            # 显示启动画面
            self._show_splash_screen()

            # 初始化各个管理器
            self._initialize_managers()

            # 加载主题
            self._load_initial_theme()

            # 加载语言
            self._load_initial_language()

            # 注册内置组件
            self._register_builtin_components()

            # 设置快捷键
            self._setup_global_shortcuts()

            # 标记初始化完成
            self._is_initialized = True

            # 隐藏启动画面
            self._hide_splash_screen()

            initialization_time = (datetime.now() - self._startup_time).total_seconds()
            _ui_logger.info(f"UI应用程序初始化完成 (耗时: {initialization_time:.3f}秒)")

            return True

        except Exception as e:
            _ui_logger.error(f"UI应用程序初始化失败: {e}", exc_info=True)
            self._hide_splash_screen()
            return False

    def _show_splash_screen(self):
        """显示启动画面"""
        global _splash_screen

        splash_image_path = Path(__file__).parent.parent.parent.parent / "resources" / "icons" / "splash.png"

        if splash_image_path.exists():
            pixmap = QPixmap(str(splash_image_path))
        else:
            # 创建简单的启动画面
            pixmap = QPixmap(400, 300)
            pixmap.fill(QColor("#007AFF"))  # 苹果蓝色

        _splash_screen = QSplashScreen(pixmap)
        _splash_screen.show()

        # 显示加载信息
        _splash_screen.showMessage(
            "正在初始化 AI智能减脂监控系统...",
            alignment=130,  # Qt.AlignBottom | Qt.AlignCenter
            color=QColor("white")
        )

        self.processEvents()  # 处理事件以显示启动画面

    def _hide_splash_screen(self):
        """隐藏启动画面"""
        global _splash_screen

        if _splash_screen:
            _splash_screen.close()
            _splash_screen = None

    def _initialize_managers(self):
        """初始化各个管理器"""
        global _window_manager, _theme_manager, _i18n_manager
        global _event_manager, _shortcut_manager, _animation_manager

        _window_manager = WindowManager()
        _theme_manager = ThemeManager()
        _i18n_manager = I18nManager()
        _event_manager = UIEventManager()
        _shortcut_manager = ShortcutManager()
        _animation_manager = AnimationManager()

        _ui_logger.debug("UI管理器初始化完成")

    def _load_initial_theme(self):
        """加载初始主题"""
        theme_name = settings.theme_mode.value
        if _theme_manager:
            _theme_manager.apply_theme(theme_name)

    def _load_initial_language(self):
        """加载初始语言"""
        language = getattr(settings, 'language', 'zh_CN')
        if _i18n_manager:
            _i18n_manager.set_language(language)

    def _register_builtin_components(self):
        """注册内置组件"""
        if _window_manager:
            # 这里可以注册内置的UI组件
            pass

    def _setup_global_shortcuts(self):
        """设置全局快捷键"""
        if _shortcut_manager:
            # 设置全局快捷键
            _shortcut_manager.register_shortcut(
                "toggle_main_window",
                QKeySequence("Ctrl+Shift+F"),
                self._toggle_main_window
            )

            _shortcut_manager.register_shortcut(
                "quick_add_data",
                QKeySequence("Ctrl+N"),
                self._quick_add_data
            )

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """全局事件过滤器"""
        # 可以在这里处理全局事件
        return super().eventFilter(obj, event)

    def _global_exception_handler(self, exc_type, exc_value, exc_traceback):
        """全局异常处理器"""
        import traceback

        error_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        _ui_logger.error(f"未处理的异常: {error_msg}")

        # 发出错误信号
        if isinstance(exc_value, Exception):
            self.app_error.emit(exc_value)

    @pyqtSlot(Exception)
    def _handle_app_error(self, error: Exception):
        """处理应用程序错误"""
        error_dialog = QMessageBox()
        error_dialog.setIcon(QMessageBox.Icon.Critical)
        error_dialog.setWindowTitle("应用程序错误")
        error_dialog.setText("应用程序遇到了未预期的错误")
        error_dialog.setDetailedText(str(error))
        error_dialog.addButton("重启应用", QMessageBox.ButtonRole.AcceptRole)
        error_dialog.addButton("继续运行", QMessageBox.ButtonRole.RejectRole)
        error_dialog.addButton("退出", QMessageBox.ButtonRole.DestructiveRole)

        result = error_dialog.exec()

        if result == 0:  # 重启应用
            self.restart()
        elif result == 2:  # 退出
            self.quit()

    @pyqtSlot()
    def _on_about_to_quit(self):
        """应用程序即将退出"""
        _ui_logger.info("应用程序即将退出")

        # 保存窗口状态
        if _window_manager:
            _window_manager.save_all_window_states()

        # 清理资源
        cleanup_ui()

    @pyqtSlot(QWidget, QWidget)
    def _on_focus_changed(self, old: QWidget, new: QWidget):
        """焦点改变处理"""
        if _event_manager:
            _event_manager.emit_event("focus_changed", {
                "old_widget": old,
                "new_widget": new
            })

    @pyqtSlot(QSystemTrayIcon.ActivationReason)
    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason):
        """系统托盘激活处理"""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_main_window()

    def _show_main_window(self):
        """显示主窗口"""
        if self._main_window:
            self._main_window.show()
            self._main_window.raise_()
            self._main_window.activateWindow()

    def _toggle_main_window(self):
        """切换主窗口显示状态"""
        if self._main_window:
            if self._main_window.isVisible():
                self._main_window.hide()
            else:
                self._show_main_window()

    def _quick_add_data(self):
        """快速添加数据"""
        if _event_manager:
            _event_manager.emit_event("quick_add_data", {})

    def set_main_window(self, window: QMainWindow):
        """设置主窗口"""
        self._main_window = window

        if _window_manager:
            _window_manager.register_window("main", window, WindowType.MAIN)

    def show_system_tray(self, show: bool = True):
        """显示/隐藏系统托盘图标"""
        if self.tray_icon:
            if show:
                self.tray_icon.show()
            else:
                self.tray_icon.hide()

    def restart(self):
        """重启应用程序"""
        _ui_logger.info("重启应用程序")

        # 保存状态
        if _window_manager:
            _window_manager.save_all_window_states()

        # 重启
        self.quit()
        os.execl(sys.executable, sys.executable, *sys.argv)

    def is_initialized(self) -> bool:
        """检查应用程序是否已初始化"""
        return self._is_initialized


# ================================
# 窗口管理器
# ================================

class WindowManager(QObject):
    """窗口管理器"""

    window_registered = pyqtSignal(str, QWidget)
    window_shown = pyqtSignal(str, QWidget)
    window_hidden = pyqtSignal(str, QWidget)
    window_closed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._windows: Dict[str, WindowInfo] = {}
        self._window_states = QSettings("FitnessTracker", "WindowStates")

        _ui_logger.debug("WindowManager 初始化完成")

    def register_window(
        self,
        name: str,
        widget: QWidget,
        window_type: WindowType = WindowType.DIALOG,
        properties: Optional[Dict[str, Any]] = None
    ):
        """
        注册窗口

        Args:
            name: 窗口名称
            widget: 窗口部件
            window_type: 窗口类型
            properties: 窗口属性
        """
        if name in self._windows:
            _ui_logger.warning(f"窗口 '{name}' 已存在，将被替换")

        window_info = WindowInfo(
            widget=widget,
            window_type=window_type,
            properties=properties or {}
        )

        self._windows[name] = window_info

        # 连接窗口信号
        if hasattr(widget, 'destroyed'):
            widget.destroyed.connect(lambda: self._on_window_destroyed(name))

        self.window_registered.emit(name, widget)
        _ui_logger.debug(f"窗口 '{name}' 注册成功")

    def unregister_window(self, name: str):
        """注销窗口"""
        if name in self._windows:
            del self._windows[name]
            _ui_logger.debug(f"窗口 '{name}' 注销成功")

    def get_window(self, name: str) -> Optional[QWidget]:
        """获取窗口实例"""
        window_info = self._windows.get(name)
        return window_info.widget if window_info else None

    def show_window(self, name: str, **kwargs) -> bool:
        """
        显示窗口

        Args:
            name: 窗口名称
            **kwargs: 传递给窗口的参数

        Returns:
            是否成功显示
        """
        window_info = self._windows.get(name)
        if not window_info:
            _ui_logger.error(f"窗口 '{name}' 不存在")
            return False

        try:
            widget = window_info.widget

            # 应用参数
            for key, value in kwargs.items():
                if hasattr(widget, key):
                    setattr(widget, key, value)

            # 恢复窗口状态
            self.restore_window_state(name)

            # 显示窗口
            widget.show()
            widget.raise_()
            widget.activateWindow()

            # 更新状态
            window_info.is_visible = True
            window_info.last_shown = datetime.now()

            self.window_shown.emit(name, widget)
            _ui_logger.debug(f"窗口 '{name}' 显示成功")

            return True

        except Exception as e:
            _ui_logger.error(f"显示窗口 '{name}' 失败: {e}")
            return False

    def hide_window(self, name: str):
        """隐藏窗口"""
        window_info = self._windows.get(name)
        if window_info and window_info.is_visible:
            window_info.widget.hide()
            window_info.is_visible = False
            self.window_hidden.emit(name, window_info.widget)

    def close_window(self, name: str):
        """关闭窗口"""
        window_info = self._windows.get(name)
        if window_info:
            # 保存窗口状态
            self.save_window_state(name)

            # 关闭窗口
            window_info.widget.close()
            window_info.is_visible = False

            self.window_closed.emit(name)

    def center_window(self, name: str, screen_index: int = 0):
        """居中显示窗口"""
        window_info = self._windows.get(name)
        if not window_info:
            return

        widget = window_info.widget

        # 获取屏幕几何信息
        screen = QGuiApplication.screens()[screen_index]
        screen_geometry = screen.availableGeometry()

        # 计算居中位置
        window_geometry = widget.geometry()
        x = (screen_geometry.width() - window_geometry.width()) // 2
        y = (screen_geometry.height() - window_geometry.height()) // 2

        widget.move(screen_geometry.x() + x, screen_geometry.y() + y)

    def save_window_state(self, name: str):
        """保存窗口状态"""
        window_info = self._windows.get(name)
        if not window_info:
            return

        widget = window_info.widget

        state_data = {
            "geometry": widget.geometry().getRect(),
            "is_maximized": widget.isMaximized(),
            "is_visible": widget.isVisible()
        }

        # 如果是QMainWindow，保存更多状态
        if isinstance(widget, QMainWindow):
            state_data["window_state"] = widget.saveState().data().hex()

        self._window_states.setValue(f"window_{name}", state_data)
        _ui_logger.debug(f"窗口 '{name}' 状态已保存")

    def restore_window_state(self, name: str):
        """恢复窗口状态"""
        window_info = self._windows.get(name)
        if not window_info:
            return

        state_data = self._window_states.value(f"window_{name}")
        if not state_data:
            return

        widget = window_info.widget

        try:
            # 恢复几何信息
            if "geometry" in state_data:
                rect = QRect(*state_data["geometry"])
                widget.setGeometry(rect)

            # 恢复最大化状态
            if state_data.get("is_maximized", False):
                widget.showMaximized()

            # 恢复QMainWindow状态
            if isinstance(widget, QMainWindow) and "window_state" in state_data:
                window_state = bytes.fromhex(state_data["window_state"])
                widget.restoreState(window_state)

            _ui_logger.debug(f"窗口 '{name}' 状态已恢复")

        except Exception as e:
            _ui_logger.error(f"恢复窗口 '{name}' 状态失败: {e}")

    def save_all_window_states(self):
        """保存所有窗口状态"""
        for name in self._windows:
            self.save_window_state(name)

    def get_window_list(self) -> List[str]:
        """获取窗口列表"""
        return list(self._windows.keys())

    def get_visible_windows(self) -> List[str]:
        """获取可见窗口列表"""
        return [
            name for name, info in self._windows.items()
            if info.is_visible
        ]

    def _on_window_destroyed(self, name: str):
        """窗口被销毁时的处理"""
        if name in self._windows:
            self.save_window_state(name)
            del self._windows[name]
            _ui_logger.debug(f"窗口 '{name}' 已被销毁并清理")


# ================================
# 主题管理器
# ================================

class ThemeManager(QObject):
    """主题管理器"""

    theme_changed = pyqtSignal(str)
    theme_loaded = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._themes: Dict[str, ThemeInfo] = {}
        self._current_theme = None

        # 加载内置主题
        self._load_builtin_themes()

        _ui_logger.debug("ThemeManager 初始化完成")

    def _load_builtin_themes(self):
        """加载内置主题"""
        # 导入主题样式
        try:
            from .styles import AppleTheme, Colors, Fonts

            # 浅色主题
            light_theme = ThemeInfo(
                name="light",
                display_name="浅色模式",
                style_sheet=AppleTheme.get_light_theme_stylesheet(),
                colors=Colors.LIGHT_COLORS,
                fonts={
                    "default": Fonts.get_system_font(),
                    "title": Fonts.get_title_font(),
                    "body": Fonts.get_body_font()
                },
                is_dark=False,
                author="AI Fitness Lab",
                version="1.0.0"
            )

            # 深色主题
            dark_theme = ThemeInfo(
                name="dark",
                display_name="深色模式",
                style_sheet=AppleTheme.get_dark_theme_stylesheet(),
                colors=Colors.DARK_COLORS,
                fonts={
                    "default": Fonts.get_system_font(),
                    "title": Fonts.get_title_font(),
                    "body": Fonts.get_body_font()
                },
                is_dark=True,
                author="AI Fitness Lab",
                version="1.0.0"
            )

            self._themes["light"] = light_theme
            self._themes["dark"] = dark_theme

            _ui_logger.debug("内置主题加载完成")

        except ImportError as e:
            _ui_logger.error(f"加载内置主题失败: {e}")

    def apply_theme(self, theme_name: str) -> bool:
        """
        应用主题

        Args:
            theme_name: 主题名称

        Returns:
            是否成功应用
        """
        theme = self._themes.get(theme_name)
        if not theme:
            _ui_logger.error(f"主题 '{theme_name}' 不存在")
            return False

        try:
            app = get_app()
            if app:
                # 应用样式表
                app.setStyleSheet(theme.style_sheet)

                # 设置调色板（如果需要）
                self._apply_color_palette(theme)

                # 更新当前主题
                self._current_theme = theme_name

                # 发出信号
                self.theme_changed.emit(theme_name)

                _ui_logger.info(f"主题 '{theme_name}' 应用成功")
                return True

        except Exception as e:
            _ui_logger.error(f"应用主题 '{theme_name}' 失败: {e}")
            return False

    def _apply_color_palette(self, theme: ThemeInfo):
        """应用颜色调色板"""
        app = get_app()
        if not app:
            return

        palette = app.palette()

        # 根据主题颜色设置调色板
        if theme.is_dark:
            palette.setColor(QPalette.ColorRole.Window, QColor(theme.colors.get("background", "#1C1C1E")))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(theme.colors.get("text", "#FFFFFF")))
        else:
            palette.setColor(QPalette.ColorRole.Window, QColor(theme.colors.get("background", "#FFFFFF")))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(theme.colors.get("text", "#000000")))

        app.setPalette(palette)

    def get_current_theme(self) -> Optional[str]:
        """获取当前主题名称"""
        return self._current_theme

    def get_theme_info(self, theme_name: str) -> Optional[ThemeInfo]:
        """获取主题信息"""
        return self._themes.get(theme_name)

    def get_available_themes(self) -> List[str]:
        """获取可用主题列表"""
        return list(self._themes.keys())

    def register_theme(self, theme: ThemeInfo):
        """注册自定义主题"""
        self._themes[theme.name] = theme
        _ui_logger.debug(f"主题 '{theme.name}' 注册成功")

    def switch_theme(self) -> str:
        """切换主题（浅色/深色）"""
        current = self._current_theme

        if current == "light":
            new_theme = "dark"
        else:
            new_theme = "light"

        if self.apply_theme(new_theme):
            return new_theme
        else:
            return current


# ================================
# 国际化管理器
# ================================

class I18nManager(QObject):
    """国际化管理器"""

    language_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._translators: Dict[str, QTranslator] = {}
        self._current_language = None

        # 初始化支持的语言
        self._supported_languages = {
            "zh_CN": "简体中文",
            "zh_TW": "繁體中文",
            "en_US": "English",
            "ja_JP": "日本語",
            "ko_KR": "한국어"
        }

        _ui_logger.debug("I18nManager 初始化完成")

    def set_language(self, language: str) -> bool:
        """
        设置语言

        Args:
            language: 语言代码

        Returns:
            是否成功设置
        """
        if language not in self._supported_languages:
            _ui_logger.error(f"不支持的语言: {language}")
            return False

        app = get_app()
        if not app:
            return False

        try:
            # 移除当前翻译器
            if self._current_language and self._current_language in self._translators:
                app.removeTranslator(self._translators[self._current_language])

            # 加载新的翻译器
            translator = QTranslator()

            # 尝试加载翻译文件
            translations_dir = Path(__file__).parent.parent.parent.parent / "resources" / "translations"
            translation_file = translations_dir / f"fitness_tracker_{language}.qm"

            if translation_file.exists():
                if translator.load(str(translation_file)):
                    app.installTranslator(translator)
                    self._translators[language] = translator
                    _ui_logger.debug(f"翻译文件加载成功: {translation_file}")
                else:
                    _ui_logger.warning(f"翻译文件加载失败: {translation_file}")
            else:
                _ui_logger.warning(f"翻译文件不存在: {translation_file}")

            # 设置Qt内置翻译
            qt_translator = QTranslator()
            qt_translations = QLocale(language).name()

            if qt_translator.load(f"qt_{qt_translations}",
                                 QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
                app.installTranslator(qt_translator)

            # 更新当前语言
            self._current_language = language

            # 发出信号
            self.language_changed.emit(language)

            _ui_logger.info(f"语言设置为: {self._supported_languages[language]}")
            return True

        except Exception as e:
            _ui_logger.error(f"设置语言失败: {e}")
            return False

    def get_current_language(self) -> Optional[str]:
        """获取当前语言"""
        return self._current_language

    def get_supported_languages(self) -> Dict[str, str]:
        """获取支持的语言列表"""
        return self._supported_languages.copy()

    def translate(self, text: str, context: str = None) -> str:
        """
        翻译文本

        Args:
            text: 要翻译的文本
            context: 上下文

        Returns:
            翻译后的文本
        """
        app = get_app()
        if not app:
            return text

        if context:
            return app.translate(context, text)
        else:
            return app.translate("", text)


# ================================
# 事件管理器
# ================================

class UIEventManager(QObject):
    """UI事件管理器"""

    def __init__(self):
        super().__init__()
        self._subscribers: Dict[str, List[Callable]] = {}

        _ui_logger.debug("UIEventManager 初始化完成")

    def subscribe(self, event_name: str, callback: Callable):
        """
        订阅事件

        Args:
            event_name: 事件名称
            callback: 回调函数
        """
        if event_name not in self._subscribers:
            self._subscribers[event_name] = []

        self._subscribers[event_name].append(callback)
        _ui_logger.debug(f"订阅事件: {event_name}")

    def unsubscribe(self, event_name: str, callback: Callable):
        """
        取消订阅事件

        Args:
            event_name: 事件名称
            callback: 回调函数
        """
        if event_name in self._subscribers:
            try:
                self._subscribers[event_name].remove(callback)
                _ui_logger.debug(f"取消订阅事件: {event_name}")
            except ValueError:
                pass

    def emit_event(self, event_name: str, data: Any = None):
        """
        发出事件

        Args:
            event_name: 事件名称
            data: 事件数据
        """
        if event_name in self._subscribers:
            for callback in self._subscribers[event_name]:
                try:
                    callback(data)
                except Exception as e:
                    _ui_logger.error(f"事件回调执行失败: {e}")

    def get_subscribers(self, event_name: str) -> List[Callable]:
        """获取事件订阅者列表"""
        return self._subscribers.get(event_name, []).copy()


# ================================
# 快捷键管理器
# ================================

class ShortcutManager(QObject):
    """快捷键管理器"""

    def __init__(self):
        super().__init__()
        self._shortcuts: Dict[str, QShortcut] = {}

        _ui_logger.debug("ShortcutManager 初始化完成")

    def register_shortcut(
        self,
        name: str,
        key_sequence: QKeySequence,
        callback: Callable,
        context: QWidget = None
    ):
        """
        注册快捷键

        Args:
            name: 快捷键名称
            key_sequence: 按键序列
            callback: 回调函数
            context: 上下文部件
        """
        if name in self._shortcuts:
            self.unregister_shortcut(name)

        shortcut = QShortcut(key_sequence, context or get_app())
        shortcut.activated.connect(callback)

        self._shortcuts[name] = shortcut
        _ui_logger.debug(f"快捷键注册成功: {name} -> {key_sequence.toString()}")

    def unregister_shortcut(self, name: str):
        """注销快捷键"""
        if name in self._shortcuts:
            self._shortcuts[name].deleteLater()
            del self._shortcuts[name]
            _ui_logger.debug(f"快捷键注销成功: {name}")

    def get_shortcut(self, name: str) -> Optional[QShortcut]:
        """获取快捷键对象"""
        return self._shortcuts.get(name)

    def list_shortcuts(self) -> Dict[str, str]:
        """列出所有快捷键"""
        return {
            name: shortcut.key().toString()
            for name, shortcut in self._shortcuts.items()
        }


# ================================
# 动画管理器
# ================================

class AnimationManager(QObject):
    """动画管理器"""

    def __init__(self):
        super().__init__()
        self._animations: Dict[str, QPropertyAnimation] = {}

        _ui_logger.debug("AnimationManager 初始化完成")

    def create_animation(
        self,
        name: str,
        target: QObject,
        property_name: str,
        start_value: Any,
        end_value: Any,
        duration: int = 250,
        easing_curve: QEasingCurve.Type = QEasingCurve.Type.OutCubic
    ) -> QPropertyAnimation:
        """
        创建动画

        Args:
            name: 动画名称
            target: 目标对象
            property_name: 属性名称
            start_value: 开始值
            end_value: 结束值
            duration: 持续时间（毫秒）
            easing_curve: 缓动曲线

        Returns:
            动画对象
        """
        animation = QPropertyAnimation(target, property_name.encode())
        animation.setStartValue(start_value)
        animation.setEndValue(end_value)
        animation.setDuration(duration)
        animation.setEasingCurve(easing_curve)

        self._animations[name] = animation

        _ui_logger.debug(f"动画创建成功: {name}")
        return animation

    def play_animation(self, name: str):
        """播放动画"""
        animation = self._animations.get(name)
        if animation:
            animation.start()
            _ui_logger.debug(f"播放动画: {name}")

    def stop_animation(self, name: str):
        """停止动画"""
        animation = self._animations.get(name)
        if animation:
            animation.stop()
            _ui_logger.debug(f"停止动画: {name}")

    def remove_animation(self, name: str):
        """移除动画"""
        if name in self._animations:
            self._animations[name].deleteLater()
            del self._animations[name]
            _ui_logger.debug(f"移除动画: {name}")


# ================================
# 全局函数
# ================================

def get_app() -> Optional[FitnessTrackerApp]:
    """获取应用程序实例"""
    global _app_instance
    return _app_instance


def initialize_ui(argv: List[str] = None) -> FitnessTrackerApp:
    """
    初始化UI系统

    Args:
        argv: 命令行参数

    Returns:
        应用程序实例
    """
    global _app_instance, _ui_logger

    with _ui_lock:
        if _app_instance is not None:
            _ui_logger.warning("UI系统已经初始化")
            return _app_instance

        if argv is None:
            argv = sys.argv

        # 创建应用程序实例
        _app_instance = FitnessTrackerApp(argv)

        # 初始化应用程序
        if not _app_instance.initialize():
            raise UIError("UI系统初始化失败", severity=ExceptionSeverity.CRITICAL)

        _ui_logger.info("UI系统初始化完成")
        return _app_instance


def cleanup_ui():
    """清理UI系统"""
    global _app_instance, _window_manager, _theme_manager, _i18n_manager
    global _event_manager, _shortcut_manager, _animation_manager

    with _ui_lock:
        _ui_logger.info("开始清理UI系统")

        # 清理各个管理器
        managers = [
            _window_manager, _theme_manager, _i18n_manager,
            _event_manager, _shortcut_manager, _animation_manager
        ]

        for manager in managers:
            if manager:
                manager.deleteLater()

        # 清理全局变量
        _window_manager = None
        _theme_manager = None
        _i18n_manager = None
        _event_manager = None
        _shortcut_manager = None
        _animation_manager = None

        _ui_logger.info("UI系统清理完成")


def restart_app():
    """重启应用程序"""
    app = get_app()
    if app:
        app.restart()


def get_window_manager() -> Optional[WindowManager]:
    """获取窗口管理器"""
    return _window_manager


def get_theme_manager() -> Optional[ThemeManager]:
    """获取主题管理器"""
    return _theme_manager


def register_window(name: str, widget: QWidget, window_type: WindowType = WindowType.DIALOG):
    """注册窗口"""
    if _window_manager:
        _window_manager.register_window(name, widget, window_type)


def show_window(name: str, **kwargs) -> bool:
    """显示窗口"""
    if _window_manager:
        return _window_manager.show_window(name, **kwargs)
    return False


def close_window(name: str):
    """关闭窗口"""
    if _window_manager:
        _window_manager.close_window(name)


def get_window(name: str) -> Optional[QWidget]:
    """获取窗口实例"""
    if _window_manager:
        return _window_manager.get_window(name)
    return None


def apply_theme(theme_name: str) -> bool:
    """应用主题"""
    if _theme_manager:
        return _theme_manager.apply_theme(theme_name)
    return False


def switch_theme() -> Optional[str]:
    """切换主题"""
    if _theme_manager:
        return _theme_manager.switch_theme()
    return None


def get_current_theme() -> Optional[str]:
    """获取当前主题"""
    if _theme_manager:
        return _theme_manager.get_current_theme()
    return None


def translate(text: str, context: str = None) -> str:
    """翻译文本"""
    if _i18n_manager:
        return _i18n_manager.translate(text, context)
    return text


def set_language(language: str) -> bool:
    """设置语言"""
    if _i18n_manager:
        return _i18n_manager.set_language(language)
    return False


def get_language() -> Optional[str]:
    """获取当前语言"""
    if _i18n_manager:
        return _i18n_manager.get_current_language()
    return None


def emit_ui_event(event_name: str, data: Any = None):
    """发出UI事件"""
    if _event_manager:
        _event_manager.emit_event(event_name, data)


def subscribe_ui_event(event_name: str, callback: Callable):
    """订阅UI事件"""
    if _event_manager:
        _event_manager.subscribe(event_name, callback)


def unsubscribe_ui_event(event_name: str, callback: Callable):
    """取消订阅UI事件"""
    if _event_manager:
        _event_manager.unsubscribe(event_name, callback)


def register_shortcut(name: str, key_sequence: QKeySequence, callback: Callable):
    """注册快捷键"""
    if _shortcut_manager:
        _shortcut_manager.register_shortcut(name, key_sequence, callback)


def unregister_shortcut(name: str):
    """注销快捷键"""
    if _shortcut_manager:
        _shortcut_manager.unregister_shortcut(name)


def create_animation(
    name: str,
    target: QObject,
    property_name: str,
    start_value: Any,
    end_value: Any,
    duration: int = 250
) -> Optional[QPropertyAnimation]:
    """创建动画"""
    if _animation_manager:
        return _animation_manager.create_animation(
            name, target, property_name, start_value, end_value, duration
        )
    return None


def play_animation(name: str):
    """播放动画"""
    if _animation_manager:
        _animation_manager.play_animation(name)


def stop_animation(name: str):
    """停止动画"""
    if _animation_manager:
        _animation_manager.stop_animation(name)


# ================================
# UI工具函数
# ================================

def show_message(
    title: str,
    message: str,
    message_type: MessageType = MessageType.INFO,
    parent: QWidget = None
) -> int:
    """显示消息对话框"""
    msg_box = QMessageBox(parent)
    msg_box.setWindowTitle(title)
    msg_box.setText(message)

    if message_type == MessageType.INFO:
        msg_box.setIcon(QMessageBox.Icon.Information)
    elif message_type == MessageType.WARNING:
        msg_box.setIcon(QMessageBox.Icon.Warning)
    elif message_type == MessageType.ERROR:
        msg_box.setIcon(QMessageBox.Icon.Critical)
    elif message_type == MessageType.QUESTION:
        msg_box.setIcon(QMessageBox.Icon.Question)
        msg_box.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

    return msg_box.exec()


def show_error(message: str, title: str = "错误", parent: QWidget = None) -> int:
    """显示错误消息"""
    return show_message(title, message, MessageType.ERROR, parent)


def show_warning(message: str, title: str = "警告", parent: QWidget = None) -> int:
    """显示警告消息"""
    return show_message(title, message, MessageType.WARNING, parent)


def show_info(message: str, title: str = "信息", parent: QWidget = None) -> int:
    """显示信息消息"""
    return show_message(title, message, MessageType.INFO, parent)


def show_question(message: str, title: str = "确认", parent: QWidget = None) -> int:
    """显示询问消息"""
    return show_message(title, message, MessageType.QUESTION, parent)


def show_loading(message: str = "正在加载...", parent: QWidget = None):
    """显示加载对话框"""
    global _loading_dialog

    if _loading_dialog:
        _loading_dialog.close()

    from PyQt6.QtWidgets import QProgressDialog
    from PyQt6.QtCore import Qt

    _loading_dialog = QProgressDialog(message, None, 0, 0, parent)
    _loading_dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
    _loading_dialog.setWindowFlags(
        _loading_dialog.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint
    )
    _loading_dialog.show()


def hide_loading():
    """隐藏加载对话框"""
    global _loading_dialog

    if _loading_dialog:
        _loading_dialog.close()
        _loading_dialog = None


def center_window(widget: QWidget, screen_index: int = 0):
    """居中显示窗口"""
    screen = QGuiApplication.screens()[screen_index]
    screen_geometry = screen.availableGeometry()

    window_geometry = widget.geometry()
    x = (screen_geometry.width() - window_geometry.width()) // 2
    y = (screen_geometry.height() - window_geometry.height()) // 2

    widget.move(screen_geometry.x() + x, screen_geometry.y() + y)


def save_window_state(widget: QWidget, name: str):
    """保存窗口状态"""
    if _window_manager:
        _window_manager.save_window_state(name)


def restore_window_state(widget: QWidget, name: str):
    """恢复窗口状态"""
    if _window_manager:
        _window_manager.restore_window_state(name)


def screenshot_window(widget: QWidget, file_path: str = None) -> QPixmap:
    """截取窗口截图"""
    pixmap = widget.grab()

    if file_path:
        pixmap.save(file_path)

    return pixmap


def get_screen_info() -> Dict[str, Any]:
    """获取屏幕信息"""
    screens = QGuiApplication.screens()

    info = {
        "count": len(screens),
        "primary": 0,
        "screens": []
    }

    for i, screen in enumerate(screens):
        screen_info = {
            "index": i,
            "name": screen.name(),
            "geometry": screen.geometry().getRect(),
            "available_geometry": screen.availableGeometry().getRect(),
            "physical_size": screen.physicalSize().toTuple(),
            "logical_dpi": (screen.logicalDotsPerInchX(), screen.logicalDotsPerInchY()),
            "device_pixel_ratio": screen.devicePixelRatio()
        }

        info["screens"].append(screen_info)

        if screen == QGuiApplication.primaryScreen():
            info["primary"] = i

    return info


# ================================
# 组件系统
# ================================

class UIComponent:
    """UI组件基类"""
    pass


def register_component(
    name: str,
    component_class: Type[QWidget],
    dependencies: List[str] = None,
    singleton: bool = False
):
    """注册UI组件"""
    # 这里可以实现组件注册逻辑
    pass


def create_component(name: str, *args, **kwargs) -> Optional[QWidget]:
    """创建UI组件"""
    # 这里可以实现组件创建逻辑
    pass


def get_component(name: str) -> Optional[QWidget]:
    """获取UI组件"""
    # 这里可以实现组件获取逻辑
    pass


if __name__ == "__main__":
    # UI模块测试
    print("=== AI智能减脂监控系统 - UI模块测试 ===")
    print(f"版本: {__version__}")
    print(f"作者: {__author__}")
    print(f"描述: {__description__}")
    print()

    # 测试应用程序初始化
    try:
        app = initialize_ui()
        print("✓ UI系统初始化成功")

        # 测试主题管理
        theme_manager = get_theme_manager()
        if theme_manager:
            themes = theme_manager.get_available_themes()
            print(f"✓ 可用主题: {', '.join(themes)}")

        # 测试屏幕信息
        screen_info = get_screen_info()
        print(f"✓ 检测到 {screen_info['count']} 个屏幕")

        print("\nUI模块测试完成！")

    except Exception as e:
        print(f"✗ UI模块测试失败: {e}")

    finally:
        cleanup_ui()