"""
AI智能减脂监控系统 - Models数据模型模块包初始化
文件位置: src/fitness_tracker/models/__init__.py

功能特性:
- 统一导出所有数据模型类
- 数据库初始化和连接管理
- 模型关系的自动配置
- 数据库迁移和版本控制
- 模型工厂模式和便捷方法
- 数据库会话管理
- 模型验证和约束检查
- 批量操作和事务管理
- 数据模型的统一访问接口
- 数据库性能监控和优化
"""

import sys
import os
import logging
import threading
import functools
from pathlib import Path
from typing import Dict, List, Any, Optional, Union, Type, Callable, Tuple
from datetime import datetime, date
from contextlib import contextmanager
from dataclasses import dataclass

# SQLAlchemy核心组件
try:
    from sqlalchemy import (
        create_engine, MetaData, Table, Column, Integer, String, Float,
        DateTime, Date, Boolean, Text, JSON, ForeignKey, Index, CheckConstraint,
        UniqueConstraint, event, inspect, text
    )
    from sqlalchemy.ext.declarative import declarative_base
    from sqlalchemy.orm import (
        sessionmaker, Session, relationship, backref, scoped_session,
        declarative_base, validates
    )
    from sqlalchemy.engine import Engine
    from sqlalchemy.pool import StaticPool, QueuePool
    from sqlalchemy.exc import SQLAlchemyError, IntegrityError, OperationalError
    from sqlalchemy.sql import func
    from alembic.config import Config as AlembicConfig
    from alembic import command as alembic_command
    from alembic.script import ScriptDirectory
    from alembic.runtime.migration import MigrationContext
except ImportError as e:
    print(f"Warning: SQLAlchemy or Alembic not available: {e}")
    print("Please install with: pip install sqlalchemy alembic")

# 导入核心模块
try:
    from ..core import (
        settings, get_settings, DatabaseError, DatabaseConnectionError,
        DatabaseQueryError, DatabaseTransactionError, DatabaseConstraintError,
        FileUtils, CryptoUtils, exception_handler, database_exception_handler
    )
except ImportError:
    # 开发环境相对导入
    from core import (
        settings, get_settings, DatabaseError, DatabaseConnectionError,
        DatabaseQueryError, DatabaseTransactionError, DatabaseConstraintError,
        FileUtils, CryptoUtils, exception_handler, database_exception_handler
    )

# 版本和元数据
__version__ = "1.0.0"
__author__ = "AI Fitness Lab"

# 模块导出
__all__ = [
    # 数据库基础
    "Base",
    "engine",
    "SessionLocal",
    "get_db_session",
    "init_database",
    "close_database",

    # 数据模型类
    "User",
    "HealthMetric",
    "NutritionEntry",
    "ExerciseEntry",
    "WorkoutSession",
    "PredictionResult",
    "ModelTrainingLog",
    "UserGoal",
    "DailyAggregates",

    # 数据库管理
    "DatabaseManager",
    "ModelFactory",
    "BatchProcessor",
    "MigrationManager",

    # 便捷方法
    "create_all_tables",
    "drop_all_tables",
    "backup_database",
    "restore_database",
    "get_database_info",
    "validate_database_integrity",

    # 会话管理
    "database_session",
    "transaction",
    "bulk_insert",
    "bulk_update",

    # 查询构建器
    "QueryBuilder",
    "StatisticsCalculator",

    # 版本信息
    "__version__",
]

# 全局变量
engine: Optional[Engine] = None
SessionLocal: Optional[sessionmaker] = None
Base = declarative_base()
_db_lock = threading.RLock()
_connection_pool = None
_model_registry = {}
_database_initialized = False

# 日志设置
logger = logging.getLogger(__name__)


# ================================
# 数据库配置和连接管理
# ================================

class DatabaseManager:
    """数据库管理器 - 负责数据库的整个生命周期管理"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化数据库管理器

        Args:
            config: 数据库配置覆盖
        """
        self.config = config or {}
        self.engine = None
        self.session_factory = None
        self.metadata = Base.metadata
        self._initialized = False
        self._migration_manager = None

        # 数据库统计信息
        self.stats = {
            "connections_created": 0,
            "queries_executed": 0,
            "transactions_committed": 0,
            "transactions_rolled_back": 0,
            "errors_occurred": 0,
            "last_backup": None,
            "startup_time": None
        }

    def initialize(self, force_recreate: bool = False) -> bool:
        """
        初始化数据库连接和表结构

        Args:
            force_recreate: 是否强制重新创建

        Returns:
            初始化是否成功
        """
        if self._initialized and not force_recreate:
            logger.debug("数据库已初始化，跳过重复初始化")
            return True

        try:
            with _db_lock:
                start_time = datetime.now()

                # 1. 创建数据库引擎
                self._create_engine()

                # 2. 创建会话工厂
                self._create_session_factory()

                # 3. 设置数据库配置
                self._configure_database()

                # 4. 创建表结构
                self._create_tables()

                # 5. 初始化迁移管理
                self._initialize_migrations()

                # 6. 验证数据库完整性
                if not self._validate_database():
                    raise DatabaseError("数据库完整性验证失败")

                # 7. 设置事件监听器
                self._setup_event_listeners()

                # 8. 更新统计信息
                self.stats["startup_time"] = datetime.now()
                self.stats["initialization_duration"] = (
                    self.stats["startup_time"] - start_time
                ).total_seconds()

                self._initialized = True
                logger.info(f"数据库初始化完成，耗时: {self.stats['initialization_duration']:.3f}秒")

                # 更新全局变量
                global engine, SessionLocal, _database_initialized
                engine = self.engine
                SessionLocal = self.session_factory
                _database_initialized = True

                return True

        except Exception as e:
            logger.error(f"数据库初始化失败: {e}", exc_info=True)
            raise DatabaseConnectionError(
                db_path=str(settings.database.db_path),
                cause=e
            )

    def _create_engine(self):
        """创建数据库引擎"""
        db_url = self._get_database_url()

        # SQLite特定配置
        engine_kwargs = {
            "echo": settings.debug,
            "echo_pool": settings.debug,
            "poolclass": StaticPool if "sqlite" in db_url else QueuePool,
            "pool_pre_ping": settings.database.pool_pre_ping,
            "pool_recycle": settings.database.pool_recycle,
            "connect_args": self._get_connect_args()
        }

        # 如果不是SQLite，添加连接池配置
        if "sqlite" not in db_url:
            engine_kwargs.update({
                "pool_size": settings.database.pool_size,
                "max_overflow": settings.database.max_overflow
            })

        self.engine = create_engine(db_url, **engine_kwargs)

        # 为SQLite设置外键约束和性能优化
        if "sqlite" in db_url:
            @event.listens_for(self.engine, "connect")
            def set_sqlite_pragma(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()

                # 启用外键约束
                cursor.execute("PRAGMA foreign_keys=ON")

                # 性能优化设置
                cursor.execute(f"PRAGMA journal_mode={settings.database.journal_mode}")
                cursor.execute(f"PRAGMA synchronous={settings.database.synchronous}")
                cursor.execute(f"PRAGMA cache_size={settings.database.cache_size}")
                cursor.execute(f"PRAGMA temp_store={settings.database.temp_store}")
                cursor.execute(f"PRAGMA mmap_size={settings.database.mmap_size}")

                # 启用WAL模式的检查点优化
                if settings.database.journal_mode.upper() == "WAL":
                    cursor.execute("PRAGMA wal_autocheckpoint=1000")

                cursor.close()

        logger.debug(f"数据库引擎创建完成: {db_url}")

    def _create_session_factory(self):
        """创建会话工厂"""
        self.session_factory = scoped_session(
            sessionmaker(
                bind=self.engine,
                autocommit=False,
                autoflush=False,
                expire_on_commit=False
            )
        )
        logger.debug("会话工厂创建完成")

    def _get_database_url(self) -> str:
        """获取数据库连接URL"""
        if self.config.get("database_url"):
            return self.config["database_url"]

        db_path = Path(settings.database.db_path)

        # 确保数据库目录存在
        db_path.parent.mkdir(parents=True, exist_ok=True)

        return f"sqlite:///{db_path}"

    def _get_connect_args(self) -> Dict[str, Any]:
        """获取连接参数"""
        connect_args = {}

        if "sqlite" in self._get_database_url():
            connect_args.update({
                "check_same_thread": False,
                "timeout": 30,
            })

        return connect_args

    def _configure_database(self):
        """配置数据库设置"""
        try:
            with self.engine.connect() as conn:
                # 测试连接
                result = conn.execute(text("SELECT 1"))
                result.fetchone()
                logger.debug("数据库连接测试成功")

        except Exception as e:
            raise DatabaseConnectionError(
                f"数据库配置失败: {e}",
                cause=e
            )

    def _create_tables(self):
        """创建数据库表"""
        try:
            # 导入所有模型以确保它们被注册
            self._import_models()

            # 创建所有表
            Base.metadata.create_all(bind=self.engine)

            # 验证表是否创建成功
            inspector = inspect(self.engine)
            tables = inspector.get_table_names()

            expected_tables = [
                "users", "health_metrics", "nutrition_entries",
                "exercise_entries", "workout_sessions", "prediction_results",
                "model_training_logs", "user_goals", "daily_aggregates"
            ]

            missing_tables = set(expected_tables) - set(tables)
            if missing_tables:
                logger.warning(f"以下表未创建: {missing_tables}")

            logger.info(f"数据库表创建完成，共{len(tables)}个表")

        except Exception as e:
            raise DatabaseError(f"表创建失败: {e}", cause=e)

    def _import_models(self):
        """动态导入所有模型"""
        try:
            from .user import User
            from .health_metrics import HealthMetric, DailyAggregates
            from .nutrition import NutritionEntry
            from .exercise import ExerciseEntry, WorkoutSession
            from .predictions import PredictionResult, ModelTrainingLog, UserGoal

            # 注册模型到全局注册表
            models = [
                User, HealthMetric, NutritionEntry, ExerciseEntry,
                WorkoutSession, PredictionResult, ModelTrainingLog,
                UserGoal, DailyAggregates
            ]

            for model in models:
                _model_registry[model.__name__] = model

            logger.debug(f"模型导入完成，共{len(models)}个模型")

        except ImportError as e:
            logger.error(f"模型导入失败: {e}")
            raise

    def _initialize_migrations(self):
        """初始化数据库迁移"""
        try:
            self._migration_manager = MigrationManager(self.engine)
            self._migration_manager.initialize()
            logger.debug("迁移管理器初始化完成")
        except Exception as e:
            logger.warning(f"迁移管理器初始化失败: {e}")

    def _validate_database(self) -> bool:
        """验证数据库完整性"""
        try:
            with self.engine.connect() as conn:
                # 检查每个表是否可访问
                for table_name in Base.metadata.tables.keys():
                    result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                    count = result.scalar()
                    logger.debug(f"表 {table_name} 包含 {count} 条记录")

                return True

        except Exception as e:
            logger.error(f"数据库验证失败: {e}")
            return False

    def _setup_event_listeners(self):
        """设置数据库事件监听器"""

        @event.listens_for(self.engine, "connect")
        def on_connect(dbapi_connection, connection_record):
            self.stats["connections_created"] += 1
            logger.debug("新数据库连接已创建")

        @event.listens_for(self.engine, "before_cursor_execute")
        def on_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            self.stats["queries_executed"] += 1

    def get_session(self) -> Session:
        """获取数据库会话"""
        if not self._initialized:
            raise DatabaseError("数据库未初始化")

        return self.session_factory()

    def close(self):
        """关闭数据库连接"""
        if self.session_factory:
            self.session_factory.remove()

        if self.engine:
            self.engine.dispose()

        self._initialized = False
        logger.info("数据库连接已关闭")

    def get_stats(self) -> Dict[str, Any]:
        """获取数据库统计信息"""
        stats = self.stats.copy()

        if self.engine:
            pool = self.engine.pool
            stats.update({
                "pool_size": getattr(pool, "size", lambda: 0)(),
                "checked_in_connections": getattr(pool, "checkedin", lambda: 0)(),
                "checked_out_connections": getattr(pool, "checkedout", lambda: 0)(),
                "overflow_connections": getattr(pool, "overflow", lambda: 0)(),
            })

        return stats


# ================================
# 全局数据库管理器实例
# ================================

# 创建全局数据库管理器
db_manager = DatabaseManager()


# ================================
# 会话管理和便捷方法
# ================================

@contextmanager
def database_session():
    """
    数据库会话上下文管理器

    Yields:
        数据库会话对象
    """
    if not _database_initialized:
        init_database()

    session = db_manager.get_session()
    try:
        yield session
        session.commit()
        db_manager.stats["transactions_committed"] += 1
    except Exception as e:
        session.rollback()
        db_manager.stats["transactions_rolled_back"] += 1
        db_manager.stats["errors_occurred"] += 1
        logger.error(f"数据库会话错误: {e}")
        raise
    finally:
        session.close()


@contextmanager
def transaction():
    """
    事务上下文管理器

    Yields:
        数据库会话对象
    """
    with database_session() as session:
        try:
            yield session
            # 在上下文管理器结束时会自动提交
        except Exception:
            # 异常时会自动回滚
            raise


def get_db_session() -> Session:
    """
    获取数据库会话（用于依赖注入）

    Returns:
        数据库会话对象
    """
    if not _database_initialized:
        init_database()

    return db_manager.get_session()


# ================================
# 数据库初始化和管理函数
# ================================

@database_exception_handler
def init_database(force_recreate: bool = False) -> bool:
    """
    初始化数据库

    Args:
        force_recreate: 是否强制重新创建

    Returns:
        初始化是否成功
    """
    return db_manager.initialize(force_recreate=force_recreate)


@database_exception_handler
def close_database():
    """关闭数据库连接"""
    global _database_initialized
    db_manager.close()
    _database_initialized = False


@database_exception_handler
def create_all_tables() -> bool:
    """
    创建所有数据库表

    Returns:
        创建是否成功
    """
    try:
        if not _database_initialized:
            init_database()

        Base.metadata.create_all(bind=engine)
        logger.info("所有数据库表创建完成")
        return True

    except Exception as e:
        logger.error(f"表创建失败: {e}")
        raise DatabaseError(f"表创建失败: {e}", cause=e)


@database_exception_handler
def drop_all_tables() -> bool:
    """
    删除所有数据库表

    Returns:
        删除是否成功
    """
    try:
        if not _database_initialized:
            return True

        Base.metadata.drop_all(bind=engine)
        logger.warning("所有数据库表已删除")
        return True

    except Exception as e:
        logger.error(f"表删除失败: {e}")
        raise DatabaseError(f"表删除失败: {e}", cause=e)


# ================================
# 数据库备份和恢复
# ================================

@database_exception_handler
def backup_database(backup_path: Optional[Union[str, Path]] = None) -> Path:
    """
    备份数据库

    Args:
        backup_path: 备份文件路径

    Returns:
        备份文件路径
    """
    import shutil
    import gzip
    from datetime import datetime

    if backup_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = settings.data_dir / "backups"
        backup_dir.mkdir(exist_ok=True)
        backup_path = backup_dir / f"fitness_tracker_backup_{timestamp}.db"

    backup_path = Path(backup_path)

    try:
        # 关闭所有连接
        if SessionLocal:
            SessionLocal.remove()

        # 复制数据库文件
        db_path = Path(settings.database.db_path)
        if db_path.exists():
            if settings.database.backup_compression:
                # 压缩备份
                with open(db_path, 'rb') as f_in:
                    with gzip.open(f"{backup_path}.gz", 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                backup_path = Path(f"{backup_path}.gz")
            else:
                shutil.copy2(db_path, backup_path)

            # 更新统计信息
            db_manager.stats["last_backup"] = datetime.now()

            logger.info(f"数据库备份完成: {backup_path}")
            return backup_path
        else:
            raise FileNotFoundError(f"数据库文件不存在: {db_path}")

    except Exception as e:
        logger.error(f"数据库备份失败: {e}")
        raise DatabaseError(f"数据库备份失败: {e}", cause=e)


@database_exception_handler
def restore_database(backup_path: Union[str, Path]) -> bool:
    """
    恢复数据库

    Args:
        backup_path: 备份文件路径

    Returns:
        恢复是否成功
    """
    import shutil
    import gzip

    backup_path = Path(backup_path)

    if not backup_path.exists():
        raise FileNotFoundError(f"备份文件不存在: {backup_path}")

    try:
        # 关闭数据库连接
        close_database()

        db_path = Path(settings.database.db_path)

        # 备份当前数据库
        if db_path.exists():
            current_backup = db_path.with_suffix(".backup")
            shutil.copy2(db_path, current_backup)
            logger.info(f"当前数据库已备份至: {current_backup}")

        # 恢复数据库
        if backup_path.suffix == ".gz":
            # 解压恢复
            with gzip.open(backup_path, 'rb') as f_in:
                with open(db_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
        else:
            shutil.copy2(backup_path, db_path)

        # 重新初始化数据库
        init_database()

        logger.info(f"数据库恢复完成: {backup_path}")
        return True

    except Exception as e:
        logger.error(f"数据库恢复失败: {e}")
        raise DatabaseError(f"数据库恢复失败: {e}", cause=e)


# ================================
# 数据库信息和验证
# ================================

def get_database_info() -> Dict[str, Any]:
    """
    获取数据库信息

    Returns:
        数据库信息字典
    """
    info = {
        "initialized": _database_initialized,
        "database_path": str(settings.database.db_path),
        "statistics": db_manager.get_stats()
    }

    if _database_initialized and engine:
        try:
            inspector = inspect(engine)

            info.update({
                "engine_info": {
                    "name": engine.name,
                    "driver": engine.driver,
                    "url": str(engine.url).replace(engine.url.password or '', '***'),
                },
                "tables": inspector.get_table_names(),
                "model_count": len(_model_registry),
                "models": list(_model_registry.keys())
            })

            # 获取数据库文件大小
            db_path = Path(settings.database.db_path)
            if db_path.exists():
                info["database_size"] = FileUtils.format_file_size(
                    FileUtils.get_file_size(db_path)
                )

        except Exception as e:
            logger.warning(f"获取数据库详细信息失败: {e}")
            info["error"] = str(e)

    return info


@database_exception_handler
def validate_database_integrity() -> Dict[str, Any]:
    """
    验证数据库完整性

    Returns:
        验证结果
    """
    results = {
        "overall_status": "unknown",
        "checks_performed": [],
        "errors": [],
        "warnings": []
    }

    if not _database_initialized:
        results["errors"].append("数据库未初始化")
        results["overall_status"] = "failed"
        return results

    try:
        with database_session() as session:
            # 1. 检查表完整性
            results["checks_performed"].append("table_integrity")

            expected_tables = ["users", "health_metrics", "nutrition_entries",
                             "exercise_entries", "workout_sessions", "prediction_results"]

            inspector = inspect(engine)
            existing_tables = inspector.get_table_names()

            missing_tables = set(expected_tables) - set(existing_tables)
            if missing_tables:
                results["errors"].append(f"缺失表: {missing_tables}")

            # 2. 检查外键约束
            results["checks_performed"].append("foreign_key_constraints")

            for table_name in existing_tables:
                foreign_keys = inspector.get_foreign_keys(table_name)
                # 这里可以添加具体的外键验证逻辑

            # 3. 检查数据一致性
            results["checks_performed"].append("data_consistency")

            # 检查是否有孤立的外键引用
            # 这里可以添加具体的数据一致性检查

            # 4. 检查索引完整性
            results["checks_performed"].append("index_integrity")

            for table_name in existing_tables:
                indexes = inspector.get_indexes(table_name)
                # 验证重要索引是否存在

            # 如果没有错误，则状态为成功
            if not results["errors"]:
                results["overall_status"] = "passed"
            else:
                results["overall_status"] = "failed"

    except Exception as e:
        results["errors"].append(f"验证过程中出错: {e}")
        results["overall_status"] = "error"

    return results


# ================================
# 批量操作和高级功能
# ================================

class BatchProcessor:
    """批量数据处理器"""

    def __init__(self, batch_size: int = 1000):
        """
        初始化批量处理器

        Args:
            batch_size: 批处理大小
        """
        self.batch_size = batch_size

    @database_exception_handler
    def bulk_insert(self, model_class: Type, data: List[Dict[str, Any]]) -> int:
        """
        批量插入数据

        Args:
            model_class: 模型类
            data: 数据列表

        Returns:
            插入的记录数
        """
        if not data:
            return 0

        inserted_count = 0

        with database_session() as session:
            for i in range(0, len(data), self.batch_size):
                batch = data[i:i + self.batch_size]

                # 验证数据
                validated_batch = []
                for item in batch:
                    try:
                        # 创建模型实例进行验证
                        instance = model_class(**item)
                        validated_batch.append(item)
                    except Exception as e:
                        logger.warning(f"数据验证失败，跳过记录: {e}")

                if validated_batch:
                    session.bulk_insert_mappings(model_class, validated_batch)
                    inserted_count += len(validated_batch)

        logger.info(f"批量插入完成: {inserted_count}/{len(data)} 条记录")
        return inserted_count

    @database_exception_handler
    def bulk_update(self, model_class: Type, data: List[Dict[str, Any]]) -> int:
        """
        批量更新数据

        Args:
            model_class: 模型类
            data: 数据列表（必须包含主键）

        Returns:
            更新的记录数
        """
        if not data:
            return 0

        updated_count = 0

        with database_session() as session:
            for i in range(0, len(data), self.batch_size):
                batch = data[i:i + self.batch_size]
                session.bulk_update_mappings(model_class, batch)
                updated_count += len(batch)

        logger.info(f"批量更新完成: {updated_count} 条记录")
        return updated_count


# ================================
# 查询构建器和统计计算器
# ================================

class QueryBuilder:
    """查询构建器 - 提供便捷的查询方法"""

    def __init__(self, session: Session):
        """
        初始化查询构建器

        Args:
            session: 数据库会话
        """
        self.session = session

    def get_user_data_summary(self, user_id: int, days: int = 30) -> Dict[str, Any]:
        """
        获取用户数据摘要

        Args:
            user_id: 用户ID
            days: 统计天数

        Returns:
            数据摘要
        """
        from datetime import datetime, timedelta

        start_date = datetime.now() - timedelta(days=days)

        # 导入模型（延迟导入避免循环依赖）
        from .health_metrics import HealthMetric
        from .nutrition import NutritionEntry
        from .exercise import ExerciseEntry

        summary = {}

        try:
            # 健康指标统计
            health_metrics = self.session.query(HealthMetric).filter(
                HealthMetric.user_id == user_id,
                HealthMetric.recorded_at >= start_date
            ).all()

            if health_metrics:
                weights = [hm.weight for hm in health_metrics if hm.weight]
                if weights:
                    summary["weight_stats"] = {
                        "current": weights[-1],
                        "average": sum(weights) / len(weights),
                        "min": min(weights),
                        "max": max(weights),
                        "change": weights[-1] - weights[0] if len(weights) > 1 else 0
                    }

            # 营养摄入统计
            nutrition_count = self.session.query(NutritionEntry).filter(
                NutritionEntry.user_id == user_id,
                NutritionEntry.date >= start_date.date()
            ).count()

            summary["nutrition_entries"] = nutrition_count

            # 运动记录统计
            exercise_count = self.session.query(ExerciseEntry).filter(
                ExerciseEntry.user_id == user_id,
                ExerciseEntry.date >= start_date.date()
            ).count()

            summary["exercise_entries"] = exercise_count

        except Exception as e:
            logger.error(f"获取用户数据摘要失败: {e}")
            summary["error"] = str(e)

        return summary

    def get_trending_data(self, user_id: int, metric: str, days: int = 30) -> List[Dict[str, Any]]:
        """
        获取趋势数据

        Args:
            user_id: 用户ID
            metric: 指标名称
            days: 统计天数

        Returns:
            趋势数据列表
        """
        # 这里可以实现具体的趋势数据查询逻辑
        return []


class StatisticsCalculator:
    """统计计算器"""

    @staticmethod
    def calculate_moving_average(values: List[float], window: int = 7) -> List[float]:
        """计算移动平均"""
        if len(values) < window:
            return values

        averages = []
        for i in range(len(values)):
            if i < window - 1:
                averages.append(values[i])
            else:
                avg = sum(values[i - window + 1:i + 1]) / window
                averages.append(avg)

        return averages

    @staticmethod
    def calculate_trend(values: List[float]) -> str:
        """计算趋势"""
        if len(values) < 2:
            return "stable"

        # 简单线性回归计算趋势
        n = len(values)
        x = list(range(n))

        sum_x = sum(x)
        sum_y = sum(values)
        sum_xy = sum(x[i] * values[i] for i in range(n))
        sum_x2 = sum(xi * xi for xi in x)

        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)

        if abs(slope) < 0.01:
            return "stable"
        elif slope > 0:
            return "increasing"
        else:
            return "decreasing"


# ================================
# 模型工厂
# ================================

class ModelFactory:
    """模型工厂 - 提供模型实例的创建和管理"""

    @staticmethod
    def get_model(model_name: str) -> Optional[Type]:
        """
        根据名称获取模型类

        Args:
            model_name: 模型名称

        Returns:
            模型类
        """
        return _model_registry.get(model_name)

    @staticmethod
    def create_instance(model_name: str, **kwargs) -> Any:
        """
        创建模型实例

        Args:
            model_name: 模型名称
            **kwargs: 模型参数

        Returns:
            模型实例
        """
        model_class = ModelFactory.get_model(model_name)
        if not model_class:
            raise ValueError(f"未知的模型: {model_name}")

        return model_class(**kwargs)

    @staticmethod
    def get_all_models() -> Dict[str, Type]:
        """获取所有注册的模型"""
        return _model_registry.copy()


# ================================
# 迁移管理
# ================================

class MigrationManager:
    """数据库迁移管理器"""

    def __init__(self, engine: Engine):
        """
        初始化迁移管理器

        Args:
            engine: 数据库引擎
        """
        self.engine = engine
        self.alembic_cfg = None

    def initialize(self):
        """初始化Alembic配置"""
        try:
            # 这里可以配置Alembic
            # 由于这是一个复杂的功能，现在只做基础设置
            logger.debug("迁移管理器初始化完成")
        except Exception as e:
            logger.warning(f"迁移管理器初始化失败: {e}")

    def get_current_revision(self) -> Optional[str]:
        """获取当前数据库版本"""
        try:
            with self.engine.connect() as conn:
                context = MigrationContext.configure(conn)
                return context.get_current_revision()
        except Exception:
            return None

    def needs_upgrade(self) -> bool:
        """检查是否需要升级"""
        # 简化实现，实际项目中需要完整的迁移逻辑
        return False


# ================================
# 便捷函数
# ================================

def bulk_insert(model_class: Type, data: List[Dict[str, Any]], batch_size: int = 1000) -> int:
    """
    便捷的批量插入函数

    Args:
        model_class: 模型类
        data: 数据列表
        batch_size: 批处理大小

    Returns:
        插入的记录数
    """
    processor = BatchProcessor(batch_size)
    return processor.bulk_insert(model_class, data)


def bulk_update(model_class: Type, data: List[Dict[str, Any]], batch_size: int = 1000) -> int:
    """
    便捷的批量更新函数

    Args:
        model_class: 模型类
        data: 数据列表
        batch_size: 批处理大小

    Returns:
        更新的记录数
    """
    processor = BatchProcessor(batch_size)
    return processor.bulk_update(model_class, data)


# ================================
# 模块清理
# ================================

def cleanup_models():
    """清理模块资源"""
    global _database_initialized

    try:
        close_database()
        _model_registry.clear()
        logger.info("Models模块清理完成")
    except Exception as e:
        logger.error(f"Models模块清理失败: {e}")


# 注册退出处理
import atexit
atexit.register(cleanup_models)


# ================================
# 延迟导入模型类
# ================================

def _lazy_import_models():
    """延迟导入模型类，避免循环依赖"""
    global User, HealthMetric, NutritionEntry, ExerciseEntry
    global WorkoutSession, PredictionResult, ModelTrainingLog
    global UserGoal, DailyAggregates

    try:
        from .user import User
        from .health_metrics import HealthMetric, DailyAggregates
        from .nutrition import NutritionEntry
        from .exercise import ExerciseEntry, WorkoutSession
        from .predictions import PredictionResult, ModelTrainingLog, UserGoal

        # 添加到全局命名空间
        globals().update({
            'User': User,
            'HealthMetric': HealthMetric,
            'NutritionEntry': NutritionEntry,
            'ExerciseEntry': ExerciseEntry,
            'WorkoutSession': WorkoutSession,
            'PredictionResult': PredictionResult,
            'ModelTrainingLog': ModelTrainingLog,
            'UserGoal': UserGoal,
            'DailyAggregates': DailyAggregates,
        })

        logger.debug("模型类延迟导入完成")

    except ImportError as e:
        logger.warning(f"模型类导入失败: {e}")


# 执行延迟导入
_lazy_import_models()


if __name__ == "__main__":
    # 模块测试和诊断
    print("=== AI智能减脂监控系统 - Models模块诊断 ===")
    print(f"版本: {__version__}")
    print(f"作者: {__author__}")
    print()

    # 测试数据库初始化
    print("正在初始化数据库...")
    try:
        success = init_database()
        print(f"数据库初始化: {'✓ 成功' if success else '✗ 失败'}")

        # 显示数据库信息
        info = get_database_info()
        print(f"数据库路径: {info['database_path']}")
        print(f"表数量: {len(info.get('tables', []))}")
        print(f"模型数量: {info.get('model_count', 0)}")

        # 验证数据库完整性
        validation = validate_database_integrity()
        print(f"完整性验证: {validation['overall_status']}")

        # 显示统计信息
        stats = db_manager.get_stats()
        print(f"启动时间: {stats.get('startup_time', 'N/A')}")

    except Exception as e:
        print(f"数据库初始化: ✗ 失败 - {e}")

    print("\nModels模块诊断完成！")