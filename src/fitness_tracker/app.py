"""
AI智能减脂监控系统 - 应用程序主类
文件位置: src/fitness_tracker/app.py

功能特性:
- 应用程序生命周期管理
- 主窗口和UI组件协调
- 各模块的依赖注入和初始化
- 全局事件处理和消息总线
- 系统托盘和通知管理
- 插件和扩展系统
- 性能监控和诊断工具
- 异常处理和错误恢复
- 配置热更新和主题切换
- 数据同步和自动备份
- 内存管理和资源清理
- 多线程任务管理
"""

import sys
import os
import gc
import time
import threading
import signal
import traceback
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable, Union
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import logging
import json

# PyQt6 imports
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QSystemTrayIcon, QMenu, QMessageBox,
    QSplashScreen, QProgressBar, QLabel, QVBoxLayout, QWidget
)
from PyQt6.QtCore import (
    QObject, QThread, QTimer, QSettings, QMutex, QWaitCondition,
    pyqtSignal, pyqtSlot, QPropertyAnimation, QEasingCurve, QEvent
)
from PyQt6.QtGui import (
    QIcon, QPixmap, QFont, QPalette, QColor, QAction,
    QKeySequence, QShortcut
)

# 项目内部导入
from .core import (
    initialize_core, get_settings, FitnessTrackerException,
    DatabaseError, UIError, get_core_info, exception_handler
)
from .models import DatabaseManager, UserProfile
from .services import (
    DataService, CalculationService, AIService,
    NutritionService, ExportService
)
from .ai import AIModelManager
from .ui import MainWindow, ThemeManager
from .ui.widgets import NotificationManager
from .utils import (
    FileManager, SecurityManager, BackupManager,
    PerformanceMonitor, PluginManager
)


# ================================
# 应用程序状态和事件定义
# ================================

class AppState(Enum):
    """应用程序状态"""
    INITIALIZING = "initializing"
    LOADING = "loading"
    READY = "ready"
    RUNNING = "running"
    MINIMIZED = "minimized"
    BACKGROUND = "background"
    UPDATING = "updating"
    SHUTTING_DOWN = "shutting_down"
    ERROR = "error"


class AppEvent(Enum):
    """应用程序事件"""
    STATE_CHANGED = "state_changed"
    THEME_CHANGED = "theme_changed"
    CONFIG_UPDATED = "config_updated"
    DATA_SYNCED = "data_synced"
    BACKUP_COMPLETED = "backup_completed"
    ERROR_OCCURRED = "error_occurred"
    NOTIFICATION_SENT = "notification_sent"
    USER_LOGGED_IN = "user_logged_in"
    USER_LOGGED_OUT = "user_logged_out"
    PLUGIN_LOADED = "plugin_loaded"
    PERFORMANCE_WARNING = "performance_warning"


@dataclass
class AppEventData:
    """应用程序事件数据"""
    event_type: AppEvent
    timestamp: datetime
    source: str
    data: Dict[str, Any]
    priority: int = 1  # 1=低, 2=中, 3=高, 4=紧急


# ================================
# 启动画面组件
# ================================

class SplashScreen(QSplashScreen):
    """自定义启动画面"""

    def __init__(self, pixmap: QPixmap):
        super().__init__(pixmap)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)

        # 设置进度条
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 2px solid #007AFF;
                border-radius: 8px;
                text-align: center;
                background-color: rgba(255, 255, 255, 0.8);
                color: #000000;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background-color: #007AFF;
                border-radius: 6px;
            }
        """)

        # 状态标签
        self.status_label = QLabel("正在初始化...", self)
        self.status_label.setStyleSheet("""
            QLabel {
                color: #333333;
                font-size: 14px;
                font-weight: bold;
                background-color: rgba(255, 255, 255, 0.9);
                padding: 5px 10px;
                border-radius: 4px;
            }
        """)

        # 布局设置
        self._setup_layout()

    def _setup_layout(self):
        """设置布局"""
        width = self.pixmap().width()
        height = self.pixmap().height()

        # 进度条位置
        progress_width = width - 80
        progress_height = 20
        self.progress_bar.setGeometry(
            40, height - 80, progress_width, progress_height
        )

        # 状态标签位置
        self.status_label.setGeometry(
            40, height - 110, progress_width, 25
        )

    def update_progress(self, value: int, message: str = ""):
        """更新进度"""
        self.progress_bar.setValue(value)
        if message:
            self.status_label.setText(message)
        self.repaint()
        QApplication.processEvents()


# ================================
# 全局事件总线
# ================================

class EventBus(QObject):
    """全局事件总线"""

    event_emitted = pyqtSignal(AppEventData)

    def __init__(self):
        super().__init__()
        self._subscribers: Dict[AppEvent, List[Callable]] = {}
        self._event_history: List[AppEventData] = []
        self._max_history = 1000
        self._mutex = QMutex()

    def subscribe(self, event_type: AppEvent, callback: Callable):
        """订阅事件"""
        with QMutex(self._mutex):
            if event_type not in self._subscribers:
                self._subscribers[event_type] = []
            self._subscribers[event_type].append(callback)

    def unsubscribe(self, event_type: AppEvent, callback: Callable):
        """取消订阅"""
        with QMutex(self._mutex):
            if event_type in self._subscribers:
                try:
                    self._subscribers[event_type].remove(callback)
                except ValueError:
                    pass

    def emit_event(
        self,
        event_type: AppEvent,
        source: str,
        data: Dict[str, Any] = None,
        priority: int = 1
    ):
        """发送事件"""
        event_data = AppEventData(
            event_type=event_type,
            timestamp=datetime.now(),
            source=source,
            data=data or {},
            priority=priority
        )

        # 添加到历史记录
        self._add_to_history(event_data)

        # 发送信号
        self.event_emitted.emit(event_data)

        # 通知订阅者
        self._notify_subscribers(event_data)

    def _add_to_history(self, event_data: AppEventData):
        """添加到历史记录"""
        with QMutex(self._mutex):
            self._event_history.append(event_data)
            if len(self._event_history) > self._max_history:
                self._event_history = self._event_history[-self._max_history:]

    def _notify_subscribers(self, event_data: AppEventData):
        """通知订阅者"""
        if event_data.event_type in self._subscribers:
            for callback in self._subscribers[event_data.event_type]:
                try:
                    callback(event_data)
                except Exception as e:
                    logging.error(f"事件回调执行失败: {e}")

    def get_event_history(
        self,
        event_type: Optional[AppEvent] = None,
        hours: int = 24
    ) -> List[AppEventData]:
        """获取事件历史"""
        cutoff_time = datetime.now() - timedelta(hours=hours)

        with QMutex(self._mutex):
            filtered_events = [
                event for event in self._event_history
                if event.timestamp >= cutoff_time
            ]

            if event_type:
                filtered_events = [
                    event for event in filtered_events
                    if event.event_type == event_type
                ]

            return filtered_events


# ================================
# 后台任务管理器
# ================================

class BackgroundTaskManager(QObject):
    """后台任务管理器"""

    task_started = pyqtSignal(str)  # task_id
    task_progress = pyqtSignal(str, int)  # task_id, progress
    task_completed = pyqtSignal(str, dict)  # task_id, result
    task_failed = pyqtSignal(str, str)  # task_id, error

    def __init__(self, event_bus: EventBus):
        super().__init__()
        self.event_bus = event_bus
        self._tasks: Dict[str, QThread] = {}
        self._task_results: Dict[str, Any] = {}
        self._mutex = QMutex()

    def start_task(
        self,
        task_id: str,
        task_func: Callable,
        *args,
        **kwargs
    ) -> bool:
        """启动后台任务"""
        with QMutex(self._mutex):
            if task_id in self._tasks:
                return False

            # 创建工作线程
            worker_thread = TaskWorker(task_id, task_func, *args, **kwargs)
            worker_thread.progress_updated.connect(
                lambda tid, progress: self.task_progress.emit(tid, progress)
            )
            worker_thread.task_completed.connect(self._on_task_completed)
            worker_thread.task_failed.connect(self._on_task_failed)

            self._tasks[task_id] = worker_thread
            worker_thread.start()

            self.task_started.emit(task_id)
            self.event_bus.emit_event(
                AppEvent.NOTIFICATION_SENT,
                "BackgroundTaskManager",
                {"message": f"后台任务已启动: {task_id}"}
            )

            return True

    @pyqtSlot(str, dict)
    def _on_task_completed(self, task_id: str, result: dict):
        """任务完成处理"""
        with QMutex(self._mutex):
            if task_id in self._tasks:
                self._task_results[task_id] = result
                self._tasks[task_id].quit()
                self._tasks[task_id].wait()
                del self._tasks[task_id]

        self.task_completed.emit(task_id, result)
        self.event_bus.emit_event(
            AppEvent.NOTIFICATION_SENT,
            "BackgroundTaskManager",
            {"message": f"任务完成: {task_id}"}
        )

    @pyqtSlot(str, str)
    def _on_task_failed(self, task_id: str, error: str):
        """任务失败处理"""
        with QMutex(self._mutex):
            if task_id in self._tasks:
                self._tasks[task_id].quit()
                self._tasks[task_id].wait()
                del self._tasks[task_id]

        self.task_failed.emit(task_id, error)
        self.event_bus.emit_event(
            AppEvent.ERROR_OCCURRED,
            "BackgroundTaskManager",
            {"error": error, "task_id": task_id},
            priority=3
        )

    def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        with QMutex(self._mutex):
            if task_id in self._tasks:
                self._tasks[task_id].requestInterruption()
                self._tasks[task_id].quit()
                self._tasks[task_id].wait(3000)  # 等待3秒
                del self._tasks[task_id]
                return True
            return False

    def get_active_tasks(self) -> List[str]:
        """获取活动任务列表"""
        with QMutex(self._mutex):
            return list(self._tasks.keys())


class TaskWorker(QThread):
    """任务工作线程"""

    progress_updated = pyqtSignal(str, int)  # task_id, progress
    task_completed = pyqtSignal(str, dict)  # task_id, result
    task_failed = pyqtSignal(str, str)  # task_id, error

    def __init__(self, task_id: str, task_func: Callable, *args, **kwargs):
        super().__init__()
        self.task_id = task_id
        self.task_func = task_func
        self.args = args
        self.kwargs = kwargs

    def run(self):
        """执行任务"""
        try:
            # 添加进度回调
            def progress_callback(progress: int):
                self.progress_updated.emit(self.task_id, progress)

            self.kwargs['progress_callback'] = progress_callback

            # 执行任务
            result = self.task_func(*self.args, **self.kwargs)

            if not self.isInterruptionRequested():
                self.task_completed.emit(self.task_id, result or {})

        except Exception as e:
            self.task_failed.emit(self.task_id, str(e))


# ================================
# 主应用程序类
# ================================

class FitnessTrackerApp(QApplication):
    """AI智能减脂监控系统主应用程序"""

    # 应用程序级别的信号
    state_changed = pyqtSignal(AppState)
    shutdown_requested = pyqtSignal()
    theme_changed = pyqtSignal(str)

    def __init__(self, argv: List[str]):
        super().__init__(argv)

        # 应用程序基本信息
        self.setApplicationName("AI智能减脂监控系统")
        self.setApplicationVersion("1.0.0")
        self.setOrganizationName("AI Fitness Lab")
        self.setOrganizationDomain("fitness-ai-lab.com")

        # 应用程序状态
        self._state = AppState.INITIALIZING
        self._initialization_start_time = datetime.now()
        self._is_shutting_down = False

        # 核心组件
        self.settings = None
        self.event_bus = EventBus()
        self.logger = None

        # 数据和服务层
        self.db_manager = None
        self.data_service = None
        self.calculation_service = None
        self.ai_service = None
        self.nutrition_service = None
        self.export_service = None

        # AI和模型管理
        self.ai_model_manager = None

        # UI组件
        self.main_window = None
        self.splash_screen = None
        self.theme_manager = None
        self.notification_manager = None
        self.system_tray = None

        # 工具和管理器
        self.file_manager = None
        self.security_manager = None
        self.backup_manager = None
        self.performance_monitor = None
        self.plugin_manager = None
        self.task_manager = None

        # 定时器和任务
        self._timers: Dict[str, QTimer] = {}
        self._auto_save_timer = None
        self._backup_timer = None
        self._health_check_timer = None

        # 初始化标志
        self._components_initialized = False
        self._ui_initialized = False

        # 异常处理
        self.setProperty("exception_handler", self._global_exception_handler)

        # 设置应用程序图标
        self._setup_app_icon()

        # 连接信号
        self._connect_signals()

    def _setup_app_icon(self):
        """设置应用程序图标"""
        try:
            icon_path = Path("resources/icons/app_icon.ico")
            if icon_path.exists():
                self.setWindowIcon(QIcon(str(icon_path)))
        except Exception as e:
            logging.warning(f"无法设置应用程序图标: {e}")

    def _connect_signals(self):
        """连接信号槽"""
        # 应用程序级别信号
        self.aboutToQuit.connect(self._on_about_to_quit)
        self.state_changed.connect(self._on_state_changed)

        # 事件总线连接
        self.event_bus.event_emitted.connect(self._on_global_event)

        # 系统信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def initialize(self) -> bool:
        """初始化应用程序"""
        try:
            self._change_state(AppState.INITIALIZING)

            # 显示启动画面
            self._show_splash_screen()

            # 分步初始化
            initialization_steps = [
                ("初始化核心模块", self._initialize_core),
                ("设置日志系统", self._setup_logging),
                ("初始化数据库", self._initialize_database),
                ("初始化服务层", self._initialize_services),
                ("初始化AI模型", self._initialize_ai_models),
                ("初始化工具管理器", self._initialize_managers),
                ("初始化UI组件", self._initialize_ui),
                ("设置系统集成", self._setup_system_integration),
                ("启动后台任务", self._start_background_tasks),
                ("完成初始化", self._finalize_initialization)
            ]

            total_steps = len(initialization_steps)

            for i, (step_name, step_func) in enumerate(initialization_steps):
                try:
                    self._update_splash_progress(
                        int((i / total_steps) * 90),
                        step_name
                    )

                    result = step_func()
                    if not result:
                        raise RuntimeError(f"初始化步骤失败: {step_name}")

                    # 允许UI更新
                    self.processEvents()

                except Exception as e:
                    self.logger.error(f"初始化步骤 '{step_name}' 失败: {e}")
                    self._show_initialization_error(step_name, str(e))
                    return False

            # 完成初始化
            self._update_splash_progress(100, "初始化完成")
            self.processEvents()

            # 隐藏启动画面，显示主窗口
            self._hide_splash_screen()
            self._show_main_window()

            self._change_state(AppState.READY)

            # 记录初始化完成
            init_duration = (datetime.now() - self._initialization_start_time).total_seconds()
            self.logger.info(f"应用程序初始化完成，耗时: {init_duration:.2f}秒")

            self.event_bus.emit_event(
                AppEvent.STATE_CHANGED,
                "FitnessTrackerApp",
                {"state": "ready", "duration": init_duration}
            )

            return True

        except Exception as e:
            self.logger.error(f"应用程序初始化失败: {e}")
            self._show_critical_error("初始化失败", str(e))
            return False

    def _show_splash_screen(self):
        """显示启动画面"""
        try:
            # 创建启动画面
            splash_pixmap = QPixmap(800, 600)
            splash_pixmap.fill(QColor("#F2F2F7"))

            self.splash_screen = SplashScreen(splash_pixmap)
            self.splash_screen.show()

            self.processEvents()

        except Exception as e:
            logging.warning(f"无法显示启动画面: {e}")

    def _update_splash_progress(self, progress: int, message: str):
        """更新启动画面进度"""
        if self.splash_screen:
            self.splash_screen.update_progress(progress, message)

    def _hide_splash_screen(self):
        """隐藏启动画面"""
        if self.splash_screen:
            self.splash_screen.hide()
            self.splash_screen = None

    def _initialize_core(self) -> bool:
        """初始化核心模块"""
        try:
            core_result = initialize_core(
                setup_logging_system=False,  # 稍后单独设置
                validate_dependencies=True
            )

            self.settings = get_settings()
            return core_result["status"] == "success"

        except Exception as e:
            logging.error(f"核心模块初始化失败: {e}")
            return False

    def _setup_logging(self) -> bool:
        """设置日志系统"""
        try:
            from .core import setup_logging

            self.logger = setup_logging({
                "log_level": "INFO" if not self.settings.debug else "DEBUG"
            })

            self.logger.info("=== AI智能减脂监控系统启动 ===")
            self.logger.info(f"版本: {self.applicationVersion()}")
            self.logger.info(f"环境: {self.settings.environment.value}")

            return True

        except Exception as e:
            logging.error(f"日志系统设置失败: {e}")
            return False

    def _initialize_database(self) -> bool:
        """初始化数据库"""
        try:
            self.db_manager = DatabaseManager(self.settings)

            # 初始化数据库
            if not self.db_manager.initialize():
                return False

            # 检查数据库健康状态
            health_status = self.db_manager.health_check()
            if not health_status["healthy"]:
                self.logger.warning("数据库健康检查未通过")

            self.logger.info("数据库初始化成功")
            return True

        except Exception as e:
            self.logger.error(f"数据库初始化失败: {e}")
            return False

    def _initialize_services(self) -> bool:
        """初始化服务层"""
        try:
            # 数据服务
            self.data_service = DataService(self.db_manager)

            # 计算服务
            self.calculation_service = CalculationService()

            # AI服务
            self.ai_service = AIService()

            # 营养服务
            self.nutrition_service = NutritionService()

            # 导出服务
            self.export_service = ExportService()

            self.logger.info("服务层初始化成功")
            return True

        except Exception as e:
            self.logger.error(f"服务层初始化失败: {e}")
            return False

    def _initialize_ai_models(self) -> bool:
        """初始化AI模型"""
        try:
            self.ai_model_manager = AIModelManager(
                models_dir=self.settings.get_models_path(),
                settings=self.settings
            )

            # 异步加载模型
            self.task_manager.start_task(
                "load_ai_models",
                self.ai_model_manager.load_all_models
            )

            self.logger.info("AI模型管理器初始化成功")
            return True

        except Exception as e:
            self.logger.error(f"AI模型初始化失败: {e}")
            return False

    def _initialize_managers(self) -> bool:
        """初始化工具管理器"""
        try:
            # 任务管理器
            self.task_manager = BackgroundTaskManager(self.event_bus)

            # 文件管理器
            self.file_manager = FileManager(self.settings.data_dir)

            # 安全管理器
            self.security_manager = SecurityManager(self.settings)

            # 备份管理器
            self.backup_manager = BackupManager(
                self.settings,
                self.db_manager
            )

            # 性能监控器
            self.performance_monitor = PerformanceMonitor(self.event_bus)

            # 插件管理器
            self.plugin_manager = PluginManager(self.settings)

            self.logger.info("工具管理器初始化成功")
            return True

        except Exception as e:
            self.logger.error(f"工具管理器初始化失败: {e}")
            return False

    def _initialize_ui(self) -> bool:
        """初始化UI组件"""
        try:
            # 主题管理器
            self.theme_manager = ThemeManager(self.settings)
            self.theme_manager.theme_changed.connect(self._on_theme_changed)

            # 通知管理器
            self.notification_manager = NotificationManager()

            # 主窗口
            self.main_window = MainWindow(
                app=self,
                data_service=self.data_service,
                ai_service=self.ai_service,
                settings=self.settings
            )

            # 应用主题
            self.theme_manager.apply_theme(self.settings.theme_mode.value)

            self.logger.info("UI组件初始化成功")
            self._ui_initialized = True
            return True

        except Exception as e:
            self.logger.error(f"UI初始化失败: {e}")
            return False

    def _setup_system_integration(self) -> bool:
        """设置系统集成"""
        try:
            # 系统托盘
            if QSystemTrayIcon.isSystemTrayAvailable():
                self._setup_system_tray()

            # 全局快捷键
            self._setup_global_shortcuts()

            # 注册文件关联
            self._register_file_associations()

            self.logger.info("系统集成设置成功")
            return True

        except Exception as e:
            self.logger.error(f"系统集成设置失败: {e}")
            return False

    def _start_background_tasks(self) -> bool:
        """启动后台任务"""
        try:
            # 自动保存定时器
            self._auto_save_timer = QTimer()
            self._auto_save_timer.timeout.connect(self._auto_save)
            self._auto_save_timer.start(self.settings.ui.auto_save_interval * 1000)

            # 自动备份定时器
            if self.settings.database.auto_backup_enabled:
                self._backup_timer = QTimer()
                self._backup_timer.timeout.connect(self._auto_backup)
                interval = self.settings.database.backup_interval_hours * 3600 * 1000
                self._backup_timer.start(interval)

            # 健康检查定时器
            self._health_check_timer = QTimer()
            self._health_check_timer.timeout.connect(self._health_check)
            self._health_check_timer.start(300000)  # 5分钟

            # 性能监控
            self.performance_monitor.start_monitoring()

            self.logger.info("后台任务启动成功")
            return True

        except Exception as e:
            self.logger.error(f"后台任务启动失败: {e}")
            return False

    def _finalize_initialization(self) -> bool:
        """完成初始化"""
        try:
            self._components_initialized = True

            # 加载插件
            self.plugin_manager.load_plugins()

            # 检查更新（后台）
            self.task_manager.start_task(
                "check_updates",
                self._check_for_updates
            )

            return True

        except Exception as e:
            self.logger.error(f"初始化完成阶段失败: {e}")
            return False

    def _setup_system_tray(self):
        """设置系统托盘"""
        try:
            self.system_tray = QSystemTrayIcon(self)
            self.system_tray.setIcon(self.windowIcon())

            # 托盘菜单
            tray_menu = QMenu()

            show_action = tray_menu.addAction("显示主窗口")
            show_action.triggered.connect(self._show_main_window)

            tray_menu.addSeparator()

            settings_action = tray_menu.addAction("设置")
            settings_action.triggered.connect(self._show_settings)

            about_action = tray_menu.addAction("关于")
            about_action.triggered.connect(self._show_about)

            tray_menu.addSeparator()

            quit_action = tray_menu.addAction("退出")
            quit_action.triggered.connect(self.quit)

            self.system_tray.setContextMenu(tray_menu)
            self.system_tray.activated.connect(self._on_tray_activated)

            # 显示托盘图标
            self.system_tray.show()

        except Exception as e:
            self.logger.warning(f"系统托盘设置失败: {e}")

    def _setup_global_shortcuts(self):
        """设置全局快捷键"""
        try:
            if self.main_window:
                # 显示/隐藏主窗口
                show_hide_shortcut = QShortcut(
                    QKeySequence("Ctrl+Shift+F"),
                    self.main_window
                )
                show_hide_shortcut.activated.connect(self._toggle_main_window)

                # 快速添加体重记录
                quick_weight_shortcut = QShortcut(
                    QKeySequence("Ctrl+Shift+W"),
                    self.main_window
                )
                quick_weight_shortcut.activated.connect(self._quick_weight_entry)

        except Exception as e:
            self.logger.warning(f"全局快捷键设置失败: {e}")

    def _register_file_associations(self):
        """注册文件关联"""
        # 注册 .ftd (Fitness Tracker Data) 文件关联
        # 实现依赖于操作系统
        pass

    def _show_main_window(self):
        """显示主窗口"""
        if self.main_window:
            self.main_window.show()
            self.main_window.raise_()
            self.main_window.activateWindow()
            self._change_state(AppState.RUNNING)

    def _hide_main_window(self):
        """隐藏主窗口"""
        if self.main_window:
            self.main_window.hide()
            self._change_state(AppState.MINIMIZED)

    def _toggle_main_window(self):
        """切换主窗口显示状态"""
        if self.main_window:
            if self.main_window.isVisible():
                self._hide_main_window()
            else:
                self._show_main_window()

    def _show_settings(self):
        """显示设置对话框"""
        if self.main_window:
            self.main_window.show_settings()

    def _show_about(self):
        """显示关于对话框"""
        QMessageBox.about(
            None,
            "关于 AI智能减脂监控系统",
            f"""
            <h3>AI智能减脂监控系统</h3>
            <p>版本: {self.applicationVersion()}</p>
            <p>基于人工智能的个性化健身追踪应用</p>
            <p>© 2025 AI Fitness Lab. All rights reserved.</p>
            """
        )

    def _quick_weight_entry(self):
        """快速体重录入"""
        if self.main_window:
            self.main_window.show_quick_weight_dialog()

    @pyqtSlot()
    def _auto_save(self):
        """自动保存"""
        try:
            if self.main_window and self._state == AppState.RUNNING:
                # 触发主窗口自动保存
                self.main_window.auto_save()

        except Exception as e:
            self.logger.error(f"自动保存失败: {e}")

    @pyqtSlot()
    def _auto_backup(self):
        """自动备份"""
        try:
            self.task_manager.start_task(
                "auto_backup",
                self.backup_manager.create_backup,
                backup_type="auto"
            )

        except Exception as e:
            self.logger.error(f"自动备份失败: {e}")

    @pyqtSlot()
    def _health_check(self):
        """健康检查"""
        try:
            # 数据库健康检查
            if self.db_manager:
                health_status = self.db_manager.health_check()
                if not health_status["healthy"]:
                    self.event_bus.emit_event(
                        AppEvent.ERROR_OCCURRED,
                        "HealthCheck",
                        {"error": "数据库健康检查失败", "details": health_status},
                        priority=3
                    )

            # 内存使用检查
            memory_info = self.performance_monitor.get_memory_usage()
            if memory_info["usage_percent"] > 80:
                self.event_bus.emit_event(
                    AppEvent.PERFORMANCE_WARNING,
                    "HealthCheck",
                    {"warning": "内存使用率过高", "usage": memory_info},
                    priority=2
                )

                # 触发垃圾回收
                gc.collect()

        except Exception as e:
            self.logger.error(f"健康检查失败: {e}")

    def _check_for_updates(self, progress_callback=None) -> dict:
        """检查更新"""
        try:
            if progress_callback:
                progress_callback(50)

            # 模拟更新检查
            # 实际实现应该连接到更新服务器
            import time
            time.sleep(2)

            if progress_callback:
                progress_callback(100)

            return {"update_available": False, "current_version": self.applicationVersion()}

        except Exception as e:
            self.logger.error(f"检查更新失败: {e}")
            return {"error": str(e)}

    def _change_state(self, new_state: AppState):
        """改变应用程序状态"""
        if self._state != new_state:
            old_state = self._state
            self._state = new_state

            self.logger.info(f"应用程序状态变更: {old_state.value} -> {new_state.value}")

            self.state_changed.emit(new_state)
            self.event_bus.emit_event(
                AppEvent.STATE_CHANGED,
                "FitnessTrackerApp",
                {"old_state": old_state.value, "new_state": new_state.value}
            )

    @pyqtSlot(AppEventData)
    def _on_global_event(self, event_data: AppEventData):
        """处理全局事件"""
        try:
            # 根据事件类型进行相应处理
            if event_data.event_type == AppEvent.ERROR_OCCURRED:
                self._handle_error_event(event_data)
            elif event_data.event_type == AppEvent.PERFORMANCE_WARNING:
                self._handle_performance_warning(event_data)
            elif event_data.event_type == AppEvent.NOTIFICATION_SENT:
                self._handle_notification(event_data)

        except Exception as e:
            self.logger.error(f"全局事件处理失败: {e}")

    def _handle_error_event(self, event_data: AppEventData):
        """处理错误事件"""
        if event_data.priority >= 3:  # 高优先级错误
            if self.notification_manager:
                self.notification_manager.show_error(
                    "系统错误",
                    event_data.data.get("error", "未知错误")
                )

    def _handle_performance_warning(self, event_data: AppEventData):
        """处理性能警告"""
        if self.notification_manager:
            self.notification_manager.show_warning(
                "性能警告",
                event_data.data.get("warning", "系统性能异常")
            )

    def _handle_notification(self, event_data: AppEventData):
        """处理通知事件"""
        message = event_data.data.get("message", "")
        if message and self.system_tray:
            self.system_tray.showMessage(
                "AI智能减脂监控系统",
                message,
                QSystemTrayIcon.MessageIcon.Information,
                3000
            )

    @pyqtSlot(AppState)
    def _on_state_changed(self, new_state: AppState):
        """状态变更处理"""
        # 根据状态调整行为
        if new_state == AppState.MINIMIZED:
            # 最小化时减少资源使用
            if self._auto_save_timer:
                self._auto_save_timer.setInterval(60000)  # 增加到1分钟
        elif new_state == AppState.RUNNING:
            # 运行时恢复正常间隔
            if self._auto_save_timer:
                self._auto_save_timer.setInterval(self.settings.ui.auto_save_interval * 1000)

    @pyqtSlot(str)
    def _on_theme_changed(self, theme_name: str):
        """主题变更处理"""
        self.theme_changed.emit(theme_name)
        self.event_bus.emit_event(
            AppEvent.THEME_CHANGED,
            "ThemeManager",
            {"theme": theme_name}
        )

    @pyqtSlot(QSystemTrayIcon.ActivationReason)
    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason):
        """托盘图标激活处理"""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._toggle_main_window()

    def _signal_handler(self, signum, frame):
        """系统信号处理"""
        self.logger.info(f"收到系统信号: {signum}")
        self.quit()

    @pyqtSlot()
    def _on_about_to_quit(self):
        """应用程序即将退出"""
        if not self._is_shutting_down:
            self._is_shutting_down = True
            self._shutdown()

    def _shutdown(self):
        """应用程序关闭处理"""
        self.logger.info("开始应用程序关闭流程...")
        self._change_state(AppState.SHUTTING_DOWN)

        try:
            # 停止定时器
            for timer in self._timers.values():
                timer.stop()

            if self._auto_save_timer:
                self._auto_save_timer.stop()
            if self._backup_timer:
                self._backup_timer.stop()
            if self._health_check_timer:
                self._health_check_timer.stop()

            # 执行最后保存
            if self.main_window:
                self.main_window.final_save()

            # 取消所有后台任务
            if self.task_manager:
                for task_id in self.task_manager.get_active_tasks():
                    self.task_manager.cancel_task(task_id)

            # 停止性能监控
            if self.performance_monitor:
                self.performance_monitor.stop_monitoring()

            # 关闭数据库连接
            if self.db_manager:
                self.db_manager.close()

            # 清理缓存
            from .core.utils import CacheUtils
            CacheUtils.clear_cache()

            # 卸载插件
            if self.plugin_manager:
                self.plugin_manager.unload_all_plugins()

            # 隐藏系统托盘
            if self.system_tray:
                self.system_tray.hide()

            self.logger.info("应用程序关闭流程完成")

        except Exception as e:
            self.logger.error(f"关闭流程中发生错误: {e}")

    def _global_exception_handler(self, exc_type, exc_value, exc_traceback):
        """全局异常处理器"""
        if issubclass(exc_type, KeyboardInterrupt):
            # 处理Ctrl+C
            self.quit()
            return

        error_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))

        if self.logger:
            self.logger.critical(f"未处理的异常: {error_msg}")
        else:
            print(f"Critical Error: {error_msg}")

        # 发送错误事件
        if hasattr(self, 'event_bus') and self.event_bus:
            self.event_bus.emit_event(
                AppEvent.ERROR_OCCURRED,
                "GlobalExceptionHandler",
                {"error": str(exc_value), "traceback": error_msg},
                priority=4
            )

        # 显示错误对话框
        self._show_critical_error("严重错误", str(exc_value))

    def _show_initialization_error(self, step: str, error: str):
        """显示初始化错误"""
        QMessageBox.critical(
            None,
            "初始化失败",
            f"初始化步骤 '{step}' 失败:\n\n{error}\n\n应用程序将退出。"
        )

    def _show_critical_error(self, title: str, message: str):
        """显示严重错误"""
        QMessageBox.critical(None, title, message)

    # ================================
    # 公共API方法
    # ================================

    def get_state(self) -> AppState:
        """获取当前应用程序状态"""
        return self._state

    def is_initialized(self) -> bool:
        """检查应用程序是否已初始化"""
        return self._components_initialized and self._ui_initialized

    def get_app_info(self) -> Dict[str, Any]:
        """获取应用程序信息"""
        return {
            "name": self.applicationName(),
            "version": self.applicationVersion(),
            "state": self._state.value,
            "initialized": self.is_initialized(),
            "uptime": (datetime.now() - self._initialization_start_time).total_seconds(),
            "core_info": get_core_info(),
            "active_tasks": self.task_manager.get_active_tasks() if self.task_manager else [],
            "memory_usage": self.performance_monitor.get_memory_usage() if self.performance_monitor else {},
        }

    def restart_application(self):
        """重启应用程序"""
        self.logger.info("重启应用程序")

        # 保存当前状态
        if self.main_window:
            self.main_window.save_state()

        # 执行重启
        self.quit()

        # 启动新实例
        import subprocess
        subprocess.Popen([sys.executable] + sys.argv)

    def force_garbage_collection(self):
        """强制垃圾回收"""
        gc.collect()
        self.logger.info("执行垃圾回收")

    def export_app_state(self, file_path: str) -> bool:
        """导出应用程序状态"""
        try:
            state_data = {
                "app_info": self.get_app_info(),
                "settings": self.settings.to_dict() if self.settings else {},
                "event_history": [
                    {
                        "event_type": event.event_type.value,
                        "timestamp": event.timestamp.isoformat(),
                        "source": event.source,
                        "data": event.data
                    }
                    for event in self.event_bus.get_event_history(hours=24)
                ]
            }

            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(state_data, f, indent=2, ensure_ascii=False)

            return True

        except Exception as e:
            self.logger.error(f"导出应用程序状态失败: {e}")
            return False


# ================================
# 应用程序工厂函数
# ================================

def create_application(argv: List[str] = None) -> FitnessTrackerApp:
    """
    创建应用程序实例

    Args:
        argv: 命令行参数

    Returns:
        应用程序实例
    """
    if argv is None:
        argv = sys.argv

    # 设置应用程序属性
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps)

    # 创建应用程序实例
    app = FitnessTrackerApp(argv)

    # 设置应用程序样式
    app.setStyle("Fusion")

    return app


def run_application(argv: List[str] = None) -> int:
    """
    运行应用程序

    Args:
        argv: 命令行参数

    Returns:
        退出代码
    """
    try:
        app = create_application(argv)

        # 初始化应用程序
        if not app.initialize():
            return 1

        # 运行事件循环
        return app.exec()

    except Exception as e:
        print(f"应用程序启动失败: {e}")
        return 1


if __name__ == "__main__":
    # 直接运行应用程序
    exit_code = run_application()
    sys.exit(exit_code)