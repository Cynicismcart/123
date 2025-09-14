"""
AI智能减脂监控系统 - 自定义异常处理系统
文件位置: src/fitness_tracker/core/exceptions.py

功能特性:
- 完整的异常类层次结构
- 业务逻辑异常处理
- 数据库操作异常
- AI模型相关异常
- 用户界面异常
- 文件操作异常
- 网络和API异常
- 异常处理装饰器
- 自动错误日志记录
- 用户友好的错误消息
- 异常链追踪和分析
"""

import sys
import traceback
import functools
import logging
from typing import Dict, Any, Optional, List, Union, Callable
from datetime import datetime
from pathlib import Path
from enum import Enum

# 导入自定义常量
try:
    from .constants import ErrorCode, MessageConstants
except ImportError:
    # 开发时的相对导入
    from constants import ErrorCode, MessageConstants


# ================================
# 异常严重程度枚举
# ================================

class ExceptionSeverity(Enum):
    """异常严重程度"""
    LOW = "low"  # 可恢复的轻微错误
    MEDIUM = "medium"  # 需要用户注意的错误
    HIGH = "high"  # 影响功能的严重错误
    CRITICAL = "critical"  # 可能导致数据丢失或系统崩溃


class ExceptionCategory(Enum):
    """异常分类"""
    VALIDATION = "validation"  # 数据验证
    DATABASE = "database"  # 数据库操作
    AI_MODEL = "ai_model"  # AI模型相关
    UI = "ui"  # 用户界面
    FILE_IO = "file_io"  # 文件操作
    NETWORK = "network"  # 网络通信
    SECURITY = "security"  # 安全相关
    CONFIGURATION = "configuration"  # 配置相关
    BUSINESS_LOGIC = "business_logic"  # 业务逻辑


# ================================
# 基础异常类
# ================================

class FitnessTrackerException(Exception):
    """
    健身追踪系统基础异常类

    所有自定义异常的基类，提供统一的异常处理接口
    """

    def __init__(
            self,
            message: str,
            error_code: ErrorCode = ErrorCode.UNKNOWN_ERROR,
            severity: ExceptionSeverity = ExceptionSeverity.MEDIUM,
            category: ExceptionCategory = ExceptionCategory.BUSINESS_LOGIC,
            details: Optional[Dict[str, Any]] = None,
            cause: Optional[Exception] = None,
            user_message: Optional[str] = None,
            suggestions: Optional[List[str]] = None,
            context: Optional[Dict[str, Any]] = None
    ):
        """
        初始化异常

        Args:
            message: 详细的错误描述（开发者用）
            error_code: 错误代码
            severity: 异常严重程度
            category: 异常分类
            details: 异常详细信息
            cause: 引发此异常的原始异常
            user_message: 用户友好的错误消息
            suggestions: 解决建议
            context: 异常上下文信息
        """
        super().__init__(message)

        self.message = message
        self.error_code = error_code
        self.severity = severity
        self.category = category
        self.details = details or {}
        self.cause = cause
        self.user_message = user_message or message
        self.suggestions = suggestions or []
        self.context = context or {}

        # 自动记录异常信息
        self.timestamp = datetime.now()
        self.stack_trace = traceback.format_exc() if cause else None

        # 自动日志记录
        self._log_exception()

    def _log_exception(self):
        """记录异常到日志"""
        logger = logging.getLogger(f"exceptions.{self.category.value}")

        log_data = {
            "error_code": self.error_code.value,
            "message": self.message,
            "severity": self.severity.value,
            "category": self.category.value,
            "user_message": self.user_message,
            "details": self.details,
            "context": self.context,
            "timestamp": self.timestamp.isoformat(),
        }

        if self.severity == ExceptionSeverity.CRITICAL:
            logger.critical("Critical exception occurred", extra=log_data)
        elif self.severity == ExceptionSeverity.HIGH:
            logger.error("High severity exception occurred", extra=log_data)
        elif self.severity == ExceptionSeverity.MEDIUM:
            logger.warning("Medium severity exception occurred", extra=log_data)
        else:
            logger.info("Low severity exception occurred", extra=log_data)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "error_code": self.error_code.value,
            "message": self.message,
            "user_message": self.user_message,
            "severity": self.severity.value,
            "category": self.category.value,
            "details": self.details,
            "suggestions": self.suggestions,
            "context": self.context,
            "timestamp": self.timestamp.isoformat(),
            "stack_trace": self.stack_trace
        }

    def add_context(self, key: str, value: Any) -> 'FitnessTrackerException':
        """添加上下文信息"""
        self.context[key] = value
        return self

    def add_suggestion(self, suggestion: str) -> 'FitnessTrackerException':
        """添加解决建议"""
        self.suggestions.append(suggestion)
        return self

    def __str__(self) -> str:
        return f"[{self.error_code.name}] {self.message}"

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}("
            f"message='{self.message}', "
            f"error_code={self.error_code.name}, "
            f"severity={self.severity.value})"
        )


# ================================
# 数据验证异常
# ================================

class ValidationError(FitnessTrackerException):
    """数据验证异常基类"""

    def __init__(
            self,
            message: str,
            field_name: str = None,
            field_value: Any = None,
            expected_range: tuple = None,
            **kwargs
    ):
        kwargs.setdefault('category', ExceptionCategory.VALIDATION)
        kwargs.setdefault('severity', ExceptionSeverity.MEDIUM)

        if field_name:
            kwargs.setdefault('details', {}).update({
                'field_name': field_name,
                'field_value': field_value,
                'expected_range': expected_range
            })

        super().__init__(message, **kwargs)


class InvalidWeightError(ValidationError):
    """无效体重数据异常"""

    def __init__(self, weight: float, min_weight: float = 30.0, max_weight: float = 300.0):
        message = f"体重值 {weight}kg 无效，有效范围: {min_weight}-{max_weight}kg"
        user_message = MessageConstants.ERROR_MESSAGES['invalid_weight']

        super().__init__(
            message=message,
            error_code=ErrorCode.INVALID_WEIGHT,
            field_name='weight',
            field_value=weight,
            expected_range=(min_weight, max_weight),
            user_message=user_message,
            suggestions=[
                "请检查输入的体重数值是否正确",
                "体重应在30-300公斤范围内",
                "如需特殊情况处理请联系技术支持"
            ]
        )


class InvalidHeightError(ValidationError):
    """无效身高数据异常"""

    def __init__(self, height: float, min_height: float = 100.0, max_height: float = 250.0):
        message = f"身高值 {height}cm 无效，有效范围: {min_height}-{max_height}cm"
        user_message = MessageConstants.ERROR_MESSAGES['invalid_height']

        super().__init__(
            message=message,
            error_code=ErrorCode.INVALID_HEIGHT,
            field_name='height',
            field_value=height,
            expected_range=(min_height, max_height),
            user_message=user_message,
            suggestions=[
                "请检查输入的身高数值是否正确",
                "身高应在100-250厘米范围内"
            ]
        )


class InvalidAgeError(ValidationError):
    """无效年龄数据异常"""

    def __init__(self, age: int, min_age: int = 16, max_age: int = 100):
        message = f"年龄值 {age} 无效，有效范围: {min_age}-{max_age}岁"
        user_message = MessageConstants.ERROR_MESSAGES['invalid_age']

        super().__init__(
            message=message,
            error_code=ErrorCode.INVALID_AGE,
            field_name='age',
            field_value=age,
            expected_range=(min_age, max_age),
            user_message=user_message,
            suggestions=[
                "请检查输入的年龄是否正确",
                "年龄应在16-100岁范围内"
            ]
        )


class InvalidBodyFatError(ValidationError):
    """无效体脂率数据异常"""

    def __init__(self, body_fat: float, min_fat: float = 3.0, max_fat: float = 50.0):
        message = f"体脂率 {body_fat}% 无效，有效范围: {min_fat}-{max_fat}%"

        super().__init__(
            message=message,
            error_code=ErrorCode.INVALID_BODY_FAT,
            field_name='body_fat_percentage',
            field_value=body_fat,
            expected_range=(min_fat, max_fat),
            user_message="请输入有效的体脂率 (3-50%)",
            suggestions=[
                "请检查体脂率数值是否正确",
                "体脂率应在3-50%范围内",
                "如使用体脂秤测量，请确保测量条件一致"
            ]
        )


class InvalidCalorieError(ValidationError):
    """无效热量数据异常"""

    def __init__(self, calories: float, min_cal: float = 500, max_cal: float = 8000):
        message = f"热量值 {calories}kcal 无效，有效范围: {min_cal}-{max_cal}kcal"
        user_message = MessageConstants.ERROR_MESSAGES['invalid_calories']

        super().__init__(
            message=message,
            error_code=ErrorCode.INVALID_CALORIES,
            field_name='calories',
            field_value=calories,
            expected_range=(min_cal, max_cal),
            user_message=user_message,
            suggestions=[
                "请检查输入的热量数值",
                "日摄入热量通常在800-4000kcal范围内",
                "如有特殊饮食需求请咨询营养师"
            ]
        )


class InvalidExerciseDurationError(ValidationError):
    """无效运动时长异常"""

    def __init__(self, duration: int, min_duration: int = 1, max_duration: int = 600):
        message = f"运动时长 {duration}分钟 无效，有效范围: {min_duration}-{max_duration}分钟"

        super().__init__(
            message=message,
            error_code=ErrorCode.INVALID_EXERCISE_DURATION,
            field_name='exercise_duration',
            field_value=duration,
            expected_range=(min_duration, max_duration),
            user_message="请输入有效的运动时长 (1-600分钟)",
            suggestions=[
                "运动时长应在1-600分钟范围内",
                "如运动超过10小时请分次记录"
            ]
        )


# ================================
# 数据库异常
# ================================

class DatabaseError(FitnessTrackerException):
    """数据库异常基类"""

    def __init__(self, message: str, query: str = None, **kwargs):
        kwargs.setdefault('category', ExceptionCategory.DATABASE)
        kwargs.setdefault('severity', ExceptionSeverity.HIGH)
        kwargs.setdefault('user_message', MessageConstants.ERROR_MESSAGES['database_error'])

        if query:
            kwargs.setdefault('details', {})['query'] = query

        super().__init__(message, **kwargs)


class DatabaseConnectionError(DatabaseError):
    """数据库连接异常"""

    def __init__(self, db_path: str = None, cause: Exception = None):
        message = f"数据库连接失败"
        if db_path:
            message += f": {db_path}"

        super().__init__(
            message=message,
            error_code=ErrorCode.CONNECTION_FAILED,
            severity=ExceptionSeverity.CRITICAL,
            cause=cause,
            details={'database_path': db_path},
            suggestions=[
                "检查数据库文件是否存在",
                "确认数据库文件权限正确",
                "检查磁盘空间是否充足",
                "尝试重启应用程序"
            ]
        )


class DatabaseQueryError(DatabaseError):
    """数据库查询异常"""

    def __init__(self, query: str, cause: Exception = None):
        message = f"数据库查询执行失败: {query}"

        super().__init__(
            message=message,
            error_code=ErrorCode.QUERY_FAILED,
            query=query,
            cause=cause,
            suggestions=[
                "检查SQL语句语法",
                "确认表和字段名称正确",
                "检查数据库连接状态"
            ]
        )


class DatabaseTransactionError(DatabaseError):
    """数据库事务异常"""

    def __init__(self, operation: str, cause: Exception = None):
        message = f"数据库事务失败: {operation}"

        super().__init__(
            message=message,
            error_code=ErrorCode.TRANSACTION_FAILED,
            cause=cause,
            details={'operation': operation},
            suggestions=[
                "检查数据完整性约束",
                "确认并发访问控制",
                "重试操作"
            ]
        )


class DatabaseConstraintError(DatabaseError):
    """数据库约束异常"""

    def __init__(self, constraint: str, value: Any = None, cause: Exception = None):
        message = f"数据库约束违反: {constraint}"
        if value:
            message += f", 值: {value}"

        super().__init__(
            message=message,
            error_code=ErrorCode.CONSTRAINT_VIOLATION,
            cause=cause,
            details={'constraint': constraint, 'value': value},
            user_message="数据保存失败，存在重复或无效数据",
            suggestions=[
                "检查数据的唯一性",
                "确认外键关系正确",
                "验证数据格式和范围"
            ]
        )


# ================================
# AI模型异常
# ================================

class AIModelError(FitnessTrackerException):
    """AI模型异常基类"""

    def __init__(self, message: str, model_name: str = None, **kwargs):
        kwargs.setdefault('category', ExceptionCategory.AI_MODEL)
        kwargs.setdefault('severity', ExceptionSeverity.HIGH)

        if model_name:
            kwargs.setdefault('details', {})['model_name'] = model_name

        super().__init__(message, **kwargs)


class ModelNotFoundError(AIModelError):
    """模型文件未找到异常"""

    def __init__(self, model_path: str):
        message = f"AI模型文件未找到: {model_path}"

        super().__init__(
            message=message,
            error_code=ErrorCode.MODEL_NOT_FOUND,
            severity=ExceptionSeverity.CRITICAL,
            details={'model_path': model_path},
            user_message="AI模型文件丢失，请重新初始化",
            suggestions=[
                "检查模型文件路径是否正确",
                "重新下载或训练模型",
                "检查文件权限",
                "联系技术支持"
            ]
        )


class ModelLoadError(AIModelError):
    """模型加载异常"""

    def __init__(self, model_name: str, cause: Exception = None):
        message = f"AI模型加载失败: {model_name}"

        super().__init__(
            message=message,
            error_code=ErrorCode.MODEL_LOAD_FAILED,
            model_name=model_name,
            cause=cause,
            user_message="AI模型加载失败，部分功能可能不可用",
            suggestions=[
                "检查模型文件完整性",
                "确认Python环境和依赖包",
                "尝试重新训练模型",
                "检查系统内存是否充足"
            ]
        )


class PredictionError(AIModelError):
    """模型预测异常"""

    def __init__(self, model_name: str, input_data: Dict = None, cause: Exception = None):
        message = f"AI模型预测失败: {model_name}"

        super().__init__(
            message=message,
            error_code=ErrorCode.PREDICTION_FAILED,
            model_name=model_name,
            cause=cause,
            details={'input_data': input_data},
            user_message="智能预测暂时不可用，请稍后重试",
            suggestions=[
                "检查输入数据格式",
                "确认数据完整性",
                "稍后重试",
                "使用手动计算替代"
            ]
        )


class InsufficientDataError(AIModelError):
    """数据不足异常"""

    def __init__(self, required_samples: int, available_samples: int):
        message = f"训练数据不足: 需要{required_samples}条，当前{available_samples}条"

        super().__init__(
            message=message,
            error_code=ErrorCode.INSUFFICIENT_DATA,
            severity=ExceptionSeverity.MEDIUM,
            details={
                'required_samples': required_samples,
                'available_samples': available_samples
            },
            user_message=MessageConstants.ERROR_MESSAGES['insufficient_data'],
            suggestions=[
                f"至少需要{required_samples}天的数据记录",
                "请继续记录日常数据",
                "暂时使用标准公式计算",
                "数据充足后系统会自动启用AI预测"
            ]
        )


class ModelTrainingError(AIModelError):
    """模型训练异常"""

    def __init__(self, model_name: str, cause: Exception = None):
        message = f"AI模型训练失败: {model_name}"

        super().__init__(
            message=message,
            error_code=ErrorCode.MODEL_TRAINING_FAILED,
            model_name=model_name,
            cause=cause,
            user_message="AI模型更新失败，将使用之前版本",
            suggestions=[
                "检查训练数据质量",
                "确认系统资源充足",
                "检查训练参数配置",
                "使用默认模型参数"
            ]
        )


# ================================
# 用户界面异常
# ================================

class UIError(FitnessTrackerException):
    """用户界面异常基类"""

    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('category', ExceptionCategory.UI)
        kwargs.setdefault('severity', ExceptionSeverity.MEDIUM)
        super().__init__(message, **kwargs)


class WidgetInitializationError(UIError):
    """控件初始化异常"""

    def __init__(self, widget_name: str, cause: Exception = None):
        message = f"UI控件初始化失败: {widget_name}"

        super().__init__(
            message=message,
            cause=cause,
            details={'widget_name': widget_name},
            user_message="界面加载失败，请重启应用",
            suggestions=[
                "重启应用程序",
                "检查系统主题设置",
                "更新显卡驱动",
                "联系技术支持"
            ]
        )


class ChartRenderError(UIError):
    """图表渲染异常"""

    def __init__(self, chart_type: str, data_points: int = None, cause: Exception = None):
        message = f"图表渲染失败: {chart_type}"
        if data_points:
            message += f", 数据点数: {data_points}"

        super().__init__(
            message=message,
            cause=cause,
            details={'chart_type': chart_type, 'data_points': data_points},
            user_message="图表显示异常，请刷新页面",
            suggestions=[
                "减少显示的数据范围",
                "刷新图表视图",
                "检查数据完整性",
                "切换到表格视图"
            ]
        )


class ThemeLoadError(UIError):
    """主题加载异常"""

    def __init__(self, theme_name: str, cause: Exception = None):
        message = f"主题加载失败: {theme_name}"

        super().__init__(
            message=message,
            cause=cause,
            details={'theme_name': theme_name},
            user_message="主题切换失败，将使用默认主题",
            suggestions=[
                "重置为默认主题",
                "检查主题文件完整性",
                "清除主题缓存"
            ]
        )


# ================================
# 文件操作异常
# ================================

class FileOperationError(FitnessTrackerException):
    """文件操作异常基类"""

    def __init__(self, message: str, file_path: str = None, **kwargs):
        kwargs.setdefault('category', ExceptionCategory.FILE_IO)
        kwargs.setdefault('severity', ExceptionSeverity.MEDIUM)

        if file_path:
            kwargs.setdefault('details', {})['file_path'] = file_path

        super().__init__(message, **kwargs)


class FileNotFoundError(FileOperationError):
    """文件未找到异常"""

    def __init__(self, file_path: str):
        message = f"文件未找到: {file_path}"

        super().__init__(
            message=message,
            error_code=ErrorCode.FILE_NOT_FOUND,
            file_path=file_path,
            user_message=MessageConstants.ERROR_MESSAGES['file_not_found'],
            suggestions=[
                "检查文件路径是否正确",
                "确认文件是否已被删除或移动",
                "检查文件访问权限"
            ]
        )


class FileReadError(FileOperationError):
    """文件读取异常"""

    def __init__(self, file_path: str, cause: Exception = None):
        message = f"文件读取失败: {file_path}"

        super().__init__(
            message=message,
            error_code=ErrorCode.FILE_READ_ERROR,
            file_path=file_path,
            cause=cause,
            user_message="文件读取失败，请检查文件格式",
            suggestions=[
                "确认文件格式正确",
                "检查文件是否损坏",
                "确认文件访问权限",
                "尝试使用其他应用打开文件"
            ]
        )


class FileWriteError(FileOperationError):
    """文件写入异常"""

    def __init__(self, file_path: str, cause: Exception = None):
        message = f"文件写入失败: {file_path}"

        super().__init__(
            message=message,
            error_code=ErrorCode.FILE_WRITE_ERROR,
            file_path=file_path,
            cause=cause,
            user_message="文件保存失败，请检查磁盘空间",
            suggestions=[
                "检查磁盘空间是否充足",
                "确认文件写入权限",
                "检查目标目录是否存在",
                "尝试保存到其他位置"
            ]
        )


class InvalidFileFormatError(FileOperationError):
    """无效文件格式异常"""

    def __init__(self, file_path: str, expected_formats: List[str] = None):
        message = f"无效的文件格式: {file_path}"
        if expected_formats:
            message += f", 支持的格式: {', '.join(expected_formats)}"

        super().__init__(
            message=message,
            error_code=ErrorCode.INVALID_FILE_FORMAT,
            file_path=file_path,
            details={'expected_formats': expected_formats},
            user_message="文件格式不支持，请选择正确的文件",
            suggestions=[
                f"支持的文件格式: {', '.join(expected_formats or ['未知'])}",
                "检查文件扩展名",
                "尝试转换文件格式"
            ]
        )


class FileTooLargeError(FileOperationError):
    """文件过大异常"""

    def __init__(self, file_path: str, file_size: int, max_size: int):
        message = f"文件过大: {file_path}, 大小: {file_size}bytes, 最大允许: {max_size}bytes"

        super().__init__(
            message=message,
            error_code=ErrorCode.FILE_TOO_LARGE,
            file_path=file_path,
            details={'file_size': file_size, 'max_size': max_size},
            user_message=f"文件大小超过限制 ({max_size // (1024 * 1024)}MB)",
            suggestions=[
                "选择较小的文件",
                "压缩文件后重试",
                "分批导入数据"
            ]
        )


# ================================
# 网络和API异常
# ================================

class NetworkError(FitnessTrackerException):
    """网络异常基类"""

    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('category', ExceptionCategory.NETWORK)
        kwargs.setdefault('severity', ExceptionSeverity.MEDIUM)
        kwargs.setdefault('user_message', MessageConstants.ERROR_MESSAGES['network_error'])
        super().__init__(message, **kwargs)


class APIConnectionError(NetworkError):
    """API连接异常"""

    def __init__(self, endpoint: str, status_code: int = None, cause: Exception = None):
        message = f"API连接失败: {endpoint}"
        if status_code:
            message += f", 状态码: {status_code}"

        super().__init__(
            message=message,
            cause=cause,
            details={'endpoint': endpoint, 'status_code': status_code},
            suggestions=[
                "检查网络连接",
                "确认API服务状态",
                "稍后重试",
                "使用离线模式"
            ]
        )


class APITimeoutError(NetworkError):
    """API超时异常"""

    def __init__(self, endpoint: str, timeout: int):
        message = f"API请求超时: {endpoint}, 超时时间: {timeout}秒"

        super().__init__(
            message=message,
            details={'endpoint': endpoint, 'timeout': timeout},
            user_message="网络请求超时，请检查网络连接",
            suggestions=[
                "检查网络速度",
                "增加请求超时时间",
                "稍后重试",
                "切换网络连接"
            ]
        )


# ================================
# 安全异常
# ================================

class SecurityError(FitnessTrackerException):
    """安全异常基类"""

    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('category', ExceptionCategory.SECURITY)
        kwargs.setdefault('severity', ExceptionSeverity.HIGH)
        kwargs.setdefault('user_message', MessageConstants.ERROR_MESSAGES['permission_denied'])
        super().__init__(message, **kwargs)


class EncryptionError(SecurityError):
    """加密异常"""

    def __init__(self, operation: str, cause: Exception = None):
        message = f"加密操作失败: {operation}"

        super().__init__(
            message=message,
            cause=cause,
            details={'operation': operation},
            user_message="数据加密失败，请检查安全设置",
            suggestions=[
                "检查加密密钥",
                "重新初始化安全设置",
                "联系技术支持"
            ]
        )


class AuthenticationError(SecurityError):
    """身份认证异常"""

    def __init__(self, username: str = None):
        message = "身份认证失败"
        if username:
            message += f": {username}"

        super().__init__(
            message=message,
            details={'username': username},
            user_message="身份验证失败，请检查凭据",
            suggestions=[
                "检查用户名和密码",
                "确认账户未被锁定",
                "重置密码",
                "联系管理员"
            ]
        )


# ================================
# 配置异常
# ================================

class ConfigurationError(FitnessTrackerException):
    """配置异常基类"""

    def __init__(self, message: str, config_key: str = None, **kwargs):
        kwargs.setdefault('category', ExceptionCategory.CONFIGURATION)
        kwargs.setdefault('severity', ExceptionSeverity.HIGH)

        if config_key:
            kwargs.setdefault('details', {})['config_key'] = config_key

        super().__init__(message, **kwargs)


class InvalidConfigurationError(ConfigurationError):
    """无效配置异常"""

    def __init__(self, config_key: str, config_value: Any, expected_type: type = None):
        message = f"配置项无效: {config_key} = {config_value}"
        if expected_type:
            message += f", 期望类型: {expected_type.__name__}"

        super().__init__(
            message=message,
            config_key=config_key,
            details={
                'config_value': config_value,
                'expected_type': expected_type.__name__ if expected_type else None
            },
            user_message="配置文件有误，将使用默认设置",
            suggestions=[
                "检查配置文件格式",
                "重置为默认配置",
                "参考配置文档",
                "重新安装应用"
            ]
        )


class MissingConfigurationError(ConfigurationError):
    """缺失配置异常"""

    def __init__(self, config_key: str):
        message = f"缺失必要配置: {config_key}"

        super().__init__(
            message=message,
            config_key=config_key,
            user_message="配置不完整，请检查设置",
            suggestions=[
                "补充缺失的配置项",
                "重新运行初始化设置",
                "恢复默认配置",
                "联系技术支持"
            ]
        )


# ================================
# 异常处理装饰器
# ================================

def exception_handler(
        exceptions: Union[Exception, tuple] = Exception,
        default_return: Any = None,
        log_level: str = "ERROR",
        reraise: bool = False,
        custom_message: str = None
):
    """
    异常处理装饰器

    Args:
        exceptions: 要捕获的异常类型
        default_return: 异常时的默认返回值
        log_level: 日志级别
        reraise: 是否重新抛出异常
        custom_message: 自定义错误消息
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except exceptions as e:
                logger = logging.getLogger(f"exception_handler.{func.__name__}")

                # 构建日志消息
                log_message = custom_message or f"Function {func.__name__} raised {type(e).__name__}: {str(e)}"

                # 记录日志
                getattr(logger, log_level.lower())(
                    log_message,
                    extra={
                        'function': func.__name__,
                        'exception_type': type(e).__name__,
                        'exception_message': str(e),
                        'args': args,
                        'kwargs': kwargs
                    }
                )

                # 如果是自定义异常且设置了重新抛出，则抛出
                if reraise or isinstance(e, FitnessTrackerException):
                    raise

                # 否则返回默认值
                return default_return

        return wrapper

    return decorator


def database_exception_handler(func: Callable) -> Callable:
    """数据库操作异常处理装饰器"""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            # 将普通异常转换为数据库异常
            if not isinstance(e, DatabaseError):
                error_msg = f"数据库操作失败: {func.__name__}"
                raise DatabaseError(error_msg, cause=e)
            raise

    return wrapper


def ai_model_exception_handler(func: Callable) -> Callable:
    """AI模型操作异常处理装饰器"""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            # 将普通异常转换为AI模型异常
            if not isinstance(e, AIModelError):
                error_msg = f"AI模型操作失败: {func.__name__}"
                raise AIModelError(error_msg, cause=e)
            raise

    return wrapper


def validation_exception_handler(func: Callable) -> Callable:
    """数据验证异常处理装饰器"""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            # 将普通异常转换为验证异常
            if not isinstance(e, ValidationError):
                error_msg = f"数据验证失败: {func.__name__}"
                raise ValidationError(error_msg, cause=e)
            raise

    return wrapper


# ================================
# 异常分析和报告工具
# ================================

class ExceptionAnalyzer:
    """异常分析器"""

    def __init__(self):
        self.exceptions_log = []

    def log_exception(self, exception: FitnessTrackerException):
        """记录异常"""
        self.exceptions_log.append({
            'timestamp': exception.timestamp,
            'exception_type': type(exception).__name__,
            'error_code': exception.error_code,
            'severity': exception.severity,
            'category': exception.category,
            'message': exception.message,
            'context': exception.context
        })

    def get_exception_summary(self, days: int = 7) -> Dict[str, Any]:
        """获取异常汇总报告"""
        from datetime import datetime, timedelta

        cutoff_date = datetime.now() - timedelta(days=days)
        recent_exceptions = [
            exc for exc in self.exceptions_log
            if exc['timestamp'] >= cutoff_date
        ]

        # 统计分析
        total_count = len(recent_exceptions)
        severity_counts = {}
        category_counts = {}
        error_code_counts = {}

        for exc in recent_exceptions:
            severity_counts[exc['severity'].value] = severity_counts.get(exc['severity'].value, 0) + 1
            category_counts[exc['category'].value] = category_counts.get(exc['category'].value, 0) + 1
            error_code_counts[exc['error_code'].name] = error_code_counts.get(exc['error_code'].name, 0) + 1

        return {
            'period_days': days,
            'total_exceptions': total_count,
            'severity_distribution': severity_counts,
            'category_distribution': category_counts,
            'top_error_codes': sorted(error_code_counts.items(), key=lambda x: x[1], reverse=True)[:10],
            'critical_exceptions': [
                exc for exc in recent_exceptions
                if exc['severity'] == ExceptionSeverity.CRITICAL
            ]
        }


# 全局异常分析器实例
exception_analyzer = ExceptionAnalyzer()

# ================================
# 导出所有异常类
# ================================

__all__ = [
    # 基础异常
    'FitnessTrackerException',
    'ExceptionSeverity',
    'ExceptionCategory',

    # 验证异常
    'ValidationError',
    'InvalidWeightError',
    'InvalidHeightError',
    'InvalidAgeError',
    'InvalidBodyFatError',
    'InvalidCalorieError',
    'InvalidExerciseDurationError',

    # 数据库异常
    'DatabaseError',
    'DatabaseConnectionError',
    'DatabaseQueryError',
    'DatabaseTransactionError',
    'DatabaseConstraintError',

    # AI模型异常
    'AIModelError',
    'ModelNotFoundError',
    'ModelLoadError',
    'PredictionError',
    'InsufficientDataError',
    'ModelTrainingError',

    # UI异常
    'UIError',
    'WidgetInitializationError',
    'ChartRenderError',
    'ThemeLoadError',

    # 文件异常
    'FileOperationError',
    'FileNotFoundError',
    'FileReadError',
    'FileWriteError',
    'InvalidFileFormatError',
    'FileTooLargeError',

    # 网络异常
    'NetworkError',
    'APIConnectionError',
    'APITimeoutError',

    # 安全异常
    'SecurityError',
    'EncryptionError',
    'AuthenticationError',

    # 配置异常
    'ConfigurationError',
    'InvalidConfigurationError',
    'MissingConfigurationError',

    # 装饰器
    'exception_handler',
    'database_exception_handler',
    'ai_model_exception_handler',
    'validation_exception_handler',

    # 工具
    'ExceptionAnalyzer',
    'exception_analyzer'
]

if __name__ == "__main__":
    # 异常系统测试
    print("=== AI智能减脂监控系统异常处理测试 ===")

    try:
        # 测试验证异常
        raise InvalidWeightError(500.0)
    except FitnessTrackerException as e:
        print(f"捕获异常: {e}")
        print(f"错误代码: {e.error_code.name}")
        print(f"严重程度: {e.severity.value}")
        print(f"用户消息: {e.user_message}")
        print(f"建议: {e.suggestions}")
        print()

    try:
        # 测试数据库异常
        raise DatabaseConnectionError("/invalid/path/database.db")
    except FitnessTrackerException as e:
        print(f"捕获数据库异常: {e}")
        print(f"异常详情: {e.to_dict()}")
        print()

    try:
        # 测试AI模型异常
        raise ModelNotFoundError("weight_predictor.pkl")
    except FitnessTrackerException as e:
        print(f"捕获AI异常: {e}")

    print("异常处理系统测试完成！")