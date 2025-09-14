"""
AI智能减脂监控系统 - 核心配置管理
文件位置: src/fitness_tracker/core/config.py

功能特性:
- 环境变量和配置文件管理
- 苹果设计系统配置
- 数据库配置
- AI模型配置  
- 安全和加密设置
- 用户个性化设置
- 主题和UI配置
- 日志配置
- 开发/生产环境切换
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, field
from enum import Enum
import json
from datetime import datetime

# 第三方库
try:
    from pydantic import BaseSettings, Field, validator
    from pydantic.env_settings import SettingsSourceCallable
    from PyQt6.QtCore import QSettings, QStandardPaths
    from PyQt6.QtGui import QFont
except ImportError as e:
    print(f"Import error: {e}")
    print("Please install required dependencies: pip install pydantic PyQt6")
    sys.exit(1)


class Environment(str, Enum):
    """环境类型枚举"""
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TESTING = "testing"


class ThemeMode(str, Enum):
    """主题模式枚举"""
    LIGHT = "light"
    DARK = "dark"
    AUTO = "auto"  # 跟随系统


class LogLevel(str, Enum):
    """日志级别枚举"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class AppleColors:
    """苹果设计系统颜色配置"""
    # 系统颜色
    system_blue: str = "#007AFF"
    system_green: str = "#34C759"
    system_red: str = "#FF3B30"
    system_orange: str = "#FF9500"
    system_yellow: str = "#FFCC00"
    system_purple: str = "#AF52DE"
    system_pink: str = "#FF2D92"
    system_teal: str = "#5AC8FA"
    system_indigo: str = "#5856D6"

    # 灰色系统
    system_gray: str = "#8E8E93"
    system_gray2: str = "#AEAEB2"
    system_gray3: str = "#C7C7CC"
    system_gray4: str = "#D1D1D6"
    system_gray5: str = "#E5E5EA"
    system_gray6: str = "#F2F2F7"

    # 语义化颜色 - 浅色模式
    label_primary: str = "#000000"
    label_secondary: str = "#3C3C43"
    label_tertiary: str = "#3C3C4399"  # 60% 透明度
    label_quaternary: str = "#3C3C432E"  # 18% 透明度

    # 背景色
    system_background: str = "#FFFFFF"
    secondary_system_background: str = "#F2F2F7"
    tertiary_system_background: str = "#FFFFFF"

    # 分组背景色
    system_grouped_background: str = "#F2F2F7"
    secondary_system_grouped_background: str = "#FFFFFF"
    tertiary_system_grouped_background: str = "#F2F2F7"

    # 分隔符
    separator: str = "#3C3C4349"  # 29% 透明度
    opaque_separator: str = "#C6C6C8"

    # 暗色模式对应颜色
    dark_label_primary: str = "#FFFFFF"
    dark_label_secondary: str = "#EBEBF5"
    dark_label_tertiary: str = "#EBEBF599"
    dark_label_quaternary: str = "#EBEBF52E"

    dark_system_background: str = "#000000"
    dark_secondary_system_background: str = "#1C1C1E"
    dark_tertiary_system_background: str = "#2C2C2E"

    dark_system_grouped_background: str = "#000000"
    dark_secondary_system_grouped_background: str = "#1C1C1E"
    dark_tertiary_system_grouped_background: str = "#2C2C2E"

    dark_separator: str = "#38383A"
    dark_opaque_separator: str = "#38383A"


@dataclass
class AppleFonts:
    """苹果设计系统字体配置"""
    # SF Pro Display weights
    sf_pro_display_regular: str = "SF Pro Display"
    sf_pro_display_medium: str = "SF Pro Display Medium"
    sf_pro_display_semibold: str = "SF Pro Display Semibold"
    sf_pro_display_bold: str = "SF Pro Display Bold"

    # 系统字体备用方案 (Windows/Linux)
    system_font_family: List[str] = field(default_factory=lambda: [
        "SF Pro Display", "Segoe UI", "Roboto", "Arial", "sans-serif"
    ])

    # 等宽字体
    monospace_family: List[str] = field(default_factory=lambda: [
        "SF Mono", "Consolas", "Monaco", "Courier New", "monospace"
    ])

    # 字体大小
    large_title: int = 34
    title_1: int = 28
    title_2: int = 22
    title_3: int = 20
    headline: int = 17
    body: int = 17
    callout: int = 16
    subhead: int = 15
    footnote: int = 13
    caption_1: int = 12
    caption_2: int = 11


@dataclass
class DatabaseConfig:
    """数据库配置"""
    # SQLite配置
    db_name: str = "fitness_tracker.db"
    db_path: Optional[str] = None  # 自动计算

    # 连接池配置
    pool_size: int = 10
    max_overflow: int = 20
    pool_pre_ping: bool = True
    pool_recycle: int = 3600  # 1小时

    # 性能配置
    journal_mode: str = "WAL"  # Write-Ahead Logging
    synchronous: str = "NORMAL"
    cache_size: int = -64000  # 64MB 缓存
    temp_store: str = "memory"
    mmap_size: int = 268435456  # 256MB memory mapping

    # 备份配置
    auto_backup_enabled: bool = True
    backup_interval_hours: int = 24
    max_backup_files: int = 30
    backup_compression: bool = True

    # 安全配置
    encryption_enabled: bool = True
    encryption_key_file: str = "encryption.key"


@dataclass
class AIModelConfig:
    """AI模型配置"""
    # 模型路径
    models_dir: str = "data/models"

    # 体重预测模型
    weight_predictor_model: str = "weight_predictor.pkl"
    weight_predictor_retrain_days: int = 30  # 30天重新训练
    weight_predictor_min_samples: int = 14  # 最少14天数据

    # TDEE计算模型
    tdee_calculator_model: str = "tdee_calculator.pkl"
    tdee_update_frequency: int = 7  # 7天更新一次

    # 身体成分分析
    body_composition_model: str = "body_composition.pkl"

    # 推荐系统
    recommendation_model: str = "recommendation_engine.pkl"

    # 模型参数
    prediction_confidence_threshold: float = 0.85
    ensemble_voting: str = "soft"  # hard, soft
    cross_validation_folds: int = 5

    # 特征工程
    feature_window_days: int = 30  # 特征窗口期
    outlier_detection_enabled: bool = True
    outlier_threshold_std: float = 2.5

    # 性能优化
    prediction_cache_ttl: int = 3600  # 1小时缓存
    batch_prediction_size: int = 1000
    use_gpu_if_available: bool = True


@dataclass
class UIConfig:
    """UI界面配置"""
    # 窗口配置
    default_window_width: int = 1200
    default_window_height: int = 800
    min_window_width: int = 800
    min_window_height: int = 600

    # 苹果设计参数
    corner_radius: int = 12
    card_spacing: int = 16
    section_spacing: int = 24
    content_margins: int = 20

    # 阴影效果
    shadow_blur_radius: int = 16
    shadow_offset_x: int = 0
    shadow_offset_y: int = 4
    shadow_color: str = "#00000015"  # 8% 透明度

    # 动画配置
    animation_duration: int = 250  # 毫秒
    animation_easing: str = "OutCubic"  # Qt easing curve

    # 图表配置
    chart_update_interval: int = 100  # 毫秒
    chart_animation_duration: int = 500
    chart_point_size: int = 6
    chart_line_width: int = 3

    # 自动保存
    auto_save_interval: int = 30  # 秒
    data_input_debounce: int = 500  # 毫秒


@dataclass
class SecurityConfig:
    """安全配置"""
    # 加密配置
    encryption_algorithm: str = "AES-256-GCM"
    key_derivation_algorithm: str = "PBKDF2"
    key_derivation_iterations: int = 100000
    salt_length: int = 32

    # 会话配置
    session_timeout_minutes: int = 480  # 8小时
    max_login_attempts: int = 5
    lockout_duration_minutes: int = 30

    # 数据保护
    sensitive_data_fields: List[str] = field(default_factory=lambda: [
        "weight", "body_fat_percentage", "health_conditions"
    ])

    # 日志安全
    log_sensitive_data: bool = False
    log_ip_addresses: bool = True
    log_user_actions: bool = True


@dataclass
class LoggingConfig:
    """日志配置"""
    # 日志级别
    log_level: LogLevel = LogLevel.INFO
    console_log_level: LogLevel = LogLevel.INFO
    file_log_level: LogLevel = LogLevel.DEBUG

    # 日志文件
    log_dir: str = "data/logs"
    app_log_file: str = "app.log"
    error_log_file: str = "error.log"
    ai_log_file: str = "ai_predictions.log"

    # 日志轮转
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 10
    log_rotation: str = "time"  # time, size

    # 日志格式
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format: str = "%Y-%m-%d %H:%M:%S"

    # 性能日志
    performance_logging: bool = True
    slow_query_threshold: float = 1.0  # 秒


class FitnessTrackerSettings(BaseSettings):
    """主配置类 - 使用Pydantic进行配置管理"""

    # 环境配置
    environment: Environment = Environment.DEVELOPMENT
    debug: bool = Field(default=False, env="FITNESS_DEBUG")
    app_name: str = "AI智能减脂监控系统"
    app_version: str = "1.0.0"

    # 路径配置
    base_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent.parent)
    data_dir: Path = Field(default=None)
    config_dir: Path = Field(default=None)

    # 子配置
    apple_colors: AppleColors = Field(default_factory=AppleColors)
    apple_fonts: AppleFonts = Field(default_factory=AppleFonts)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    ai_models: AIModelConfig = Field(default_factory=AIModelConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    # 用户配置
    theme_mode: ThemeMode = ThemeMode.LIGHT
    language: str = "zh_CN"
    first_run: bool = True

    # 健身相关配置
    weight_unit: str = "kg"  # kg, lb
    height_unit: str = "cm"  # cm, ft
    temperature_unit: str = "celsius"  # celsius, fahrenheit

    # 精度配置
    weight_decimal_places: int = 2
    body_fat_decimal_places: int = 1
    calorie_decimal_places: int = 0

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True

        @classmethod
        def customise_sources(
                cls,
                init_settings: SettingsSourceCallable,
                env_settings: SettingsSourceCallable,
                file_secret_settings: SettingsSourceCallable,
        ) -> tuple[SettingsSourceCallable, ...]:
            return (
                init_settings,
                env_settings,
                file_secret_settings,
            )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._setup_paths()
        self._setup_directories()
        self._validate_configuration()

    def _setup_paths(self):
        """设置应用程序路径"""
        if self.data_dir is None:
            if self.environment == Environment.DEVELOPMENT:
                self.data_dir = self.base_dir / "data"
            else:
                # 生产环境使用系统标准路径
                app_data = QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.AppDataLocation
                )
                self.data_dir = Path(app_data) / "FitnessTracker"

        if self.config_dir is None:
            if self.environment == Environment.DEVELOPMENT:
                self.config_dir = self.base_dir / "config"
            else:
                config_location = QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.ConfigLocation
                )
                self.config_dir = Path(config_location) / "FitnessTracker"

        # 更新数据库路径
        if self.database.db_path is None:
            self.database.db_path = str(self.data_dir / "database" / self.database.db_name)

    def _setup_directories(self):
        """创建必要的目录"""
        directories = [
            self.data_dir,
            self.config_dir,
            self.data_dir / "database",
            self.data_dir / "models",
            self.data_dir / "backups",
            self.data_dir / "logs",
            self.data_dir / "exports",
            self.data_dir / "cache"
        ]

        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    def _validate_configuration(self):
        """验证配置的有效性"""
        # 验证数字范围
        assert 0 <= self.weight_decimal_places <= 3, "体重小数位数必须在0-3之间"
        assert 0 <= self.body_fat_decimal_places <= 2, "体脂率小数位数必须在0-2之间"

        # 验证AI模型配置
        assert self.ai_models.weight_predictor_min_samples >= 7, "体重预测至少需要7天数据"
        assert 0.5 <= self.ai_models.prediction_confidence_threshold <= 1.0, "预测置信度阈值无效"

        # 验证UI配置
        assert self.ui.min_window_width <= self.ui.default_window_width, "窗口尺寸配置无效"
        assert self.ui.min_window_height <= self.ui.default_window_height, "窗口尺寸配置无效"

    @validator("environment")
    def validate_environment(cls, v):
        """验证环境配置"""
        if v not in Environment:
            raise ValueError(f"不支持的环境: {v}")
        return v

    @validator("theme_mode")
    def validate_theme_mode(cls, v):
        """验证主题模式"""
        if v not in ThemeMode:
            raise ValueError(f"不支持的主题模式: {v}")
        return v

    def get_database_url(self) -> str:
        """获取数据库连接URL"""
        return f"sqlite:///{self.database.db_path}"

    def get_models_path(self) -> Path:
        """获取模型存储路径"""
        return self.data_dir / self.ai_models.models_dir.split('/')[-1]

    def get_backup_path(self) -> Path:
        """获取备份存储路径"""
        return self.data_dir / "backups"

    def get_logs_path(self) -> Path:
        """获取日志存储路径"""
        return self.data_dir / "logs"

    def is_dark_mode(self) -> bool:
        """判断是否为深色模式"""
        if self.theme_mode == ThemeMode.DARK:
            return True
        elif self.theme_mode == ThemeMode.AUTO:
            # TODO: 检测系统主题
            return False
        return False

    def get_system_font(self) -> QFont:
        """获取系统字体"""
        font = QFont()
        font.setFamilies(self.apple_fonts.system_font_family)
        font.setPointSize(self.apple_fonts.body)
        return font

    def format_weight(self, weight: float) -> str:
        """格式化体重显示"""
        return f"{weight:.{self.weight_decimal_places}f}"

    def format_body_fat(self, body_fat: float) -> str:
        """格式化体脂率显示"""
        return f"{body_fat:.{self.body_fat_decimal_places}f}%"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return self.dict()

    def save_to_file(self, file_path: Optional[str] = None):
        """保存配置到文件"""
        if file_path is None:
            file_path = self.config_dir / "settings.json"

        config_dict = self.to_dict()
        # 转换Path对象为字符串
        for key, value in config_dict.items():
            if isinstance(value, Path):
                config_dict[key] = str(value)

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(config_dict, f, indent=2, ensure_ascii=False, default=str)

    @classmethod
    def load_from_file(cls, file_path: str) -> 'FitnessTrackerSettings':
        """从文件加载配置"""
        with open(file_path, 'r', encoding='utf-8') as f:
            config_dict = json.load(f)

        return cls(**config_dict)


# 全局配置实例
settings = FitnessTrackerSettings()


def get_settings() -> FitnessTrackerSettings:
    """获取全局配置实例"""
    return settings


def reload_settings():
    """重新加载配置"""
    global settings
    settings = FitnessTrackerSettings()
    return settings


# 配置更新回调
_config_change_callbacks = []


def register_config_change_callback(callback):
    """注册配置变更回调"""
    _config_change_callbacks.append(callback)


def notify_config_changed():
    """通知配置已更改"""
    for callback in _config_change_callbacks:
        try:
            callback()
        except Exception as e:
            print(f"配置更改回调执行失败: {e}")


if __name__ == "__main__":
    # 配置测试
    print(f"应用名称: {settings.app_name}")
    print(f"版本: {settings.app_version}")
    print(f"环境: {settings.environment}")
    print(f"数据目录: {settings.data_dir}")
    print(f"数据库路径: {settings.database.db_path}")
    print(f"主题模式: {settings.theme_mode}")
    print(f"体重格式化示例: {settings.format_weight(75.67)}")
    print(f"是否深色模式: {settings.is_dark_mode()}")

    # 保存配置示例
    settings.save_to_file()
    print("配置已保存到文件")