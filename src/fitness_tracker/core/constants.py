"""
AI智能减脂监控系统 - 项目常量定义
文件位置: src/fitness_tracker/core/constants.py

功能特性:
- 健身和营养相关常量
- BMR/TDEE计算公式常量
- 身体指标正常范围
- 运动类型和强度分类
- 错误代码和状态码
- 文件类型和格式常量
- API端点和消息常量
"""

from enum import Enum, IntEnum
from typing import Dict, List, Tuple, NamedTuple
from dataclasses import dataclass


# ================================
# 应用程序基础常量
# ================================

class AppConstants:
    """应用程序基础常量"""
    APP_NAME = "AI智能减脂监控系统"
    APP_IDENTIFIER = "com.fitness.tracker"
    APP_VERSION = "1.0.0"
    COMPANY_NAME = "Fitness AI Lab"

    # 数据库相关
    DB_VERSION = 1
    MAX_DB_CONNECTIONS = 50
    DB_TIMEOUT_SECONDS = 30

    # 用户界面
    MIN_WINDOW_WIDTH = 800
    MIN_WINDOW_HEIGHT = 600
    DEFAULT_WINDOW_WIDTH = 1200
    DEFAULT_WINDOW_HEIGHT = 800


# ================================
# 健身和营养常量
# ================================

class NutritionConstants:
    """营养素热量常量"""
    # 每克营养素的热量 (kcal)
    PROTEIN_KCAL_PER_GRAM = 4.0
    CARBOHYDRATE_KCAL_PER_GRAM = 4.0
    FAT_KCAL_PER_GRAM = 9.0
    ALCOHOL_KCAL_PER_GRAM = 7.0
    FIBER_KCAL_PER_GRAM = 2.0

    # 推荐营养素比例 (%)
    PROTEIN_RATIO_MIN = 0.20  # 20%
    PROTEIN_RATIO_MAX = 0.35  # 35%
    CARB_RATIO_MIN = 0.45  # 45%
    CARB_RATIO_MAX = 0.65  # 65%
    FAT_RATIO_MIN = 0.20  # 20%
    FAT_RATIO_MAX = 0.35  # 35%

    # 每公斤体重蛋白质需求 (g/kg)
    PROTEIN_SEDENTARY = 0.8
    PROTEIN_ACTIVE = 1.2
    PROTEIN_ATHLETE = 1.6
    PROTEIN_CUTTING = 2.2  # 减脂期
    PROTEIN_BULKING = 1.8  # 增肌期

    # 水分需求 (ml/kg)
    WATER_PER_KG_BASE = 30
    WATER_PER_KG_ACTIVE = 35
    WATER_PER_KCAL = 1.0  # 1ml per kcal

    # 维生素和矿物质推荐日摄入量 (成年男性)
    VITAMIN_D_IU = 600
    VITAMIN_B12_MCG = 2.4
    IRON_MG = 8
    CALCIUM_MG = 1000
    MAGNESIUM_MG = 400
    ZINC_MG = 11


class BMRFormulas:
    """基础代谢率计算公式常量"""

    # Mifflin-St Jeor 公式 (推荐)
    class MifflinStJeor:
        MALE_BASE = 10
        MALE_WEIGHT_FACTOR = 10  # × weight(kg)
        MALE_HEIGHT_FACTOR = 6.25  # × height(cm)
        MALE_AGE_FACTOR = 5  # × age(years)
        MALE_CONSTANT = 5

        FEMALE_BASE = 10
        FEMALE_WEIGHT_FACTOR = 10
        FEMALE_HEIGHT_FACTOR = 6.25
        FEMALE_AGE_FACTOR = 5
        FEMALE_CONSTANT = -161

    # Harris-Benedict 修正公式
    class HarrisBenedict:
        MALE_BASE = 88.362
        MALE_WEIGHT_FACTOR = 13.397
        MALE_HEIGHT_FACTOR = 4.799
        MALE_AGE_FACTOR = 5.677

        FEMALE_BASE = 447.593
        FEMALE_WEIGHT_FACTOR = 9.247
        FEMALE_HEIGHT_FACTOR = 3.098
        FEMALE_AGE_FACTOR = 4.330

    # Katch-McArdle 公式 (基于瘦体重)
    class KatchMcArdle:
        BASE_FACTOR = 370
        LBM_FACTOR = 21.6  # × lean body mass(kg)


class TDEEMultipliers:
    """TDEE活动系数"""
    SEDENTARY = 1.2  # 久坐，很少运动
    LIGHTLY_ACTIVE = 1.375  # 轻度活跃，每周1-3天轻度运动
    MODERATELY_ACTIVE = 1.55  # 中度活跃，每周3-5天中等运动
    VERY_ACTIVE = 1.725  # 高度活跃，每周6-7天高强度运动
    EXTREMELY_ACTIVE = 1.9  # 极度活跃，每天高强度运动或体力工作

    # 更精细的分类
    DESK_JOB = 1.2
    DESK_JOB_WITH_EXERCISE = 1.375
    STANDING_JOB = 1.375
    PHYSICAL_JOB = 1.55
    MANUAL_LABOR = 1.725
    ATHLETE = 1.9


# ================================
# 身体指标和健康范围
# ================================

class BodyMetrics:
    """身体指标正常范围"""

    # BMI分类 (WHO标准)
    BMI_UNDERWEIGHT = 18.5
    BMI_NORMAL_MAX = 24.9
    BMI_OVERWEIGHT_MAX = 29.9
    BMI_OBESE_CLASS_1_MAX = 34.9
    BMI_OBESE_CLASS_2_MAX = 39.9

    # >40 为极度肥胖

    # 体脂率健康范围 (%)
    class BodyFatRanges:
        # 男性体脂率
        MALE_ESSENTIAL_FAT = 2.0
        MALE_ATHLETES = (6.0, 13.0)
        MALE_FITNESS = (14.0, 17.0)
        MALE_AVERAGE = (18.0, 24.0)
        MALE_OBESE = 25.0  # 以上

        # 女性体脂率
        FEMALE_ESSENTIAL_FAT = 10.0
        FEMALE_ATHLETES = (16.0, 20.0)
        FEMALE_FITNESS = (21.0, 24.0)
        FEMALE_AVERAGE = (25.0, 31.0)
        FEMALE_OBESE = 32.0  # 以上

    # 心率范围 (bpm)
    RESTING_HR_MIN = 60
    RESTING_HR_MAX = 100
    MAX_HR_FORMULA_220 = 220  # 220 - age
    MAX_HR_FORMULA_TANAKA = 208  # 208 - 0.7 * age (更准确)

    # 血压正常范围 (mmHg)
    SYSTOLIC_NORMAL_MAX = 120
    DIASTOLIC_NORMAL_MAX = 80
    SYSTOLIC_HIGH_MIN = 140
    DIASTOLIC_HIGH_MIN = 90

    # 体重变化安全范围
    MAX_WEIGHT_LOSS_PER_WEEK_KG = 1.0  # 每周最大安全减重
    MAX_WEIGHT_GAIN_PER_WEEK_KG = 0.5  # 每周最大健康增重
    MIN_CALORIE_DEFICIT = 200  # 最小热量缺口
    MAX_CALORIE_DEFICIT = 1000  # 最大热量缺口


# ================================
# 运动和训练常量
# ================================

class ExerciseType(Enum):
    """运动类型枚举"""
    CARDIO = "cardio"
    STRENGTH = "strength"
    FLEXIBILITY = "flexibility"
    BALANCE = "balance"
    SPORTS = "sports"
    HIIT = "hiit"
    YOGA = "yoga"
    PILATES = "pilates"
    SWIMMING = "swimming"
    CYCLING = "cycling"
    RUNNING = "running"
    WALKING = "walking"


class ExerciseIntensity(IntEnum):
    """运动强度级别 (METs)"""
    VERY_LIGHT = 1  # 看电视、坐着
    LIGHT = 3  # 慢走、轻家务
    MODERATE = 5  # 快走、慢跑
    VIGOROUS = 7  # 跑步、游泳
    VERY_VIGOROUS = 9  # 快跑、竞技运动
    MAXIMUM = 12  # 全力冲刺


class WorkoutSplit(Enum):
    """训练分化类型"""
    FULL_BODY = "full_body"
    UPPER_LOWER = "upper_lower"
    PUSH_PULL_LEGS = "push_pull_legs"
    BODY_PART_SPLIT = "body_part_split"
    STRONGMAN = "strongman"
    POWERLIFTING = "powerlifting"
    BODYBUILDING = "bodybuilding"


class MuscleGroup(Enum):
    """肌肉群分类"""
    CHEST = "chest"
    BACK = "back"
    SHOULDERS = "shoulders"
    BICEPS = "biceps"
    TRICEPS = "triceps"
    FOREARMS = "forearms"
    ABS = "abs"
    OBLIQUES = "obliques"
    QUADS = "quadriceps"
    HAMSTRINGS = "hamstrings"
    GLUTES = "glutes"
    CALVES = "calves"
    TRAPS = "traps"
    LATS = "lats"
    DELTS = "delts"


# METs值常量 (代谢当量)
EXERCISE_METS = {
    # 有氧运动
    "walking_slow": 2.5,
    "walking_moderate": 3.5,
    "walking_fast": 4.0,
    "jogging": 7.0,
    "running_8mph": 11.5,
    "cycling_moderate": 6.8,
    "cycling_vigorous": 10.0,
    "swimming_moderate": 5.8,
    "swimming_vigorous": 10.0,

    # 力量训练
    "weight_training_light": 3.0,
    "weight_training_moderate": 5.0,
    "weight_training_vigorous": 6.0,

    # 运动项目
    "basketball": 6.5,
    "tennis": 7.0,
    "soccer": 7.0,
    "volleyball": 4.0,
    "badminton": 5.5,

    # 其他活动
    "yoga": 2.5,
    "pilates": 3.0,
    "dancing": 4.8,
    "hiking": 6.0,
}


# ================================
# 时间和日期常量
# ================================

class TimeConstants:
    """时间相关常量"""
    SECONDS_PER_MINUTE = 60
    MINUTES_PER_HOUR = 60
    HOURS_PER_DAY = 24
    DAYS_PER_WEEK = 7
    DAYS_PER_MONTH = 30
    DAYS_PER_YEAR = 365

    # 数据分析窗口
    SHORT_TERM_DAYS = 7  # 短期趋势
    MEDIUM_TERM_DAYS = 30  # 中期趋势
    LONG_TERM_DAYS = 90  # 长期趋势

    # 模型训练周期
    MODEL_RETRAIN_DAYS = 30
    MIN_TRAINING_SAMPLES = 14
    PREDICTION_HORIZON_DAYS = 7


# ================================
# 错误代码和状态
# ================================

class ErrorCode(IntEnum):
    """错误代码"""
    SUCCESS = 0

    # 通用错误 (1000-1999)
    UNKNOWN_ERROR = 1000
    INVALID_INPUT = 1001
    MISSING_PARAMETER = 1002
    INVALID_PARAMETER = 1003
    PERMISSION_DENIED = 1004

    # 数据库错误 (2000-2999)
    DATABASE_ERROR = 2000
    CONNECTION_FAILED = 2001
    QUERY_FAILED = 2002
    TRANSACTION_FAILED = 2003
    CONSTRAINT_VIOLATION = 2004

    # 用户错误 (3000-3999)
    USER_NOT_FOUND = 3000
    USER_ALREADY_EXISTS = 3001
    INVALID_CREDENTIALS = 3002
    SESSION_EXPIRED = 3003

    # 数据验证错误 (4000-4999)
    INVALID_WEIGHT = 4000
    INVALID_HEIGHT = 4001
    INVALID_AGE = 4002
    INVALID_BODY_FAT = 4003
    INVALID_CALORIES = 4004
    INVALID_EXERCISE_DURATION = 4005

    # AI模型错误 (5000-5999)
    MODEL_NOT_FOUND = 5000
    MODEL_LOAD_FAILED = 5001
    PREDICTION_FAILED = 5002
    INSUFFICIENT_DATA = 5003
    MODEL_TRAINING_FAILED = 5004

    # 文件操作错误 (6000-6999)
    FILE_NOT_FOUND = 6000
    FILE_READ_ERROR = 6001
    FILE_WRITE_ERROR = 6002
    INVALID_FILE_FORMAT = 6003
    FILE_TOO_LARGE = 6004


class StatusCode(IntEnum):
    """状态代码"""
    INACTIVE = 0
    ACTIVE = 1
    PENDING = 2
    PROCESSING = 3
    COMPLETED = 4
    FAILED = 5
    CANCELLED = 6
    EXPIRED = 7


# ================================
# 文件和格式常量
# ================================

class FileConstants:
    """文件相关常量"""

    # 支持的文件扩展名
    SUPPORTED_IMAGE_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.gif', '.bmp']
    SUPPORTED_DATA_EXTENSIONS = ['.json', '.csv', '.xlsx', '.xml']
    SUPPORTED_BACKUP_EXTENSIONS = ['.db', '.sql', '.zip']

    # MIME类型
    MIME_TYPES = {
        'json': 'application/json',
        'csv': 'text/csv',
        'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'pdf': 'application/pdf',
        'png': 'image/png',
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
    }

    # 文件大小限制 (bytes)
    MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5MB
    MAX_DATA_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    MAX_BACKUP_SIZE = 100 * 1024 * 1024  # 100MB

    # 文件名模式
    BACKUP_FILENAME_PATTERN = "backup_{timestamp}.db"
    EXPORT_FILENAME_PATTERN = "fitness_data_{timestamp}.{format}"
    LOG_FILENAME_PATTERN = "{date}_{level}.log"


# ================================
# API和消息常量
# ================================

class APIConstants:
    """API相关常量"""

    # HTTP状态码
    HTTP_OK = 200
    HTTP_CREATED = 201
    HTTP_BAD_REQUEST = 400
    HTTP_UNAUTHORIZED = 401
    HTTP_FORBIDDEN = 403
    HTTP_NOT_FOUND = 404
    HTTP_INTERNAL_ERROR = 500

    # 请求限制
    MAX_REQUEST_SIZE = 10 * 1024 * 1024  # 10MB
    REQUEST_TIMEOUT = 30  # seconds
    MAX_RETRY_ATTEMPTS = 3
    RETRY_DELAY = 1  # seconds

    # API版本
    API_VERSION = "v1"

    # 端点路径
    ENDPOINTS = {
        'health_check': '/health',
        'user_profile': '/user/profile',
        'weight_data': '/data/weight',
        'nutrition_data': '/data/nutrition',
        'exercise_data': '/data/exercise',
        'predictions': '/ai/predictions',
        'recommendations': '/ai/recommendations',
        'export_data': '/export',
        'import_data': '/import',
    }


class MessageConstants:
    """用户消息常量"""

    # 成功消息
    SUCCESS_MESSAGES = {
        'data_saved': '数据保存成功！',
        'profile_updated': '个人资料更新成功！',
        'prediction_completed': '预测分析完成！',
        'backup_created': '数据备份创建成功！',
        'data_exported': '数据导出成功！',
        'settings_saved': '设置保存成功！',
    }

    # 错误消息
    ERROR_MESSAGES = {
        'invalid_weight': '请输入有效的体重值 (30-300kg)',
        'invalid_height': '请输入有效的身高值 (100-250cm)',
        'invalid_age': '请输入有效的年龄 (16-100岁)',
        'invalid_calories': '请输入有效的卡路里值 (500-8000)',
        'database_error': '数据库操作失败，请重试',
        'network_error': '网络连接失败，请检查网络设置',
        'file_not_found': '找不到指定的文件',
        'permission_denied': '没有执行此操作的权限',
        'insufficient_data': '数据不足，无法进行预测分析',
    }

    # 警告消息
    WARNING_MESSAGES = {
        'rapid_weight_loss': '体重下降过快，请注意身体健康！',
        'high_calorie_deficit': '热量缺口过大，可能影响健康',
        'low_protein_intake': '蛋白质摄入不足，可能影响肌肉保持',
        'irregular_data': '数据记录不规律，可能影响预测准确性',
    }

    # 信息提示
    INFO_MESSAGES = {
        'first_run': '欢迎使用AI智能减脂监控系统！',
        'data_sync': '正在同步数据...',
        'model_training': '正在训练AI模型，请稍候...',
        'backup_reminder': '建议定期备份您的数据',
        'update_available': '发现新版本，建议更新',
    }


# ================================
# 数学和科学常量
# ================================

class MathConstants:
    """数学常量"""
    PI = 3.14159265359
    E = 2.71828182846
    GOLDEN_RATIO = 1.61803398875

    # 统计常量
    CONFIDENCE_INTERVAL_95 = 1.96
    CONFIDENCE_INTERVAL_99 = 2.58

    # 机器学习
    DEFAULT_TRAIN_TEST_SPLIT = 0.8
    DEFAULT_RANDOM_STATE = 42
    DEFAULT_CV_FOLDS = 5


class PhysicalConstants:
    """物理常量"""
    # 重力加速度
    GRAVITY_MS2 = 9.80665

    # 体温
    NORMAL_BODY_TEMP_CELSIUS = 37.0
    NORMAL_BODY_TEMP_FAHRENHEIT = 98.6

    # 单位转换
    KG_TO_LB = 2.20462
    LB_TO_KG = 0.453592
    CM_TO_INCHES = 0.393701
    INCHES_TO_CM = 2.54

    # 热量单位转换
    KCAL_TO_KJ = 4.184
    KJ_TO_KCAL = 0.239006


# ================================
# 验证规则常量
# ================================

class ValidationRules:
    """数据验证规则"""

    # 数值范围
    WEIGHT_MIN_KG = 30.0
    WEIGHT_MAX_KG = 300.0
    HEIGHT_MIN_CM = 100.0
    HEIGHT_MAX_CM = 250.0
    AGE_MIN = 16
    AGE_MAX = 100
    BODY_FAT_MIN = 3.0
    BODY_FAT_MAX = 50.0

    # 热量范围
    CALORIES_MIN = 500
    CALORIES_MAX = 8000
    PROTEIN_MIN_G = 0
    PROTEIN_MAX_G = 500
    CARBS_MIN_G = 0
    CARBS_MAX_G = 1000
    FAT_MIN_G = 0
    FAT_MAX_G = 300

    # 运动时长
    EXERCISE_DURATION_MIN = 1  # 分钟
    EXERCISE_DURATION_MAX = 600  # 10小时

    # 字符串长度
    NAME_MIN_LENGTH = 1
    NAME_MAX_LENGTH = 50
    NOTES_MAX_LENGTH = 1000

    # 正则表达式模式
    EMAIL_PATTERN = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    PHONE_PATTERN = r'^\+?[1-9]\d{1,14}$'
    USERNAME_PATTERN = r'^[a-zA-Z0-9_]{3,20}$'


# ================================
# 主题和样式常量
# ================================

class ThemeConstants:
    """主题样式常量"""

    # 圆角半径
    BORDER_RADIUS_SMALL = 4
    BORDER_RADIUS_MEDIUM = 8
    BORDER_RADIUS_LARGE = 12
    BORDER_RADIUS_EXTRA_LARGE = 16

    # 间距
    SPACING_TINY = 4
    SPACING_SMALL = 8
    SPACING_MEDIUM = 16
    SPACING_LARGE = 24
    SPACING_EXTRA_LARGE = 32

    # 阴影
    SHADOW_LIGHT = "0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.24)"
    SHADOW_MEDIUM = "0 3px 6px rgba(0,0,0,0.16), 0 3px 6px rgba(0,0,0,0.23)"
    SHADOW_HEAVY = "0 10px 20px rgba(0,0,0,0.19), 0 6px 6px rgba(0,0,0,0.23)"

    # 动画持续时间 (毫秒)
    ANIMATION_FAST = 150
    ANIMATION_NORMAL = 250
    ANIMATION_SLOW = 350

    # Z-index层级
    Z_INDEX_DROPDOWN = 1000
    Z_INDEX_MODAL = 1010
    Z_INDEX_NOTIFICATION = 1020
    Z_INDEX_TOOLTIP = 1030


# ================================
# 导出所有常量
# ================================

__all__ = [
    'AppConstants',
    'NutritionConstants',
    'BMRFormulas',
    'TDEEMultipliers',
    'BodyMetrics',
    'ExerciseType',
    'ExerciseIntensity',
    'WorkoutSplit',
    'MuscleGroup',
    'EXERCISE_METS',
    'TimeConstants',
    'ErrorCode',
    'StatusCode',
    'FileConstants',
    'APIConstants',
    'MessageConstants',
    'MathConstants',
    'PhysicalConstants',
    'ValidationRules',
    'ThemeConstants',
]

if __name__ == "__main__":
    # 常量测试
    print("=== AI智能减脂监控系统常量测试 ===")
    print(f"应用名称: {AppConstants.APP_NAME}")
    print(f"蛋白质热量: {NutritionConstants.PROTEIN_KCAL_PER_GRAM} kcal/g")
    print(f"男性BMR基础值: {BMRFormulas.MifflinStJeor.MALE_BASE}")
    print(f"久坐TDEE系数: {TDEEMultipliers.SEDENTARY}")
    print(f"正常BMI上限: {BodyMetrics.BMI_NORMAL_MAX}")
    print(f"跑步METs值: {EXERCISE_METS['running_8mph']}")
    print(f"体重验证范围: {ValidationRules.WEIGHT_MIN_KG}-{ValidationRules.WEIGHT_MAX_KG}kg")
    print(f"成功状态码: {ErrorCode.SUCCESS}")
    print("所有常量定义完成！")