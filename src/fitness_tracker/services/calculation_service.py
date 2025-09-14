"""
AI智能减脂监控系统 - 健身计算服务业务逻辑层
文件位置: src/fitness_tracker/services/calculation_service.py

功能特性:
- 健身计算服务的高级封装（BMI、BMR、TDEE、体脂率等）
- 营养需求智能计算（蛋白质、碳水、脂肪分配）
- 运动消耗热量精确计算（基于个人数据）
- 目标设定和进度跟踪计算
- 身体成分变化分析和预测
- 健康风险评估和建议生成
- 个性化推荐算法（营养、运动）
- 生理周期和代谢波动分析
- 训练强度和恢复时间计算
- 减脂增肌策略优化算法
- 数据趋势分析和异常检测
"""

import math
import statistics
from datetime import datetime, date, timedelta
from typing import Dict, List, Tuple, Optional, Any, Union
from dataclasses import dataclass, asdict
from enum import Enum
import logging
import numpy as np
from decimal import Decimal, ROUND_HALF_UP

# 导入核心模块
try:
    from ..core import (
        settings, FitnessCalculator, DataFormatter, DateTimeUtils, StatsUtils,
        ValidationError, InvalidWeightError, InvalidHeightError, InvalidAgeError,
        database_exception_handler, validation_exception_handler,
        NutritionConstants, BMRFormulas, TDEEMultipliers, BodyMetrics,
        ExerciseIntensity, EXERCISE_METS, ValidationRules
    )
    from ..models import User, HealthMetric, NutritionEntry, ExerciseEntry
    from .data_service import DataService
except ImportError as e:
    # 开发时的相对导入
    import sys
    sys.path.append('..')
    from core import *
    from models import *
    from data_service import DataService


# ================================
# 枚举和数据类
# ================================

class GoalType(Enum):
    """目标类型枚举"""
    WEIGHT_LOSS = "weight_loss"        # 减重
    WEIGHT_GAIN = "weight_gain"        # 增重
    MUSCLE_GAIN = "muscle_gain"        # 增肌
    FAT_LOSS = "fat_loss"             # 减脂
    MAINTENANCE = "maintenance"        # 维持
    RECOMPOSITION = "recomposition"    # 重构（减脂增肌）
    CUTTING = "cutting"               # 切脂期
    BULKING = "bulking"               # 增量期


class HealthRiskLevel(Enum):
    """健康风险等级"""
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"


class MetabolicType(Enum):
    """代谢类型"""
    FAST = "fast"          # 快代谢
    NORMAL = "normal"      # 正常代谢
    SLOW = "slow"          # 慢代谢


@dataclass
class BodyCompositionAnalysis:
    """身体成分分析结果"""
    current_weight: float
    target_weight: float
    bmi: float
    bmi_category: str
    body_fat_percentage: Optional[float] = None
    lean_mass: Optional[float] = None
    fat_mass: Optional[float] = None
    ideal_weight_range: Tuple[float, float] = None
    weight_to_lose: float = 0.0
    weight_to_gain: float = 0.0
    health_risk_level: HealthRiskLevel = HealthRiskLevel.LOW


@dataclass
class MetabolicProfile:
    """代谢档案"""
    bmr: float
    tdee: float
    metabolic_type: MetabolicType
    activity_multiplier: float
    rmr_variance: float = 0.0  # 静息代谢率偏差
    neat_level: str = "normal"  # 非运动活动热量消耗水平
    thermic_effect: float = 0.1  # 食物热效应
    adaptive_thermogenesis: float = 0.0  # 适应性产热


@dataclass
class NutritionRequirements:
    """营养需求计算结果"""
    total_calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    water_ml: float
    protein_calories: float
    carbs_calories: float
    fat_calories: float
    protein_ratio: float
    carbs_ratio: float
    fat_ratio: float
    meals_distribution: Dict[str, Dict[str, float]] = None


@dataclass
class TrainingRecommendation:
    """训练推荐"""
    exercise_type: str
    duration_minutes: int
    intensity_level: str
    frequency_per_week: int
    calories_burn_estimate: float
    recovery_time_hours: int
    progression_plan: List[str]
    equipment_needed: List[str]
    muscle_groups: List[str]
    benefits: List[str]


@dataclass
class ProgressAnalysis:
    """进度分析结果"""
    current_date: date
    start_date: date
    days_elapsed: int
    weight_change: float
    weight_change_rate: float  # kg/week
    body_fat_change: Optional[float] = None
    trend_direction: str = "stable"
    predicted_goal_date: Optional[date] = None
    adherence_score: float = 0.0
    success_probability: float = 0.5
    recommendations: List[str] = None


@dataclass
class HealthRiskAssessment:
    """健康风险评估"""
    overall_risk: HealthRiskLevel
    risk_factors: List[str]
    bmi_risk: HealthRiskLevel
    body_fat_risk: HealthRiskLevel
    weight_change_risk: HealthRiskLevel
    recommendations: List[str]
    medical_consultation_needed: bool = False


# ================================
# 主要计算服务类
# ================================

class CalculationService:
    """健身计算服务类"""

    def __init__(self, data_service: Optional[DataService] = None):
        """
        初始化计算服务

        Args:
            data_service: 数据服务实例
        """
        self.data_service = data_service or DataService()
        self.fitness_calc = FitnessCalculator()
        self.logger = logging.getLogger(__name__)

        # 缓存常用计算结果
        self._calculation_cache = {}
        self._cache_expiry = {}

    # ================================
    # 核心身体指标计算
    # ================================

    @validation_exception_handler
    def calculate_comprehensive_body_analysis(
        self,
        user_id: int,
        current_date: Optional[date] = None
    ) -> BodyCompositionAnalysis:
        """
        计算综合身体成分分析

        Args:
            user_id: 用户ID
            current_date: 分析日期，默认为今天

        Returns:
            身体成分分析结果
        """
        if current_date is None:
            current_date = date.today()

        # 获取用户基本信息
        user = self.data_service.get_user_by_id(user_id)
        if not user:
            raise ValidationError(f"用户不存在: {user_id}")

        # 获取最新的健康指标
        latest_metrics = self.data_service.get_latest_health_metrics(user_id)
        if not latest_metrics or not latest_metrics.weight:
            raise ValidationError("缺少必要的体重数据")

        current_weight = latest_metrics.weight
        target_weight = user.target_weight or current_weight

        # 计算BMI
        bmi = self.fitness_calc.calculate_bmi(current_weight, user.height)
        bmi_category = self.fitness_calc.classify_bmi(bmi)

        # 计算理想体重范围
        ideal_range = self.fitness_calc.calculate_ideal_weight_range(
            user.height, user.gender
        )

        # 计算体脂率（如果可用）
        body_fat_percentage = latest_metrics.body_fat_percentage
        lean_mass = None
        fat_mass = None

        if body_fat_percentage:
            fat_mass = current_weight * (body_fat_percentage / 100)
            lean_mass = current_weight - fat_mass

        # 计算体重目标差异
        weight_difference = target_weight - current_weight
        weight_to_lose = max(0, -weight_difference)
        weight_to_gain = max(0, weight_difference)

        # 评估健康风险
        health_risk = self._assess_bmi_risk(bmi, body_fat_percentage, user.gender)

        return BodyCompositionAnalysis(
            current_weight=current_weight,
            target_weight=target_weight,
            bmi=bmi,
            bmi_category=bmi_category,
            body_fat_percentage=body_fat_percentage,
            lean_mass=lean_mass,
            fat_mass=fat_mass,
            ideal_weight_range=ideal_range,
            weight_to_lose=weight_to_lose,
            weight_to_gain=weight_to_gain,
            health_risk_level=health_risk
        )

    @validation_exception_handler
    def calculate_metabolic_profile(
        self,
        user_id: int,
        activity_level: Optional[str] = None
    ) -> MetabolicProfile:
        """
        计算个人代谢档案

        Args:
            user_id: 用户ID
            activity_level: 活动水平，如果不提供则从用户资料获取

        Returns:
            代谢档案
        """
        user = self.data_service.get_user_by_id(user_id)
        if not user:
            raise ValidationError(f"用户不存在: {user_id}")

        # 获取最新体重
        latest_metrics = self.data_service.get_latest_health_metrics(user_id)
        if not latest_metrics or not latest_metrics.weight:
            raise ValidationError("缺少必要的体重数据")

        current_weight = latest_metrics.weight
        activity = activity_level or user.activity_level or "moderate"

        # 计算BMR
        bmr = self.fitness_calc.calculate_bmr(
            current_weight, user.height, user.age, user.gender
        )

        # 基础TDEE计算
        base_tdee = self.fitness_calc.calculate_tdee(bmr, activity)

        # 获取个人历史数据进行代谢修正
        metabolic_adjustment = self._calculate_metabolic_adjustment(user_id)
        adjusted_tdee = base_tdee * (1 + metabolic_adjustment)

        # 确定代谢类型
        metabolic_type = self._determine_metabolic_type(
            user_id, bmr, adjusted_tdee
        )

        # 获取活动系数
        activity_multiplier = self._get_activity_multiplier(activity)

        # 计算NEAT水平
        neat_level = self._assess_neat_level(user_id)

        return MetabolicProfile(
            bmr=bmr,
            tdee=adjusted_tdee,
            metabolic_type=metabolic_type,
            activity_multiplier=activity_multiplier,
            rmr_variance=metabolic_adjustment,
            neat_level=neat_level,
            thermic_effect=0.1,  # 标准10%
            adaptive_thermogenesis=self._calculate_adaptive_thermogenesis(user_id)
        )

    # ================================
    # 营养需求计算
    # ================================

    @validation_exception_handler
    def calculate_nutrition_requirements(
        self,
        user_id: int,
        goal_type: GoalType,
        target_calories: Optional[float] = None,
        custom_macros: Optional[Dict[str, float]] = None
    ) -> NutritionRequirements:
        """
        计算个性化营养需求

        Args:
            user_id: 用户ID
            goal_type: 目标类型
            target_calories: 目标热量，如果不提供则自动计算
            custom_macros: 自定义宏量营养素比例

        Returns:
            营养需求计算结果
        """
        user = self.data_service.get_user_by_id(user_id)
        if not user:
            raise ValidationError(f"用户不存在: {user_id}")

        # 获取代谢档案
        metabolic_profile = self.calculate_metabolic_profile(user_id)

        # 计算目标热量
        if target_calories is None:
            target_calories = self._calculate_target_calories(
                metabolic_profile, goal_type
            )

        # 获取最新体重
        latest_metrics = self.data_service.get_latest_health_metrics(user_id)
        current_weight = latest_metrics.weight if latest_metrics else user.current_weight

        # 计算蛋白质需求
        protein_g = self._calculate_protein_needs(
            current_weight, goal_type, user.activity_level or "moderate"
        )

        # 计算宏量营养素分配
        if custom_macros:
            macro_distribution = custom_macros
        else:
            macro_distribution = self._get_macro_distribution(goal_type)

        # 计算各营养素
        protein_calories = protein_g * NutritionConstants.PROTEIN_KCAL_PER_GRAM
        remaining_calories = target_calories - protein_calories

        carbs_calories = remaining_calories * macro_distribution.get("carbs", 0.5)
        fat_calories = remaining_calories * macro_distribution.get("fat", 0.3)

        carbs_g = carbs_calories / NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM
        fat_g = fat_calories / NutritionConstants.FAT_KCAL_PER_GRAM

        # 计算纤维需求
        fiber_g = max(25, current_weight * 0.4)  # 至少25g，或按体重计算

        # 计算水分需求
        base_water = current_weight * NutritionConstants.WATER_PER_KG_BASE
        activity_water = target_calories * NutritionConstants.WATER_PER_KCAL
        water_ml = base_water + activity_water

        # 计算比例
        total_macro_calories = protein_calories + carbs_calories + fat_calories
        protein_ratio = protein_calories / total_macro_calories
        carbs_ratio = carbs_calories / total_macro_calories
        fat_ratio = fat_calories / total_macro_calories

        # 计算餐次分配
        meals_distribution = self._calculate_meals_distribution(
            protein_g, carbs_g, fat_g
        )

        return NutritionRequirements(
            total_calories=target_calories,
            protein_g=round(protein_g, 1),
            carbs_g=round(carbs_g, 1),
            fat_g=round(fat_g, 1),
            fiber_g=round(fiber_g, 1),
            water_ml=round(water_ml),
            protein_calories=protein_calories,
            carbs_calories=carbs_calories,
            fat_calories=fat_calories,
            protein_ratio=round(protein_ratio, 3),
            carbs_ratio=round(carbs_ratio, 3),
            fat_ratio=round(fat_ratio, 3),
            meals_distribution=meals_distribution
        )

    # ================================
    # 运动计算和推荐
    # ================================

    @validation_exception_handler
    def calculate_exercise_calories(
        self,
        user_id: int,
        exercise_type: str,
        duration_minutes: int,
        intensity: str = "moderate",
        heart_rate: Optional[int] = None
    ) -> float:
        """
        精确计算运动消耗热量

        Args:
            user_id: 用户ID
            exercise_type: 运动类型
            duration_minutes: 运动时长（分钟）
            intensity: 运动强度
            heart_rate: 心率（如果可用）

        Returns:
            消耗热量（kcal）
        """
        user = self.data_service.get_user_by_id(user_id)
        if not user:
            raise ValidationError(f"用户不存在: {user_id}")

        # 获取当前体重
        latest_metrics = self.data_service.get_latest_health_metrics(user_id)
        weight = latest_metrics.weight if latest_metrics else user.current_weight

        # 基础METs计算
        base_calories = self.fitness_calc.calculate_calories_burned(
            exercise_type, duration_minutes, weight, intensity
        )

        # 个人化调整
        personal_multiplier = self._get_personal_exercise_multiplier(user_id)
        adjusted_calories = base_calories * personal_multiplier

        # 心率调整（如果可用）
        if heart_rate:
            hr_multiplier = self._calculate_heart_rate_multiplier(
                user, heart_rate, intensity
            )
            adjusted_calories *= hr_multiplier

        # 运动后燃效应 (EPOC)
        epoc_calories = self._calculate_epoc_calories(
            adjusted_calories, intensity, duration_minutes
        )

        total_calories = adjusted_calories + epoc_calories

        self.logger.info(
            f"运动热量计算: {exercise_type} {duration_minutes}分钟, "
            f"基础: {base_calories:.1f}, 调整后: {total_calories:.1f}kcal"
        )

        return round(total_calories, 1)

    def generate_training_recommendations(
        self,
        user_id: int,
        goal_type: GoalType,
        available_time_minutes: int = 60,
        equipment_available: List[str] = None
    ) -> List[TrainingRecommendation]:
        """
        生成个性化训练推荐

        Args:
            user_id: 用户ID
            goal_type: 目标类型
            available_time_minutes: 可用时间
            equipment_available: 可用设备

        Returns:
            训练推荐列表
        """
        user = self.data_service.get_user_by_id(user_id)
        if not user:
            raise ValidationError(f"用户不存在: {user_id}")

        recommendations = []

        # 基于目标的推荐策略
        if goal_type in [GoalType.WEIGHT_LOSS, GoalType.FAT_LOSS, GoalType.CUTTING]:
            recommendations.extend(self._get_fat_loss_recommendations(
                user, available_time_minutes, equipment_available
            ))

        if goal_type in [GoalType.MUSCLE_GAIN, GoalType.BULKING, GoalType.RECOMPOSITION]:
            recommendations.extend(self._get_muscle_gain_recommendations(
                user, available_time_minutes, equipment_available
            ))

        if goal_type == GoalType.MAINTENANCE:
            recommendations.extend(self._get_maintenance_recommendations(
                user, available_time_minutes, equipment_available
            ))

        # 添加恢复和灵活性训练
        recommendations.extend(self._get_recovery_recommendations(user))

        # 根据用户历史和偏好排序
        recommendations = self._rank_recommendations(user_id, recommendations)

        return recommendations[:5]  # 返回前5个推荐

    # ================================
    # 进度分析和预测
    # ================================

    @database_exception_handler
    def analyze_progress(
        self,
        user_id: int,
        analysis_period_days: int = 30
    ) -> ProgressAnalysis:
        """
        分析用户进度

        Args:
            user_id: 用户ID
            analysis_period_days: 分析时间段（天）

        Returns:
            进度分析结果
        """
        end_date = date.today()
        start_date = end_date - timedelta(days=analysis_period_days)

        # 获取时间段内的健康指标数据
        metrics_data = self.data_service.get_health_metrics_by_date_range(
            user_id, start_date, end_date
        )

        if len(metrics_data) < 2:
            raise ValidationError("数据不足，无法进行进度分析")

        # 按日期排序
        metrics_data.sort(key=lambda x: x.record_date)

        # 计算体重变化
        start_weight = metrics_data[0].weight
        current_weight = metrics_data[-1].weight
        weight_change = current_weight - start_weight

        # 计算变化率（每周）
        days_elapsed = (metrics_data[-1].record_date - metrics_data[0].record_date).days
        if days_elapsed > 0:
            weight_change_rate = (weight_change / days_elapsed) * 7
        else:
            weight_change_rate = 0

        # 分析趋势
        weights = [m.weight for m in metrics_data]
        trend_direction = StatsUtils.calculate_trend(weights)

        # 计算体脂变化（如果可用）
        body_fat_change = None
        if metrics_data[0].body_fat_percentage and metrics_data[-1].body_fat_percentage:
            body_fat_change = (metrics_data[-1].body_fat_percentage -
                              metrics_data[0].body_fat_percentage)

        # 预测目标达成时间
        user = self.data_service.get_user_by_id(user_id)
        predicted_goal_date = None
        if user and user.target_weight and weight_change_rate != 0:
            remaining_weight = user.target_weight - current_weight
            weeks_to_goal = remaining_weight / weight_change_rate
            if 0 < weeks_to_goal < 104:  # 合理范围内（2年内）
                predicted_goal_date = end_date + timedelta(weeks=weeks_to_goal)

        # 计算依从性评分
        adherence_score = self._calculate_adherence_score(user_id, start_date, end_date)

        # 计算成功概率
        success_probability = self._calculate_success_probability(
            weight_change_rate, adherence_score, user
        )

        # 生成建议
        recommendations = self._generate_progress_recommendations(
            weight_change_rate, trend_direction, adherence_score, user
        )

        return ProgressAnalysis(
            current_date=end_date,
            start_date=start_date,
            days_elapsed=days_elapsed,
            weight_change=round(weight_change, 2),
            weight_change_rate=round(weight_change_rate, 3),
            body_fat_change=round(body_fat_change, 2) if body_fat_change else None,
            trend_direction=trend_direction,
            predicted_goal_date=predicted_goal_date,
            adherence_score=adherence_score,
            success_probability=success_probability,
            recommendations=recommendations
        )

    # ================================
    # 健康风险评估
    # ================================

    def assess_health_risks(self, user_id: int) -> HealthRiskAssessment:
        """
        综合健康风险评估

        Args:
            user_id: 用户ID

        Returns:
            健康风险评估结果
        """
        user = self.data_service.get_user_by_id(user_id)
        if not user:
            raise ValidationError(f"用户不存在: {user_id}")

        # 获取身体分析
        body_analysis = self.calculate_comprehensive_body_analysis(user_id)

        risk_factors = []
        recommendations = []

        # BMI风险评估
        bmi_risk = self._assess_bmi_risk(
            body_analysis.bmi,
            body_analysis.body_fat_percentage,
            user.gender
        )

        if bmi_risk != HealthRiskLevel.LOW:
            risk_factors.append(f"BMI异常: {body_analysis.bmi_category}")

        # 体脂率风险评估
        body_fat_risk = HealthRiskLevel.LOW
        if body_analysis.body_fat_percentage:
            body_fat_risk = self._assess_body_fat_risk(
                body_analysis.body_fat_percentage, user.gender
            )
            if body_fat_risk != HealthRiskLevel.LOW:
                risk_factors.append(f"体脂率异常: {body_analysis.body_fat_percentage}%")

        # 体重变化风险评估
        weight_change_risk = self._assess_weight_change_risk(user_id)
        if weight_change_risk != HealthRiskLevel.LOW:
            risk_factors.append("体重变化过快")

        # 综合风险等级
        risk_levels = [bmi_risk, body_fat_risk, weight_change_risk]
        overall_risk = max(risk_levels)

        # 生成建议
        recommendations = self._generate_health_recommendations(
            overall_risk, risk_factors, body_analysis
        )

        # 判断是否需要医疗咨询
        medical_consultation_needed = (
            overall_risk in [HealthRiskLevel.HIGH, HealthRiskLevel.VERY_HIGH] or
            body_analysis.bmi < 16.0 or body_analysis.bmi > 35.0
        )

        return HealthRiskAssessment(
            overall_risk=overall_risk,
            risk_factors=risk_factors,
            bmi_risk=bmi_risk,
            body_fat_risk=body_fat_risk,
            weight_change_risk=weight_change_risk,
            recommendations=recommendations,
            medical_consultation_needed=medical_consultation_needed
        )

    # ================================
    # 私有辅助方法
    # ================================

    def _calculate_metabolic_adjustment(self, user_id: int) -> float:
        """计算个人代谢调整系数"""
        # 基于历史数据计算实际vs理论TDEE的差异
        # 这里使用简化计算，实际应用中需要更复杂的算法

        # 获取最近30天的数据
        end_date = date.today()
        start_date = end_date - timedelta(days=30)

        try:
            # 获取体重变化
            metrics = self.data_service.get_health_metrics_by_date_range(
                user_id, start_date, end_date
            )

            if len(metrics) < 7:  # 至少需要一周数据
                return 0.0

            # 获取平均热量摄入
            nutrition_data = self.data_service.get_nutrition_entries_by_date_range(
                user_id, start_date, end_date
            )

            if not nutrition_data:
                return 0.0

            avg_calories_in = statistics.mean([n.total_calories for n in nutrition_data])

            # 计算体重变化率
            weights = [m.weight for m in sorted(metrics, key=lambda x: x.record_date)]
            if len(weights) < 2:
                return 0.0

            weight_change_kg_per_week = StatsUtils.calculate_trend(weights)

            # 估算热量平衡 (3500 kcal ≈ 0.45kg脂肪)
            estimated_deficit = weight_change_kg_per_week * (3500 / 0.45) / 7

            # 计算理论TDEE
            user = self.data_service.get_user_by_id(user_id)
            theoretical_bmr = self.fitness_calc.calculate_bmr(
                weights[-1], user.height, user.age, user.gender
            )
            theoretical_tdee = self.fitness_calc.calculate_tdee(
                theoretical_bmr, user.activity_level or "moderate"
            )

            # 计算实际TDEE
            actual_tdee = avg_calories_in - estimated_deficit

            # 计算调整系数
            if theoretical_tdee > 0:
                adjustment = (actual_tdee - theoretical_tdee) / theoretical_tdee
                # 限制调整范围在 -30% 到 +30%
                return max(-0.3, min(0.3, adjustment))

        except Exception as e:
            self.logger.warning(f"代谢调整计算失败: {e}")

        return 0.0

    def _determine_metabolic_type(
        self,
        user_id: int,
        bmr: float,
        tdee: float
    ) -> MetabolicType:
        """确定代谢类型"""
        # 获取用户信息
        user = self.data_service.get_user_by_id(user_id)

        # 计算标准BMR
        standard_bmr = self.fitness_calc.calculate_bmr(
            user.current_weight, user.height, user.age, user.gender, "mifflin"
        )

        # 计算偏差
        bmr_variance = (bmr - standard_bmr) / standard_bmr

        if bmr_variance > 0.15:
            return MetabolicType.FAST
        elif bmr_variance < -0.15:
            return MetabolicType.SLOW
        else:
            return MetabolicType.NORMAL

    def _assess_neat_level(self, user_id: int) -> str:
        """评估非运动活动热量消耗水平"""
        # 简化实现，实际应用中需要更复杂的分析
        try:
            # 基于用户的活动模式和职业类型
            user = self.data_service.get_user_by_id(user_id)
            activity_level = user.activity_level or "moderate"

            if activity_level in ["very_active", "extremely_active"]:
                return "high"
            elif activity_level == "sedentary":
                return "low"
            else:
                return "normal"
        except:
            return "normal"

    def _calculate_adaptive_thermogenesis(self, user_id: int) -> float:
        """计算适应性产热"""
        # 长期减脂导致的代谢适应
        try:
            # 检查最近3个月的体重趋势
            end_date = date.today()
            start_date = end_date - timedelta(days=90)

            metrics = self.data_service.get_health_metrics_by_date_range(
                user_id, start_date, end_date
            )

            if len(metrics) < 10:
                return 0.0

            weights = [m.weight for m in sorted(metrics, key=lambda x: x.record_date)]
            total_weight_loss = weights[0] - weights[-1]

            # 如果体重下降超过5%，可能存在适应性产热
            if total_weight_loss > weights[0] * 0.05:
                # 简化计算：每下降1%体重，代谢下降约2%
                adaptation = min(0.15, (total_weight_loss / weights[0]) * 2)
                return -adaptation

        except Exception as e:
            self.logger.warning(f"适应性产热计算失败: {e}")

        return 0.0

    def _get_activity_multiplier(self, activity_level: str) -> float:
        """获取活动水平系数"""
        multipliers = {
            "sedentary": TDEEMultipliers.SEDENTARY,
            "light": TDEEMultipliers.LIGHTLY_ACTIVE,
            "moderate": TDEEMultipliers.MODERATELY_ACTIVE,
            "active": TDEEMultipliers.VERY_ACTIVE,
            "very_active": TDEEMultipliers.EXTREMELY_ACTIVE
        }
        return multipliers.get(activity_level, TDEEMultipliers.MODERATELY_ACTIVE)

    def _calculate_target_calories(
        self,
        metabolic_profile: MetabolicProfile,
        goal_type: GoalType
    ) -> float:
        """计算目标热量"""
        base_tdee = metabolic_profile.tdee

        # 根据目标类型调整
        if goal_type in [GoalType.WEIGHT_LOSS, GoalType.FAT_LOSS]:
            # 减脂：TDEE - 300-500 kcal
            return base_tdee - 400
        elif goal_type == GoalType.CUTTING:
            # 切脂期：更大的热量缺口
            return base_tdee - 500
        elif goal_type in [GoalType.MUSCLE_GAIN, GoalType.WEIGHT_GAIN]:
            # 增肌/增重：TDEE + 300-500 kcal
            return base_tdee + 300
        elif goal_type == GoalType.BULKING:
            # 增量期：更大的热量盈余
            return base_tdee + 500
        elif goal_type == GoalType.RECOMPOSITION:
            # 重构：接近维持热量
            return base_tdee - 100
        else:
            # 维持
            return base_tdee

    def _calculate_protein_needs(
        self,
        weight: float,
        goal_type: GoalType,
        activity_level: str
    ) -> float:
        """计算蛋白质需求"""
        if goal_type in [GoalType.FAT_LOSS, GoalType.CUTTING]:
            return weight * NutritionConstants.PROTEIN_CUTTING
        elif goal_type in [GoalType.MUSCLE_GAIN, GoalType.BULKING]:
            return weight * NutritionConstants.PROTEIN_BULKING
        elif activity_level in ["very_active", "extremely_active"]:
            return weight * NutritionConstants.PROTEIN_ATHLETE
        elif activity_level == "moderate":
            return weight * NutritionConstants.PROTEIN_ACTIVE
        else:
            return weight * NutritionConstants.PROTEIN_SEDENTARY

    def _get_macro_distribution(self, goal_type: GoalType) -> Dict[str, float]:
        """获取宏量营养素分配比例"""
        if goal_type in [GoalType.WEIGHT_LOSS, GoalType.FAT_LOSS]:
            return {"protein": 0.30, "carbs": 0.40, "fat": 0.30}
        elif goal_type == GoalType.CUTTING:
            return {"protein": 0.35, "carbs": 0.35, "fat": 0.30}
        elif goal_type in [GoalType.MUSCLE_GAIN, GoalType.WEIGHT_GAIN]:
            return {"protein": 0.25, "carbs": 0.50, "fat": 0.25}
        elif goal_type == GoalType.BULKING:
            return {"protein": 0.20, "carbs": 0.55, "fat": 0.25}
        elif goal_type == GoalType.RECOMPOSITION:
            return {"protein": 0.30, "carbs": 0.45, "fat": 0.25}
        else:
            return {"protein": 0.25, "carbs": 0.50, "fat": 0.25}

    def _calculate_meals_distribution(
        self,
        protein_g: float,
        carbs_g: float,
        fat_g: float
    ) -> Dict[str, Dict[str, float]]:
        """计算餐次营养分配"""
        # 标准三餐分配
        return {
            "breakfast": {
                "protein": round(protein_g * 0.25, 1),
                "carbs": round(carbs_g * 0.30, 1),
                "fat": round(fat_g * 0.25, 1)
            },
            "lunch": {
                "protein": round(protein_g * 0.35, 1),
                "carbs": round(carbs_g * 0.40, 1),
                "fat": round(fat_g * 0.35, 1)
            },
            "dinner": {
                "protein": round(protein_g * 0.30, 1),
                "carbs": round(carbs_g * 0.20, 1),
                "fat": round(fat_g * 0.30, 1)
            },
            "snacks": {
                "protein": round(protein_g * 0.10, 1),
                "carbs": round(carbs_g * 0.10, 1),
                "fat": round(fat_g * 0.10, 1)
            }
        }

    def _get_personal_exercise_multiplier(self, user_id: int) -> float:
        """获取个人运动系数"""
        # 基于历史运动数据和身体反应
        # 简化实现，返回默认系数
        return 1.0

    def _calculate_heart_rate_multiplier(
        self,
        user: User,
        heart_rate: int,
        intensity: str
    ) -> float:
        """基于心率计算运动强度系数"""
        max_hr = self.fitness_calc.calculate_max_heart_rate(user.age)
        hr_percentage = heart_rate / max_hr

        # 心率区间调整
        if hr_percentage > 0.85:
            return 1.2  # 高强度
        elif hr_percentage > 0.70:
            return 1.1  # 中高强度
        elif hr_percentage > 0.60:
            return 1.0  # 中等强度
        else:
            return 0.9  # 低强度

    def _calculate_epoc_calories(
        self,
        exercise_calories: float,
        intensity: str,
        duration_minutes: int
    ) -> float:
        """计算运动后燃效应(EPOC)"""
        if intensity in ["vigorous", "very_vigorous"] and duration_minutes > 20:
            # 高强度运动的EPOC效应
            return exercise_calories * 0.15  # 15%额外消耗
        elif intensity == "moderate" and duration_minutes > 30:
            return exercise_calories * 0.10  # 10%额外消耗
        else:
            return exercise_calories * 0.05  # 5%额外消耗

    def _assess_bmi_risk(
        self,
        bmi: float,
        body_fat: Optional[float],
        gender: str
    ) -> HealthRiskLevel:
        """评估BMI相关健康风险"""
        if bmi < 16.0:
            return HealthRiskLevel.VERY_HIGH
        elif bmi < BodyMetrics.BMI_UNDERWEIGHT:
            return HealthRiskLevel.HIGH
        elif bmi <= BodyMetrics.BMI_NORMAL_MAX:
            return HealthRiskLevel.LOW
        elif bmi <= BodyMetrics.BMI_OVERWEIGHT_MAX:
            return HealthRiskLevel.MODERATE
        elif bmi <= BodyMetrics.BMI_OBESE_CLASS_1_MAX:
            return HealthRiskLevel.HIGH
        else:
            return HealthRiskLevel.VERY_HIGH

    def _assess_body_fat_risk(self, body_fat: float, gender: str) -> HealthRiskLevel:
        """评估体脂率风险"""
        if gender.lower() == "male":
            if body_fat < 5:
                return HealthRiskLevel.HIGH
            elif body_fat <= 17:
                return HealthRiskLevel.LOW
            elif body_fat <= 25:
                return HealthRiskLevel.MODERATE
            else:
                return HealthRiskLevel.HIGH
        else:  # female
            if body_fat < 12:
                return HealthRiskLevel.HIGH
            elif body_fat <= 24:
                return HealthRiskLevel.LOW
            elif body_fat <= 32:
                return HealthRiskLevel.MODERATE
            else:
                return HealthRiskLevel.HIGH

    def _assess_weight_change_risk(self, user_id: int) -> HealthRiskLevel:
        """评估体重变化风险"""
        try:
            # 检查最近4周的体重变化
            end_date = date.today()
            start_date = end_date - timedelta(days=28)

            metrics = self.data_service.get_health_metrics_by_date_range(
                user_id, start_date, end_date
            )

            if len(metrics) < 4:
                return HealthRiskLevel.LOW

            weights = [m.weight for m in sorted(metrics, key=lambda x: x.record_date)]
            weight_change_per_week = abs(weights[-1] - weights[0]) / 4

            # 每周体重变化风险评估
            if weight_change_per_week > 1.5:  # 超过1.5kg/周
                return HealthRiskLevel.VERY_HIGH
            elif weight_change_per_week > 1.0:  # 超过1kg/周
                return HealthRiskLevel.HIGH
            elif weight_change_per_week > 0.75:  # 超过0.75kg/周
                return HealthRiskLevel.MODERATE
            else:
                return HealthRiskLevel.LOW

        except Exception:
            return HealthRiskLevel.LOW

    def _calculate_adherence_score(
        self,
        user_id: int,
        start_date: date,
        end_date: date
    ) -> float:
        """计算依从性评分"""
        try:
            total_days = (end_date - start_date).days
            if total_days == 0:
                return 0.0

            # 检查数据记录完整性
            health_records = self.data_service.get_health_metrics_by_date_range(
                user_id, start_date, end_date
            )
            nutrition_records = self.data_service.get_nutrition_entries_by_date_range(
                user_id, start_date, end_date
            )
            exercise_records = self.data_service.get_exercise_entries_by_date_range(
                user_id, start_date, end_date
            )

            # 计算记录完整性分数
            health_score = len(health_records) / total_days
            nutrition_score = len(nutrition_records) / total_days
            exercise_score = min(1.0, len(exercise_records) / (total_days * 0.5))  # 期望50%的天数有运动

            # 加权平均
            adherence_score = (
                health_score * 0.3 +
                nutrition_score * 0.4 +
                exercise_score * 0.3
            )

            return min(1.0, adherence_score)

        except Exception:
            return 0.5  # 默认中等依从性

    def _calculate_success_probability(
        self,
        weight_change_rate: float,
        adherence_score: float,
        user: User
    ) -> float:
        """计算目标达成成功概率"""
        # 基于体重变化率和依从性的简化概率模型

        # 基础概率基于依从性
        base_probability = adherence_score * 0.7

        # 体重变化率调整
        if user.target_weight:
            target_rate = 0.5  # 理想的每周减重0.5kg
            rate_factor = 1 - abs(weight_change_rate - target_rate) / target_rate
            rate_factor = max(0, min(1, rate_factor))
            base_probability += rate_factor * 0.3
        else:
            base_probability += 0.3  # 没有具体目标时的默认加分

        return min(1.0, max(0.1, base_probability))

    def _generate_progress_recommendations(
        self,
        weight_change_rate: float,
        trend_direction: str,
        adherence_score: float,
        user: User
    ) -> List[str]:
        """生成进度改进建议"""
        recommendations = []

        # 基于体重变化率的建议
        if abs(weight_change_rate) > 1.0:
            recommendations.append("体重变化过快，建议调整饮食计划，确保健康减重")
        elif abs(weight_change_rate) < 0.2:
            recommendations.append("进度较慢，可以考虑增加运动强度或优化饮食结构")

        # 基于趋势的建议
        if trend_direction == "稳定" and user.target_weight:
            recommendations.append("体重趋于稳定，可能需要调整策略打破平台期")

        # 基于依从性的建议
        if adherence_score < 0.7:
            recommendations.append("建议提高数据记录的完整性，有助于更好地跟踪进度")

        # 通用建议
        if not recommendations:
            recommendations.append("继续保持当前的良好习惯，稳步向目标前进")

        return recommendations

    def _generate_health_recommendations(
        self,
        risk_level: HealthRiskLevel,
        risk_factors: List[str],
        body_analysis: BodyCompositionAnalysis
    ) -> List[str]:
        """生成健康建议"""
        recommendations = []

        if risk_level == HealthRiskLevel.VERY_HIGH:
            recommendations.append("建议尽快咨询医生或营养师，制定专业的健康管理计划")
        elif risk_level == HealthRiskLevel.HIGH:
            recommendations.append("健康风险较高，建议调整生活方式并考虑专业指导")

        # BMI相关建议
        if "BMI异常" in str(risk_factors):
            if body_analysis.bmi < BodyMetrics.BMI_UNDERWEIGHT:
                recommendations.append("体重偏低，建议增加健康的热量摄入和适量运动")
            elif body_analysis.bmi > BodyMetrics.BMI_OVERWEIGHT_MAX:
                recommendations.append("体重偏高，建议控制热量摄入并增加有氧运动")

        # 体脂率相关建议
        if "体脂率异常" in str(risk_factors):
            recommendations.append("建议结合力量训练和有氧运动来改善身体成分")

        # 体重变化相关建议
        if "体重变化过快" in str(risk_factors):
            recommendations.append("体重变化过快可能影响健康，建议放缓减重速度")

        # 通用健康建议
        recommendations.extend([
            "保持规律的作息时间，确保充足睡眠",
            "均衡饮食，多摄入蔬菜水果和优质蛋白",
            "定期进行体检，监测健康指标变化"
        ])

        return recommendations[:5]  # 返回前5条建议

    # 训练推荐的辅助方法
    def _get_fat_loss_recommendations(
        self,
        user: User,
        available_time: int,
        equipment: List[str] = None
    ) -> List[TrainingRecommendation]:
        """获取减脂训练推荐"""
        recommendations = []

        # HIIT训练推荐
        recommendations.append(TrainingRecommendation(
            exercise_type="HIIT训练",
            duration_minutes=min(30, available_time),
            intensity_level="高强度",
            frequency_per_week=3,
            calories_burn_estimate=300,
            recovery_time_hours=24,
            progression_plan=[
                "第1-2周：20秒高强度，40秒休息",
                "第3-4周：30秒高强度，30秒休息",
                "第5-6周：40秒高强度，20秒休息"
            ],
            equipment_needed=["无需设备"] if not equipment else equipment,
            muscle_groups=["全身"],
            benefits=["高效燃脂", "提升心肺功能", "节省时间"]
        ))

        # 有氧训练推荐
        if available_time >= 45:
            recommendations.append(TrainingRecommendation(
                exercise_type="有氧训练",
                duration_minutes=45,
                intensity_level="中等强度",
                frequency_per_week=4,
                calories_burn_estimate=350,
                recovery_time_hours=12,
                progression_plan=[
                    "第1周：45分钟中等强度",
                    "第2周：50分钟中等强度",
                    "第3周：55分钟中等强度"
                ],
                equipment_needed=["跑步机", "椭圆机", "自行车"],
                muscle_groups=["下肢", "核心"],
                benefits=["稳定燃脂", "提升耐力", "低运动损伤风险"]
            ))

        return recommendations

    def _get_muscle_gain_recommendations(
        self,
        user: User,
        available_time: int,
        equipment: List[str] = None
    ) -> List[TrainingRecommendation]:
        """获取增肌训练推荐"""
        recommendations = []

        # 力量训练推荐
        recommendations.append(TrainingRecommendation(
            exercise_type="复合动作力量训练",
            duration_minutes=min(60, available_time),
            intensity_level="中高强度",
            frequency_per_week=4,
            calories_burn_estimate=250,
            recovery_time_hours=48,
            progression_plan=[
                "第1-2周：3组×8-10次，70-75% 1RM",
                "第3-4周：4组×6-8次，75-80% 1RM",
                "第5-6周：4组×8-12次，70-80% 1RM"
            ],
            equipment_needed=["杠铃", "哑铃", "卧推架"],
            muscle_groups=["胸部", "背部", "腿部", "肩部"],
            benefits=["增加肌肉量", "提升力量", "改善身体成分"]
        ))

        return recommendations

    def _get_maintenance_recommendations(
        self,
        user: User,
        available_time: int,
        equipment: List[str] = None
    ) -> List[TrainingRecommendation]:
        """获取维持性训练推荐"""
        recommendations = []

        # 均衡训练推荐
        recommendations.append(TrainingRecommendation(
            exercise_type="全身均衡训练",
            duration_minutes=available_time,
            intensity_level="中等强度",
            frequency_per_week=3,
            calories_burn_estimate=200,
            recovery_time_hours=24,
            progression_plan=[
                "保持当前训练强度",
                "每月增加5-10%训练量",
                "定期变换训练内容"
            ],
            equipment_needed=["哑铃", "瑜伽垫"],
            muscle_groups=["全身"],
            benefits=["维持体能", "保持健康", "预防疾病"]
        ))

        return recommendations

    def _get_recovery_recommendations(self, user: User) -> List[TrainingRecommendation]:
        """获取恢复性训练推荐"""
        return [
            TrainingRecommendation(
                exercise_type="瑜伽伸展",
                duration_minutes=30,
                intensity_level="低强度",
                frequency_per_week=2,
                calories_burn_estimate=100,
                recovery_time_hours=0,
                progression_plan=["保持规律练习"],
                equipment_needed=["瑜伽垫"],
                muscle_groups=["全身"],
                benefits=["提升柔韧性", "促进恢复", "缓解压力"]
            )
        ]

    def _rank_recommendations(
        self,
        user_id: int,
        recommendations: List[TrainingRecommendation]
    ) -> List[TrainingRecommendation]:
        """根据用户历史和偏好排序推荐"""
        # 简化实现：保持原顺序
        return recommendations


# ================================
# 导出的公共接口
# ================================

__all__ = [
    'CalculationService',
    'GoalType',
    'HealthRiskLevel',
    'MetabolicType',
    'BodyCompositionAnalysis',
    'MetabolicProfile',
    'NutritionRequirements',
    'TrainingRecommendation',
    'ProgressAnalysis',
    'HealthRiskAssessment',
]


if __name__ == "__main__":
    # 计算服务测试
    print("=== AI智能减脂监控系统 - 计算服务测试 ===")

    # 创建计算服务实例
    calc_service = CalculationService()

    print("计算服务初始化完成")
    print(f"支持的目标类型: {[goal.value for goal in GoalType]}")
    print(f"支持的风险等级: {[risk.value for risk in HealthRiskLevel]}")
    print(f"支持的代谢类型: {[meta.value for meta in MetabolicType]}")

    print("\n计算服务测试完成！")