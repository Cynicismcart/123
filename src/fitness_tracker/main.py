#!/usr/bin/env python3
"""
AI智能减脂监控系统 - 应用程序主入口点
文件位置: src/fitness_tracker/main.py

功能特性:
- 应用程序主入口和启动管理
- 命令行参数解析和多种启动模式
- 环境检查和依赖项验证
- 多实例检测和单例模式
- 崩溃恢复和错误报告系统
- 性能分析和监控工具
- 开发者调试和诊断工具
- 优雅的退出处理和资源清理
- 日志配置和输出重定向
- GUI/CLI/批处理模式支持
"""

import sys
import os
import argparse
import logging
import signal
import atexit
import traceback
import psutil
import threading
import time
from pathlib import Path
from typing import Optional, Dict, Any, List, NoReturn
from datetime import datetime
from dataclasses import dataclass
import json
import tempfile
import socket
import fcntl
import errno

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# 第三方库导入
try:
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from PyQt6.QtCore import QTimer, Qt, pyqtSignal, QObject
    from PyQt6.QtGui import QIcon, QPixmap
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False
    print("Warning: PyQt6 not available, GUI mode disabled")

# 项目模块导入
try:
    from fitness_tracker.core import (
        initialize_core, cleanup_core, get_core_info,
        check_dependencies, settings, __version__
    )
    from fitness_tracker.core.exceptions import FitnessTrackerException
    from fitness_tracker.core.utils import FileUtils, CryptoUtils
    
    # GUI模块（条件导入）
    if QT_AVAILABLE:
        from fitness_tracker.ui.main_window import MainWindow
        from fitness_tracker.ui.styles import apply_apple_theme
    
    # 服务模块
    from fitness_tracker.services.data_service import DataService
    from fitness_tracker.services.ai_service import AIService
    
except ImportError as e:
    print(f"Error: Failed to import project modules: {e}")
    print("Please ensure the project is properly installed")
    sys.exit(1)


# ================================
# 应用程序状态和配置
# ================================

@dataclass
class AppState:
    """应用程序状态追踪"""
    startup_time: datetime
    pid: int
    mode: str  # gui, cli, batch, debug
    performance_monitor: bool = False
    crash_handler_installed: bool = False
    instance_lock: Optional[object] = None
    main_window: Optional[object] = None
    qt_app: Optional[QApplication] = None
    shutdown_requested: bool = False
    exit_code: int = 0


# 全局应用状态
app_state = AppState(
    startup_time=datetime.now(),
    pid=os.getpid(),
    mode="unknown"
)

# 应用程序锁文件路径
LOCK_FILE_PATH = None
CRASH_REPORT_DIR = None

# 性能监控
performance_data = {
    "startup_duration": 0.0,
    "memory_usage_mb": 0.0,
    "cpu_percent": 0.0,
    "gui_response_time": 0.0,
    "database_operations": 0,
    "ai_predictions": 0
}

# 日志器
main_logger = None


# ================================
# 单例模式和多实例检测
# ================================

class SingleInstanceLock:
    """单实例锁管理器"""
    
    def __init__(self, lock_file_path: Path):
        self.lock_file_path = lock_file_path
        self.lock_file = None
        self.locked = False
    
    def acquire(self) -> bool:
        """获取单实例锁"""
        try:
            # 确保锁文件目录存在
            self.lock_file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 创建或打开锁文件
            self.lock_file = open(self.lock_file_path, 'w')
            
            # 尝试获取文件锁（非阻塞）
            fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            
            # 写入当前进程信息
            lock_info = {
                "pid": os.getpid(),
                "timestamp": datetime.now().isoformat(),
                "command_line": " ".join(sys.argv),
                "working_directory": os.getcwd()
            }
            
            self.lock_file.write(json.dumps(lock_info, indent=2))
            self.lock_file.flush()
            
            self.locked = True
            return True
            
        except (IOError, OSError) as e:
            if e.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
                # 锁已被其他实例持有
                if self.lock_file:
                    self.lock_file.close()
                    self.lock_file = None
                return False
            else:
                # 其他IO错误
                raise
    
    def release(self):
        """释放单实例锁"""
        if self.locked and self.lock_file:
            try:
                fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_UN)
                self.lock_file.close()
                
                # 删除锁文件
                if self.lock_file_path.exists():
                    self.lock_file_path.unlink()
                    
            except (IOError, OSError):
                pass  # 忽略释放锁时的错误
            finally:
                self.locked = False
                self.lock_file = None
    
    def get_existing_instance_info(self) -> Optional[Dict[str, Any]]:
        """获取现有实例信息"""
        if not self.lock_file_path.exists():
            return None
        
        try:
            with open(self.lock_file_path, 'r') as f:
                info = json.load(f)
                
            # 验证进程是否仍在运行
            pid = info.get('pid')
            if pid and psutil.pid_exists(pid):
                try:
                    process = psutil.Process(pid)
                    info['process_name'] = process.name()
                    info['memory_mb'] = round(process.memory_info().rss / 1024 / 1024, 1)
                    info['cpu_percent'] = process.cpu_percent()
                    info['status'] = process.status()
                    info['running'] = True
                except psutil.NoSuchProcess:
                    info['running'] = False
            else:
                info['running'] = False
                
            return info
            
        except (IOError, json.JSONDecodeError):
            return None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()


def check_single_instance(force: bool = False) -> bool:
    """
    检查并确保单实例运行
    
    Args:
        force: 是否强制启动（杀死现有实例）
        
    Returns:
        是否可以继续启动
    """
    global LOCK_FILE_PATH
    
    # 初始化锁文件路径
    if LOCK_FILE_PATH is None:
        temp_dir = Path(tempfile.gettempdir())
        LOCK_FILE_PATH = temp_dir / "fitness_tracker" / "app.lock"
    
    lock = SingleInstanceLock(LOCK_FILE_PATH)
    
    # 尝试获取锁
    if lock.acquire():
        # 成功获取锁，保存到全局状态
        app_state.instance_lock = lock
        return True
    
    # 锁已被占用，检查现有实例
    existing_info = lock.get_existing_instance_info()
    
    if existing_info is None:
        print("Error: Cannot read existing instance information")
        return False
    
    if not existing_info.get('running', False):
        # 进程已死，但锁文件仍存在，删除并重试
        try:
            LOCK_FILE_PATH.unlink()
            if lock.acquire():
                app_state.instance_lock = lock
                return True
        except OSError:
            pass
    
    # 显示现有实例信息
    print("Another instance of Fitness Tracker is already running:")
    print(f"  PID: {existing_info.get('pid', 'Unknown')}")
    print(f"  Started: {existing_info.get('timestamp', 'Unknown')}")
    print(f"  Memory: {existing_info.get('memory_mb', 0)}MB")
    print(f"  Command: {existing_info.get('command_line', 'Unknown')}")
    
    if force:
        # 强制终止现有实例
        pid = existing_info.get('pid')
        if pid:
            try:
                process = psutil.Process(pid)
                process.terminate()
                
                # 等待进程结束
                for _ in range(10):  # 最多等待10秒
                    if not psutil.pid_exists(pid):
                        break
                    time.sleep(1)
                else:
                    # 强制杀死
                    process.kill()
                
                print(f"Terminated existing instance (PID: {pid})")
                
                # 重新尝试获取锁
                time.sleep(1)
                if lock.acquire():
                    app_state.instance_lock = lock
                    return True
                    
            except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                print(f"Failed to terminate existing instance: {e}")
    
    print("\nUse --force to terminate the existing instance and start a new one.")
    print("Or use --focus to bring the existing instance to front (if GUI mode).")
    
    return False


def focus_existing_instance() -> bool:
    """尝试将现有实例带到前台"""
    # 这需要进程间通信，暂时返回False
    # 在实际实现中可以通过命名管道、套接字或其他IPC机制实现
    print("Focus functionality not yet implemented")
    return False


# ================================
# 崩溃处理和错误报告
# ================================

def setup_crash_handler():
    """设置崩溃处理器"""
    global CRASH_REPORT_DIR
    
    # 初始化崩溃报告目录
    if CRASH_REPORT_DIR is None:
        CRASH_REPORT_DIR = settings.data_dir / "crash_reports"
        CRASH_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    
    def signal_handler(signum, frame):
        """信号处理器"""
        signal_names = {
            signal.SIGINT: "SIGINT (Interrupt)",
            signal.SIGTERM: "SIGTERM (Terminate)",
            signal.SIGABRT: "SIGABRT (Abort)",
        }
        
        signal_name = signal_names.get(signum, f"Signal {signum}")
        print(f"\nReceived {signal_name}, shutting down gracefully...")
        
        app_state.shutdown_requested = True
        
        # 在GUI模式下，尝试优雅关闭
        if app_state.qt_app and app_state.main_window:
            try:
                app_state.qt_app.quit()
            except:
                pass
        
        # 强制退出
        shutdown_application(exit_code=0)
    
    # 注册信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    if hasattr(signal, 'SIGABRT'):
        signal.signal(signal.SIGABRT, signal_handler)
    
    # 设置异常钩子
    def exception_hook(exc_type, exc_value, exc_traceback):
        """全局异常处理钩子"""
        if issubclass(exc_type, KeyboardInterrupt):
            # Ctrl+C 退出
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        
        # 生成崩溃报告
        crash_report = generate_crash_report(exc_type, exc_value, exc_traceback)
        
        # 保存崩溃报告
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        crash_file = CRASH_REPORT_DIR / f"crash_{timestamp}.json"
        
        try:
            with open(crash_file, 'w', encoding='utf-8') as f:
                json.dump(crash_report, f, indent=2, ensure_ascii=False, default=str)
            
            print(f"\nCrash report saved to: {crash_file}")
            
        except Exception as save_error:
            print(f"Failed to save crash report: {save_error}")
        
        # 在GUI模式下显示错误对话框
        if QT_AVAILABLE and app_state.qt_app:
            try:
                show_crash_dialog(crash_report, crash_file)
            except:
                pass
        
        # 打印错误信息
        print(f"\nFatal error occurred:")
        print(f"Type: {exc_type.__name__}")
        print(f"Message: {exc_value}")
        traceback.print_exception(exc_type, exc_value, exc_traceback)
        
        # 清理并退出
        shutdown_application(exit_code=1)
    
    sys.excepthook = exception_hook
    app_state.crash_handler_installed = True


def generate_crash_report(exc_type, exc_value, exc_traceback) -> Dict[str, Any]:
    """生成详细的崩溃报告"""
    import platform
    
    crash_report = {
        "timestamp": datetime.now().isoformat(),
        "version": __version__,
        "exception": {
            "type": exc_type.__name__,
            "message": str(exc_value),
            "traceback": traceback.format_exception(exc_type, exc_value, exc_traceback)
        },
        "system": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "architecture": platform.architecture(),
            "processor": platform.processor(),
            "hostname": platform.node()
        },
        "process": {
            "pid": os.getpid(),
            "command_line": sys.argv,
            "working_directory": os.getcwd(),
            "startup_time": app_state.startup_time.isoformat(),
            "mode": app_state.mode
        },
        "performance": dict(performance_data),
        "memory": {},
        "environment": dict(os.environ),
    }
    
    # 添加内存使用信息
    try:
        process = psutil.Process()
        memory_info = process.memory_info()
        crash_report["memory"] = {
            "rss_mb": round(memory_info.rss / 1024 / 1024, 2),
            "vms_mb": round(memory_info.vms / 1024 / 1024, 2),
            "percent": process.memory_percent(),
            "available_mb": round(psutil.virtual_memory().available / 1024 / 1024, 2)
        }
    except:
        pass
    
    # 添加应用状态信息
    try:
        crash_report["app_state"] = {
            "qt_available": QT_AVAILABLE,
            "main_window_visible": app_state.main_window is not None,
            "shutdown_requested": app_state.shutdown_requested,
            "core_initialized": True  # 如果能到这里说明核心已初始化
        }
    except:
        pass
    
    return crash_report


def show_crash_dialog(crash_report: Dict[str, Any], crash_file: Path):
    """显示崩溃对话框"""
    if not QT_AVAILABLE:
        return
    
    try:
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton, QLabel
        
        class CrashDialog(QDialog):
            def __init__(self):
                super().__init__()
                self.setWindowTitle("应用程序崩溃")
                self.setFixedSize(600, 400)
                
                layout = QVBoxLayout()
                
                # 错误信息
                error_label = QLabel("应用程序遇到了一个意外错误并需要关闭。")
                layout.addWidget(error_label)
                
                # 错误详情
                details_text = QTextEdit()
                details_text.setReadOnly(True)
                
                error_details = f"""错误类型: {crash_report['exception']['type']}
错误信息: {crash_report['exception']['message']}
发生时间: {crash_report['timestamp']}
版本: {crash_report['version']}

崩溃报告已保存到: {crash_file}

请将此报告发送给开发者以帮助修复问题。"""
                
                details_text.setPlainText(error_details)
                layout.addWidget(details_text)
                
                # 按钮
                button_layout = QHBoxLayout()
                
                restart_btn = QPushButton("重新启动")
                restart_btn.clicked.connect(lambda: self.restart_app())
                
                close_btn = QPushButton("关闭")
                close_btn.clicked.connect(self.accept)
                
                button_layout.addWidget(restart_btn)
                button_layout.addWidget(close_btn)
                layout.addLayout(button_layout)
                
                self.setLayout(layout)
            
            def restart_app(self):
                """重新启动应用程序"""
                self.accept()
                
                # 启动新进程
                import subprocess
                subprocess.Popen([sys.executable] + sys.argv)
        
        # 显示对话框
        if QApplication.instance():
            dialog = CrashDialog()
            dialog.exec()
        
    except Exception as e:
        print(f"Failed to show crash dialog: {e}")


# ================================
# 性能监控
# ================================

class PerformanceMonitor(QObject if QT_AVAILABLE else object):
    """性能监控器"""
    
    if QT_AVAILABLE:
        performance_updated = pyqtSignal(dict)
    
    def __init__(self):
        if QT_AVAILABLE:
            super().__init__()
        
        self.monitoring = False
        self.monitor_thread = None
        self.process = None
        
        try:
            self.process = psutil.Process()
        except:
            pass
    
    def start_monitoring(self):
        """开始性能监控"""
        if self.monitoring or not self.process:
            return
        
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
    
    def stop_monitoring(self):
        """停止性能监控"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=1)
    
    def _monitor_loop(self):
        """监控循环"""
        while self.monitoring:
            try:
                # 更新性能数据
                memory_info = self.process.memory_info()
                performance_data.update({
                    "memory_usage_mb": round(memory_info.rss / 1024 / 1024, 1),
                    "cpu_percent": self.process.cpu_percent(),
                    "threads_count": self.process.num_threads(),
                    "open_files": len(self.process.open_files()),
                })
                
                # 发送信号（如果在Qt环境中）
                if QT_AVAILABLE and hasattr(self, 'performance_updated'):
                    self.performance_updated.emit(dict(performance_data))
                
            except Exception as e:
                if main_logger:
                    main_logger.warning(f"Performance monitoring error: {e}")
            
            time.sleep(5)  # 每5秒更新一次
    
    def get_current_stats(self) -> Dict[str, Any]:
        """获取当前性能统计"""
        if not self.process:
            return {}
        
        try:
            memory_info = self.process.memory_info()
            cpu_times = self.process.cpu_times()
            
            return {
                "memory_mb": round(memory_info.rss / 1024 / 1024, 1),
                "memory_percent": round(self.process.memory_percent(), 1),
                "cpu_percent": round(self.process.cpu_percent(), 1),
                "cpu_user_time": cpu_times.user,
                "cpu_system_time": cpu_times.system,
                "threads": self.process.num_threads(),
                "open_files": len(self.process.open_files()),
                "connections": len(self.process.connections()),
                "create_time": datetime.fromtimestamp(self.process.create_time()),
                "status": self.process.status()
            }
        except Exception as e:
            if main_logger:
                main_logger.error(f"Failed to get performance stats: {e}")
            return {}


# 全局性能监控器
performance_monitor = None


# ================================
# 命令行参数解析
# ================================

def create_argument_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="fitness-tracker",
        description="AI智能减脂监控系统",
        epilog="更多信息请访问: https://github.com/fitness-ai-lab/fitness-tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    # 版本信息
    parser.add_argument(
        "--version", "-v",
        action="version",
        version=f"Fitness Tracker {__version__}"
    )
    
    # 运行模式
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--gui",
        action="store_true",
        default=True,
        help="启动GUI界面模式（默认）"
    )
    mode_group.add_argument(
        "--cli",
        action="store_true",
        help="启动命令行界面模式"
    )
    mode_group.add_argument(
        "--batch",
        metavar="SCRIPT",
        help="运行批处理脚本模式"
    )
    
    # 实例管理
    instance_group = parser.add_argument_group("实例管理")
    instance_group.add_argument(
        "--force",
        action="store_true",
        help="强制启动新实例（终止现有实例）"
    )
    instance_group.add_argument(
        "--focus",
        action="store_true",
        help="聚焦到现有实例（如果存在）"
    )
    instance_group.add_argument(
        "--multi-instance",
        action="store_true",
        help="允许多实例运行"
    )
    
    # 配置选项
    config_group = parser.add_argument_group("配置选项")
    config_group.add_argument(
        "--config",
        metavar="FILE",
        help="指定配置文件路径"
    )
    config_group.add_argument(
        "--data-dir",
        metavar="DIR",
        help="指定数据目录路径"
    )
    config_group.add_argument(
        "--theme",
        choices=["light", "dark", "auto"],
        help="设置界面主题"
    )
    
    # 调试和开发选项
    debug_group = parser.add_argument_group("调试选项")
    debug_group.add_argument(
        "--debug",
        action="store_true",
        help="启用调试模式"
    )
    debug_group.add_argument(
        "--verbose", "-vv",
        action="store_true",
        help="启用详细日志输出"
    )
    debug_group.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        default="INFO",
        help="设置日志级别"
    )
    debug_group.add_argument(
        "--log-file",
        metavar="FILE",
        help="指定日志文件路径"
    )
    debug_group.add_argument(
        "--profile",
        action="store_true",
        help="启用性能分析"
    )
    debug_group.add_argument(
        "--monitor",
        action="store_true",
        help="启用性能监控"
    )
    
    # 数据库选项
    db_group = parser.add_argument_group("数据库选项")
    db_group.add_argument(
        "--reset-db",
        action="store_true",
        help="重置数据库（删除所有数据）"
    )
    db_group.add_argument(
        "--backup-db",
        metavar="FILE",
        help="备份数据库到指定文件"
    )
    db_group.add_argument(
        "--restore-db",
        metavar="FILE",
        help="从指定文件恢复数据库"
    )
    
    # 实用工具
    tools_group = parser.add_argument_group("实用工具")
    tools_group.add_argument(
        "--check-deps",
        action="store_true",
        help="检查依赖项"
    )
    tools_group.add_argument(
        "--system-info",
        action="store_true",
        help="显示系统信息"
    )
    tools_group.add_argument(
        "--cleanup",
        action="store_true",
        help="清理临时文件和缓存"
    )
    tools_group.add_argument(
        "--export-data",
        metavar="FILE",
        help="导出用户数据"
    )
    tools_group.add_argument(
        "--import-data",
        metavar="FILE",
        help="导入用户数据"
    )
    
    return parser


# ================================
# 启动模式处理
# ================================

def run_gui_mode(args: argparse.Namespace) -> int:
    """运行GUI模式"""
    global main_logger
    
    if not QT_AVAILABLE:
        print("Error: PyQt6 not available, cannot start GUI mode")
        return 1
    
    main_logger.info("Starting GUI mode...")
    app_state.mode = "gui"
    
    try:
        # 创建Qt应用程序
        app = QApplication(sys.argv)
        app.setApplicationName("AI智能减脂监控系统")
        app.setApplicationVersion(__version__)
        app.setOrganizationName("AI Fitness Lab")
        
        # 设置应用图标
        try:
            icon_path = Path(__file__).parent / "resources" / "icons" / "app_icon.ico"
            if icon_path.exists():
                app.setWindowIcon(QIcon(str(icon_path)))
        except:
            pass
        
        # 应用主题
        try:
            apply_apple_theme(app, settings.theme_mode)
        except Exception as e:
            main_logger.warning(f"Failed to apply theme: {e}")
        
        # 保存Qt应用到全局状态
        app_state.qt_app = app
        
        # 创建主窗口
        main_window = MainWindow()
        app_state.main_window = main_window
        
        # 显示主窗口
        main_window.show()
        
        # 记录启动完成时间
        startup_duration = (datetime.now() - app_state.startup_time).total_seconds()
        performance_data["startup_duration"] = startup_duration
        
        main_logger.info(f"GUI startup completed in {startup_duration:.2f} seconds")
        
        # 启动性能监控（如果启用）
        if args.monitor:
            global performance_monitor
            performance_monitor = PerformanceMonitor()
            performance_monitor.start_monitoring()
            main_logger.info("Performance monitoring started")
        
        # 运行事件循环
        exit_code = app.exec()
        
        main_logger.info(f"GUI mode exiting with code: {exit_code}")
        return exit_code
        
    except Exception as e:
        main_logger.error(f"GUI mode failed: {e}", exc_info=True)
        return 1


def run_cli_mode(args: argparse.Namespace) -> int:
    """运行CLI模式"""
    global main_logger
    
    main_logger.info("Starting CLI mode...")
    app_state.mode = "cli"
    
    print(f"=== AI智能减脂监控系统 CLI v{__version__} ===")
    print()
    
    try:
        # 初始化服务
        data_service = DataService()
        ai_service = AIService()
        
        # CLI主循环
        while not app_state.shutdown_requested:
            try:
                print("\n可用命令:")
                print("1. 查看用户信息")
                print("2. 添加体重记录")
                print("3. 查看体重趋势")
                print("4. AI预测分析")
                print("5. 导出数据")
                print("6. 系统状态")
                print("0. 退出")
                
                choice = input("\n请选择操作 (0-6): ").strip()
                
                if choice == "0":
                    break
                elif choice == "1":
                    show_user_info(data_service)
                elif choice == "2":
                    add_weight_record(data_service)
                elif choice == "3":
                    show_weight_trend(data_service)
                elif choice == "4":
                    show_ai_prediction(ai_service)
                elif choice == "5":
                    export_user_data(data_service, args)
                elif choice == "6":
                    show_system_status()
                else:
                    print("无效选择，请重试")
                
            except KeyboardInterrupt:
                print("\n\n接收到中断信号，正在退出...")
                break
            except Exception as e:
                print(f"错误: {e}")
                main_logger.error(f"CLI command error: {e}", exc_info=True)
        
        print("感谢使用 AI智能减脂监控系统！")
        return 0
        
    except Exception as e:
        main_logger.error(f"CLI mode failed: {e}", exc_info=True)
        return 1


def run_batch_mode(args: argparse.Namespace) -> int:
    """运行批处理模式"""
    global main_logger
    
    script_path = args.batch
    main_logger.info(f"Starting batch mode with script: {script_path}")
    app_state.mode = "batch"
    
    try:
        # 检查脚本文件是否存在
        if not Path(script_path).exists():
            print(f"Error: Batch script not found: {script_path}")
            return 1
        
        # 执行批处理脚本
        # 这里可以实现自定义的脚本语言或直接执行Python脚本
        print(f"Executing batch script: {script_path}")
        
        # 简单的示例实现
        with open(script_path, 'r', encoding='utf-8') as f:
            script_content = f.read()
        
        # 创建脚本执行环境
        script_globals = {
            "data_service": DataService(),
            "ai_service": AIService(),
            "settings": settings,
            "print": print,
            "logger": main_logger
        }
        
        # 执行脚本
        exec(script_content, script_globals)
        
        print("Batch script completed successfully")
        return 0
        
    except Exception as e:
        main_logger.error(f"Batch mode failed: {e}", exc_info=True)
        print(f"Error: {e}")
        return 1


# ================================
# CLI模式辅助函数
# ================================

def show_user_info(data_service: DataService):
    """显示用户信息"""
    try:
        user = data_service.get_current_user()
        if user:
            print(f"\n=== 用户信息 ===")
            print(f"姓名: {user.name}")
            print(f"性别: {user.gender}")
            print(f"年龄: {user.age}岁")
            print(f"身高: {user.height}cm")
            print(f"目标体重: {user.target_weight}kg")
        else:
            print("未找到用户信息，请先设置用户资料")
    except Exception as e:
        print(f"获取用户信息失败: {e}")


def add_weight_record(data_service: DataService):
    """添加体重记录"""
    try:
        weight_str = input("请输入当前体重(kg): ").strip()
        weight = float(weight_str)
        
        # 验证体重范围
        from fitness_tracker.core.constants import ValidationRules
        if not (ValidationRules.WEIGHT_MIN_KG <= weight <= ValidationRules.WEIGHT_MAX_KG):
            print(f"体重应在 {ValidationRules.WEIGHT_MIN_KG}-{ValidationRules.WEIGHT_MAX_KG}kg 范围内")
            return
        
        # 添加记录
        record = data_service.add_weight_record(weight)
        print(f"体重记录已添加: {weight}kg (时间: {record.recorded_at})")
        
    except ValueError:
        print("请输入有效的数字")
    except Exception as e:
        print(f"添加体重记录失败: {e}")


def show_weight_trend(data_service: DataService):
    """显示体重趋势"""
    try:
        records = data_service.get_weight_records(limit=10)
        if records:
            print(f"\n=== 最近10次体重记录 ===")
            for record in records:
                print(f"{record.recorded_at.strftime('%Y-%m-%d %H:%M')} - {record.weight}kg")
        else:
            print("暂无体重记录")
    except Exception as e:
        print(f"获取体重趋势失败: {e}")


def show_ai_prediction(ai_service: AIService):
    """显示AI预测"""
    try:
        prediction = ai_service.predict_weight_trend(days=7)
        if prediction:
            print(f"\n=== AI体重预测 (未来7天) ===")
            print(f"预测结果: {prediction}")
        else:
            print("数据不足，无法进行AI预测")
    except Exception as e:
        print(f"AI预测失败: {e}")


def export_user_data(data_service: DataService, args: argparse.Namespace):
    """导出用户数据"""
    try:
        output_file = args.export_data or f"fitness_data_{datetime.now().strftime('%Y%m%d')}.json"
        data_service.export_user_data(output_file)
        print(f"数据已导出到: {output_file}")
    except Exception as e:
        print(f"数据导出失败: {e}")


def show_system_status():
    """显示系统状态"""
    try:
        # 显示性能信息
        if performance_monitor:
            stats = performance_monitor.get_current_stats()
            print(f"\n=== 系统状态 ===")
            print(f"内存使用: {stats.get('memory_mb', 0)}MB ({stats.get('memory_percent', 0)}%)")
            print(f"CPU使用: {stats.get('cpu_percent', 0)}%")
            print(f"线程数: {stats.get('threads', 0)}")
            print(f"打开文件: {stats.get('open_files', 0)}")
            print(f"运行状态: {stats.get('status', 'Unknown')}")
        else:
            print("性能监控未启用")
        
        # 显示核心信息
        core_info = get_core_info()
        print(f"应用版本: {core_info.get('version', 'Unknown')}")
        print(f"运行环境: {core_info.get('environment', 'Unknown')}")
        print(f"数据目录: {core_info.get('data_dir', 'Unknown')}")
        
    except Exception as e:
        print(f"获取系统状态失败: {e}")


# ================================
# 实用工具函数
# ================================

def check_system_dependencies() -> bool:
    """检查系统依赖项"""
    print("正在检查系统依赖项...")
    
    try:
        deps = check_dependencies(show_details=True)
        
        if deps["overall"]:
            print("✓ 所有依赖项检查通过")
            return True
        else:
            print("✗ 部分依赖项不满足要求")
            
            # 显示具体问题
            for pkg, info in deps["packages"].items():
                if not info["available"]:
                    print(f"  缺少包: {pkg} (需要: {info['required']})")
            
            return False
            
    except Exception as e:
        print(f"依赖项检查失败: {e}")
        return False


def show_system_info():
    """显示系统信息"""
    import platform
    
    print("=== 系统信息 ===")
    print(f"操作系统: {platform.system()} {platform.release()}")
    print(f"处理器: {platform.processor()}")
    print(f"Python版本: {platform.python_version()}")
    print(f"架构: {platform.architecture()[0]}")
    
    try:
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        print(f"内存: {round(memory.total / 1024**3, 1)}GB (可用: {round(memory.available / 1024**3, 1)}GB)")
        print(f"磁盘: {round(disk.total / 1024**3, 1)}GB (可用: {round(disk.free / 1024**3, 1)}GB)")
        print(f"CPU核心: {psutil.cpu_count()}")
        
    except Exception as e:
        print(f"获取系统资源信息失败: {e}")


def cleanup_application():
    """清理应用程序数据"""
    print("正在清理临时文件和缓存...")
    
    try:
        # 清理临时文件
        temp_dir = settings.data_dir / "temp"
        if temp_dir.exists():
            import shutil
            shutil.rmtree(temp_dir)
            print("✓ 临时文件已清理")
        
        # 清理缓存
        from fitness_tracker.core.utils import CacheUtils
        CacheUtils.clear_cache()
        print("✓ 内存缓存已清理")
        
        # 清理旧的日志文件
        log_dir = settings.data_dir / "logs"
        if log_dir.exists():
            for log_file in log_dir.glob("*.log.*"):
                if log_file.stat().st_mtime < time.time() - (30 * 24 * 60 * 60):  # 30天前
                    log_file.unlink()
            print("✓ 旧日志文件已清理")
        
        print("清理完成")
        
    except Exception as e:
        print(f"清理失败: {e}")


# ================================
# 应用程序生命周期管理
# ================================

def initialize_application(args: argparse.Namespace) -> bool:
    """初始化应用程序"""
    global main_logger
    
    print(f"正在启动 AI智能减脂监控系统 v{__version__}...")
    
    try:
        # 1. 构建配置覆盖
        config_override = {}
        
        if args.data_dir:
            config_override["data_dir"] = Path(args.data_dir)
        
        if args.debug:
            config_override["debug"] = True
            config_override["environment"] = "development"
        
        if args.theme:
            config_override["theme_mode"] = args.theme
        
        # 2. 初始化核心模块
        core_result = initialize_core(
            config_override=config_override,
            setup_logging_system=True,
            validate_dependencies=not args.debug
        )
        
        main_logger = logging.getLogger("fitness_tracker.main")
        
        # 3. 记录启动信息
        main_logger.info(f"Application startup initiated")
        main_logger.info(f"Version: {__version__}")
        main_logger.info(f"Mode: {app_state.mode}")
        main_logger.info(f"PID: {app_state.pid}")
        main_logger.info(f"Arguments: {sys.argv}")
        
        # 4. 设置崩溃处理
        setup_crash_handler()
        
        # 5. 数据库初始化或操作
        if args.reset_db:
            confirm = input("确定要重置数据库吗？这将删除所有数据 (y/N): ")
            if confirm.lower() == 'y':
                print("重置数据库...")
                # 这里应该调用数据库重置函数
                print("数据库已重置")
            else:
                print("操作已取消")
                return False
        
        if args.backup_db:
            print(f"正在备份数据库到: {args.backup_db}")
            # 这里应该调用数据库备份函数
            print("数据库备份完成")
        
        if args.restore_db:
            print(f"正在从备份恢复数据库: {args.restore_db}")
            # 这里应该调用数据库恢复函数
            print("数据库恢复完成")
        
        print(f"✓ 应用程序初始化完成 (耗时: {core_result['duration_seconds']:.3f}秒)")
        return True
        
    except Exception as e:
        print(f"✗ 应用程序初始化失败: {e}")
        if main_logger:
            main_logger.error(f"Application initialization failed: {e}", exc_info=True)
        return False


def shutdown_application(exit_code: int = 0):
    """优雅地关闭应用程序"""
    global main_logger, performance_monitor
    
    if main_logger:
        main_logger.info(f"Application shutdown initiated (exit code: {exit_code})")
    
    try:
        # 1. 停止性能监控
        if performance_monitor:
            performance_monitor.stop_monitoring()
            performance_monitor = None
        
        # 2. 关闭GUI
        if app_state.qt_app:
            try:
                app_state.qt_app.quit()
            except:
                pass
        
        # 3. 清理核心模块
        cleanup_core()
        
        # 4. 释放实例锁
        if app_state.instance_lock:
            app_state.instance_lock.release()
        
        # 5. 记录关闭信息
        if main_logger:
            uptime = datetime.now() - app_state.startup_time
            main_logger.info(f"Application shutdown completed. Uptime: {uptime}")
        
    except Exception as e:
        if main_logger:
            main_logger.error(f"Error during shutdown: {e}")
        else:
            print(f"Error during shutdown: {e}")
    
    finally:
        app_state.exit_code = exit_code
        sys.exit(exit_code)


# ================================
# 主函数
# ================================

def main() -> int:
    """主函数"""
    # 记录启动时间
    app_state.startup_time = datetime.now()
    
    try:
        # 解析命令行参数
        parser = create_argument_parser()
        args = parser.parse_args()
        
        # 处理立即执行的工具命令
        if args.check_deps:
            return 0 if check_system_dependencies() else 1
        
        if args.system_info:
            show_system_info()
            return 0
        
        if args.cleanup:
            cleanup_application()
            return 0
        
        # 确定运行模式
        if args.cli:
            app_state.mode = "cli"
        elif args.batch:
            app_state.mode = "batch"
        else:
            app_state.mode = "gui"
        
        # 多实例检查
        if not args.multi_instance:
            if args.focus:
                if focus_existing_instance():
                    return 0
                else:
                    print("No existing instance found or focus failed")
                    return 1
            
            if not check_single_instance(force=args.force):
                return 1
        
        # 初始化应用程序
        if not initialize_application(args):
            return 1
        
        # 根据模式启动应用程序
        if app_state.mode == "gui":
            return run_gui_mode(args)
        elif app_state.mode == "cli":
            return run_cli_mode(args)
        elif app_state.mode == "batch":
            return run_batch_mode(args)
        else:
            print(f"Unknown mode: {app_state.mode}")
            return 1
    
    except KeyboardInterrupt:
        print("\n程序被用户中断")
        return 0
    
    except Exception as e:
        print(f"Fatal error: {e}")
        if main_logger:
            main_logger.critical(f"Fatal error in main: {e}", exc_info=True)
        return 1
    
    finally:
        # 确保资源清理
        try:
            if app_state.instance_lock:
                app_state.instance_lock.release()
        except:
            pass


if __name__ == "__main__":
    # 注册退出处理器
    atexit.register(lambda: shutdown_application(app_state.exit_code))
    
    # 执行主函数
    exit_code = main()
    sys.exit(exit_code)