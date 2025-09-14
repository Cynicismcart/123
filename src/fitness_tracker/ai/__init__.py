"""
AI智能减脂监控系统 - AI模块包初始化系统
文件位置: src/fitness_tracker/ai/__init__.py

功能特性:
- AI模型统一管理和导出接口
- 智能模型注册和自动发现系统
- 模型加载缓存和生命周期管理
- GPU/CPU资源智能调度
- 模型版本控制和热更新
- AI性能监控和诊断系统
- 批量预测优化和并发控制
- AI异常处理和自动恢复
- 模型健康检查和状态监控
- 预测质量评估和反馈学习
- AI服务的统一配置管理
- 调试工具和性能分析
"""

import os
import sys
import threading
import time
import warnings
import weakref
from pathlib import Path
from typing import (
    Dict, List, Any, Optional, Union, Tuple, Type, Callable,
    Set, AsyncIterator, Iterator
)
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from abc import ABC, abstractmethod
import logging
import json
import pickle
import hashlib
from enum import Enum, auto

# 第三方库导入
try:
    import numpy as np
    import pandas as pd
    import joblib
    from sklearn.base import BaseEstimator
    from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
    import psutil
except ImportError as e:
    warnings.warn(f"某些AI功能需要额外的依赖包: {e}")

# 导入核心模块
try:
    from ..core import (
        settings, FitnessTrackerException, AIModelError, ModelNotFoundError,
        ModelLoadError, PredictionError, InsufficientDataError,
        CacheUtils, DataFormatter, FileUtils, StringUtils
    )
except ImportError:
    # 开发环境相对导入
    import sys
    sys.path.append(str(Path(__file__).parent.parent))
    from core import (
        settings, FitnessTrackerException, AIModelError, ModelNotFoundError,
        ModelLoadError, PredictionError, InsufficientDataError,
        CacheUtils, DataFormatter, FileUtils, StringUtils
    )

# 版本和元数据
__version__ = "1.0.0"
__author__ = "AI Fitness Lab"
__description__ = "AI智能减脂监控系统 - AI模块"

# 模块导出接口
__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    "__description__",

    # 基础类和接口
    "BaseAIModel",
    "AIModelManager",
    "ModelRegistry",
    "AIModelStatus",
    "ModelPerformance",

    # 具体AI模型
    "WeightPredictor",
    "TDEECalculator",
    "BodyCompositionAnalyzer",
    "RecommendationEngine",
    "ModelTrainer",

    # 管理和配置
    "ai_manager",
    "model_registry",
    "get_model",
    "load_model",
    "unload_model",
    "register_model",

    # 预测和分析
    "predict_weight",
    "calculate_tdee",
    "analyze_body_composition",
    "get_recommendations",
    "batch_predict",

    # 工具和诊断
    "get_ai_status",
    "run_diagnostics",
    "optimize_performance",
    "check_model_health",
    "get_resource_usage",

    # 初始化和清理
    "initialize_ai",
    "cleanup_ai",
    "reload_models",
    "update_models"
]


# ================================
# 枚举和数据类定义
# ================================

class AIModelStatus(Enum):
    """AI模型状态枚举"""
    UNLOADED = auto()      # 未加载
    LOADING = auto()       # 加载中
    LOADED = auto()        # 已加载
    READY = auto()         # 就绪可用
    BUSY = auto()          # 繁忙预测中
    ERROR = auto()         # 错误状态
    UPDATING = auto()      # 更新中
    DEPRECATED = auto()    # 已弃用


class ResourceType(Enum):
    """计算资源类型"""
    CPU = "cpu"
    GPU = "gpu"
    AUTO = "auto"


@dataclass
class ModelInfo:
    """模型信息数据类"""
    name: str
    version: str
    file_path: Path
    model_type: str
    description: str
    created_at: datetime
    updated_at: datetime
    file_size: int
    checksum: str
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelPerformance:
    """模型性能数据类"""
    model_name: str
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    rmse: float
    mae: float
    r2_score: float
    prediction_time_ms: float
    memory_usage_mb: float
    last_updated: datetime
    sample_count: int


@dataclass
class PredictionRequest:
    """预测请求数据类"""
    model_name: str
    input_data: Dict[str, Any]
    request_id: str
    timestamp: datetime
    priority: int = 1
    timeout_seconds: int = 30
    cache_result: bool = True


@dataclass
class PredictionResult:
    """预测结果数据类"""
    request_id: str
    model_name: str
    prediction: Any
    confidence: float
    processing_time_ms: float
    timestamp: datetime
    model_version: str
    input_hash: str
    metadata: Dict[str, Any] = field(default_factory=dict)


# ================================
# AI模型注册系统
# ================================

class ModelRegistry:
    """AI模型注册表"""

    def __init__(self):
        self._models: Dict[str, Type] = {}
        self._model_info: Dict[str, ModelInfo] = {}
        self._loaded_models: Dict[str, Any] = {}
        self._model_status: Dict[str, AIModelStatus] = {}
        self._lock = threading.RLock()
        self._logger = logging.getLogger(__name__ + ".ModelRegistry")

    def register(
        self,
        model_class: Type,
        name: Optional[str] = None,
        version: str = "1.0.0",
        description: str = "",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        注册AI模型类

        Args:
            model_class: 模型类
            name: 模型名称
            version: 版本号
            description: 描述
            metadata: 元数据

        Returns:
            注册的模型名称
        """
        with self._lock:
            model_name = name or model_class.__name__

            if model_name in self._models:
                self._logger.warning(f"模型 {model_name} 已存在，将覆盖")

            self._models[model_name] = model_class
            self._model_status[model_name] = AIModelStatus.UNLOADED

            # 创建模型信息
            info = ModelInfo(
                name=model_name,
                version=version,
                file_path=Path(""),  # 将在加载时设置
                model_type=model_class.__name__,
                description=description,
                created_at=datetime.now(),
                updated_at=datetime.now(),
                file_size=0,
                checksum="",
                metadata=metadata or {}
            )

            self._model_info[model_name] = info

            self._logger.info(f"已注册AI模型: {model_name} v{version}")
            return model_name

    def unregister(self, model_name: str) -> bool:
        """取消注册模型"""
        with self._lock:
            if model_name not in self._models:
                return False

            # 先卸载模型
            if model_name in self._loaded_models:
                self.unload(model_name)

            # 清除注册信息
            del self._models[model_name]
            del self._model_info[model_name]
            del self._model_status[model_name]

            self._logger.info(f"已取消注册模型: {model_name}")
            return True

    def load(
        self,
        model_name: str,
        model_path: Optional[Path] = None,
        **kwargs
    ) -> Any:
        """
        加载AI模型

        Args:
            model_name: 模型名称
            model_path: 模型文件路径
            **kwargs: 额外参数

        Returns:
            加载的模型实例
        """
        with self._lock:
            if model_name not in self._models:
                raise ModelNotFoundError(f"未找到注册的模型: {model_name}")

            if model_name in self._loaded_models:
                return self._loaded_models[model_name]

            try:
                self._model_status[model_name] = AIModelStatus.LOADING

                model_class = self._models[model_name]

                # 确定模型文件路径
                if model_path is None:
                    model_path = settings.get_models_path() / f"{model_name.lower()}.pkl"

                # 创建模型实例
                if model_path.exists():
                    # 从文件加载
                    model_instance = model_class.load_from_file(str(model_path), **kwargs)
                    self._logger.info(f"从文件加载模型: {model_path}")
                else:
                    # 创建新实例
                    model_instance = model_class(**kwargs)
                    self._logger.info(f"创建新模型实例: {model_name}")

                # 更新模型信息
                if model_path.exists():
                    self._model_info[model_name].file_path = model_path
                    self._model_info[model_name].file_size = model_path.stat().st_size
                    self._model_info[model_name].checksum = self._calculate_file_checksum(model_path)

                self._loaded_models[model_name] = model_instance
                self._model_status[model_name] = AIModelStatus.READY

                self._logger.info(f"成功加载AI模型: {model_name}")
                return model_instance

            except Exception as e:
                self._model_status[model_name] = AIModelStatus.ERROR
                raise ModelLoadError(f"加载模型 {model_name} 失败", cause=e)

    def unload(self, model_name: str) -> bool:
        """卸载模型"""
        with self._lock:
            if model_name not in self._loaded_models:
                return False

            try:
                model_instance = self._loaded_models[model_name]

                # 如果模型有清理方法，调用它
                if hasattr(model_instance, 'cleanup'):
                    model_instance.cleanup()

                del self._loaded_models[model_name]
                self._model_status[model_name] = AIModelStatus.UNLOADED

                self._logger.info(f"已卸载模型: {model_name}")
                return True

            except Exception as e:
                self._logger.error(f"卸载模型 {model_name} 失败: {e}")
                return False

    def get_model(self, model_name: str) -> Optional[Any]:
        """获取已加载的模型"""
        return self._loaded_models.get(model_name)

    def get_model_status(self, model_name: str) -> AIModelStatus:
        """获取模型状态"""
        return self._model_status.get(model_name, AIModelStatus.UNLOADED)

    def get_model_info(self, model_name: str) -> Optional[ModelInfo]:
        """获取模型信息"""
        return self._model_info.get(model_name)

    def list_models(self) -> List[str]:
        """列出所有注册的模型"""
        return list(self._models.keys())

    def list_loaded_models(self) -> List[str]:
        """列出已加载的模型"""
        return list(self._loaded_models.keys())

    def _calculate_file_checksum(self, file_path: Path) -> str:
        """计算文件校验和"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()


# ================================
# AI模型管理器
# ================================

class AIModelManager:
    """AI模型管理器"""

    def __init__(self):
        self.registry = ModelRegistry()
        self._performance_cache: Dict[str, ModelPerformance] = {}
        self._prediction_cache: Dict[str, PredictionResult] = {}
        self._resource_monitor = ResourceMonitor()
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="AI")
        self._logger = logging.getLogger(__name__ + ".AIModelManager")
        self._initialized = False

        # 性能统计
        self._prediction_stats = {
            "total_predictions": 0,
            "successful_predictions": 0,
            "failed_predictions": 0,
            "cache_hits": 0,
            "average_response_time": 0.0
        }

    def initialize(self) -> bool:
        """初始化AI模型管理器"""
        if self._initialized:
            return True

        try:
            self._logger.info("初始化AI模型管理器...")

            # 自动注册模型
            self._auto_register_models()

            # 加载默认模型
            self._load_default_models()

            # 启动资源监控
            self._resource_monitor.start()

            self._initialized = True
            self._logger.info("AI模型管理器初始化完成")
            return True

        except Exception as e:
            self._logger.error(f"AI模型管理器初始化失败: {e}")
            return False

    def cleanup(self):
        """清理资源"""
        try:
            # 卸载所有模型
            for model_name in self.registry.list_loaded_models():
                self.registry.unload(model_name)

            # 停止资源监控
            self._resource_monitor.stop()

            # 关闭线程池
            self._executor.shutdown(wait=True)

            self._initialized = False
            self._logger.info("AI模型管理器清理完成")

        except Exception as e:
            self._logger.error(f"清理AI资源失败: {e}")

    def _auto_register_models(self):
        """自动注册AI模型"""
        try:
            # 导入并注册模型类
            from .base_model import BaseAIModel
            from .weight_predictor import WeightPredictor
            from .tdee_calculator import TDEECalculator
            from .body_composition import BodyCompositionAnalyzer
            from .recommendation import RecommendationEngine
            from .model_trainer import ModelTrainer

            # 注册模型
            models_to_register = [
                (WeightPredictor, "weight_predictor", "1.0.0", "体重预测AI模型"),
                (TDEECalculator, "tdee_calculator", "1.0.0", "TDEE智能计算模型"),
                (BodyCompositionAnalyzer, "body_composition", "1.0.0", "身体成分分析模型"),
                (RecommendationEngine, "recommendation", "1.0.0", "智能推荐引擎"),
                (ModelTrainer, "model_trainer", "1.0.0", "AI模型训练器")
            ]

            for model_class, name, version, description in models_to_register:
                self.registry.register(
                    model_class=model_class,
                    name=name,
                    version=version,
                    description=description
                )

            self._logger.info(f"自动注册了 {len(models_to_register)} 个AI模型")

        except Exception as e:
            self._logger.error(f"自动注册模型失败: {e}")

    def _load_default_models(self):
        """加载默认需要的模型"""
        default_models = ["weight_predictor", "tdee_calculator"]

        for model_name in default_models:
            try:
                self.registry.load(model_name)
            except Exception as e:
                self._logger.warning(f"加载默认模型 {model_name} 失败: {e}")

    @CacheUtils.cached(ttl=300)  # 5分钟缓存
    def predict(
        self,
        model_name: str,
        input_data: Dict[str, Any],
        **kwargs
    ) -> PredictionResult:
        """
        执行AI预测

        Args:
            model_name: 模型名称
            input_data: 输入数据
            **kwargs: 额外参数

        Returns:
            预测结果
        """
        start_time = time.time()
        request_id = StringUtils.generate_random_string(16)

        try:
            # 检查模型状态
            status = self.registry.get_model_status(model_name)
            if status != AIModelStatus.READY:
                if status == AIModelStatus.UNLOADED:
                    self.registry.load(model_name)
                else:
                    raise PredictionError(f"模型 {model_name} 状态异常: {status}")

            # 获取模型实例
            model = self.registry.get_model(model_name)
            if model is None:
                raise ModelNotFoundError(f"模型 {model_name} 未找到")

            # 生成输入数据哈希
            input_hash = hashlib.md5(
                json.dumps(input_data, sort_keys=True).encode()
            ).hexdigest()

            # 检查缓存
            cache_key = f"{model_name}:{input_hash}"
            if cache_key in self._prediction_cache:
                self._prediction_stats["cache_hits"] += 1
                cached_result = self._prediction_cache[cache_key]
                self._logger.debug(f"缓存命中: {model_name}")
                return cached_result

            # 设置模型状态为忙碌
            self.registry._model_status[model_name] = AIModelStatus.BUSY

            # 执行预测
            prediction = model.predict(input_data, **kwargs)

            # 计算置信度（如果模型支持）
            confidence = 0.8  # 默认值
            if hasattr(model, 'predict_proba'):
                confidence = float(np.max(model.predict_proba([input_data])))
            elif hasattr(model, 'confidence_score'):
                confidence = model.confidence_score(input_data)

            # 创建预测结果
            processing_time = (time.time() - start_time) * 1000
            result = PredictionResult(
                request_id=request_id,
                model_name=model_name,
                prediction=prediction,
                confidence=confidence,
                processing_time_ms=processing_time,
                timestamp=datetime.now(),
                model_version=self.registry.get_model_info(model_name).version,
                input_hash=input_hash,
                metadata=kwargs
            )

            # 缓存结果
            self._prediction_cache[cache_key] = result

            # 更新统计
            self._prediction_stats["total_predictions"] += 1
            self._prediction_stats["successful_predictions"] += 1
            self._update_average_response_time(processing_time)

            # 恢复模型状态
            self.registry._model_status[model_name] = AIModelStatus.READY

            self._logger.debug(f"预测完成: {model_name}, 耗时: {processing_time:.2f}ms")
            return result

        except Exception as e:
            # 错误统计
            self._prediction_stats["total_predictions"] += 1
            self._prediction_stats["failed_predictions"] += 1

            # 恢复模型状态
            if model_name in self.registry._model_status:
                self.registry._model_status[model_name] = AIModelStatus.READY

            raise PredictionError(f"预测失败: {model_name}", cause=e)

    def batch_predict(
        self,
        requests: List[PredictionRequest],
        max_workers: Optional[int] = None
    ) -> List[PredictionResult]:
        """
        批量预测

        Args:
            requests: 预测请求列表
            max_workers: 最大工作线程数

        Returns:
            预测结果列表
        """
        if not requests:
            return []

        max_workers = max_workers or min(len(requests), 4)
        results = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 提交所有预测任务
            future_to_request = {
                executor.submit(
                    self.predict,
                    req.model_name,
                    req.input_data,
                    timeout=req.timeout_seconds
                ): req for req in requests
            }

            # 收集结果
            for future in as_completed(future_to_request):
                request = future_to_request[future]
                try:
                    result = future.result(timeout=request.timeout_seconds)
                    results.append(result)
                except Exception as e:
                    self._logger.error(f"批量预测失败 {request.model_name}: {e}")
                    # 创建错误结果
                    error_result = PredictionResult(
                        request_id=request.request_id,
                        model_name=request.model_name,
                        prediction=None,
                        confidence=0.0,
                        processing_time_ms=0.0,
                        timestamp=datetime.now(),
                        model_version="unknown",
                        input_hash="",
                        metadata={"error": str(e)}
                    )
                    results.append(error_result)

        return results

    def _update_average_response_time(self, new_time: float):
        """更新平均响应时间"""
        current_avg = self._prediction_stats["average_response_time"]
        total_predictions = self._prediction_stats["successful_predictions"]

        if total_predictions == 1:
            self._prediction_stats["average_response_time"] = new_time
        else:
            # 指数移动平均
            alpha = 0.1
            self._prediction_stats["average_response_time"] = (
                alpha * new_time + (1 - alpha) * current_avg
            )

    def get_model_performance(self, model_name: str) -> Optional[ModelPerformance]:
        """获取模型性能指标"""
        return self._performance_cache.get(model_name)

    def update_model_performance(
        self,
        model_name: str,
        metrics: Dict[str, float]
    ):
        """更新模型性能指标"""
        if model_name not in self._performance_cache:
            self._performance_cache[model_name] = ModelPerformance(
                model_name=model_name,
                accuracy=0.0,
                precision=0.0,
                recall=0.0,
                f1_score=0.0,
                rmse=0.0,
                mae=0.0,
                r2_score=0.0,
                prediction_time_ms=0.0,
                memory_usage_mb=0.0,
                last_updated=datetime.now(),
                sample_count=0
            )

        performance = self._performance_cache[model_name]

        # 更新指标
        for key, value in metrics.items():
            if hasattr(performance, key):
                setattr(performance, key, value)

        performance.last_updated = datetime.now()

    def get_statistics(self) -> Dict[str, Any]:
        """获取AI系统统计信息"""
        return {
            "total_models": len(self.registry.list_models()),
            "loaded_models": len(self.registry.list_loaded_models()),
            "prediction_stats": self._prediction_stats.copy(),
            "cache_size": len(self._prediction_cache),
            "resource_usage": self._resource_monitor.get_usage(),
            "uptime_seconds": time.time() - (getattr(self, '_start_time', time.time())),
        }


# ================================
# 资源监控器
# ================================

class ResourceMonitor:
    """计算资源监控器"""

    def __init__(self):
        self._monitoring = False
        self._monitor_thread = None
        self._usage_history = []
        self._current_usage = {}
        self._lock = threading.Lock()
        self._logger = logging.getLogger(__name__ + ".ResourceMonitor")

    def start(self):
        """启动监控"""
        if self._monitoring:
            return

        self._monitoring = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
        self._logger.info("资源监控器已启动")

    def stop(self):
        """停止监控"""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=1.0)
        self._logger.info("资源监控器已停止")

    def _monitor_loop(self):
        """监控循环"""
        while self._monitoring:
            try:
                # 收集系统资源使用情况
                usage = {
                    "timestamp": datetime.now(),
                    "cpu_percent": psutil.cpu_percent(interval=1),
                    "memory_percent": psutil.virtual_memory().percent,
                    "memory_used_gb": psutil.virtual_memory().used / (1024**3),
                    "memory_available_gb": psutil.virtual_memory().available / (1024**3),
                    "process_memory_mb": psutil.Process().memory_info().rss / (1024**2),
                }

                # 检查GPU使用情况（如果可用）
                try:
                    import GPUtil
                    gpus = GPUtil.getGPUs()
                    if gpus:
                        gpu = gpus[0]  # 使用第一个GPU
                        usage.update({
                            "gpu_utilization": gpu.load * 100,
                            "gpu_memory_used": gpu.memoryUsed,
                            "gpu_memory_total": gpu.memoryTotal,
                            "gpu_temperature": gpu.temperature
                        })
                except ImportError:
                    pass

                with self._lock:
                    self._current_usage = usage
                    self._usage_history.append(usage)

                    # 保持历史记录在合理范围内
                    if len(self._usage_history) > 3600:  # 1小时的记录
                        self._usage_history.pop(0)

                time.sleep(5)  # 5秒采样一次

            except Exception as e:
                self._logger.error(f"资源监控错误: {e}")
                time.sleep(10)

    def get_usage(self) -> Dict[str, Any]:
        """获取当前资源使用情况"""
        with self._lock:
            return self._current_usage.copy()

    def get_usage_history(self, minutes: int = 60) -> List[Dict[str, Any]]:
        """获取历史使用情况"""
        cutoff = datetime.now() - timedelta(minutes=minutes)

        with self._lock:
            return [
                usage for usage in self._usage_history
                if usage["timestamp"] >= cutoff
            ]

    def is_resource_available(self, cpu_threshold: float = 80.0, memory_threshold: float = 85.0) -> bool:
        """检查资源是否可用"""
        usage = self.get_usage()

        if not usage:
            return True

        cpu_ok = usage.get("cpu_percent", 0) < cpu_threshold
        memory_ok = usage.get("memory_percent", 0) < memory_threshold

        return cpu_ok and memory_ok


# ================================
# 全局实例和便捷函数
# ================================

# 创建全局实例
model_registry = ModelRegistry()
ai_manager = AIModelManager()
_resource_monitor = ResourceMonitor()

# 模块级别状态
_ai_initialized = False
_initialization_time = None
_logger = logging.getLogger(__name__)


def initialize_ai(
    auto_load_models: bool = True,
    enable_monitoring: bool = True,
    **kwargs
) -> Dict[str, Any]:
    """
    初始化AI模块

    Args:
        auto_load_models: 是否自动加载模型
        enable_monitoring: 是否启用监控
        **kwargs: 额外参数

    Returns:
        初始化结果
    """
    global _ai_initialized, _initialization_time

    if _ai_initialized:
        return {"status": "already_initialized", "time": _initialization_time}

    start_time = time.time()

    try:
        _logger.info("开始初始化AI模块...")

        # 初始化AI管理器
        if not ai_manager.initialize():
            raise RuntimeError("AI管理器初始化失败")

        # 启用监控
        if enable_monitoring:
            _resource_monitor.start()

        _initialization_time = datetime.now()
        _ai_initialized = True

        duration = time.time() - start_time

        result = {
            "status": "success",
            "initialized_at": _initialization_time,
            "duration_seconds": round(duration, 3),
            "total_models": len(model_registry.list_models()),
            "loaded_models": len(model_registry.list_loaded_models()),
            "monitoring_enabled": enable_monitoring
        }

        _logger.info(f"AI模块初始化完成 (耗时: {duration:.3f}秒)")
        return result

    except Exception as e:
        _logger.error(f"AI模块初始化失败: {e}")
        raise


def cleanup_ai():
    """清理AI模块"""
    global _ai_initialized, _initialization_time

    if not _ai_initialized:
        return

    try:
        _logger.info("开始清理AI模块...")

        # 清理AI管理器
        ai_manager.cleanup()

        # 停止资源监控
        _resource_monitor.stop()

        # 清理缓存
        CacheUtils.clear_cache("ai_")

        _ai_initialized = False
        _initialization_time = None

        _logger.info("AI模块清理完成")

    except Exception as e:
        _logger.error(f"AI模块清理失败: {e}")


def get_model(model_name: str, auto_load: bool = True) -> Optional[Any]:
    """
    获取AI模型实例

    Args:
        model_name: 模型名称
        auto_load: 如果未加载是否自动加载

    Returns:
        模型实例
    """
    model = model_registry.get_model(model_name)

    if model is None and auto_load:
        try:
            model = model_registry.load(model_name)
        except Exception as e:
            _logger.error(f"自动加载模型 {model_name} 失败: {e}")

    return model


def load_model(model_name: str, **kwargs) -> Any:
    """加载AI模型"""
    return model_registry.load(model_name, **kwargs)


def unload_model(model_name: str) -> bool:
    """卸载AI模型"""
    return model_registry.unload(model_name)


def register_model(model_class: Type, **kwargs) -> str:
    """注册AI模型"""
    return model_registry.register(model_class, **kwargs)


def predict_weight(input_data: Dict[str, Any], **kwargs) -> PredictionResult:
    """体重预测便捷函数"""
    return ai_manager.predict("weight_predictor", input_data, **kwargs)


def calculate_tdee(input_data: Dict[str, Any], **kwargs) -> PredictionResult:
    """TDEE计算便捷函数"""
    return ai_manager.predict("tdee_calculator", input_data, **kwargs)


def analyze_body_composition(input_data: Dict[str, Any], **kwargs) -> PredictionResult:
    """身体成分分析便捷函数"""
    return ai_manager.predict("body_composition", input_data, **kwargs)


def get_recommendations(input_data: Dict[str, Any], **kwargs) -> PredictionResult:
    """获取推荐便捷函数"""
    return ai_manager.predict("recommendation", input_data, **kwargs)


def batch_predict(requests: List[PredictionRequest], **kwargs) -> List[PredictionResult]:
    """批量预测便捷函数"""
    return ai_manager.batch_predict(requests, **kwargs)


def get_ai_status() -> Dict[str, Any]:
    """获取AI系统状态"""
    status = {
        "initialized": _ai_initialized,
        "initialization_time": _initialization_time,
        "models": {}
    }

    if _ai_initialized:
        status.update(ai_manager.get_statistics())

        # 添加模型详细状态
        for model_name in model_registry.list_models():
            model_info = model_registry.get_model_info(model_name)
            model_status = model_registry.get_model_status(model_name)

            status["models"][model_name] = {
                "status": model_status.name,
                "version": model_info.version if model_info else "unknown",
                "loaded": model_name in model_registry.list_loaded_models(),
                "file_size": model_info.file_size if model_info else 0
            }

    return status


def run_diagnostics() -> Dict[str, Any]:
    """运行AI系统诊断"""
    diagnostics = {
        "timestamp": datetime.now(),
        "system_status": "healthy",
        "issues": [],
        "recommendations": []
    }

    try:
        # 检查AI初始化状态
        if not _ai_initialized:
            diagnostics["issues"].append("AI模块未初始化")
            diagnostics["recommendations"].append("调用 initialize_ai() 初始化模块")
            diagnostics["system_status"] = "not_initialized"
            return diagnostics

        # 检查模型状态
        loaded_models = model_registry.list_loaded_models()
        total_models = model_registry.list_models()

        if not loaded_models:
            diagnostics["issues"].append("没有已加载的模型")
            diagnostics["recommendations"].append("加载必需的AI模型")

        # 检查资源使用
        resource_usage = _resource_monitor.get_usage()
        if resource_usage:
            cpu_usage = resource_usage.get("cpu_percent", 0)
            memory_usage = resource_usage.get("memory_percent", 0)

            if cpu_usage > 80:
                diagnostics["issues"].append(f"CPU使用率过高: {cpu_usage:.1f}%")
                diagnostics["recommendations"].append("减少并发预测请求或优化模型")

            if memory_usage > 85:
                diagnostics["issues"].append(f"内存使用率过高: {memory_usage:.1f}%")
                diagnostics["recommendations"].append("卸载不常用的模型或增加系统内存")

        # 检查预测统计
        stats = ai_manager.get_statistics()
        prediction_stats = stats.get("prediction_stats", {})

        total_predictions = prediction_stats.get("total_predictions", 0)
        failed_predictions = prediction_stats.get("failed_predictions", 0)

        if total_predictions > 0:
            failure_rate = failed_predictions / total_predictions
            if failure_rate > 0.1:  # 10%失败率
                diagnostics["issues"].append(f"预测失败率过高: {failure_rate:.1%}")
                diagnostics["recommendations"].append("检查模型质量和输入数据格式")

        # 确定总体状态
        if diagnostics["issues"]:
            diagnostics["system_status"] = "warning" if len(diagnostics["issues"]) <= 2 else "critical"

        diagnostics.update({
            "total_models": len(total_models),
            "loaded_models": len(loaded_models),
            "prediction_stats": prediction_stats,
            "resource_usage": resource_usage
        })

    except Exception as e:
        diagnostics["system_status"] = "error"
        diagnostics["issues"].append(f"诊断过程发生错误: {e}")

    return diagnostics


def optimize_performance() -> Dict[str, Any]:
    """优化AI性能"""
    optimization_results = {
        "timestamp": datetime.now(),
        "actions_taken": [],
        "performance_improvement": {}
    }

    try:
        # 清理预测缓存
        old_cache_size = len(ai_manager._prediction_cache)
        ai_manager._prediction_cache.clear()
        optimization_results["actions_taken"].append(f"清理预测缓存 ({old_cache_size} 项)")

        # 清理通用缓存
        CacheUtils.clear_cache("ai_")
        optimization_results["actions_taken"].append("清理通用AI缓存")

        # 检查并卸载长时间未使用的模型
        # 这里可以添加模型使用时间跟踪逻辑

        optimization_results["status"] = "success"

    except Exception as e:
        optimization_results["status"] = "failed"
        optimization_results["error"] = str(e)

    return optimization_results


def check_model_health(model_name: str) -> Dict[str, Any]:
    """检查单个模型的健康状况"""
    health_report = {
        "model_name": model_name,
        "timestamp": datetime.now(),
        "status": "unknown",
        "issues": [],
        "metrics": {}
    }

    try:
        # 检查模型是否注册
        if model_name not in model_registry.list_models():
            health_report["status"] = "not_registered"
            health_report["issues"].append("模型未注册")
            return health_report

        # 检查模型状态
        model_status = model_registry.get_model_status(model_name)
        health_report["model_status"] = model_status.name

        if model_status == AIModelStatus.ERROR:
            health_report["status"] = "error"
            health_report["issues"].append("模型处于错误状态")
        elif model_status == AIModelStatus.UNLOADED:
            health_report["status"] = "unloaded"
        else:
            health_report["status"] = "healthy"

        # 获取模型信息
        model_info = model_registry.get_model_info(model_name)
        if model_info:
            health_report["metrics"].update({
                "version": model_info.version,
                "file_size_mb": model_info.file_size / (1024 * 1024),
                "created_at": model_info.created_at,
                "updated_at": model_info.updated_at
            })

        # 获取性能指标
        performance = ai_manager.get_model_performance(model_name)
        if performance:
            health_report["metrics"].update({
                "accuracy": performance.accuracy,
                "avg_prediction_time_ms": performance.prediction_time_ms,
                "memory_usage_mb": performance.memory_usage_mb,
                "sample_count": performance.sample_count
            })

    except Exception as e:
        health_report["status"] = "error"
        health_report["issues"].append(f"健康检查失败: {e}")

    return health_report


def get_resource_usage() -> Dict[str, Any]:
    """获取资源使用情况"""
    return _resource_monitor.get_usage()


def reload_models() -> Dict[str, Any]:
    """重新加载所有模型"""
    reload_results = {
        "timestamp": datetime.now(),
        "reloaded_models": [],
        "failed_models": [],
        "total_models": 0
    }

    loaded_models = model_registry.list_loaded_models().copy()
    reload_results["total_models"] = len(loaded_models)

    for model_name in loaded_models:
        try:
            # 卸载然后重新加载
            model_registry.unload(model_name)
            model_registry.load(model_name)
            reload_results["reloaded_models"].append(model_name)

        except Exception as e:
            reload_results["failed_models"].append({
                "model_name": model_name,
                "error": str(e)
            })

    return reload_results


def update_models() -> Dict[str, Any]:
    """更新模型（检查新版本等）"""
    # 这个功能可以在后续版本中实现
    # 可以包括从远程仓库下载新模型、版本比较等
    return {
        "timestamp": datetime.now(),
        "status": "not_implemented",
        "message": "模型更新功能将在后续版本中实现"
    }


# ================================
# 模块导入和自动初始化
# ================================

def _import_ai_modules():
    """导入AI模块"""
    try:
        # 导入基础模型类
        from .base_model import BaseAIModel
        globals()["BaseAIModel"] = BaseAIModel

        # 导入具体模型类
        from .weight_predictor import WeightPredictor
        from .tdee_calculator import TDEECalculator
        from .body_composition import BodyCompositionAnalyzer
        from .recommendation import RecommendationEngine
        from .model_trainer import ModelTrainer

        # 更新全局变量
        globals().update({
            "WeightPredictor": WeightPredictor,
            "TDEECalculator": TDEECalculator,
            "BodyCompositionAnalyzer": BodyCompositionAnalyzer,
            "RecommendationEngine": RecommendationEngine,
            "ModelTrainer": ModelTrainer
        })

        _logger.info("AI模块导入成功")
        return True

    except Exception as e:
        _logger.error(f"AI模块导入失败: {e}")
        return False


# 导入时自动执行
_import_ai_modules()

# 注册退出清理函数
import atexit
atexit.register(cleanup_ai)


if __name__ == "__main__":
    # AI模块测试和诊断
    print("=== AI智能减脂监控系统 - AI模块诊断 ===")
    print(f"版本: {__version__}")
    print(f"作者: {__author__}")
    print(f"描述: {__description__}")
    print()

    # 测试初始化
    print("正在初始化AI模块...")
    try:
        result = initialize_ai()
        print(f"初始化: ✓ 成功 (耗时: {result['duration_seconds']}s)")
        print(f"注册模型: {result['total_models']} 个")
        print(f"已加载: {result['loaded_models']} 个")
        print()

        # 运行诊断
        print("运行系统诊断...")
        diagnostics = run_diagnostics()
        print(f"系统状态: {diagnostics['system_status']}")

        if diagnostics['issues']:
            print("发现问题:")
            for issue in diagnostics['issues']:
                print(f"  - {issue}")
        else:
            print("✓ 系统健康")

        # 显示资源使用
        resource_usage = get_resource_usage()
        if resource_usage:
            print(f"\n资源使用:")
            print(f"  CPU: {resource_usage.get('cpu_percent', 0):.1f}%")
            print(f"  内存: {resource_usage.get('memory_percent', 0):.1f}%")

    except Exception as e:
        print(f"初始化: ✗ 失败 - {e}")

    print("\nAI模块诊断完成！")