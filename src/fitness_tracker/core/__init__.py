"""
AI智能减脂监控系统 - Core核心模块包初始化
文件位置: src/fitness_tracker/core/__init__.py

功能特性:
- 核心模块的统一导出接口
- 版本信息和模块元数据
- 模块级别的初始化和配置
- 公共API的统一访问入口
- 依赖检查和环境验证
- 日志系统的早期初始化
- 核心组件的自动注册
- 开发调试和性能监控支持
"""

import sys
import os
import logging
import warnings
from pathlib import Path
from typing import Dict, Any, List, Optional, Union
from datetime import datetime

# 版本和元数据信息
__version__ = "1.0.0"
__author__ = "AI Fitness Lab"
__email__ = "support@fitness-ai-lab.com"
__description__ = "AI智能减脂监控系统核心模块"
__license__ = "MIT"
__url__ = "https://github.com/fitness-ai-lab/fitness-tracker"

# 模块元数据
__all__ = [
    # 版本和元数据
    "__version__",
    "__author__",
    "__email__",
    "__description__",

    # 核心配置
    "settings",
    "get_settings",
    "reload_settings",

    # 常量定义
    "AppConstants",
    "NutritionConstants",
    "BMRFormulas",
    "TDEEMultipliers",
    "BodyMetrics",
    "ExerciseType",
    "ExerciseIntensity",
    "WorkoutSplit",
    "MuscleGroup",
    "EXERCISE_METS",
    "TimeConstants",
    "ErrorCode",
    "StatusCode",
    "ValidationRules",
    "ThemeConstants",

    # 异常类
    "FitnessTrackerException",
    "ExceptionSeverity",
    "ExceptionCategory",
    "ValidationError",
    "DatabaseError",
    "AIModelError",
    "UIError",
    "FileOperationError",
    "NetworkError",
    "SecurityError",
    "ConfigurationError",

    # 具体异常
    "InvalidWeightError",
    "InvalidHeightError",
    "InvalidAgeError",
    "InvalidBodyFatError",
    "InvalidCalorieError",
    "DatabaseConnectionError",
    "ModelNotFoundError",
    "FileNotFoundError",

    # 异常处理工具
    "exception_handler",
    "database_exception_handler",
    "ai_model_exception_handler",
    "validation_exception_handler",
    "exception_analyzer",

    # 工具函数类
    "FitnessCalculator",
    "DataFormatter",
    "DateTimeUtils",
    "StringUtils",
    "FileUtils",
    "CryptoUtils",
    "UnitConverter",
    "CacheUtils",
    "StatsUtils",
    "UXUtils",

    # 核心初始化函数
    "initialize_core",
    "cleanup_core",
    "get_core_info",
    "check_dependencies",
    "setup_logging",
]

# 模块级别的状态追踪
_core_initialized = False
_initialization_time = None
_core_logger = None

# 依赖项检查结果缓存
_dependency_check_cache = {}


def _check_python_version():
    """检查Python版本兼容性"""
    required_version = (3, 10)
    current_version = sys.version_info[:2]

    if current_version < required_version:
        raise RuntimeError(
            f"Python {required_version[0]}.{required_version[1]}+ required, "
            f"but {current_version[0]}.{current_version[1]} found"
        )


def _check_required_dependencies():
    """检查必需的依赖项"""
    required_packages = {
        "PyQt6": "PyQt6",
        "pandas": "pandas",
        "numpy": "numpy",
        "scikit-learn": "sklearn",
        "plotly": "plotly",
        "pydantic": "pydantic",
        "cryptography": "cryptography"
    }

    missing_packages = []

    for package_name, import_name in required_packages.items():
        if import_name not in _dependency_check_cache:
            try:
                __import__(import_name)
                _dependency_check_cache[import_name] = True
            except ImportError:
                _dependency_check_cache[import_name] = False
                missing_packages.append(package_name)

    if missing_packages:
        packages_str = ", ".join(missing_packages)
        raise ImportError(
            f"Missing required packages: {packages_str}. "
            f"Please install with: pip install {packages_str}"
        )


def _setup_early_logging():
    """设置早期日志系统"""
    global _core_logger

    if _core_logger is not None:
        return _core_logger

    # 创建核心模块专用的日志器
    _core_logger = logging.getLogger("fitness_tracker.core")
    _core_logger.setLevel(logging.INFO)

    # 如果还没有处理器，添加一个基本的控制台处理器
    if not _core_logger.handlers:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        console_handler.setFormatter(formatter)

        _core_logger.addHandler(console_handler)

    return _core_logger


def _import_core_modules():
    """导入并验证所有核心模块"""
    global settings

    try:
        # 导入配置模块
        from .config import settings, get_settings, reload_settings
        _core_logger.debug("配置模块导入成功")

        # 导入常量模块
        from .constants import (
            AppConstants, NutritionConstants, BMRFormulas, TDEEMultipliers,
            BodyMetrics, ExerciseType, ExerciseIntensity, WorkoutSplit,
            MuscleGroup, EXERCISE_METS, TimeConstants, ErrorCode, StatusCode,
            ValidationRules, ThemeConstants
        )
        _core_logger.debug("常量模块导入成功")

        # 导入异常模块
        from .exceptions import (
            FitnessTrackerException, ExceptionSeverity, ExceptionCategory,
            ValidationError, DatabaseError, AIModelError, UIError,
            FileOperationError, NetworkError, SecurityError, ConfigurationError,
            InvalidWeightError, InvalidHeightError, InvalidAgeError,
            InvalidBodyFatError, InvalidCalorieError, DatabaseConnectionError,
            ModelNotFoundError, FileNotFoundError, exception_handler,
            database_exception_handler, ai_model_exception_handler,
            validation_exception_handler, exception_analyzer
        )
        _core_logger.debug("异常处理模块导入成功")

        # 导入工具模块
        from .utils import (
            FitnessCalculator, DataFormatter, DateTimeUtils, StringUtils,
            FileUtils, CryptoUtils, UnitConverter, CacheUtils, StatsUtils,
            UXUtils
        )
        _core_logger.debug("工具函数模块导入成功")

        # 将导入的对象添加到全局命名空间
        globals().update(locals())

        return True

    except Exception as e:
        _core_logger.error(f"核心模块导入失败: {e}")
        raise ImportError(f"Failed to import core modules: {e}") from e


def _validate_core_configuration():
    """验证核心配置的完整性"""
    try:
        # 检查配置对象是否正确初始化
        if not hasattr(settings, 'app_name') or not settings.app_name:
            raise ValueError("应用程序名称未配置")

        if not hasattr(settings, 'data_dir') or not settings.data_dir:
            raise ValueError("数据目录未配置")

        # 验证必要的目录是否存在
        required_dirs = [
            settings.data_dir,
            settings.data_dir / "database",
            settings.data_dir / "models",
            settings.data_dir / "logs"
        ]

        for directory in required_dirs:
            if not directory.exists():
                _core_logger.warning(f"目录不存在，将创建: {directory}")
                directory.mkdir(parents=True, exist_ok=True)

        _core_logger.info("核心配置验证通过")
        return True

    except Exception as e:
        _core_logger.error(f"配置验证失败: {e}")
        return False


def setup_logging(config_override: Optional[Dict[str, Any]] = None) -> logging.Logger:
    """
    设置完整的日志系统

    Args:
        config_override: 日志配置覆盖

    Returns:
        配置好的日志器
    """
    global _core_logger

    try:
        # 获取日志配置
        log_config = settings.logging
        if config_override:
            for key, value in config_override.items():
                setattr(log_config, key, value)

        # 确保日志目录存在
        log_dir = settings.data_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)

        # 创建应用程序主日志器
        app_logger = logging.getLogger("fitness_tracker")
        app_logger.setLevel(getattr(logging, log_config.log_level.value))

        # 清除现有处理器
        app_logger.handlers.clear()

        # 添加文件处理器
        from logging.handlers import RotatingFileHandler

        file_handler = RotatingFileHandler(
            log_dir / log_config.app_log_file,
            maxBytes=log_config.max_file_size,
            backupCount=log_config.backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(getattr(logging, log_config.file_log_level.value))

        # 添加控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, log_config.console_log_level.value))

        # 设置格式器
        formatter = logging.Formatter(
            log_config.log_format,
            datefmt=log_config.date_format
        )

        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        # 添加处理器到日志器
        app_logger.addHandler(file_handler)
        app_logger.addHandler(console_handler)

        # 设置错误日志处理器
        error_handler = RotatingFileHandler(
            log_dir / log_config.error_log_file,
            maxBytes=log_config.max_file_size,
            backupCount=log_config.backup_count,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        app_logger.addHandler(error_handler)

        # 更新核心日志器
        _core_logger = app_logger.getChild("core")

        _core_logger.info("日志系统初始化完成")
        return app_logger

    except Exception as e:
        # 如果日志设置失败，至少保证基本的控制台输出
        print(f"Warning: Failed to setup logging: {e}")
        return _core_logger or logging.getLogger("fitness_tracker")


def check_dependencies(show_details: bool = False) -> Dict[str, Any]:
    """
    检查系统依赖项

    Args:
        show_details: 是否显示详细信息

    Returns:
        依赖检查结果
    """
    results = {
        "python_version": {
            "required": "3.10+",
            "current": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "satisfied": sys.version_info >= (3, 10)
        },
        "packages": {},
        "system": {},
        "overall": True
    }

    # 检查Python包
    required_packages = {
        "PyQt6": ">=6.4.0",
        "pandas": ">=1.5.0",
        "numpy": ">=1.21.0",
        "scikit-learn": ">=1.1.0",
        "plotly": ">=5.10.0",
        "pydantic": ">=1.10.0",
        "cryptography": ">=3.4.0"
    }

    for package, version_req in required_packages.items():
        try:
            if package == "PyQt6":
                import PyQt6
                installed_version = PyQt6.QtCore.PYQT_VERSION_STR
            elif package == "pandas":
                import pandas
                installed_version = pandas.__version__
            elif package == "numpy":
                import numpy
                installed_version = numpy.__version__
            elif package == "scikit-learn":
                import sklearn
                installed_version = sklearn.__version__
            elif package == "plotly":
                import plotly
                installed_version = plotly.__version__
            elif package == "pydantic":
                import pydantic
                installed_version = pydantic.VERSION
            elif package == "cryptography":
                import cryptography
                installed_version = cryptography.__version__

            results["packages"][package] = {
                "required": version_req,
                "installed": installed_version,
                "available": True
            }

        except ImportError:
            results["packages"][package] = {
                "required": version_req,
                "installed": None,
                "available": False
            }
            results["overall"] = False

    # 检查系统资源
    import psutil

    results["system"] = {
        "memory_gb": round(psutil.virtual_memory().total / (1024**3), 1),
        "disk_space_gb": round(psutil.disk_usage('/').free / (1024**3), 1),
        "cpu_count": psutil.cpu_count(),
        "platform": sys.platform
    }

    # 推荐的最小系统要求
    min_requirements = {
        "memory_gb": 4.0,
        "disk_space_gb": 1.0,
        "cpu_count": 2
    }

    for key, min_val in min_requirements.items():
        if results["system"][key] < min_val:
            results["overall"] = False
            results["system"][f"{key}_warning"] = f"低于推荐值 {min_val}"

    if show_details:
        _core_logger.info("依赖检查结果:")
        _core_logger.info(f"  Python: {results['python_version']['current']} (需要: {results['python_version']['required']})")

        for pkg, info in results["packages"].items():
            status = "✓" if info["available"] else "✗"
            installed = info["installed"] or "未安装"
            _core_logger.info(f"  {status} {pkg}: {installed} (需要: {info['required']})")

        _core_logger.info(f"  系统内存: {results['system']['memory_gb']}GB")
        _core_logger.info(f"  可用磁盘空间: {results['system']['disk_space_gb']}GB")

    return results


def initialize_core(
    config_override: Optional[Dict[str, Any]] = None,
    setup_logging_system: bool = True,
    validate_dependencies: bool = True
) -> Dict[str, Any]:
    """
    初始化核心模块

    Args:
        config_override: 配置覆盖选项
        setup_logging_system: 是否设置日志系统
        validate_dependencies: 是否验证依赖项

    Returns:
        初始化结果信息
    """
    global _core_initialized, _initialization_time, _core_logger

    if _core_initialized:
        return {"status": "already_initialized", "time": _initialization_time}

    initialization_start = datetime.now()

    try:
        # 1. 检查Python版本
        _check_python_version()

        # 2. 设置早期日志
        _core_logger = _setup_early_logging()
        _core_logger.info("开始初始化核心模块...")

        # 3. 检查依赖项
        if validate_dependencies:
            _check_required_dependencies()
            dep_results = check_dependencies(show_details=True)
            if not dep_results["overall"]:
                _core_logger.warning("某些依赖项不满足要求，可能影响功能")

        # 4. 导入核心模块
        _import_core_modules()

        # 5. 应用配置覆盖
        if config_override:
            for key, value in config_override.items():
                if hasattr(settings, key):
                    setattr(settings, key, value)
                    _core_logger.debug(f"配置覆盖: {key} = {value}")

        # 6. 验证配置
        if not _validate_core_configuration():
            raise RuntimeError("核心配置验证失败")

        # 7. 设置完整的日志系统
        if setup_logging_system:
            setup_logging()

        # 8. 初始化缓存系统
        from .utils import CacheUtils
        CacheUtils.clear_cache()  # 清理任何遗留缓存

        # 9. 注册异常分析器
        from .exceptions import exception_analyzer
        _core_logger.info("异常分析器已注册")

        # 10. 标记初始化完成
        _initialization_time = datetime.now()
        _core_initialized = True

        initialization_duration = (_initialization_time - initialization_start).total_seconds()

        result = {
            "status": "success",
            "initialized_at": _initialization_time,
            "duration_seconds": round(initialization_duration, 3),
            "app_name": settings.app_name,
            "version": __version__,
            "environment": settings.environment.value,
            "data_dir": str(settings.data_dir),
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        }

        _core_logger.info(f"核心模块初始化完成 (耗时: {initialization_duration:.3f}秒)")
        return result

    except Exception as e:
        error_msg = f"核心模块初始化失败: {e}"
        if _core_logger:
            _core_logger.error(error_msg, exc_info=True)
        else:
            print(error_msg)

        raise RuntimeError(error_msg) from e


def cleanup_core() -> bool:
    """
    清理核心模块资源

    Returns:
        清理是否成功
    """
    global _core_initialized, _initialization_time

    if not _core_initialized:
        return True

    try:
        _core_logger.info("开始清理核心模块资源...")

        # 清理缓存
        from .utils import CacheUtils
        CacheUtils.clear_cache()
        _core_logger.debug("缓存已清理")

        # 关闭日志处理器
        for handler in logging.getLogger("fitness_tracker").handlers:
            handler.close()

        # 重置状态
        _core_initialized = False
        _initialization_time = None

        _core_logger.info("核心模块资源清理完成")
        return True

    except Exception as e:
        if _core_logger:
            _core_logger.error(f"核心模块清理失败: {e}")
        else:
            print(f"Error during core cleanup: {e}")
        return False


def get_core_info() -> Dict[str, Any]:
    """
    获取核心模块信息

    Returns:
        核心模块信息字典
    """
    info = {
        "name": "fitness_tracker.core",
        "version": __version__,
        "author": __author__,
        "description": __description__,
        "initialized": _core_initialized,
        "initialization_time": _initialization_time,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "platform": sys.platform,
    }

    if _core_initialized:
        info.update({
            "app_name": settings.app_name,
            "environment": settings.environment.value,
            "data_dir": str(settings.data_dir),
            "config_dir": str(settings.config_dir),
            "debug_mode": settings.debug,
        })

        # 添加缓存信息
        try:
            from .utils import CacheUtils
            info["cache_info"] = CacheUtils.cache_info()
        except:
            pass

        # 添加异常统计
        try:
            from .exceptions import exception_analyzer
            info["exception_summary"] = exception_analyzer.get_exception_summary(days=1)
        except:
            pass

    return info


def is_core_initialized() -> bool:
    """检查核心模块是否已初始化"""
    return _core_initialized


def get_initialization_time() -> Optional[datetime]:
    """获取初始化时间"""
    return _initialization_time


# 模块级别的自动初始化（可选）
def _auto_initialize():
    """自动初始化（如果环境变量允许）"""
    auto_init = os.environ.get("FITNESS_TRACKER_AUTO_INIT", "false").lower()

    if auto_init in ("true", "1", "yes", "on"):
        try:
            initialize_core(validate_dependencies=False)
        except Exception as e:
            warnings.warn(f"自动初始化失败: {e}", UserWarning)


# 导入时的警告和检查
def _import_time_checks():
    """导入时的检查和警告"""
    try:
        # 检查Python版本
        _check_python_version()

        # 设置基本日志
        _setup_early_logging()

        # 导入核心模块
        _import_core_modules()

    except Exception as e:
        warnings.warn(f"核心模块导入时发生错误: {e}", ImportWarning)


# 在导入时执行检查
_import_time_checks()

# 如果环境变量设置，执行自动初始化
_auto_initialize()

# 添加模块清理函数到退出处理
import atexit
atexit.register(cleanup_core)


# 模块级别的便利函数
def quick_start(config_file: Optional[str] = None) -> Dict[str, Any]:
    """
    快速启动核心模块

    Args:
        config_file: 配置文件路径

    Returns:
        初始化结果
    """
    config_override = {}

    if config_file:
        import json
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config_override = json.load(f)
        except Exception as e:
            warnings.warn(f"无法加载配置文件 {config_file}: {e}")

    return initialize_core(
        config_override=config_override,
        setup_logging_system=True,
        validate_dependencies=True
    )


if __name__ == "__main__":
    # 模块测试和诊断
    print("=== AI智能减脂监控系统 - 核心模块诊断 ===")
    print(f"版本: {__version__}")
    print(f"作者: {__author__}")
    print(f"描述: {__description__}")
    print()

    # 检查依赖项
    print("正在检查依赖项...")
    deps = check_dependencies(show_details=True)
    print(f"依赖项检查: {'✓ 通过' if deps['overall'] else '✗ 失败'}")
    print()

    # 测试初始化
    print("正在初始化核心模块...")
    try:
        result = initialize_core()
        print(f"初始化: ✓ 成功 (耗时: {result['duration_seconds']}s)")

        # 显示核心信息
        info = get_core_info()
        print(f"应用名称: {info['app_name']}")
        print(f"运行环境: {info['environment']}")
        print(f"数据目录: {info['data_dir']}")

    except Exception as e:
        print(f"初始化: ✗ 失败 - {e}")

    print("\n核心模块诊断完成！")