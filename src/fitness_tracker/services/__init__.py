"""
AI智能减脂监控系统 - Services业务服务模块包初始化
文件位置: src/fitness_tracker/services/__init__.py

功能特性:
- 业务服务模块的统一导出和管理
- 服务容器和依赖注入系统
- 服务生命周期管理和监控
- 服务间通信和事件系统
- 服务健康检查和性能监控
- 异步服务支持和任务队列
- 服务配置和动态重载
- 服务发现和注册机制
- 错误恢复和断路器模式
- 分布式服务协调支持
"""

import asyncio
import logging
import threading
import time
import weakref
from abc import ABC, abstractmethod
from contextlib import contextmanager, asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import (
    Dict, List, Any, Optional, Union, Callable, TypeVar, Generic,
    Protocol, runtime_checkable, Awaitable, Iterator, AsyncIterator
)
from concurrent.futures import ThreadPoolExecutor, Future
import functools
import inspect
from pathlib import Path

# 导入核心模块
try:
    from ..core import (
        settings, FitnessTrackerException, ServiceError,
        exception_handler, get_settings, CacheUtils
    )
except ImportError:
    # 相对导入fallback
    import sys
    sys.path.append(str(Path(__file__).parent.parent))
    from core import (
        settings, FitnessTrackerException, ServiceError,
        exception_handler, get_settings, CacheUtils
    )

# 版本和元数据
__version__ = "1.0.0"
__author__ = "AI Fitness Lab"
__description__ = "AI智能减脂监控系统业务服务层"

# 公共导出接口
__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    "__description__",

    # 服务基类和协议
    "BaseService",
    "ServiceProtocol",
    "AsyncServiceProtocol",
    "ServiceStatus",
    "ServiceInfo",

    # 服务容器
    "ServiceContainer",
    "service_container",
    "get_service",
    "register_service",
    "unregister_service",

    # 服务装饰器
    "service",
    "singleton_service",
    "transient_service",
    "async_service",

    # 服务管理器
    "ServiceManager",
    "service_manager",

    # 业务服务类
    "DataService",
    "CalculationService",
    "AIService",
    "NutritionService",
    "ExportService",

    # 服务监控和健康检查
    "ServiceHealthChecker",
    "ServiceMetrics",
    "health_checker",

    # 事件系统
    "ServiceEvent",
    "EventBus",
    "event_bus",

    # 工具函数
    "initialize_services",
    "cleanup_services",
    "get_services_info",
    "restart_service",
    "service_health_check",
]


# ================================
# 服务状态和信息
# ================================

class ServiceStatus(Enum):
    """服务状态枚举"""
    UNINITIALIZED = auto()
    INITIALIZING = auto()
    RUNNING = auto()
    PAUSED = auto()
    STOPPING = auto()
    STOPPED = auto()
    ERROR = auto()
    RESTARTING = auto()


@dataclass
class ServiceInfo:
    """服务信息数据类"""
    name: str
    service_type: type
    status: ServiceStatus = ServiceStatus.UNINITIALIZED
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    error_count: int = 0
    last_error: Optional[str] = None
    last_health_check: Optional[datetime] = None
    health_status: bool = True
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def uptime(self) -> Optional[timedelta]:
        """计算服务运行时间"""
        if self.started_at is None:
            return None

        end_time = self.stopped_at or datetime.now()
        return end_time - self.started_at

    @property
    def is_healthy(self) -> bool:
        """检查服务是否健康"""
        return (
            self.status == ServiceStatus.RUNNING and
            self.health_status and
            self.error_count < 5
        )


@dataclass
class ServiceMetrics:
    """服务性能指标"""
    name: str
    request_count: int = 0
    success_count: int = 0
    error_count: int = 0
    total_response_time: float = 0.0
    max_response_time: float = 0.0
    min_response_time: float = float('inf')
    last_request_time: Optional[datetime] = None

    @property
    def success_rate(self) -> float:
        """成功率"""
        if self.request_count == 0:
            return 0.0
        return (self.success_count / self.request_count) * 100

    @property
    def average_response_time(self) -> float:
        """平均响应时间"""
        if self.request_count == 0:
            return 0.0
        return self.total_response_time / self.request_count

    def record_request(self, response_time: float, success: bool = True):
        """记录请求指标"""
        self.request_count += 1
        self.total_response_time += response_time
        self.max_response_time = max(self.max_response_time, response_time)
        self.min_response_time = min(self.min_response_time, response_time)
        self.last_request_time = datetime.now()

        if success:
            self.success_count += 1
        else:
            self.error_count += 1


# ================================
# 服务协议和基类
# ================================

@runtime_checkable
class ServiceProtocol(Protocol):
    """服务协议定义"""

    def initialize(self, **kwargs) -> bool:
        """初始化服务"""
        ...

    def start(self) -> bool:
        """启动服务"""
        ...

    def stop(self) -> bool:
        """停止服务"""
        ...

    def health_check(self) -> bool:
        """健康检查"""
        ...

    def get_status(self) -> ServiceStatus:
        """获取服务状态"""
        ...


@runtime_checkable
class AsyncServiceProtocol(Protocol):
    """异步服务协议"""

    async def initialize_async(self, **kwargs) -> bool:
        """异步初始化"""
        ...

    async def start_async(self) -> bool:
        """异步启动"""
        ...

    async def stop_async(self) -> bool:
        """异步停止"""
        ...

    async def health_check_async(self) -> bool:
        """异步健康检查"""
        ...


class BaseService(ABC):
    """服务基类"""

    def __init__(self, name: str, **config):
        self.name = name
        self.config = config
        self.status = ServiceStatus.UNINITIALIZED
        self.logger = logging.getLogger(f"services.{name}")
        self.metrics = ServiceMetrics(name)
        self._initialized = False
        self._lock = threading.RLock()
        self._event_handlers = {}
        self._cleanup_callbacks = []

    @abstractmethod
    def _do_initialize(self, **kwargs) -> bool:
        """子类实现的初始化逻辑"""
        pass

    @abstractmethod
    def _do_start(self) -> bool:
        """子类实现的启动逻辑"""
        pass

    @abstractmethod
    def _do_stop(self) -> bool:
        """子类实现的停止逻辑"""
        pass

    def initialize(self, **kwargs) -> bool:
        """初始化服务"""
        with self._lock:
            if self._initialized:
                return True

            try:
                self.status = ServiceStatus.INITIALIZING
                self.logger.info(f"正在初始化服务: {self.name}")

                # 合并配置
                merged_config = {**self.config, **kwargs}

                # 执行子类初始化
                result = self._do_initialize(**merged_config)

                if result:
                    self._initialized = True
                    self.status = ServiceStatus.STOPPED
                    self.logger.info(f"服务初始化成功: {self.name}")
                else:
                    self.status = ServiceStatus.ERROR
                    self.logger.error(f"服务初始化失败: {self.name}")

                return result

            except Exception as e:
                self.status = ServiceStatus.ERROR
                self.logger.error(f"服务初始化异常: {self.name} - {e}", exc_info=True)
                return False

    def start(self) -> bool:
        """启动服务"""
        with self._lock:
            if self.status == ServiceStatus.RUNNING:
                return True

            if not self._initialized:
                if not self.initialize():
                    return False

            try:
                self.logger.info(f"正在启动服务: {self.name}")

                # 执行子类启动逻辑
                result = self._do_start()

                if result:
                    self.status = ServiceStatus.RUNNING
                    self.logger.info(f"服务启动成功: {self.name}")
                    self._emit_event("service_started", {"service": self.name})
                else:
                    self.status = ServiceStatus.ERROR
                    self.logger.error(f"服务启动失败: {self.name}")

                return result

            except Exception as e:
                self.status = ServiceStatus.ERROR
                self.metrics.record_request(0.0, success=False)
                self.logger.error(f"服务启动异常: {self.name} - {e}", exc_info=True)
                return False

    def stop(self) -> bool:
        """停止服务"""
        with self._lock:
            if self.status in (ServiceStatus.STOPPED, ServiceStatus.UNINITIALIZED):
                return True

            try:
                self.status = ServiceStatus.STOPPING
                self.logger.info(f"正在停止服务: {self.name}")

                # 执行清理回调
                for callback in self._cleanup_callbacks:
                    try:
                        callback()
                    except Exception as e:
                        self.logger.warning(f"清理回调失败: {e}")

                # 执行子类停止逻辑
                result = self._do_stop()

                if result:
                    self.status = ServiceStatus.STOPPED
                    self.logger.info(f"服务停止成功: {self.name}")
                    self._emit_event("service_stopped", {"service": self.name})
                else:
                    self.status = ServiceStatus.ERROR
                    self.logger.error(f"服务停止失败: {self.name}")

                return result

            except Exception as e:
                self.status = ServiceStatus.ERROR
                self.logger.error(f"服务停止异常: {self.name} - {e}", exc_info=True)
                return False

    def restart(self) -> bool:
        """重启服务"""
        self.logger.info(f"正在重启服务: {self.name}")

        self.status = ServiceStatus.RESTARTING

        # 停止服务
        if not self.stop():
            return False

        # 短暂等待
        time.sleep(0.5)

        # 启动服务
        return self.start()

    def health_check(self) -> bool:
        """健康检查"""
        try:
            # 基础健康检查
            if self.status != ServiceStatus.RUNNING:
                return False

            # 子类可重写此方法添加更多检查
            return self._do_health_check()

        except Exception as e:
            self.logger.warning(f"健康检查失败: {self.name} - {e}")
            return False

    def _do_health_check(self) -> bool:
        """子类可重写的健康检查"""
        return True

    def get_status(self) -> ServiceStatus:
        """获取服务状态"""
        return self.status

    def get_info(self) -> ServiceInfo:
        """获取服务详细信息"""
        return ServiceInfo(
            name=self.name,
            service_type=type(self),
            status=self.status,
            metadata={
                "config": self.config,
                "metrics": {
                    "request_count": self.metrics.request_count,
                    "success_rate": self.metrics.success_rate,
                    "avg_response_time": self.metrics.average_response_time
                }
            }
        )

    def add_cleanup_callback(self, callback: Callable[[], None]):
        """添加清理回调"""
        self._cleanup_callbacks.append(callback)

    def on_event(self, event_type: str, handler: Callable):
        """注册事件处理器"""
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(handler)

    def _emit_event(self, event_type: str, data: Dict[str, Any]):
        """发送事件"""
        if event_type in self._event_handlers:
            for handler in self._event_handlers[event_type]:
                try:
                    handler(data)
                except Exception as e:
                    self.logger.warning(f"事件处理器失败: {e}")

    @contextmanager
    def measure_request(self):
        """测量请求性能"""
        start_time = time.time()
        success = True

        try:
            yield
        except Exception:
            success = False
            raise
        finally:
            response_time = time.time() - start_time
            self.metrics.record_request(response_time, success)


# ================================
# 服务容器和依赖注入
# ================================

T = TypeVar('T')

class ServiceLifetime(Enum):
    """服务生命周期"""
    SINGLETON = "singleton"  # 单例
    TRANSIENT = "transient"  # 瞬态
    SCOPED = "scoped"        # 作用域


@dataclass
class ServiceRegistration:
    """服务注册信息"""
    service_type: type
    implementation_type: Optional[type] = None
    instance: Optional[Any] = None
    lifetime: ServiceLifetime = ServiceLifetime.SINGLETON
    factory: Optional[Callable] = None
    dependencies: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)


class ServiceContainer:
    """服务容器 - 依赖注入容器"""

    def __init__(self):
        self._services: Dict[str, ServiceRegistration] = {}
        self._instances: Dict[str, Any] = {}
        self._lock = threading.RLock()
        self._building_stack: List[str] = []
        self.logger = logging.getLogger("services.container")

    def register(
        self,
        service_name: str,
        service_type: type,
        implementation_type: Optional[type] = None,
        lifetime: ServiceLifetime = ServiceLifetime.SINGLETON,
        factory: Optional[Callable] = None,
        dependencies: Optional[List[str]] = None,
        **config
    ) -> 'ServiceContainer':
        """注册服务"""
        with self._lock:
            registration = ServiceRegistration(
                service_type=service_type,
                implementation_type=implementation_type or service_type,
                lifetime=lifetime,
                factory=factory,
                dependencies=dependencies or [],
                config=config
            )

            self._services[service_name] = registration
            self.logger.debug(f"注册服务: {service_name} -> {service_type.__name__}")

            return self

    def register_instance(self, service_name: str, instance: Any) -> 'ServiceContainer':
        """注册服务实例"""
        with self._lock:
            registration = ServiceRegistration(
                service_type=type(instance),
                instance=instance,
                lifetime=ServiceLifetime.SINGLETON
            )

            self._services[service_name] = registration
            self._instances[service_name] = instance
            self.logger.debug(f"注册服务实例: {service_name}")

            return self

    def get(self, service_name: str) -> Any:
        """获取服务实例"""
        with self._lock:
            # 检查循环依赖
            if service_name in self._building_stack:
                cycle_path = " -> ".join(self._building_stack + [service_name])
                raise ServiceError(f"检测到循环依赖: {cycle_path}")

            # 检查服务是否已注册
            if service_name not in self._services:
                raise ServiceError(f"服务未注册: {service_name}")

            registration = self._services[service_name]

            # 如果是单例且已创建实例，直接返回
            if (registration.lifetime == ServiceLifetime.SINGLETON and
                service_name in self._instances):
                return self._instances[service_name]

            # 创建服务实例
            self._building_stack.append(service_name)

            try:
                instance = self._create_instance(service_name, registration)

                # 根据生命周期策略缓存实例
                if registration.lifetime == ServiceLifetime.SINGLETON:
                    self._instances[service_name] = instance

                return instance

            finally:
                self._building_stack.pop()

    def _create_instance(self, service_name: str, registration: ServiceRegistration) -> Any:
        """创建服务实例"""
        try:
            # 如果有现成的实例，直接返回
            if registration.instance is not None:
                return registration.instance

            # 如果有工厂方法，使用工厂创建
            if registration.factory is not None:
                return registration.factory(**registration.config)

            # 获取实现类型
            impl_type = registration.implementation_type or registration.service_type

            # 解析构造函数依赖
            constructor_args = self._resolve_dependencies(registration.dependencies)

            # 创建实例
            instance = impl_type(**constructor_args, **registration.config)

            # 如果是BaseService的子类，自动初始化
            if isinstance(instance, BaseService):
                if not instance.initialize():
                    raise ServiceError(f"服务初始化失败: {service_name}")

            self.logger.debug(f"创建服务实例: {service_name}")
            return instance

        except Exception as e:
            self.logger.error(f"创建服务实例失败: {service_name} - {e}")
            raise ServiceError(f"创建服务失败: {service_name}") from e

    def _resolve_dependencies(self, dependencies: List[str]) -> Dict[str, Any]:
        """解析依赖"""
        resolved = {}

        for dep_name in dependencies:
            resolved[dep_name] = self.get(dep_name)

        return resolved

    def is_registered(self, service_name: str) -> bool:
        """检查服务是否已注册"""
        return service_name in self._services

    def unregister(self, service_name: str) -> bool:
        """取消注册服务"""
        with self._lock:
            if service_name not in self._services:
                return False

            # 停止服务实例（如果是BaseService）
            if service_name in self._instances:
                instance = self._instances[service_name]
                if isinstance(instance, BaseService):
                    instance.stop()

                del self._instances[service_name]

            del self._services[service_name]
            self.logger.debug(f"取消注册服务: {service_name}")

            return True

    def get_registered_services(self) -> Dict[str, ServiceRegistration]:
        """获取所有注册的服务"""
        with self._lock:
            return self._services.copy()

    def clear(self):
        """清空容器"""
        with self._lock:
            # 停止所有服务
            for service_name, instance in self._instances.items():
                if isinstance(instance, BaseService):
                    try:
                        instance.stop()
                    except Exception as e:
                        self.logger.warning(f"停止服务失败: {service_name} - {e}")

            self._services.clear()
            self._instances.clear()
            self.logger.info("服务容器已清空")


# 全局服务容器实例
service_container = ServiceContainer()


# ================================
# 服务装饰器
# ================================

def service(
    name: Optional[str] = None,
    lifetime: ServiceLifetime = ServiceLifetime.SINGLETON,
    dependencies: Optional[List[str]] = None,
    **config
):
    """服务装饰器"""
    def decorator(cls):
        service_name = name or cls.__name__

        service_container.register(
            service_name=service_name,
            service_type=cls,
            lifetime=lifetime,
            dependencies=dependencies or [],
            **config
        )

        # 添加类属性
        cls._service_name = service_name
        cls._service_lifetime = lifetime

        return cls

    return decorator


def singleton_service(name: Optional[str] = None, dependencies: Optional[List[str]] = None, **config):
    """单例服务装饰器"""
    return service(name, ServiceLifetime.SINGLETON, dependencies, **config)


def transient_service(name: Optional[str] = None, dependencies: Optional[List[str]] = None, **config):
    """瞬态服务装饰器"""
    return service(name, ServiceLifetime.TRANSIENT, dependencies, **config)


def async_service(name: Optional[str] = None, **config):
    """异步服务装饰器"""
    def decorator(cls):
        # 为异步服务添加特殊处理
        original_init = cls.__init__

        def new_init(self, *args, **kwargs):
            original_init(self, *args, **kwargs)
            self._is_async_service = True

        cls.__init__ = new_init

        return service(name, **config)(cls)

    return decorator


# ================================
# 便利函数
# ================================

def get_service(service_name: str) -> Any:
    """获取服务实例"""
    return service_container.get(service_name)


def register_service(
    service_name: str,
    service_type: type,
    implementation_type: Optional[type] = None,
    lifetime: ServiceLifetime = ServiceLifetime.SINGLETON,
    **config
) -> ServiceContainer:
    """注册服务"""
    return service_container.register(
        service_name, service_type, implementation_type, lifetime, **config
    )


def unregister_service(service_name: str) -> bool:
    """取消注册服务"""
    return service_container.unregister(service_name)


# ================================
# 服务管理器
# ================================

class ServiceManager:
    """服务管理器"""

    def __init__(self, container: Optional[ServiceContainer] = None):
        self.container = container or service_container
        self.logger = logging.getLogger("services.manager")
        self._services_info: Dict[str, ServiceInfo] = {}
        self._startup_order: List[str] = []
        self._shutdown_order: List[str] = []
        self._health_check_interval = 30  # 秒
        self._health_check_task: Optional[asyncio.Task] = None

    def register_startup_service(self, service_name: str, dependencies: Optional[List[str]] = None):
        """注册启动时需要启动的服务"""
        if service_name not in self._startup_order:
            self._startup_order.append(service_name)

            # 更新服务信息中的依赖
            if service_name in self.container._services:
                registration = self.container._services[service_name]
                if dependencies:
                    registration.dependencies.extend(dependencies)

    def start_all_services(self) -> Dict[str, bool]:
        """启动所有注册的服务"""
        results = {}
        started_services = set()

        # 按依赖顺序启动服务
        for service_name in self._get_startup_order():
            try:
                if service_name not in started_services:
                    service = self.container.get(service_name)

                    if isinstance(service, BaseService):
                        result = service.start()
                        results[service_name] = result

                        if result:
                            started_services.add(service_name)
                            self._services_info[service_name] = service.get_info()
                            self._services_info[service_name].started_at = datetime.now()
                        else:
                            self.logger.error(f"服务启动失败: {service_name}")
                    else:
                        # 非BaseService的服务，标记为已启动
                        results[service_name] = True
                        started_services.add(service_name)

                        info = ServiceInfo(
                            name=service_name,
                            service_type=type(service),
                            status=ServiceStatus.RUNNING,
                            started_at=datetime.now()
                        )
                        self._services_info[service_name] = info

            except Exception as e:
                self.logger.error(f"启动服务异常: {service_name} - {e}")
                results[service_name] = False

        # 启动健康检查
        if any(results.values()):
            self._start_health_monitoring()

        return results

    def stop_all_services(self) -> Dict[str, bool]:
        """停止所有服务"""
        results = {}

        # 按相反顺序停止服务
        for service_name in reversed(self._startup_order):
            try:
                if service_name in self.container._instances:
                    service = self.container._instances[service_name]

                    if isinstance(service, BaseService):
                        result = service.stop()
                        results[service_name] = result

                        if service_name in self._services_info:
                            self._services_info[service_name].stopped_at = datetime.now()
                            self._services_info[service_name].status = ServiceStatus.STOPPED
                    else:
                        results[service_name] = True

                        if service_name in self._services_info:
                            self._services_info[service_name].stopped_at = datetime.now()
                            self._services_info[service_name].status = ServiceStatus.STOPPED

            except Exception as e:
                self.logger.error(f"停止服务异常: {service_name} - {e}")
                results[service_name] = False

        # 停止健康检查
        self._stop_health_monitoring()

        return results

    def restart_service(self, service_name: str) -> bool:
        """重启指定服务"""
        try:
            service = self.container.get(service_name)

            if isinstance(service, BaseService):
                return service.restart()
            else:
                self.logger.warning(f"服务不支持重启: {service_name}")
                return True

        except Exception as e:
            self.logger.error(f"重启服务异常: {service_name} - {e}")
            return False

    def get_service_status(self, service_name: str) -> Optional[ServiceStatus]:
        """获取服务状态"""
        try:
            service = self.container.get(service_name)

            if isinstance(service, BaseService):
                return service.get_status()
            else:
                return ServiceStatus.RUNNING if service_name in self.container._instances else ServiceStatus.STOPPED

        except Exception:
            return None

    def health_check_service(self, service_name: str) -> bool:
        """检查服务健康状态"""
        try:
            service = self.container.get(service_name)

            if isinstance(service, BaseService):
                is_healthy = service.health_check()

                # 更新服务信息
                if service_name in self._services_info:
                    info = self._services_info[service_name]
                    info.last_health_check = datetime.now()
                    info.health_status = is_healthy

                    if not is_healthy:
                        info.error_count += 1

                return is_healthy
            else:
                return True

        except Exception as e:
            self.logger.warning(f"健康检查异常: {service_name} - {e}")

            if service_name in self._services_info:
                self._services_info[service_name].health_status = False
                self._services_info[service_name].error_count += 1

            return False

    def get_services_info(self) -> Dict[str, ServiceInfo]:
        """获取所有服务信息"""
        return self._services_info.copy()

    def _get_startup_order(self) -> List[str]:
        """计算服务启动顺序（拓扑排序）"""
        if not self._startup_order:
            return []

        # 简单的依赖排序
        ordered = []
        remaining = set(self._startup_order)

        while remaining:
            # 找到没有未满足依赖的服务
            ready = []
            for service_name in remaining:
                registration = self.container._services.get(service_name)
                if not registration:
                    ready.append(service_name)
                    continue

                dependencies = registration.dependencies
                unmet_deps = [dep for dep in dependencies if dep in remaining]

                if not unmet_deps:
                    ready.append(service_name)

            if not ready:
                # 可能存在循环依赖，按原顺序添加剩余服务
                ready = list(remaining)

            for service_name in ready:
                ordered.append(service_name)
                remaining.discard(service_name)

        return ordered

    def _start_health_monitoring(self):
        """启动健康监控"""
        if self._health_check_task is not None:
            return

        async def health_monitor():
            while True:
                try:
                    await asyncio.sleep(self._health_check_interval)

                    for service_name in self._startup_order:
                        if service_name in self.container._instances:
                            self.health_check_service(service_name)

                except asyncio.CancelledError:
                    break
                except Exception as e:
                    self.logger.error(f"健康监控异常: {e}")

        try:
            loop = asyncio.get_event_loop()
            self._health_check_task = loop.create_task(health_monitor())
        except RuntimeError:
            # 没有事件循环，使用线程
            def threaded_monitor():
                while True:
                    try:
                        time.sleep(self._health_check_interval)

                        for service_name in self._startup_order:
                            if service_name in self.container._instances:
                                self.health_check_service(service_name)

                    except Exception as e:
                        self.logger.error(f"健康监控异常: {e}")
                        break

            monitor_thread = threading.Thread(target=threaded_monitor, daemon=True)
            monitor_thread.start()

    def _stop_health_monitoring(self):
        """停止健康监控"""
        if self._health_check_task:
            self._health_check_task.cancel()
            self._health_check_task = None


# 全局服务管理器实例
service_manager = ServiceManager()


# ================================
# 事件系统
# ================================

@dataclass
class ServiceEvent:
    """服务事件"""
    event_type: str
    source_service: str
    data: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)


class EventBus:
    """事件总线"""

    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}
        self._lock = threading.RLock()
        self.logger = logging.getLogger("services.events")

    def subscribe(self, event_type: str, handler: Callable[[ServiceEvent], None]):
        """订阅事件"""
        with self._lock:
            if event_type not in self._handlers:
                self._handlers[event_type] = []

            self._handlers[event_type].append(handler)
            self.logger.debug(f"订阅事件: {event_type}")

    def unsubscribe(self, event_type: str, handler: Callable):
        """取消订阅"""
        with self._lock:
            if event_type in self._handlers:
                try:
                    self._handlers[event_type].remove(handler)
                except ValueError:
                    pass

    def publish(self, event: ServiceEvent):
        """发布事件"""
        with self._lock:
            event_type = event.event_type

            if event_type in self._handlers:
                for handler in self._handlers[event_type]:
                    try:
                        handler(event)
                    except Exception as e:
                        self.logger.error(f"事件处理器异常: {event_type} - {e}")

    def publish_async(self, event: ServiceEvent):
        """异步发布事件"""
        def publish_in_thread():
            self.publish(event)

        thread = threading.Thread(target=publish_in_thread)
        thread.start()


# 全局事件总线实例
event_bus = EventBus()


# ================================
# 健康检查器
# ================================

class ServiceHealthChecker:
    """服务健康检查器"""

    def __init__(self, manager: Optional[ServiceManager] = None):
        self.manager = manager or service_manager
        self.logger = logging.getLogger("services.health")
        self._check_results: Dict[str, Dict[str, Any]] = {}

    def check_all_services(self) -> Dict[str, Dict[str, Any]]:
        """检查所有服务健康状态"""
        results = {}

        for service_name in self.manager._startup_order:
            results[service_name] = self.check_service(service_name)

        self._check_results = results
        return results

    def check_service(self, service_name: str) -> Dict[str, Any]:
        """检查单个服务"""
        start_time = time.time()

        try:
            is_healthy = self.manager.health_check_service(service_name)
            status = self.manager.get_service_status(service_name)

            result = {
                "healthy": is_healthy,
                "status": status.name if status else "UNKNOWN",
                "response_time_ms": round((time.time() - start_time) * 1000, 2),
                "timestamp": datetime.now().isoformat(),
                "error": None
            }

            # 添加服务特定的健康信息
            if service_name in self.manager._services_info:
                info = self.manager._services_info[service_name]
                result.update({
                    "uptime_seconds": int(info.uptime.total_seconds()) if info.uptime else 0,
                    "error_count": info.error_count,
                    "last_error": info.last_error
                })

            return result

        except Exception as e:
            return {
                "healthy": False,
                "status": "ERROR",
                "response_time_ms": round((time.time() - start_time) * 1000, 2),
                "timestamp": datetime.now().isoformat(),
                "error": str(e)
            }

    def get_overall_health(self) -> Dict[str, Any]:
        """获取整体健康状态"""
        if not self._check_results:
            self.check_all_services()

        total_services = len(self._check_results)
        healthy_services = sum(1 for result in self._check_results.values() if result["healthy"])

        return {
            "overall_healthy": healthy_services == total_services,
            "healthy_services": healthy_services,
            "total_services": total_services,
            "health_percentage": round((healthy_services / total_services) * 100, 1) if total_services > 0 else 0,
            "last_check": datetime.now().isoformat(),
            "services": self._check_results
        }


# 全局健康检查器实例
health_checker = ServiceHealthChecker()


# ================================
# 导入业务服务
# ================================

def _import_business_services():
    """导入业务服务类"""
    try:
        from .data_service import DataService
        from .calculation_service import CalculationService
        from .ai_service import AIService
        from .nutrition_service import NutritionService
        from .export_service import ExportService

        # 将导入的类添加到全局命名空间
        globals().update({
            'DataService': DataService,
            'CalculationService': CalculationService,
            'AIService': AIService,
            'NutritionService': NutritionService,
            'ExportService': ExportService
        })

        return True

    except ImportError as e:
        logging.getLogger("services").warning(f"业务服务导入失败: {e}")
        return False


# ================================
# 初始化和清理函数
# ================================

def initialize_services(
    auto_start: bool = True,
    health_monitoring: bool = True,
    **config
) -> Dict[str, Any]:
    """初始化服务系统"""
    logger = logging.getLogger("services.init")

    try:
        logger.info("开始初始化服务系统...")

        # 导入业务服务
        business_services_imported = _import_business_services()

        if not business_services_imported:
            logger.warning("部分业务服务导入失败，某些功能可能不可用")

        # 注册核心服务
        _register_core_services()

        # 如果启用自动启动，启动所有服务
        startup_results = {}
        if auto_start:
            startup_results = service_manager.start_all_services()

            failed_services = [name for name, result in startup_results.items() if not result]
            if failed_services:
                logger.warning(f"以下服务启动失败: {failed_services}")

        # 启动健康监控
        if health_monitoring and auto_start:
            service_manager._start_health_monitoring()

        result = {
            "status": "success",
            "services_imported": business_services_imported,
            "startup_results": startup_results,
            "health_monitoring": health_monitoring,
            "registered_services": list(service_container.get_registered_services().keys())
        }

        logger.info("服务系统初始化完成")
        return result

    except Exception as e:
        logger.error(f"服务系统初始化失败: {e}", exc_info=True)
        raise


def cleanup_services() -> bool:
    """清理服务系统"""
    logger = logging.getLogger("services.cleanup")

    try:
        logger.info("开始清理服务系统...")

        # 停止所有服务
        stop_results = service_manager.stop_all_services()

        # 停止健康监控
        service_manager._stop_health_monitoring()

        # 清空服务容器
        service_container.clear()

        # 清空事件总线
        event_bus._handlers.clear()

        failed_stops = [name for name, result in stop_results.items() if not result]
        if failed_stops:
            logger.warning(f"以下服务停止失败: {failed_stops}")

        logger.info("服务系统清理完成")
        return len(failed_stops) == 0

    except Exception as e:
        logger.error(f"服务系统清理失败: {e}")
        return False


def _register_core_services():
    """注册核心服务"""
    # 这里可以注册一些核心服务
    pass


def get_services_info() -> Dict[str, Any]:
    """获取服务系统信息"""
    return {
        "version": __version__,
        "container_info": {
            "registered_services": len(service_container.get_registered_services()),
            "active_instances": len(service_container._instances)
        },
        "manager_info": {
            "startup_services": len(service_manager._startup_order),
            "services_info": service_manager.get_services_info()
        },
        "health_info": health_checker.get_overall_health(),
        "event_bus_info": {
            "subscribed_events": len(event_bus._handlers),
            "total_handlers": sum(len(handlers) for handlers in event_bus._handlers.values())
        }
    }


def restart_service(service_name: str) -> bool:
    """重启指定服务"""
    return service_manager.restart_service(service_name)


def service_health_check(service_name: Optional[str] = None) -> Union[Dict[str, Any], bool]:
    """服务健康检查"""
    if service_name:
        return health_checker.check_service(service_name)
    else:
        return health_checker.get_overall_health()


# ================================
# 模块级别自动初始化
# ================================

# 导入时自动导入业务服务
_import_business_services()

# 添加清理函数到退出处理
import atexit
atexit.register(cleanup_services)


if __name__ == "__main__":
    # 服务系统测试
    print("=== AI智能减脂监控系统 - 服务系统测试 ===")
    print(f"版本: {__version__}")
    print(f"描述: {__description__}")
    print()

    # 测试服务容器
    print("测试服务容器...")

    # 创建测试服务
    @singleton_service("test_service")
    class TestService(BaseService):
        def _do_initialize(self, **kwargs):
            self.logger.info("测试服务初始化")
            return True

        def _do_start(self):
            self.logger.info("测试服务启动")
            return True

        def _do_stop(self):
            self.logger.info("测试服务停止")
            return True

    # 测试服务获取
    try:
        test_service = get_service("test_service")
        print(f"✓ 服务获取成功: {test_service.__class__.__name__}")

        # 测试服务启动
        if test_service.start():
            print("✓ 服务启动成功")

        # 测试健康检查
        if test_service.health_check():
            print("✓ 健康检查通过")

        # 测试服务停止
        if test_service.stop():
            print("✓ 服务停止成功")

    except Exception as e:
        print(f"✗ 服务测试失败: {e}")

    # 测试初始化
    print("\n测试服务系统初始化...")
    try:
        result = initialize_services(auto_start=False)
        print(f"✓ 初始化成功，注册了 {len(result['registered_services'])} 个服务")
    except Exception as e:
        print(f"✗ 初始化失败: {e}")

    print("\n服务系统测试完成！")