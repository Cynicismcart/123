"""
AI智能减脂监控系统 - 智能推荐引擎系统
文件位置: src/fitness_tracker/ai/recommendation.py

功能特性:
- 个性化营养摄入推荐系统
- 智能训练计划生成引擎
- 生活方式优化建议
- 目标达成策略制定
- 健康风险预警和干预建议
- 基于机器学习的偏好学习
- 多目标优化推荐算法
- 可解释性推荐结果
- 动态适应性调整
- 长期效果追踪和优化
"""

import os
import json
import pickle
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, date
from typing import Dict, List, Tuple, Optional, Any, Union, Set
from dataclasses import dataclass, asdict
from enum import Enum
from abc import ABC, abstractmethod
import logging
import warnings

# 机器学习相关
try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
    from sklearn.cluster import KMeans
    from sklearn.neighbors import NearestNeighbors
    from sklearn.preprocessing import StandardScaler, LabelEncoder
    from sklearn.metrics.pairwise import cosine_similarity
    from sklearn.decomposition import PCA
    import joblib
except ImportError as e:
    print(f"Warning: ML libraries not available: {e}")

# 导入项目模块
try:
    from ..core.exceptions import AIModelError, ValidationError
    from ..core.constants import NutritionConstants, BodyMetrics, EXERCISE_METS
    from ..core.utils import FitnessCalculator, DataFormatter, DateTimeUtils
    from .base_model import BaseAIModel
except ImportError:
    from core.exceptions import AIModelError, ValidationError
    from core.constants import NutritionConstants, BodyMetrics, EXERCISE_METS
    from core.utils import FitnessCalculator, DataFormatter, DateTimeUtils
    from base_model import BaseAIModel


# ================================
# 推荐类型和优先级枚举
# ================================

class RecommendationType(Enum):
    """推荐类型"""
    NUTRITION = "nutrition"          # 营养建议
    EXERCISE = "exercise"           # 运动建议
    LIFESTYLE = "lifestyle"         # 生活方式
    SUPPLEMENT = "supplement"       # 补剂建议
    RECOVERY = "recovery"           # 恢复建议
    GOAL_ADJUSTMENT = "goal_adjustment"  # 目标调整
    RISK_WARNING = "risk_warning"   # 风险预警
    HABIT_FORMATION = "habit_formation"  # 习惯养成


class RecommendationPriority(Enum):
    """推荐优先级"""
    CRITICAL = "critical"    # 紧急重要
    HIGH = "high"           # 高优先级
    MEDIUM = "medium"       # 中等优先级
    LOW = "low"            # 低优先级
    OPTIONAL = "optional"   # 可选建议


class RecommendationSource(Enum):
    """推荐来源"""
    RULE_BASED = "rule_based"        # 规则引擎
    ML_MODEL = "ml_model"           # 机器学习模型
    COLLABORATIVE = "collaborative"  # 协同过滤
    CONTENT_BASED = "content_based"  # 内容过滤
    HYBRID = "hybrid"               # 混合推荐
    EXPERT_SYSTEM = "expert_system" # 专家系统


# ================================
# 推荐结果数据结构
# ================================

@dataclass
class RecommendationItem:
    """单个推荐项"""
    title: str                              # 推荐标题
    description: str                        # 详细描述
    category: RecommendationType            # 推荐类型
    priority: RecommendationPriority        # 优先级
    source: RecommendationSource            # 来源算法
    confidence: float                       # 置信度 (0-1)
    reasoning: str                          # 推荐理由
    action_steps: List[str]                 # 具体行动步骤
    expected_benefit: str                   # 预期收益
    time_commitment: Optional[str] = None   # 时间投入
    difficulty_level: Optional[int] = None  # 难度等级 (1-5)
    tags: Optional[List[str]] = None        # 标签
    metadata: Optional[Dict[str, Any]] = None  # 额外元数据
    created_at: datetime = None             # 生成时间
    valid_until: Optional[datetime] = None  # 有效期

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.tags is None:
            self.tags = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class RecommendationBundle:
    """推荐束"""
    name: str                               # 推荐束名称
    description: str                        # 描述
    items: List[RecommendationItem]         # 推荐项列表
    overall_confidence: float               # 整体置信度
    synergy_score: float                    # 协同效应评分
    estimated_timeframe: str                # 预计时间框架
    success_probability: float              # 成功概率
    created_at: datetime = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()


@dataclass
class UserProfile:
    """用户画像"""
    user_id: int
    # 基础信息
    age: int
    gender: str
    height_cm: float
    current_weight_kg: float
    target_weight_kg: float
    body_fat_percentage: Optional[float]

    # 健身历史和水平
    fitness_level: str          # beginner, intermediate, advanced
    exercise_experience_months: int
    preferred_activities: List[str]
    available_time_per_day: int  # 分钟
    workout_frequency_per_week: int

    # 目标和偏好
    primary_goal: str           # weight_loss, muscle_gain, maintenance, health
    target_date: Optional[date]
    dietary_restrictions: List[str]
    supplement_preferences: List[str]
    budget_level: str           # low, medium, high

    # 生活方式
    occupation_type: str        # sedentary, active, manual_labor
    sleep_hours: float
    stress_level: int           # 1-10
    motivation_level: int       # 1-10

    # 健康状况
    health_conditions: List[str]
    medications: List[str]
    injuries: List[str]

    # 历史数据
    weight_history: List[Tuple[date, float]]
    nutrition_history: List[Dict[str, Any]]
    exercise_history: List[Dict[str, Any]]

    # 偏好学习
    liked_recommendations: Set[str]
    disliked_recommendations: Set[str]
    implemented_recommendations: Set[str]


# ================================
# 推荐算法基类
# ================================

class RecommendationAlgorithm(ABC):
    """推荐算法基类"""

    def __init__(self, name: str, weight: float = 1.0):
        self.name = name
        self.weight = weight
        self.logger = logging.getLogger(f"{__name__}.{name}")

    @abstractmethod
    def generate_recommendations(
        self,
        user_profile: UserProfile,
        context: Dict[str, Any]
    ) -> List[RecommendationItem]:
        """生成推荐"""
        pass

    @abstractmethod
    def update_model(self, feedback_data: List[Dict[str, Any]]) -> bool:
        """更新模型"""
        pass


# ================================
# 规则引擎推荐算法
# ================================

class RuleBasedRecommendation(RecommendationAlgorithm):
    """基于规则的推荐算法"""

    def __init__(self):
        super().__init__("rule_based", weight=0.3)
        self.rules = self._initialize_rules()

    def _initialize_rules(self) -> Dict[str, Any]:
        """初始化规则库"""
        return {
            "nutrition_rules": {
                "low_protein": {
                    "condition": lambda profile, current: current.get("protein_ratio", 0) < 0.15,
                    "recommendation": {
                        "title": "增加蛋白质摄入",
                        "description": "您的蛋白质摄入比例偏低，建议增加到体重的1.6-2.2g/kg",
                        "category": RecommendationType.NUTRITION,
                        "priority": RecommendationPriority.HIGH
                    }
                },
                "high_calorie_deficit": {
                    "condition": lambda profile, current: (
                        current.get("tdee", 2000) - current.get("calories_consumed", 0) > 1000
                    ),
                    "recommendation": {
                        "title": "调整热量缺口",
                        "description": "当前热量缺口过大，可能影响代谢和肌肉保持",
                        "category": RecommendationType.NUTRITION,
                        "priority": RecommendationPriority.CRITICAL
                    }
                }
            },

            "exercise_rules": {
                "insufficient_strength_training": {
                    "condition": lambda profile, current: (
                        current.get("strength_sessions_per_week", 0) < 2 and
                        profile.primary_goal in ["muscle_gain", "weight_loss"]
                    ),
                    "recommendation": {
                        "title": "增加力量训练频率",
                        "description": "建议每周至少进行2-3次力量训练以保持肌肉量",
                        "category": RecommendationType.EXERCISE,
                        "priority": RecommendationPriority.HIGH
                    }
                },
                "overtraining_risk": {
                    "condition": lambda profile, current: (
                        current.get("total_exercise_minutes_week", 0) > 10 * 60 and
                        current.get("rest_days_per_week", 0) < 1
                    ),
                    "recommendation": {
                        "title": "增加休息日",
                        "description": "训练量较大，建议增加休息日以避免过度训练",
                        "category": RecommendationType.RECOVERY,
                        "priority": RecommendationPriority.MEDIUM
                    }
                }
            },

            "lifestyle_rules": {
                "insufficient_sleep": {
                    "condition": lambda profile, current: profile.sleep_hours < 7,
                    "recommendation": {
                        "title": "改善睡眠质量",
                        "description": "睡眠不足会影响恢复和代谢，建议每晚保证7-9小时睡眠",
                        "category": RecommendationType.LIFESTYLE,
                        "priority": RecommendationPriority.HIGH
                    }
                },
                "high_stress_level": {
                    "condition": lambda profile, current: profile.stress_level > 7,
                    "recommendation": {
                        "title": "压力管理",
                        "description": "高压力水平可能影响减脂效果，建议采用压力缓解技巧",
                        "category": RecommendationType.LIFESTYLE,
                        "priority": RecommendationPriority.MEDIUM
                    }
                }
            }
        }

    def generate_recommendations(
        self,
        user_profile: UserProfile,
        context: Dict[str, Any]
    ) -> List[RecommendationItem]:
        """基于规则生成推荐"""
        recommendations = []

        try:
            # 检查营养规则
            for rule_name, rule in self.rules["nutrition_rules"].items():
                if rule["condition"](user_profile, context):
                    rec_data = rule["recommendation"].copy()
                    rec_data.update({
                        "source": RecommendationSource.RULE_BASED,
                        "confidence": 0.8,
                        "reasoning": f"基于营养规则: {rule_name}",
                        "action_steps": self._generate_action_steps(rule_name, user_profile)
                    })
                    recommendations.append(RecommendationItem(**rec_data))

            # 检查运动规则
            for rule_name, rule in self.rules["exercise_rules"].items():
                if rule["condition"](user_profile, context):
                    rec_data = rule["recommendation"].copy()
                    rec_data.update({
                        "source": RecommendationSource.RULE_BASED,
                        "confidence": 0.75,
                        "reasoning": f"基于运动规则: {rule_name}",
                        "action_steps": self._generate_action_steps(rule_name, user_profile)
                    })
                    recommendations.append(RecommendationItem(**rec_data))

            # 检查生活方式规则
            for rule_name, rule in self.rules["lifestyle_rules"].items():
                if rule["condition"](user_profile, context):
                    rec_data = rule["recommendation"].copy()
                    rec_data.update({
                        "source": RecommendationSource.RULE_BASED,
                        "confidence": 0.7,
                        "reasoning": f"基于生活方式规则: {rule_name}",
                        "action_steps": self._generate_action_steps(rule_name, user_profile)
                    })
                    recommendations.append(RecommendationItem(**rec_data))

        except Exception as e:
            self.logger.error(f"规则引擎推荐生成失败: {e}")

        return recommendations

    def _generate_action_steps(self, rule_name: str, user_profile: UserProfile) -> List[str]:
        """生成具体行动步骤"""
        action_steps = {
            "low_protein": [
                f"将每日蛋白质摄入增加到{user_profile.current_weight_kg * 1.8:.0f}g",
                "在每餐中包含优质蛋白质来源（鸡胸肉、鱼类、豆类等）",
                "考虑在训练后补充蛋白质粉",
                "记录蛋白质摄入，确保达标"
            ],
            "high_calorie_deficit": [
                "将每日热量缺口控制在400-600千卡",
                "增加100-200千卡的健康食物摄入",
                "监测体重变化，避免过快减重",
                "如有疲劳感，及时调整饮食"
            ],
            "insufficient_strength_training": [
                "每周安排2-3次力量训练",
                "重点训练大肌群（胸背腿）",
                "逐步增加训练重量和强度",
                "确保充分的肌肉恢复时间"
            ],
            "overtraining_risk": [
                "每周至少安排1-2个完全休息日",
                "监测心率变异性和主观疲劳感",
                "适当降低训练强度或频率",
                "增加伸展和放松活动"
            ],
            "insufficient_sleep": [
                "建立规律的睡眠时间表",
                "睡前1小时避免电子设备",
                "创造良好的睡眠环境（暗、静、凉）",
                "考虑睡前放松技巧（冥想、深呼吸）"
            ],
            "high_stress_level": [
                "学习压力管理技巧（深呼吸、冥想）",
                "安排定期的放松活动",
                "考虑瑜伽或太极等低强度运动",
                "必要时寻求专业心理支持"
            ]
        }

        return action_steps.get(rule_name, ["具体步骤待补充"])

    def update_model(self, feedback_data: List[Dict[str, Any]]) -> bool:
        """更新规则权重"""
        try:
            # 基于反馈调整规则权重
            for feedback in feedback_data:
                rule_name = feedback.get("rule_name")
                effectiveness = feedback.get("effectiveness", 0.5)

                # 简单的权重调整逻辑
                if rule_name in str(self.rules):
                    self.weight = min(1.0, max(0.1, self.weight + (effectiveness - 0.5) * 0.1))

            return True
        except Exception as e:
            self.logger.error(f"规则更新失败: {e}")
            return False


# ================================
# 协同过滤推荐算法
# ================================

class CollaborativeFilteringRecommendation(RecommendationAlgorithm):
    """协同过滤推荐算法"""

    def __init__(self):
        super().__init__("collaborative_filtering", weight=0.25)
        self.user_similarity_model = None
        self.item_similarity_model = None
        self.user_profiles_db = []
        self.recommendation_history = []

    def generate_recommendations(
        self,
        user_profile: UserProfile,
        context: Dict[str, Any]
    ) -> List[RecommendationItem]:
        """基于协同过滤生成推荐"""
        recommendations = []

        try:
            # 寻找相似用户
            similar_users = self._find_similar_users(user_profile)

            if not similar_users:
                return []

            # 基于相似用户的成功推荐生成新推荐
            for similar_user_id, similarity_score in similar_users[:5]:
                successful_recs = self._get_successful_recommendations(similar_user_id)

                for rec_data in successful_recs:
                    if rec_data["recommendation_id"] not in user_profile.implemented_recommendations:
                        recommendation = RecommendationItem(
                            title=rec_data["title"],
                            description=rec_data["description"],
                            category=RecommendationType(rec_data["category"]),
                            priority=RecommendationPriority(rec_data["priority"]),
                            source=RecommendationSource.COLLABORATIVE,
                            confidence=similarity_score * rec_data["success_rate"],
                            reasoning=f"基于相似用户的成功经验（相似度: {similarity_score:.2f}）",
                            action_steps=rec_data["action_steps"],
                            expected_benefit=rec_data["expected_benefit"],
                            tags=["collaborative", "proven_success"]
                        )
                        recommendations.append(recommendation)

        except Exception as e:
            self.logger.error(f"协同过滤推荐生成失败: {e}")

        return recommendations[:10]  # 限制推荐数量

    def _find_similar_users(self, target_profile: UserProfile) -> List[Tuple[int, float]]:
        """寻找相似用户"""
        similarities = []

        try:
            for profile in self.user_profiles_db:
                if profile.user_id == target_profile.user_id:
                    continue

                # 计算用户相似度
                similarity = self._calculate_user_similarity(target_profile, profile)
                if similarity > 0.5:  # 相似度阈值
                    similarities.append((profile.user_id, similarity))

            # 按相似度排序
            similarities.sort(key=lambda x: x[1], reverse=True)

        except Exception as e:
            self.logger.error(f"用户相似度计算失败: {e}")

        return similarities

    def _calculate_user_similarity(self, user1: UserProfile, user2: UserProfile) -> float:
        """计算用户相似度"""
        try:
            # 基础信息相似度
            age_sim = 1 - abs(user1.age - user2.age) / 50
            height_sim = 1 - abs(user1.height_cm - user2.height_cm) / 50
            weight_sim = 1 - abs(user1.current_weight_kg - user2.current_weight_kg) / 50

            # 目标相似度
            goal_sim = 1.0 if user1.primary_goal == user2.primary_goal else 0.5

            # 健身水平相似度
            fitness_sim = 1.0 if user1.fitness_level == user2.fitness_level else 0.7

            # 偏好相似度
            pref_intersection = len(set(user1.preferred_activities) & set(user2.preferred_activities))
            pref_union = len(set(user1.preferred_activities) | set(user2.preferred_activities))
            pref_sim = pref_intersection / pref_union if pref_union > 0 else 0

            # 加权平均
            similarity = (
                age_sim * 0.15 + height_sim * 0.1 + weight_sim * 0.15 +
                goal_sim * 0.25 + fitness_sim * 0.2 + pref_sim * 0.15
            )

            return max(0, min(1, similarity))

        except Exception as e:
            self.logger.error(f"相似度计算错误: {e}")
            return 0.0

    def _get_successful_recommendations(self, user_id: int) -> List[Dict[str, Any]]:
        """获取用户的成功推荐记录"""
        successful_recs = []

        for rec_history in self.recommendation_history:
            if (rec_history["user_id"] == user_id and
                rec_history["outcome"] == "success"):
                successful_recs.append(rec_history)

        return successful_recs

    def update_model(self, feedback_data: List[Dict[str, Any]]) -> bool:
        """更新协同过滤模型"""
        try:
            # 更新推荐历史
            self.recommendation_history.extend(feedback_data)

            # 重新计算相似度矩阵（简化版）
            if len(self.user_profiles_db) > 10:
                self._rebuild_similarity_matrix()

            return True
        except Exception as e:
            self.logger.error(f"协同过滤模型更新失败: {e}")
            return False

    def _rebuild_similarity_matrix(self):
        """重建相似度矩阵"""
        # 简化实现，实际应用中可使用更复杂的矩阵分解技术
        pass


# ================================
# 内容过滤推荐算法
# ================================

class ContentBasedRecommendation(RecommendationAlgorithm):
    """基于内容的推荐算法"""

    def __init__(self):
        super().__init__("content_based", weight=0.25)
        self.feature_extractor = None
        self.recommendation_templates = self._initialize_templates()

    def _initialize_templates(self) -> Dict[str, Any]:
        """初始化推荐模板"""
        return {
            "weight_loss_nutrition": {
                "template": "制造合理热量缺口的营养建议",
                "features": ["calorie_deficit", "protein_high", "fiber_rich"],
                "recommendations": [
                    {
                        "title": "优化早餐蛋白质摄入",
                        "description": "增加早餐蛋白质含量可提高饱腹感和代谢率",
                        "category": "nutrition",
                        "action_steps": [
                            "早餐包含20-30g蛋白质",
                            "选择鸡蛋、希腊酸奶或蛋白粉",
                            "搭配少量复合碳水化合物"
                        ]
                    }
                ]
            },

            "muscle_gain_training": {
                "template": "促进肌肉增长的训练建议",
                "features": ["progressive_overload", "compound_movements", "recovery_focus"],
                "recommendations": [
                    {
                        "title": "渐进式负荷训练计划",
                        "description": "通过逐步增加重量刺激肌肉增长",
                        "category": "exercise",
                        "action_steps": [
                            "每周尝试增加2.5-5kg训练重量",
                            "重点训练复合动作（深蹲、硬拉、卧推）",
                            "确保每个肌群48-72小时恢复时间"
                        ]
                    }
                ]
            },

            "stress_management": {
                "template": "压力管理和心理健康建议",
                "features": ["stress_reduction", "mindfulness", "work_life_balance"],
                "recommendations": [
                    {
                        "title": "正念减压练习",
                        "description": "通过正念练习降低压力激素水平",
                        "category": "lifestyle",
                        "action_steps": [
                            "每日10-15分钟冥想练习",
                            "练习深呼吸技巧（4-7-8呼吸法）",
                            "建立放松时间表"
                        ]
                    }
                ]
            }
        }

    def generate_recommendations(
        self,
        user_profile: UserProfile,
        context: Dict[str, Any]
    ) -> List[RecommendationItem]:
        """基于内容生成推荐"""
        recommendations = []

        try:
            # 提取用户特征
            user_features = self._extract_user_features(user_profile, context)

            # 匹配合适的推荐模板
            matched_templates = self._match_templates(user_features)

            for template_name, match_score in matched_templates:
                template = self.recommendation_templates[template_name]

                for rec_template in template["recommendations"]:
                    # 个性化推荐内容
                    personalized_rec = self._personalize_recommendation(
                        rec_template, user_profile, user_features
                    )

                    recommendation = RecommendationItem(
                        title=personalized_rec["title"],
                        description=personalized_rec["description"],
                        category=RecommendationType(personalized_rec["category"]),
                        priority=RecommendationPriority.MEDIUM,
                        source=RecommendationSource.CONTENT_BASED,
                        confidence=match_score,
                        reasoning=f"基于内容匹配: {template_name}",
                        action_steps=personalized_rec["action_steps"],
                        expected_benefit=self._calculate_expected_benefit(rec_template, user_profile),
                        tags=["content_based", "personalized"]
                    )
                    recommendations.append(recommendation)

        except Exception as e:
            self.logger.error(f"内容过滤推荐生成失败: {e}")

        return recommendations

    def _extract_user_features(self, user_profile: UserProfile, context: Dict[str, Any]) -> Dict[str, float]:
        """提取用户特征"""
        features = {}

        try:
            # 目标相关特征
            features["weight_loss_intent"] = 1.0 if user_profile.primary_goal == "weight_loss" else 0.0
            features["muscle_gain_intent"] = 1.0 if user_profile.primary_goal == "muscle_gain" else 0.0
            features["maintenance_intent"] = 1.0 if user_profile.primary_goal == "maintenance" else 0.0

            # 健身水平特征
            level_mapping = {"beginner": 0.0, "intermediate": 0.5, "advanced": 1.0}
            features["fitness_level"] = level_mapping.get(user_profile.fitness_level, 0.0)

            # 时间可用性特征
            features["time_availability"] = min(1.0, user_profile.available_time_per_day / 120)

            # 压力水平特征
            features["stress_level"] = user_profile.stress_level / 10.0

            # 动机水平特征
            features["motivation_level"] = user_profile.motivation_level / 10.0

            # BMI相关特征
            bmi = FitnessCalculator.calculate_bmi(user_profile.current_weight_kg, user_profile.height_cm)
            features["overweight"] = 1.0 if bmi > 25 else 0.0
            features["underweight"] = 1.0 if bmi < 18.5 else 0.0

            # 历史数据特征
            if user_profile.weight_history:
                recent_trend = self._calculate_weight_trend(user_profile.weight_history)
                features["weight_trend"] = recent_trend
            else:
                features["weight_trend"] = 0.0

        except Exception as e:
            self.logger.error(f"特征提取失败: {e}")

        return features

    def _match_templates(self, user_features: Dict[str, float]) -> List[Tuple[str, float]]:
        """匹配推荐模板"""
        matches = []

        for template_name, template in self.recommendation_templates.items():
            score = 0.0

            # 基于模板特征计算匹配度
            if "weight_loss" in template_name and user_features.get("weight_loss_intent", 0) > 0:
                score += user_features["weight_loss_intent"] * 0.5

            if "muscle_gain" in template_name and user_features.get("muscle_gain_intent", 0) > 0:
                score += user_features["muscle_gain_intent"] * 0.5

            if "stress" in template_name and user_features.get("stress_level", 0) > 0.6:
                score += user_features["stress_level"] * 0.4

            # 考虑健身水平匹配
            score += user_features.get("fitness_level", 0) * 0.2

            if score > 0.3:  # 匹配阈值
                matches.append((template_name, score))

        # 按匹配度排序
        matches.sort(key=lambda x: x[1], reverse=True)
        return matches[:5]  # 返回前5个匹配

    def _personalize_recommendation(
        self,
        rec_template: Dict[str, Any],
        user_profile: UserProfile,
        user_features: Dict[str, float]
    ) -> Dict[str, Any]:
        """个性化推荐内容"""
        personalized = rec_template.copy()

        # 根据用户特征调整描述和步骤
        if user_profile.fitness_level == "beginner":
            personalized["title"] = f"初学者：{personalized['title']}"
            personalized["action_steps"] = [
                step.replace("每周", "每周1-2次") for step in personalized["action_steps"]
            ]
        elif user_profile.fitness_level == "advanced":
            personalized["title"] = f"进阶：{personalized['title']}"

        return personalized

    def _calculate_expected_benefit(self, rec_template: Dict[str, Any], user_profile: UserProfile) -> str:
        """计算预期收益"""
        category = rec_template["category"]

        if category == "nutrition":
            return "预期2-4周内改善身体成分和能量水平"
        elif category == "exercise":
            return "预期4-8周内增强力量和肌肉质量"
        elif category == "lifestyle":
            return "预期1-2周内改善睡眠质量和压力水平"
        else:
            return "预期效果因人而异"

    def _calculate_weight_trend(self, weight_history: List[Tuple[date, float]]) -> float:
        """计算体重趋势"""
        if len(weight_history) < 2:
            return 0.0

        # 取最近30天的数据
        recent_data = weight_history[-30:]
        weights = [w[1] for w in recent_data]

        # 简单线性回归计算趋势
        x = list(range(len(weights)))
        n = len(weights)

        if n < 2:
            return 0.0

        sum_x = sum(x)
        sum_y = sum(weights)
        sum_xy = sum(x[i] * weights[i] for i in range(n))
        sum_x2 = sum(xi * xi for xi in x)

        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)

        # 归一化趋势值 (-1到1)
        return max(-1.0, min(1.0, slope))

    def update_model(self, feedback_data: List[Dict[str, Any]]) -> bool:
        """更新内容过滤模型"""
        try:
            # 基于反馈更新推荐模板权重
            for feedback in feedback_data:
                template_name = feedback.get("template_name")
                effectiveness = feedback.get("effectiveness", 0.5)

                # 调整模板权重（简化实现）
                if template_name in self.recommendation_templates:
                    # 实际应用中可以更复杂的权重调整逻辑
                    pass

            return True
        except Exception as e:
            self.logger.error(f"内容过滤模型更新失败: {e}")
            return False


# ================================
# 机器学习推荐算法
# ================================

class MLBasedRecommendation(RecommendationAlgorithm):
    """基于机器学习的推荐算法"""

    def __init__(self):
        super().__init__("ml_based", weight=0.2)
        self.preference_model = None
        self.success_predictor = None
        self.feature_scaler = StandardScaler()
        self.is_trained = False

    def generate_recommendations(
        self,
        user_profile: UserProfile,
        context: Dict[str, Any]
    ) -> List[RecommendationItem]:
        """基于ML模型生成推荐"""
        recommendations = []

        if not self.is_trained:
            self.logger.warning("ML模型未训练，跳过ML推荐")
            return []

        try:
            # 提取特征向量
            user_features = self._extract_ml_features(user_profile, context)
            user_features_scaled = self.feature_scaler.transform([user_features])

            # 预测用户偏好
            if self.preference_model:
                preference_probs = self.preference_model.predict_proba(user_features_scaled)[0]
                preference_labels = self.preference_model.classes_

                # 基于偏好生成推荐
                for i, (label, prob) in enumerate(zip(preference_labels, preference_probs)):
                    if prob > 0.3:  # 偏好阈值
                        rec = self._generate_ml_recommendation(label, prob, user_profile)
                        if rec:
                            recommendations.append(rec)

            # 预测成功概率
            if self.success_predictor and recommendations:
                for rec in recommendations:
                    success_prob = self._predict_success_probability(rec, user_features_scaled)
                    rec.confidence = rec.confidence * success_prob
                    rec.metadata["success_probability"] = success_prob

        except Exception as e:
            self.logger.error(f"ML推荐生成失败: {e}")

        return recommendations[:8]  # 限制数量

    def _extract_ml_features(self, user_profile: UserProfile, context: Dict[str, Any]) -> List[float]:
        """提取ML特征向量"""
        features = []

        try:
            # 用户基本特征
            features.extend([
                user_profile.age / 100.0,
                1.0 if user_profile.gender == "male" else 0.0,
                user_profile.height_cm / 200.0,
                user_profile.current_weight_kg / 150.0,
                (user_profile.current_weight_kg - user_profile.target_weight_kg) / 50.0
            ])

            # 健身相关特征
            level_encoding = {"beginner": 0.0, "intermediate": 0.5, "advanced": 1.0}
            features.extend([
                level_encoding.get(user_profile.fitness_level, 0.0),
                user_profile.exercise_experience_months / 120.0,
                user_profile.available_time_per_day / 180.0,
                user_profile.workout_frequency_per_week / 7.0
            ])

            # 目标编码（one-hot）
            goal_features = [0.0, 0.0, 0.0, 0.0]  # weight_loss, muscle_gain, maintenance, health
            goal_mapping = {
                "weight_loss": 0, "muscle_gain": 1,
                "maintenance": 2, "health": 3
            }
            if user_profile.primary_goal in goal_mapping:
                goal_features[goal_mapping[user_profile.primary_goal]] = 1.0
            features.extend(goal_features)

            # 生活方式特征
            features.extend([
                user_profile.sleep_hours / 12.0,
                user_profile.stress_level / 10.0,
                user_profile.motivation_level / 10.0
            ])

            # 上下文特征
            features.extend([
                context.get("current_progress", 0.0),
                context.get("adherence_rate", 0.5),
                context.get("time_since_start", 0) / 365.0
            ])

        except Exception as e:
            self.logger.error(f"ML特征提取失败: {e}")
            features = [0.0] * 20  # 默认特征向量

        return features

    def _generate_ml_recommendation(
        self,
        preference_label: str,
        confidence: float,
        user_profile: UserProfile
    ) -> Optional[RecommendationItem]:
        """基于ML预测生成推荐"""

        # 推荐模板映射
        recommendation_templates = {
            "high_protein_nutrition": {
                "title": "AI推荐：优化蛋白质摄入策略",
                "description": "基于您的特征，AI建议调整蛋白质摄入时机和比例",
                "category": RecommendationType.NUTRITION,
                "action_steps": [
                    "训练前后各补充20-25g蛋白质",
                    "每餐蛋白质维持在25-30g",
                    "睡前补充酪蛋白或低脂奶制品"
                ]
            },
            "periodized_training": {
                "title": "AI推荐：周期化训练计划",
                "description": "AI分析显示您适合周期化训练模式",
                "category": RecommendationType.EXERCISE,
                "action_steps": [
                    "第1-2周：适应期，中等强度",
                    "第3-4周：强化期，高强度训练",
                    "第5周：恢复期，降低训练量"
                ]
            },
            "stress_management": {
                "title": "AI推荐：个性化压力管理",
                "description": "基于您的压力水平，AI推荐适合的缓解方案",
                "category": RecommendationType.LIFESTYLE,
                "action_steps": [
                    "每日5分钟正念冥想",
                    "工作间隙进行深呼吸练习",
                    "安排每周2次放松活动"
                ]
            }
        }

        if preference_label in recommendation_templates:
            template = recommendation_templates[preference_label]

            return RecommendationItem(
                title=template["title"],
                description=template["description"],
                category=template["category"],
                priority=RecommendationPriority.MEDIUM,
                source=RecommendationSource.ML_MODEL,
                confidence=confidence,
                reasoning=f"AI模型预测偏好匹配度: {confidence:.2f}",
                action_steps=template["action_steps"],
                expected_benefit="基于AI分析的个性化效果预期",
                tags=["ai_generated", "ml_prediction"]
            )

        return None

    def _predict_success_probability(
        self,
        recommendation: RecommendationItem,
        user_features: np.ndarray
    ) -> float:
        """预测推荐成功概率"""
        if not self.success_predictor:
            return 0.7  # 默认概率

        try:
            # 添加推荐特征
            rec_features = self._encode_recommendation_features(recommendation)
            combined_features = np.concatenate([user_features[0], rec_features])

            success_prob = self.success_predictor.predict_proba([combined_features])[0][1]
            return float(success_prob)

        except Exception as e:
            self.logger.error(f"成功概率预测失败: {e}")
            return 0.7

    def _encode_recommendation_features(self, recommendation: RecommendationItem) -> np.ndarray:
        """编码推荐特征"""
        features = []

        # 推荐类型编码
        type_encoding = [0.0] * len(RecommendationType)
        if recommendation.category:
            type_idx = list(RecommendationType).index(recommendation.category)
            type_encoding[type_idx] = 1.0
        features.extend(type_encoding)

        # 优先级编码
        priority_encoding = [0.0] * len(RecommendationPriority)
        if recommendation.priority:
            priority_idx = list(RecommendationPriority).index(recommendation.priority)
            priority_encoding[priority_idx] = 1.0
        features.extend(priority_encoding)

        # 其他特征
        features.extend([
            recommendation.confidence,
            len(recommendation.action_steps) / 10.0,
            recommendation.difficulty_level / 5.0 if recommendation.difficulty_level else 0.5
        ])

        return np.array(features)

    def train_models(self, training_data: pd.DataFrame) -> bool:
        """训练ML模型"""
        try:
            self.logger.info("开始训练ML推荐模型...")

            # 准备训练数据
            X = training_data[['user_features']].values
            X_processed = np.vstack(X)

            # 训练偏好预测模型
            if 'preference_label' in training_data.columns:
                y_preference = training_data['preference_label'].values
                self.preference_model = RandomForestClassifier(
                    n_estimators=100,
                    random_state=42,
                    max_depth=10
                )
                self.preference_model.fit(X_processed, y_preference)

            # 训练成功预测模型
            if 'success_outcome' in training_data.columns:
                y_success = training_data['success_outcome'].values
                self.success_predictor = RandomForestClassifier(
                    n_estimators=100,
                    random_state=42,
                    max_depth=8
                )
                # 需要组合用户特征和推荐特征
                X_combined = np.hstack([X_processed, training_data[['rec_features']].values])
                self.success_predictor.fit(X_combined, y_success)

            # 拟合特征缩放器
            self.feature_scaler.fit(X_processed)

            self.is_trained = True
            self.logger.info("ML推荐模型训练完成")

            return True

        except Exception as e:
            self.logger.error(f"ML模型训练失败: {e}")
            return False

    def update_model(self, feedback_data: List[Dict[str, Any]]) -> bool:
        """更新ML模型"""
        try:
            if not feedback_data:
                return True

            # 将反馈数据转换为训练格式
            df_feedback = pd.DataFrame(feedback_data)

            # 增量学习（简化实现）
            if self.is_trained and len(df_feedback) > 10:
                return self.train_models(df_feedback)

            return True

        except Exception as e:
            self.logger.error(f"ML模型更新失败: {e}")
            return False


# ================================
# 混合推荐引擎
# ================================

class HybridRecommendationEngine:
    """混合推荐引擎"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.logger = logging.getLogger(__name__)

        # 初始化各种推荐算法
        self.algorithms = {
            "rule_based": RuleBasedRecommendation(),
            "collaborative": CollaborativeFilteringRecommendation(),
            "content_based": ContentBasedRecommendation(),
            "ml_based": MLBasedRecommendation()
        }

        # 推荐历史
        self.recommendation_history = []
        self.user_feedback_history = []

        # 性能统计
        self.performance_stats = {
            "total_recommendations": 0,
            "accepted_recommendations": 0,
            "algorithm_performance": {name: {"count": 0, "success": 0}
                                   for name in self.algorithms.keys()}
        }

    def generate_recommendations(
        self,
        user_profile: UserProfile,
        context: Dict[str, Any] = None,
        max_recommendations: int = 15
    ) -> List[RecommendationItem]:
        """生成混合推荐"""
        if context is None:
            context = {}

        all_recommendations = []

        try:
            self.logger.info(f"为用户 {user_profile.user_id} 生成推荐...")

            # 从各个算法获取推荐
            for name, algorithm in self.algorithms.items():
                try:
                    recs = algorithm.generate_recommendations(user_profile, context)

                    # 为推荐添加算法来源标记
                    for rec in recs:
                        rec.metadata["algorithm"] = name
                        rec.metadata["algorithm_weight"] = algorithm.weight

                    all_recommendations.extend(recs)

                    self.performance_stats["algorithm_performance"][name]["count"] += len(recs)
                    self.logger.debug(f"{name} 算法生成了 {len(recs)} 个推荐")

                except Exception as e:
                    self.logger.error(f"{name} 算法生成推荐失败: {e}")

            # 去重和融合
            unique_recommendations = self._deduplicate_recommendations(all_recommendations)

            # 重新评分和排序
            scored_recommendations = self._score_recommendations(unique_recommendations, user_profile)

            # 多样性优化
            diversified_recommendations = self._diversify_recommendations(
                scored_recommendations, user_profile
            )

            # 限制数量
            final_recommendations = diversified_recommendations[:max_recommendations]

            # 记录推荐历史
            self._record_recommendations(user_profile.user_id, final_recommendations)

            self.performance_stats["total_recommendations"] += len(final_recommendations)

            self.logger.info(f"成功生成 {len(final_recommendations)} 个推荐")

            return final_recommendations

        except Exception as e:
            self.logger.error(f"推荐生成失败: {e}")
            return []

    def _deduplicate_recommendations(
        self,
        recommendations: List[RecommendationItem]
    ) -> List[RecommendationItem]:
        """去重推荐"""
        unique_recs = []
        seen_titles = set()

        for rec in recommendations:
            # 简化的去重逻辑，基于标题相似度
            title_key = rec.title.lower().strip()
            if title_key not in seen_titles:
                unique_recs.append(rec)
                seen_titles.add(title_key)
            else:
                # 如果标题重复，选择置信度更高的
                for existing_rec in unique_recs:
                    if existing_rec.title.lower().strip() == title_key:
                        if rec.confidence > existing_rec.confidence:
                            unique_recs.remove(existing_rec)
                            unique_recs.append(rec)
                        break

        return unique_recs

    def _score_recommendations(
        self,
        recommendations: List[RecommendationItem],
        user_profile: UserProfile
    ) -> List[RecommendationItem]:
        """综合评分推荐"""
        for rec in recommendations:
            try:
                # 基础分数
                base_score = rec.confidence

                # 算法权重调整
                algorithm_weight = rec.metadata.get("algorithm_weight", 1.0)
                weighted_score = base_score * algorithm_weight

                # 优先级加权
                priority_weights = {
                    RecommendationPriority.CRITICAL: 1.5,
                    RecommendationPriority.HIGH: 1.3,
                    RecommendationPriority.MEDIUM: 1.0,
                    RecommendationPriority.LOW: 0.8,
                    RecommendationPriority.OPTIONAL: 0.6
                }
                priority_bonus = priority_weights.get(rec.priority, 1.0)

                # 个性化调整
                personalization_score = self._calculate_personalization_score(rec, user_profile)

                # 新颖性调整
                novelty_score = self._calculate_novelty_score(rec, user_profile)

                # 综合评分
                final_score = (
                    weighted_score * 0.4 +
                    priority_bonus * 0.2 +
                    personalization_score * 0.25 +
                    novelty_score * 0.15
                )

                rec.metadata["final_score"] = final_score

            except Exception as e:
                self.logger.error(f"推荐评分失败: {e}")
                rec.metadata["final_score"] = rec.confidence

        # 按最终评分排序
        recommendations.sort(key=lambda x: x.metadata.get("final_score", 0), reverse=True)

        return recommendations

    def _calculate_personalization_score(
        self,
        recommendation: RecommendationItem,
        user_profile: UserProfile
    ) -> float:
        """计算个性化分数"""
        score = 0.5  # 基础分数

        try:
            # 基于用户偏好历史
            if recommendation.title.lower() in [r.lower() for r in user_profile.liked_recommendations]:
                score += 0.3
            elif recommendation.title.lower() in [r.lower() for r in user_profile.disliked_recommendations]:
                score -= 0.4

            # 基于用户目标匹配
            if user_profile.primary_goal == "weight_loss":
                if any(keyword in recommendation.title.lower()
                      for keyword in ["减脂", "热量", "有氧", "nutrition"]):
                    score += 0.2
            elif user_profile.primary_goal == "muscle_gain":
                if any(keyword in recommendation.title.lower()
                      for keyword in ["肌肉", "力量", "蛋白质", "training"]):
                    score += 0.2

            # 基于可用时间匹配
            if recommendation.time_commitment:
                if "分钟" in recommendation.time_commitment:
                    time_needed = int(recommendation.time_commitment.split("分钟")[0].split()[-1])
                    if time_needed <= user_profile.available_time_per_day:
                        score += 0.1
                    else:
                        score -= 0.2

        except Exception as e:
            self.logger.error(f"个性化分数计算失败: {e}")

        return max(0, min(1, score))

    def _calculate_novelty_score(
        self,
        recommendation: RecommendationItem,
        user_profile: UserProfile
    ) -> float:
        """计算新颖性分数"""
        # 简单的新颖性计算：越少被实施的推荐越新颖
        if recommendation.title in user_profile.implemented_recommendations:
            return 0.1  # 已实施的推荐新颖性很低

        # 统计同类推荐的实施频率
        similar_implemented = sum(
            1 for impl in user_profile.implemented_recommendations
            if recommendation.category.value in impl.lower()
        )

        # 新颖性与实施频率成反比
        novelty = max(0.2, 1.0 - similar_implemented * 0.1)

        return novelty

    def _diversify_recommendations(
        self,
        recommendations: List[RecommendationItem],
        user_profile: UserProfile
    ) -> List[RecommendationItem]:
        """多样性优化"""
        if not recommendations:
            return []

        diversified = []
        category_counts = {}
        source_counts = {}

        for rec in recommendations:
            # 控制每个类别的推荐数量
            category = rec.category
            if category_counts.get(category, 0) >= 4:  # 每类最多4个
                continue

            # 控制每个来源的推荐数量
            source = rec.source
            if source_counts.get(source, 0) >= 6:  # 每个来源最多6个
                continue

            diversified.append(rec)
            category_counts[category] = category_counts.get(category, 0) + 1
            source_counts[source] = source_counts.get(source, 0) + 1

        return diversified

    def create_recommendation_bundles(
        self,
        recommendations: List[RecommendationItem],
        user_profile: UserProfile
    ) -> List[RecommendationBundle]:
        """创建推荐束"""
        bundles = []

        try:
            # 基于目标创建推荐束
            goal_bundles = self._create_goal_based_bundles(recommendations, user_profile)
            bundles.extend(goal_bundles)

            # 基于时间创建推荐束
            time_bundles = self._create_time_based_bundles(recommendations, user_profile)
            bundles.extend(time_bundles)

            # 基于协同效应创建推荐束
            synergy_bundles = self._create_synergy_bundles(recommendations, user_profile)
            bundles.extend(synergy_bundles)

        except Exception as e:
            self.logger.error(f"推荐束创建失败: {e}")

        return bundles

    def _create_goal_based_bundles(
        self,
        recommendations: List[RecommendationItem],
        user_profile: UserProfile
    ) -> List[RecommendationBundle]:
        """基于目标创建推荐束"""
        bundles = []

        if user_profile.primary_goal == "weight_loss":
            # 减脂套餐
            weight_loss_items = [
                rec for rec in recommendations
                if any(keyword in rec.title.lower() + rec.description.lower()
                      for keyword in ["减脂", "热量", "有氧", "营养"])
            ][:5]

            if weight_loss_items:
                bundle = RecommendationBundle(
                    name="快速减脂综合方案",
                    description="营养、运动、生活方式的全方位减脂建议",
                    items=weight_loss_items,
                    overall_confidence=sum(item.confidence for item in weight_loss_items) / len(weight_loss_items),
                    synergy_score=0.8,
                    estimated_timeframe="4-8周",
                    success_probability=0.75
                )
                bundles.append(bundle)

        return bundles

    def _create_time_based_bundles(
        self,
        recommendations: List[RecommendationItem],
        user_profile: UserProfile
    ) -> List[RecommendationBundle]:
        """基于时间创建推荐束"""
        bundles = []

        # 短期目标束（1-2周）
        short_term_items = [
            rec for rec in recommendations
            if rec.priority in [RecommendationPriority.CRITICAL, RecommendationPriority.HIGH]
        ][:4]

        if short_term_items:
            bundle = RecommendationBundle(
                name="2周快速启动方案",
                description="立即可实施的高优先级改善建议",
                items=short_term_items,
                overall_confidence=sum(item.confidence for item in short_term_items) / len(short_term_items),
                synergy_score=0.6,
                estimated_timeframe="1-2周",
                success_probability=0.85
            )
            bundles.append(bundle)

        return bundles

    def _create_synergy_bundles(
        self,
        recommendations: List[RecommendationItem],
        user_profile: UserProfile
    ) -> List[RecommendationBundle]:
        """基于协同效应创建推荐束"""
        bundles = []

        # 寻找具有协同效应的推荐组合
        nutrition_recs = [rec for rec in recommendations if rec.category == RecommendationType.NUTRITION]
        exercise_recs = [rec for rec in recommendations if rec.category == RecommendationType.EXERCISE]

        if nutrition_recs and exercise_recs:
            synergy_items = nutrition_recs[:2] + exercise_recs[:2]

            bundle = RecommendationBundle(
                name="营养训练协同方案",
                description="营养与训练相结合的高效方案",
                items=synergy_items,
                overall_confidence=sum(item.confidence for item in synergy_items) / len(synergy_items),
                synergy_score=0.9,
                estimated_timeframe="4-6周",
                success_probability=0.8
            )
            bundles.append(bundle)

        return bundles

    def record_user_feedback(
        self,
        user_id: int,
        recommendation_id: str,
        feedback_type: str,  # "like", "dislike", "implemented", "ignored"
        feedback_details: Dict[str, Any] = None
    ):
        """记录用户反馈"""
        feedback = {
            "user_id": user_id,
            "recommendation_id": recommendation_id,
            "feedback_type": feedback_type,
            "feedback_details": feedback_details or {},
            "timestamp": datetime.now()
        }

        self.user_feedback_history.append(feedback)

        # 更新性能统计
        if feedback_type in ["like", "implemented"]:
            self.performance_stats["accepted_recommendations"] += 1

        # 异步更新模型
        self._update_models_with_feedback(feedback)

    def _update_models_with_feedback(self, feedback: Dict[str, Any]):
        """基于反馈更新模型"""
        try:
            # 更新各个算法
            for algorithm in self.algorithms.values():
                algorithm.update_model([feedback])
        except Exception as e:
            self.logger.error(f"模型更新失败: {e}")

    def _record_recommendations(self, user_id: int, recommendations: List[RecommendationItem]):
        """记录推荐历史"""
        for rec in recommendations:
            self.recommendation_history.append({
                "user_id": user_id,
                "recommendation_id": f"{user_id}_{rec.title}_{rec.created_at}",
                "recommendation": rec,
                "timestamp": datetime.now()
            })

    def get_performance_report(self) -> Dict[str, Any]:
        """获取性能报告"""
        total_recs = self.performance_stats["total_recommendations"]
        accepted_recs = self.performance_stats["accepted_recommendations"]

        return {
            "total_recommendations": total_recs,
            "accepted_recommendations": accepted_recs,
            "acceptance_rate": accepted_recs / total_recs if total_recs > 0 else 0,
            "algorithm_performance": self.performance_stats["algorithm_performance"],
            "last_updated": datetime.now()
        }

    def export_model(self, file_path: str) -> bool:
        """导出推荐模型"""
        try:
            model_data = {
                "algorithms": {name: algo for name, algo in self.algorithms.items() if hasattr(algo, '__dict__')},
                "performance_stats": self.performance_stats,
                "config": self.config
            }

            with open(file_path, 'wb') as f:
                pickle.dump(model_data, f)

            self.logger.info(f"推荐模型已导出到: {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"模型导出失败: {e}")
            return False

    def load_model(self, file_path: str) -> bool:
        """加载推荐模型"""
        try:
            with open(file_path, 'rb') as f:
                model_data = pickle.load(f)

            self.performance_stats = model_data.get("performance_stats", {})
            self.config = model_data.get("config", {})

            # 恢复算法状态（简化实现）
            # 实际应用中需要更复杂的模型恢复逻辑

            self.logger.info(f"推荐模型已从 {file_path} 加载")
            return True

        except Exception as e:
            self.logger.error(f"模型加载失败: {e}")
            return False


# ================================
# 推荐引擎工厂
# ================================

class RecommendationEngineFactory:
    """推荐引擎工厂"""

    @staticmethod
    def create_engine(
        engine_type: str = "hybrid",
        config: Dict[str, Any] = None
    ) -> Union[HybridRecommendationEngine, RecommendationAlgorithm]:
        """创建推荐引擎"""

        if engine_type == "hybrid":
            return HybridRecommendationEngine(config)
        elif engine_type == "rule_based":
            return RuleBasedRecommendation()
        elif engine_type == "collaborative":
            return CollaborativeFilteringRecommendation()
        elif engine_type == "content_based":
            return ContentBasedRecommendation()
        elif engine_type == "ml_based":
            return MLBasedRecommendation()
        else:
            raise ValueError(f"不支持的推荐引擎类型: {engine_type}")


# ================================
# 导出所有类和函数
# ================================

__all__ = [
    # 枚举
    'RecommendationType',
    'RecommendationPriority',
    'RecommendationSource',

    # 数据结构
    'RecommendationItem',
    'RecommendationBundle',
    'UserProfile',

    # 算法基类
    'RecommendationAlgorithm',

    # 具体算法
    'RuleBasedRecommendation',
    'CollaborativeFilteringRecommendation',
    'ContentBasedRecommendation',
    'MLBasedRecommendation',

    # 主引擎
    'HybridRecommendationEngine',
    'RecommendationEngineFactory',
]


if __name__ == "__main__":
    # 推荐引擎测试
    print("=== AI智能推荐引擎测试 ===")

    # 创建测试用户档案
    test_profile = UserProfile(
        user_id=1,
        age=25,
        gender="male",
        height_cm=175,
        current_weight_kg=80,
        target_weight_kg=75,
        body_fat_percentage=15.0,
        fitness_level="intermediate",
        exercise_experience_months=24,
        preferred_activities=["跑步", "力量训练", "游泳"],
        available_time_per_day=60,
        workout_frequency_per_week=4,
        primary_goal="weight_loss",
        target_date=None,
        dietary_restrictions=[],
        supplement_preferences=[],
        budget_level="medium",
        occupation_type="sedentary",
        sleep_hours=7.5,
        stress_level=6,
        motivation_level=8,
        health_conditions=[],
        medications=[],
        injuries=[],
        weight_history=[],
        nutrition_history=[],
        exercise_history=[],
        liked_recommendations=set(),
        disliked_recommendations=set(),
        implemented_recommendations=set()
    )

    # 创建推荐引擎
    engine = RecommendationEngineFactory.create_engine("hybrid")

    # 生成推荐
    context = {
        "current_progress": 0.3,
        "adherence_rate": 0.8,
        "protein_ratio": 0.12,
        "calories_consumed": 1800,
        "tdee": 2200,
        "strength_sessions_per_week": 1
    }

    recommendations = engine.generate_recommendations(test_profile, context)

    print(f"生成了 {len(recommendations)} 个推荐:")
    for i, rec in enumerate(recommendations[:5], 1):
        print(f"\n{i}. {rec.title}")
        print(f"   类型: {rec.category.value}")
        print(f"   优先级: {rec.priority.value}")
        print(f"   置信度: {rec.confidence:.2f}")
        print(f"   推荐理由: {rec.reasoning}")
        print(f"   行动步骤: {rec.action_steps[0] if rec.action_steps else '无'}")

    # 创建推荐束
    bundles = engine.create_recommendation_bundles(recommendations, test_profile)
    print(f"\n创建了 {len(bundles)} 个推荐束:")
    for bundle in bundles:
        print(f"- {bundle.name}: {len(bundle.items)} 个推荐项")

    # 性能报告
    performance = engine.get_performance_report()
    print(f"\n性能统计:")
    print(f"- 总推荐数: {performance['total_recommendations']}")
    print(f"- 接受率: {performance['acceptance_rate']:.1%}")

    print("\n推荐引擎测试完成！")