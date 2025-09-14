"""
AI智能减脂监控系统 - 用户数据模型
文件位置: src/fitness_tracker/models/user.py

功能特性:
- 完整的用户数据模型定义
- 用户个人信息和身体数据管理
- 用户偏好设置和主题配置
- 安全的密码管理和会话控制
- 隐私设置和数据保护
- 用户状态管理和生命周期
- 数据验证和完整性约束
- 关联关系和外键管理
- 完整的CRUD操作方法
- 用户行为分析和统计
"""

import hashlib
import secrets
import uuid
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum, IntEnum
import json
import logging

# SQLAlchemy imports
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date, Text,
    JSON, Enum as SQLEnum, Index, CheckConstraint, UniqueConstraint,
    event, and_, or_, func, select, update, delete
)
from sqlalchemy.orm import relationship, validates, Session, sessionmaker
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

# Pydantic for data validation
from pydantic import BaseModel, validator, Field, EmailStr, constr, conint, confloat

# 导入核心模块
try:
    from ..core import (
        ValidationError, InvalidWeightError, InvalidHeightError, InvalidAgeError,
        DatabaseError, SecurityError, ConfigurationError,
        ValidationRules, BodyMetrics, FitnessCalculator, CryptoUtils,
        StringUtils, DateTimeUtils, settings
    )
    from .database import Base, get_session, DatabaseManager
except ImportError:
    # 开发时的相对导入
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    from core import (
        ValidationError, InvalidWeightError, InvalidHeightError, InvalidAgeError,
        DatabaseError, SecurityError, ConfigurationError,
        ValidationRules, BodyMetrics, FitnessCalculator, CryptoUtils,
        StringUtils, DateTimeUtils, settings
    )


# ================================
# 枚举类型定义
# ================================

class Gender(str, Enum):
    """性别枚举"""
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    PREFER_NOT_TO_SAY = "prefer_not_to_say"


class ActivityLevel(str, Enum):
    """活动水平枚举"""
    SEDENTARY = "sedentary"              # 久坐
    LIGHTLY_ACTIVE = "lightly_active"    # 轻度活跃
    MODERATELY_ACTIVE = "moderately_active"  # 中度活跃
    VERY_ACTIVE = "very_active"          # 高度活跃
    EXTREMELY_ACTIVE = "extremely_active"    # 极度活跃


class FitnessGoal(str, Enum):
    """健身目标枚举"""
    LOSE_WEIGHT = "lose_weight"          # 减重
    MAINTAIN_WEIGHT = "maintain_weight"   # 维持体重
    GAIN_WEIGHT = "gain_weight"          # 增重
    BUILD_MUSCLE = "build_muscle"        # 增肌
    IMPROVE_FITNESS = "improve_fitness"   # 提升体能
    GENERAL_HEALTH = "general_health"    # 一般健康


class UserStatus(IntEnum):
    """用户状态枚举"""
    INACTIVE = 0        # 未激活
    ACTIVE = 1          # 正常活跃
    SUSPENDED = 2       # 暂停使用
    DELETED = 3         # 已删除
    LOCKED = 4          # 账户锁定
    PENDING = 5         # 待审核


class NotificationLevel(str, Enum):
    """通知级别枚举"""
    NONE = "none"           # 不接收通知
    IMPORTANT = "important" # 仅重要通知
    NORMAL = "normal"       # 正常通知
    ALL = "all"             # 所有通知


class PrivacyLevel(str, Enum):
    """隐私级别枚举"""
    PUBLIC = "public"       # 公开
    FRIENDS = "friends"     # 仅好友
    PRIVATE = "private"     # 私有


# ================================
# Pydantic 验证模型
# ================================

class UserCreateSchema(BaseModel):
    """用户创建验证模型"""
    username: constr(min_length=3, max_length=50, regex=ValidationRules.USERNAME_PATTERN)
    email: EmailStr
    password: constr(min_length=8, max_length=128)
    first_name: constr(min_length=1, max_length=50)
    last_name: constr(min_length=1, max_length=50)

    # 基本身体数据
    gender: Gender
    birth_date: date
    height_cm: confloat(ge=ValidationRules.HEIGHT_MIN_CM, le=ValidationRules.HEIGHT_MAX_CM)
    weight_kg: confloat(ge=ValidationRules.WEIGHT_MIN_KG, le=ValidationRules.WEIGHT_MAX_KG)

    # 健身目标
    fitness_goal: FitnessGoal
    target_weight_kg: Optional[confloat(ge=ValidationRules.WEIGHT_MIN_KG, le=ValidationRules.WEIGHT_MAX_KG)] = None
    activity_level: ActivityLevel = ActivityLevel.MODERATELY_ACTIVE

    # 可选字段
    phone: Optional[str] = None
    timezone: str = "Asia/Shanghai"

    @validator('birth_date')
    def validate_birth_date(cls, v):
        """验证出生日期"""
        today = date.today()
        age = DateTimeUtils.calculate_age(v, today)

        if age < ValidationRules.AGE_MIN:
            raise ValueError(f"年龄不能小于{ValidationRules.AGE_MIN}岁")
        if age > ValidationRules.AGE_MAX:
            raise ValueError(f"年龄不能大于{ValidationRules.AGE_MAX}岁")

        return v

    @validator('phone')
    def validate_phone(cls, v):
        """验证手机号"""
        if v and not StringUtils.is_valid_phone(v):
            raise ValueError("手机号格式无效")
        return v

    @validator('target_weight_kg')
    def validate_target_weight(cls, v, values):
        """验证目标体重"""
        if v is not None and 'height_cm' in values:
            height_cm = values['height_cm']
            min_weight, max_weight = FitnessCalculator.calculate_ideal_weight_range(height_cm, "male")

            # 允许目标体重在理想范围的80%-120%之间
            min_target = min_weight * 0.8
            max_target = max_weight * 1.2

            if not (min_target <= v <= max_target):
                raise ValueError(f"目标体重应在{min_target:.1f}-{max_target:.1f}kg范围内")

        return v


class UserUpdateSchema(BaseModel):
    """用户更新验证模型"""
    first_name: Optional[constr(min_length=1, max_length=50)] = None
    last_name: Optional[constr(min_length=1, max_length=50)] = None
    phone: Optional[str] = None
    height_cm: Optional[confloat(ge=ValidationRules.HEIGHT_MIN_CM, le=ValidationRules.HEIGHT_MAX_CM)] = None
    weight_kg: Optional[confloat(ge=ValidationRules.WEIGHT_MIN_KG, le=ValidationRules.WEIGHT_MAX_KG)] = None
    fitness_goal: Optional[FitnessGoal] = None
    target_weight_kg: Optional[confloat(ge=ValidationRules.WEIGHT_MIN_KG, le=ValidationRules.WEIGHT_MAX_KG)] = None
    activity_level: Optional[ActivityLevel] = None
    timezone: Optional[str] = None


class UserPreferencesSchema(BaseModel):
    """用户偏好设置验证模型"""
    theme_mode: str = "light"
    language: str = "zh_CN"
    weight_unit: str = "kg"
    height_unit: str = "cm"
    temperature_unit: str = "celsius"
    notification_level: NotificationLevel = NotificationLevel.NORMAL
    privacy_level: PrivacyLevel = PrivacyLevel.PRIVATE
    auto_sync: bool = True
    data_retention_days: conint(ge=30, le=3650) = 365  # 1-10年

    # 通知偏好
    email_notifications: bool = True
    push_notifications: bool = True
    weekly_summary: bool = True
    achievement_alerts: bool = True

    # 数据分析偏好
    show_trends: bool = True
    show_predictions: bool = True
    show_recommendations: bool = True


# ================================
# 用户数据模型
# ================================

class User(Base):
    """
    用户数据模型

    包含用户的基本信息、身体数据、偏好设置、安全信息等
    """
    __tablename__ = 'users'

    # ================================
    # 主键和基本信息
    # ================================

    id = Column(Integer, primary_key=True, autoincrement=True, comment="用户ID")
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), comment="用户UUID")

    # 账户信息
    username = Column(String(50), unique=True, nullable=False, comment="用户名")
    email = Column(String(255), unique=True, nullable=False, comment="邮箱地址")
    password_hash = Column(String(128), nullable=False, comment="密码哈希")
    salt = Column(String(64), nullable=False, comment="密码盐值")

    # 个人信息
    first_name = Column(String(50), nullable=False, comment="名字")
    last_name = Column(String(50), nullable=False, comment="姓氏")
    phone = Column(String(20), nullable=True, comment="手机号")

    # ================================
    # 身体基础数据
    # ================================

    gender = Column(SQLEnum(Gender), nullable=False, comment="性别")
    birth_date = Column(Date, nullable=False, comment="出生日期")
    height_cm = Column(Float, nullable=False, comment="身高(厘米)")

    # 健身相关
    fitness_goal = Column(SQLEnum(FitnessGoal), nullable=False, default=FitnessGoal.GENERAL_HEALTH, comment="健身目标")
    target_weight_kg = Column(Float, nullable=True, comment="目标体重(公斤)")
    activity_level = Column(SQLEnum(ActivityLevel), nullable=False, default=ActivityLevel.MODERATELY_ACTIVE, comment="活动水平")

    # ================================
    # 账户状态和安全
    # ================================

    status = Column(SQLEnum(UserStatus), nullable=False, default=UserStatus.ACTIVE, comment="账户状态")
    is_verified = Column(Boolean, nullable=False, default=False, comment="是否已验证邮箱")
    is_premium = Column(Boolean, nullable=False, default=False, comment="是否为高级用户")

    # 安全相关
    failed_login_attempts = Column(Integer, nullable=False, default=0, comment="失败登录次数")
    locked_until = Column(DateTime, nullable=True, comment="锁定到期时间")
    last_login_at = Column(DateTime, nullable=True, comment="最后登录时间")
    last_active_at = Column(DateTime, nullable=True, comment="最后活跃时间")

    # 会话管理
    current_session_token = Column(String(128), nullable=True, comment="当前会话令牌")
    session_expires_at = Column(DateTime, nullable=True, comment="会话过期时间")

    # ================================
    # 偏好设置
    # ================================

    preferences = Column(SQLiteJSON, nullable=True, comment="用户偏好设置JSON")
    timezone = Column(String(50), nullable=False, default="Asia/Shanghai", comment="时区")

    # ================================
    # 隐私和通知设置
    # ================================

    privacy_level = Column(SQLEnum(PrivacyLevel), nullable=False, default=PrivacyLevel.PRIVATE, comment="隐私级别")
    notification_level = Column(SQLEnum(NotificationLevel), nullable=False, default=NotificationLevel.NORMAL, comment="通知级别")

    # 通知偏好
    email_notifications = Column(Boolean, nullable=False, default=True, comment="邮件通知")
    push_notifications = Column(Boolean, nullable=False, default=True, comment="推送通知")

    # ================================
    # 数据分析偏好
    # ================================

    data_sharing_consent = Column(Boolean, nullable=False, default=False, comment="数据分享同意")
    analytics_enabled = Column(Boolean, nullable=False, default=True, comment="启用分析")
    personalized_insights = Column(Boolean, nullable=False, default=True, comment="个性化洞察")

    # ================================
    # 系统字段
    # ================================

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")
    deleted_at = Column(DateTime, nullable=True, comment="删除时间（软删除）")

    # 创建者和更新者（用于审计）
    created_by = Column(Integer, nullable=True, comment="创建者ID")
    updated_by = Column(Integer, nullable=True, comment="更新者ID")

    # 版本控制
    version = Column(Integer, nullable=False, default=1, comment="数据版本")

    # ================================
    # 数据库约束
    # ================================

    __table_args__ = (
        CheckConstraint('height_cm >= 100 AND height_cm <= 250', name='ck_height_range'),
        CheckConstraint('target_weight_kg IS NULL OR (target_weight_kg >= 30 AND target_weight_kg <= 300)', name='ck_target_weight_range'),
        CheckConstraint('failed_login_attempts >= 0', name='ck_positive_failed_attempts'),
        CheckConstraint('version >= 1', name='ck_positive_version'),

        Index('ix_users_email', 'email'),
        Index('ix_users_username', 'username'),
        Index('ix_users_uuid', 'uuid'),
        Index('ix_users_status', 'status'),
        Index('ix_users_created_at', 'created_at'),
        Index('ix_users_birth_date', 'birth_date'),

        UniqueConstraint('email', name='uq_users_email'),
        UniqueConstraint('username', name='uq_users_username'),
        UniqueConstraint('uuid', name='uq_users_uuid'),

        {'comment': '用户基础信息表'}
    )

    # ================================
    # 关联关系
    # ================================

    # 这些关系将在其他模型文件中定义
    # health_metrics = relationship("HealthMetric", back_populates="user", lazy="dynamic")
    # nutrition_records = relationship("NutritionRecord", back_populates="user", lazy="dynamic")
    # exercise_records = relationship("ExerciseRecord", back_populates="user", lazy="dynamic")
    # ai_predictions = relationship("AIPrediction", back_populates="user", lazy="dynamic")

    # ================================
    # 混合属性和计算字段
    # ================================

    @hybrid_property
    def full_name(self) -> str:
        """用户全名"""
        return f"{self.first_name} {self.last_name}".strip()

    @hybrid_property
    def age(self) -> int:
        """用户年龄"""
        return DateTimeUtils.calculate_age(self.birth_date)

    @hybrid_property
    def bmi(self) -> Optional[float]:
        """BMI值"""
        if self.height_cm and hasattr(self, '_current_weight_kg') and self._current_weight_kg:
            return FitnessCalculator.calculate_bmi(self._current_weight_kg, self.height_cm)
        return None

    @hybrid_property
    def is_active(self) -> bool:
        """是否为活跃用户"""
        return self.status == UserStatus.ACTIVE and not self.is_locked

    @hybrid_property
    def is_locked(self) -> bool:
        """账户是否被锁定"""
        if self.locked_until:
            return datetime.utcnow() < self.locked_until
        return self.status == UserStatus.LOCKED

    @hybrid_property
    def is_session_valid(self) -> bool:
        """当前会话是否有效"""
        if not self.current_session_token or not self.session_expires_at:
            return False
        return datetime.utcnow() < self.session_expires_at

    @hybrid_property
    def days_since_registration(self) -> int:
        """注册天数"""
        return (datetime.utcnow() - self.created_at).days

    @hybrid_property
    def ideal_weight_range(self) -> Tuple[float, float]:
        """理想体重范围"""
        return FitnessCalculator.calculate_ideal_weight_range(self.height_cm, self.gender.value)

    # ================================
    # 数据验证
    # ================================

    @validates('email')
    def validate_email(self, key, email):
        """验证邮箱格式"""
        if not StringUtils.is_valid_email(email):
            raise ValidationError("邮箱格式无效")
        return email.lower()

    @validates('phone')
    def validate_phone(self, key, phone):
        """验证手机号格式"""
        if phone and not StringUtils.is_valid_phone(phone):
            raise ValidationError("手机号格式无效")
        return phone

    @validates('height_cm')
    def validate_height(self, key, height):
        """验证身高"""
        if not (ValidationRules.HEIGHT_MIN_CM <= height <= ValidationRules.HEIGHT_MAX_CM):
            raise InvalidHeightError(height)
        return height

    @validates('target_weight_kg')
    def validate_target_weight(self, key, weight):
        """验证目标体重"""
        if weight is not None:
            if not (ValidationRules.WEIGHT_MIN_KG <= weight <= ValidationRules.WEIGHT_MAX_KG):
                raise InvalidWeightError(weight)
        return weight

    @validates('birth_date')
    def validate_birth_date(self, key, birth_date):
        """验证出生日期"""
        age = DateTimeUtils.calculate_age(birth_date)
        if age < ValidationRules.AGE_MIN or age > ValidationRules.AGE_MAX:
            raise InvalidAgeError(age)
        return birth_date

    # ================================
    # 密码和安全方法
    # ================================

    def set_password(self, password: str) -> None:
        """
        设置密码

        Args:
            password: 明文密码
        """
        # 生成随机盐值
        self.salt = secrets.token_hex(32)

        # 生成密码哈希
        self.password_hash = self._hash_password(password, self.salt)

        # 重置失败登录次数
        self.failed_login_attempts = 0
        self.locked_until = None

    def verify_password(self, password: str) -> bool:
        """
        验证密码

        Args:
            password: 明文密码

        Returns:
            密码是否正确
        """
        if self.is_locked:
            return False

        expected_hash = self._hash_password(password, self.salt)
        is_valid = secrets.compare_digest(self.password_hash, expected_hash)

        if not is_valid:
            self.failed_login_attempts += 1

            # 达到最大失败次数时锁定账户
            max_attempts = getattr(settings.security, 'max_login_attempts', 5)
            if self.failed_login_attempts >= max_attempts:
                lockout_duration = getattr(settings.security, 'lockout_duration_minutes', 30)
                self.locked_until = datetime.utcnow() + timedelta(minutes=lockout_duration)
        else:
            # 密码正确，重置失败次数
            self.failed_login_attempts = 0
            self.locked_until = None
            self.last_login_at = datetime.utcnow()

        return is_valid

    def _hash_password(self, password: str, salt: str) -> str:
        """
        生成密码哈希

        Args:
            password: 明文密码
            salt: 盐值

        Returns:
            密码哈希
        """
        return hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100000  # 迭代次数
        ).hex()

    def generate_session_token(self, expires_in_hours: int = 24) -> str:
        """
        生成会话令牌

        Args:
            expires_in_hours: 过期时间（小时）

        Returns:
            会话令牌
        """
        self.current_session_token = secrets.token_urlsafe(64)
        self.session_expires_at = datetime.utcnow() + timedelta(hours=expires_in_hours)
        return self.current_session_token

    def invalidate_session(self) -> None:
        """使当前会话无效"""
        self.current_session_token = None
        self.session_expires_at = None

    # ================================
    # 偏好设置方法
    # ================================

    def get_preferences(self) -> Dict[str, Any]:
        """获取用户偏好设置"""
        if self.preferences is None:
            return self._get_default_preferences()

        # 合并默认设置和用户设置
        default_prefs = self._get_default_preferences()
        user_prefs = self.preferences
        default_prefs.update(user_prefs)

        return default_prefs

    def set_preference(self, key: str, value: Any) -> None:
        """设置单个偏好项"""
        if self.preferences is None:
            self.preferences = {}

        self.preferences = {**self.preferences, key: value}

    def update_preferences(self, preferences: Dict[str, Any]) -> None:
        """批量更新偏好设置"""
        if self.preferences is None:
            self.preferences = {}

        self.preferences = {**self.preferences, **preferences}

    def _get_default_preferences(self) -> Dict[str, Any]:
        """获取默认偏好设置"""
        return {
            'theme_mode': 'light',
            'language': 'zh_CN',
            'weight_unit': 'kg',
            'height_unit': 'cm',
            'temperature_unit': 'celsius',
            'notification_level': NotificationLevel.NORMAL.value,
            'privacy_level': PrivacyLevel.PRIVATE.value,
            'auto_sync': True,
            'data_retention_days': 365,
            'email_notifications': True,
            'push_notifications': True,
            'weekly_summary': True,
            'achievement_alerts': True,
            'show_trends': True,
            'show_predictions': True,
            'show_recommendations': True,
        }

    # ================================
    # 用户状态管理
    # ================================

    def activate(self) -> None:
        """激活用户"""
        self.status = UserStatus.ACTIVE
        self.is_verified = True
        self.updated_at = datetime.utcnow()

    def suspend(self, reason: Optional[str] = None) -> None:
        """暂停用户"""
        self.status = UserStatus.SUSPENDED
        self.invalidate_session()
        self.updated_at = datetime.utcnow()

    def soft_delete(self) -> None:
        """软删除用户"""
        self.status = UserStatus.DELETED
        self.deleted_at = datetime.utcnow()
        self.invalidate_session()

        # 匿名化敏感信息
        self.email = f"deleted_user_{self.id}@deleted.local"
        self.phone = None
        self.password_hash = "DELETED"
        self.salt = "DELETED"

        self.updated_at = datetime.utcnow()

    def update_activity(self) -> None:
        """更新最后活跃时间"""
        self.last_active_at = datetime.utcnow()

    # ================================
    # 数据分析和统计
    # ================================

    def get_activity_summary(self) -> Dict[str, Any]:
        """获取用户活动摘要"""
        now = datetime.utcnow()

        return {
            'user_id': self.id,
            'username': self.username,
            'registration_date': self.created_at.date(),
            'days_since_registration': self.days_since_registration,
            'last_login': self.last_login_at,
            'last_active': self.last_active_at,
            'is_active': self.is_active,
            'is_premium': self.is_premium,
            'status': self.status.name,
            'failed_login_attempts': self.failed_login_attempts,
            'is_locked': self.is_locked,
        }

    def get_profile_summary(self) -> Dict[str, Any]:
        """获取用户档案摘要"""
        ideal_min, ideal_max = self.ideal_weight_range

        return {
            'basic_info': {
                'full_name': self.full_name,
                'age': self.age,
                'gender': self.gender.value,
                'height_cm': self.height_cm,
            },
            'fitness_info': {
                'fitness_goal': self.fitness_goal.value,
                'target_weight_kg': self.target_weight_kg,
                'activity_level': self.activity_level.value,
                'ideal_weight_range': [ideal_min, ideal_max],
            },
            'settings': {
                'timezone': self.timezone,
                'privacy_level': self.privacy_level.value,
                'notification_level': self.notification_level.value,
            }
        }

    # ================================
    # 字符串表示
    # ================================

    def __repr__(self) -> str:
        return f"<User(id={self.id}, username='{self.username}', email='{self.email}', status={self.status.name})>"

    def __str__(self) -> str:
        return f"{self.full_name} ({self.username})"


# ================================
# 用户管理器类
# ================================

class UserManager:
    """用户管理器 - 提供用户的CRUD操作和业务逻辑"""

    def __init__(self, session: Optional[Session] = None):
        self.session = session or get_session()
        self.logger = logging.getLogger(f"{__name__}.UserManager")

    # ================================
    # 用户创建
    # ================================

    def create_user(self, user_data: UserCreateSchema) -> User:
        """
        创建新用户

        Args:
            user_data: 用户创建数据

        Returns:
            创建的用户对象

        Raises:
            ValidationError: 数据验证失败
            DatabaseError: 数据库操作失败
        """
        try:
            # 检查用户名和邮箱是否已存在
            if self.get_user_by_username(user_data.username):
                raise ValidationError(f"用户名 '{user_data.username}' 已存在")

            if self.get_user_by_email(user_data.email):
                raise ValidationError(f"邮箱 '{user_data.email}' 已存在")

            # 创建用户对象
            user = User(
                username=user_data.username,
                email=user_data.email,
                first_name=user_data.first_name,
                last_name=user_data.last_name,
                phone=user_data.phone,
                gender=user_data.gender,
                birth_date=user_data.birth_date,
                height_cm=user_data.height_cm,
                fitness_goal=user_data.fitness_goal,
                target_weight_kg=user_data.target_weight_kg,
                activity_level=user_data.activity_level,
                timezone=user_data.timezone,
            )

            # 设置密码
            user.set_password(user_data.password)

            # 设置初始状态
            user.status = UserStatus.ACTIVE
            user.is_verified = True  # 简化版本，直接激活

            # 保存到数据库
            self.session.add(user)
            self.session.commit()

            self.logger.info(f"创建用户成功: {user.username} (ID: {user.id})")
            return user

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"创建用户失败: {e}")
            raise

    # ================================
    # 用户查询
    # ================================

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        """根据ID获取用户"""
        return self.session.query(User).filter(
            User.id == user_id,
            User.status != UserStatus.DELETED
        ).first()

    def get_user_by_uuid(self, uuid: str) -> Optional[User]:
        """根据UUID获取用户"""
        return self.session.query(User).filter(
            User.uuid == uuid,
            User.status != UserStatus.DELETED
        ).first()

    def get_user_by_username(self, username: str) -> Optional[User]:
        """根据用户名获取用户"""
        return self.session.query(User).filter(
            User.username == username,
            User.status != UserStatus.DELETED
        ).first()

    def get_user_by_email(self, email: str) -> Optional[User]:
        """根据邮箱获取用户"""
        return self.session.query(User).filter(
            User.email == email.lower(),
            User.status != UserStatus.DELETED
        ).first()

    def get_user_by_session_token(self, token: str) -> Optional[User]:
        """根据会话令牌获取用户"""
        return self.session.query(User).filter(
            User.current_session_token == token,
            User.session_expires_at > datetime.utcnow(),
            User.status == UserStatus.ACTIVE
        ).first()

    # ================================
    # 用户更新
    # ================================

    def update_user(self, user_id: int, update_data: UserUpdateSchema) -> Optional[User]:
        """
        更新用户信息

        Args:
            user_id: 用户ID
            update_data: 更新数据

        Returns:
            更新后的用户对象
        """
        try:
            user = self.get_user_by_id(user_id)
            if not user:
                return None

            # 更新字段
            update_dict = update_data.dict(exclude_unset=True)
            for field, value in update_dict.items():
                setattr(user, field, value)

            user.updated_at = datetime.utcnow()
            user.version += 1

            self.session.commit()

            self.logger.info(f"更新用户信息: {user.username} (ID: {user.id})")
            return user

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"更新用户失败: {e}")
            raise

    def update_user_preferences(self, user_id: int, preferences: UserPreferencesSchema) -> Optional[User]:
        """更新用户偏好设置"""
        try:
            user = self.get_user_by_id(user_id)
            if not user:
                return None

            user.update_preferences(preferences.dict())
            user.updated_at = datetime.utcnow()

            self.session.commit()

            self.logger.info(f"更新用户偏好: {user.username}")
            return user

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"更新用户偏好失败: {e}")
            raise

    def change_password(self, user_id: int, old_password: str, new_password: str) -> bool:
        """更改用户密码"""
        try:
            user = self.get_user_by_id(user_id)
            if not user:
                return False

            # 验证旧密码
            if not user.verify_password(old_password):
                raise ValidationError("原密码不正确")

            # 设置新密码
            user.set_password(new_password)
            user.updated_at = datetime.utcnow()

            self.session.commit()

            self.logger.info(f"用户密码修改成功: {user.username}")
            return True

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"修改密码失败: {e}")
            raise

    # ================================
    # 用户认证
    # ================================

    def authenticate_user(self, username: str, password: str) -> Optional[User]:
        """
        用户认证

        Args:
            username: 用户名或邮箱
            password: 密码

        Returns:
            认证成功的用户对象，失败返回None
        """
        try:
            # 支持用户名或邮箱登录
            user = self.get_user_by_username(username)
            if not user:
                user = self.get_user_by_email(username)

            if not user:
                return None

            # 检查用户状态
            if user.status != UserStatus.ACTIVE:
                self.logger.warning(f"用户状态异常: {username} (状态: {user.status.name})")
                return None

            # 验证密码
            if user.verify_password(password):
                user.update_activity()
                self.session.commit()

                self.logger.info(f"用户认证成功: {user.username}")
                return user
            else:
                # 更新失败次数已在verify_password中处理
                self.session.commit()
                self.logger.warning(f"用户密码验证失败: {username}")
                return None

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"用户认证异常: {e}")
            return None

    def create_session(self, user: User, expires_in_hours: int = 24) -> str:
        """创建用户会话"""
        try:
            token = user.generate_session_token(expires_in_hours)
            self.session.commit()

            self.logger.info(f"创建用户会话: {user.username}")
            return token

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"创建会话失败: {e}")
            raise

    def invalidate_session(self, user: User) -> None:
        """使用户会话失效"""
        try:
            user.invalidate_session()
            self.session.commit()

            self.logger.info(f"会话失效: {user.username}")

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"会话失效失败: {e}")
            raise

    # ================================
    # 用户查询和统计
    # ================================

    def get_users(
        self,
        offset: int = 0,
        limit: int = 50,
        status: Optional[UserStatus] = None,
        search: Optional[str] = None,
        order_by: str = "created_at",
        desc: bool = True
    ) -> Tuple[List[User], int]:
        """
        获取用户列表

        Args:
            offset: 偏移量
            limit: 限制数量
            status: 用户状态过滤
            search: 搜索关键词
            order_by: 排序字段
            desc: 是否降序

        Returns:
            (用户列表, 总数)
        """
        query = self.session.query(User).filter(User.status != UserStatus.DELETED)

        # 状态过滤
        if status:
            query = query.filter(User.status == status)

        # 搜索过滤
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                or_(
                    User.username.like(search_pattern),
                    User.first_name.like(search_pattern),
                    User.last_name.like(search_pattern),
                    User.email.like(search_pattern)
                )
            )

        # 总数查询
        total_count = query.count()

        # 排序
        if hasattr(User, order_by):
            order_column = getattr(User, order_by)
            if desc:
                order_column = order_column.desc()
            query = query.order_by(order_column)

        # 分页
        users = query.offset(offset).limit(limit).all()

        return users, total_count

    def get_user_statistics(self) -> Dict[str, Any]:
        """获取用户统计信息"""
        total_users = self.session.query(User).filter(User.status != UserStatus.DELETED).count()
        active_users = self.session.query(User).filter(User.status == UserStatus.ACTIVE).count()
        premium_users = self.session.query(User).filter(
            User.is_premium == True,
            User.status != UserStatus.DELETED
        ).count()

        # 最近7天注册的用户
        week_ago = datetime.utcnow() - timedelta(days=7)
        new_users_this_week = self.session.query(User).filter(
            User.created_at >= week_ago,
            User.status != UserStatus.DELETED
        ).count()

        # 最近7天活跃的用户
        active_this_week = self.session.query(User).filter(
            User.last_active_at >= week_ago,
            User.status == UserStatus.ACTIVE
        ).count()

        return {
            'total_users': total_users,
            'active_users': active_users,
            'premium_users': premium_users,
            'new_users_this_week': new_users_this_week,
            'active_users_this_week': active_this_week,
            'premium_rate': round(premium_users / total_users * 100, 2) if total_users > 0 else 0,
            'activity_rate': round(active_this_week / active_users * 100, 2) if active_users > 0 else 0,
        }

    # ================================
    # 用户状态管理
    # ================================

    def activate_user(self, user_id: int) -> Optional[User]:
        """激活用户"""
        user = self.get_user_by_id(user_id)
        if user:
            user.activate()
            self.session.commit()
            self.logger.info(f"激活用户: {user.username}")
        return user

    def suspend_user(self, user_id: int, reason: Optional[str] = None) -> Optional[User]:
        """暂停用户"""
        user = self.get_user_by_id(user_id)
        if user:
            user.suspend(reason)
            self.session.commit()
            self.logger.info(f"暂停用户: {user.username}, 原因: {reason}")
        return user

    def delete_user(self, user_id: int) -> bool:
        """删除用户（软删除）"""
        user = self.get_user_by_id(user_id)
        if user:
            user.soft_delete()
            self.session.commit()
            self.logger.info(f"删除用户: {user.username}")
            return True
        return False


# ================================
# SQLAlchemy 事件监听器
# ================================

@event.listens_for(User, 'before_insert')
def before_user_insert(mapper, connection, target):
    """用户插入前的处理"""
    target.created_at = datetime.utcnow()
    target.updated_at = datetime.utcnow()


@event.listens_for(User, 'before_update')
def before_user_update(mapper, connection, target):
    """用户更新前的处理"""
    target.updated_at = datetime.utcnow()
    target.version += 1


# ================================
# 导出
# ================================

__all__ = [
    # 枚举类
    'Gender',
    'ActivityLevel',
    'FitnessGoal',
    'UserStatus',
    'NotificationLevel',
    'PrivacyLevel',

    # Pydantic模型
    'UserCreateSchema',
    'UserUpdateSchema',
    'UserPreferencesSchema',

    # SQLAlchemy模型
    'User',

    # 管理器类
    'UserManager',
]


if __name__ == "__main__":
    # 用户模型测试
    print("=== AI智能减脂监控系统 - 用户模型测试 ===")

    from datetime import date

    # 测试用户创建数据
    test_user_data = UserCreateSchema(
        username="testuser",
        email="test@example.com",
        password="testpassword123",
        first_name="测试",
        last_name="用户",
        gender=Gender.MALE,
        birth_date=date(1995, 5, 15),
        height_cm=175.0,
        weight_kg=70.0,
        fitness_goal=FitnessGoal.LOSE_WEIGHT,
        target_weight_kg=65.0,
        activity_level=ActivityLevel.MODERATELY_ACTIVE,
    )

    print(f"测试用户数据: {test_user_data.username}")
    print(f"年龄: {DateTimeUtils.calculate_age(test_user_data.birth_date)}")
    print(f"BMI: {FitnessCalculator.calculate_bmi(test_user_data.weight_kg, test_user_data.height_cm)}")
    print(f"理想体重范围: {FitnessCalculator.calculate_ideal_weight_range(test_user_data.height_cm, test_user_data.gender.value)}")

    print("\n用户模型测试完成！")