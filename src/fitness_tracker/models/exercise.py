"""
AI智能减脂监控系统 - 运动数据模型系统
文件位置: src/fitness_tracker/models/exercise.py

功能特性:
- 完整的运动类型和强度分类系统
- 力量训练专项数据模型（组数、次数、重量、RPE）
- 有氧运动详细记录（心率区间、配速、距离）
- 智能训练计划生成和管理
- 运动进度追踪和成就系统
- 卡路里消耗精确计算
- 肌群分析和恢复时间预测
- 训练负荷监控和强度调节
- 运动数据可视化支持
- 与健康指标深度关联分析
- 个性化运动推荐算法
- 专业健身教练级别的数据管理
"""

import json
import uuid
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Union, Any, Tuple
from enum import Enum, IntEnum
from dataclasses import dataclass, field, asdict
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Date, Boolean, Text,
    ForeignKey, Index, CheckConstraint, UniqueConstraint, JSON,
    Enum as SQLEnum, DECIMAL, Time
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, validates, Session
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.sql import func

try:
    from ..core import (
        FitnessTrackerException, ValidationError, DatabaseError,
        ExerciseType, ExerciseIntensity, MuscleGroup, EXERCISE_METS,
        FitnessCalculator, DataFormatter, DateTimeUtils,
        validation_exception_handler, database_exception_handler
    )
except ImportError:
    # 开发时的相对导入
    import sys
    sys.path.append("..")
    from core import (
        FitnessTrackerException, ValidationError, DatabaseError,
        ExerciseType, ExerciseIntensity, MuscleGroup, EXERCISE_METS,
        FitnessCalculator, DataFormatter, DateTimeUtils,
        validation_exception_handler, database_exception_handler
    )

from .database import Base, get_db_session


# ================================
# 运动相关枚举和常量
# ================================

class WorkoutType(Enum):
    """训练类型"""
    STRENGTH = "strength"           # 力量训练
    CARDIO = "cardio"              # 有氧训练
    HIIT = "hiit"                  # 高强度间歇训练
    FLEXIBILITY = "flexibility"     # 柔韧性训练
    BALANCE = "balance"            # 平衡训练
    SPORTS = "sports"              # 运动项目
    RECOVERY = "recovery"          # 恢复性训练
    FUNCTIONAL = "functional"      # 功能性训练
    PLYOMETRIC = "plyometric"      # 增强式训练


class TrainingPhase(Enum):
    """训练阶段"""
    PREPARATION = "preparation"     # 准备期
    BASE_BUILDING = "base_building" # 基础建设期
    BUILD = "build"                # 强化期
    PEAK = "peak"                  # 高峰期
    RECOVERY = "recovery"          # 恢复期
    TRANSITION = "transition"       # 过渡期


class SetType(Enum):
    """训练组类型"""
    WARM_UP = "warm_up"            # 热身组
    WORKING = "working"            # 工作组
    DROP = "drop"                  # 递减组
    REST_PAUSE = "rest_pause"      # 休息暂停
    CLUSTER = "cluster"            # 簇式训练
    AMRAP = "amrap"               # 在规定时间内尽可能多的重复
    EMOM = "emom"                 # 每分钟开始时
    SUPER_SET = "super_set"       # 超级组
    GIANT_SET = "giant_set"       # 巨型组
    CIRCUIT = "circuit"           # 循环训练


class RPE(IntEnum):
    """自感用力程度 (Rate of Perceived Exertion)"""
    VERY_EASY = 1      # 非常轻松
    EASY = 2           # 轻松
    MODERATE = 3       # 中等
    SOMEWHAT_HARD = 4  # 有些费力
    HARD = 5           # 费力
    VERY_HARD = 6      # 很费力
    EXTREMELY_HARD = 7 # 极其费力
    MAXIMAL = 8        # 最大努力
    BEYOND_MAXIMAL = 9 # 超最大努力
    ABSOLUTE_MAX = 10  # 绝对最大


class RecoveryStatus(Enum):
    """恢复状态"""
    FULLY_RECOVERED = "fully_recovered"     # 完全恢复
    MOSTLY_RECOVERED = "mostly_recovered"   # 大部分恢复
    PARTIALLY_RECOVERED = "partially_recovered" # 部分恢复
    FATIGUED = "fatigued"                   # 疲劳
    VERY_FATIGUED = "very_fatigued"        # 非常疲劳


class ExerciseComplexity(Enum):
    """动作复杂程度"""
    BASIC = "basic"           # 基础动作
    INTERMEDIATE = "intermediate" # 中级动作
    ADVANCED = "advanced"     # 高级动作
    EXPERT = "expert"         # 专家级动作


# ================================
# 数据类定义
# ================================

@dataclass
class HeartRateZone:
    """心率区间数据类"""
    zone_1: int = 0  # 恢复区 (50-60% HRmax)
    zone_2: int = 0  # 有氧基础 (60-70% HRmax)
    zone_3: int = 0  # 有氧区 (70-80% HRmax)
    zone_4: int = 0  # 无氧阈值 (80-90% HRmax)
    zone_5: int = 0  # 无氧区 (90-100% HRmax)

    def total_time(self) -> int:
        """总训练时间（分钟）"""
        return sum([self.zone_1, self.zone_2, self.zone_3, self.zone_4, self.zone_5])

    def aerobic_time(self) -> int:
        """有氧训练时间（区间1-3）"""
        return self.zone_1 + self.zone_2 + self.zone_3

    def anaerobic_time(self) -> int:
        """无氧训练时间（区间4-5）"""
        return self.zone_4 + self.zone_5


@dataclass
class StrengthMetrics:
    """力量训练指标"""
    one_rep_max: Optional[float] = None      # 1RM
    volume_load: Optional[float] = None      # 训练容量负荷
    intensity: Optional[float] = None        # 训练强度 (%1RM)
    density: Optional[float] = None          # 训练密度 (volume/time)
    frequency: Optional[int] = None          # 训练频率 (per week)

    def calculate_relative_intensity(self, weight: float) -> float:
        """计算相对强度"""
        if self.one_rep_max and self.one_rep_max > 0:
            return round((weight / self.one_rep_max) * 100, 1)
        return 0.0


@dataclass
class CardioMetrics:
    """有氧运动指标"""
    avg_heart_rate: Optional[int] = None     # 平均心率
    max_heart_rate: Optional[int] = None     # 最大心率
    avg_pace: Optional[float] = None         # 平均配速 (min/km)
    max_pace: Optional[float] = None         # 最快配速
    distance: Optional[float] = None         # 距离 (km)
    elevation_gain: Optional[float] = None   # 爬升高度 (m)
    avg_power: Optional[int] = None          # 平均功率 (W)
    max_power: Optional[int] = None          # 最大功率
    cadence: Optional[int] = None            # 步频 (spm)

    def calculate_speed_kmh(self) -> float:
        """计算平均速度 (km/h)"""
        if self.avg_pace and self.avg_pace > 0:
            return round(60 / self.avg_pace, 1)
        return 0.0


# ================================
# 运动类别和动作数据模型
# ================================

class ExerciseCategory(Base):
    """运动类别表"""
    __tablename__ = 'exercise_categories'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True, comment="类别名称")
    name_en = Column(String(100), nullable=True, comment="英文名称")
    description = Column(Text, nullable=True, comment="类别描述")
    workout_type = Column(SQLEnum(WorkoutType), nullable=False, comment="训练类型")
    primary_muscle_groups = Column(JSON, nullable=True, comment="主要肌群")
    equipment_required = Column(JSON, nullable=True, comment="所需器械")
    difficulty_level = Column(SQLEnum(ExerciseComplexity), default=ExerciseComplexity.BASIC, comment="难度级别")
    icon_name = Column(String(50), nullable=True, comment="图标名称")
    color_code = Column(String(7), nullable=True, comment="颜色代码")
    display_order = Column(Integer, default=0, comment="显示顺序")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    exercises = relationship("Exercise", back_populates="category", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<ExerciseCategory(id={self.id}, name='{self.name}', type={self.workout_type.value})>"


class Exercise(Base):
    """运动动作表"""
    __tablename__ = 'exercises'

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), comment="唯一标识")
    category_id = Column(Integer, ForeignKey('exercise_categories.id'), nullable=False, comment="类别ID")

    # 基本信息
    name = Column(String(200), nullable=False, comment="动作名称")
    name_en = Column(String(200), nullable=True, comment="英文名称")
    description = Column(Text, nullable=True, comment="动作描述")
    instructions = Column(Text, nullable=True, comment="动作要领")

    # 分类信息
    primary_muscles = Column(JSON, nullable=False, comment="主要肌群")
    secondary_muscles = Column(JSON, nullable=True, comment="次要肌群")
    equipment = Column(JSON, nullable=True, comment="所需器械")
    exercise_type = Column(SQLEnum(ExerciseType), nullable=False, comment="运动类型")
    complexity = Column(SQLEnum(ExerciseComplexity), default=ExerciseComplexity.BASIC, comment="复杂程度")

    # METs和消耗
    mets_value = Column(DECIMAL(4, 1), nullable=True, comment="METs值")
    calories_per_minute_per_kg = Column(DECIMAL(6, 3), nullable=True, comment="每分钟每公斤消耗热量")

    # 媒体资源
    image_urls = Column(JSON, nullable=True, comment="示意图URL")
    video_urls = Column(JSON, nullable=True, comment="视频URL")

    # 标签和分类
    tags = Column(JSON, nullable=True, comment="标签")
    difficulty_rating = Column(DECIMAL(3, 1), nullable=True, comment="难度评级(1-10)")
    popularity_score = Column(Integer, default=0, comment="受欢迎程度")

    # 状态信息
    is_compound = Column(Boolean, default=False, comment="是否复合动作")
    is_unilateral = Column(Boolean, default=False, comment="是否单侧动作")
    is_bodyweight = Column(Boolean, default=False, comment="是否徒手动作")
    is_cardio = Column(Boolean, default=False, comment="是否有氧动作")
    is_active = Column(Boolean, default=True, comment="是否启用")

    # 时间戳
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    category = relationship("ExerciseCategory", back_populates="exercises")
    workout_exercises = relationship("WorkoutExercise", back_populates="exercise", cascade="all, delete-orphan")
    exercise_logs = relationship("ExerciseLog", back_populates="exercise", cascade="all, delete-orphan")
    personal_records = relationship("PersonalRecord", back_populates="exercise", cascade="all, delete-orphan")

    # 索引
    __table_args__ = (
        Index('idx_exercise_name', 'name'),
        Index('idx_exercise_category', 'category_id'),
        Index('idx_exercise_type', 'exercise_type'),
        Index('idx_exercise_muscles', 'primary_muscles'),
        Index('idx_exercise_active', 'is_active'),
    )

    @validates('mets_value')
    def validate_mets(self, key, value):
        if value is not None and (value < 1.0 or value > 20.0):
            raise ValidationError("METs值必须在1.0-20.0之间")
        return value

    @validates('difficulty_rating')
    def validate_difficulty(self, key, value):
        if value is not None and (value < 1.0 or value > 10.0):
            raise ValidationError("难度评级必须在1.0-10.0之间")
        return value

    @hybrid_property
    def primary_muscle_list(self) -> List[str]:
        """主要肌群列表"""
        if isinstance(self.primary_muscles, list):
            return self.primary_muscles
        elif isinstance(self.primary_muscles, str):
            return json.loads(self.primary_muscles)
        return []

    def calculate_calories_burned(self, duration_minutes: int, user_weight_kg: float) -> float:
        """计算消耗热量"""
        calc = FitnessCalculator()

        # 使用自定义METs值或默认值
        mets = float(self.mets_value) if self.mets_value else 5.0

        return calc.calculate_calories_burned(
            activity="custom",
            duration_minutes=duration_minutes,
            weight_kg=user_weight_kg
        )

    def get_training_recommendations(self, fitness_level: str) -> Dict[str, Any]:
        """获取训练建议"""
        recommendations = {
            "sets": {"min": 3, "max": 4},
            "reps": {"min": 8, "max": 12},
            "rest_seconds": {"min": 60, "max": 90},
            "frequency_per_week": {"min": 2, "max": 3}
        }

        if fitness_level == "beginner":
            recommendations["sets"] = {"min": 2, "max": 3}
            recommendations["reps"] = {"min": 10, "max": 15}
            recommendations["rest_seconds"] = {"min": 90, "max": 120}
        elif fitness_level == "advanced":
            recommendations["sets"] = {"min": 4, "max": 6}
            recommendations["reps"] = {"min": 6, "max": 10}
            recommendations["rest_seconds"] = {"min": 120, "max": 180}

        return recommendations

    def __repr__(self):
        return f"<Exercise(id={self.id}, name='{self.name}', type={self.exercise_type.value})>"


# ================================
# 训练计划和课程模型
# ================================

class WorkoutPlan(Base):
    """训练计划表"""
    __tablename__ = 'workout_plans'

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), comment="唯一标识")
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment="用户ID")

    # 基本信息
    name = Column(String(200), nullable=False, comment="计划名称")
    description = Column(Text, nullable=True, comment="计划描述")
    goal = Column(String(100), nullable=True, comment="训练目标")
    difficulty_level = Column(SQLEnum(ExerciseComplexity), nullable=False, comment="难度级别")

    # 计划参数
    duration_weeks = Column(Integer, nullable=False, comment="计划周期(周)")
    sessions_per_week = Column(Integer, nullable=False, comment="每周训练次数")
    estimated_session_duration = Column(Integer, nullable=True, comment="预估单次时长(分钟)")

    # 计划类型
    plan_type = Column(String(50), nullable=True, comment="计划类型")
    training_phase = Column(SQLEnum(TrainingPhase), nullable=True, comment="训练阶段")
    split_type = Column(String(50), nullable=True, comment="训练分化类型")

    # 状态信息
    is_template = Column(Boolean, default=False, comment="是否为模板")
    is_public = Column(Boolean, default=False, comment="是否公开")
    is_active = Column(Boolean, default=True, comment="是否启用")

    # 开始和结束日期
    start_date = Column(Date, nullable=True, comment="开始日期")
    end_date = Column(Date, nullable=True, comment="结束日期")

    # 统计信息
    total_workouts = Column(Integer, default=0, comment="总训练次数")
    completed_workouts = Column(Integer, default=0, comment="已完成次数")

    # 时间戳
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    workouts = relationship("Workout", back_populates="plan", cascade="all, delete-orphan")

    @validates('duration_weeks')
    def validate_duration(self, key, value):
        if value < 1 or value > 52:
            raise ValidationError("训练周期必须在1-52周之间")
        return value

    @validates('sessions_per_week')
    def validate_sessions(self, key, value):
        if value < 1 or value > 14:
            raise ValidationError("每周训练次数必须在1-14次之间")
        return value

    @hybrid_property
    def completion_rate(self) -> float:
        """完成率"""
        if self.total_workouts == 0:
            return 0.0
        return round((self.completed_workouts / self.total_workouts) * 100, 1)

    def calculate_progress(self) -> Dict[str, Any]:
        """计算训练进度"""
        if not self.start_date:
            return {"progress": 0, "status": "未开始"}

        today = date.today()

        if today < self.start_date:
            return {"progress": 0, "status": "未开始"}
        elif self.end_date and today > self.end_date:
            return {"progress": 100, "status": "已完成"}
        else:
            if self.end_date:
                total_days = (self.end_date - self.start_date).days
                elapsed_days = (today - self.start_date).days
                progress = min(100, (elapsed_days / total_days) * 100)
            else:
                # 如果没有结束日期，基于周数计算
                elapsed_days = (today - self.start_date).days
                expected_days = self.duration_weeks * 7
                progress = min(100, (elapsed_days / expected_days) * 100)

            return {"progress": round(progress, 1), "status": "进行中"}

    def __repr__(self):
        return f"<WorkoutPlan(id={self.id}, name='{self.name}', user_id={self.user_id})>"


class Workout(Base):
    """训练课程表"""
    __tablename__ = 'workouts'

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), comment="唯一标识")
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment="用户ID")
    plan_id = Column(Integer, ForeignKey('workout_plans.id'), nullable=True, comment="训练计划ID")

    # 基本信息
    name = Column(String(200), nullable=False, comment="训练名称")
    description = Column(Text, nullable=True, comment="训练描述")
    workout_date = Column(Date, nullable=False, comment="训练日期")

    # 时间信息
    start_time = Column(Time, nullable=True, comment="开始时间")
    end_time = Column(Time, nullable=True, comment="结束时间")
    duration_minutes = Column(Integer, nullable=True, comment="总时长(分钟)")

    # 训练类型和强度
    workout_type = Column(SQLEnum(WorkoutType), nullable=False, comment="训练类型")
    intensity_level = Column(SQLEnum(ExerciseIntensity), nullable=True, comment="整体强度")
    average_rpe = Column(DECIMAL(3, 1), nullable=True, comment="平均RPE")

    # 生理指标
    pre_workout_weight = Column(DECIMAL(5, 2), nullable=True, comment="训练前体重")
    post_workout_weight = Column(DECIMAL(5, 2), nullable=True, comment="训练后体重")
    pre_workout_rhr = Column(Integer, nullable=True, comment="训练前静息心率")
    post_workout_hr = Column(Integer, nullable=True, comment="训练后心率")

    # 环境信息
    location = Column(String(200), nullable=True, comment="训练地点")
    weather_condition = Column(String(100), nullable=True, comment="天气状况")
    temperature_celsius = Column(DECIMAL(4, 1), nullable=True, comment="温度")
    humidity_percent = Column(Integer, nullable=True, comment="湿度百分比")

    # 主观感受
    energy_level_before = Column(Integer, nullable=True, comment="训练前精力水平(1-10)")
    energy_level_after = Column(Integer, nullable=True, comment="训练后精力水平(1-10)")
    motivation_level = Column(Integer, nullable=True, comment="积极性水平(1-10)")
    satisfaction_rating = Column(Integer, nullable=True, comment="满意度评分(1-10)")

    # 训练总结
    notes = Column(Text, nullable=True, comment="训练笔记")
    achievements = Column(JSON, nullable=True, comment="成就记录")
    improvements_needed = Column(JSON, nullable=True, comment="改进点")

    # 营养补充
    pre_workout_nutrition = Column(JSON, nullable=True, comment="训练前营养")
    post_workout_nutrition = Column(JSON, nullable=True, comment="训练后营养")
    supplements_taken = Column(JSON, nullable=True, comment="服用的补剂")

    # 状态标记
    is_completed = Column(Boolean, default=False, comment="是否完成")
    is_rest_day = Column(Boolean, default=False, comment="是否休息日")
    is_deload = Column(Boolean, default=False, comment="是否减量周")

    # 时间戳
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    plan = relationship("WorkoutPlan", back_populates="workouts")
    workout_exercises = relationship("WorkoutExercise", back_populates="workout", cascade="all, delete-orphan")
    exercise_logs = relationship("ExerciseLog", back_populates="workout", cascade="all, delete-orphan")

    # 索引
    __table_args__ = (
        Index('idx_workout_user_date', 'user_id', 'workout_date'),
        Index('idx_workout_plan', 'plan_id'),
        Index('idx_workout_type', 'workout_type'),
        Index('idx_workout_completed', 'is_completed'),
        UniqueConstraint('user_id', 'workout_date', name='uq_user_workout_date'),
    )

    @validates('average_rpe')
    def validate_rpe(self, key, value):
        if value is not None and (value < 1 or value > 10):
            raise ValidationError("RPE值必须在1-10之间")
        return value

    @validates('energy_level_before', 'energy_level_after', 'motivation_level', 'satisfaction_rating')
    def validate_rating(self, key, value):
        if value is not None and (value < 1 or value > 10):
            raise ValidationError(f"{key}必须在1-10之间")
        return value

    @hybrid_property
    def calculated_duration(self) -> Optional[int]:
        """计算的训练时长（分钟）"""
        if self.start_time and self.end_time:
            start_dt = datetime.combine(self.workout_date, self.start_time)
            end_dt = datetime.combine(self.workout_date, self.end_time)
            # 处理跨日情况
            if end_dt < start_dt:
                end_dt += timedelta(days=1)
            return int((end_dt - start_dt).total_seconds() / 60)
        return self.duration_minutes

    @hybrid_property
    def total_volume(self) -> float:
        """总训练容量"""
        total = 0.0
        for exercise_log in self.exercise_logs:
            total += exercise_log.total_volume
        return total

    @hybrid_property
    def total_calories_burned(self) -> float:
        """总消耗热量"""
        total = 0.0
        for exercise_log in self.exercise_logs:
            total += exercise_log.calories_burned or 0.0
        return total

    def calculate_workout_metrics(self) -> Dict[str, Any]:
        """计算训练指标"""
        if not self.exercise_logs:
            return {}

        total_sets = sum(len(log.sets_data or []) for log in self.exercise_logs)
        total_reps = sum(
            sum(set_data.get('reps', 0) for set_data in (log.sets_data or []))
            for log in self.exercise_logs
        )

        rpe_values = []
        for log in self.exercise_logs:
            if log.sets_data:
                for set_data in log.sets_data:
                    if set_data.get('rpe'):
                        rpe_values.append(set_data['rpe'])

        avg_rpe = sum(rpe_values) / len(rpe_values) if rpe_values else None

        return {
            "total_exercises": len(self.exercise_logs),
            "total_sets": total_sets,
            "total_reps": total_reps,
            "total_volume": self.total_volume,
            "total_calories": self.total_calories_burned,
            "average_rpe": round(avg_rpe, 1) if avg_rpe else None,
            "duration_minutes": self.calculated_duration
        }

    def get_muscle_groups_trained(self) -> Dict[str, int]:
        """获取训练的肌群统计"""
        muscle_count = {}

        for log in self.exercise_logs:
            if log.exercise and log.exercise.primary_muscle_list:
                for muscle in log.exercise.primary_muscle_list:
                    muscle_count[muscle] = muscle_count.get(muscle, 0) + 1

        return muscle_count

    def __repr__(self):
        return f"<Workout(id={self.id}, name='{self.name}', date={self.workout_date})>"


class WorkoutExercise(Base):
    """训练课程动作关联表"""
    __tablename__ = 'workout_exercises'

    id = Column(Integer, primary_key=True, autoincrement=True)
    workout_id = Column(Integer, ForeignKey('workouts.id'), nullable=False, comment="训练ID")
    exercise_id = Column(Integer, ForeignKey('exercises.id'), nullable=False, comment="动作ID")

    # 顺序和分组
    exercise_order = Column(Integer, nullable=False, comment="动作顺序")
    superset_group = Column(Integer, nullable=True, comment="超级组编号")

    # 计划参数
    planned_sets = Column(Integer, nullable=True, comment="计划组数")
    planned_reps_min = Column(Integer, nullable=True, comment="计划最小重复数")
    planned_reps_max = Column(Integer, nullable=True, comment="计划最大重复数")
    planned_weight = Column(DECIMAL(6, 2), nullable=True, comment="计划重量")
    planned_duration_seconds = Column(Integer, nullable=True, comment="计划时长(秒)")
    planned_distance_meters = Column(DECIMAL(8, 2), nullable=True, comment="计划距离(米)")
    planned_rest_seconds = Column(Integer, nullable=True, comment="计划组间休息(秒)")

    # 强度参数
    target_rpe = Column(Integer, nullable=True, comment="目标RPE")
    target_heart_rate = Column(Integer, nullable=True, comment="目标心率")
    tempo = Column(String(20), nullable=True, comment="节奏控制(如2-1-2-1)")

    # 备注和指导
    notes = Column(Text, nullable=True, comment="动作备注")
    coaching_cues = Column(JSON, nullable=True, comment="技术要点")

    # 时间戳
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    workout = relationship("Workout", back_populates="workout_exercises")
    exercise = relationship("Exercise", back_populates="workout_exercises")

    # 索引
    __table_args__ = (
        Index('idx_workout_exercise_order', 'workout_id', 'exercise_order'),
        Index('idx_workout_exercise_superset', 'workout_id', 'superset_group'),
        UniqueConstraint('workout_id', 'exercise_id', 'exercise_order', name='uq_workout_exercise'),
    )

    def __repr__(self):
        return f"<WorkoutExercise(workout_id={self.workout_id}, exercise_id={self.exercise_id}, order={self.exercise_order})>"


# ================================
# 运动记录和数据追踪模型
# ================================

class ExerciseLog(Base):
    """运动记录表"""
    __tablename__ = 'exercise_logs'

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), comment="唯一标识")
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment="用户ID")
    workout_id = Column(Integer, ForeignKey('workouts.id'), nullable=True, comment="训练课程ID")
    exercise_id = Column(Integer, ForeignKey('exercises.id'), nullable=False, comment="动作ID")

    # 基本信息
    log_date = Column(Date, nullable=False, comment="记录日期")
    start_time = Column(DateTime, nullable=True, comment="开始时间")
    end_time = Column(DateTime, nullable=True, comment="结束时间")

    # 力量训练数据
    sets_data = Column(JSON, nullable=True, comment="组数据详情")
    total_sets = Column(Integer, nullable=True, comment="总组数")
    total_reps = Column(Integer, nullable=True, comment="总次数")
    max_weight = Column(DECIMAL(6, 2), nullable=True, comment="最大重量")
    total_volume = Column(DECIMAL(10, 2), nullable=True, comment="总容量(kg)")
    average_rpe = Column(DECIMAL(3, 1), nullable=True, comment="平均RPE")

    # 有氧运动数据
    duration_minutes = Column(Integer, nullable=True, comment="持续时间(分钟)")
    distance_km = Column(DECIMAL(8, 3), nullable=True, comment="距离(公里)")
    avg_heart_rate = Column(Integer, nullable=True, comment="平均心率")
    max_heart_rate = Column(Integer, nullable=True, comment="最大心率")
    heart_rate_zones = Column(JSON, nullable=True, comment="心率区间分布")
    avg_pace_min_per_km = Column(DECIMAL(5, 2), nullable=True, comment="平均配速(分钟/公里)")
    elevation_gain_m = Column(DECIMAL(8, 2), nullable=True, comment="爬升高度(米)")
    avg_power_watts = Column(Integer, nullable=True, comment="平均功率(瓦)")
    avg_cadence_spm = Column(Integer, nullable=True, comment="平均步频")

    # 消耗和强度
    calories_burned = Column(DECIMAL(7, 1), nullable=True, comment="消耗热量")
    intensity_score = Column(DECIMAL(5, 2), nullable=True, comment="强度分数")
    training_stress_score = Column(DECIMAL(5, 1), nullable=True, comment="训练负荷分数")

    # 主观感受
    perceived_exertion = Column(Integer, nullable=True, comment="主观疲劳度(1-10)")
    difficulty_rating = Column(Integer, nullable=True, comment="难度评分(1-10)")
    enjoyment_rating = Column(Integer, nullable=True, comment="享受程度(1-10)")

    # 环境和设备
    equipment_used = Column(JSON, nullable=True, comment="使用器械")
    location = Column(String(200), nullable=True, comment="训练地点")
    weather_conditions = Column(JSON, nullable=True, comment="天气条件")

    # 技术和形式
    form_quality = Column(Integer, nullable=True, comment="动作质量(1-10)")
    technique_notes = Column(Text, nullable=True, comment="技术备注")
    video_urls = Column(JSON, nullable=True, comment="视频链接")

    # 恢复和感受
    muscle_soreness = Column(JSON, nullable=True, comment="肌肉酸痛程度")
    energy_level = Column(Integer, nullable=True, comment="精力水平(1-10)")
    sleep_quality_last_night = Column(Integer, nullable=True, comment="前晚睡眠质量(1-10)")

    # 笔记和标记
    notes = Column(Text, nullable=True, comment="训练笔记")
    tags = Column(JSON, nullable=True, comment="标签")
    is_personal_record = Column(Boolean, default=False, comment="是否个人记录")
    is_injury_related = Column(Boolean, default=False, comment="是否与伤病相关")

    # 时间戳
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    workout = relationship("Workout", back_populates="exercise_logs")
    exercise = relationship("Exercise", back_populates="exercise_logs")

    # 索引
    __table_args__ = (
        Index('idx_exercise_log_user_date', 'user_id', 'log_date'),
        Index('idx_exercise_log_workout', 'workout_id'),
        Index('idx_exercise_log_exercise', 'exercise_id'),
        Index('idx_exercise_log_pr', 'is_personal_record'),
    )

    @validates('perceived_exertion', 'difficulty_rating', 'enjoyment_rating', 'form_quality', 'energy_level', 'sleep_quality_last_night')
    def validate_ratings(self, key, value):
        if value is not None and (value < 1 or value > 10):
            raise ValidationError(f"{key}必须在1-10之间")
        return value

    @validates('average_rpe')
    def validate_rpe(self, key, value):
        if value is not None and (value < 1 or value > 10):
            raise ValidationError("RPE值必须在1-10之间")
        return value

    @hybrid_property
    def calculated_duration(self) -> Optional[int]:
        """计算的运动时长（分钟）"""
        if self.start_time and self.end_time:
            return int((self.end_time - self.start_time).total_seconds() / 60)
        return self.duration_minutes

    @hybrid_property
    def volume_per_set(self) -> float:
        """每组平均容量"""
        if self.total_sets and self.total_sets > 0 and self.total_volume:
            return round(float(self.total_volume) / self.total_sets, 2)
        return 0.0

    @hybrid_property
    def average_weight(self) -> float:
        """平均重量"""
        if self.sets_data:
            weights = [s.get('weight', 0) for s in self.sets_data if s.get('weight')]
            return round(sum(weights) / len(weights), 2) if weights else 0.0
        return 0.0

    def calculate_one_rep_max(self, formula: str = "brzycki") -> Optional[float]:
        """计算1RM"""
        if not self.sets_data:
            return None

        calc = FitnessCalculator()
        max_1rm = 0.0

        for set_data in self.sets_data:
            weight = set_data.get('weight', 0)
            reps = set_data.get('reps', 0)

            if weight > 0 and reps > 0:
                try:
                    one_rm = calc.calculate_one_rep_max(weight, reps, formula)
                    max_1rm = max(max_1rm, one_rm)
                except:
                    continue

        return max_1rm if max_1rm > 0 else None

    def analyze_set_performance(self) -> Dict[str, Any]:
        """分析各组表现"""
        if not self.sets_data:
            return {}

        analysis = {
            "total_sets": len(self.sets_data),
            "completed_sets": 0,
            "volume_progression": [],
            "rpe_progression": [],
            "weight_consistency": 0.0,
            "rep_consistency": 0.0
        }

        weights = []
        reps = []

        for i, set_data in enumerate(self.sets_data):
            if set_data.get('completed', True):
                analysis["completed_sets"] += 1

            weight = set_data.get('weight', 0)
            rep = set_data.get('reps', 0)
            rpe = set_data.get('rpe')

            if weight > 0 and rep > 0:
                volume = weight * rep
                analysis["volume_progression"].append(volume)
                weights.append(weight)
                reps.append(rep)

            if rpe:
                analysis["rpe_progression"].append(rpe)

        # 计算一致性（变异系数）
        if weights:
            weight_cv = (statistics.stdev(weights) / statistics.mean(weights)) * 100
            analysis["weight_consistency"] = round(100 - min(weight_cv, 100), 1)

        if reps:
            rep_cv = (statistics.stdev(reps) / statistics.mean(reps)) * 100
            analysis["rep_consistency"] = round(100 - min(rep_cv, 100), 1)

        return analysis

    def get_heart_rate_analysis(self) -> Dict[str, Any]:
        """心率分析"""
        if not self.heart_rate_zones:
            return {}

        zones = HeartRateZone(**self.heart_rate_zones)

        return {
            "total_time": zones.total_time(),
            "aerobic_time": zones.aerobic_time(),
            "anaerobic_time": zones.anaerobic_time(),
            "aerobic_ratio": round((zones.aerobic_time() / zones.total_time()) * 100, 1) if zones.total_time() > 0 else 0,
            "zone_distribution": {
                "zone_1": zones.zone_1,
                "zone_2": zones.zone_2,
                "zone_3": zones.zone_3,
                "zone_4": zones.zone_4,
                "zone_5": zones.zone_5
            }
        }

    def __repr__(self):
        return f"<ExerciseLog(id={self.id}, user_id={self.user_id}, exercise_id={self.exercise_id}, date={self.log_date})>"


# ================================
# 个人记录和成就模型
# ================================

class PersonalRecord(Base):
    """个人记录表"""
    __tablename__ = 'personal_records'

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), comment="唯一标识")
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment="用户ID")
    exercise_id = Column(Integer, ForeignKey('exercises.id'), nullable=False, comment="动作ID")

    # 记录类型
    record_type = Column(String(50), nullable=False, comment="记录类型")  # 1RM, volume, distance, duration等

    # 记录值
    weight_value = Column(DECIMAL(8, 2), nullable=True, comment="重量值")
    reps_value = Column(Integer, nullable=True, comment="次数值")
    distance_value = Column(DECIMAL(10, 3), nullable=True, comment="距离值")
    time_value = Column(Integer, nullable=True, comment="时间值(秒)")
    volume_value = Column(DECIMAL(12, 2), nullable=True, comment="容量值")
    pace_value = Column(DECIMAL(6, 2), nullable=True, comment="配速值")

    # 记录详情
    record_date = Column(Date, nullable=False, comment="记录日期")
    previous_record_id = Column(Integer, ForeignKey('personal_records.id'), nullable=True, comment="前一个记录ID")
    improvement_amount = Column(DECIMAL(10, 2), nullable=True, comment="提升数量")
    improvement_percentage = Column(DECIMAL(5, 2), nullable=True, comment="提升百分比")

    # 记录条件
    exercise_conditions = Column(JSON, nullable=True, comment="动作条件")
    bodyweight = Column(DECIMAL(5, 2), nullable=True, comment="体重")
    wilks_score = Column(DECIMAL(6, 2), nullable=True, comment="Wilks分数")

    # 验证和认证
    is_verified = Column(Boolean, default=False, comment="是否验证")
    video_proof_url = Column(String(500), nullable=True, comment="视频证明")
    witness_count = Column(Integer, default=0, comment="见证人数")

    # 备注
    notes = Column(Text, nullable=True, comment="备注")
    training_context = Column(Text, nullable=True, comment="训练背景")

    # 时间戳
    achieved_at = Column(DateTime, nullable=False, comment="达成时间")
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    exercise = relationship("Exercise", back_populates="personal_records")
    previous_record = relationship("PersonalRecord", remote_side=[id])

    # 索引
    __table_args__ = (
        Index('idx_pr_user_exercise', 'user_id', 'exercise_id'),
        Index('idx_pr_type', 'record_type'),
        Index('idx_pr_date', 'record_date'),
        UniqueConstraint('user_id', 'exercise_id', 'record_type', name='uq_user_exercise_record_type'),
    )

    @validates('improvement_percentage')
    def validate_improvement(self, key, value):
        if value is not None and value < 0:
            raise ValidationError("提升百分比不能为负数")
        return value

    @hybrid_property
    def display_value(self) -> str:
        """显示值"""
        if self.record_type == "1RM" and self.weight_value:
            return f"{self.weight_value}kg"
        elif self.record_type == "volume" and self.volume_value:
            return f"{self.volume_value}kg"
        elif self.record_type == "distance" and self.distance_value:
            return f"{self.distance_value}km"
        elif self.record_type == "duration" and self.time_value:
            minutes = self.time_value // 60
            seconds = self.time_value % 60
            return f"{minutes}:{seconds:02d}"
        elif self.record_type == "pace" and self.pace_value:
            return f"{self.pace_value}min/km"
        return "N/A"

    def calculate_relative_strength(self) -> Optional[float]:
        """计算相对力量（重量/体重）"""
        if self.weight_value and self.bodyweight:
            return round(float(self.weight_value) / float(self.bodyweight), 2)
        return None

    def days_since_achieved(self) -> int:
        """距离达成的天数"""
        return (datetime.now().date() - self.record_date).days

    def __repr__(self):
        return f"<PersonalRecord(id={self.id}, user_id={self.user_id}, type='{self.record_type}', value='{self.display_value}')>"


class Achievement(Base):
    """成就系统表"""
    __tablename__ = 'achievements'

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), comment="唯一标识")

    # 成就基本信息
    name = Column(String(200), nullable=False, unique=True, comment="成就名称")
    description = Column(Text, nullable=False, comment="成就描述")
    category = Column(String(100), nullable=False, comment="成就类别")

    # 成就条件
    criteria = Column(JSON, nullable=False, comment="达成条件")
    points = Column(Integer, default=0, comment="成就积分")
    badge_icon = Column(String(100), nullable=True, comment="徽章图标")
    badge_color = Column(String(7), nullable=True, comment="徽章颜色")

    # 稀有度和级别
    rarity = Column(String(50), default="common", comment="稀有度")  # common, uncommon, rare, epic, legendary
    level = Column(Integer, default=1, comment="成就级别")

    # 状态
    is_active = Column(Boolean, default=True, comment="是否启用")
    is_hidden = Column(Boolean, default=False, comment="是否隐藏")

    # 时间戳
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    user_achievements = relationship("UserAchievement", back_populates="achievement", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Achievement(id={self.id}, name='{self.name}', category='{self.category}')>"


class UserAchievement(Base):
    """用户成就记录表"""
    __tablename__ = 'user_achievements'

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment="用户ID")
    achievement_id = Column(Integer, ForeignKey('achievements.id'), nullable=False, comment="成就ID")

    # 达成信息
    achieved_at = Column(DateTime, nullable=False, comment="达成时间")
    progress = Column(DECIMAL(5, 2), default=100.0, comment="完成进度百分比")

    # 达成条件快照
    criteria_snapshot = Column(JSON, nullable=True, comment="达成时的条件快照")
    actual_values = Column(JSON, nullable=True, comment="实际达成的数值")

    # 奖励信息
    points_earned = Column(Integer, default=0, comment="获得积分")
    bonus_multiplier = Column(DECIMAL(3, 2), default=1.0, comment="奖励倍数")

    # 备注
    notes = Column(Text, nullable=True, comment="达成备注")

    # 时间戳
    created_at = Column(DateTime, default=func.now(), comment="创建时间")

    # 关系
    achievement = relationship("Achievement", back_populates="user_achievements")

    # 索引
    __table_args__ = (
        Index('idx_user_achievement', 'user_id', 'achievement_id'),
        Index('idx_user_achievement_date', 'achieved_at'),
        UniqueConstraint('user_id', 'achievement_id', name='uq_user_achievement'),
    )

    def days_since_achieved(self) -> int:
        """距离达成的天数"""
        return (datetime.now() - self.achieved_at).days

    def __repr__(self):
        return f"<UserAchievement(user_id={self.user_id}, achievement_id={self.achievement_id}, achieved_at={self.achieved_at})>"


# ================================
# 运动数据服务类
# ================================

class ExerciseService:
    """运动数据服务类"""

    @staticmethod
    @database_exception_handler
    def create_exercise_log(
        user_id: int,
        exercise_id: int,
        log_data: Dict[str, Any],
        session: Optional[Session] = None
    ) -> ExerciseLog:
        """创建运动记录"""
        if session is None:
            session = get_db_session()

        try:
            # 验证必要字段
            if 'log_date' not in log_data:
                log_data['log_date'] = date.today()

            # 创建记录
            exercise_log = ExerciseLog(
                user_id=user_id,
                exercise_id=exercise_id,
                **log_data
            )

            session.add(exercise_log)
            session.commit()
            session.refresh(exercise_log)

            # 检查是否创造个人记录
            ExerciseService._check_personal_records(exercise_log, session)

            return exercise_log

        except Exception as e:
            session.rollback()
            raise DatabaseError(f"创建运动记录失败: {e}") from e
        finally:
            session.close()

    @staticmethod
    @database_exception_handler
    def get_exercise_progress(
        user_id: int,
        exercise_id: int,
        days: int = 30,
        session: Optional[Session] = None
    ) -> Dict[str, Any]:
        """获取运动进度"""
        if session is None:
            session = get_db_session()

        try:
            cutoff_date = date.today() - timedelta(days=days)

            logs = session.query(ExerciseLog).filter(
                ExerciseLog.user_id == user_id,
                ExerciseLog.exercise_id == exercise_id,
                ExerciseLog.log_date >= cutoff_date
            ).order_by(ExerciseLog.log_date).all()

            if not logs:
                return {"message": "无训练记录"}

            # 分析进度
            progress = {
                "total_sessions": len(logs),
                "date_range": {
                    "start": logs[0].log_date,
                    "end": logs[-1].log_date
                },
                "volume_trend": [],
                "strength_trend": [],
                "frequency_per_week": 0,
                "consistency_score": 0
            }

            # 计算各种趋势
            for log in logs:
                if log.total_volume:
                    progress["volume_trend"].append({
                        "date": log.log_date,
                        "volume": float(log.total_volume)
                    })

                if log.max_weight:
                    progress["strength_trend"].append({
                        "date": log.log_date,
                        "weight": float(log.max_weight)
                    })

            # 计算训练频率
            weeks = max(1, (logs[-1].log_date - logs[0].log_date).days / 7)
            progress["frequency_per_week"] = round(len(logs) / weeks, 1)

            return progress

        except Exception as e:
            raise DatabaseError(f"获取运动进度失败: {e}") from e
        finally:
            session.close()

    @staticmethod
    def _check_personal_records(exercise_log: ExerciseLog, session: Session):
        """检查并创建个人记录"""
        try:
            # 检查1RM记录
            if exercise_log.sets_data:
                current_1rm = exercise_log.calculate_one_rep_max()
                if current_1rm:
                    existing_pr = session.query(PersonalRecord).filter(
                        PersonalRecord.user_id == exercise_log.user_id,
                        PersonalRecord.exercise_id == exercise_log.exercise_id,
                        PersonalRecord.record_type == "1RM"
                    ).first()

                    if not existing_pr or (existing_pr.weight_value and current_1rm > float(existing_pr.weight_value)):
                        # 创建新的个人记录
                        pr = PersonalRecord(
                            user_id=exercise_log.user_id,
                            exercise_id=exercise_log.exercise_id,
                            record_type="1RM",
                            weight_value=current_1rm,
                            record_date=exercise_log.log_date,
                            previous_record_id=existing_pr.id if existing_pr else None,
                            achieved_at=datetime.now()
                        )

                        if existing_pr:
                            improvement = current_1rm - float(existing_pr.weight_value)
                            pr.improvement_amount = improvement
                            pr.improvement_percentage = (improvement / float(existing_pr.weight_value)) * 100

                        session.add(pr)
                        exercise_log.is_personal_record = True

            # 检查单次最大容量记录
            if exercise_log.total_volume:
                existing_volume_pr = session.query(PersonalRecord).filter(
                    PersonalRecord.user_id == exercise_log.user_id,
                    PersonalRecord.exercise_id == exercise_log.exercise_id,
                    PersonalRecord.record_type == "volume"
                ).first()

                if not existing_volume_pr or float(exercise_log.total_volume) > float(existing_volume_pr.volume_value or 0):
                    pr = PersonalRecord(
                        user_id=exercise_log.user_id,
                        exercise_id=exercise_log.exercise_id,
                        record_type="volume",
                        volume_value=exercise_log.total_volume,
                        record_date=exercise_log.log_date,
                        previous_record_id=existing_volume_pr.id if existing_volume_pr else None,
                        achieved_at=datetime.now()
                    )

                    if existing_volume_pr:
                        improvement = float(exercise_log.total_volume) - float(existing_volume_pr.volume_value or 0)
                        pr.improvement_amount = improvement
                        pr.improvement_percentage = (improvement / float(existing_volume_pr.volume_value or 1)) * 100

                    session.add(pr)
                    exercise_log.is_personal_record = True

            session.commit()

        except Exception as e:
            session.rollback()
            logging.error(f"检查个人记录失败: {e}")


# ================================
# 导出所有模型类
# ================================

__all__ = [
    # 枚举类
    'WorkoutType', 'TrainingPhase', 'SetType', 'RPE', 'RecoveryStatus', 'ExerciseComplexity',

    # 数据类
    'HeartRateZone', 'StrengthMetrics', 'CardioMetrics',

    # 模型类
    'ExerciseCategory', 'Exercise', 'WorkoutPlan', 'Workout', 'WorkoutExercise',
    'ExerciseLog', 'PersonalRecord', 'Achievement', 'UserAchievement',

    # 服务类
    'ExerciseService',
]


if __name__ == "__main__":
    # 运动模型测试
    print("=== AI智能减脂监控系统 - 运动数据模型测试 ===")

    # 测试心率区间
    hr_zones = HeartRateZone(zone_1=10, zone_2=15, zone_3=20, zone_4=10, zone_5=5)
    print(f"心率区间分析: 总时间{hr_zones.total_time()}分钟, 有氧时间{hr_zones.aerobic_time()}分钟")

    # 测试力量指标
    strength = StrengthMetrics(one_rep_max=100.0)
    rel_intensity = strength.calculate_relative_intensity(80.0)
    print(f"相对强度: {rel_intensity}%")

    # 测试有氧指标
    cardio = CardioMetrics(avg_pace=5.0)
    speed = cardio.calculate_speed_kmh()
    print(f"平均速度: {speed}km/h")

    print("运动数据模型测试完成！")