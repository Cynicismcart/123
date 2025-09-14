"""
AI智能减脂监控系统 - 营养分析服务系统
文件位置: src/fitness_tracker/services/nutrition_service.py

功能特性:
- 营养分析和摄入评估服务
- 宏量营养素智能分配算法
- 微量营养素缺乏分析
- 营养目标智能调整
- 食物搜索和营养数据库
- 膳食计划生成和优化
- 营养时机分析（餐前后、训练前后）
- 水分摄入跟踪和提醒
- 营养素相互作用分析
- 个性化营养建议生成
- 营养数据可视化处理
- 营养习惯分析和改善建议
"""

import logging
import json
import math
import statistics
from datetime import datetime, date, timedelta
from typing import Dict, List, Tuple, Optional, Any, Union, Set
from dataclasses import dataclass, asdict
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict, Counter
from enum import Enum
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

# 第三方库
try:
    import pandas as pd
    import numpy as np
    from sqlalchemy import and_, or_, func, text
    from sqlalchemy.orm import Session
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
except ImportError as e:
    print(f"Warning: Some dependencies not available: {e}")

# 导入项目模块
try:
    from ..core import (
        settings, NutritionConstants, ValidationRules, ErrorCode,
        FitnessCalculator, DataFormatter, DateTimeUtils, StatsUtils,
        CacheUtils, UXUtils, ValidationError, DatabaseError,
        exception_handler, validation_exception_handler
    )
    from ..models import (
        DatabaseManager, User, NutritionEntry, HealthMetric,
        ExerciseSession, get_db_session
    )
    from .calculation_service import CalculationService
    from .data_service import DataService
except ImportError:
    # 开发时的相对导入
    print("Using relative imports for development")


# ================================
# 营养相关枚举和数据结构
# ================================

class NutrientType(Enum):
    """营养素类型"""
    MACRONUTRIENT = "macro"      # 宏量营养素
    MICRONUTRIENT = "micro"      # 微量营养素
    VITAMIN = "vitamin"          # 维生素
    MINERAL = "mineral"          # 矿物质
    AMINO_ACID = "amino_acid"    # 氨基酸
    FATTY_ACID = "fatty_acid"    # 脂肪酸


class MealTiming(Enum):
    """用餐时机"""
    BREAKFAST = "breakfast"
    MORNING_SNACK = "morning_snack"
    LUNCH = "lunch"
    AFTERNOON_SNACK = "afternoon_snack"
    DINNER = "dinner"
    EVENING_SNACK = "evening_snack"
    PRE_WORKOUT = "pre_workout"
    POST_WORKOUT = "post_workout"
    BEFORE_SLEEP = "before_sleep"


class NutritionGoal(Enum):
    """营养目标"""
    WEIGHT_LOSS = "weight_loss"
    WEIGHT_GAIN = "weight_gain"
    MUSCLE_GAIN = "muscle_gain"
    MAINTENANCE = "maintenance"
    PERFORMANCE = "performance"
    HEALTH = "health"


class FoodCategory(Enum):
    """食物分类"""
    PROTEIN = "protein"
    CARBOHYDRATE = "carbohydrate"
    FAT = "fat"
    VEGETABLE = "vegetable"
    FRUIT = "fruit"
    DAIRY = "dairy"
    GRAIN = "grain"
    NUT_SEED = "nut_seed"
    BEVERAGE = "beverage"
    SUPPLEMENT = "supplement"


@dataclass
class NutrientInfo:
    """营养素信息"""
    name: str
    type: NutrientType
    unit: str
    dri: Optional[float]  # 膳食参考摄入量
    ul: Optional[float]   # 最高耐受摄入量
    function: str
    deficiency_symptoms: List[str]
    excess_symptoms: List[str]
    good_sources: List[str]
    interactions: List[str]


@dataclass
class FoodItem:
    """食物条目"""
    id: str
    name: str
    category: FoodCategory
    calories_per_100g: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    sugar_g: float
    sodium_mg: float
    micronutrients: Dict[str, float]
    glycemic_index: Optional[int]
    allergens: List[str]
    tags: List[str]


@dataclass
class MealPlan:
    """膳食计划"""
    date: date
    meals: Dict[MealTiming, List[Dict[str, Any]]]
    total_nutrition: Dict[str, float]
    target_nutrition: Dict[str, float]
    adherence_score: float
    notes: Optional[str] = None


@dataclass
class NutritionAnalysis:
    """营养分析结果"""
    date_range: Tuple[date, date]
    total_days: int
    avg_daily_nutrition: Dict[str, float]
    nutrition_trends: Dict[str, List[float]]
    deficiencies: List[str]
    excesses: List[str]
    recommendations: List[str]
    adherence_score: float
    meal_timing_analysis: Dict[str, Any]
    hydration_analysis: Dict[str, Any]


@dataclass
class NutritionRecommendation:
    """营养建议"""
    category: str
    priority: int  # 1-5, 1最高
    title: str
    description: str
    specific_actions: List[str]
    expected_benefit: str
    timeline: str
    evidence_level: str


# ================================
# 营养数据库类
# ================================

class NutritionDatabase:
    """营养数据库管理"""

    def __init__(self):
        self.logger = logging.getLogger(__name__ + ".NutritionDatabase")
        self._food_items: Dict[str, FoodItem] = {}
        self._nutrient_info: Dict[str, NutrientInfo] = {}
        self._loaded = False
        self._lock = threading.RLock()

        # 初始化营养素信息
        self._initialize_nutrient_database()

        # 初始化食物数据库
        self._initialize_food_database()

    def _initialize_nutrient_database(self):
        """初始化营养素数据库"""
        nutrients = {
            # 宏量营养素
            "protein": NutrientInfo(
                name="蛋白质",
                type=NutrientType.MACRONUTRIENT,
                unit="g",
                dri=1.2,  # g/kg体重
                ul=None,
                function="肌肉合成、免疫功能、酶和激素生产",
                deficiency_symptoms=["肌肉流失", "免疫力下降", "伤口愈合慢"],
                excess_symptoms=["肾脏负担", "钙流失", "脱水"],
                good_sources=["瘦肉", "鱼类", "蛋类", "豆类", "乳制品"],
                interactions=["与维生素B6协同", "需要维生素C辅助胶原蛋白合成"]
            ),

            "carbohydrate": NutrientInfo(
                name="碳水化合物",
                type=NutrientType.MACRONUTRIENT,
                unit="g",
                dri=130.0,  # 最低需求
                ul=None,
                function="主要能量来源、大脑燃料、肌糖原储存",
                deficiency_symptoms=["疲劳", "注意力不集中", "低血糖"],
                excess_symptoms=["体重增加", "血糖波动", "脂肪储存"],
                good_sources=["全谷物", "水果", "蔬菜", "豆类"],
                interactions=["与B族维生素协同代谢"]
            ),

            "fat": NutrientInfo(
                name="脂肪",
                type=NutrientType.MACRONUTRIENT,
                unit="g",
                dri=0.8,  # g/kg体重最低
                ul=None,
                function="细胞膜构成、激素合成、脂溶性维生素吸收",
                deficiency_symptoms=["皮肤干燥", "激素失调", "维生素缺乏"],
                excess_symptoms=["体重增加", "心血管疾病风险"],
                good_sources=["坚果", "橄榄油", "鱼油", "鳄梨"],
                interactions=["帮助脂溶性维生素A、D、E、K吸收"]
            ),

            # 维生素
            "vitamin_d": NutrientInfo(
                name="维生素D",
                type=NutrientType.VITAMIN,
                unit="IU",
                dri=600.0,
                ul=4000.0,
                function="钙磷吸收、骨骼健康、免疫调节",
                deficiency_symptoms=["骨质疏松", "肌肉无力", "免疫力差"],
                excess_symptoms=["高钙血症", "肾结石"],
                good_sources=["日晒", "鱼肝油", "强化食品"],
                interactions=["促进钙磷吸收", "与维生素K协同"]
            ),

            "vitamin_b12": NutrientInfo(
                name="维生素B12",
                type=NutrientType.VITAMIN,
                unit="mcg",
                dri=2.4,
                ul=None,
                function="DNA合成、神经功能、红细胞形成",
                deficiency_symptoms=["贫血", "神经损伤", "疲劳"],
                excess_symptoms=["罕见"],
                good_sources=["肉类", "鱼类", "蛋类", "乳制品"],
                interactions=["与叶酸协同", "需要内因子吸收"]
            ),

            # 矿物质
            "iron": NutrientInfo(
                name="铁",
                type=NutrientType.MINERAL,
                unit="mg",
                dri=8.0,  # 成年男性
                ul=45.0,
                function="氧气运输、能量代谢、免疫功能",
                deficiency_symptoms=["贫血", "疲劳", "注意力差"],
                excess_symptoms=["铁中毒", "器官损害"],
                good_sources=["红肉", "菠菜", "豆类", "坚果"],
                interactions=["维生素C促进吸收", "钙抑制吸收"]
            ),

            "calcium": NutrientInfo(
                name="钙",
                type=NutrientType.MINERAL,
                unit="mg",
                dri=1000.0,
                ul=2500.0,
                function="骨骼健康、肌肉收缩、神经传导",
                deficiency_symptoms=["骨质疏松", "肌肉痉挛"],
                excess_symptoms=["肾结石", "便秘", "铁锌吸收受阻"],
                good_sources=["乳制品", "绿叶蔬菜", "芝麻"],
                interactions=["维生素D促进吸收", "草酸抑制吸收"]
            ),
        }

        with self._lock:
            self._nutrient_info = nutrients
            self.logger.info(f"营养素数据库初始化完成，包含 {len(nutrients)} 种营养素")

    def _initialize_food_database(self):
        """初始化食物数据库"""
        # 这里可以从文件或API加载更完整的食物数据库
        foods = {
            "chicken_breast": FoodItem(
                id="chicken_breast",
                name="鸡胸肉",
                category=FoodCategory.PROTEIN,
                calories_per_100g=165,
                protein_g=31.0,
                carbs_g=0.0,
                fat_g=3.6,
                fiber_g=0.0,
                sugar_g=0.0,
                sodium_mg=74,
                micronutrients={
                    "vitamin_b6": 1.0,
                    "niacin": 14.8,
                    "phosphorus": 228,
                    "selenium": 27.6
                },
                glycemic_index=0,
                allergens=[],
                tags=["lean_protein", "low_fat", "high_protein"]
            ),

            "brown_rice": FoodItem(
                id="brown_rice",
                name="糙米饭",
                category=FoodCategory.CARBOHYDRATE,
                calories_per_100g=111,
                protein_g=2.6,
                carbs_g=23.0,
                fat_g=0.9,
                fiber_g=1.8,
                sugar_g=0.4,
                sodium_mg=5,
                micronutrients={
                    "magnesium": 43,
                    "manganese": 1.1,
                    "selenium": 10,
                    "thiamine": 0.1
                },
                glycemic_index=68,
                allergens=[],
                tags=["complex_carb", "whole_grain", "fiber"]
            ),

            "avocado": FoodItem(
                id="avocado",
                name="鳄梨",
                category=FoodCategory.FAT,
                calories_per_100g=160,
                protein_g=2.0,
                carbs_g=8.5,
                fat_g=14.7,
                fiber_g=6.7,
                sugar_g=0.7,
                sodium_mg=7,
                micronutrients={
                    "potassium": 485,
                    "folate": 81,
                    "vitamin_k": 21,
                    "vitamin_e": 2.1
                },
                glycemic_index=15,
                allergens=[],
                tags=["healthy_fat", "monounsaturated", "fiber"]
            ),

            "spinach": FoodItem(
                id="spinach",
                name="菠菜",
                category=FoodCategory.VEGETABLE,
                calories_per_100g=23,
                protein_g=2.9,
                carbs_g=3.6,
                fat_g=0.4,
                fiber_g=2.2,
                sugar_g=0.4,
                sodium_mg=79,
                micronutrients={
                    "iron": 2.7,
                    "folate": 194,
                    "vitamin_k": 483,
                    "vitamin_a": 469
                },
                glycemic_index=15,
                allergens=[],
                tags=["leafy_green", "low_calorie", "nutrient_dense"]
            ),

            "salmon": FoodItem(
                id="salmon",
                name="三文鱼",
                category=FoodCategory.PROTEIN,
                calories_per_100g=208,
                protein_g=25.4,
                carbs_g=0.0,
                fat_g=12.4,
                fiber_g=0.0,
                sugar_g=0.0,
                sodium_mg=59,
                micronutrients={
                    "omega_3": 2.3,
                    "vitamin_d": 360,
                    "vitamin_b12": 3.2,
                    "selenium": 36.5
                },
                glycemic_index=0,
                allergens=["fish"],
                tags=["omega_3", "high_protein", "healthy_fat"]
            )
        }

        with self._lock:
            self._food_items = foods
            self._loaded = True
            self.logger.info(f"食物数据库初始化完成，包含 {len(foods)} 种食物")

    def search_foods(
        self,
        query: str,
        category: Optional[FoodCategory] = None,
        limit: int = 20
    ) -> List[FoodItem]:
        """
        搜索食物

        Args:
            query: 搜索关键词
            category: 食物分类筛选
            limit: 返回数量限制

        Returns:
            匹配的食物列表
        """
        with self._lock:
            results = []
            query_lower = query.lower()

            for food in self._food_items.values():
                # 检查分类筛选
                if category and food.category != category:
                    continue

                # 搜索匹配
                if (query_lower in food.name.lower() or
                    any(query_lower in tag for tag in food.tags)):
                    results.append(food)

                if len(results) >= limit:
                    break

            return results

    def get_food_by_id(self, food_id: str) -> Optional[FoodItem]:
        """根据ID获取食物信息"""
        with self._lock:
            return self._food_items.get(food_id)

    def get_nutrient_info(self, nutrient: str) -> Optional[NutrientInfo]:
        """获取营养素信息"""
        with self._lock:
            return self._nutrient_info.get(nutrient)

    def add_custom_food(self, food: FoodItem):
        """添加自定义食物"""
        with self._lock:
            self._food_items[food.id] = food
            self.logger.info(f"添加自定义食物: {food.name}")


# ================================
# 营养分析服务主类
# ================================

class NutritionService:
    """营养分析服务"""

    def __init__(self):
        self.logger = logging.getLogger(__name__ + ".NutritionService")
        self.db_manager = DatabaseManager()
        self.calculation_service = CalculationService()
        self.data_service = DataService()
        self.nutrition_db = NutritionDatabase()

        # 缓存配置
        self.cache_ttl = 1800  # 30分钟缓存

        # 线程池用于并发计算
        self.executor = ThreadPoolExecutor(max_workers=4)

        self.logger.info("营养分析服务初始化完成")

    # ================================
    # 营养摄入分析
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    @CacheUtils.cached(ttl=1800)  # 30分钟缓存
    def analyze_daily_nutrition(
        self,
        user_id: int,
        target_date: date
    ) -> Dict[str, Any]:
        """
        分析单日营养摄入

        Args:
            user_id: 用户ID
            target_date: 目标日期

        Returns:
            营养分析结果
        """
        with get_db_session() as session:
            # 获取当日营养记录
            nutrition_entries = session.query(NutritionEntry).filter(
                and_(
                    NutritionEntry.user_id == user_id,
                    func.date(NutritionEntry.recorded_at) == target_date
                )
            ).all()

            if not nutrition_entries:
                return {
                    "date": target_date,
                    "total_entries": 0,
                    "nutrition_summary": {},
                    "meal_breakdown": {},
                    "recommendations": [],
                    "adherence_score": 0.0
                }

            # 计算营养素总和
            nutrition_totals = {
                "calories": 0.0,
                "protein_g": 0.0,
                "carbs_g": 0.0,
                "fat_g": 0.0,
                "fiber_g": 0.0,
                "sugar_g": 0.0,
                "sodium_mg": 0.0,
                "water_ml": 0.0
            }

            # 按餐次分组
            meals_breakdown = defaultdict(lambda: {
                "entries": [],
                "nutrition": nutrition_totals.copy()
            })

            for entry in nutrition_entries:
                # 累计总营养
                nutrition_totals["calories"] += entry.calories or 0
                nutrition_totals["protein_g"] += entry.protein_g or 0
                nutrition_totals["carbs_g"] += entry.carbs_g or 0
                nutrition_totals["fat_g"] += entry.fat_g or 0
                nutrition_totals["fiber_g"] += entry.fiber_g or 0
                nutrition_totals["sugar_g"] += entry.sugar_g or 0
                nutrition_totals["sodium_mg"] += entry.sodium_mg or 0
                nutrition_totals["water_ml"] += entry.water_ml or 0

                # 按餐次累计
                meal_time = entry.meal_type or "unknown"
                meals_breakdown[meal_time]["entries"].append({
                    "food_name": entry.food_name,
                    "quantity": entry.quantity,
                    "unit": entry.unit,
                    "calories": entry.calories
                })

                meals_breakdown[meal_time]["nutrition"]["calories"] += entry.calories or 0
                meals_breakdown[meal_time]["nutrition"]["protein_g"] += entry.protein_g or 0
                meals_breakdown[meal_time]["nutrition"]["carbs_g"] += entry.carbs_g or 0
                meals_breakdown[meal_time]["nutrition"]["fat_g"] += entry.fat_g or 0

            # 获取用户目标
            user_targets = self._get_user_nutrition_targets(session, user_id)

            # 计算达标情况
            adherence_scores = {}
            for nutrient, target in user_targets.items():
                if target > 0:
                    actual = nutrition_totals.get(nutrient, 0)
                    # 计算达标率（80%-120%为满分）
                    if 0.8 * target <= actual <= 1.2 * target:
                        score = 100.0
                    elif actual < 0.8 * target:
                        score = (actual / target) * 100 / 0.8
                    else:
                        score = max(0, 100 - ((actual / target - 1.2) * 100))
                    adherence_scores[nutrient] = min(100.0, max(0.0, score))

            overall_adherence = statistics.mean(adherence_scores.values()) if adherence_scores else 0.0

            # 生成建议
            recommendations = self._generate_daily_recommendations(
                nutrition_totals, user_targets, target_date
            )

            return {
                "date": target_date,
                "total_entries": len(nutrition_entries),
                "nutrition_summary": nutrition_totals,
                "nutrition_targets": user_targets,
                "meal_breakdown": dict(meals_breakdown),
                "adherence_scores": adherence_scores,
                "overall_adherence": round(overall_adherence, 1),
                "recommendations": recommendations,
                "macro_distribution": self._calculate_macro_distribution(nutrition_totals),
                "timing_analysis": self._analyze_meal_timing(nutrition_entries)
            }

    @exception_handler(exceptions=Exception, reraise=True)
    def analyze_nutrition_trends(
        self,
        user_id: int,
        start_date: date,
        end_date: date
    ) -> NutritionAnalysis:
        """
        分析营养摄入趋势

        Args:
            user_id: 用户ID
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            营养分析结果
        """
        with get_db_session() as session:
            # 获取期间内的营养记录
            nutrition_entries = session.query(NutritionEntry).filter(
                and_(
                    NutritionEntry.user_id == user_id,
                    func.date(NutritionEntry.recorded_at) >= start_date,
                    func.date(NutritionEntry.recorded_at) <= end_date
                )
            ).order_by(NutritionEntry.recorded_at).all()

            if not nutrition_entries:
                return self._create_empty_analysis(start_date, end_date)

            # 按日期分组计算
            daily_nutrition = defaultdict(lambda: {
                "calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0,
                "fiber_g": 0.0, "sugar_g": 0.0, "sodium_mg": 0.0, "water_ml": 0.0
            })

            for entry in nutrition_entries:
                entry_date = entry.recorded_at.date()
                daily_nutrition[entry_date]["calories"] += entry.calories or 0
                daily_nutrition[entry_date]["protein_g"] += entry.protein_g or 0
                daily_nutrition[entry_date]["carbs_g"] += entry.carbs_g or 0
                daily_nutrition[entry_date]["fat_g"] += entry.fat_g or 0
                daily_nutrition[entry_date]["fiber_g"] += entry.fiber_g or 0
                daily_nutrition[entry_date]["sugar_g"] += entry.sugar_g or 0
                daily_nutrition[entry_date]["sodium_mg"] += entry.sodium_mg or 0
                daily_nutrition[entry_date]["water_ml"] += entry.water_ml or 0

            # 计算平均值和趋势
            daily_values = list(daily_nutrition.values())
            total_days = len(daily_values)

            avg_daily_nutrition = {}
            nutrition_trends = {}

            for nutrient in ["calories", "protein_g", "carbs_g", "fat_g", "fiber_g", "water_ml"]:
                values = [day[nutrient] for day in daily_values]
                avg_daily_nutrition[nutrient] = statistics.mean(values)
                nutrition_trends[nutrient] = values

            # 分析缺乏和过量
            user_targets = self._get_user_nutrition_targets(session, user_id)
            deficiencies, excesses = self._analyze_deficiencies_excesses(
                avg_daily_nutrition, user_targets
            )

            # 生成建议
            recommendations = self._generate_trend_recommendations(
                avg_daily_nutrition, nutrition_trends, user_targets
            )

            # 计算达标率
            adherence_score = self._calculate_overall_adherence(
                avg_daily_nutrition, user_targets
            )

            # 分析用餐时机
            meal_timing_analysis = self._analyze_meal_timing_trends(nutrition_entries)

            # 分析水分摄入
            hydration_analysis = self._analyze_hydration_patterns(daily_nutrition)

            return NutritionAnalysis(
                date_range=(start_date, end_date),
                total_days=total_days,
                avg_daily_nutrition=avg_daily_nutrition,
                nutrition_trends=nutrition_trends,
                deficiencies=deficiencies,
                excesses=excesses,
                recommendations=recommendations,
                adherence_score=adherence_score,
                meal_timing_analysis=meal_timing_analysis,
                hydration_analysis=hydration_analysis
            )

    # ================================
    # 智能营养分配
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    def calculate_optimal_macros(
        self,
        user_id: int,
        goal: NutritionGoal,
        activity_level: str,
        custom_preferences: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """
        计算最优宏量营养素分配

        Args:
            user_id: 用户ID
            goal: 营养目标
            activity_level: 活动水平
            custom_preferences: 自定义偏好

        Returns:
            营养素分配方案
        """
        with get_db_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValidationError("用户不存在")

            # 获取最新的身体指标
            latest_metrics = self.data_service.get_latest_health_metrics(user_id)

            # 计算基础代谢率和TDEE
            calculator = FitnessCalculator()

            bmr = calculator.calculate_bmr(
                weight_kg=latest_metrics.get("weight", user.initial_weight),
                height_cm=user.height,
                age=DateTimeUtils.calculate_age(user.birth_date),
                gender="male" if user.gender == "M" else "female"
            )

            tdee = calculator.calculate_tdee(bmr, activity_level)

            # 根据目标调整热量
            calorie_adjustments = {
                NutritionGoal.WEIGHT_LOSS: -500,    # 减重
                NutritionGoal.WEIGHT_GAIN: +500,    # 增重
                NutritionGoal.MUSCLE_GAIN: +300,    # 增肌
                NutritionGoal.MAINTENANCE: 0,       # 维持
                NutritionGoal.PERFORMANCE: +200,    # 运动表现
                NutritionGoal.HEALTH: 0             # 健康
            }

            target_calories = tdee + calorie_adjustments.get(goal, 0)

            # 蛋白质需求计算
            current_weight = latest_metrics.get("weight", user.initial_weight)

            protein_ratios = {
                NutritionGoal.WEIGHT_LOSS: 2.2,     # g/kg
                NutritionGoal.WEIGHT_GAIN: 1.8,
                NutritionGoal.MUSCLE_GAIN: 2.0,
                NutritionGoal.MAINTENANCE: 1.2,
                NutritionGoal.PERFORMANCE: 1.6,
                NutritionGoal.HEALTH: 1.0
            }

            protein_g = current_weight * protein_ratios.get(goal, 1.2)
            protein_calories = protein_g * NutritionConstants.PROTEIN_KCAL_PER_GRAM

            # 脂肪需求（至少0.3g/kg体重）
            fat_min_g = current_weight * 0.3

            # 根据目标调整宏量营养素比例
            if custom_preferences:
                fat_ratio = custom_preferences.get("fat_ratio", 0.25)
                carb_ratio = custom_preferences.get("carb_ratio", 0.50)
            else:
                macro_ratios = {
                    NutritionGoal.WEIGHT_LOSS: {"protein": 0.30, "carbs": 0.40, "fat": 0.30},
                    NutritionGoal.WEIGHT_GAIN: {"protein": 0.20, "carbs": 0.55, "fat": 0.25},
                    NutritionGoal.MUSCLE_GAIN: {"protein": 0.25, "carbs": 0.50, "fat": 0.25},
                    NutritionGoal.MAINTENANCE: {"protein": 0.25, "carbs": 0.50, "fat": 0.25},
                    NutritionGoal.PERFORMANCE: {"protein": 0.20, "carbs": 0.60, "fat": 0.20},
                    NutritionGoal.HEALTH: {"protein": 0.20, "carbs": 0.55, "fat": 0.25}
                }

                ratios = macro_ratios.get(goal, macro_ratios[NutritionGoal.MAINTENANCE])
                fat_ratio = ratios["fat"]
                carb_ratio = ratios["carbs"]

            # 计算脂肪和碳水
            fat_calories = target_calories * fat_ratio
            fat_g = max(fat_min_g, fat_calories / NutritionConstants.FAT_KCAL_PER_GRAM)

            remaining_calories = target_calories - protein_calories - (fat_g * NutritionConstants.FAT_KCAL_PER_GRAM)
            carb_g = remaining_calories / NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM

            # 确保数值合理
            carb_g = max(100, carb_g)  # 最少100g碳水

            # 重新计算实际热量
            actual_calories = (
                protein_g * NutritionConstants.PROTEIN_KCAL_PER_GRAM +
                carb_g * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM +
                fat_g * NutritionConstants.FAT_KCAL_PER_GRAM
            )

            # 计算百分比
            protein_percent = (protein_g * NutritionConstants.PROTEIN_KCAL_PER_GRAM) / actual_calories * 100
            carb_percent = (carb_g * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM) / actual_calories * 100
            fat_percent = (fat_g * NutritionConstants.FAT_KCAL_PER_GRAM) / actual_calories * 100

            # 生成分餐建议
            meal_distribution = self._calculate_meal_distribution(
                protein_g, carb_g, fat_g, goal
            )

            return {
                "user_id": user_id,
                "goal": goal.value,
                "target_calories": round(actual_calories),
                "bmr": round(bmr),
                "tdee": round(tdee),
                "macros": {
                    "protein": {
                        "grams": round(protein_g, 1),
                        "calories": round(protein_g * NutritionConstants.PROTEIN_KCAL_PER_GRAM),
                        "percentage": round(protein_percent, 1)
                    },
                    "carbohydrates": {
                        "grams": round(carb_g, 1),
                        "calories": round(carb_g * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM),
                        "percentage": round(carb_percent, 1)
                    },
                    "fat": {
                        "grams": round(fat_g, 1),
                        "calories": round(fat_g * NutritionConstants.FAT_KCAL_PER_GRAM),
                        "percentage": round(fat_percent, 1)
                    }
                },
                "meal_distribution": meal_distribution,
                "hydration_target": round(current_weight * NutritionConstants.WATER_PER_KG_BASE),
                "fiber_target": round(actual_calories / 1000 * 14),  # 14g per 1000 kcal
                "micronutrient_focuses": self._get_micronutrient_focuses(goal),
                "updated_at": datetime.now()
            }

    # ================================
    # 膳食计划生成
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    def generate_meal_plan(
        self,
        user_id: int,
        target_date: date,
        preferences: Optional[Dict[str, Any]] = None
    ) -> MealPlan:
        """
        生成个性化膳食计划

        Args:
            user_id: 用户ID
            target_date: 目标日期
            preferences: 饮食偏好

        Returns:
            膳食计划
        """
        # 获取营养目标
        nutrition_targets = self._get_user_nutrition_targets_dict(user_id)

        # 获取用户偏好和限制
        user_preferences = preferences or {}
        avoided_foods = user_preferences.get("avoided_foods", [])
        preferred_foods = user_preferences.get("preferred_foods", [])
        allergens = user_preferences.get("allergens", [])

        # 分配各餐热量
        meal_calorie_distribution = {
            MealTiming.BREAKFAST: 0.25,
            MealTiming.LUNCH: 0.35,
            MealTiming.DINNER: 0.30,
            MealTiming.MORNING_SNACK: 0.05,
            MealTiming.AFTERNOON_SNACK: 0.05
        }

        target_calories = nutrition_targets["calories"]
        meals = {}
        total_nutrition = {
            "calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0,
            "fiber_g": 0, "water_ml": 0
        }

        for meal_timing, calorie_ratio in meal_calorie_distribution.items():
            meal_calories = target_calories * calorie_ratio

            # 为每餐选择食物
            meal_foods = self._select_foods_for_meal(
                meal_timing, meal_calories, nutrition_targets,
                avoided_foods, allergens, preferred_foods
            )

            meals[meal_timing] = meal_foods

            # 累计营养素
            for food in meal_foods:
                for nutrient in total_nutrition:
                    total_nutrition[nutrient] += food.get(nutrient, 0)

        # 计算达标率
        adherence_score = self._calculate_plan_adherence(
            total_nutrition, nutrition_targets
        )

        return MealPlan(
            date=target_date,
            meals=meals,
            total_nutrition=total_nutrition,
            target_nutrition=nutrition_targets,
            adherence_score=adherence_score
        )

    # ================================
    # 营养时机分析
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    def analyze_nutrient_timing(
        self,
        user_id: int,
        start_date: date,
        end_date: date
    ) -> Dict[str, Any]:
        """
        分析营养素摄入时机

        Args:
            user_id: 用户ID
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            时机分析结果
        """
        with get_db_session() as session:
            # 获取营养记录和运动记录
            nutrition_entries = session.query(NutritionEntry).filter(
                and_(
                    NutritionEntry.user_id == user_id,
                    func.date(NutritionEntry.recorded_at) >= start_date,
                    func.date(NutritionEntry.recorded_at) <= end_date
                )
            ).all()

            exercise_sessions = session.query(ExerciseSession).filter(
                and_(
                    ExerciseSession.user_id == user_id,
                    func.date(ExerciseSession.start_time) >= start_date,
                    func.date(ExerciseSession.start_time) <= end_date
                )
            ).all()

            # 按小时分析营养摄入
            hourly_nutrition = defaultdict(lambda: {
                "calories": [], "protein_g": [], "carbs_g": [], "fat_g": []
            })

            for entry in nutrition_entries:
                hour = entry.recorded_at.hour
                hourly_nutrition[hour]["calories"].append(entry.calories or 0)
                hourly_nutrition[hour]["protein_g"].append(entry.protein_g or 0)
                hourly_nutrition[hour]["carbs_g"].append(entry.carbs_g or 0)
                hourly_nutrition[hour]["fat_g"].append(entry.fat_g or 0)

            # 计算每小时平均值
            hourly_averages = {}
            for hour in range(24):
                if hour in hourly_nutrition:
                    hourly_averages[hour] = {
                        nutrient: statistics.mean(values) if values else 0
                        for nutrient, values in hourly_nutrition[hour].items()
                    }
                else:
                    hourly_averages[hour] = {
                        "calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0
                    }

            # 分析运动前后营养摄入
            pre_post_workout_analysis = self._analyze_workout_nutrition(
                nutrition_entries, exercise_sessions
            )

            # 分析最佳进食时间
            optimal_timing_recommendations = self._generate_timing_recommendations(
                hourly_averages, exercise_sessions
            )

            return {
                "analysis_period": (start_date, end_date),
                "hourly_nutrition_pattern": hourly_averages,
                "pre_post_workout_analysis": pre_post_workout_analysis,
                "meal_frequency": self._calculate_meal_frequency(nutrition_entries),
                "fasting_periods": self._identify_fasting_periods(hourly_averages),
                "optimal_timing_recommendations": optimal_timing_recommendations,
                "circadian_alignment_score": self._calculate_circadian_alignment(hourly_averages)
            }

    # ================================
    # 水分摄入跟踪
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    def track_hydration(
        self,
        user_id: int,
        target_date: date,
        water_intake_ml: float,
        beverage_type: str = "water"
    ) -> Dict[str, Any]:
        """
        记录水分摄入

        Args:
            user_id: 用户ID
            target_date: 日期
            water_intake_ml: 水分摄入量(毫升)
            beverage_type: 饮品类型

        Returns:
            水分摄入状态
        """
        with get_db_session() as session:
            # 创建营养记录
            hydration_entry = NutritionEntry(
                user_id=user_id,
                food_name=f"{beverage_type}",
                quantity=water_intake_ml,
                unit="ml",
                calories=0,
                protein_g=0,
                carbs_g=0,
                fat_g=0,
                water_ml=water_intake_ml,
                meal_type="hydration",
                recorded_at=datetime.combine(target_date, datetime.now().time())
            )

            session.add(hydration_entry)
            session.commit()

            # 计算当日总水分摄入
            total_water = session.query(
                func.sum(NutritionEntry.water_ml)
            ).filter(
                and_(
                    NutritionEntry.user_id == user_id,
                    func.date(NutritionEntry.recorded_at) == target_date
                )
            ).scalar() or 0

            # 计算目标水分摄入
            user = session.query(User).filter(User.id == user_id).first()
            latest_weight = self.data_service.get_latest_health_metrics(user_id).get(
                "weight", user.initial_weight
            )

            daily_target = latest_weight * NutritionConstants.WATER_PER_KG_BASE

            # 根据活动增加需求
            today_exercises = session.query(ExerciseSession).filter(
                and_(
                    ExerciseSession.user_id == user_id,
                    func.date(ExerciseSession.start_time) == target_date
                )
            ).all()

            exercise_duration = sum(
                (session.end_time - session.start_time).total_seconds() / 60
                for session in today_exercises if session.end_time
            )

            # 运动每30分钟增加500ml水分需求
            exercise_water_need = (exercise_duration / 30) * 500
            adjusted_target = daily_target + exercise_water_need

            # 计算完成度
            completion_percentage = min(100, (total_water / adjusted_target) * 100)

            # 生成提醒
            reminders = []
            if completion_percentage < 30:
                reminders.append("水分摄入严重不足，请及时补充！")
            elif completion_percentage < 60:
                reminders.append("水分摄入偏低，建议增加饮水量")
            elif completion_percentage < 80:
                reminders.append("继续保持，快达到今日目标了！")

            return {
                "date": target_date,
                "current_intake_ml": total_water,
                "daily_target_ml": round(adjusted_target),
                "completion_percentage": round(completion_percentage, 1),
                "remaining_ml": max(0, round(adjusted_target - total_water)),
                "exercise_bonus_ml": round(exercise_water_need),
                "reminders": reminders,
                "hydration_schedule": self._generate_hydration_schedule(
                    round(adjusted_target - total_water)
                )
            }

    # ================================
    # 营养素相互作用分析
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    def analyze_nutrient_interactions(
        self,
        nutrition_data: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        分析营养素相互作用

        Args:
            nutrition_data: 营养素数据

        Returns:
            相互作用分析结果
        """
        interactions = []
        recommendations = []

        # 铁和维生素C的协同作用
        iron_mg = nutrition_data.get("iron_mg", 0)
        vitamin_c_mg = nutrition_data.get("vitamin_c_mg", 0)

        if iron_mg > 0:
            if vitamin_c_mg < iron_mg * 2:  # 建议比例
                interactions.append({
                    "nutrients": ["铁", "维生素C"],
                    "type": "协同",
                    "description": "维生素C可以促进铁的吸收",
                    "current_status": "维生素C摄入不足",
                    "recommendation": f"建议增加维生素C摄入至{iron_mg * 2:.1f}mg"
                })

        # 钙和维生素D的协同作用
        calcium_mg = nutrition_data.get("calcium_mg", 0)
        vitamin_d_iu = nutrition_data.get("vitamin_d_iu", 0)

        if calcium_mg > 500:
            if vitamin_d_iu < 600:
                interactions.append({
                    "nutrients": ["钙", "维生素D"],
                    "type": "协同",
                    "description": "维生素D促进钙的吸收",
                    "current_status": "维生素D摄入不足",
                    "recommendation": "建议补充维生素D至600IU以上"
                })

        # 钙和铁的竞争性吸收
        if calcium_mg > 300 and iron_mg > 8:
            interactions.append({
                "nutrients": ["钙", "铁"],
                "type": "竞争",
                "description": "钙可能抑制铁的吸收",
                "current_status": "可能存在竞争性吸收",
                "recommendation": "建议钙和铁补充剂分开服用"
            })

        # 蛋白质和维生素B6
        protein_g = nutrition_data.get("protein_g", 0)
        vitamin_b6_mg = nutrition_data.get("vitamin_b6_mg", 0)

        if protein_g > 80:  # 高蛋白摄入
            required_b6 = protein_g * 0.016  # 每克蛋白质需要0.016mg B6
            if vitamin_b6_mg < required_b6:
                interactions.append({
                    "nutrients": ["蛋白质", "维生素B6"],
                    "type": "需求增加",
                    "description": "高蛋白摄入增加维生素B6需求",
                    "current_status": "维生素B6可能不足",
                    "recommendation": f"建议增加维生素B6摄入至{required_b6:.1f}mg"
                })

        # Omega-3和维生素E
        omega3_g = nutrition_data.get("omega3_g", 0)
        vitamin_e_mg = nutrition_data.get("vitamin_e_mg", 0)

        if omega3_g > 1.0:  # 高Omega-3摄入
            required_e = omega3_g * 0.4  # 每克Omega-3需要0.4mg维生素E
            if vitamin_e_mg < required_e:
                interactions.append({
                    "nutrients": ["Omega-3", "维生素E"],
                    "type": "保护性需求",
                    "description": "维生素E保护Omega-3免受氧化",
                    "current_status": "维生素E可能不足",
                    "recommendation": f"建议增加维生素E摄入至{required_e:.1f}mg"
                })

        # 生成总体建议
        if not interactions:
            recommendations.append("营养素搭配良好，未发现明显的相互作用问题")
        else:
            recommendations.extend([
                "注意营养素的摄入时机，避免竞争性吸收",
                "考虑分餐摄入相互竞争的营养素",
                "补充协同营养素以提高利用率"
            ])

        return {
            "interactions": interactions,
            "interaction_count": len(interactions),
            "synergistic_pairs": [i for i in interactions if i["type"] == "协同"],
            "competitive_pairs": [i for i in interactions if i["type"] == "竞争"],
            "recommendations": recommendations,
            "optimization_score": self._calculate_interaction_score(interactions)
        }

    # ================================
    # 个性化营养建议
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    def generate_personalized_recommendations(
        self,
        user_id: int,
        analysis_days: int = 7
    ) -> List[NutritionRecommendation]:
        """
        生成个性化营养建议

        Args:
            user_id: 用户ID
            analysis_days: 分析天数

        Returns:
            营养建议列表
        """
        recommendations = []

        # 获取最近的营养分析
        end_date = date.today()
        start_date = end_date - timedelta(days=analysis_days)

        nutrition_analysis = self.analyze_nutrition_trends(user_id, start_date, end_date)

        # 基于缺乏营养素生成建议
        for deficiency in nutrition_analysis.deficiencies:
            if deficiency == "protein_g":
                recommendations.append(NutritionRecommendation(
                    category="宏量营养素",
                    priority=1,
                    title="增加蛋白质摄入",
                    description="您的蛋白质摄入低于建议量，这可能影响肌肉维持和恢复",
                    specific_actions=[
                        "每餐包含一份优质蛋白质",
                        "增加瘦肉、鱼类、蛋类的摄入",
                        "考虑在训练后补充蛋白粉",
                        "将坚果和豆类加入零食选择"
                    ],
                    expected_benefit="改善肌肉合成、增强饱腹感、提高代谢率",
                    timeline="2-4周见效",
                    evidence_level="高等级科学证据"
                ))

            elif deficiency == "fiber_g":
                recommendations.append(NutritionRecommendation(
                    category="膳食纤维",
                    priority=2,
                    title="增加膳食纤维摄入",
                    description="膳食纤维摄入不足可能影响消化健康和血糖稳定",
                    specific_actions=[
                        "选择全谷物而非精制谷物",
                        "增加蔬菜和水果的摄入量",
                        "每天至少吃5份蔬果",
                        "选择带皮的水果和薯类"
                    ],
                    expected_benefit="改善消化、稳定血糖、增加饱腹感",
                    timeline="1-2周见效",
                    evidence_level="高等级科学证据"
                ))

            elif deficiency == "water_ml":
                recommendations.append(NutritionRecommendation(
                    category="水分摄入",
                    priority=1,
                    title="增加水分摄入",
                    description="水分摄入不足可能影响运动表现和代谢效率",
                    specific_actions=[
                        "起床后立即喝一杯水",
                        "每小时饮水150-200ml",
                        "运动前中后及时补水",
                        "用富含水分的食物补充（水果、汤品）"
                    ],
                    expected_benefit="提高运动表现、改善皮肤状态、促进代谢",
                    timeline="立即见效",
                    evidence_level="基础生理需求"
                ))

        # 基于营养时机生成建议
        timing_analysis = self.analyze_nutrient_timing(user_id, start_date, end_date)

        if timing_analysis["circadian_alignment_score"] < 70:
            recommendations.append(NutritionRecommendation(
                category="营养时机",
                priority=2,
                title="优化营养摄入时机",
                description="您的营养摄入时机可以进一步优化以提高效果",
                specific_actions=[
                    "早餐增加蛋白质摄入",
                    "运动后2小时内补充蛋白质和碳水",
                    "晚餐适量减少碳水摄入",
                    "睡前3小时避免大量进食"
                ],
                expected_benefit="改善身体组成、优化激素水平、提高睡眠质量",
                timeline="2-3周适应",
                evidence_level="中等级科学证据"
            ))

        # 基于目标生成建议
        user_goal = self._get_user_goal(user_id)
        if user_goal == NutritionGoal.WEIGHT_LOSS:
            recommendations.append(NutritionRecommendation(
                category="减重策略",
                priority=1,
                title="优化减重营养策略",
                description="针对减重目标的营养优化建议",
                specific_actions=[
                    "保持合理的热量缺口（300-500kcal）",
                    "优先选择低血糖指数食物",
                    "增加蛋白质比例至总热量的25-30%",
                    "合理分配餐次，控制饥饿感"
                ],
                expected_benefit="稳定减重、保持肌肉量、减少饥饿感",
                timeline="持续进行",
                evidence_level="高等级科学证据"
            ))

        # 按优先级排序
        recommendations.sort(key=lambda x: x.priority)

        return recommendations[:8]  # 返回前8条建议

    # ================================
    # 营养数据可视化
    # ================================

    @exception_handler(exceptions=Exception, reraise=True)
    def create_nutrition_dashboard(
        self,
        user_id: int,
        start_date: date,
        end_date: date
    ) -> Dict[str, Any]:
        """
        创建营养数据可视化仪表板

        Args:
            user_id: 用户ID
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            可视化图表配置
        """
        # 获取营养分析数据
        nutrition_analysis = self.analyze_nutrition_trends(user_id, start_date, end_date)

        charts = {}

        # 1. 宏量营养素趋势图
        charts["macro_trends"] = self._create_macro_trends_chart(nutrition_analysis)

        # 2. 热量摄入vs目标对比
        charts["calorie_tracking"] = self._create_calorie_tracking_chart(user_id, start_date, end_date)

        # 3. 营养素达标率雷达图
        charts["nutrient_radar"] = self._create_nutrient_radar_chart(nutrition_analysis)

        # 4. 餐次分布饼图
        charts["meal_distribution"] = self._create_meal_distribution_chart(user_id, start_date, end_date)

        # 5. 水分摄入进度条
        charts["hydration_progress"] = self._create_hydration_chart(user_id, start_date, end_date)

        # 6. 营养密度分析
        charts["nutrient_density"] = self._create_nutrient_density_chart(nutrition_analysis)

        return {
            "charts": charts,
            "summary_stats": {
                "total_days": nutrition_analysis.total_days,
                "avg_calories": round(nutrition_analysis.avg_daily_nutrition.get("calories", 0)),
                "avg_protein": round(nutrition_analysis.avg_daily_nutrition.get("protein_g", 0), 1),
                "adherence_score": round(nutrition_analysis.adherence_score, 1)
            },
            "key_insights": [
                f"平均每日摄入{nutrition_analysis.avg_daily_nutrition.get('calories', 0):.0f}千卡",
                f"蛋白质摄入{nutrition_analysis.avg_daily_nutrition.get('protein_g', 0):.1f}克/天",
                f"整体营养目标达成率{nutrition_analysis.adherence_score:.1f}%"
            ],
            "generated_at": datetime.now()
        }

    # ================================
    # 辅助方法
    # ================================

    def _get_user_nutrition_targets(self, session: Session, user_id: int) -> Dict[str, float]:
        """获取用户营养目标"""
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return {}

        # 计算基本目标（可以从用户设置或计算得出）
        latest_metrics = self.data_service.get_latest_health_metrics(user_id)
        current_weight = latest_metrics.get("weight", user.initial_weight)

        # 基于计算服务获取目标
        optimal_macros = self.calculate_optimal_macros(
            user_id, NutritionGoal.MAINTENANCE, "moderate"
        )

        return {
            "calories": optimal_macros["target_calories"],
            "protein_g": optimal_macros["macros"]["protein"]["grams"],
            "carbs_g": optimal_macros["macros"]["carbohydrates"]["grams"],
            "fat_g": optimal_macros["macros"]["fat"]["grams"],
            "fiber_g": optimal_macros["fiber_target"],
            "water_ml": optimal_macros["hydration_target"]
        }

    def _get_user_nutrition_targets_dict(self, user_id: int) -> Dict[str, float]:
        """获取用户营养目标（字典形式）"""
        with get_db_session() as session:
            return self._get_user_nutrition_targets(session, user_id)

    def _generate_daily_recommendations(
        self,
        nutrition_totals: Dict[str, float],
        targets: Dict[str, float],
        target_date: date
    ) -> List[str]:
        """生成每日营养建议"""
        recommendations = []

        # 检查各营养素达标情况
        for nutrient, target in targets.items():
            if target > 0:
                actual = nutrition_totals.get(nutrient, 0)
                ratio = actual / target

                if ratio < 0.7:  # 严重不足
                    recommendations.append(
                        f"{self._get_nutrient_chinese_name(nutrient)}严重不足，建议增加摄入"
                    )
                elif ratio < 0.9:  # 轻微不足
                    recommendations.append(
                        f"{self._get_nutrient_chinese_name(nutrient)}略显不足，可适量增加"
                    )
                elif ratio > 1.3:  # 过量
                    recommendations.append(
                        f"{self._get_nutrient_chinese_name(nutrient)}摄入过多，建议适量减少"
                    )

        # 通用建议
        if not recommendations:
            recommendations.append("营养搭配均衡，继续保持！")

        return recommendations[:5]  # 最多5条建议

    def _calculate_macro_distribution(self, nutrition: Dict[str, float]) -> Dict[str, float]:
        """计算宏量营养素分布"""
        total_calories = nutrition.get("calories", 0)
        if total_calories == 0:
            return {"protein": 0, "carbs": 0, "fat": 0}

        protein_cal = nutrition.get("protein_g", 0) * NutritionConstants.PROTEIN_KCAL_PER_GRAM
        carb_cal = nutrition.get("carbs_g", 0) * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM
        fat_cal = nutrition.get("fat_g", 0) * NutritionConstants.FAT_KCAL_PER_GRAM

        return {
            "protein": round((protein_cal / total_calories) * 100, 1),
            "carbs": round((carb_cal / total_calories) * 100, 1),
            "fat": round((fat_cal / total_calories) * 100, 1)
        }

    def _analyze_meal_timing(self, entries: List[NutritionEntry]) -> Dict[str, Any]:
        """分析用餐时机"""
        meal_times = [entry.recorded_at.hour for entry in entries]

        if not meal_times:
            return {"avg_meal_time": 0, "meal_spread": 0, "late_eating": False}

        avg_time = statistics.mean(meal_times)
        meal_spread = max(meal_times) - min(meal_times)
        late_eating = any(t >= 21 for t in meal_times)  # 晚上9点后进食

        return {
            "avg_meal_time": round(avg_time, 1),
            "meal_spread": meal_spread,
            "late_eating": late_eating,
            "meal_frequency": len(meal_times)
        }

    def _create_empty_analysis(self, start_date: date, end_date: date) -> NutritionAnalysis:
        """创建空的营养分析"""
        return NutritionAnalysis(
            date_range=(start_date, end_date),
            total_days=0,
            avg_daily_nutrition={},
            nutrition_trends={},
            deficiencies=[],
            excesses=[],
            recommendations=["暂无足够数据进行分析，请继续记录营养摄入"],
            adherence_score=0.0,
            meal_timing_analysis={},
            hydration_analysis={}
        )

    def _get_nutrient_chinese_name(self, nutrient: str) -> str:
        """获取营养素中文名称"""
        names = {
            "calories": "热量",
            "protein_g": "蛋白质",
            "carbs_g": "碳水化合物",
            "fat_g": "脂肪",
            "fiber_g": "膳食纤维",
            "sugar_g": "糖分",
            "sodium_mg": "钠",
            "water_ml": "水分"
        }
        return names.get(nutrient, nutrient)

    def _calculate_meal_distribution(
        self,
        protein_g: float,
        carb_g: float,
        fat_g: float,
        goal: NutritionGoal
    ) -> Dict[str, Dict[str, float]]:
        """计算分餐营养分配"""
        # 根据目标调整分餐策略
        if goal == NutritionGoal.WEIGHT_LOSS:
            # 减重：早餐高蛋白，晚餐低碳水
            distribution = {
                "breakfast": {"protein": 0.30, "carbs": 0.35, "fat": 0.30},
                "lunch": {"protein": 0.35, "carbs": 0.40, "fat": 0.35},
                "dinner": {"protein": 0.35, "carbs": 0.25, "fat": 0.35}
            }
        else:
            # 标准分配
            distribution = {
                "breakfast": {"protein": 0.25, "carbs": 0.30, "fat": 0.25},
                "lunch": {"protein": 0.35, "carbs": 0.40, "fat": 0.40},
                "dinner": {"protein": 0.40, "carbs": 0.30, "fat": 0.35}
            }

        # 计算具体克数
        meal_plan = {}
        for meal, ratios in distribution.items():
            meal_plan[meal] = {
                "protein_g": round(protein_g * ratios["protein"], 1),
                "carbs_g": round(carb_g * ratios["carbs"], 1),
                "fat_g": round(fat_g * ratios["fat"], 1)
            }

        return meal_plan

    def _get_micronutrient_focuses(self, goal: NutritionGoal) -> List[str]:
        """根据目标获取重点关注的微量营养素"""
        focuses = {
            NutritionGoal.WEIGHT_LOSS: ["维生素D", "铁", "维生素B12", "镁"],
            NutritionGoal.MUSCLE_GAIN: ["维生素D", "锌", "维生素B6", "肌酸"],
            NutritionGoal.PERFORMANCE: ["铁", "维生素B群", "抗氧化剂", "电解质"],
            NutritionGoal.HEALTH: ["维生素D", "Omega-3", "叶酸", "钙"]
        }
        return focuses.get(goal, ["维生素D", "维生素B12", "铁", "钙"])

    def __del__(self):
        """清理资源"""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)


# ================================
# 导出所有类和函数
# ================================

__all__ = [
    # 枚举和数据结构
    "NutrientType",
    "MealTiming",
    "NutritionGoal",
    "FoodCategory",
    "NutrientInfo",
    "FoodItem",
    "MealPlan",
    "NutritionAnalysis",
    "NutritionRecommendation",

    # 主要类
    "NutritionDatabase",
    "NutritionService",
]


if __name__ == "__main__":
    # 营养服务测试
    print("=== AI智能减脂监控系统 - 营养服务测试 ===")

    # 初始化服务
    nutrition_service = NutritionService()
    print("营养服务初始化完成")

    # 测试食物搜索
    foods = nutrition_service.nutrition_db.search_foods("鸡胸肉")
    print(f"搜索到食物: {len(foods)} 种")

    # 测试营养素计算
    test_macros = nutrition_service.calculate_optimal_macros(
        user_id=1, goal=NutritionGoal.WEIGHT_LOSS, activity_level="moderate"
    )
    print(f"最优宏量营养素: {test_macros['target_calories']} kcal")

    print("营养服务测试完成！")