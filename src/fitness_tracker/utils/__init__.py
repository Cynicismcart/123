"""
AI智能减脂监控系统 - Utils工具模块包初始化
文件位置: src/fitness_tracker/utils/__init__.py

功能特性:
- 工具模块的统一导出接口
- 安全、文件管理、格式化、验证工具的集成
- 模块级别的初始化和配置管理
- 工具函数的便捷访问和快捷方式
- 依赖检查和模块状态监控
- 工具性能分析和使用统计
- 自动化测试和验证系统
- 开发调试和性能优化支持
- 模块热重载和动态配置
"""

import sys
import os
import logging
import time
import threading
import warnings
from pathlib import Path
from typing import Dict, Any, List, Optional, Union, Callable, Type
from datetime import datetime, timedelta
from functools import wraps, lru_cache
from collections import defaultdict, deque

# 版本和元数据信息
__version__ = "1.0.0"
__author__ = "AI Fitness Lab Utils Team"
__email__ = "utils@fitness-ai-lab.com"
__description__ = "AI智能减脂监控系统工具模块集合"
__license__ = "MIT"

# 模块状态追踪
_utils_initialized = False
_initialization_time = None
_utils_logger = None
_module_stats = defaultdict(int)
_function_usage_stats = defaultdict(int)
_performance_metrics = defaultdict(list)
_error_log = deque(maxlen=100)

# 线程锁
_stats_lock = threading.Lock()
_init_lock = threading.Lock()

# 导出的公共接口
__all__ = [
    # 版本和元数据
    "__version__",
    "__author__",
    "__description__",

    # 安全工具 (security.py)
    "SecurityManager",
    "DataEncryption",
    "PrivacyProtection",
    "SecureStorage",
    "AuditLogger",
    "PermissionManager",
    "encrypt_sensitive_data",
    "decrypt_sensitive_data",
    "hash_data",
    "verify_hash",
    "generate_secure_token",
    "mask_sensitive_info",
    "sanitize_input",
    "validate_password_strength",
    "check_data_breach",

    # 文件管理工具 (file_manager.py)
    "FileManager",
    "BackupManager",
    "TempFileManager",
    "CompressionUtils",
    "FileSystemWatcher",
    "create_backup",
    "restore_backup",
    "compress_file",
    "decompress_file",
    "monitor_directory",
    "cleanup_temp_files",
    "get_file_metadata",
    "calculate_file_hash",
    "sync_directories",
    "batch_file_operations",

    # 格式化工具 (formatters.py)
    "DataFormatter",
    "NumberFormatter",
    "DateTimeFormatter",
    "TextFormatter",
    "HealthDataFormatter",
    "ReportFormatter",
    "format_weight",
    "format_height",
    "format_body_fat",
    "format_calories",
    "format_duration",
    "format_percentage",
    "format_currency",
    "format_file_size",
    "format_date_range",
    "format_relative_time",

    # 验证工具 (validators.py)
    "DataValidator",
    "HealthDataValidator",
    "InputValidator",
    "FileValidator",
    "NetworkValidator",
    "BusinessRuleValidator",
    "validate_weight",
    "validate_height",
    "validate_age",
    "validate_body_fat",
    "validate_calories",
    "validate_email",
    "validate_phone",
    "validate_file_type",
    "validate_json_schema",
    "validate_business_rules",

    # 工具模块管理
    "initialize_utils",
    "cleanup_utils",
    "get_utils_info",
    "get_module_stats",
    "get_performance_metrics",
    "register_tool_function",
    "performance_monitor",
    "usage_tracker",
    "benchmark_tool",

    # 便利函数和快捷方式
    "quick_encrypt",
    "quick_decrypt",
    "quick_backup",
    "quick_format",
    "quick_validate",
    "batch_process",
    "safe_execute",
    "retry_on_failure",
]


def _setup_utils_logging():
    """设置工具模块专用日志"""
    global _utils_logger

    if _utils_logger is not None:
        return _utils_logger

    _utils_logger = logging.getLogger("fitness_tracker.utils")
    _utils_logger.setLevel(logging.INFO)

    # 如果还没有处理器，添加基本控制台处理器
    if not _utils_logger.handlers:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        console_handler.setFormatter(formatter)
        _utils_logger.addHandler(console_handler)

    return _utils_logger


def _import_utils_modules():
    """导入并验证所有工具模块"""
    global _utils_logger

    try:
        # 导入安全工具模块
        from .security import (
            SecurityManager, DataEncryption, PrivacyProtection, SecureStorage,
            AuditLogger, PermissionManager, encrypt_sensitive_data,
            decrypt_sensitive_data, hash_data, verify_hash, generate_secure_token,
            mask_sensitive_info, sanitize_input, validate_password_strength,
            check_data_breach
        )
        _utils_logger.debug("安全工具模块导入成功")
        _module_stats["security_imports"] += 1

        # 导入文件管理模块
        from .file_manager import (
            FileManager, BackupManager, TempFileManager, CompressionUtils,
            FileSystemWatcher, create_backup, restore_backup, compress_file,
            decompress_file, monitor_directory, cleanup_temp_files,
            get_file_metadata, calculate_file_hash, sync_directories,
            batch_file_operations
        )
        _utils_logger.debug("文件管理模块导入成功")
        _module_stats["file_manager_imports"] += 1

        # 导入格式化工具模块
        from .formatters import (
            DataFormatter, NumberFormatter, DateTimeFormatter, TextFormatter,
            HealthDataFormatter, ReportFormatter, format_weight, format_height,
            format_body_fat, format_calories, format_duration, format_percentage,
            format_currency, format_file_size, format_date_range, format_relative_time
        )
        _utils_logger.debug("格式化工具模块导入成功")
        _module_stats["formatters_imports"] += 1

        # 导入验证工具模块
        from .validators import (
            DataValidator, HealthDataValidator, InputValidator, FileValidator,
            NetworkValidator, BusinessRuleValidator, validate_weight, validate_height,
            validate_age, validate_body_fat, validate_calories, validate_email,
            validate_phone, validate_file_type, validate_json_schema, validate_business_rules
        )
        _utils_logger.debug("验证工具模块导入成功")
        _module_stats["validators_imports"] += 1

        # 将导入的对象添加到全局命名空间
        globals().update(locals())

        return True

    except ImportError as e:
        _utils_logger.error(f"工具模块导入失败: {e}")
        _error_log.append({
            "timestamp": datetime.now(),
            "type": "import_error",
            "message": str(e),
            "module": "utils_init"
        })
        raise ImportError(f"Failed to import utils modules: {e}") from e

    except Exception as e:
        _utils_logger.error(f"工具模块导入过程中发生未知错误: {e}")
        _error_log.append({
            "timestamp": datetime.now(),
            "type": "unknown_error",
            "message": str(e),
            "module": "utils_init"
        })
        raise


def _validate_utils_environment():
    """验证工具模块运行环境"""
    validation_results = {
        "python_version": True,
        "required_packages": True,
        "file_permissions": True,
        "memory_available": True,
        "overall": True
    }

    try:
        # 检查Python版本
        if sys.version_info < (3, 10):
            validation_results["python_version"] = False
            validation_results["overall"] = False
            _utils_logger.warning(f"Python版本过低: {sys.version_info}")

        # 检查必需包
        required_packages = ["cryptography", "pathlib", "hashlib", "json", "gzip"]
        for package in required_packages:
            try:
                __import__(package)
            except ImportError:
                validation_results["required_packages"] = False
                validation_results["overall"] = False
                _utils_logger.warning(f"缺少必需包: {package}")

        # 检查文件权限（创建临时文件测试）
        try:
            import tempfile
            with tempfile.NamedTemporaryFile(delete=True) as tmp:
                tmp.write(b"test")
        except (OSError, IOError):
            validation_results["file_permissions"] = False
            validation_results["overall"] = False
            _utils_logger.warning("文件系统权限不足")

        # 检查内存使用情况
        try:
            import psutil
            memory = psutil.virtual_memory()
            if memory.available < 100 * 1024 * 1024:  # 100MB
                validation_results["memory_available"] = False
                validation_results["overall"] = False
                _utils_logger.warning(f"可用内存不足: {memory.available / 1024 / 1024:.1f}MB")
        except ImportError:
            # psutil可选，不影响整体验证
            pass

        return validation_results

    except Exception as e:
        _utils_logger.error(f"环境验证失败: {e}")
        _error_log.append({
            "timestamp": datetime.now(),
            "type": "validation_error",
            "message": str(e),
            "module": "utils_init"
        })
        return {"overall": False, "error": str(e)}


def performance_monitor(func_name: Optional[str] = None):
    """
    性能监控装饰器

    Args:
        func_name: 函数名称，用于统计
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            function_name = func_name or f"{func.__module__}.{func.__name__}"

            try:
                result = func(*args, **kwargs)
                execution_time = time.time() - start_time

                # 记录性能指标
                with _stats_lock:
                    _function_usage_stats[function_name] += 1
                    _performance_metrics[function_name].append(execution_time)

                    # 保持最近1000次调用的记录
                    if len(_performance_metrics[function_name]) > 1000:
                        _performance_metrics[function_name] = _performance_metrics[function_name][-1000:]

                # 如果执行时间过长，记录警告
                if execution_time > 5.0:  # 5秒阈值
                    _utils_logger.warning(f"函数 {function_name} 执行时间过长: {execution_time:.3f}s")

                return result

            except Exception as e:
                execution_time = time.time() - start_time
                _error_log.append({
                    "timestamp": datetime.now(),
                    "type": "function_error",
                    "function": function_name,
                    "message": str(e),
                    "execution_time": execution_time
                })
                raise

        return wrapper
    return decorator


def usage_tracker(category: str = "general"):
    """
    使用情况追踪装饰器

    Args:
        category: 功能分类
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            with _stats_lock:
                _module_stats[f"{category}_usage"] += 1
                _module_stats["total_function_calls"] += 1

            return func(*args, **kwargs)

        return wrapper
    return decorator


def register_tool_function(name: str, func: Callable, category: str = "custom"):
    """
    注册自定义工具函数

    Args:
        name: 函数名称
        func: 函数对象
        category: 功能分类
    """
    # 添加性能监控
    monitored_func = performance_monitor(f"custom.{name}")(func)

    # 添加到全局命名空间
    globals()[name] = monitored_func

    # 添加到__all__列表
    if name not in __all__:
        __all__.append(name)

    # 记录注册信息
    _module_stats[f"custom_functions_registered"] += 1
    _utils_logger.info(f"已注册自定义工具函数: {name} (分类: {category})")


def benchmark_tool(func: Callable, iterations: int = 100, *args, **kwargs) -> Dict[str, float]:
    """
    工具函数基准测试

    Args:
        func: 要测试的函数
        iterations: 迭代次数
        *args, **kwargs: 函数参数

    Returns:
        基准测试结果
    """
    times = []
    errors = 0

    _utils_logger.info(f"开始基准测试: {func.__name__} ({iterations}次迭代)")

    for i in range(iterations):
        try:
            start_time = time.time()
            func(*args, **kwargs)
            execution_time = time.time() - start_time
            times.append(execution_time)
        except Exception as e:
            errors += 1
            _utils_logger.debug(f"基准测试迭代 {i+1} 失败: {e}")

    if not times:
        return {"error": "所有迭代都失败"}

    import statistics

    results = {
        "iterations": len(times),
        "errors": errors,
        "min_time": min(times),
        "max_time": max(times),
        "mean_time": statistics.mean(times),
        "median_time": statistics.median(times),
        "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
        "total_time": sum(times),
        "success_rate": (len(times) / iterations) * 100
    }

    _utils_logger.info(f"基准测试完成: 平均 {results['mean_time']:.4f}s, 成功率 {results['success_rate']:.1f}%")
    return results


# 便利函数和快捷方式
@performance_monitor("quick_encrypt")
@usage_tracker("security")
def quick_encrypt(data: Union[str, bytes], password: Optional[str] = None) -> bytes:
    """
    快速数据加密

    Args:
        data: 要加密的数据
        password: 密码（可选）

    Returns:
        加密后的数据
    """
    try:
        return encrypt_sensitive_data(data, password)
    except NameError:
        _utils_logger.error("安全模块未正确导入，无法使用快速加密功能")
        raise RuntimeError("Security module not available")


@performance_monitor("quick_decrypt")
@usage_tracker("security")
def quick_decrypt(encrypted_data: bytes, password: Optional[str] = None) -> Union[str, bytes]:
    """
    快速数据解密

    Args:
        encrypted_data: 加密的数据
        password: 密码（可选）

    Returns:
        解密后的数据
    """
    try:
        return decrypt_sensitive_data(encrypted_data, password)
    except NameError:
        _utils_logger.error("安全模块未正确导入，无法使用快速解密功能")
        raise RuntimeError("Security module not available")


@performance_monitor("quick_backup")
@usage_tracker("file_manager")
def quick_backup(source_path: Union[str, Path], backup_dir: Optional[Union[str, Path]] = None) -> Path:
    """
    快速文件备份

    Args:
        source_path: 源文件路径
        backup_dir: 备份目录（可选）

    Returns:
        备份文件路径
    """
    try:
        return create_backup(source_path, backup_dir)
    except NameError:
        _utils_logger.error("文件管理模块未正确导入，无法使用快速备份功能")
        raise RuntimeError("File manager module not available")


@performance_monitor("quick_format")
@usage_tracker("formatters")
def quick_format(data: Any, format_type: str = "auto", **kwargs) -> str:
    """
    快速数据格式化

    Args:
        data: 要格式化的数据
        format_type: 格式化类型
        **kwargs: 格式化参数

    Returns:
        格式化后的字符串
    """
    try:
        if format_type == "weight" or (format_type == "auto" and isinstance(data, (int, float)) and 30 <= data <= 300):
            return format_weight(data, **kwargs)
        elif format_type == "calories" or (format_type == "auto" and isinstance(data, (int, float)) and 500 <= data <= 8000):
            return format_calories(data, **kwargs)
        elif format_type == "percentage":
            return format_percentage(data, **kwargs)
        elif format_type == "duration":
            return format_duration(data, **kwargs)
        else:
            # 使用通用格式化
            formatter = DataFormatter()
            return formatter.format_number(data, **kwargs)
    except NameError:
        _utils_logger.error("格式化模块未正确导入，无法使用快速格式化功能")
        raise RuntimeError("Formatters module not available")


@performance_monitor("quick_validate")
@usage_tracker("validators")
def quick_validate(data: Any, validation_type: str = "auto", **kwargs) -> bool:
    """
    快速数据验证

    Args:
        data: 要验证的数据
        validation_type: 验证类型
        **kwargs: 验证参数

    Returns:
        验证结果
    """
    try:
        if validation_type == "weight" or (validation_type == "auto" and isinstance(data, (int, float))):
            return validate_weight(data, **kwargs)
        elif validation_type == "email":
            return validate_email(data, **kwargs)
        elif validation_type == "phone":
            return validate_phone(data, **kwargs)
        else:
            # 使用通用验证器
            validator = DataValidator()
            return validator.validate(data, **kwargs)
    except NameError:
        _utils_logger.error("验证模块未正确导入，无法使用快速验证功能")
        raise RuntimeError("Validators module not available")


@performance_monitor("batch_process")
@usage_tracker("general")
def batch_process(
    items: List[Any],
    processor: Callable,
    batch_size: int = 100,
    show_progress: bool = False,
    error_handling: str = "continue"  # continue, stop, collect
) -> Dict[str, Any]:
    """
    批量处理工具

    Args:
        items: 要处理的项目列表
        processor: 处理函数
        batch_size: 批次大小
        show_progress: 是否显示进度
        error_handling: 错误处理策略

    Returns:
        处理结果统计
    """
    total_items = len(items)
    processed = 0
    errors = []
    results = []

    _utils_logger.info(f"开始批量处理 {total_items} 个项目，批次大小: {batch_size}")

    for i in range(0, total_items, batch_size):
        batch = items[i:i + batch_size]
        batch_results = []
        batch_errors = []

        for item in batch:
            try:
                result = processor(item)
                batch_results.append(result)
                processed += 1
            except Exception as e:
                error_info = {
                    "item": item,
                    "error": str(e),
                    "index": i + len(batch_results)
                }
                batch_errors.append(error_info)

                if error_handling == "stop":
                    _utils_logger.error(f"批量处理在项目 {processed} 处停止: {e}")
                    return {
                        "processed": processed,
                        "total": total_items,
                        "errors": errors + batch_errors,
                        "results": results + batch_results,
                        "status": "stopped"
                    }

        results.extend(batch_results)
        errors.extend(batch_errors)

        if show_progress:
            progress = ((i + batch_size) / total_items) * 100
            _utils_logger.info(f"批量处理进度: {progress:.1f}% ({processed}/{total_items})")

    success_rate = (processed / total_items) * 100 if total_items > 0 else 0

    summary = {
        "processed": processed,
        "total": total_items,
        "errors": errors,
        "results": results if error_handling == "collect" else len(results),
        "success_rate": success_rate,
        "status": "completed"
    }

    _utils_logger.info(f"批量处理完成: {processed}/{total_items} (成功率: {success_rate:.1f}%)")
    return summary


@performance_monitor("safe_execute")
@usage_tracker("general")
def safe_execute(
    func: Callable,
    *args,
    default_return: Any = None,
    max_retries: int = 0,
    retry_delay: float = 1.0,
    exception_types: tuple = (Exception,),
    **kwargs
) -> Any:
    """
    安全执行函数，带重试和异常处理

    Args:
        func: 要执行的函数
        *args: 函数参数
        default_return: 失败时的默认返回值
        max_retries: 最大重试次数
        retry_delay: 重试延迟（秒）
        exception_types: 要捕获的异常类型
        **kwargs: 函数关键字参数

    Returns:
        函数执行结果或默认值
    """
    for attempt in range(max_retries + 1):
        try:
            return func(*args, **kwargs)
        except exception_types as e:
            if attempt == max_retries:
                _utils_logger.error(f"函数 {func.__name__} 执行失败，已达最大重试次数: {e}")
                _error_log.append({
                    "timestamp": datetime.now(),
                    "type": "safe_execute_failed",
                    "function": func.__name__,
                    "attempts": attempt + 1,
                    "message": str(e)
                })
                return default_return
            else:
                _utils_logger.warning(f"函数 {func.__name__} 第 {attempt + 1} 次尝试失败，将重试: {e}")
                time.sleep(retry_delay)
        except Exception as e:
            # 未预期的异常类型，不重试
            _utils_logger.error(f"函数 {func.__name__} 发生未预期异常: {e}")
            _error_log.append({
                "timestamp": datetime.now(),
                "type": "unexpected_exception",
                "function": func.__name__,
                "message": str(e)
            })
            return default_return


def retry_on_failure(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """
    重试装饰器

    Args:
        max_retries: 最大重试次数
        delay: 初始延迟时间
        backoff: 延迟倍增因子
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries:
                        _utils_logger.error(f"函数 {func.__name__} 重试失败，已达最大重试次数: {e}")
                        raise
                    else:
                        _utils_logger.warning(f"函数 {func.__name__} 第 {attempt + 1} 次尝试失败，{current_delay:.1f}秒后重试: {e}")
                        time.sleep(current_delay)
                        current_delay *= backoff

        return wrapper
    return decorator


def initialize_utils(
    enable_performance_monitoring: bool = True,
    enable_usage_tracking: bool = True,
    validate_environment: bool = True
) -> Dict[str, Any]:
    """
    初始化工具模块

    Args:
        enable_performance_monitoring: 启用性能监控
        enable_usage_tracking: 启用使用统计
        validate_environment: 验证运行环境

    Returns:
        初始化结果
    """
    global _utils_initialized, _initialization_time

    with _init_lock:
        if _utils_initialized:
            return {"status": "already_initialized", "time": _initialization_time}

        initialization_start = datetime.now()

        try:
            # 1. 设置日志
            _setup_utils_logging()
            _utils_logger.info("开始初始化工具模块...")

            # 2. 验证环境
            if validate_environment:
                env_results = _validate_utils_environment()
                if not env_results["overall"]:
                    _utils_logger.warning("环境验证发现问题，可能影响部分功能")

            # 3. 导入所有工具模块
            _import_utils_modules()

            # 4. 初始化统计系统
            if enable_performance_monitoring or enable_usage_tracking:
                _module_stats["initialization_count"] += 1
                _utils_logger.debug("统计系统已启用")

            # 5. 运行自检
            self_test_results = _run_self_tests()

            # 6. 标记初始化完成
            _initialization_time = datetime.now()
            _utils_initialized = True

            initialization_duration = (_initialization_time - initialization_start).total_seconds()

            result = {
                "status": "success",
                "initialized_at": _initialization_time,
                "duration_seconds": round(initialization_duration, 3),
                "modules_loaded": len([k for k in _module_stats.keys() if k.endswith("_imports")]),
                "environment_validation": env_results if validate_environment else "skipped",
                "self_test_results": self_test_results,
                "performance_monitoring": enable_performance_monitoring,
                "usage_tracking": enable_usage_tracking
            }

            _utils_logger.info(f"工具模块初始化完成 (耗时: {initialization_duration:.3f}秒)")
            return result

        except Exception as e:
            error_msg = f"工具模块初始化失败: {e}"
            _utils_logger.error(error_msg, exc_info=True)
            _error_log.append({
                "timestamp": datetime.now(),
                "type": "initialization_error",
                "message": str(e),
                "module": "utils_init"
            })
            raise RuntimeError(error_msg) from e


def cleanup_utils() -> bool:
    """
    清理工具模块资源

    Returns:
        清理是否成功
    """
    global _utils_initialized, _initialization_time

    if not _utils_initialized:
        return True

    try:
        _utils_logger.info("开始清理工具模块资源...")

        # 清理统计数据
        with _stats_lock:
            _module_stats.clear()
            _function_usage_stats.clear()
            _performance_metrics.clear()
            _error_log.clear()

        # 重置状态
        _utils_initialized = False
        _initialization_time = None

        _utils_logger.info("工具模块资源清理完成")
        return True

    except Exception as e:
        _utils_logger.error(f"工具模块清理失败: {e}")
        return False


def get_utils_info() -> Dict[str, Any]:
    """获取工具模块信息"""
    info = {
        "name": "fitness_tracker.utils",
        "version": __version__,
        "author": __author__,
        "description": __description__,
        "initialized": _utils_initialized,
        "initialization_time": _initialization_time,
    }

    if _utils_initialized:
        with _stats_lock:
            info.update({
                "modules_imported": len([k for k in _module_stats.keys() if k.endswith("_imports")]),
                "total_function_calls": _module_stats.get("total_function_calls", 0),
                "custom_functions": _module_stats.get("custom_functions_registered", 0),
                "recent_errors": len(_error_log),
                "monitored_functions": len(_performance_metrics)
            })

    return info


def get_module_stats() -> Dict[str, Any]:
    """获取模块使用统计"""
    with _stats_lock:
        return {
            "module_stats": dict(_module_stats),
            "function_usage": dict(_function_usage_stats),
            "error_count": len(_error_log),
            "recent_errors": list(_error_log)[-10:] if _error_log else []
        }


def get_performance_metrics() -> Dict[str, Any]:
    """获取性能指标"""
    metrics = {}

    with _stats_lock:
        for func_name, times in _performance_metrics.items():
            if times:
                import statistics
                metrics[func_name] = {
                    "call_count": len(times),
                    "min_time": min(times),
                    "max_time": max(times),
                    "mean_time": statistics.mean(times),
                    "median_time": statistics.median(times),
                    "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
                    "total_time": sum(times)
                }

    return metrics


def _run_self_tests() -> Dict[str, bool]:
    """运行工具模块自检"""
    tests = {
        "security_module": False,
        "file_manager_module": False,
        "formatters_module": False,
        "validators_module": False,
        "performance_monitoring": False,
        "usage_tracking": False
    }

    try:
        # 测试安全模块
        test_data = "test_string"
        encrypted = quick_encrypt(test_data)
        decrypted = quick_decrypt(encrypted)
        tests["security_module"] = (test_data == decrypted)
    except:
        pass

    try:
        # 测试格式化模块
        formatted = quick_format(70.5, "weight")
        tests["formatters_module"] = isinstance(formatted, str) and "70.5" in formatted
    except:
        pass

    try:
        # 测试验证模块
        valid = quick_validate(70.5, "weight")
        tests["validators_module"] = valid is True
    except:
        pass

    try:
        # 测试性能监控
        @performance_monitor("self_test")
        def test_func():
            return "test"

        result = test_func()
        tests["performance_monitoring"] = result == "test"
    except:
        pass

    try:
        # 测试使用统计
        @usage_tracker("self_test")
        def test_usage():
            return True

        tests["usage_tracking"] = test_usage()
    except:
        pass

    return tests


# 导入时的自动检查
def _import_time_setup():
    """导入时的自动设置"""
    try:
        _setup_utils_logging()
        _import_utils_modules()
    except Exception as e:
        warnings.warn(f"工具模块导入时发生错误: {e}", ImportWarning)


# 执行导入时设置
_import_time_setup()

# 注册清理函数
import atexit
atexit.register(cleanup_utils)


if __name__ == "__main__":
    # 工具模块测试和诊断
    print("=== AI智能减脂监控系统 - 工具模块诊断 ===")
    print(f"版本: {__version__}")
    print(f"作者: {__author__}")
    print(f"描述: {__description__}")
    print()

    # 测试初始化
    print("正在初始化工具模块...")
    try:
        result = initialize_utils()
        print(f"初始化: ✓ 成功 (耗时: {result['duration_seconds']}s)")
        print(f"已加载模块: {result['modules_loaded']}")

        # 测试便利函数
        print("\n测试便利函数...")

        # 测试快速格式化
        formatted_weight = quick_format(70.567, "weight")
        print(f"格式化测试: {formatted_weight}")

        # 测试快速验证
        is_valid = quick_validate(70.5, "weight")
        print(f"验证测试: {is_valid}")

        # 测试批量处理
        test_items = [1, 2, 3, 4, 5]
        batch_result = batch_process(test_items, lambda x: x * 2, batch_size=2, show_progress=True)
        print(f"批量处理测试: 处理了 {batch_result['processed']}/{batch_result['total']} 个项目")

        # 显示统计信息
        info = get_utils_info()
        print(f"\n模块信息:")
        print(f"  函数调用总数: {info.get('total_function_calls', 0)}")
        print(f"  监控的函数数: {info.get('monitored_functions', 0)}")

    except Exception as e:
        print(f"初始化: ✗ 失败 - {e}")

    print("\n工具模块诊断完成！")