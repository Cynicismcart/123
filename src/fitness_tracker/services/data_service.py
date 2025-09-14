"""
AI智能减脂监控系统 - 数据服务业务逻辑层
文件位置: src/fitness_tracker/services/data_service.py

功能特性:
- 完整的数据CRUD操作业务逻辑封装
- 用户数据管理服务（创建、更新、查询、删除）
- 健康指标数据服务（体重、体脂、血压等记录管理）
- 营养数据服务（食物摄入、宏量营养素分析）
- 运动数据服务（训练记录、消耗计算）
- 数据验证和业务规则检查
- 数据聚合和统计分析
- 数据导入导出功能
- 缓存策略和性能优化
- 事务管理和并发控制
- 数据备份和同步服务
- 批量操作和数据迁移
- 实时数据更新通知
"""

import json
import csv
import io
import threading
import asyncio
from datetime import datetime, date, timedelta
from typing import (
    Dict, List, Tuple, Any, Optional, Union, Callable,
    TypeVar, Generic, Set, Iterator
)
from dataclasses import dataclass, asdict
from decimal import Decimal
from pathlib import Path
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

# SQLAlchemy相关导入
try:
    from sqlalchemy import (
        create_engine, text, and_, or_, not_, func,
        select, insert, update, delete, exists
    )
    from sqlalchemy.orm import sessionmaker, Session, scoped_session
    from sqlalchemy.exc import (
        SQLAlchemyError, IntegrityError, OperationalError,
        InvalidRequestError, NoResultFound, MultipleResultsFound
    )
    from sqlalchemy.pool import StaticPool
    from sqlalchemy.sql import ClauseElement
except ImportError as e:
    print(f"SQLAlchemy not available: {e}")

# 导入项目模块
try:
    from ..core import (
        settings, FitnessTrackerException, DatabaseError, ValidationError,
        FitnessCalculator, DataFormatter, DateTimeUtils, CacheUtils,
        StatsUtils, database_exception_handler, validation_exception_handler
    )
    from ..models import (
        get_database_engine, get_session_factory,
        User, HealthMetric, NutritionEntry, Exercise,
        WorkoutSession, PredictionResult, DailySummary
    )
except ImportError:
    # 开发时的导入方案
    print("Warning: Could not import project modules")


# ================================
# 数据类型定义
# ================================

T = TypeVar('T')
ModelType = TypeVar('ModelType')

@dataclass
class QueryOptions:
    """查询选项配置"""
    limit: Optional[int] = None
    offset: int = 0
    order_by: Optional[str] = None
    order_desc: bool = False
    include_deleted: bool = False
    use_cache: bool = True
    cache_ttl: int = 3600  # 缓存时间（秒）


@dataclass
class AggregationOptions:
    """聚合查询选项"""
    group_by_period: str = "day"  # day, week, month, year
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    metrics: List[str] = None
    include_trends: bool = True
    include_statistics: bool = True


@dataclass
class ExportOptions:
    """数据导出选项"""
    format: str = "json"  # json, csv, excel
    date_range: Optional[Tuple[date, date]] = None
    include_metadata: bool = True
    include_calculations: bool = True
    compress: bool = False
    encrypt: bool = False


@dataclass
class ImportOptions:
    """数据导入选项"""
    validate_data: bool = True
    update_existing: bool = False
    skip_errors: bool = True
    batch_size: int = 1000
    create_backup: bool = True


@dataclass
class DataSyncOptions:
    """数据同步选项"""
    sync_direction: str = "bidirectional"  # upload, download, bidirectional
    conflict_resolution: str = "timestamp"  # timestamp, manual, local, remote
    include_attachments: bool = False
    compress_data: bool = True


# ================================
# 基础数据服务类
# ================================

class BaseDataService:
    """基础数据服务类"""

    def __init__(self, session_factory: Optional[sessionmaker] = None):
        """
        初始化数据服务

        Args:
            session_factory: SQLAlchemy会话工厂
        """
        self.session_factory = session_factory or get_session_factory()
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self._cache = {}
        self._cache_lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="DataService")

    @contextmanager
    def get_session(self, autocommit: bool = True) -> Session:
        """
        获取数据库会话的上下文管理器

        Args:
            autocommit: 是否自动提交

        Yields:
            数据库会话
        """
        session = self.session_factory()
        try:
            yield session
            if autocommit:
                session.commit()
        except Exception as e:
            session.rollback()
            self.logger.error(f"数据库会话出错: {e}")
            raise
        finally:
            session.close()

    def _build_query_conditions(self, model_class, filters: Dict[str, Any]) -> List[ClauseElement]:
        """
        构建查询条件

        Args:
            model_class: 模型类
            filters: 过滤条件

        Returns:
            查询条件列表
        """
        conditions = []

        for field, value in filters.items():
            if hasattr(model_class, field):
                column = getattr(model_class, field)

                if isinstance(value, dict):
                    # 支持操作符查询
                    for op, val in value.items():
                        if op == "eq":
                            conditions.append(column == val)
                        elif op == "ne":
                            conditions.append(column != val)
                        elif op == "gt":
                            conditions.append(column > val)
                        elif op == "gte":
                            conditions.append(column >= val)
                        elif op == "lt":
                            conditions.append(column < val)
                        elif op == "lte":
                            conditions.append(column <= val)
                        elif op == "in":
                            conditions.append(column.in_(val))
                        elif op == "like":
                            conditions.append(column.like(f"%{val}%"))
                        elif op == "between":
                            conditions.append(column.between(val[0], val[1]))
                else:
                    # 简单相等查询
                    conditions.append(column == value)

        return conditions

    def _apply_query_options(self, query, options: QueryOptions):
        """
        应用查询选项

        Args:
            query: SQLAlchemy查询对象
            options: 查询选项

        Returns:
            应用选项后的查询对象
        """
        if options.order_by:
            if options.order_desc:
                query = query.order_by(text(f"{options.order_by} DESC"))
            else:
                query = query.order_by(text(options.order_by))

        if options.offset > 0:
            query = query.offset(options.offset)

        if options.limit:
            query = query.limit(options.limit)

        return query

    @database_exception_handler
    def _execute_query(
        self,
        query_func: Callable[[Session], T],
        use_cache: bool = False,
        cache_key: Optional[str] = None,
        cache_ttl: int = 3600
    ) -> T:
        """
        执行数据库查询

        Args:
            query_func: 查询函数
            use_cache: 是否使用缓存
            cache_key: 缓存键
            cache_ttl: 缓存TTL

        Returns:
            查询结果
        """
        if use_cache and cache_key:
            cached_result = self._get_from_cache(cache_key)
            if cached_result is not None:
                return cached_result

        with self.get_session(autocommit=False) as session:
            result = query_func(session)

            if use_cache and cache_key:
                self._set_cache(cache_key, result, ttl=cache_ttl)

            return result

    def _get_from_cache(self, key: str) -> Any:
        """从缓存获取数据"""
        with self._cache_lock:
            cache_entry = self._cache.get(key)
            if cache_entry:
                timestamp, ttl, data = cache_entry
                if datetime.now().timestamp() - timestamp < ttl:
                    return data
                else:
                    del self._cache[key]
        return None

    def _set_cache(self, key: str, data: Any, ttl: int = 3600):
        """设置缓存数据"""
        with self._cache_lock:
            self._cache[key] = (datetime.now().timestamp(), ttl, data)

    def clear_cache(self, pattern: Optional[str] = None):
        """清理缓存"""
        with self._cache_lock:
            if pattern:
                keys_to_remove = [k for k in self._cache.keys() if pattern in k]
                for key in keys_to_remove:
                    del self._cache[key]
            else:
                self._cache.clear()


# ================================
# 用户数据服务
# ================================

class UserDataService(BaseDataService):
    """用户数据管理服务"""

    @validation_exception_handler
    def create_user(
        self,
        username: str,
        email: str,
        password_hash: str,
        profile_data: Dict[str, Any]
    ) -> User:
        """
        创建新用户

        Args:
            username: 用户名
            email: 邮箱
            password_hash: 密码哈希
            profile_data: 用户资料数据

        Returns:
            创建的用户对象
        """
        def _create(session: Session) -> User:
            # 检查用户名和邮箱唯一性
            existing_user = session.query(User).filter(
                or_(User.username == username, User.email == email)
            ).first()

            if existing_user:
                if existing_user.username == username:
                    raise ValidationError("用户名已存在")
                else:
                    raise ValidationError("邮箱已被注册")

            # 创建用户
            user = User(
                username=username,
                email=email,
                password_hash=password_hash,
                **profile_data
            )

            session.add(user)
            session.flush()  # 获取ID

            # 创建默认的用户设置
            self._create_default_user_settings(session, user.id)

            self.logger.info(f"创建新用户: {username} (ID: {user.id})")
            return user

        return self._execute_query(_create)

    def _create_default_user_settings(self, session: Session, user_id: int):
        """创建用户默认设置"""
        # 这里可以创建用户的默认偏好设置
        pass

    @database_exception_handler
    def get_user(self, user_id: int, use_cache: bool = True) -> Optional[User]:
        """
        获取用户信息

        Args:
            user_id: 用户ID
            use_cache: 是否使用缓存

        Returns:
            用户对象或None
        """
        def _get(session: Session) -> Optional[User]:
            return session.query(User).filter(User.id == user_id).first()

        cache_key = f"user:{user_id}" if use_cache else None
        return self._execute_query(_get, use_cache=use_cache, cache_key=cache_key)

    @database_exception_handler
    def get_user_by_username(self, username: str) -> Optional[User]:
        """根据用户名获取用户"""
        def _get(session: Session) -> Optional[User]:
            return session.query(User).filter(User.username == username).first()

        return self._execute_query(_get)

    @database_exception_handler
    def get_user_by_email(self, email: str) -> Optional[User]:
        """根据邮箱获取用户"""
        def _get(session: Session) -> Optional[User]:
            return session.query(User).filter(User.email == email).first()

        return self._execute_query(_get)

    @validation_exception_handler
    def update_user(
        self,
        user_id: int,
        updates: Dict[str, Any],
        validate_changes: bool = True
    ) -> User:
        """
        更新用户信息

        Args:
            user_id: 用户ID
            updates: 更新数据
            validate_changes: 是否验证更改

        Returns:
            更新后的用户对象
        """
        def _update(session: Session) -> User:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValidationError(f"用户不存在: {user_id}")

            if validate_changes:
                self._validate_user_updates(updates)

            # 应用更新
            for field, value in updates.items():
                if hasattr(user, field) and field != 'id':
                    setattr(user, field, value)

            user.updated_at = datetime.now()

            self.logger.info(f"更新用户信息: {user_id}")
            return user

        result = self._execute_query(_update)

        # 清除用户缓存
        self.clear_cache(f"user:{user_id}")

        return result

    def _validate_user_updates(self, updates: Dict[str, Any]):
        """验证用户更新数据"""
        if 'email' in updates:
            from ..core.utils import StringUtils
            if not StringUtils.is_valid_email(updates['email']):
                raise ValidationError("邮箱格式无效")

        if 'age' in updates:
            age = updates['age']
            if not (16 <= age <= 120):
                raise ValidationError("年龄必须在16-120岁之间")

        if 'height' in updates:
            height = updates['height']
            if not (100 <= height <= 250):
                raise ValidationError("身高必须在100-250厘米之间")

    @database_exception_handler
    def delete_user(self, user_id: int, hard_delete: bool = False) -> bool:
        """
        删除用户

        Args:
            user_id: 用户ID
            hard_delete: 是否硬删除

        Returns:
            删除是否成功
        """
        def _delete(session: Session) -> bool:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return False

            if hard_delete:
                # 硬删除：删除所有相关数据
                self._delete_user_related_data(session, user_id)
                session.delete(user)
            else:
                # 软删除：标记为已删除
                user.is_active = False
                user.deleted_at = datetime.now()

            self.logger.info(f"删除用户: {user_id} (硬删除: {hard_delete})")
            return True

        result = self._execute_query(_delete)

        # 清除缓存
        self.clear_cache(f"user:{user_id}")

        return result

    def _delete_user_related_data(self, session: Session, user_id: int):
        """删除用户相关的所有数据"""
        # 删除健康指标
        session.query(HealthMetric).filter(HealthMetric.user_id == user_id).delete()

        # 删除营养记录
        session.query(NutritionEntry).filter(NutritionEntry.user_id == user_id).delete()

        # 删除运动记录
        session.query(Exercise).filter(Exercise.user_id == user_id).delete()
        session.query(WorkoutSession).filter(WorkoutSession.user_id == user_id).delete()

        # 删除预测结果
        session.query(PredictionResult).filter(PredictionResult.user_id == user_id).delete()

        # 删除每日总结
        session.query(DailySummary).filter(DailySummary.user_id == user_id).delete()

    @database_exception_handler
    def get_users(
        self,
        filters: Optional[Dict[str, Any]] = None,
        options: Optional[QueryOptions] = None
    ) -> List[User]:
        """
        获取用户列表

        Args:
            filters: 过滤条件
            options: 查询选项

        Returns:
            用户列表
        """
        def _get_users(session: Session) -> List[User]:
            query = session.query(User)

            if filters:
                conditions = self._build_query_conditions(User, filters)
                query = query.filter(and_(*conditions))

            if options:
                query = self._apply_query_options(query, options)

            return query.all()

        return self._execute_query(_get_users)

    @database_exception_handler
    def get_user_statistics(self, user_id: int) -> Dict[str, Any]:
        """
        获取用户统计信息

        Args:
            user_id: 用户ID

        Returns:
            统计信息字典
        """
        def _get_stats(session: Session) -> Dict[str, Any]:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {}

            # 基本统计
            stats = {
                "user_info": {
                    "id": user.id,
                    "username": user.username,
                    "created_at": user.created_at,
                    "last_login": user.last_login_at,
                    "is_active": user.is_active
                },
                "data_counts": {}
            }

            # 数据统计
            health_count = session.query(func.count(HealthMetric.id)).filter(
                HealthMetric.user_id == user_id
            ).scalar()

            nutrition_count = session.query(func.count(NutritionEntry.id)).filter(
                NutritionEntry.user_id == user_id
            ).scalar()

            exercise_count = session.query(func.count(Exercise.id)).filter(
                Exercise.user_id == user_id
            ).scalar()

            workout_count = session.query(func.count(WorkoutSession.id)).filter(
                WorkoutSession.user_id == user_id
            ).scalar()

            stats["data_counts"] = {
                "health_metrics": health_count,
                "nutrition_entries": nutrition_count,
                "exercises": exercise_count,
                "workouts": workout_count
            }

            # 最近活动
            latest_metric = session.query(HealthMetric).filter(
                HealthMetric.user_id == user_id
            ).order_by(HealthMetric.recorded_at.desc()).first()

            if latest_metric:
                stats["last_data_entry"] = latest_metric.recorded_at

            return stats

        cache_key = f"user_stats:{user_id}"
        return self._execute_query(
            _get_stats,
            use_cache=True,
            cache_key=cache_key,
            cache_ttl=3600
        )


# ================================
# 健康指标数据服务
# ================================

class HealthMetricsService(BaseDataService):
    """健康指标数据管理服务"""

    @validation_exception_handler
    def record_weight(
        self,
        user_id: int,
        weight_kg: float,
        recorded_at: Optional[datetime] = None,
        notes: Optional[str] = None
    ) -> HealthMetric:
        """
        记录体重数据

        Args:
            user_id: 用户ID
            weight_kg: 体重（公斤）
            recorded_at: 记录时间
            notes: 备注

        Returns:
            健康指标记录
        """
        # 验证体重数据
        if not (30.0 <= weight_kg <= 300.0):
            raise ValidationError(f"体重数据超出有效范围: {weight_kg}kg")

        def _record(session: Session) -> HealthMetric:
            # 检查今天是否已有记录
            today = (recorded_at or datetime.now()).date()
            existing = session.query(HealthMetric).filter(
                and_(
                    HealthMetric.user_id == user_id,
                    HealthMetric.metric_type == "weight",
                    func.date(HealthMetric.recorded_at) == today
                )
            ).first()

            if existing:
                # 更新现有记录
                existing.metric_value = weight_kg
                existing.notes = notes
                existing.updated_at = datetime.now()
                self.logger.info(f"更新体重记录: 用户{user_id}, {weight_kg}kg")
                return existing
            else:
                # 创建新记录
                metric = HealthMetric(
                    user_id=user_id,
                    metric_type="weight",
                    metric_value=weight_kg,
                    unit="kg",
                    recorded_at=recorded_at or datetime.now(),
                    notes=notes
                )
                session.add(metric)
                session.flush()

                self.logger.info(f"记录体重: 用户{user_id}, {weight_kg}kg")
                return metric

        result = self._execute_query(_record)

        # 清除相关缓存
        self.clear_cache(f"health_metrics:user:{user_id}")

        return result

    @validation_exception_handler
    def record_body_fat(
        self,
        user_id: int,
        body_fat_percentage: float,
        measurement_method: str = "scale",
        recorded_at: Optional[datetime] = None,
        notes: Optional[str] = None
    ) -> HealthMetric:
        """
        记录体脂率数据

        Args:
            user_id: 用户ID
            body_fat_percentage: 体脂率百分比
            measurement_method: 测量方法
            recorded_at: 记录时间
            notes: 备注

        Returns:
            健康指标记录
        """
        # 验证体脂率数据
        if not (3.0 <= body_fat_percentage <= 50.0):
            raise ValidationError(f"体脂率数据超出有效范围: {body_fat_percentage}%")

        def _record(session: Session) -> HealthMetric:
            metric = HealthMetric(
                user_id=user_id,
                metric_type="body_fat",
                metric_value=body_fat_percentage,
                unit="percentage",
                recorded_at=recorded_at or datetime.now(),
                notes=notes,
                metadata={"measurement_method": measurement_method}
            )

            session.add(metric)
            session.flush()

            self.logger.info(f"记录体脂率: 用户{user_id}, {body_fat_percentage}%")
            return metric

        result = self._execute_query(_record)
        self.clear_cache(f"health_metrics:user:{user_id}")
        return result

    @validation_exception_handler
    def record_blood_pressure(
        self,
        user_id: int,
        systolic: int,
        diastolic: int,
        pulse: Optional[int] = None,
        recorded_at: Optional[datetime] = None,
        notes: Optional[str] = None
    ) -> HealthMetric:
        """
        记录血压数据

        Args:
            user_id: 用户ID
            systolic: 收缩压
            diastolic: 舒张压
            pulse: 脉搏
            recorded_at: 记录时间
            notes: 备注

        Returns:
            健康指标记录
        """
        # 验证血压数据
        if not (70 <= systolic <= 250) or not (40 <= diastolic <= 150):
            raise ValidationError("血压数据超出有效范围")

        if pulse and not (30 <= pulse <= 200):
            raise ValidationError("脉搏数据超出有效范围")

        def _record(session: Session) -> HealthMetric:
            metadata = {"systolic": systolic, "diastolic": diastolic}
            if pulse:
                metadata["pulse"] = pulse

            metric = HealthMetric(
                user_id=user_id,
                metric_type="blood_pressure",
                metric_value=systolic,  # 使用收缩压作为主值
                unit="mmHg",
                recorded_at=recorded_at or datetime.now(),
                notes=notes,
                metadata=metadata
            )

            session.add(metric)
            session.flush()

            self.logger.info(f"记录血压: 用户{user_id}, {systolic}/{diastolic}")
            return metric

        result = self._execute_query(_record)
        self.clear_cache(f"health_metrics:user:{user_id}")
        return result

    @database_exception_handler
    def get_health_metrics(
        self,
        user_id: int,
        metric_type: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        options: Optional[QueryOptions] = None
    ) -> List[HealthMetric]:
        """
        获取健康指标记录

        Args:
            user_id: 用户ID
            metric_type: 指标类型
            start_date: 开始日期
            end_date: 结束日期
            options: 查询选项

        Returns:
            健康指标记录列表
        """
        def _get_metrics(session: Session) -> List[HealthMetric]:
            query = session.query(HealthMetric).filter(HealthMetric.user_id == user_id)

            if metric_type:
                query = query.filter(HealthMetric.metric_type == metric_type)

            if start_date:
                query = query.filter(HealthMetric.recorded_at >= start_date)

            if end_date:
                query = query.filter(HealthMetric.recorded_at <= end_date)

            # 默认按时间倒序排列
            query = query.order_by(HealthMetric.recorded_at.desc())

            if options:
                query = self._apply_query_options(query, options)

            return query.all()

        cache_key = None
        if options and options.use_cache:
            cache_key = f"health_metrics:user:{user_id}:type:{metric_type}:range:{start_date}:{end_date}"

        return self._execute_query(
            _get_metrics,
            use_cache=bool(cache_key),
            cache_key=cache_key,
            cache_ttl=1800  # 30分钟缓存
        )

    @database_exception_handler
    def get_latest_weight(self, user_id: int) -> Optional[HealthMetric]:
        """获取最新体重记录"""
        def _get_latest(session: Session) -> Optional[HealthMetric]:
            return session.query(HealthMetric).filter(
                and_(
                    HealthMetric.user_id == user_id,
                    HealthMetric.metric_type == "weight"
                )
            ).order_by(HealthMetric.recorded_at.desc()).first()

        cache_key = f"latest_weight:user:{user_id}"
        return self._execute_query(
            _get_latest,
            use_cache=True,
            cache_key=cache_key,
            cache_ttl=900  # 15分钟缓存
        )

    @database_exception_handler
    def get_weight_trend(
        self,
        user_id: int,
        days: int = 30
    ) -> Dict[str, Any]:
        """
        获取体重趋势分析

        Args:
            user_id: 用户ID
            days: 分析天数

        Returns:
            趋势分析结果
        """
        def _get_trend(session: Session) -> Dict[str, Any]:
            start_date = datetime.now() - timedelta(days=days)

            weights = session.query(HealthMetric).filter(
                and_(
                    HealthMetric.user_id == user_id,
                    HealthMetric.metric_type == "weight",
                    HealthMetric.recorded_at >= start_date
                )
            ).order_by(HealthMetric.recorded_at).all()

            if len(weights) < 2:
                return {"trend": "insufficient_data", "data_points": len(weights)}

            # 提取数值
            values = [float(w.metric_value) for w in weights]
            dates = [w.recorded_at.date() for w in weights]

            # 计算统计信息
            current_weight = values[-1]
            start_weight = values[0]
            total_change = current_weight - start_weight

            # 计算趋势
            trend = StatsUtils.calculate_trend(values, window=min(7, len(values)))
            moving_avg = StatsUtils.calculate_moving_average(values, window=7)

            # 检测异常值
            outliers = StatsUtils.detect_outliers(values)

            return {
                "period_days": days,
                "data_points": len(weights),
                "current_weight": current_weight,
                "start_weight": start_weight,
                "total_change": round(total_change, 2),
                "average_daily_change": round(total_change / days, 3),
                "trend": trend,
                "moving_average": moving_avg[-7:] if len(moving_avg) >= 7 else moving_avg,
                "outliers": outliers,
                "min_weight": min(values),
                "max_weight": max(values),
                "weight_range": max(values) - min(values),
                "dates": [d.isoformat() for d in dates[-10:]],  # 最近10个日期
                "values": values[-10:]  # 最近10个值
            }

        cache_key = f"weight_trend:user:{user_id}:days:{days}"
        return self._execute_query(
            _get_trend,
            use_cache=True,
            cache_key=cache_key,
            cache_ttl=3600  # 1小时缓存
        )

    @database_exception_handler
    def delete_health_metric(self, metric_id: int, user_id: int) -> bool:
        """
        删除健康指标记录

        Args:
            metric_id: 记录ID
            user_id: 用户ID（用于权限检查）

        Returns:
            删除是否成功
        """
        def _delete(session: Session) -> bool:
            metric = session.query(HealthMetric).filter(
                and_(
                    HealthMetric.id == metric_id,
                    HealthMetric.user_id == user_id
                )
            ).first()

            if not metric:
                return False

            session.delete(metric)
            self.logger.info(f"删除健康指标记录: {metric_id}")
            return True

        result = self._execute_query(_delete)

        if result:
            self.clear_cache(f"health_metrics:user:{user_id}")

        return result

    @database_exception_handler
    def bulk_import_metrics(
        self,
        user_id: int,
        metrics_data: List[Dict[str, Any]],
        options: Optional[ImportOptions] = None
    ) -> Dict[str, Any]:
        """
        批量导入健康指标数据

        Args:
            user_id: 用户ID
            metrics_data: 指标数据列表
            options: 导入选项

        Returns:
            导入结果
        """
        if not options:
            options = ImportOptions()

        def _bulk_import(session: Session) -> Dict[str, Any]:
            results = {
                "total": len(metrics_data),
                "imported": 0,
                "updated": 0,
                "skipped": 0,
                "errors": []
            }

            for i, data in enumerate(metrics_data):
                try:
                    if options.validate_data:
                        self._validate_metric_data(data)

                    # 检查是否已存在
                    existing = session.query(HealthMetric).filter(
                        and_(
                            HealthMetric.user_id == user_id,
                            HealthMetric.metric_type == data["metric_type"],
                            func.date(HealthMetric.recorded_at) == data["recorded_at"].date()
                        )
                    ).first()

                    if existing and not options.update_existing:
                        results["skipped"] += 1
                        continue

                    if existing:
                        # 更新现有记录
                        for key, value in data.items():
                            if hasattr(existing, key) and key != 'id':
                                setattr(existing, key, value)
                        results["updated"] += 1
                    else:
                        # 创建新记录
                        metric = HealthMetric(user_id=user_id, **data)
                        session.add(metric)
                        results["imported"] += 1

                    # 批量提交
                    if (i + 1) % options.batch_size == 0:
                        session.flush()

                except Exception as e:
                    error_msg = f"行 {i+1}: {str(e)}"
                    results["errors"].append(error_msg)

                    if not options.skip_errors:
                        raise ValidationError(f"导入失败: {error_msg}")

            return results

        result = self._execute_query(_bulk_import)

        # 清除缓存
        self.clear_cache(f"health_metrics:user:{user_id}")

        self.logger.info(f"批量导入健康指标: 用户{user_id}, {result}")
        return result

    def _validate_metric_data(self, data: Dict[str, Any]):
        """验证健康指标数据"""
        required_fields = ["metric_type", "metric_value", "unit", "recorded_at"]

        for field in required_fields:
            if field not in data:
                raise ValidationError(f"缺少必需字段: {field}")

        metric_type = data["metric_type"]
        value = data["metric_value"]

        if metric_type == "weight" and not (30.0 <= value <= 300.0):
            raise ValidationError(f"体重数据无效: {value}")
        elif metric_type == "body_fat" and not (3.0 <= value <= 50.0):
            raise ValidationError(f"体脂率数据无效: {value}")
        elif metric_type == "blood_pressure" and not (70 <= value <= 250):
            raise ValidationError(f"血压数据无效: {value}")


# ================================
# 营养数据服务
# ================================

class NutritionService(BaseDataService):
    """营养摄入数据管理服务"""

    @validation_exception_handler
    def record_nutrition(
        self,
        user_id: int,
        food_name: str,
        calories: float,
        protein_g: float,
        carbs_g: float,
        fat_g: float,
        meal_type: str = "other",
        portion_size: float = 1.0,
        recorded_at: Optional[datetime] = None,
        notes: Optional[str] = None
    ) -> NutritionEntry:
        """
        记录营养摄入

        Args:
            user_id: 用户ID
            food_name: 食物名称
            calories: 热量
            protein_g: 蛋白质(克)
            carbs_g: 碳水化合物(克)
            fat_g: 脂肪(克)
            meal_type: 餐次类型
            portion_size: 份量大小
            recorded_at: 记录时间
            notes: 备注

        Returns:
            营养记录
        """
        # 数据验证
        if calories < 0 or calories > 5000:
            raise ValidationError(f"热量数据无效: {calories}")

        if any(x < 0 or x > 500 for x in [protein_g, carbs_g, fat_g]):
            raise ValidationError("宏量营养素数据无效")

        def _record(session: Session) -> NutritionEntry:
            entry = NutritionEntry(
                user_id=user_id,
                food_name=food_name,
                calories=calories,
                protein_g=protein_g,
                carbohydrates_g=carbs_g,
                fat_g=fat_g,
                meal_type=meal_type,
                portion_size=portion_size,
                recorded_at=recorded_at or datetime.now(),
                notes=notes
            )

            session.add(entry)
            session.flush()

            self.logger.info(f"记录营养摄入: 用户{user_id}, {food_name}, {calories}kcal")
            return entry

        result = self._execute_query(_record)
        self.clear_cache(f"nutrition:user:{user_id}")
        return result

    @database_exception_handler
    def get_daily_nutrition_summary(
        self,
        user_id: int,
        target_date: Optional[date] = None
    ) -> Dict[str, Any]:
        """
        获取每日营养摄入汇总

        Args:
            user_id: 用户ID
            target_date: 目标日期，默认今天

        Returns:
            营养汇总数据
        """
        if not target_date:
            target_date = date.today()

        def _get_summary(session: Session) -> Dict[str, Any]:
            # 查询当日营养记录
            entries = session.query(NutritionEntry).filter(
                and_(
                    NutritionEntry.user_id == user_id,
                    func.date(NutritionEntry.recorded_at) == target_date
                )
            ).all()

            if not entries:
                return self._get_empty_nutrition_summary(target_date)

            # 计算总量
            total_calories = sum(entry.calories for entry in entries)
            total_protein = sum(entry.protein_g for entry in entries)
            total_carbs = sum(entry.carbohydrates_g for entry in entries)
            total_fat = sum(entry.fat_g for entry in entries)

            # 按餐次分组
            by_meal = {}
            for entry in entries:
                meal_type = entry.meal_type
                if meal_type not in by_meal:
                    by_meal[meal_type] = {
                        "entries": [],
                        "calories": 0,
                        "protein_g": 0,
                        "carbs_g": 0,
                        "fat_g": 0
                    }

                by_meal[meal_type]["entries"].append({
                    "id": entry.id,
                    "food_name": entry.food_name,
                    "calories": entry.calories,
                    "protein_g": entry.protein_g,
                    "carbs_g": entry.carbohydrates_g,
                    "fat_g": entry.fat_g,
                    "portion_size": entry.portion_size,
                    "recorded_at": entry.recorded_at.isoformat()
                })

                by_meal[meal_type]["calories"] += entry.calories
                by_meal[meal_type]["protein_g"] += entry.protein_g
                by_meal[meal_type]["carbs_g"] += entry.carbohydrates_g
                by_meal[meal_type]["fat_g"] += entry.fat_g

            # 计算营养比例
            total_macro_calories = (
                total_protein * 4 + total_carbs * 4 + total_fat * 9
            )

            if total_macro_calories > 0:
                protein_ratio = (total_protein * 4) / total_macro_calories
                carbs_ratio = (total_carbs * 4) / total_macro_calories
                fat_ratio = (total_fat * 9) / total_macro_calories
            else:
                protein_ratio = carbs_ratio = fat_ratio = 0

            return {
                "date": target_date.isoformat(),
                "total_entries": len(entries),
                "totals": {
                    "calories": round(total_calories, 1),
                    "protein_g": round(total_protein, 1),
                    "carbohydrates_g": round(total_carbs, 1),
                    "fat_g": round(total_fat, 1)
                },
                "ratios": {
                    "protein_percent": round(protein_ratio * 100, 1),
                    "carbs_percent": round(carbs_ratio * 100, 1),
                    "fat_percent": round(fat_ratio * 100, 1)
                },
                "by_meal": by_meal,
                "analysis": self._analyze_nutrition_data(total_calories, total_protein, total_carbs, total_fat)
            }

        cache_key = f"daily_nutrition:user:{user_id}:date:{target_date}"
        return self._execute_query(
            _get_summary,
            use_cache=True,
            cache_key=cache_key,
            cache_ttl=1800  # 30分钟缓存
        )

    def _get_empty_nutrition_summary(self, target_date: date) -> Dict[str, Any]:
        """获取空的营养汇总数据"""
        return {
            "date": target_date.isoformat(),
            "total_entries": 0,
            "totals": {
                "calories": 0,
                "protein_g": 0,
                "carbohydrates_g": 0,
                "fat_g": 0
            },
            "ratios": {
                "protein_percent": 0,
                "carbs_percent": 0,
                "fat_percent": 0
            },
            "by_meal": {},
            "analysis": {
                "status": "no_data",
                "recommendations": ["开始记录今日的营养摄入"]
            }
        }

    def _analyze_nutrition_data(
        self,
        calories: float,
        protein_g: float,
        carbs_g: float,
        fat_g: float
    ) -> Dict[str, Any]:
        """分析营养数据并提供建议"""
        analysis = {
            "status": "normal",
            "recommendations": [],
            "warnings": []
        }

        # 热量分析
        if calories < 1200:
            analysis["warnings"].append("热量摄入过低，可能影响基础代谢")
        elif calories > 3500:
            analysis["warnings"].append("热量摄入较高，注意控制")

        # 蛋白质分析
        protein_ratio = (protein_g * 4) / calories if calories > 0 else 0
        if protein_ratio < 0.15:
            analysis["recommendations"].append("建议增加蛋白质摄入")
        elif protein_ratio > 0.35:
            analysis["warnings"].append("蛋白质比例较高")

        # 脂肪分析
        fat_ratio = (fat_g * 9) / calories if calories > 0 else 0
        if fat_ratio < 0.2:
            analysis["recommendations"].append("适当增加健康脂肪摄入")
        elif fat_ratio > 0.35:
            analysis["warnings"].append("脂肪比例较高")

        return analysis

    @database_exception_handler
    def get_nutrition_entries(
        self,
        user_id: int,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        meal_type: Optional[str] = None,
        options: Optional[QueryOptions] = None
    ) -> List[NutritionEntry]:
        """
        获取营养记录

        Args:
            user_id: 用户ID
            start_date: 开始日期
            end_date: 结束日期
            meal_type: 餐次类型
            options: 查询选项

        Returns:
            营养记录列表
        """
        def _get_entries(session: Session) -> List[NutritionEntry]:
            query = session.query(NutritionEntry).filter(NutritionEntry.user_id == user_id)

            if start_date:
                query = query.filter(NutritionEntry.recorded_at >= start_date)

            if end_date:
                query = query.filter(NutritionEntry.recorded_at <= end_date)

            if meal_type:
                query = query.filter(NutritionEntry.meal_type == meal_type)

            query = query.order_by(NutritionEntry.recorded_at.desc())

            if options:
                query = self._apply_query_options(query, options)

            return query.all()

        return self._execute_query(_get_entries)

    @database_exception_handler
    def update_nutrition_entry(
        self,
        entry_id: int,
        user_id: int,
        updates: Dict[str, Any]
    ) -> NutritionEntry:
        """
        更新营养记录

        Args:
            entry_id: 记录ID
            user_id: 用户ID
            updates: 更新数据

        Returns:
            更新后的记录
        """
        def _update(session: Session) -> NutritionEntry:
            entry = session.query(NutritionEntry).filter(
                and_(
                    NutritionEntry.id == entry_id,
                    NutritionEntry.user_id == user_id
                )
            ).first()

            if not entry:
                raise ValidationError(f"营养记录不存在: {entry_id}")

            # 验证更新数据
            if 'calories' in updates and (updates['calories'] < 0 or updates['calories'] > 5000):
                raise ValidationError("热量数据无效")

            # 应用更新
            for field, value in updates.items():
                if hasattr(entry, field) and field != 'id':
                    setattr(entry, field, value)

            entry.updated_at = datetime.now()

            self.logger.info(f"更新营养记录: {entry_id}")
            return entry

        result = self._execute_query(_update)

        # 清除缓存
        self.clear_cache(f"nutrition:user:{user_id}")

        return result

    @database_exception_handler
    def delete_nutrition_entry(self, entry_id: int, user_id: int) -> bool:
        """
        删除营养记录

        Args:
            entry_id: 记录ID
            user_id: 用户ID

        Returns:
            删除是否成功
        """
        def _delete(session: Session) -> bool:
            entry = session.query(NutritionEntry).filter(
                and_(
                    NutritionEntry.id == entry_id,
                    NutritionEntry.user_id == user_id
                )
            ).first()

            if not entry:
                return False

            session.delete(entry)
            self.logger.info(f"删除营养记录: {entry_id}")
            return True

        result = self._execute_query(_delete)

        if result:
            self.clear_cache(f"nutrition:user:{user_id}")

        return result


# ================================
# 运动数据服务
# ================================

class ExerciseService(BaseDataService):
    """运动数据管理服务"""

    @validation_exception_handler
    def record_exercise(
        self,
        user_id: int,
        exercise_name: str,
        exercise_type: str,
        duration_minutes: int,
        intensity: str = "moderate",
        calories_burned: Optional[float] = None,
        recorded_at: Optional[datetime] = None,
        notes: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Exercise:
        """
        记录运动

        Args:
            user_id: 用户ID
            exercise_name: 运动名称
            exercise_type: 运动类型
            duration_minutes: 运动时长（分钟）
            intensity: 运动强度
            calories_burned: 消耗热量（可选，会自动计算）
            recorded_at: 记录时间
            notes: 备注
            metadata: 额外数据

        Returns:
            运动记录
        """
        # 验证数据
        if not (1 <= duration_minutes <= 600):
            raise ValidationError(f"运动时长无效: {duration_minutes}分钟")

        def _record(session: Session) -> Exercise:
            # 自动计算热量消耗（如果未提供）
            if calories_burned is None:
                # 需要用户体重信息来计算
                latest_weight = self._get_user_latest_weight(session, user_id)
                if latest_weight:
                    calories_burned = FitnessCalculator.calculate_calories_burned(
                        activity=exercise_type,
                        duration_minutes=duration_minutes,
                        weight_kg=latest_weight,
                        intensity=intensity
                    )
                else:
                    calories_burned = 0  # 无体重数据时默认为0

            exercise = Exercise(
                user_id=user_id,
                exercise_name=exercise_name,
                exercise_type=exercise_type,
                duration_minutes=duration_minutes,
                intensity=intensity,
                calories_burned=calories_burned,
                recorded_at=recorded_at or datetime.now(),
                notes=notes,
                metadata=metadata
            )

            session.add(exercise)
            session.flush()

            self.logger.info(f"记录运动: 用户{user_id}, {exercise_name}, {duration_minutes}分钟")
            return exercise

        result = self._execute_query(_record)
        self.clear_cache(f"exercises:user:{user_id}")
        return result

    def _get_user_latest_weight(self, session: Session, user_id: int) -> Optional[float]:
        """获取用户最新体重"""
        latest_weight = session.query(HealthMetric).filter(
            and_(
                HealthMetric.user_id == user_id,
                HealthMetric.metric_type == "weight"
            )
        ).order_by(HealthMetric.recorded_at.desc()).first()

        return float(latest_weight.metric_value) if latest_weight else None

    @validation_exception_handler
    def create_workout_session(
        self,
        user_id: int,
        workout_name: str,
        workout_type: str = "strength",
        exercises: Optional[List[Dict[str, Any]]] = None,
        started_at: Optional[datetime] = None,
        notes: Optional[str] = None
    ) -> WorkoutSession:
        """
        创建训练会话

        Args:
            user_id: 用户ID
            workout_name: 训练名称
            workout_type: 训练类型
            exercises: 运动列表
            started_at: 开始时间
            notes: 备注

        Returns:
            训练会话
        """
        def _create_workout(session: Session) -> WorkoutSession:
            workout = WorkoutSession(
                user_id=user_id,
                workout_name=workout_name,
                workout_type=workout_type,
                started_at=started_at or datetime.now(),
                notes=notes
            )

            session.add(workout)
            session.flush()

            # 添加运动记录
            if exercises:
                total_calories = 0
                total_duration = 0

                for ex_data in exercises:
                    exercise = Exercise(
                        user_id=user_id,
                        workout_session_id=workout.id,
                        **ex_data
                    )
                    session.add(exercise)

                    total_calories += exercise.calories_burned or 0
                    total_duration += exercise.duration_minutes

                workout.total_duration_minutes = total_duration
                workout.total_calories_burned = total_calories
                workout.completed_at = datetime.now()

            self.logger.info(f"创建训练会话: 用户{user_id}, {workout_name}")
            return workout

        result = self._execute_query(_create_workout)
        self.clear_cache(f"workouts:user:{user_id}")
        return result

    @database_exception_handler
    def get_exercises(
        self,
        user_id: int,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        exercise_type: Optional[str] = None,
        workout_session_id: Optional[int] = None,
        options: Optional[QueryOptions] = None
    ) -> List[Exercise]:
        """
        获取运动记录

        Args:
            user_id: 用户ID
            start_date: 开始日期
            end_date: 结束日期
            exercise_type: 运动类型
            workout_session_id: 训练会话ID
            options: 查询选项

        Returns:
            运动记录列表
        """
        def _get_exercises(session: Session) -> List[Exercise]:
            query = session.query(Exercise).filter(Exercise.user_id == user_id)

            if start_date:
                query = query.filter(Exercise.recorded_at >= start_date)

            if end_date:
                query = query.filter(Exercise.recorded_at <= end_date)

            if exercise_type:
                query = query.filter(Exercise.exercise_type == exercise_type)

            if workout_session_id:
                query = query.filter(Exercise.workout_session_id == workout_session_id)

            query = query.order_by(Exercise.recorded_at.desc())

            if options:
                query = self._apply_query_options(query, options)

            return query.all()

        return self._execute_query(_get_exercises)

    @database_exception_handler
    def get_workout_sessions(
        self,
        user_id: int,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        workout_type: Optional[str] = None,
        options: Optional[QueryOptions] = None
    ) -> List[WorkoutSession]:
        """获取训练会话记录"""
        def _get_workouts(session: Session) -> List[WorkoutSession]:
            query = session.query(WorkoutSession).filter(WorkoutSession.user_id == user_id)

            if start_date:
                query = query.filter(WorkoutSession.started_at >= start_date)

            if end_date:
                query = query.filter(WorkoutSession.started_at <= end_date)

            if workout_type:
                query = query.filter(WorkoutSession.workout_type == workout_type)

            query = query.order_by(WorkoutSession.started_at.desc())

            if options:
                query = self._apply_query_options(query, options)

            return query.all()

        return self._execute_query(_get_workouts)

    @database_exception_handler
    def get_exercise_statistics(
        self,
        user_id: int,
        period_days: int = 30
    ) -> Dict[str, Any]:
        """
        获取运动统计

        Args:
            user_id: 用户ID
            period_days: 统计期间

        Returns:
            统计数据
        """
        def _get_stats(session: Session) -> Dict[str, Any]:
            start_date = datetime.now() - timedelta(days=period_days)

            # 查询期间内的运动记录
            exercises = session.query(Exercise).filter(
                and_(
                    Exercise.user_id == user_id,
                    Exercise.recorded_at >= start_date
                )
            ).all()

            if not exercises:
                return self._get_empty_exercise_stats(period_days)

            # 基本统计
            total_exercises = len(exercises)
            total_duration = sum(ex.duration_minutes for ex in exercises)
            total_calories = sum(ex.calories_burned or 0 for ex in exercises)

            # 按类型分组
            by_type = {}
            for exercise in exercises:
                ex_type = exercise.exercise_type
                if ex_type not in by_type:
                    by_type[ex_type] = {
                        "count": 0,
                        "total_duration": 0,
                        "total_calories": 0,
                        "avg_duration": 0
                    }

                by_type[ex_type]["count"] += 1
                by_type[ex_type]["total_duration"] += exercise.duration_minutes
                by_type[ex_type]["total_calories"] += exercise.calories_burned or 0

            # 计算平均值
            for stats in by_type.values():
                stats["avg_duration"] = stats["total_duration"] / stats["count"]

            # 按强度分组
            by_intensity = {}
            for exercise in exercises:
                intensity = exercise.intensity
                by_intensity[intensity] = by_intensity.get(intensity, 0) + 1

            return {
                "period_days": period_days,
                "total_exercises": total_exercises,
                "total_duration_minutes": total_duration,
                "total_calories_burned": round(total_calories, 1),
                "average_duration": round(total_duration / total_exercises, 1),
                "average_calories_per_session": round(total_calories / total_exercises, 1),
                "exercises_per_week": round(total_exercises * 7 / period_days, 1),
                "by_type": by_type,
                "by_intensity": by_intensity,
                "most_common_type": max(by_type.keys(), key=lambda k: by_type[k]["count"]) if by_type else None,
                "most_common_intensity": max(by_intensity.keys(), key=lambda k: by_intensity[k]) if by_intensity else None
            }

        cache_key = f"exercise_stats:user:{user_id}:days:{period_days}"
        return self._execute_query(
            _get_stats,
            use_cache=True,
            cache_key=cache_key,
            cache_ttl=3600
        )

    def _get_empty_exercise_stats(self, period_days: int) -> Dict[str, Any]:
        """获取空的运动统计"""
        return {
            "period_days": period_days,
            "total_exercises": 0,
            "total_duration_minutes": 0,
            "total_calories_burned": 0,
            "average_duration": 0,
            "average_calories_per_session": 0,
            "exercises_per_week": 0,
            "by_type": {},
            "by_intensity": {},
            "most_common_type": None,
            "most_common_intensity": None
        }


# ================================
# 主数据服务类
# ================================

class DataService:
    """主数据服务类 - 统一的数据访问接口"""

    def __init__(self, session_factory: Optional[sessionmaker] = None):
        """
        初始化数据服务

        Args:
            session_factory: SQLAlchemy会话工厂
        """
        self.session_factory = session_factory or get_session_factory()

        # 初始化各个子服务
        self.users = UserDataService(self.session_factory)
        self.health_metrics = HealthMetricsService(self.session_factory)
        self.nutrition = NutritionService(self.session_factory)
        self.exercises = ExerciseService(self.session_factory)

        self.logger = logging.getLogger(f"{__name__}.DataService")

    @database_exception_handler
    def get_dashboard_data(
        self,
        user_id: int,
        days: int = 7
    ) -> Dict[str, Any]:
        """
        获取仪表板数据

        Args:
            user_id: 用户ID
            days: 统计天数

        Returns:
            仪表板数据
        """
        end_date = date.today()
        start_date = end_date - timedelta(days=days - 1)

        # 并发获取各类数据
        with ThreadPoolExecutor(max_workers=4) as executor:
            # 提交任务
            user_future = executor.submit(self.users.get_user, user_id)
            weight_future = executor.submit(self.health_metrics.get_weight_trend, user_id, days)
            nutrition_future = executor.submit(
                self.nutrition.get_daily_nutrition_summary, user_id, end_date
            )
            exercise_future = executor.submit(
                self.exercises.get_exercise_statistics, user_id, days
            )

            # 获取结果
            user = user_future.result()
            weight_trend = weight_future.result()
            nutrition_summary = nutrition_future.result()
            exercise_stats = exercise_future.result()

        # 组合仪表板数据
        dashboard_data = {
            "user_info": {
                "id": user.id if user else None,
                "username": user.username if user else "Unknown",
                "last_updated": datetime.now().isoformat()
            },
            "period": {
                "days": days,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat()
            },
            "weight_trend": weight_trend,
            "today_nutrition": nutrition_summary,
            "exercise_stats": exercise_stats,
            "quick_stats": {
                "current_weight": weight_trend.get("current_weight"),
                "weight_change": weight_trend.get("total_change"),
                "today_calories": nutrition_summary["totals"]["calories"],
                "recent_exercises": exercise_stats["total_exercises"]
            }
        }

        return dashboard_data

    def clear_all_caches(self):
        """清理所有缓存"""
        self.users.clear_cache()
        self.health_metrics.clear_cache()
        self.nutrition.clear_cache()
        self.exercises.clear_cache()

        self.logger.info("已清理所有数据服务缓存")

    def get_service_info(self) -> Dict[str, Any]:
        """获取服务信息"""
        return {
            "name": "DataService",
            "version": "1.0.0",
            "services": [
                "UserDataService",
                "HealthMetricsService",
                "NutritionService",
                "ExerciseService"
            ],
            "initialized_at": datetime.now().isoformat(),
            "database_url": str(self.session_factory.bind.url) if self.session_factory.bind else "Unknown"
        }


# ================================
# 导出接口
# ================================

__all__ = [
    # 主要服务类
    "DataService",
    "UserDataService",
    "HealthMetricsService",
    "NutritionService",
    "ExerciseService",

    # 配置类
    "QueryOptions",
    "AggregationOptions",
    "ExportOptions",
    "ImportOptions",
    "DataSyncOptions",

    # 基础类
    "BaseDataService",
]


if __name__ == "__main__":
    # 数据服务测试
    print("=== AI智能减脂监控系统 - 数据服务测试 ===")

    try:
        # 初始化数据服务
        data_service = DataService()
        print(f"数据服务初始化成功")

        # 显示服务信息
        info = data_service.get_service_info()
        print(f"服务信息: {info}")

        # 测试各个子服务是否可用
        print(f"用户服务: {'✓' if data_service.users else '✗'}")
        print(f"健康指标服务: {'✓' if data_service.health_metrics else '✗'}")
        print(f"营养服务: {'✓' if data_service.nutrition else '✗'}")
        print(f"运动服务: {'✓' if data_service.exercises else '✗'}")

    except Exception as e:
        print(f"数据服务测试失败: {e}")

    print("数据服务测试完成！")