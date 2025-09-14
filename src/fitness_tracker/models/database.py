"""
AI智能减脂监控系统 - 数据库连接和管理系统
文件位置: src/fitness_tracker/models/database.py

功能特性:
- SQLite数据库连接和初始化
- 完整的数据库架构设计
- 连接池管理和性能优化
- 数据库迁移和版本管理
- 事务管理和并发控制
- 数据库备份和恢复功能
- SQLAlchemy ORM集成
- 数据库健康检查和监控
- 查询性能分析和优化
- 数据完整性约束和验证
- 自动化维护和清理
"""

import os
import sqlite3
import shutil
import gzip
import json
import threading
import time
import logging
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Union, Tuple, Generator
from dataclasses import dataclass
from enum import Enum

# SQLAlchemy相关导入
try:
    from sqlalchemy import (
        create_engine, MetaData, Table, Column, Integer, String, Float,
        DateTime, Boolean, Text, ForeignKey, Index, CheckConstraint,
        UniqueConstraint, event, inspect, text
    )
    from sqlalchemy.engine import Engine, Connection
    from sqlalchemy.orm import sessionmaker, Session, declarative_base
    from sqlalchemy.pool import QueuePool, StaticPool
    from sqlalchemy.exc import SQLAlchemyError, IntegrityError, OperationalError
    from sqlalchemy.sql import func
    import alembic
    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.operations import Operations
except ImportError as e:
    print(f"Warning: SQLAlchemy not available: {e}")
    print("Please install with: pip install SQLAlchemy alembic")
    raise

# 导入核心模块
try:
    from ..core import (
        settings, DatabaseError, DatabaseConnectionError,
        DatabaseQueryError, DatabaseTransactionError,
        FileOperationError, exception_handler,
        database_exception_handler
    )
except ImportError:
    # 开发时的相对导入
    from core import (
        settings, DatabaseError, DatabaseConnectionError,
        DatabaseQueryError, DatabaseTransactionError,
        FileOperationError, exception_handler,
        database_exception_handler
    )


# ================================
# 数据库版本和元数据
# ================================

DATABASE_VERSION = "1.0.0"
SCHEMA_VERSION = 1
MIGRATION_TABLE = "alembic_version"

# 数据库性能配置
PRAGMA_SETTINGS = {
    "journal_mode": "WAL",           # Write-Ahead Logging
    "synchronous": "NORMAL",         # 平衡性能和安全性
    "cache_size": -64000,            # 64MB缓存
    "temp_store": "memory",          # 临时表存储在内存
    "mmap_size": 268435456,          # 256MB内存映射
    "optimize": None,                # 优化数据库
    "vacuum": None,                  # 定期清理
    "foreign_keys": "ON",            # 启用外键约束
    "wal_autocheckpoint": 1000,      # WAL自动检查点
    "wal_checkpoint": "TRUNCATE",    # WAL检查点模式
}


# ================================
# 数据库状态枚举
# ================================

class DatabaseStatus(Enum):
    """数据库连接状态"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class BackupStatus(Enum):
    """备份状态"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


# ================================
# 数据库连接信息
# ================================

@dataclass
class DatabaseInfo:
    """数据库连接信息"""
    path: str
    size_bytes: int
    created_at: datetime
    last_modified: datetime
    version: str
    schema_version: int
    table_count: int
    total_records: int
    wal_size: int
    is_healthy: bool


@dataclass
class ConnectionStats:
    """连接统计信息"""
    total_connections: int
    active_connections: int
    peak_connections: int
    total_queries: int
    slow_queries: int
    failed_queries: int
    average_query_time: float
    last_query_time: Optional[datetime]


# ================================
# 数据库基础类
# ================================

# SQLAlchemy声明性基类
Base = declarative_base()

class DatabaseManager:
    """数据库管理器 - 核心数据库操作类"""

    def __init__(self, database_path: Optional[str] = None):
        """
        初始化数据库管理器

        Args:
            database_path: 数据库文件路径，默认使用配置中的路径
        """
        self.database_path = database_path or settings.database.db_path
        self.database_dir = Path(self.database_path).parent

        # 数据库引擎和会话
        self._engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker] = None
        self._metadata: MetaData = MetaData()

        # 状态管理
        self._status = DatabaseStatus.DISCONNECTED
        self._lock = threading.RLock()
        self._connection_stats = ConnectionStats(
            total_connections=0,
            active_connections=0,
            peak_connections=0,
            total_queries=0,
            slow_queries=0,
            failed_queries=0,
            average_query_time=0.0,
            last_query_time=None
        )

        # 性能监控
        self._query_times = []
        self._slow_query_threshold = 1.0  # 1秒

        # 备份管理
        self._backup_lock = threading.Lock()
        self._last_backup = None

        # 日志记录器
        self._logger = logging.getLogger(f"{__name__}.DatabaseManager")

        # 确保数据库目录存在
        self.database_dir.mkdir(parents=True, exist_ok=True)

    @property
    def status(self) -> DatabaseStatus:
        """获取数据库状态"""
        return self._status

    @property
    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self._status == DatabaseStatus.CONNECTED and self._engine is not None

    @property
    def engine(self) -> Optional[Engine]:
        """获取数据库引擎"""
        return self._engine

    @property
    def connection_stats(self) -> ConnectionStats:
        """获取连接统计信息"""
        return self._connection_stats

    def _create_engine(self) -> Engine:
        """
        创建数据库引擎

        Returns:
            SQLAlchemy引擎实例
        """
        database_url = f"sqlite:///{self.database_path}"

        # 引擎配置
        engine_config = {
            "echo": settings.debug,  # 在调试模式下输出SQL
            "echo_pool": settings.debug,
            "pool_pre_ping": True,  # 连接前ping测试
            "pool_recycle": 3600,   # 1小时回收连接
            "connect_args": {
                "check_same_thread": False,  # 允许多线程
                "timeout": 30,               # 连接超时
                "isolation_level": None,     # 自动提交模式
            }
        }

        # 根据配置选择连接池类型
        if settings.database.pool_size > 1:
            engine_config.update({
                "poolclass": QueuePool,
                "pool_size": settings.database.pool_size,
                "max_overflow": settings.database.max_overflow
            })
        else:
            engine_config.update({
                "poolclass": StaticPool,
                "pool_size": 1,
                "max_overflow": 0
            })

        engine = create_engine(database_url, **engine_config)

        # 注册事件监听器
        self._register_engine_events(engine)

        return engine

    def _register_engine_events(self, engine: Engine):
        """注册引擎事件监听器"""

        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            """设置SQLite PRAGMA优化"""
            cursor = dbapi_connection.cursor()

            for pragma, value in PRAGMA_SETTINGS.items():
                if value is not None:
                    cursor.execute(f"PRAGMA {pragma} = {value}")
                else:
                    cursor.execute(f"PRAGMA {pragma}")

            cursor.close()
            self._logger.debug("SQLite PRAGMA设置已应用")

        @event.listens_for(engine, "begin")
        def do_begin(conn):
            """事务开始时的处理"""
            self._connection_stats.active_connections += 1
            if self._connection_stats.active_connections > self._connection_stats.peak_connections:
                self._connection_stats.peak_connections = self._connection_stats.active_connections

        @event.listens_for(engine, "commit")
        def do_commit(conn):
            """事务提交时的处理"""
            self._connection_stats.active_connections = max(0, self._connection_stats.active_connections - 1)

        @event.listens_for(engine, "rollback")
        def do_rollback(conn):
            """事务回滚时的处理"""
            self._connection_stats.active_connections = max(0, self._connection_stats.active_connections - 1)
            self._connection_stats.failed_queries += 1

    @database_exception_handler
    def connect(self, create_tables: bool = True, run_migrations: bool = True) -> bool:
        """
        连接到数据库

        Args:
            create_tables: 是否创建表结构
            run_migrations: 是否运行迁移

        Returns:
            连接是否成功

        Raises:
            DatabaseConnectionError: 连接失败
        """
        with self._lock:
            if self.is_connected:
                self._logger.info("数据库已连接")
                return True

            try:
                self._status = DatabaseStatus.CONNECTING
                self._logger.info(f"正在连接数据库: {self.database_path}")

                # 创建引擎
                self._engine = self._create_engine()

                # 测试连接
                with self._engine.connect() as conn:
                    result = conn.execute(text("SELECT 1"))
                    result.fetchone()

                # 创建会话工厂
                self._session_factory = sessionmaker(bind=self._engine)

                # 检查数据库版本
                current_version = self._get_database_version()
                if current_version is None:
                    self._logger.info("检测到新数据库，将进行初始化")
                    self._initialize_database()

                # 创建表结构
                if create_tables:
                    self._create_tables()

                # 运行迁移
                if run_migrations:
                    self._run_migrations()

                # 更新统计
                self._connection_stats.total_connections += 1
                self._status = DatabaseStatus.CONNECTED

                self._logger.info("数据库连接成功")
                return True

            except Exception as e:
                self._status = DatabaseStatus.ERROR
                error_msg = f"数据库连接失败: {e}"
                self._logger.error(error_msg, exc_info=True)
                raise DatabaseConnectionError(self.database_path, cause=e)

    def disconnect(self) -> bool:
        """
        断开数据库连接

        Returns:
            断开是否成功
        """
        with self._lock:
            if not self.is_connected:
                return True

            try:
                self._logger.info("正在断开数据库连接")

                # 关闭引擎
                if self._engine:
                    self._engine.dispose()
                    self._engine = None

                # 清理会话工厂
                self._session_factory = None

                # 更新状态
                self._status = DatabaseStatus.DISCONNECTED
                self._connection_stats.active_connections = 0

                self._logger.info("数据库连接已断开")
                return True

            except Exception as e:
                self._logger.error(f"断开数据库连接时发生错误: {e}")
                return False

    def _get_database_version(self) -> Optional[str]:
        """
        获取数据库版本

        Returns:
            数据库版本字符串，如果是新数据库返回None
        """
        try:
            with self._engine.connect() as conn:
                # 检查元数据表是否存在
                result = conn.execute(text("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name='database_metadata'
                """))

                if result.fetchone() is None:
                    return None

                # 获取版本信息
                result = conn.execute(text("""
                    SELECT version FROM database_metadata 
                    WHERE key = 'database_version'
                    LIMIT 1
                """))

                row = result.fetchone()
                return row[0] if row else None

        except Exception as e:
            self._logger.warning(f"无法获取数据库版本: {e}")
            return None

    def _initialize_database(self):
        """初始化新数据库"""
        try:
            self._logger.info("初始化新数据库")

            with self._engine.connect() as conn:
                with conn.begin():
                    # 创建元数据表
                    conn.execute(text("""
                        CREATE TABLE IF NOT EXISTS database_metadata (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            key TEXT UNIQUE NOT NULL,
                            value TEXT NOT NULL,
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                        )
                    """))

                    # 插入版本信息
                    metadata_records = [
                        ("database_version", DATABASE_VERSION),
                        ("schema_version", str(SCHEMA_VERSION)),
                        ("created_at", datetime.now().isoformat()),
                        ("initialized_by", "DatabaseManager")
                    ]

                    for key, value in metadata_records:
                        conn.execute(text("""
                            INSERT OR REPLACE INTO database_metadata (key, value)
                            VALUES (:key, :value)
                        """), {"key": key, "value": value})

            self._logger.info("数据库初始化完成")

        except Exception as e:
            raise DatabaseError(f"数据库初始化失败: {e}", cause=e)

    def _create_tables(self):
        """创建数据库表结构"""
        try:
            self._logger.info("创建数据库表结构")

            # 使用Base.metadata创建所有表
            Base.metadata.create_all(self._engine, checkfirst=True)

            # 创建索引和约束
            self._create_indexes()

            self._logger.info("数据库表结构创建完成")

        except Exception as e:
            raise DatabaseError(f"创建数据库表失败: {e}", cause=e)

    def _create_indexes(self):
        """创建数据库索引"""
        indexes = [
            # 用户相关索引
            "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)",
            "CREATE INDEX IF NOT EXISTS idx_users_created_at ON users(created_at)",

            # 健康指标索引
            "CREATE INDEX IF NOT EXISTS idx_health_metrics_user_date ON health_metrics(user_id, date)",
            "CREATE INDEX IF NOT EXISTS idx_health_metrics_type ON health_metrics(metric_type)",

            # 营养记录索引
            "CREATE INDEX IF NOT EXISTS idx_nutrition_user_date ON nutrition_logs(user_id, date)",
            "CREATE INDEX IF NOT EXISTS idx_nutrition_meal_type ON nutrition_logs(meal_type)",

            # 运动记录索引
            "CREATE INDEX IF NOT EXISTS idx_exercise_user_date ON exercise_logs(user_id, date)",
            "CREATE INDEX IF NOT EXISTS idx_exercise_type ON exercise_logs(exercise_type)",

            # 预测结果索引
            "CREATE INDEX IF NOT EXISTS idx_predictions_user_date ON ai_predictions(user_id, prediction_date)",
            "CREATE INDEX IF NOT EXISTS idx_predictions_type ON ai_predictions(prediction_type)",
        ]

        try:
            with self._engine.connect() as conn:
                with conn.begin():
                    for index_sql in indexes:
                        conn.execute(text(index_sql))

            self._logger.debug("数据库索引创建完成")

        except Exception as e:
            self._logger.warning(f"创建索引时出现警告: {e}")

    def _run_migrations(self):
        """运行数据库迁移"""
        try:
            self._logger.info("检查数据库迁移")

            # 这里可以添加Alembic迁移逻辑
            # 目前使用简单的版本检查
            current_schema_version = self._get_schema_version()

            if current_schema_version < SCHEMA_VERSION:
                self._logger.info(f"需要迁移数据库架构: {current_schema_version} -> {SCHEMA_VERSION}")
                self._migrate_schema(current_schema_version, SCHEMA_VERSION)

            self._logger.info("数据库迁移检查完成")

        except Exception as e:
            self._logger.error(f"数据库迁移失败: {e}")
            raise DatabaseError(f"数据库迁移失败: {e}", cause=e)

    def _get_schema_version(self) -> int:
        """获取数据库架构版本"""
        try:
            with self._engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT value FROM database_metadata 
                    WHERE key = 'schema_version'
                    LIMIT 1
                """))
                row = result.fetchone()
                return int(row[0]) if row else 0
        except:
            return 0

    def _migrate_schema(self, from_version: int, to_version: int):
        """执行架构迁移"""
        self._logger.info(f"执行架构迁移: v{from_version} -> v{to_version}")

        # 迁移逻辑可以在这里添加
        # 例如：添加新列、修改约束等

        with self._engine.connect() as conn:
            with conn.begin():
                # 更新架构版本
                conn.execute(text("""
                    UPDATE database_metadata 
                    SET value = :version, updated_at = CURRENT_TIMESTAMP
                    WHERE key = 'schema_version'
                """), {"version": str(to_version)})

    @contextmanager
    def get_session(self, auto_commit: bool = False) -> Generator[Session, None, None]:
        """
        获取数据库会话上下文管理器

        Args:
            auto_commit: 是否自动提交事务

        Yields:
            SQLAlchemy会话对象

        Raises:
            DatabaseError: 会话创建失败
        """
        if not self.is_connected:
            raise DatabaseError("数据库未连接")

        session = self._session_factory()
        start_time = time.time()

        try:
            yield session

            if auto_commit:
                session.commit()

        except Exception as e:
            session.rollback()
            self._connection_stats.failed_queries += 1
            raise DatabaseQueryError("数据库会话错误", cause=e)

        finally:
            # 记录查询时间
            query_time = time.time() - start_time
            self._query_times.append(query_time)

            # 保持最近1000次查询记录
            if len(self._query_times) > 1000:
                self._query_times = self._query_times[-1000:]

            # 更新统计
            self._connection_stats.total_queries += 1
            self._connection_stats.last_query_time = datetime.now()

            if query_time > self._slow_query_threshold:
                self._connection_stats.slow_queries += 1
                self._logger.warning(f"慢查询检测: {query_time:.3f}秒")

            # 计算平均查询时间
            if self._query_times:
                self._connection_stats.average_query_time = sum(self._query_times) / len(self._query_times)

            session.close()

    @contextmanager
    def get_connection(self) -> Generator[Connection, None, None]:
        """
        获取原生数据库连接

        Yields:
            SQLAlchemy连接对象
        """
        if not self.is_connected:
            raise DatabaseError("数据库未连接")

        with self._engine.connect() as conn:
            yield conn

    def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        fetch_all: bool = True
    ) -> List[Dict[str, Any]]:
        """
        执行SQL查询

        Args:
            query: SQL查询语句
            params: 查询参数
            fetch_all: 是否获取所有结果

        Returns:
            查询结果列表
        """
        try:
            with self.get_connection() as conn:
                result = conn.execute(text(query), params or {})

                if fetch_all:
                    rows = result.fetchall()
                    # 转换为字典列表
                    columns = result.keys()
                    return [dict(zip(columns, row)) for row in rows]
                else:
                    row = result.fetchone()
                    if row:
                        columns = result.keys()
                        return [dict(zip(columns, row))]
                    return []

        except Exception as e:
            raise DatabaseQueryError(query, cause=e)

    def execute_script(self, script_path: str):
        """
        执行SQL脚本文件

        Args:
            script_path: 脚本文件路径
        """
        script_path = Path(script_path)

        if not script_path.exists():
            raise FileOperationError(f"SQL脚本文件不存在: {script_path}")

        try:
            with open(script_path, 'r', encoding='utf-8') as f:
                script_content = f.read()

            # 分割和执行SQL语句
            statements = [stmt.strip() for stmt in script_content.split(';') if stmt.strip()]

            with self.get_connection() as conn:
                with conn.begin():
                    for statement in statements:
                        if statement:
                            conn.execute(text(statement))

            self._logger.info(f"SQL脚本执行完成: {script_path}")

        except Exception as e:
            raise DatabaseError(f"执行SQL脚本失败 {script_path}: {e}", cause=e)

    def get_database_info(self) -> DatabaseInfo:
        """
        获取数据库信息

        Returns:
            数据库信息对象
        """
        if not self.is_connected:
            raise DatabaseError("数据库未连接")

        db_path = Path(self.database_path)

        # 基本文件信息
        stat_info = db_path.stat()

        # 数据库内部信息
        with self.get_connection() as conn:
            # 表数量
            table_result = conn.execute(text("""
                SELECT COUNT(*) FROM sqlite_master WHERE type='table'
            """))
            table_count = table_result.scalar()

            # 总记录数（估算）
            total_records = 0
            tables_result = conn.execute(text("""
                SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'
            """))

            for (table_name,) in tables_result.fetchall():
                try:
                    count_result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                    total_records += count_result.scalar() or 0
                except:
                    pass  # 跳过有问题的表

            # WAL文件大小
            wal_path = db_path.with_suffix('.db-wal')
            wal_size = wal_path.stat().st_size if wal_path.exists() else 0

            # 数据库版本
            version_result = conn.execute(text("""
                SELECT value FROM database_metadata 
                WHERE key = 'database_version'
                LIMIT 1
            """))
            version_row = version_result.fetchone()
            version = version_row[0] if version_row else "unknown"

            # 架构版本
            schema_result = conn.execute(text("""
                SELECT value FROM database_metadata 
                WHERE key = 'schema_version'
                LIMIT 1
            """))
            schema_row = schema_result.fetchone()
            schema_version = int(schema_row[0]) if schema_row else 0

        # 健康检查
        is_healthy = self._perform_health_check()

        return DatabaseInfo(
            path=str(db_path),
            size_bytes=stat_info.st_size,
            created_at=datetime.fromtimestamp(stat_info.st_ctime),
            last_modified=datetime.fromtimestamp(stat_info.st_mtime),
            version=version,
            schema_version=schema_version,
            table_count=table_count,
            total_records=total_records,
            wal_size=wal_size,
            is_healthy=is_healthy
        )

    def _perform_health_check(self) -> bool:
        """
        执行数据库健康检查

        Returns:
            数据库是否健康
        """
        try:
            with self.get_connection() as conn:
                # 检查数据库完整性
                result = conn.execute(text("PRAGMA integrity_check"))
                integrity_result = result.scalar()

                if integrity_result != "ok":
                    self._logger.error(f"数据库完整性检查失败: {integrity_result}")
                    return False

                # 检查WAL模式
                result = conn.execute(text("PRAGMA journal_mode"))
                journal_mode = result.scalar()

                if journal_mode.upper() != "WAL":
                    self._logger.warning(f"数据库未使用WAL模式: {journal_mode}")

                # 检查外键约束
                result = conn.execute(text("PRAGMA foreign_keys"))
                foreign_keys = result.scalar()

                if not foreign_keys:
                    self._logger.warning("外键约束未启用")

                return True

        except Exception as e:
            self._logger.error(f"数据库健康检查失败: {e}")
            return False

    def optimize_database(self):
        """优化数据库性能"""
        try:
            self._logger.info("开始优化数据库")

            with self.get_connection() as conn:
                # 分析查询计划
                conn.execute(text("ANALYZE"))

                # 重新组织数据库
                conn.execute(text("VACUUM"))

                # 优化WAL文件
                conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))

            self._logger.info("数据库优化完成")

        except Exception as e:
            self._logger.error(f"数据库优化失败: {e}")
            raise DatabaseError(f"数据库优化失败: {e}", cause=e)

    def create_backup(self, backup_path: Optional[str] = None, compress: bool = True) -> str:
        """
        创建数据库备份

        Args:
            backup_path: 备份文件路径
            compress: 是否压缩备份文件

        Returns:
            备份文件路径
        """
        with self._backup_lock:
            try:
                if backup_path is None:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    backup_name = f"fitness_tracker_backup_{timestamp}"
                    backup_extension = ".gz" if compress else ".db"
                    backup_path = self.database_dir.parent / "backups" / f"{backup_name}{backup_extension}"

                backup_path = Path(backup_path)
                backup_path.parent.mkdir(parents=True, exist_ok=True)

                self._logger.info(f"创建数据库备份: {backup_path}")

                # 检查点WAL文件
                if self.is_connected:
                    with self.get_connection() as conn:
                        conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))

                # 复制数据库文件
                if compress:
                    with open(self.database_path, 'rb') as src_file:
                        with gzip.open(backup_path, 'wb') as backup_file:
                            shutil.copyfileobj(src_file, backup_file)
                else:
                    shutil.copy2(self.database_path, backup_path)

                # 验证备份完整性
                self._verify_backup(backup_path, compress)

                self._last_backup = datetime.now()
                self._logger.info(f"数据库备份创建成功: {backup_path}")

                return str(backup_path)

            except Exception as e:
                error_msg = f"创建数据库备份失败: {e}"
                self._logger.error(error_msg)
                raise DatabaseError(error_msg, cause=e)

    def _verify_backup(self, backup_path: Path, compressed: bool):
        """验证备份文件完整性"""
        try:
            if compressed:
                # 验证压缩文件
                with gzip.open(backup_path, 'rb') as f:
                    # 读取文件头验证SQLite格式
                    header = f.read(16)
                    if not header.startswith(b'SQLite format 3\x00'):
                        raise ValueError("备份文件不是有效的SQLite数据库")
            else:
                # 直接验证SQLite文件
                test_engine = create_engine(f"sqlite:///{backup_path}")
                with test_engine.connect() as conn:
                    result = conn.execute(text("SELECT 1"))
                    result.fetchone()
                test_engine.dispose()

            self._logger.debug(f"备份文件验证成功: {backup_path}")

        except Exception as e:
            raise ValueError(f"备份文件验证失败: {e}")

    def restore_backup(self, backup_path: str, overwrite: bool = False):
        """
        从备份恢复数据库

        Args:
            backup_path: 备份文件路径
            overwrite: 是否覆盖现有数据库
        """
        backup_path = Path(backup_path)

        if not backup_path.exists():
            raise FileOperationError(f"备份文件不存在: {backup_path}")

        if not overwrite and Path(self.database_path).exists():
            raise DatabaseError("目标数据库已存在，请设置 overwrite=True 以覆盖")

        try:
            self._logger.info(f"从备份恢复数据库: {backup_path}")

            # 断开当前连接
            if self.is_connected:
                self.disconnect()

            # 恢复数据库文件
            if backup_path.suffix == '.gz':
                # 解压恢复
                with gzip.open(backup_path, 'rb') as backup_file:
                    with open(self.database_path, 'wb') as db_file:
                        shutil.copyfileobj(backup_file, db_file)
            else:
                # 直接复制
                shutil.copy2(backup_path, self.database_path)

            # 重新连接
            self.connect()

            # 验证恢复的数据库
            if not self._perform_health_check():
                raise DatabaseError("恢复的数据库健康检查失败")

            self._logger.info("数据库恢复完成")

        except Exception as e:
            error_msg = f"数据库恢复失败: {e}"
            self._logger.error(error_msg)
            raise DatabaseError(error_msg, cause=e)

    def cleanup_old_backups(self, keep_days: int = 30, keep_count: int = 10):
        """
        清理旧的备份文件

        Args:
            keep_days: 保留天数
            keep_count: 最少保留数量
        """
        backup_dir = self.database_dir.parent / "backups"

        if not backup_dir.exists():
            return

        try:
            # 获取所有备份文件
            backup_files = []
            for pattern in ["*.db", "*.gz"]:
                backup_files.extend(backup_dir.glob(pattern))

            # 按修改时间排序
            backup_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)

            # 计算需要删除的文件
            cutoff_time = time.time() - (keep_days * 24 * 60 * 60)
            files_to_delete = []

            for i, backup_file in enumerate(backup_files):
                # 保留最新的keep_count个文件
                if i < keep_count:
                    continue

                # 删除超过保留天数的文件
                if backup_file.stat().st_mtime < cutoff_time:
                    files_to_delete.append(backup_file)

            # 删除文件
            deleted_count = 0
            for backup_file in files_to_delete:
                try:
                    backup_file.unlink()
                    deleted_count += 1
                except Exception as e:
                    self._logger.warning(f"删除备份文件失败 {backup_file}: {e}")

            if deleted_count > 0:
                self._logger.info(f"清理了 {deleted_count} 个旧备份文件")

        except Exception as e:
            self._logger.error(f"清理备份文件失败: {e}")

    def get_performance_stats(self) -> Dict[str, Any]:
        """
        获取数据库性能统计

        Returns:
            性能统计字典
        """
        stats = {
            "connection_stats": {
                "total_connections": self._connection_stats.total_connections,
                "active_connections": self._connection_stats.active_connections,
                "peak_connections": self._connection_stats.peak_connections,
                "total_queries": self._connection_stats.total_queries,
                "slow_queries": self._connection_stats.slow_queries,
                "failed_queries": self._connection_stats.failed_queries,
                "average_query_time": self._connection_stats.average_query_time,
                "last_query_time": self._connection_stats.last_query_time.isoformat() if self._connection_stats.last_query_time else None
            },
            "query_performance": {
                "slow_query_threshold": self._slow_query_threshold,
                "recent_query_times": self._query_times[-100:] if self._query_times else [],
                "min_query_time": min(self._query_times) if self._query_times else 0,
                "max_query_time": max(self._query_times) if self._query_times else 0
            },
            "backup_info": {
                "last_backup": self._last_backup.isoformat() if self._last_backup else None,
                "backup_directory": str(self.database_dir.parent / "backups")
            }
        }

        # 添加数据库内部统计
        if self.is_connected:
            try:
                with self.get_connection() as conn:
                    # 缓存统计
                    cache_result = conn.execute(text("PRAGMA cache_size"))
                    cache_size = cache_result.scalar()

                    # WAL信息
                    wal_result = conn.execute(text("PRAGMA wal_autocheckpoint"))
                    wal_checkpoint = wal_result.scalar()

                    stats["database_config"] = {
                        "cache_size": cache_size,
                        "wal_autocheckpoint": wal_checkpoint
                    }
            except:
                pass  # 忽略获取内部统计的错误

        return stats

    def __enter__(self):
        """上下文管理器入口"""
        if not self.is_connected:
            self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        if self.is_connected:
            self.disconnect()


# ================================
# 全局数据库实例
# ================================

# 全局数据库管理器实例
_db_manager: Optional[DatabaseManager] = None
_db_lock = threading.Lock()


def get_database_manager() -> DatabaseManager:
    """
    获取全局数据库管理器实例

    Returns:
        数据库管理器实例
    """
    global _db_manager

    with _db_lock:
        if _db_manager is None:
            _db_manager = DatabaseManager()
        return _db_manager


def initialize_database(
    database_path: Optional[str] = None,
    create_tables: bool = True,
    run_migrations: bool = True
) -> DatabaseManager:
    """
    初始化数据库

    Args:
        database_path: 数据库路径
        create_tables: 是否创建表
        run_migrations: 是否运行迁移

    Returns:
        数据库管理器实例
    """
    global _db_manager

    with _db_lock:
        if database_path:
            _db_manager = DatabaseManager(database_path)
        else:
            _db_manager = get_database_manager()

        if not _db_manager.is_connected:
            _db_manager.connect(create_tables=create_tables, run_migrations=run_migrations)

        return _db_manager


def cleanup_database():
    """清理数据库连接"""
    global _db_manager

    with _db_lock:
        if _db_manager and _db_manager.is_connected:
            _db_manager.disconnect()
            _db_manager = None


# 便捷函数
def get_session(**kwargs):
    """获取数据库会话"""
    db_manager = get_database_manager()
    return db_manager.get_session(**kwargs)


def get_connection():
    """获取数据库连接"""
    db_manager = get_database_manager()
    return db_manager.get_connection()


def execute_query(query: str, params: Optional[Dict[str, Any]] = None, **kwargs):
    """执行SQL查询"""
    db_manager = get_database_manager()
    return db_manager.execute_query(query, params, **kwargs)


# 导出列表
__all__ = [
    # 核心类
    "DatabaseManager",
    "Base",

    # 枚举
    "DatabaseStatus",
    "BackupStatus",

    # 数据类
    "DatabaseInfo",
    "ConnectionStats",

    # 全局函数
    "get_database_manager",
    "initialize_database",
    "cleanup_database",
    "get_session",
    "get_connection",
    "execute_query",

    # 常量
    "DATABASE_VERSION",
    "SCHEMA_VERSION",
]


# 自动清理
import atexit
atexit.register(cleanup_database)


if __name__ == "__main__":
    # 数据库系统测试
    print("=== AI智能减脂监控系统 - 数据库管理测试 ===")

    # 创建测试数据库
    test_db_path = "test_fitness_tracker.db"

    try:
        # 初始化数据库
        db_manager = DatabaseManager(test_db_path)
        print(f"数据库管理器创建成功: {test_db_path}")

        # 连接数据库
        db_manager.connect()
        print(f"数据库连接状态: {db_manager.status.value}")

        # 获取数据库信息
        db_info = db_manager.get_database_info()
        print(f"数据库版本: {db_info.version}")
        print(f"架构版本: {db_info.schema_version}")
        print(f"数据库大小: {db_info.size_bytes} bytes")
        print(f"健康状态: {'健康' if db_info.is_healthy else '异常'}")

        # 测试会话
        with db_manager.get_session() as session:
            result = session.execute(text("SELECT sqlite_version()"))
            sqlite_version = result.scalar()
            print(f"SQLite版本: {sqlite_version}")

        # 性能统计
        perf_stats = db_manager.get_performance_stats()
        print(f"总查询数: {perf_stats['connection_stats']['total_queries']}")
        print(f"平均查询时间: {perf_stats['connection_stats']['average_query_time']:.4f}秒")

        # 创建备份
        backup_path = db_manager.create_backup()
        print(f"备份创建成功: {backup_path}")

        # 断开连接
        db_manager.disconnect()
        print("数据库连接已断开")

        # 清理测试文件
        import os
        if os.path.exists(test_db_path):
            os.unlink(test_db_path)
        print("测试文件已清理")

    except Exception as e:
        print(f"数据库测试失败: {e}")
        import traceback
        traceback.print_exc()

    print("数据库管理系统测试完成！")