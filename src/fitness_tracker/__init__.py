"""
AI智能减脂监控系统 - 项目主包初始化文件
文件位置: src/fitness_tracker/__init__.py

功能特性:
- 整个项目的主入口点和公共接口
- 应用程序级别的配置和生命周期管理
- 模块间依赖关系的统一管理
- 版本信息和项目元数据管理
- 开发调试和生产部署支持
- 快速启动和便利函数
- 全局错误处理和监控
- 插件系统和扩展管理
- 性能监控和资源管理
- 多环境配置和切换
"""

import sys
import os
import traceback
import warnings
import threading
import time
import atexit
from pathlib import Path
from typing import Dict, Any, List, Optional, Union, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import logging

# 项目元数据和版本信息
__version__ = "1.0.0"
__version_info__ = (1, 0, 0)
__author__ = "AI Fitness Lab"
__author_email__ = "support@fitness-ai-lab.com"
__maintainer__ = "AI Fitness Lab Development Team"
__maintainer_email__ = "dev@fitness-ai-lab.com"
__description__ = "AI智能减脂监控系统 - 基于机器学习的个性化健身追踪平台"
__long_description__ = """
AI智能减脂监控系统是一个基于PyQt6和机器学习技术的桌面应用程序，
专为健身爱好者和减脂人群设计。系统提供智能的体重预测、TDEE计算、
营养分析、运动追踪等功能，采用苹果风格的现代化界面设计。

主要特性：
- 基于AI的体重变化预测
- 个性化TDEE和营养需求计算
- 美观的数据可视化图表
- 完整的运动和饮食记录
- 智能的健康建议和提醒
- 数据导入导出和备份功能
"""

__license__ = "MIT"
__url__ = "https://github.com/fitness-ai-lab/fitness-tracker"
__download_url__ = "https://github.com/fitness-ai-lab/fitness-tracker/releases"
__bugtrack_url__ = "https://github.com/fitness-ai-lab/fitness-tracker/issues"
__keywords__ = ["fitness", "health", "ai", "machine-learning", "weight-loss", "nutrition", "exercise"]
__classifiers__ = [
    "Development Status :: 4 - Beta",
    "Intended Audience :: End Users/Desktop",
    "License :: OSI Approved :: MIT License",
    "Operating System :: OS Independent",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Topic :: Scientific/Engineering :: Artificial Intelligence",
    "Topic :: Software Development :: Libraries :: Application Frameworks",
    "Environment :: X11 Applications :: Qt",
]

# 应用程序状态枚举
class AppState(Enum):
    """应用程序状态"""
    UNINITIALIZED = "uninitialized"
    INITIALIZING = "initializing"
    INITIALIZED = "initialized"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class InitializationPhase(Enum):
    """初始化阶段"""
    PRE_INIT = "pre_init"
    CORE_INIT = "core_init"
    MODELS_INIT = "models_init"
    SERVICES_INIT = "services_init"
    AI_INIT = "ai_init"
    UI_INIT = "ui_init"
    POST_INIT = "post_init"
    COMPLETE = "complete"


@dataclass
class AppInfo:
    """应用程序信息"""
    name: str = "AI智能减脂监控系统"
    version: str = __version__
    state: AppState = AppState.UNINITIALIZED
    initialization_phase: InitializationPhase = InitializationPhase.PRE_INIT
    start_time: Optional[datetime] = None
    initialization_time: Optional[datetime] = None
    last_error: Optional[Exception] = None
    modules_loaded: List[str] = None
    features_enabled: Dict[str, bool] = None
    performance_metrics: Dict[str, Any] = None

    def __post_init__(self):
        if self.modules_loaded is None:
            self.modules_loaded = []
        if self.features_enabled is None:
            self.features_enabled = {}
        if self.performance_metrics is None:
            self.performance_metrics = {}


# 全局应用程序状态管理
_app_info = AppInfo()
_app_lock = threading.Lock()
_initialization_callbacks = []
_shutdown_callbacks = []
_error_handlers = []
_logger = None

# 模块导入缓存
_imported_modules = {}
_import_errors = {}

# 性能监控
_performance_start_time = time.time()
_memory_peak = 0


def _setup_basic_logging():
    """设置基础日志系统"""
    global _logger

    if _logger is not None:
        return _logger

    _logger = logging.getLogger("fitness_tracker")
    _logger.setLevel(logging.INFO)

    if not _logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.INFO)

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        _logger.addHandler(handler)

    return _logger


def _update_app_state(new_state: AppState, phase: Optional[InitializationPhase] = None):
    """更新应用程序状态"""
    global _app_info

    with _app_lock:
        _app_info.state = new_state
        if phase is not None:
            _app_info.initialization_phase = phase

        if _logger:
            _logger.debug(f"应用状态更新: {new_state.value}" +
                         (f" - {phase.value}" if phase else ""))


def _safe_import(module_name: str, description: str = None) -> Any:
    """
    安全导入模块

    Args:
        module_name: 模块名称
        description: 模块描述

    Returns:
        导入的模块对象，失败时返回None
    """
    global _imported_modules, _import_errors

    if module_name in _imported_modules:
        return _imported_modules[module_name]

    try:
        if module_name.startswith('.'):
            # 相对导入
            module = __import__(module_name, package=__name__, level=1)
        else:
            # 绝对导入
            module = __import__(module_name, fromlist=[''])

        _imported_modules[module_name] = module
        _app_info.modules_loaded.append(module_name)

        if _logger:
            desc = description or module_name
            _logger.debug(f"模块导入成功: {desc}")

        return module

    except ImportError as e:
        _import_errors[module_name] = e
        if _logger:
            desc = description or module_name
            _logger.warning(f"模块导入失败: {desc} - {e}")
        return None
    except Exception as e:
        _import_errors[module_name] = e
        if _logger:
            desc = description or module_name
            _logger.error(f"模块导入错误: {desc} - {e}")
        return None


def _import_core_modules():
    """导入核心模块"""
    global core, settings

    _update_app_state(AppState.INITIALIZING, InitializationPhase.CORE_INIT)

    # 导入核心模块
    core = _safe_import('.core', '核心模块')
    if core is None:
        raise ImportError("核心模块导入失败，无法继续初始化")

    # 获取设置对象
    try:
        from .core import settings, get_settings
        _app_info.features_enabled['core'] = True
        _logger.info("核心模块初始化完成")
    except Exception as e:
        _logger.error(f"核心模块配置获取失败: {e}")
        raise


def _import_models():
    """导入数据模型模块"""
    _update_app_state(AppState.INITIALIZING, InitializationPhase.MODELS_INIT)

    models = _safe_import('.models', '数据模型')
    if models:
        _app_info.features_enabled['models'] = True
        _logger.info("数据模型模块加载完成")
    else:
        _logger.warning("数据模型模块加载失败")
        _app_info.features_enabled['models'] = False


def _import_services():
    """导入业务服务模块"""
    _update_app_state(AppState.INITIALIZING, InitializationPhase.SERVICES_INIT)

    services = _safe_import('.services', '业务服务')
    if services:
        _app_info.features_enabled['services'] = True
        _logger.info("业务服务模块加载完成")
    else:
        _logger.warning("业务服务模块加载失败")
        _app_info.features_enabled['services'] = False


def _import_ai_modules():
    """导入AI/ML模块"""
    _update_app_state(AppState.INITIALIZING, InitializationPhase.AI_INIT)

    ai = _safe_import('.ai', 'AI/ML模块')
    if ai:
        _app_info.features_enabled['ai'] = True
        _logger.info("AI/ML模块加载完成")
    else:
        _logger.warning("AI/ML模块加载失败，智能功能将不可用")
        _app_info.features_enabled['ai'] = False


def _import_ui_modules():
    """导入用户界面模块"""
    _update_app_state(AppState.INITIALIZING, InitializationPhase.UI_INIT)

    ui = _safe_import('.ui', '用户界面')
    if ui:
        _app_info.features_enabled['ui'] = True
        _logger.info("用户界面模块加载完成")
    else:
        _logger.warning("用户界面模块加载失败")
        _app_info.features_enabled['ui'] = False


def _import_utils_modules():
    """导入工具模块"""
    utils = _safe_import('.utils', '工具模块')
    if utils:
        _app_info.features_enabled['utils'] = True
        _logger.info("工具模块加载完成")
    else:
        _logger.warning("工具模块加载失败")
        _app_info.features_enabled['utils'] = False


def _check_system_requirements():
    """检查系统要求"""
    requirements_met = True
    issues = []

    # 检查Python版本
    if sys.version_info < (3, 10):
        requirements_met = False
        issues.append(f"Python 3.10+ 需要，当前版本: {sys.version_info.major}.{sys.version_info.minor}")

    # 检查必需的第三方库
    required_packages = [
        ('PyQt6', 'PyQt6'),
        ('pandas', 'pandas'),
        ('numpy', 'numpy'),
        ('sklearn', 'scikit-learn'),
        ('plotly', 'plotly'),
    ]

    for import_name, package_name in required_packages:
        try:
            __import__(import_name)
        except ImportError:
            requirements_met = False
            issues.append(f"缺少必需包: {package_name}")

    # 检查系统资源
    try:
        import psutil

        # 检查内存
        memory_gb = psutil.virtual_memory().total / (1024**3)
        if memory_gb < 2.0:
            issues.append(f"内存不足: {memory_gb:.1f}GB (推荐 4GB+)")

        # 检查磁盘空间
        disk_gb = psutil.disk_usage('/').free / (1024**3)
        if disk_gb < 0.5:
            issues.append(f"磁盘空间不足: {disk_gb:.1f}GB (需要 0.5GB+)")

    except ImportError:
        issues.append("无法检查系统资源 (psutil未安装)")

    if issues:
        for issue in issues:
            _logger.warning(f"系统要求检查: {issue}")

    return requirements_met, issues


def _monitor_performance():
    """监控性能指标"""
    global _memory_peak

    try:
        import psutil
        import gc

        # 内存使用
        process = psutil.Process()
        memory_mb = process.memory_info().rss / (1024 * 1024)
        _memory_peak = max(_memory_peak, memory_mb)

        # CPU使用率
        cpu_percent = process.cpu_percent()

        # 垃圾回收统计
        gc_stats = gc.get_stats()

        _app_info.performance_metrics.update({
            'memory_current_mb': round(memory_mb, 1),
            'memory_peak_mb': round(_memory_peak, 1),
            'cpu_percent': round(cpu_percent, 1),
            'gc_collections': sum(stat['collections'] for stat in gc_stats),
            'gc_collected': sum(stat['collected'] for stat in gc_stats),
            'threads_count': threading.active_count(),
            'uptime_seconds': round(time.time() - _performance_start_time, 1)
        })

    except Exception as e:
        _logger.debug(f"性能监控失败: {e}")


def register_initialization_callback(callback: Callable[[], None]):
    """注册初始化回调函数"""
    _initialization_callbacks.append(callback)


def register_shutdown_callback(callback: Callable[[], None]):
    """注册关闭回调函数"""
    _shutdown_callbacks.append(callback)


def register_error_handler(handler: Callable[[Exception], None]):
    """注册错误处理器"""
    _error_handlers.append(handler)


def _run_callbacks(callbacks: List[Callable], description: str):
    """执行回调函数列表"""
    for callback in callbacks:
        try:
            callback()
        except Exception as e:
            _logger.error(f"{description}回调执行失败: {callback.__name__} - {e}")


def _handle_error(error: Exception, context: str = "unknown"):
    """处理错误"""
    _app_info.last_error = error
    _update_app_state(AppState.ERROR)

    error_msg = f"错误发生在 {context}: {error}"
    _logger.error(error_msg, exc_info=True)

    # 执行错误处理器
    for handler in _error_handlers:
        try:
            handler(error)
        except Exception as handler_error:
            _logger.error(f"错误处理器执行失败: {handler_error}")


def initialize_application(
    config_override: Optional[Dict[str, Any]] = None,
    check_requirements: bool = True,
    load_all_modules: bool = True,
    enable_monitoring: bool = True
) -> Dict[str, Any]:
    """
    初始化整个应用程序

    Args:
        config_override: 配置覆盖选项
        check_requirements: 是否检查系统要求
        load_all_modules: 是否加载所有模块
        enable_monitoring: 是否启用性能监控

    Returns:
        初始化结果信息
    """
    global _app_info, _logger

    start_time = time.time()

    try:
        # 设置基础日志
        _logger = _setup_basic_logging()
        _logger.info("开始初始化 AI智能减脂监控系统...")

        _update_app_state(AppState.INITIALIZING, InitializationPhase.PRE_INIT)
        _app_info.start_time = datetime.now()

        # 检查系统要求
        if check_requirements:
            requirements_met, issues = _check_system_requirements()
            if not requirements_met:
                raise RuntimeError(f"系统要求不满足: {'; '.join(issues)}")

        # 导入核心模块
        _import_core_modules()

        # 初始化核心系统
        if hasattr(core, 'initialize_core'):
            core_result = core.initialize_core(
                config_override=config_override,
                setup_logging_system=True,
                validate_dependencies=check_requirements
            )
            _logger.info(f"核心系统初始化完成: {core_result['status']}")

        if load_all_modules:
            # 按顺序导入所有模块
            _import_models()
            _import_services()
            _import_ai_modules()
            _import_ui_modules()
            _import_utils_modules()

        _update_app_state(AppState.INITIALIZING, InitializationPhase.POST_INIT)

        # 执行初始化回调
        _run_callbacks(_initialization_callbacks, "初始化")

        # 启用性能监控
        if enable_monitoring:
            _monitor_performance()

        # 标记初始化完成
        _app_info.initialization_time = datetime.now()
        _update_app_state(AppState.INITIALIZED, InitializationPhase.COMPLETE)

        initialization_duration = time.time() - start_time

        result = {
            "status": "success",
            "app_name": _app_info.name,
            "version": __version__,
            "initialized_at": _app_info.initialization_time,
            "duration_seconds": round(initialization_duration, 3),
            "modules_loaded": len(_app_info.modules_loaded),
            "features_enabled": _app_info.features_enabled,
            "import_errors": len(_import_errors),
            "performance_metrics": _app_info.performance_metrics
        }

        _logger.info(f"应用程序初始化完成 (耗时: {initialization_duration:.3f}秒)")
        _logger.info(f"已加载模块: {len(_app_info.modules_loaded)}")
        _logger.info(f"可用功能: {sum(_app_info.features_enabled.values())}/{len(_app_info.features_enabled)}")

        return result

    except Exception as e:
        _handle_error(e, "应用程序初始化")
        raise RuntimeError(f"应用程序初始化失败: {e}") from e


def start_application() -> bool:
    """
    启动应用程序

    Returns:
        启动是否成功
    """
    try:
        if _app_info.state != AppState.INITIALIZED:
            raise RuntimeError(f"应用程序未正确初始化，当前状态: {_app_info.state.value}")

        _update_app_state(AppState.STARTING)
        _logger.info("正在启动应用程序...")

        # 检查UI模块是否可用
        if not _app_info.features_enabled.get('ui', False):
            raise RuntimeError("用户界面模块不可用，无法启动图形界面")

        # 启动主窗口
        ui_module = _imported_modules.get('.ui')
        if ui_module and hasattr(ui_module, 'start_main_window'):
            _update_app_state(AppState.RUNNING)
            _logger.info("应用程序启动成功")

            # 启动UI
            return ui_module.start_main_window()
        else:
            raise RuntimeError("找不到主窗口启动函数")

    except Exception as e:
        _handle_error(e, "应用程序启动")
        return False


def shutdown_application(force: bool = False) -> bool:
    """
    关闭应用程序

    Args:
        force: 是否强制关闭

    Returns:
        关闭是否成功
    """
    try:
        _update_app_state(AppState.STOPPING)
        _logger.info("正在关闭应用程序...")

        # 执行关闭回调
        _run_callbacks(_shutdown_callbacks, "关闭")

        # 清理各个模块
        if hasattr(core, 'cleanup_core'):
            core.cleanup_core()

        # 监控最终性能指标
        _monitor_performance()

        uptime = _app_info.performance_metrics.get('uptime_seconds', 0)
        peak_memory = _app_info.performance_metrics.get('memory_peak_mb', 0)

        _logger.info(f"应用程序运行时间: {uptime:.1f}秒")
        _logger.info(f"峰值内存使用: {peak_memory:.1f}MB")

        _update_app_state(AppState.STOPPED)
        _logger.info("应用程序关闭完成")

        return True

    except Exception as e:
        _logger.error(f"应用程序关闭失败: {e}")
        if force:
            sys.exit(1)
        return False


def restart_application() -> bool:
    """重启应用程序"""
    try:
        _logger.info("正在重启应用程序...")

        if shutdown_application():
            # 重新初始化
            initialize_application()
            return start_application()

        return False

    except Exception as e:
        _logger.error(f"应用程序重启失败: {e}")
        return False


def get_app_info() -> AppInfo:
    """获取应用程序信息"""
    _monitor_performance()
    return _app_info


def get_app_status() -> Dict[str, Any]:
    """获取应用程序状态"""
    _monitor_performance()

    return {
        "name": _app_info.name,
        "version": __version__,
        "state": _app_info.state.value,
        "initialization_phase": _app_info.initialization_phase.value,
        "start_time": _app_info.start_time.isoformat() if _app_info.start_time else None,
        "initialization_time": _app_info.initialization_time.isoformat() if _app_info.initialization_time else None,
        "uptime_seconds": _app_info.performance_metrics.get('uptime_seconds', 0),
        "modules_loaded": _app_info.modules_loaded,
        "features_enabled": _app_info.features_enabled,
        "performance_metrics": _app_info.performance_metrics,
        "last_error": str(_app_info.last_error) if _app_info.last_error else None,
        "import_errors": {module: str(error) for module, error in _import_errors.items()}
    }


def is_initialized() -> bool:
    """检查应用程序是否已初始化"""
    return _app_info.state in [AppState.INITIALIZED, AppState.STARTING, AppState.RUNNING]


def is_running() -> bool:
    """检查应用程序是否正在运行"""
    return _app_info.state == AppState.RUNNING


def get_version_info() -> Dict[str, Any]:
    """获取版本信息"""
    return {
        "version": __version__,
        "version_info": __version_info__,
        "author": __author__,
        "description": __description__,
        "license": __license__,
        "url": __url__,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "platform": sys.platform,
        "keywords": __keywords__,
        "classifiers": __classifiers__
    }


def check_for_updates() -> Dict[str, Any]:
    """检查更新（占位符实现）"""
    return {
        "current_version": __version__,
        "latest_version": __version__,
        "update_available": False,
        "update_url": __download_url__,
        "release_notes": ""
    }


def create_diagnostic_report() -> Dict[str, Any]:
    """创建诊断报告"""
    _monitor_performance()

    report = {
        "timestamp": datetime.now().isoformat(),
        "app_info": get_app_status(),
        "version_info": get_version_info(),
        "system_info": {
            "python_version": sys.version,
            "platform": sys.platform,
            "executable": sys.executable,
            "path": sys.path[:5]  # 只包含前5个路径
        },
        "modules": {
            "loaded": _app_info.modules_loaded,
            "import_errors": {module: str(error) for module, error in _import_errors.items()}
        },
        "performance": _app_info.performance_metrics,
        "features": _app_info.features_enabled
    }

    # 添加系统资源信息
    try:
        import psutil

        report["system_resources"] = {
            "cpu_count": psutil.cpu_count(),
            "memory_total_gb": round(psutil.virtual_memory().total / (1024**3), 1),
            "memory_available_gb": round(psutil.virtual_memory().available / (1024**3), 1),
            "disk_total_gb": round(psutil.disk_usage('/').total / (1024**3), 1),
            "disk_free_gb": round(psutil.disk_usage('/').free / (1024**3), 1)
        }
    except ImportError:
        report["system_resources"] = {"error": "psutil not available"}

    return report


# 便利函数
def quick_start(
    ui_mode: bool = True,
    minimal: bool = False,
    config_file: Optional[str] = None
) -> bool:
    """
    快速启动应用程序

    Args:
        ui_mode: 是否启动图形界面
        minimal: 是否最小化启动（只加载必需模块）
        config_file: 配置文件路径

    Returns:
        启动是否成功
    """
    try:
        # 加载配置覆盖
        config_override = {}
        if config_file and os.path.exists(config_file):
            import json
            with open(config_file, 'r', encoding='utf-8') as f:
                config_override = json.load(f)

        # 初始化应用程序
        init_result = initialize_application(
            config_override=config_override,
            load_all_modules=not minimal,
            check_requirements=not minimal
        )

        if ui_mode:
            return start_application()
        else:
            _update_app_state(AppState.RUNNING)
            return True

    except Exception as e:
        print(f"快速启动失败: {e}")
        return False


def debug_mode():
    """启用调试模式"""
    _setup_basic_logging()
    _logger.setLevel(logging.DEBUG)

    for handler in _logger.handlers:
        handler.setLevel(logging.DEBUG)

    _logger.debug("调试模式已启用")


# 自动清理注册
atexit.register(lambda: shutdown_application(force=True))

# 模块级导出
__all__ = [
    # 版本和元数据
    "__version__",
    "__version_info__",
    "__author__",
    "__description__",
    "__license__",
    "__url__",

    # 核心类和枚举
    "AppState",
    "InitializationPhase",
    "AppInfo",

    # 主要函数
    "initialize_application",
    "start_application",
    "shutdown_application",
    "restart_application",

    # 状态查询
    "get_app_info",
    "get_app_status",
    "is_initialized",
    "is_running",
    "get_version_info",

    # 回调注册
    "register_initialization_callback",
    "register_shutdown_callback",
    "register_error_handler",

    # 便利函数
    "quick_start",
    "debug_mode",
    "check_for_updates",
    "create_diagnostic_report",
]

# 模块级初始化（导入时执行）
_setup_basic_logging()

if __name__ == "__main__":
    # 命令行模式
    print("=== AI智能减脂监控系统 ===")
    print(f"版本: {__version__}")
    print(f"作者: {__author__}")
    print()

    # 创建诊断报告
    print("正在生成诊断报告...")
    try:
        # 初始化系统
        init_result = initialize_application(check_requirements=True)
        print(f"✓ 初始化成功 (耗时: {init_result['duration_seconds']}s)")
        print(f"✓ 已加载模块: {init_result['modules_loaded']}")
        print(f"✓ 可用功能: {sum(init_result['features_enabled'].values())}")

        # 生成报告
        report = create_diagnostic_report()
        print("\n=== 诊断报告 ===")
        print(f"应用状态: {report['app_info']['state']}")
        print(f"运行时间: {report['performance']['uptime_seconds']}秒")
        print(f"内存使用: {report['performance']['memory_current_mb']}MB")

        if report['modules']['import_errors']:
            print(f"导入错误: {len(report['modules']['import_errors'])}")
            for module, error in report['modules']['import_errors'].items():
                print(f"  - {module}: {error}")

    except Exception as e:
        print(f"✗ 初始化失败: {e}")
        import traceback
        traceback.print_exc()

    print("\n诊断完成！")