"""
AI智能减脂监控系统 - 营养摄入数据模型系统
文件位置: src/fitness_tracker/models/nutrition.py

功能特性:
- 完整的营养摄入数据模型（宏量和微量营养素）
- 食物数据库设计和管理
- 餐次管理系统（早中晚餐和加餐）
- 营养目标设置和智能追踪
- 食谱和配餐功能设计
- 营养素自动计算和分析
- 膳食平衡评估系统
- 食物搜索和智能推荐
- 个性化营养建议生成
- 营养数据可视化支持
- 与健康指标的深度关联
- 营养数据导入导出功能
"""

import uuid
from datetime import datetime, date, time
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Union, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import json
import logging

# SQLAlchemy imports
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date, Time,
    Text, JSON, ForeignKey, Index, UniqueConstraint, CheckConstraint,
    Numeric, SmallInteger, BigInteger, DECIMAL, create_engine
)
from sqlalchemy.orm import relationship, backref, validates, Session
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from sqlalchemy.types import TypeDecorator, VARCHAR

# 导入核心模块
try:
    from ..core import (
        DatabaseError, ValidationError, FitnessTrackerException,
        NutritionConstants, ValidationRules, DataFormatter
    )
    from .database import Base, get_session
except ImportError:
    # 开发时的相对导入
    from core import (
        DatabaseError, ValidationError, FitnessTrackerException,
        NutritionConstants, ValidationRules, DataFormatter
    )
    from database import Base, get_session

# 日志记录器
logger = logging.getLogger(__name__)


# ================================
# 营养相关枚举
# ================================

class MealType(Enum):
    """餐次类型"""
    BREAKFAST = "breakfast"      # 早餐
    MORNING_SNACK = "morning_snack"  # 上午加餐
    LUNCH = "lunch"             # 午餐
    AFTERNOON_SNACK = "afternoon_snack"  # 下午加餐
    DINNER = "dinner"           # 晚餐
    EVENING_SNACK = "evening_snack"      # 晚间加餐
    LATE_NIGHT = "late_night"   # 夜宵
    PRE_WORKOUT = "pre_workout" # 训前
    POST_WORKOUT = "post_workout" # 训后
    OTHER = "other"             # 其他


class FoodCategory(Enum):
    """食物分类"""
    GRAINS = "grains"                    # 谷类
    VEGETABLES = "vegetables"            # 蔬菜类
    FRUITS = "fruits"                   # 水果类
    MEAT_POULTRY = "meat_poultry"       # 畜禽肉类
    FISH_SEAFOOD = "fish_seafood"       # 鱼虾海鲜
    EGGS = "eggs"                       # 蛋类
    DAIRY = "dairy"                     # 乳制品
    NUTS_SEEDS = "nuts_seeds"           # 坚果种子
    LEGUMES = "legumes"                 # 豆类
    OILS_FATS = "oils_fats"             # 油脂类
    BEVERAGES = "beverages"             # 饮品
    SNACKS = "snacks"                   # 零食
    CONDIMENTS = "condiments"           # 调料
    SUPPLEMENTS = "supplements"          # 补剂
    PROCESSED_FOODS = "processed_foods"  # 加工食品
    FAST_FOOD = "fast_food"             # 快餐
    DESSERTS = "desserts"               # 甜品
    ALCOHOL = "alcohol"                 # 酒类
    OTHER = "other"                     # 其他


class NutritionGoalType(Enum):
    """营养目标类型"""
    WEIGHT_LOSS = "weight_loss"         # 减脂
    WEIGHT_GAIN = "weight_gain"         # 增重
    MUSCLE_GAIN = "muscle_gain"         # 增肌
    MAINTENANCE = "maintenance"          # 维持
    ATHLETIC_PERFORMANCE = "athletic"    # 运动表现
    HEALTH_IMPROVEMENT = "health"        # 健康改善
    CUSTOM = "custom"                   # 自定义


class CookingMethod(Enum):
    """烹饪方式"""
    RAW = "raw"                         # 生食
    STEAMED = "steamed"                 # 蒸
    BOILED = "boiled"                   # 煮
    STIR_FRIED = "stir_fried"          # 炒
    DEEP_FRIED = "deep_fried"          # 炸
    GRILLED = "grilled"                # 烤
    ROASTED = "roasted"                # 烘烤
    BRAISED = "braised"                # 红烧/炖
    STEAMED = "steamed"                # 清蒸
    SMOKED = "smoked"                  # 熏制
    PICKLED = "pickled"                # 腌制
    OTHER = "other"                    # 其他


class NutritionalQuality(Enum):
    """营养质量等级"""
    EXCELLENT = "excellent"             # 优秀
    GOOD = "good"                      # 良好
    FAIR = "fair"                      # 一般
    POOR = "poor"                      # 较差
    VERY_POOR = "very_poor"            # 很差


# ================================
# 自定义数据类型
# ================================

class PreciseDecimal(TypeDecorator):
    """精确的十进制数类型"""
    impl = DECIMAL

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(DECIMAL(10, 3))

    def process_bind_param(self, value, dialect):
        if value is not None:
            return Decimal(str(value)).quantize(
                Decimal('0.001'), rounding=ROUND_HALF_UP
            )
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return Decimal(str(value))
        return value


# ================================
# 食物和营养成分模型
# ================================

class Food(Base):
    """
    食物基础信息模型

    存储所有食物的基础信息，包括名称、分类、营养成分等
    """
    __tablename__ = 'foods'

    # 主键和基础信息
    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False)

    # 食物基本信息
    name = Column(String(100), nullable=False, index=True)
    english_name = Column(String(100), nullable=True)
    brand = Column(String(50), nullable=True)  # 品牌
    category = Column(String(20), nullable=False, default=FoodCategory.OTHER.value)
    subcategory = Column(String(50), nullable=True)  # 子分类

    # 描述和别名
    description = Column(Text, nullable=True)
    aliases = Column(JSON, nullable=True)  # 别名列表
    tags = Column(JSON, nullable=True)  # 标签列表

    # 基础营养成分 (每100g)
    calories_per_100g = Column(PreciseDecimal, nullable=False, default=0)
    protein_per_100g = Column(PreciseDecimal, nullable=False, default=0)
    carbs_per_100g = Column(PreciseDecimal, nullable=False, default=0)
    fat_per_100g = Column(PreciseDecimal, nullable=False, default=0)
    fiber_per_100g = Column(PreciseDecimal, nullable=False, default=0)
    sugar_per_100g = Column(PreciseDecimal, nullable=False, default=0)
    sodium_per_100g = Column(PreciseDecimal, nullable=False, default=0)  # 钠(mg)

    # 微量营养素 (每100g)
    vitamin_a_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素A (μg)
    vitamin_c_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素C (mg)
    vitamin_d_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素D (μg)
    vitamin_e_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素E (mg)
    vitamin_b1_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素B1 (mg)
    vitamin_b2_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素B2 (mg)
    vitamin_b6_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素B6 (mg)
    vitamin_b12_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 维生素B12 (μg)
    folate_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 叶酸 (μg)

    # 矿物质 (每100g)
    calcium_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 钙 (mg)
    iron_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 铁 (mg)
    magnesium_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 镁 (mg)
    phosphorus_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 磷 (mg)
    potassium_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 钾 (mg)
    zinc_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 锌 (mg)

    # 脂肪酸组成 (每100g)
    saturated_fat_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 饱和脂肪 (g)
    monounsaturated_fat_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 单不饱和脂肪 (g)
    polyunsaturated_fat_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 多不饱和脂肪 (g)
    trans_fat_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 反式脂肪 (g)
    cholesterol_per_100g = Column(PreciseDecimal, nullable=True, default=0)  # 胆固醇 (mg)

    # 食物特性
    glycemic_index = Column(SmallInteger, nullable=True)  # 血糖指数 (0-100)
    glycemic_load = Column(PreciseDecimal, nullable=True)  # 血糖负荷

    # 常用单位和重量
    common_serving_size = Column(PreciseDecimal, nullable=True)  # 常用份量 (g)
    common_serving_description = Column(String(50), nullable=True)  # 份量描述
    density = Column(PreciseDecimal, nullable=True, default=1.0)  # 密度 (g/ml)

    # 食物质量评级
    nutritional_quality = Column(String(20), nullable=True, default=NutritionalQuality.FAIR.value)
    health_score = Column(SmallInteger, nullable=True, default=50)  # 健康评分 (0-100)

    # 数据来源和可信度
    data_source = Column(String(100), nullable=True)  # 数据来源
    data_quality = Column(SmallInteger, nullable=True, default=3)  # 数据质量 (1-5)
    verified = Column(Boolean, nullable=False, default=False)  # 是否验证

    # 食物状态
    is_active = Column(Boolean, nullable=False, default=True)
    is_public = Column(Boolean, nullable=False, default=True)  # 是否公开
    user_created = Column(Boolean, nullable=False, default=False)  # 用户创建

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    food_entries = relationship("FoodEntry", back_populates="food", lazy="dynamic")
    recipe_ingredients = relationship("RecipeIngredient", back_populates="food", lazy="dynamic")
    user_food_preferences = relationship("UserFoodPreference", back_populates="food", lazy="dynamic")

    # 索引
    __table_args__ = (
        Index('idx_food_name_category', 'name', 'category'),
        Index('idx_food_brand_name', 'brand', 'name'),
        Index('idx_food_calories', 'calories_per_100g'),
        Index('idx_food_active_public', 'is_active', 'is_public'),
        CheckConstraint('calories_per_100g >= 0', name='check_calories_positive'),
        CheckConstraint('protein_per_100g >= 0', name='check_protein_positive'),
        CheckConstraint('carbs_per_100g >= 0', name='check_carbs_positive'),
        CheckConstraint('fat_per_100g >= 0', name='check_fat_positive'),
        CheckConstraint('health_score >= 0 AND health_score <= 100', name='check_health_score_range'),
    )

    @validates('category')
    def validate_category(self, key, category):
        """验证食物分类"""
        if category not in [cat.value for cat in FoodCategory]:
            raise ValidationError(f"无效的食物分类: {category}")
        return category

    @validates('nutritional_quality')
    def validate_quality(self, key, quality):
        """验证营养质量"""
        if quality and quality not in [qual.value for qual in NutritionalQuality]:
            raise ValidationError(f"无效的营养质量等级: {quality}")
        return quality

    @hybrid_property
    def calories_per_gram(self):
        """每克热量"""
        return self.calories_per_100g / 100 if self.calories_per_100g else 0

    @hybrid_property
    def protein_percentage(self):
        """蛋白质热量占比"""
        if not self.calories_per_100g or self.calories_per_100g == 0:
            return 0
        protein_calories = self.protein_per_100g * NutritionConstants.PROTEIN_KCAL_PER_GRAM
        return (protein_calories / self.calories_per_100g) * 100

    @hybrid_property
    def carb_percentage(self):
        """碳水化合物热量占比"""
        if not self.calories_per_100g or self.calories_per_100g == 0:
            return 0
        carb_calories = self.carbs_per_100g * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM
        return (carb_calories / self.calories_per_100g) * 100

    @hybrid_property
    def fat_percentage(self):
        """脂肪热量占比"""
        if not self.calories_per_100g or self.calories_per_100g == 0:
            return 0
        fat_calories = self.fat_per_100g * NutritionConstants.FAT_KCAL_PER_GRAM
        return (fat_calories / self.calories_per_100g) * 100

    def calculate_nutrition_for_weight(self, weight_grams: float) -> Dict[str, Decimal]:
        """
        计算指定重量的营养成分

        Args:
            weight_grams: 重量（克）

        Returns:
            营养成分字典
        """
        multiplier = Decimal(str(weight_grams)) / 100

        return {
            'calories': (self.calories_per_100g or 0) * multiplier,
            'protein': (self.protein_per_100g or 0) * multiplier,
            'carbs': (self.carbs_per_100g or 0) * multiplier,
            'fat': (self.fat_per_100g or 0) * multiplier,
            'fiber': (self.fiber_per_100g or 0) * multiplier,
            'sugar': (self.sugar_per_100g or 0) * multiplier,
            'sodium': (self.sodium_per_100g or 0) * multiplier,
            'vitamin_a': (self.vitamin_a_per_100g or 0) * multiplier,
            'vitamin_c': (self.vitamin_c_per_100g or 0) * multiplier,
            'vitamin_d': (self.vitamin_d_per_100g or 0) * multiplier,
            'calcium': (self.calcium_per_100g or 0) * multiplier,
            'iron': (self.iron_per_100g or 0) * multiplier,
            'magnesium': (self.magnesium_per_100g or 0) * multiplier,
            'potassium': (self.potassium_per_100g or 0) * multiplier,
        }

    def get_nutrition_density_score(self) -> float:
        """
        计算营养密度评分

        Returns:
            营养密度评分 (0-100)
        """
        if not self.calories_per_100g or self.calories_per_100g == 0:
            return 0

        # 基于关键营养素的营养密度评分
        nutrients_score = 0

        # 蛋白质评分 (0-30分)
        protein_ratio = min((self.protein_per_100g or 0) / 30, 1.0)  # 30g蛋白质为满分
        nutrients_score += protein_ratio * 30

        # 维生素C评分 (0-15分)
        vitamin_c_ratio = min((self.vitamin_c_per_100g or 0) / 100, 1.0)  # 100mg维C为满分
        nutrients_score += vitamin_c_ratio * 15

        # 钙评分 (0-15分)
        calcium_ratio = min((self.calcium_per_100g or 0) / 1000, 1.0)  # 1000mg钙为满分
        nutrients_score += calcium_ratio * 15

        # 铁评分 (0-15分)
        iron_ratio = min((self.iron_per_100g or 0) / 18, 1.0)  # 18mg铁为满分
        nutrients_score += iron_ratio * 15

        # 膳食纤维评分 (0-15分)
        fiber_ratio = min((self.fiber_per_100g or 0) / 25, 1.0)  # 25g膳食纤维为满分
        nutrients_score += fiber_ratio * 15

        # 热量密度惩罚 (超过400kcal/100g开始扣分)
        calorie_penalty = max(0, (float(self.calories_per_100g) - 400) / 10)
        nutrients_score = max(0, nutrients_score - calorie_penalty)

        # 添加糖惩罚
        sugar_penalty = min((self.sugar_per_100g or 0) / 10 * 5, 20)  # 糖含量过高扣分
        nutrients_score = max(0, nutrients_score - sugar_penalty)

        return min(100, nutrients_score)

    def is_high_protein(self, threshold: float = 20.0) -> bool:
        """判断是否为高蛋白食物"""
        return (self.protein_per_100g or 0) >= threshold

    def is_low_carb(self, threshold: float = 10.0) -> bool:
        """判断是否为低碳水食物"""
        return (self.carbs_per_100g or 0) <= threshold

    def is_healthy_fat_source(self) -> bool:
        """判断是否为健康脂肪来源"""
        total_fat = self.fat_per_100g or 0
        if total_fat <= 5:  # 脂肪含量太低
            return False

        saturated_fat = self.saturated_fat_per_100g or 0
        trans_fat = self.trans_fat_per_100g or 0

        # 饱和脂肪占比不超过30%，无反式脂肪
        return (saturated_fat / total_fat <= 0.3) and (trans_fat == 0)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'uuid': self.uuid,
            'name': self.name,
            'english_name': self.english_name,
            'brand': self.brand,
            'category': self.category,
            'subcategory': self.subcategory,
            'description': self.description,
            'aliases': self.aliases,
            'tags': self.tags,
            'nutrition_per_100g': {
                'calories': float(self.calories_per_100g or 0),
                'protein': float(self.protein_per_100g or 0),
                'carbs': float(self.carbs_per_100g or 0),
                'fat': float(self.fat_per_100g or 0),
                'fiber': float(self.fiber_per_100g or 0),
                'sugar': float(self.sugar_per_100g or 0),
                'sodium': float(self.sodium_per_100g or 0),
            },
            'vitamins_per_100g': {
                'vitamin_a': float(self.vitamin_a_per_100g or 0),
                'vitamin_c': float(self.vitamin_c_per_100g or 0),
                'vitamin_d': float(self.vitamin_d_per_100g or 0),
                'vitamin_e': float(self.vitamin_e_per_100g or 0),
                'vitamin_b1': float(self.vitamin_b1_per_100g or 0),
                'vitamin_b2': float(self.vitamin_b2_per_100g or 0),
                'vitamin_b6': float(self.vitamin_b6_per_100g or 0),
                'vitamin_b12': float(self.vitamin_b12_per_100g or 0),
                'folate': float(self.folate_per_100g or 0),
            },
            'minerals_per_100g': {
                'calcium': float(self.calcium_per_100g or 0),
                'iron': float(self.iron_per_100g or 0),
                'magnesium': float(self.magnesium_per_100g or 0),
                'phosphorus': float(self.phosphorus_per_100g or 0),
                'potassium': float(self.potassium_per_100g or 0),
                'zinc': float(self.zinc_per_100g or 0),
            },
            'quality_metrics': {
                'nutritional_quality': self.nutritional_quality,
                'health_score': self.health_score,
                'nutrition_density_score': self.get_nutrition_density_score(),
                'is_high_protein': self.is_high_protein(),
                'is_low_carb': self.is_low_carb(),
                'is_healthy_fat_source': self.is_healthy_fat_source(),
            },
            'common_serving': {
                'size_grams': float(self.common_serving_size or 0),
                'description': self.common_serving_description,
            },
            'glycemic_info': {
                'glycemic_index': self.glycemic_index,
                'glycemic_load': float(self.glycemic_load or 0),
            },
            'data_info': {
                'data_source': self.data_source,
                'data_quality': self.data_quality,
                'verified': self.verified,
                'is_public': self.is_public,
                'user_created': self.user_created,
            },
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<Food(id={self.id}, name='{self.name}', category='{self.category}')>"


class FoodEntry(Base):
    """
    食物摄入记录模型

    记录用户每天的具体食物摄入情况
    """
    __tablename__ = 'food_entries'

    # 主键和关联
    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    food_id = Column(Integer, ForeignKey('foods.id', ondelete='RESTRICT'), nullable=False)

    # 时间信息
    consumed_date = Column(Date, nullable=False, default=date.today)
    consumed_time = Column(Time, nullable=True)
    meal_type = Column(String(20), nullable=False, default=MealType.OTHER.value)

    # 摄入量信息
    weight_grams = Column(PreciseDecimal, nullable=False)  # 实际摄入重量(克)
    serving_description = Column(String(100), nullable=True)  # 份量描述，如"1个苹果"

    # 烹饪和准备方式
    cooking_method = Column(String(20), nullable=True, default=CookingMethod.RAW.value)
    preparation_notes = Column(Text, nullable=True)  # 准备备注

    # 计算得出的营养成分（避免重复计算）
    calculated_calories = Column(PreciseDecimal, nullable=False)
    calculated_protein = Column(PreciseDecimal, nullable=False)
    calculated_carbs = Column(PreciseDecimal, nullable=False)
    calculated_fat = Column(PreciseDecimal, nullable=False)
    calculated_fiber = Column(PreciseDecimal, nullable=False, default=0)
    calculated_sodium = Column(PreciseDecimal, nullable=False, default=0)

    # 用户评价和反馈
    user_rating = Column(SmallInteger, nullable=True)  # 用户评分 (1-5)
    taste_rating = Column(SmallInteger, nullable=True)  # 口味评分 (1-5)
    satisfaction_level = Column(SmallInteger, nullable=True)  # 饱腹感 (1-5)
    notes = Column(Text, nullable=True)  # 用户备注

    # 数据来源和状态
    data_source = Column(String(50), nullable=True, default='manual')  # 数据来源
    is_estimated = Column(Boolean, nullable=False, default=False)  # 是否为估算值
    confidence_level = Column(SmallInteger, nullable=True, default=5)  # 置信度 (1-5)

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="food_entries")
    food = relationship("Food", back_populates="food_entries")

    # 索引
    __table_args__ = (
        Index('idx_food_entry_user_date', 'user_id', 'consumed_date'),
        Index('idx_food_entry_meal_type', 'meal_type'),
        Index('idx_food_entry_date_meal', 'consumed_date', 'meal_type'),
        UniqueConstraint('user_id', 'consumed_date', 'consumed_time', 'food_id',
                        name='unique_user_datetime_food'),
        CheckConstraint('weight_grams > 0', name='check_weight_positive'),
        CheckConstraint('calculated_calories >= 0', name='check_calories_nonnegative'),
        CheckConstraint('user_rating >= 1 AND user_rating <= 5', name='check_rating_range'),
    )

    @validates('meal_type')
    def validate_meal_type(self, key, meal_type):
        """验证餐次类型"""
        if meal_type not in [meal.value for meal in MealType]:
            raise ValidationError(f"无效的餐次类型: {meal_type}")
        return meal_type

    @validates('cooking_method')
    def validate_cooking_method(self, key, method):
        """验证烹饪方式"""
        if method and method not in [cooking.value for cooking in CookingMethod]:
            raise ValidationError(f"无效的烹饪方式: {method}")
        return method

    def calculate_nutrition(self):
        """根据食物和重量计算营养成分"""
        if not self.food or not self.weight_grams:
            return

        nutrition = self.food.calculate_nutrition_for_weight(float(self.weight_grams))

        self.calculated_calories = nutrition['calories']
        self.calculated_protein = nutrition['protein']
        self.calculated_carbs = nutrition['carbs']
        self.calculated_fat = nutrition['fat']
        self.calculated_fiber = nutrition['fiber']
        self.calculated_sodium = nutrition['sodium']

    def get_nutrition_summary(self) -> Dict[str, float]:
        """获取营养摘要"""
        return {
            'calories': float(self.calculated_calories or 0),
            'protein': float(self.calculated_protein or 0),
            'carbs': float(self.calculated_carbs or 0),
            'fat': float(self.calculated_fat or 0),
            'fiber': float(self.calculated_fiber or 0),
            'sodium': float(self.calculated_sodium or 0),
        }

    def get_macro_percentages(self) -> Dict[str, float]:
        """获取宏量营养素热量占比"""
        if not self.calculated_calories or self.calculated_calories == 0:
            return {'protein': 0, 'carbs': 0, 'fat': 0}

        total_calories = float(self.calculated_calories)
        protein_calories = float(self.calculated_protein) * NutritionConstants.PROTEIN_KCAL_PER_GRAM
        carb_calories = float(self.calculated_carbs) * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM
        fat_calories = float(self.calculated_fat) * NutritionConstants.FAT_KCAL_PER_GRAM

        return {
            'protein': (protein_calories / total_calories) * 100,
            'carbs': (carb_calories / total_calories) * 100,
            'fat': (fat_calories / total_calories) * 100,
        }

    @hybrid_property
    def meal_type_display(self):
        """餐次类型显示名称"""
        meal_names = {
            MealType.BREAKFAST.value: "早餐",
            MealType.MORNING_SNACK.value: "上午加餐",
            MealType.LUNCH.value: "午餐",
            MealType.AFTERNOON_SNACK.value: "下午加餐",
            MealType.DINNER.value: "晚餐",
            MealType.EVENING_SNACK.value: "晚间加餐",
            MealType.LATE_NIGHT.value: "夜宵",
            MealType.PRE_WORKOUT.value: "训前",
            MealType.POST_WORKOUT.value: "训后",
            MealType.OTHER.value: "其他",
        }
        return meal_names.get(self.meal_type, self.meal_type)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'uuid': self.uuid,
            'user_id': self.user_id,
            'food': self.food.to_dict() if self.food else None,
            'consumption_info': {
                'consumed_date': self.consumed_date.isoformat() if self.consumed_date else None,
                'consumed_time': self.consumed_time.isoformat() if self.consumed_time else None,
                'meal_type': self.meal_type,
                'meal_type_display': self.meal_type_display,
                'weight_grams': float(self.weight_grams),
                'serving_description': self.serving_description,
                'cooking_method': self.cooking_method,
                'preparation_notes': self.preparation_notes,
            },
            'nutrition': self.get_nutrition_summary(),
            'macro_percentages': self.get_macro_percentages(),
            'user_feedback': {
                'user_rating': self.user_rating,
                'taste_rating': self.taste_rating,
                'satisfaction_level': self.satisfaction_level,
                'notes': self.notes,
            },
            'data_quality': {
                'data_source': self.data_source,
                'is_estimated': self.is_estimated,
                'confidence_level': self.confidence_level,
            },
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<FoodEntry(id={self.id}, user_id={self.user_id}, food='{self.food.name if self.food else None}', date={self.consumed_date})>"


class NutritionGoal(Base):
    """
    营养目标设置模型

    用户的个性化营养目标和计划
    """
    __tablename__ = 'nutrition_goals'

    # 主键和关联
    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)

    # 目标基础信息
    name = Column(String(100), nullable=False)  # 目标名称
    description = Column(Text, nullable=True)  # 目标描述
    goal_type = Column(String(20), nullable=False, default=NutritionGoalType.MAINTENANCE.value)

    # 时间范围
    start_date = Column(Date, nullable=False, default=date.today)
    end_date = Column(Date, nullable=True)  # 如果为空则表示长期目标
    target_weeks = Column(SmallInteger, nullable=True)  # 目标周数

    # 热量目标
    daily_calorie_target = Column(Integer, nullable=False)
    calorie_tolerance = Column(SmallInteger, nullable=False, default=100)  # 热量容差

    # 宏量营养素目标 (绝对值)
    daily_protein_target_g = Column(PreciseDecimal, nullable=False)
    daily_carbs_target_g = Column(PreciseDecimal, nullable=False)
    daily_fat_target_g = Column(PreciseDecimal, nullable=False)
    daily_fiber_target_g = Column(PreciseDecimal, nullable=True, default=25)

    # 宏量营养素目标 (百分比)
    protein_percentage_target = Column(PreciseDecimal, nullable=False, default=25)
    carbs_percentage_target = Column(PreciseDecimal, nullable=False, default=50)
    fat_percentage_target = Column(PreciseDecimal, nullable=False, default=25)

    # 微量营养素目标
    daily_sodium_max_mg = Column(Integer, nullable=True, default=2300)
    daily_sugar_max_g = Column(PreciseDecimal, nullable=True, default=50)
    daily_water_target_ml = Column(Integer, nullable=True)

    # 维生素目标
    daily_vitamin_a_target_ug = Column(PreciseDecimal, nullable=True)
    daily_vitamin_c_target_mg = Column(PreciseDecimal, nullable=True)
    daily_vitamin_d_target_ug = Column(PreciseDecimal, nullable=True)
    daily_calcium_target_mg = Column(PreciseDecimal, nullable=True)
    daily_iron_target_mg = Column(PreciseDecimal, nullable=True)

    # 餐次分配 (百分比)
    breakfast_percentage = Column(PreciseDecimal, nullable=False, default=25)
    lunch_percentage = Column(PreciseDecimal, nullable=False, default=35)
    dinner_percentage = Column(PreciseDecimal, nullable=False, default=30)
    snacks_percentage = Column(PreciseDecimal, nullable=False, default=10)

    # 目标状态和偏好
    is_active = Column(Boolean, nullable=False, default=True)
    is_primary = Column(Boolean, nullable=False, default=False)  # 是否为主要目标
    priority = Column(SmallInteger, nullable=False, default=1)  # 优先级 (1-5)

    # 自动调整设置
    auto_adjust_enabled = Column(Boolean, nullable=False, default=True)
    adjustment_frequency_days = Column(SmallInteger, nullable=False, default=7)
    last_adjustment_date = Column(Date, nullable=True)

    # 目标达成情况
    adherence_score = Column(PreciseDecimal, nullable=True, default=0)  # 遵守度评分 (0-100)
    average_daily_accuracy = Column(PreciseDecimal, nullable=True, default=0)  # 平均日准确度
    consecutive_success_days = Column(SmallInteger, nullable=False, default=0)

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="nutrition_goals")
    daily_nutrition_summaries = relationship("DailyNutritionSummary", back_populates="nutrition_goal", lazy="dynamic")

    # 索引
    __table_args__ = (
        Index('idx_nutrition_goal_user_active', 'user_id', 'is_active'),
        Index('idx_nutrition_goal_dates', 'start_date', 'end_date'),
        Index('idx_nutrition_goal_type', 'goal_type'),
        CheckConstraint('daily_calorie_target > 0', name='check_calorie_target_positive'),
        CheckConstraint('protein_percentage_target + carbs_percentage_target + fat_percentage_target = 100',
                       name='check_macro_percentages_sum'),
        CheckConstraint('adherence_score >= 0 AND adherence_score <= 100', name='check_adherence_score_range'),
        CheckConstraint('priority >= 1 AND priority <= 5', name='check_priority_range'),
    )

    @validates('goal_type')
    def validate_goal_type(self, key, goal_type):
        """验证目标类型"""
        if goal_type not in [goal.value for goal in NutritionGoalType]:
            raise ValidationError(f"无效的营养目标类型: {goal_type}")
        return goal_type

    def calculate_meal_targets(self) -> Dict[str, Dict[str, float]]:
        """计算各餐次的目标值"""
        meals = {
            'breakfast': float(self.breakfast_percentage) / 100,
            'lunch': float(self.lunch_percentage) / 100,
            'dinner': float(self.dinner_percentage) / 100,
            'snacks': float(self.snacks_percentage) / 100,
        }

        targets = {}
        for meal, percentage in meals.items():
            targets[meal] = {
                'calories': self.daily_calorie_target * percentage,
                'protein_g': float(self.daily_protein_target_g) * percentage,
                'carbs_g': float(self.daily_carbs_target_g) * percentage,
                'fat_g': float(self.daily_fat_target_g) * percentage,
            }

        return targets

    def is_goal_active(self, check_date: date = None) -> bool:
        """检查目标是否在指定日期有效"""
        if not self.is_active:
            return False

        if check_date is None:
            check_date = date.today()

        if check_date < self.start_date:
            return False

        if self.end_date and check_date > self.end_date:
            return False

        return True

    def calculate_daily_accuracy(self, actual_nutrition: Dict[str, float]) -> float:
        """
        计算某日的营养目标准确度

        Args:
            actual_nutrition: 实际营养摄入

        Returns:
            准确度评分 (0-100)
        """
        scores = []

        # 热量准确度
        calorie_diff = abs(actual_nutrition.get('calories', 0) - self.daily_calorie_target)
        calorie_accuracy = max(0, 100 - (calorie_diff / self.daily_calorie_target) * 100)
        scores.append(calorie_accuracy)

        # 宏量营养素准确度
        macro_targets = {
            'protein': float(self.daily_protein_target_g),
            'carbs': float(self.daily_carbs_target_g),
            'fat': float(self.daily_fat_target_g),
        }

        for nutrient, target in macro_targets.items():
            actual = actual_nutrition.get(nutrient, 0)
            if target > 0:
                diff_ratio = abs(actual - target) / target
                accuracy = max(0, 100 - (diff_ratio * 100))
                scores.append(accuracy)

        return sum(scores) / len(scores) if scores else 0

    def update_adherence_score(self, recent_days: int = 7):
        """
        更新遵守度评分

        Args:
            recent_days: 统计最近几天的数据
        """
        # 这里需要查询最近的营养摘要数据
        # 实际实现时需要与DailyNutritionSummary表关联查询
        pass

    def get_progress_summary(self, days: int = 7) -> Dict[str, Any]:
        """
        获取目标进度摘要

        Args:
            days: 统计天数

        Returns:
            进度摘要
        """
        return {
            'goal_info': {
                'name': self.name,
                'type': self.goal_type,
                'start_date': self.start_date.isoformat(),
                'end_date': self.end_date.isoformat() if self.end_date else None,
                'is_active': self.is_active,
            },
            'targets': {
                'daily_calories': self.daily_calorie_target,
                'daily_protein_g': float(self.daily_protein_target_g),
                'daily_carbs_g': float(self.daily_carbs_target_g),
                'daily_fat_g': float(self.daily_fat_target_g),
            },
            'performance': {
                'adherence_score': float(self.adherence_score or 0),
                'average_accuracy': float(self.average_daily_accuracy or 0),
                'consecutive_success_days': self.consecutive_success_days,
            },
            'meal_distribution': self.calculate_meal_targets(),
        }

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'uuid': self.uuid,
            'user_id': self.user_id,
            'goal_info': {
                'name': self.name,
                'description': self.description,
                'goal_type': self.goal_type,
                'is_active': self.is_active,
                'is_primary': self.is_primary,
                'priority': self.priority,
            },
            'time_range': {
                'start_date': self.start_date.isoformat() if self.start_date else None,
                'end_date': self.end_date.isoformat() if self.end_date else None,
                'target_weeks': self.target_weeks,
            },
            'targets': {
                'daily_calorie_target': self.daily_calorie_target,
                'calorie_tolerance': self.calorie_tolerance,
                'macros_absolute': {
                    'protein_g': float(self.daily_protein_target_g),
                    'carbs_g': float(self.daily_carbs_target_g),
                    'fat_g': float(self.daily_fat_target_g),
                    'fiber_g': float(self.daily_fiber_target_g or 0),
                },
                'macros_percentage': {
                    'protein': float(self.protein_percentage_target),
                    'carbs': float(self.carbs_percentage_target),
                    'fat': float(self.fat_percentage_target),
                },
                'other_nutrients': {
                    'sodium_max_mg': self.daily_sodium_max_mg,
                    'sugar_max_g': float(self.daily_sugar_max_g or 0),
                    'water_target_ml': self.daily_water_target_ml,
                },
            },
            'meal_distribution': {
                'breakfast_percentage': float(self.breakfast_percentage),
                'lunch_percentage': float(self.lunch_percentage),
                'dinner_percentage': float(self.dinner_percentage),
                'snacks_percentage': float(self.snacks_percentage),
            },
            'auto_adjust': {
                'enabled': self.auto_adjust_enabled,
                'frequency_days': self.adjustment_frequency_days,
                'last_adjustment_date': self.last_adjustment_date.isoformat() if self.last_adjustment_date else None,
            },
            'performance': {
                'adherence_score': float(self.adherence_score or 0),
                'average_daily_accuracy': float(self.average_daily_accuracy or 0),
                'consecutive_success_days': self.consecutive_success_days,
            },
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<NutritionGoal(id={self.id}, user_id={self.user_id}, name='{self.name}', type='{self.goal_type}')>"


class DailyNutritionSummary(Base):
    """
    每日营养摄入汇总模型

    每天的营养摄入总结和分析
    """
    __tablename__ = 'daily_nutrition_summaries'

    # 主键和关联
    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    nutrition_goal_id = Column(Integer, ForeignKey('nutrition_goals.id', ondelete='SET NULL'), nullable=True)

    # 日期
    summary_date = Column(Date, nullable=False, default=date.today)

    # 总体营养摄入
    total_calories = Column(PreciseDecimal, nullable=False, default=0)
    total_protein_g = Column(PreciseDecimal, nullable=False, default=0)
    total_carbs_g = Column(PreciseDecimal, nullable=False, default=0)
    total_fat_g = Column(PreciseDecimal, nullable=False, default=0)
    total_fiber_g = Column(PreciseDecimal, nullable=False, default=0)
    total_sugar_g = Column(PreciseDecimal, nullable=False, default=0)
    total_sodium_mg = Column(PreciseDecimal, nullable=False, default=0)

    # 维生素摄入
    total_vitamin_a_ug = Column(PreciseDecimal, nullable=True, default=0)
    total_vitamin_c_mg = Column(PreciseDecimal, nullable=True, default=0)
    total_vitamin_d_ug = Column(PreciseDecimal, nullable=True, default=0)

    # 矿物质摄入
    total_calcium_mg = Column(PreciseDecimal, nullable=True, default=0)
    total_iron_mg = Column(PreciseDecimal, nullable=True, default=0)
    total_potassium_mg = Column(PreciseDecimal, nullable=True, default=0)

    # 餐次分布
    breakfast_calories = Column(PreciseDecimal, nullable=False, default=0)
    lunch_calories = Column(PreciseDecimal, nullable=False, default=0)
    dinner_calories = Column(PreciseDecimal, nullable=False, default=0)
    snacks_calories = Column(PreciseDecimal, nullable=False, default=0)

    # 与目标的对比
    calorie_target_adherence = Column(PreciseDecimal, nullable=True)  # 热量目标遵守度 (0-100)
    protein_target_adherence = Column(PreciseDecimal, nullable=True)  # 蛋白质目标遵守度
    carbs_target_adherence = Column(PreciseDecimal, nullable=True)    # 碳水目标遵守度
    fat_target_adherence = Column(PreciseDecimal, nullable=True)      # 脂肪目标遵守度
    overall_target_adherence = Column(PreciseDecimal, nullable=True)  # 整体目标遵守度

    # 营养质量评分
    nutrition_quality_score = Column(SmallInteger, nullable=True, default=50)  # 营养质量评分 (0-100)
    dietary_variety_score = Column(SmallInteger, nullable=True, default=50)    # 饮食多样性评分
    processed_food_ratio = Column(PreciseDecimal, nullable=True, default=0)    # 加工食品比例

    # 食物统计
    total_food_items = Column(SmallInteger, nullable=False, default=0)  # 总食物条目数
    unique_foods_count = Column(SmallInteger, nullable=False, default=0)  # 不同食物种类数
    meal_count = Column(SmallInteger, nullable=False, default=0)  # 餐次数量

    # 用户行为分析
    eating_window_hours = Column(PreciseDecimal, nullable=True)  # 进食窗口（小时）
    first_meal_time = Column(Time, nullable=True)  # 第一餐时间
    last_meal_time = Column(Time, nullable=True)   # 最后一餐时间
    longest_fasting_period_hours = Column(PreciseDecimal, nullable=True)  # 最长禁食时间

    # 数据完整性
    data_completeness_score = Column(SmallInteger, nullable=False, default=100)  # 数据完整性 (0-100)
    estimated_entries_count = Column(SmallInteger, nullable=False, default=0)     # 估算条目数
    has_incomplete_data = Column(Boolean, nullable=False, default=False)

    # 自动分析标记
    auto_calculated = Column(Boolean, nullable=False, default=True)
    calculation_version = Column(String(10), nullable=True, default='1.0')

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="daily_nutrition_summaries")
    nutrition_goal = relationship("NutritionGoal", back_populates="daily_nutrition_summaries")

    # 索引
    __table_args__ = (
        Index('idx_daily_nutrition_user_date', 'user_id', 'summary_date'),
        Index('idx_daily_nutrition_date', 'summary_date'),
        UniqueConstraint('user_id', 'summary_date', name='unique_user_daily_summary'),
        CheckConstraint('total_calories >= 0', name='check_total_calories_nonnegative'),
        CheckConstraint('nutrition_quality_score >= 0 AND nutrition_quality_score <= 100',
                       name='check_quality_score_range'),
        CheckConstraint('data_completeness_score >= 0 AND data_completeness_score <= 100',
                       name='check_completeness_score_range'),
    )

    @hybrid_property
    def macro_distribution(self) -> Dict[str, float]:
        """宏量营养素分布百分比"""
        if not self.total_calories or self.total_calories == 0:
            return {'protein': 0, 'carbs': 0, 'fat': 0}

        total_calories = float(self.total_calories)
        protein_calories = float(self.total_protein_g) * NutritionConstants.PROTEIN_KCAL_PER_GRAM
        carb_calories = float(self.total_carbs_g) * NutritionConstants.CARBOHYDRATE_KCAL_PER_GRAM
        fat_calories = float(self.total_fat_g) * NutritionConstants.FAT_KCAL_PER_GRAM

        return {
            'protein': (protein_calories / total_calories) * 100,
            'carbs': (carb_calories / total_calories) * 100,
            'fat': (fat_calories / total_calories) * 100,
        }

    @hybrid_property
    def meal_distribution(self) -> Dict[str, float]:
        """餐次热量分布百分比"""
        if not self.total_calories or self.total_calories == 0:
            return {'breakfast': 0, 'lunch': 0, 'dinner': 0, 'snacks': 0}

        total = float(self.total_calories)
        return {
            'breakfast': (float(self.breakfast_calories) / total) * 100,
            'lunch': (float(self.lunch_calories) / total) * 100,
            'dinner': (float(self.dinner_calories) / total) * 100,
            'snacks': (float(self.snacks_calories) / total) * 100,
        }

    def calculate_nutrition_quality_score(self) -> int:
        """
        计算营养质量评分

        Returns:
            营养质量评分 (0-100)
        """
        if not self.total_calories or self.total_calories == 0:
            return 0

        score = 0

        # 基础分 40分 - 宏量营养素平衡
        macro_dist = self.macro_distribution

        # 蛋白质评分 (20-35%为最佳)
        protein_pct = macro_dist['protein']
        if 20 <= protein_pct <= 35:
            score += 15
        elif 15 <= protein_pct < 20 or 35 < protein_pct <= 40:
            score += 10
        elif protein_pct >= 10:
            score += 5

        # 碳水化合物评分 (45-65%为最佳)
        carb_pct = macro_dist['carbs']
        if 45 <= carb_pct <= 65:
            score += 15
        elif 35 <= carb_pct < 45 or 65 < carb_pct <= 75:
            score += 10
        elif carb_pct >= 25:
            score += 5

        # 脂肪评分 (20-35%为最佳)
        fat_pct = macro_dist['fat']
        if 20 <= fat_pct <= 35:
            score += 10
        elif 15 <= fat_pct < 20 or 35 < fat_pct <= 40:
            score += 7
        elif fat_pct >= 10:
            score += 3

        # 膳食纤维评分 20分
        fiber_per_1000_cal = (float(self.total_fiber_g) / float(self.total_calories)) * 1000
        if fiber_per_1000_cal >= 14:  # 推荐每1000卡14g膳食纤维
            score += 20
        elif fiber_per_1000_cal >= 10:
            score += 15
        elif fiber_per_1000_cal >= 7:
            score += 10
        elif fiber_per_1000_cal >= 5:
            score += 5

        # 钠含量评分 15分 (越少越好)
        sodium_per_cal = (float(self.total_sodium_mg) / float(self.total_calories))
        if sodium_per_cal <= 1.0:  # 每卡路里少于1mg钠
            score += 15
        elif sodium_per_cal <= 1.5:
            score += 12
        elif sodium_per_cal <= 2.0:
            score += 8
        elif sodium_per_cal <= 2.5:
            score += 4

        # 饮食多样性评分 15分
        if self.unique_foods_count >= 15:
            score += 15
        elif self.unique_foods_count >= 12:
            score += 12
        elif self.unique_foods_count >= 8:
            score += 8
        elif self.unique_foods_count >= 5:
            score += 4

        # 加工食品惩罚 最多扣10分
        if self.processed_food_ratio:
            processed_penalty = min(10, float(self.processed_food_ratio) * 20)
            score = max(0, score - processed_penalty)

        return min(100, score)

    def get_target_comparison(self) -> Dict[str, Any]:
        """获取与目标的对比分析"""
        if not self.nutrition_goal:
            return {}

        goal = self.nutrition_goal

        return {
            'calories': {
                'actual': float(self.total_calories),
                'target': goal.daily_calorie_target,
                'difference': float(self.total_calories) - goal.daily_calorie_target,
                'adherence': float(self.calorie_target_adherence or 0),
                'status': self._get_adherence_status(self.calorie_target_adherence),
            },
            'protein': {
                'actual_g': float(self.total_protein_g),
                'target_g': float(goal.daily_protein_target_g),
                'difference_g': float(self.total_protein_g) - float(goal.daily_protein_target_g),
                'adherence': float(self.protein_target_adherence or 0),
                'status': self._get_adherence_status(self.protein_target_adherence),
            },
            'carbs': {
                'actual_g': float(self.total_carbs_g),
                'target_g': float(goal.daily_carbs_target_g),
                'difference_g': float(self.total_carbs_g) - float(goal.daily_carbs_target_g),
                'adherence': float(self.carbs_target_adherence or 0),
                'status': self._get_adherence_status(self.carbs_target_adherence),
            },
            'fat': {
                'actual_g': float(self.total_fat_g),
                'target_g': float(goal.daily_fat_target_g),
                'difference_g': float(self.total_fat_g) - float(goal.daily_fat_target_g),
                'adherence': float(self.fat_target_adherence or 0),
                'status': self._get_adherence_status(self.fat_target_adherence),
            },
            'overall': {
                'adherence': float(self.overall_target_adherence or 0),
                'status': self._get_adherence_status(self.overall_target_adherence),
            }
        }

    def _get_adherence_status(self, adherence: Optional[Decimal]) -> str:
        """根据遵守度获取状态"""
        if not adherence:
            return 'unknown'

        adherence_value = float(adherence)
        if adherence_value >= 90:
            return 'excellent'
        elif adherence_value >= 80:
            return 'good'
        elif adherence_value >= 70:
            return 'fair'
        elif adherence_value >= 60:
            return 'poor'
        else:
            return 'very_poor'

    def get_nutrition_insights(self) -> List[str]:
        """获取营养洞察和建议"""
        insights = []

        # 热量分析
        if self.nutrition_goal:
            calorie_diff = float(self.total_calories) - self.nutrition_goal.daily_calorie_target
            if calorie_diff > 200:
                insights.append(f"今日热量摄入超出目标 {abs(calorie_diff):.0f} 卡路里")
            elif calorie_diff < -200:
                insights.append(f"今日热量摄入低于目标 {abs(calorie_diff):.0f} 卡路里")

        # 宏量营养素分析
        macro_dist = self.macro_distribution
        if macro_dist['protein'] < 20:
            insights.append("蛋白质摄入偏低，建议增加优质蛋白质食物")
        elif macro_dist['protein'] > 35:
            insights.append("蛋白质摄入较高，注意营养平衡")

        if macro_dist['carbs'] < 30:
            insights.append("碳水化合物摄入偏低，可能影响运动表现")
        elif macro_dist['carbs'] > 70:
            insights.append("碳水化合物摄入较高，建议控制精制糖类")

        # 膳食纤维分析
        if self.total_calories and self.total_calories > 0:
            fiber_density = (float(self.total_fiber_g) / float(self.total_calories)) * 1000
            if fiber_density < 10:
                insights.append("膳食纤维摄入不足，建议多吃蔬菜水果和全谷物")

        # 钠摄入分析
        if self.total_sodium_mg and float(self.total_sodium_mg) > 2300:
            insights.append("钠摄入量偏高，建议减少加工食品和调料使用")

        # 饮食多样性分析
        if self.unique_foods_count < 8:
            insights.append("饮食种类偏少，建议增加食物多样性")

        # 餐次分布分析
        meal_dist = self.meal_distribution
        if meal_dist['breakfast'] < 15:
            insights.append("早餐热量偏低，早餐是重要的一餐")
        elif meal_dist['dinner'] > 40:
            insights.append("晚餐热量偏高，建议适当控制")

        return insights

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'uuid': self.uuid,
            'user_id': self.user_id,
            'nutrition_goal_id': self.nutrition_goal_id,
            'summary_date': self.summary_date.isoformat() if self.summary_date else None,
            'total_nutrition': {
                'calories': float(self.total_calories),
                'protein_g': float(self.total_protein_g),
                'carbs_g': float(self.total_carbs_g),
                'fat_g': float(self.total_fat_g),
                'fiber_g': float(self.total_fiber_g),
                'sugar_g': float(self.total_sugar_g),
                'sodium_mg': float(self.total_sodium_mg),
            },
            'vitamins': {
                'vitamin_a_ug': float(self.total_vitamin_a_ug or 0),
                'vitamin_c_mg': float(self.total_vitamin_c_mg or 0),
                'vitamin_d_ug': float(self.total_vitamin_d_ug or 0),
            },
            'minerals': {
                'calcium_mg': float(self.total_calcium_mg or 0),
                'iron_mg': float(self.total_iron_mg or 0),
                'potassium_mg': float(self.total_potassium_mg or 0),
            },
            'macro_distribution': self.macro_distribution,
            'meal_distribution': {
                'calories': self.meal_distribution,
                'actual_values': {
                    'breakfast': float(self.breakfast_calories),
                    'lunch': float(self.lunch_calories),
                    'dinner': float(self.dinner_calories),
                    'snacks': float(self.snacks_calories),
                }
            },
            'target_adherence': {
                'calorie': float(self.calorie_target_adherence or 0),
                'protein': float(self.protein_target_adherence or 0),
                'carbs': float(self.carbs_target_adherence or 0),
                'fat': float(self.fat_target_adherence or 0),
                'overall': float(self.overall_target_adherence or 0),
            },
            'quality_scores': {
                'nutrition_quality': self.nutrition_quality_score,
                'dietary_variety': self.dietary_variety_score,
                'processed_food_ratio': float(self.processed_food_ratio or 0),
            },
            'eating_patterns': {
                'eating_window_hours': float(self.eating_window_hours or 0),
                'first_meal_time': self.first_meal_time.isoformat() if self.first_meal_time else None,
                'last_meal_time': self.last_meal_time.isoformat() if self.last_meal_time else None,
                'longest_fasting_hours': float(self.longest_fasting_period_hours or 0),
            },
            'statistics': {
                'total_food_items': self.total_food_items,
                'unique_foods_count': self.unique_foods_count,
                'meal_count': self.meal_count,
                'estimated_entries': self.estimated_entries_count,
            },
            'data_quality': {
                'completeness_score': self.data_completeness_score,
                'has_incomplete_data': self.has_incomplete_data,
                'auto_calculated': self.auto_calculated,
                'calculation_version': self.calculation_version,
            },
            'insights': self.get_nutrition_insights(),
            'target_comparison': self.get_target_comparison(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<DailyNutritionSummary(id={self.id}, user_id={self.user_id}, date={self.summary_date}, calories={self.total_calories})>"


class Recipe(Base):
    """
    食谱模型

    用户创建和分享的食谱
    """
    __tablename__ = 'recipes'

    # 主键和基础信息
    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)

    # 食谱基本信息
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    instructions = Column(Text, nullable=False)  # 制作步骤

    # 分类和标签
    category = Column(String(20), nullable=False, default=FoodCategory.OTHER.value)
    cuisine_type = Column(String(50), nullable=True)  # 菜系类型
    meal_type = Column(String(20), nullable=True)  # 适用餐次
    tags = Column(JSON, nullable=True)  # 标签列表

    # 制作信息
    prep_time_minutes = Column(SmallInteger, nullable=True)  # 准备时间
    cook_time_minutes = Column(SmallInteger, nullable=True)  # 烹饪时间
    total_time_minutes = Column(SmallInteger, nullable=True)  # 总时间
    difficulty_level = Column(SmallInteger, nullable=False, default=3)  # 难度等级 (1-5)

    # 份量信息
    servings = Column(SmallInteger, nullable=False, default=1)
    serving_size_description = Column(String(100), nullable=True)

    # 营养信息 (每份)
    calories_per_serving = Column(PreciseDecimal, nullable=True)
    protein_per_serving = Column(PreciseDecimal, nullable=True)
    carbs_per_serving = Column(PreciseDecimal, nullable=True)
    fat_per_serving = Column(PreciseDecimal, nullable=True)
    fiber_per_serving = Column(PreciseDecimal, nullable=True)

    # 评级和反馈
    user_rating = Column(SmallInteger, nullable=True)  # 创建者评分 (1-5)
    average_rating = Column(PreciseDecimal, nullable=True, default=0)  # 平均评分
    rating_count = Column(Integer, nullable=False, default=0)  # 评分数量

    # 使用统计
    made_count = Column(Integer, nullable=False, default=0)  # 制作次数
    favorite_count = Column(Integer, nullable=False, default=0)  # 收藏次数
    share_count = Column(Integer, nullable=False, default=0)  # 分享次数

    # 状态和可见性
    is_active = Column(Boolean, nullable=False, default=True)
    is_public = Column(Boolean, nullable=False, default=False)  # 是否公开
    is_featured = Column(Boolean, nullable=False, default=False)  # 是否推荐

    # 营养标签
    is_vegetarian = Column(Boolean, nullable=False, default=False)
    is_vegan = Column(Boolean, nullable=False, default=False)
    is_gluten_free = Column(Boolean, nullable=False, default=False)
    is_dairy_free = Column(Boolean, nullable=False, default=False)
    is_low_carb = Column(Boolean, nullable=False, default=False)
    is_high_protein = Column(Boolean, nullable=False, default=False)

    # 媒体文件
    image_url = Column(String(500), nullable=True)
    video_url = Column(String(500), nullable=True)

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="recipes")
    recipe_ingredients = relationship("RecipeIngredient", back_populates="recipe", cascade="all, delete-orphan", lazy="dynamic")
    recipe_ratings = relationship("RecipeRating", back_populates="recipe", cascade="all, delete-orphan", lazy="dynamic")

    # 索引
    __table_args__ = (
        Index('idx_recipe_user_active', 'user_id', 'is_active'),
        Index('idx_recipe_public_featured', 'is_public', 'is_featured'),
        Index('idx_recipe_category_type', 'category', 'meal_type'),
        Index('idx_recipe_ratings', 'average_rating', 'rating_count'),
        CheckConstraint('servings > 0', name='check_servings_positive'),
        CheckConstraint('difficulty_level >= 1 AND difficulty_level <= 5', name='check_difficulty_range'),
        CheckConstraint('average_rating >= 0 AND average_rating <= 5', name='check_average_rating_range'),
    )

    def calculate_total_nutrition(self) -> Dict[str, Decimal]:
        """计算整个食谱的营养成分"""
        total_nutrition = {
            'calories': Decimal('0'),
            'protein': Decimal('0'),
            'carbs': Decimal('0'),
            'fat': Decimal('0'),
            'fiber': Decimal('0'),
            'sodium': Decimal('0'),
        }

        for ingredient in self.recipe_ingredients:
            if ingredient.food:
                nutrition = ingredient.food.calculate_nutrition_for_weight(
                    float(ingredient.amount_grams)
                )
                for key in total_nutrition:
                    total_nutrition[key] += nutrition.get(key, Decimal('0'))

        return total_nutrition

    def calculate_per_serving_nutrition(self) -> Dict[str, Decimal]:
        """计算每份的营养成分"""
        total_nutrition = self.calculate_total_nutrition()
        servings = Decimal(str(self.servings))

        return {
            key: value / servings for key, value in total_nutrition.items()
        }

    def update_nutrition_info(self):
        """更新营养信息"""
        per_serving = self.calculate_per_serving_nutrition()

        self.calories_per_serving = per_serving['calories']
        self.protein_per_serving = per_serving['protein']
        self.carbs_per_serving = per_serving['carbs']
        self.fat_per_serving = per_serving['fat']
        self.fiber_per_serving = per_serving['fiber']

    def update_dietary_labels(self):
        """更新膳食标签"""
        # 基于配料自动判断膳食标签
        ingredients_info = []
        for ingredient in self.recipe_ingredients:
            if ingredient.food:
                ingredients_info.append({
                    'category': ingredient.food.category,
                    'name': ingredient.food.name.lower(),
                })

        # 素食判断
        meat_categories = [FoodCategory.MEAT_POULTRY.value, FoodCategory.FISH_SEAFOOD.value]
        has_meat = any(info['category'] in meat_categories for info in ingredients_info)
        self.is_vegetarian = not has_meat

        # 纯素判断
        animal_categories = meat_categories + [FoodCategory.DAIRY.value, FoodCategory.EGGS.value]
        has_animal_products = any(info['category'] in animal_categories for info in ingredients_info)
        self.is_vegan = not has_animal_products

        # 高蛋白判断（每份蛋白质超过20g）
        if self.protein_per_serving:
            self.is_high_protein = float(self.protein_per_serving) >= 20

        # 低碳水判断（每份碳水少于15g）
        if self.carbs_per_serving:
            self.is_low_carb = float(self.carbs_per_serving) <= 15

    def add_rating(self, rating: int, user_id: int) -> bool:
        """
        添加评分

        Args:
            rating: 评分 (1-5)
            user_id: 用户ID

        Returns:
            是否添加成功
        """
        if not (1 <= rating <= 5):
            return False

        # 这里需要实际的数据库操作来添加评分
        # 并更新平均评分和评分数量

        return True

    def get_difficulty_display(self) -> str:
        """获取难度显示名称"""
        difficulty_names = {
            1: "非常简单",
            2: "简单",
            3: "中等",
            4: "困难",
            5: "非常困难"
        }
        return difficulty_names.get(self.difficulty_level, "未知")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'uuid': self.uuid,
            'user_id': self.user_id,
            'basic_info': {
                'name': self.name,
                'description': self.description,
                'instructions': self.instructions,
                'category': self.category,
                'cuisine_type': self.cuisine_type,
                'meal_type': self.meal_type,
                'tags': self.tags,
            },
            'preparation': {
                'prep_time_minutes': self.prep_time_minutes,
                'cook_time_minutes': self.cook_time_minutes,
                'total_time_minutes': self.total_time_minutes,
                'difficulty_level': self.difficulty_level,
                'difficulty_display': self.get_difficulty_display(),
                'servings': self.servings,
                'serving_size_description': self.serving_size_description,
            },
            'nutrition_per_serving': {
                'calories': float(self.calories_per_serving or 0),
                'protein': float(self.protein_per_serving or 0),
                'carbs': float(self.carbs_per_serving or 0),
                'fat': float(self.fat_per_serving or 0),
                'fiber': float(self.fiber_per_serving or 0),
            },
            'dietary_labels': {
                'is_vegetarian': self.is_vegetarian,
                'is_vegan': self.is_vegan,
                'is_gluten_free': self.is_gluten_free,
                'is_dairy_free': self.is_dairy_free,
                'is_low_carb': self.is_low_carb,
                'is_high_protein': self.is_high_protein,
            },
            'ratings': {
                'user_rating': self.user_rating,
                'average_rating': float(self.average_rating or 0),
                'rating_count': self.rating_count,
            },
            'statistics': {
                'made_count': self.made_count,
                'favorite_count': self.favorite_count,
                'share_count': self.share_count,
            },
            'status': {
                'is_active': self.is_active,
                'is_public': self.is_public,
                'is_featured': self.is_featured,
            },
            'media': {
                'image_url': self.image_url,
                'video_url': self.video_url,
            },
            'ingredients': [
                ingredient.to_dict() for ingredient in self.recipe_ingredients
            ],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<Recipe(id={self.id}, name='{self.name}', user_id={self.user_id})>"


class RecipeIngredient(Base):
    """
    食谱配料模型

    食谱中的具体配料和用量
    """
    __tablename__ = 'recipe_ingredients'

    # 主键和关联
    id = Column(Integer, primary_key=True, autoincrement=True)
    recipe_id = Column(Integer, ForeignKey('recipes.id', ondelete='CASCADE'), nullable=False)
    food_id = Column(Integer, ForeignKey('foods.id', ondelete='RESTRICT'), nullable=False)

    # 配料信息
    amount_grams = Column(PreciseDecimal, nullable=False)  # 用量（克）
    amount_description = Column(String(100), nullable=True)  # 用量描述，如"2个中等大小"

    # 在食谱中的作用
    ingredient_role = Column(String(50), nullable=True)  # 主料、配料、调料等
    is_optional = Column(Boolean, nullable=False, default=False)  # 是否可选
    preparation_method = Column(String(100), nullable=True)  # 预处理方法

    # 排序和分组
    display_order = Column(SmallInteger, nullable=False, default=0)
    ingredient_group = Column(String(50), nullable=True)  # 配料分组

    # 营养贡献
    nutrition_contribution_percentage = Column(PreciseDecimal, nullable=True)  # 营养贡献占比

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    recipe = relationship("Recipe", back_populates="recipe_ingredients")
    food = relationship("Food", back_populates="recipe_ingredients")

    # 索引
    __table_args__ = (
        Index('idx_recipe_ingredient_recipe', 'recipe_id'),
        Index('idx_recipe_ingredient_food', 'food_id'),
        Index('idx_recipe_ingredient_order', 'recipe_id', 'display_order'),
        CheckConstraint('amount_grams > 0', name='check_amount_positive'),
        CheckConstraint('display_order >= 0', name='check_order_nonnegative'),
    )

    def calculate_nutrition(self) -> Dict[str, Decimal]:
        """计算该配料的营养成分"""
        if not self.food:
            return {}

        return self.food.calculate_nutrition_for_weight(float(self.amount_grams))

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'recipe_id': self.recipe_id,
            'food': self.food.to_dict() if self.food else None,
            'amount_info': {
                'amount_grams': float(self.amount_grams),
                'amount_description': self.amount_description,
                'preparation_method': self.preparation_method,
            },
            'recipe_context': {
                'ingredient_role': self.ingredient_role,
                'is_optional': self.is_optional,
                'display_order': self.display_order,
                'ingredient_group': self.ingredient_group,
            },
            'nutrition': self.calculate_nutrition(),
            'nutrition_contribution_percentage': float(self.nutrition_contribution_percentage or 0),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<RecipeIngredient(id={self.id}, recipe_id={self.recipe_id}, food='{self.food.name if self.food else None}')>"


class RecipeRating(Base):
    """
    食谱评分模型

    用户对食谱的评分和评价
    """
    __tablename__ = 'recipe_ratings'

    # 主键和关联
    id = Column(Integer, primary_key=True, autoincrement=True)
    recipe_id = Column(Integer, ForeignKey('recipes.id', ondelete='CASCADE'), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)

    # 评分信息
    overall_rating = Column(SmallInteger, nullable=False)  # 综合评分 (1-5)
    taste_rating = Column(SmallInteger, nullable=True)     # 口味评分 (1-5)
    difficulty_rating = Column(SmallInteger, nullable=True) # 难度评分 (1-5)
    nutrition_rating = Column(SmallInteger, nullable=True)  # 营养评分 (1-5)

    # 文字评价
    review_text = Column(Text, nullable=True)
    pros = Column(JSON, nullable=True)  # 优点列表
    cons = Column(JSON, nullable=True)  # 缺点列表

    # 制作体验
    actual_prep_time = Column(SmallInteger, nullable=True)  # 实际准备时间
    actual_cook_time = Column(SmallInteger, nullable=True)  # 实际烹饪时间
    made_modifications = Column(Boolean, nullable=False, default=False)  # 是否有改动
    modifications_description = Column(Text, nullable=True)  # 改动描述

    # 推荐度
    would_make_again = Column(Boolean, nullable=True)
    would_recommend = Column(Boolean, nullable=True)

    # 有用性投票
    helpful_votes = Column(Integer, nullable=False, default=0)
    total_votes = Column(Integer, nullable=False, default=0)

    # 状态
    is_verified_purchase = Column(Boolean, nullable=False, default=False)  # 是否验证制作
    is_featured_review = Column(Boolean, nullable=False, default=False)

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    recipe = relationship("Recipe", back_populates="recipe_ratings")
    user = relationship("User", back_populates="recipe_ratings")

    # 索引
    __table_args__ = (
        Index('idx_recipe_rating_recipe', 'recipe_id'),
        Index('idx_recipe_rating_user', 'user_id'),
        UniqueConstraint('recipe_id', 'user_id', name='unique_user_recipe_rating'),
        CheckConstraint('overall_rating >= 1 AND overall_rating <= 5', name='check_overall_rating_range'),
        CheckConstraint('helpful_votes <= total_votes', name='check_votes_consistency'),
    )

    @hybrid_property
    def helpfulness_ratio(self) -> float:
        """有用性比率"""
        if self.total_votes == 0:
            return 0.0
        return self.helpful_votes / self.total_votes

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'recipe_id': self.recipe_id,
            'user_id': self.user_id,
            'ratings': {
                'overall': self.overall_rating,
                'taste': self.taste_rating,
                'difficulty': self.difficulty_rating,
                'nutrition': self.nutrition_rating,
            },
            'review': {
                'text': self.review_text,
                'pros': self.pros,
                'cons': self.cons,
            },
            'cooking_experience': {
                'actual_prep_time': self.actual_prep_time,
                'actual_cook_time': self.actual_cook_time,
                'made_modifications': self.made_modifications,
                'modifications_description': self.modifications_description,
            },
            'recommendations': {
                'would_make_again': self.would_make_again,
                'would_recommend': self.would_recommend,
            },
            'social': {
                'helpful_votes': self.helpful_votes,
                'total_votes': self.total_votes,
                'helpfulness_ratio': self.helpfulness_ratio,
            },
            'verification': {
                'is_verified_purchase': self.is_verified_purchase,
                'is_featured_review': self.is_featured_review,
            },
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<RecipeRating(id={self.id}, recipe_id={self.recipe_id}, user_id={self.user_id}, rating={self.overall_rating})>"


class UserFoodPreference(Base):
    """
    用户食物偏好模型

    用户对特定食物的偏好设置
    """
    __tablename__ = 'user_food_preferences'

    # 主键和关联
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    food_id = Column(Integer, ForeignKey('foods.id', ondelete='CASCADE'), nullable=False)

    # 偏好设置
    preference_type = Column(String(20), nullable=False)  # 'like', 'dislike', 'allergic', 'avoid'
    preference_strength = Column(SmallInteger, nullable=False, default=3)  # 偏好强度 (1-5)

    # 原因和备注
    reason = Column(String(200), nullable=True)
    notes = Column(Text, nullable=True)

    # 健康相关
    is_allergy = Column(Boolean, nullable=False, default=False)
    is_intolerance = Column(Boolean, nullable=False, default=False)
    severity_level = Column(SmallInteger, nullable=True)  # 严重程度 (1-5)

    # 时间戳
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="food_preferences")
    food = relationship("Food", back_populates="user_food_preferences")

    # 索引
    __table_args__ = (
        Index('idx_user_food_pref_user', 'user_id'),
        Index('idx_user_food_pref_type', 'preference_type'),
        UniqueConstraint('user_id', 'food_id', name='unique_user_food_preference'),
        CheckConstraint('preference_strength >= 1 AND preference_strength <= 5', name='check_preference_strength_range'),
    )

    def __repr__(self):
        return f"<UserFoodPreference(user_id={self.user_id}, food_id={self.food_id}, type='{self.preference_type}')>"


# ================================
# 导出所有模型
# ================================

__all__ = [
    # 枚举
    'MealType',
    'FoodCategory',
    'NutritionGoalType',
    'CookingMethod',
    'NutritionalQuality',

    # 数据类型
    'PreciseDecimal',

    # 模型类
    'Food',
    'FoodEntry',
    'NutritionGoal',
    'DailyNutritionSummary',
    'Recipe',
    'RecipeIngredient',
    'RecipeRating',
    'UserFoodPreference',
]


if __name__ == "__main__":
    # 营养模型测试
    print("=== AI智能减脂监控系统 - 营养模型测试 ===")

    # 测试食物营养计算
    print("测试食物营养计算...")

    # 创建测试食物（苹果）
    apple = Food(
        name="苹果",
        category=FoodCategory.FRUITS.value,
        calories_per_100g=52,
        protein_per_100g=0.3,
        carbs_per_100g=14,
        fat_per_100g=0.2,
        fiber_per_100g=2.4,
        vitamin_c_per_100g=5
    )

    print(f"苹果基础信息: {apple.name}")
    print(f"每100g营养: 热量{apple.calories_per_100g}kcal, 碳水{apple.carbs_per_100g}g")

    # 计算200g苹果的营养
    apple_200g = apple.calculate_nutrition_for_weight(200)
    print(f"200g苹果营养: 热量{apple_200g['calories']}kcal, 碳水{apple_200g['carbs']}g")

    # 计算营养密度评分
    density_score = apple.get_nutrition_density_score()
    print(f"苹果营养密度评分: {density_score:.1f}")

    print(f"高蛋白食物: {apple.is_high_protein()}")
    print(f"低碳水食物: {apple.is_low_carb()}")

    print("营养模型测试完成！")