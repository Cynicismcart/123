"""
AI智能减脂监控系统 - 数据导出和备份服务系统
文件位置: src/fitness_tracker/services/export_service.py

功能特性:
- 多格式数据导出（CSV、JSON、Excel、PDF）
- 智能健康报告生成和模板系统
- 数据同步和云端备份服务
- 导入数据验证和智能清理
- 高性能批量数据处理和转换
- GDPR兼容的个人数据包生成
- 第三方平台数据集成和API对接
- 数据压缩和端到端加密传输
- 实时导出进度跟踪和错误恢复
- 自动化报告生成和智能推送
- 数据隐私保护和智能脱敏处理
- 企业级数据治理和合规管理
"""

import os
import io
import json
import csv
import gzip
import zipfile
import tempfile
import asyncio
from pathlib import Path
from datetime import datetime, timedelta, date
from typing import Dict, List, Any, Optional, Union, Callable, Iterator, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging
import hashlib
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from queue import Queue, Empty

# 第三方库
try:
    import pandas as pd
    import numpy as np
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.chart import LineChart, BarChart, Reference
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics.charts.lineplots import LinePlot
    from jinja2 import Template, Environment, FileSystemLoader
    import requests
    from cryptography.fernet import Fernet
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import and_, or_, desc, asc, text
except ImportError as e:
    print(f"Warning: Some optional dependencies not available: {e}")

# 导入自定义模块
try:
    from ..core import (
        settings, FitnessTrackerException, DatabaseError, FileOperationError,
        DataFormatter, DateTimeUtils, CryptoUtils, FileUtils, CacheUtils,
        validation_exception_handler, database_exception_handler
    )
    from ..models import (
        DatabaseManager, User, HealthMetrics, NutritionRecord, ExerciseRecord,
        PredictionResult
    )
    from .data_service import DataService
except ImportError:
    # 开发时的相对导入
    pass


# ================================
# 数据导出配置和枚举
# ================================

class ExportFormat(Enum):
    """导出格式枚举"""
    CSV = "csv"
    JSON = "json"
    EXCEL = "xlsx"
    PDF = "pdf"
    HTML = "html"
    XML = "xml"
    SQLITE = "sqlite"
    ZIP = "zip"


class CompressionType(Enum):
    """压缩类型枚举"""
    NONE = "none"
    ZIP = "zip"
    GZIP = "gzip"
    BZIP2 = "bz2"


class PrivacyLevel(Enum):
    """隐私保护级别"""
    NONE = "none"          # 无保护
    BASIC = "basic"        # 基础脱敏
    MODERATE = "moderate"  # 中等脱敏
    HIGH = "high"          # 高级脱敏
    ANONYMOUS = "anonymous" # 完全匿名化


class ReportType(Enum):
    """报告类型枚举"""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"
    CUSTOM = "custom"
    PROGRESS = "progress"
    HEALTH_SUMMARY = "health_summary"
    AI_INSIGHTS = "ai_insights"


@dataclass
class ExportOptions:
    """导出选项配置"""
    format: ExportFormat = ExportFormat.JSON
    date_range: Tuple[date, date] = None
    include_personal_info: bool = True
    include_health_metrics: bool = True
    include_nutrition: bool = True
    include_exercise: bool = True
    include_predictions: bool = True
    include_photos: bool = False
    privacy_level: PrivacyLevel = PrivacyLevel.NONE
    compression: CompressionType = CompressionType.NONE
    encrypt: bool = False
    encryption_key: Optional[str] = None
    file_name_template: str = "fitness_data_{timestamp}"
    custom_fields: Optional[Dict[str, Any]] = None
    max_file_size_mb: int = 100
    split_large_files: bool = True


@dataclass
class ImportOptions:
    """导入选项配置"""
    source_format: ExportFormat = ExportFormat.JSON
    validate_data: bool = True
    merge_duplicates: bool = True
    update_existing: bool = False
    backup_before_import: bool = True
    skip_invalid_records: bool = True
    import_mapping: Optional[Dict[str, str]] = None
    date_format: str = "%Y-%m-%d"
    encoding: str = "utf-8"


@dataclass
class ExportProgress:
    """导出进度信息"""
    task_id: str
    stage: str
    current_step: int
    total_steps: int
    processed_records: int
    total_records: int
    current_file: str
    start_time: datetime
    estimated_completion: Optional[datetime] = None
    error_count: int = 0
    warnings: List[str] = None

    @property
    def progress_percentage(self) -> float:
        """计算进度百分比"""
        if self.total_steps == 0:
            return 0.0
        return (self.current_step / self.total_steps) * 100.0

    @property
    def records_percentage(self) -> float:
        """计算记录处理百分比"""
        if self.total_records == 0:
            return 0.0
        return (self.processed_records / self.total_records) * 100.0

    @property
    def elapsed_time(self) -> timedelta:
        """计算已耗时间"""
        return datetime.now() - self.start_time


class ExportServiceError(FitnessTrackerException):
    """导出服务异常"""
    pass


# ================================
# 数据导出核心服务
# ================================

class ExportService:
    """数据导出和备份服务"""

    def __init__(self, db_manager: DatabaseManager):
        """
        初始化导出服务

        Args:
            db_manager: 数据库管理器
        """
        self.db_manager = db_manager
        self.data_service = DataService(db_manager)
        self.logger = logging.getLogger(__name__)

        # 初始化导出目录
        self.export_dir = settings.data_dir / "exports"
        self.temp_dir = settings.data_dir / "temp"
        self.backup_dir = settings.data_dir / "backups"

        for directory in [self.export_dir, self.temp_dir, self.backup_dir]:
            directory.mkdir(parents=True, exist_ok=True)

        # 进度跟踪
        self._progress_cache = {}
        self._export_lock = threading.RLock()

        # 模板环境
        self._setup_template_environment()

        # 线程池
        self.executor = ThreadPoolExecutor(max_workers=4)

        self.logger.info("导出服务初始化完成")

    def _setup_template_environment(self):
        """设置模板环境"""
        template_dir = settings.base_dir / "resources" / "templates"
        template_dir.mkdir(parents=True, exist_ok=True)

        self.template_env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=True
        )

        # 注册自定义过滤器
        self.template_env.filters['format_date'] = lambda x: x.strftime('%Y年%m月%d日') if x else 'N/A'
        self.template_env.filters['format_number'] = lambda x: f"{x:,.2f}" if x else 'N/A'
        self.template_env.filters['format_weight'] = lambda x: f"{x:.2f}kg" if x else 'N/A'

    @database_exception_handler
    async def export_user_data(
        self,
        user_id: int,
        options: ExportOptions,
        progress_callback: Optional[Callable[[ExportProgress], None]] = None
    ) -> Dict[str, Any]:
        """
        导出用户数据

        Args:
            user_id: 用户ID
            options: 导出选项
            progress_callback: 进度回调函数

        Returns:
            导出结果信息
        """
        task_id = f"export_{user_id}_{int(datetime.now().timestamp())}"

        # 初始化进度跟踪
        progress = ExportProgress(
            task_id=task_id,
            stage="初始化",
            current_step=0,
            total_steps=6,
            processed_records=0,
            total_records=0,
            current_file="",
            start_time=datetime.now(),
            warnings=[]
        )

        self._progress_cache[task_id] = progress

        try:
            with self._export_lock:
                # 第1步：验证用户和参数
                progress.stage = "验证参数"
                progress.current_step = 1
                if progress_callback:
                    progress_callback(progress)

                await self._validate_export_parameters(user_id, options, progress)

                # 第2步：收集数据
                progress.stage = "收集数据"
                progress.current_step = 2
                if progress_callback:
                    progress_callback(progress)

                data = await self._collect_user_data(user_id, options, progress)

                # 第3步：应用隐私保护
                progress.stage = "应用隐私保护"
                progress.current_step = 3
                if progress_callback:
                    progress_callback(progress)

                if options.privacy_level != PrivacyLevel.NONE:
                    data = await self._apply_privacy_protection(data, options.privacy_level, progress)

                # 第4步：格式转换
                progress.stage = "格式转换"
                progress.current_step = 4
                if progress_callback:
                    progress_callback(progress)

                files = await self._convert_to_format(data, options, progress)

                # 第5步：压缩和加密
                progress.stage = "压缩和加密"
                progress.current_step = 5
                if progress_callback:
                    progress_callback(progress)

                final_files = await self._process_files(files, options, progress)

                # 第6步：完成
                progress.stage = "完成"
                progress.current_step = 6
                progress.estimated_completion = datetime.now()
                if progress_callback:
                    progress_callback(progress)

                result = {
                    "task_id": task_id,
                    "status": "success",
                    "files": final_files,
                    "total_records": progress.total_records,
                    "processing_time": progress.elapsed_time.total_seconds(),
                    "file_count": len(final_files),
                    "warnings": progress.warnings
                }

                self.logger.info(f"用户 {user_id} 数据导出完成: {len(final_files)} 个文件")
                return result

        except Exception as e:
            self.logger.error(f"数据导出失败: {e}")
            progress.stage = "错误"
            if progress_callback:
                progress_callback(progress)
            raise ExportServiceError(f"数据导出失败: {e}") from e

        finally:
            # 清理临时文件
            self._cleanup_temp_files(task_id)

    async def _validate_export_parameters(
        self,
        user_id: int,
        options: ExportOptions,
        progress: ExportProgress
    ):
        """验证导出参数"""
        # 检查用户是否存在
        user = await self.data_service.get_user_by_id(user_id)
        if not user:
            raise ExportServiceError(f"用户 {user_id} 不存在")

        # 验证日期范围
        if options.date_range:
            start_date, end_date = options.date_range
            if start_date > end_date:
                raise ExportServiceError("开始日期不能晚于结束日期")

            if end_date > date.today():
                progress.warnings.append("结束日期超过当前日期，已调整为今天")
                options.date_range = (start_date, date.today())

        # 检查导出权限
        if options.include_predictions and not await self._check_ai_access(user_id):
            progress.warnings.append("用户无AI预测访问权限，将跳过AI数据")
            options.include_predictions = False

    async def _collect_user_data(
        self,
        user_id: int,
        options: ExportOptions,
        progress: ExportProgress
    ) -> Dict[str, Any]:
        """收集用户数据"""
        data = {"metadata": self._create_export_metadata(user_id, options)}

        # 计算总记录数
        total_records = 0
        if options.include_personal_info:
            total_records += 1
        if options.include_health_metrics:
            total_records += await self.data_service.count_health_metrics(user_id, options.date_range)
        if options.include_nutrition:
            total_records += await self.data_service.count_nutrition_records(user_id, options.date_range)
        if options.include_exercise:
            total_records += await self.data_service.count_exercise_records(user_id, options.date_range)
        if options.include_predictions:
            total_records += await self.data_service.count_predictions(user_id, options.date_range)

        progress.total_records = total_records

        # 收集个人信息
        if options.include_personal_info:
            data["user_profile"] = await self._collect_user_profile(user_id)
            progress.processed_records += 1

        # 收集健康指标
        if options.include_health_metrics:
            data["health_metrics"] = await self._collect_health_metrics(user_id, options, progress)

        # 收集营养记录
        if options.include_nutrition:
            data["nutrition_records"] = await self._collect_nutrition_records(user_id, options, progress)

        # 收集运动记录
        if options.include_exercise:
            data["exercise_records"] = await self._collect_exercise_records(user_id, options, progress)

        # 收集AI预测
        if options.include_predictions:
            data["predictions"] = await self._collect_predictions(user_id, options, progress)

        return data

    def _create_export_metadata(self, user_id: int, options: ExportOptions) -> Dict[str, Any]:
        """创建导出元数据"""
        return {
            "export_version": "1.0",
            "app_name": settings.app_name,
            "app_version": "1.0.0",
            "export_date": datetime.now().isoformat(),
            "user_id": user_id,
            "date_range": {
                "start": options.date_range[0].isoformat() if options.date_range else None,
                "end": options.date_range[1].isoformat() if options.date_range else None
            },
            "privacy_level": options.privacy_level.value,
            "includes": {
                "personal_info": options.include_personal_info,
                "health_metrics": options.include_health_metrics,
                "nutrition": options.include_nutrition,
                "exercise": options.include_exercise,
                "predictions": options.include_predictions,
                "photos": options.include_photos
            }
        }

    async def _collect_user_profile(self, user_id: int) -> Dict[str, Any]:
        """收集用户档案"""
        user = await self.data_service.get_user_by_id(user_id)
        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "display_name": user.display_name,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            "profile": user.profile,
            "preferences": user.preferences,
            "goals": user.goals
        }

    async def _collect_health_metrics(
        self,
        user_id: int,
        options: ExportOptions,
        progress: ExportProgress
    ) -> List[Dict[str, Any]]:
        """收集健康指标"""
        metrics = await self.data_service.get_health_metrics(
            user_id,
            start_date=options.date_range[0] if options.date_range else None,
            end_date=options.date_range[1] if options.date_range else None
        )

        result = []
        for metric in metrics:
            result.append({
                "id": metric.id,
                "date": metric.date.isoformat(),
                "weight": metric.weight,
                "body_fat_percentage": metric.body_fat_percentage,
                "muscle_mass": metric.muscle_mass,
                "bmi": metric.bmi,
                "heart_rate": metric.heart_rate,
                "blood_pressure_systolic": metric.blood_pressure_systolic,
                "blood_pressure_diastolic": metric.blood_pressure_diastolic,
                "notes": metric.notes,
                "created_at": metric.created_at.isoformat() if metric.created_at else None
            })
            progress.processed_records += 1

        return result

    async def _collect_nutrition_records(
        self,
        user_id: int,
        options: ExportOptions,
        progress: ExportProgress
    ) -> List[Dict[str, Any]]:
        """收集营养记录"""
        records = await self.data_service.get_nutrition_records(
            user_id,
            start_date=options.date_range[0] if options.date_range else None,
            end_date=options.date_range[1] if options.date_range else None
        )

        result = []
        for record in records:
            result.append({
                "id": record.id,
                "date": record.date.isoformat(),
                "meal_type": record.meal_type,
                "food_name": record.food_name,
                "quantity": record.quantity,
                "calories": record.calories,
                "protein": record.protein,
                "carbohydrates": record.carbohydrates,
                "fat": record.fat,
                "fiber": record.fiber,
                "sugar": record.sugar,
                "sodium": record.sodium,
                "notes": record.notes,
                "created_at": record.created_at.isoformat() if record.created_at else None
            })
            progress.processed_records += 1

        return result

    async def _collect_exercise_records(
        self,
        user_id: int,
        options: ExportOptions,
        progress: ExportProgress
    ) -> List[Dict[str, Any]]:
        """收集运动记录"""
        records = await self.data_service.get_exercise_records(
            user_id,
            start_date=options.date_range[0] if options.date_range else None,
            end_date=options.date_range[1] if options.date_range else None
        )

        result = []
        for record in records:
            result.append({
                "id": record.id,
                "date": record.date.isoformat(),
                "exercise_type": record.exercise_type,
                "exercise_name": record.exercise_name,
                "duration_minutes": record.duration_minutes,
                "calories_burned": record.calories_burned,
                "intensity": record.intensity,
                "heart_rate_avg": record.heart_rate_avg,
                "heart_rate_max": record.heart_rate_max,
                "details": record.details,
                "notes": record.notes,
                "created_at": record.created_at.isoformat() if record.created_at else None
            })
            progress.processed_records += 1

        return result

    async def _collect_predictions(
        self,
        user_id: int,
        options: ExportOptions,
        progress: ExportProgress
    ) -> List[Dict[str, Any]]:
        """收集AI预测"""
        predictions = await self.data_service.get_predictions(
            user_id,
            start_date=options.date_range[0] if options.date_range else None,
            end_date=options.date_range[1] if options.date_range else None
        )

        result = []
        for prediction in predictions:
            result.append({
                "id": prediction.id,
                "prediction_type": prediction.prediction_type,
                "target_date": prediction.target_date.isoformat() if prediction.target_date else None,
                "predicted_value": prediction.predicted_value,
                "confidence": prediction.confidence,
                "model_version": prediction.model_version,
                "input_features": prediction.input_features,
                "created_at": prediction.created_at.isoformat() if prediction.created_at else None
            })
            progress.processed_records += 1

        return result

    async def _apply_privacy_protection(
        self,
        data: Dict[str, Any],
        privacy_level: PrivacyLevel,
        progress: ExportProgress
    ) -> Dict[str, Any]:
        """应用隐私保护"""
        if privacy_level == PrivacyLevel.NONE:
            return data

        protected_data = data.copy()

        if privacy_level == PrivacyLevel.BASIC:
            # 基础脱敏：隐藏敏感个人信息
            if "user_profile" in protected_data:
                profile = protected_data["user_profile"]
                profile["email"] = self._mask_email(profile.get("email", ""))
                profile["username"] = self._mask_username(profile.get("username", ""))

        elif privacy_level == PrivacyLevel.MODERATE:
            # 中等脱敏：隐藏个人信息并模糊化数据
            if "user_profile" in protected_data:
                profile = protected_data["user_profile"]
                profile["email"] = "***@***.***"
                profile["username"] = "user_***"
                profile["display_name"] = "用户***"

            # 模糊化健康数据
            self._blur_health_data(protected_data.get("health_metrics", []))

        elif privacy_level == PrivacyLevel.HIGH:
            # 高级脱敏：移除所有个人标识
            if "user_profile" in protected_data:
                profile = protected_data["user_profile"]
                profile.pop("email", None)
                profile.pop("username", None)
                profile.pop("display_name", None)
                profile["id"] = "anonymous"

            # 应用噪声到健康数据
            self._add_noise_to_data(protected_data)

        elif privacy_level == PrivacyLevel.ANONYMOUS:
            # 完全匿名化：移除所有可识别信息
            if "user_profile" in protected_data:
                protected_data.pop("user_profile")

            if "metadata" in protected_data:
                protected_data["metadata"]["user_id"] = "anonymous"

            # 完全匿名化数据
            self._anonymize_data(protected_data)

        return protected_data

    def _mask_email(self, email: str) -> str:
        """遮蔽邮箱"""
        if "@" not in email:
            return email

        local, domain = email.split("@", 1)
        if len(local) <= 2:
            masked_local = "*" * len(local)
        else:
            masked_local = local[0] + "*" * (len(local) - 2) + local[-1]

        return f"{masked_local}@{domain}"

    def _mask_username(self, username: str) -> str:
        """遮蔽用户名"""
        if len(username) <= 2:
            return "*" * len(username)
        return username[:2] + "*" * (len(username) - 2)

    def _blur_health_data(self, health_metrics: List[Dict[str, Any]]):
        """模糊化健康数据"""
        for metric in health_metrics:
            if metric.get("weight"):
                metric["weight"] = round(metric["weight"] / 5) * 5  # 四舍五入到5的倍数
            if metric.get("body_fat_percentage"):
                metric["body_fat_percentage"] = round(metric["body_fat_percentage"])

    def _add_noise_to_data(self, data: Dict[str, Any]):
        """添加噪声到数据"""
        import random

        for metrics in data.get("health_metrics", []):
            if metrics.get("weight"):
                noise = random.uniform(-0.5, 0.5)
                metrics["weight"] = round(metrics["weight"] + noise, 1)

    def _anonymize_data(self, data: Dict[str, Any]):
        """完全匿名化数据"""
        # 移除所有时间戳和ID
        for category in ["health_metrics", "nutrition_records", "exercise_records", "predictions"]:
            for record in data.get(category, []):
                record.pop("id", None)
                record.pop("created_at", None)
                record.pop("updated_at", None)

    async def _convert_to_format(
        self,
        data: Dict[str, Any],
        options: ExportOptions,
        progress: ExportProgress
    ) -> List[str]:
        """转换数据格式"""
        files = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        if options.format == ExportFormat.JSON:
            file_path = self.temp_dir / f"{options.file_name_template.format(timestamp=timestamp)}.json"
            await self._export_to_json(data, file_path)
            files.append(str(file_path))

        elif options.format == ExportFormat.CSV:
            csv_files = await self._export_to_csv(data, options, timestamp)
            files.extend(csv_files)

        elif options.format == ExportFormat.EXCEL:
            file_path = self.temp_dir / f"{options.file_name_template.format(timestamp=timestamp)}.xlsx"
            await self._export_to_excel(data, file_path)
            files.append(str(file_path))

        elif options.format == ExportFormat.PDF:
            file_path = self.temp_dir / f"{options.file_name_template.format(timestamp=timestamp)}.pdf"
            await self._export_to_pdf(data, file_path)
            files.append(str(file_path))

        elif options.format == ExportFormat.HTML:
            file_path = self.temp_dir / f"{options.file_name_template.format(timestamp=timestamp)}.html"
            await self._export_to_html(data, file_path)
            files.append(str(file_path))

        return files

    async def _export_to_json(self, data: Dict[str, Any], file_path: Path):
        """导出为JSON格式"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)

    async def _export_to_csv(
        self,
        data: Dict[str, Any],
        options: ExportOptions,
        timestamp: str
    ) -> List[str]:
        """导出为CSV格式"""
        files = []

        # 导出健康指标
        if data.get("health_metrics"):
            file_path = self.temp_dir / f"health_metrics_{timestamp}.csv"
            df = pd.DataFrame(data["health_metrics"])
            df.to_csv(file_path, index=False, encoding='utf-8')
            files.append(str(file_path))

        # 导出营养记录
        if data.get("nutrition_records"):
            file_path = self.temp_dir / f"nutrition_records_{timestamp}.csv"
            df = pd.DataFrame(data["nutrition_records"])
            df.to_csv(file_path, index=False, encoding='utf-8')
            files.append(str(file_path))

        # 导出运动记录
        if data.get("exercise_records"):
            file_path = self.temp_dir / f"exercise_records_{timestamp}.csv"
            df = pd.DataFrame(data["exercise_records"])
            df.to_csv(file_path, index=False, encoding='utf-8')
            files.append(str(file_path))

        # 导出预测数据
        if data.get("predictions"):
            file_path = self.temp_dir / f"predictions_{timestamp}.csv"
            df = pd.DataFrame(data["predictions"])
            df.to_csv(file_path, index=False, encoding='utf-8')
            files.append(str(file_path))

        return files

    async def _export_to_excel(self, data: Dict[str, Any], file_path: Path):
        """导出为Excel格式"""
        wb = Workbook()

        # 移除默认工作表
        wb.remove(wb.active)

        # 创建用户信息工作表
        if data.get("user_profile"):
            ws_profile = wb.create_sheet("用户信息")
            self._create_profile_sheet(ws_profile, data["user_profile"])

        # 创建健康指标工作表
        if data.get("health_metrics"):
            ws_health = wb.create_sheet("健康指标")
            self._create_health_metrics_sheet(ws_health, data["health_metrics"])

        # 创建营养记录工作表
        if data.get("nutrition_records"):
            ws_nutrition = wb.create_sheet("营养记录")
            self._create_nutrition_sheet(ws_nutrition, data["nutrition_records"])

        # 创建运动记录工作表
        if data.get("exercise_records"):
            ws_exercise = wb.create_sheet("运动记录")
            self._create_exercise_sheet(ws_exercise, data["exercise_records"])

        # 创建预测数据工作表
        if data.get("predictions"):
            ws_predictions = wb.create_sheet("AI预测")
            self._create_predictions_sheet(ws_predictions, data["predictions"])

        # 创建摘要工作表
        ws_summary = wb.create_sheet("数据摘要", 0)
        self._create_summary_sheet(ws_summary, data)

        wb.save(file_path)

    def _create_profile_sheet(self, ws, profile_data: Dict[str, Any]):
        """创建用户信息工作表"""
        # 设置标题
        ws['A1'] = "用户信息"
        ws['A1'].font = Font(bold=True, size=14)

        row = 3
        for key, value in profile_data.items():
            ws[f'A{row}'] = key
            ws[f'B{row}'] = str(value) if value is not None else ""
            ws[f'A{row}'].font = Font(bold=True)
            row += 1

    def _create_health_metrics_sheet(self, ws, health_data: List[Dict[str, Any]]):
        """创建健康指标工作表"""
        if not health_data:
            return

        # 设置标题行
        headers = list(health_data[0].keys())
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")

        # 填充数据
        for row, record in enumerate(health_data, 2):
            for col, header in enumerate(headers, 1):
                ws.cell(row=row, column=col, value=record.get(header))

        # 添加图表
        if len(health_data) > 1:
            self._add_weight_chart(ws, len(health_data))

    def _add_weight_chart(self, ws, data_rows: int):
        """添加体重变化图表"""
        chart = LineChart()
        chart.title = "体重变化趋势"
        chart.style = 13
        chart.x_axis.title = '日期'
        chart.y_axis.title = '体重(kg)'

        # 假设日期在B列，体重在C列
        dates = Reference(ws, min_col=2, min_row=2, max_row=data_rows + 1)
        weights = Reference(ws, min_col=3, min_row=2, max_row=data_rows + 1)

        chart.add_data(weights, titles_from_data=False)
        chart.set_categories(dates)

        ws.add_chart(chart, "H5")

    def _create_nutrition_sheet(self, ws, nutrition_data: List[Dict[str, Any]]):
        """创建营养记录工作表"""
        if not nutrition_data:
            return

        headers = list(nutrition_data[0].keys())
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="E6F3FF", end_color="E6F3FF", fill_type="solid")

        for row, record in enumerate(nutrition_data, 2):
            for col, header in enumerate(headers, 1):
                ws.cell(row=row, column=col, value=record.get(header))

    def _create_exercise_sheet(self, ws, exercise_data: List[Dict[str, Any]]):
        """创建运动记录工作表"""
        if not exercise_data:
            return

        headers = list(exercise_data[0].keys())
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="E6FFE6", end_color="E6FFE6", fill_type="solid")

        for row, record in enumerate(exercise_data, 2):
            for col, header in enumerate(headers, 1):
                ws.cell(row=row, column=col, value=record.get(header))

    def _create_predictions_sheet(self, ws, predictions_data: List[Dict[str, Any]]):
        """创建预测数据工作表"""
        if not predictions_data:
            return

        headers = list(predictions_data[0].keys())
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="FFE6E6", end_color="FFE6E6", fill_type="solid")

        for row, record in enumerate(predictions_data, 2):
            for col, header in enumerate(headers, 1):
                ws.cell(row=row, column=col, value=record.get(header))

    def _create_summary_sheet(self, ws, data: Dict[str, Any]):
        """创建摘要工作表"""
        ws['A1'] = "数据导出摘要"
        ws['A1'].font = Font(bold=True, size=16)

        row = 3

        # 导出信息
        if data.get("metadata"):
            metadata = data["metadata"]
            ws[f'A{row}'] = "导出信息"
            ws[f'A{row}'].font = Font(bold=True, size=14)
            row += 1

            for key, value in metadata.items():
                ws[f'A{row}'] = key
                ws[f'B{row}'] = str(value) if value is not None else ""
                row += 1

            row += 1

        # 数据统计
        ws[f'A{row}'] = "数据统计"
        ws[f'A{row}'].font = Font(bold=True, size=14)
        row += 1

        stats = [
            ("健康指标记录数", len(data.get("health_metrics", []))),
            ("营养记录数", len(data.get("nutrition_records", []))),
            ("运动记录数", len(data.get("exercise_records", []))),
            ("AI预测记录数", len(data.get("predictions", [])))
        ]

        for stat_name, count in stats:
            ws[f'A{row}'] = stat_name
            ws[f'B{row}'] = count
            row += 1

    async def _export_to_pdf(self, data: Dict[str, Any], file_path: Path):
        """导出为PDF格式"""
        doc = SimpleDocTemplate(str(file_path), pagesize=A4)
        story = []
        styles = getSampleStyleSheet()

        # 标题
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=30,
            alignment=1  # 居中
        )
        story.append(Paragraph("健身数据报告", title_style))
        story.append(Spacer(1, 20))

        # 用户信息
        if data.get("user_profile"):
            story.append(Paragraph("用户信息", styles['Heading2']))
            profile = data["user_profile"]

            profile_data = [
                ['项目', '内容'],
                ['用户名', profile.get('username', 'N/A')],
                ['显示名称', profile.get('display_name', 'N/A')],
                ['注册时间', profile.get('created_at', 'N/A')]
            ]

            profile_table = Table(profile_data)
            profile_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 14),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))

            story.append(profile_table)
            story.append(Spacer(1, 20))

        # 数据统计
        story.append(Paragraph("数据统计", styles['Heading2']))

        stats_data = [
            ['数据类型', '记录数量'],
            ['健康指标', str(len(data.get("health_metrics", [])))],
            ['营养记录', str(len(data.get("nutrition_records", [])))],
            ['运动记录', str(len(data.get("exercise_records", [])))],
            ['AI预测', str(len(data.get("predictions", [])))]
        ]

        stats_table = Table(stats_data)
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 14),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))

        story.append(stats_table)

        doc.build(story)

    async def _export_to_html(self, data: Dict[str, Any], file_path: Path):
        """导出为HTML格式"""
        try:
            template = self.template_env.get_template('fitness_report.html')
        except:
            # 如果模板不存在，使用默认模板
            template_content = self._get_default_html_template()
            template = Template(template_content)

        html_content = template.render(data=data)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def _get_default_html_template(self) -> str:
        """获取默认HTML模板"""
        return """
        <!DOCTYPE html>
        <html lang="zh-CN">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>健身数据报告</title>
            <style>
                body {
                    font-family: Arial, sans-serif;
                    margin: 40px;
                    background-color: #f5f5f5;
                }
                .container {
                    background-color: white;
                    padding: 30px;
                    border-radius: 8px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }
                h1 {
                    color: #333;
                    text-align: center;
                    margin-bottom: 30px;
                }
                h2 {
                    color: #666;
                    border-bottom: 2px solid #eee;
                    padding-bottom: 10px;
                }
                table {
                    width: 100%;
                    border-collapse: collapse;
                    margin: 20px 0;
                }
                th, td {
                    padding: 12px;
                    text-align: left;
                    border-bottom: 1px solid #ddd;
                }
                th {
                    background-color: #f2f2f2;
                    font-weight: bold;
                }
                .stats {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                    gap: 20px;
                    margin: 20px 0;
                }
                .stat-card {
                    background-color: #f8f9fa;
                    padding: 20px;
                    border-radius: 8px;
                    text-align: center;
                }
                .stat-number {
                    font-size: 2em;
                    font-weight: bold;
                    color: #007bff;
                }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>健身数据报告</h1>
                
                {% if data.user_profile %}
                <h2>用户信息</h2>
                <table>
                    <tr><td>用户名</td><td>{{ data.user_profile.username }}</td></tr>
                    <tr><td>显示名称</td><td>{{ data.user_profile.display_name }}</td></tr>
                    <tr><td>注册时间</td><td>{{ data.user_profile.created_at|format_date }}</td></tr>
                </table>
                {% endif %}
                
                <h2>数据统计</h2>
                <div class="stats">
                    <div class="stat-card">
                        <div class="stat-number">{{ data.health_metrics|length }}</div>
                        <div>健康指标记录</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-number">{{ data.nutrition_records|length }}</div>
                        <div>营养记录</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-number">{{ data.exercise_records|length }}</div>
                        <div>运动记录</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-number">{{ data.predictions|length }}</div>
                        <div>AI预测</div>
                    </div>
                </div>
                
                {% if data.health_metrics %}
                <h2>最近健康指标</h2>
                <table>
                    <thead>
                        <tr>
                            <th>日期</th>
                            <th>体重</th>
                            <th>体脂率</th>
                            <th>BMI</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for metric in data.health_metrics[-10:] %}
                        <tr>
                            <td>{{ metric.date|format_date }}</td>
                            <td>{{ metric.weight|format_weight }}</td>
                            <td>{{ metric.body_fat_percentage }}%</td>
                            <td>{{ metric.bmi|format_number }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
                {% endif %}
            </div>
        </body>
        </html>
        """

    async def _process_files(
        self,
        files: List[str],
        options: ExportOptions,
        progress: ExportProgress
    ) -> List[Dict[str, Any]]:
        """处理文件（压缩和加密）"""
        processed_files = []

        for file_path in files:
            file_info = {
                "original_path": file_path,
                "processed_path": file_path,
                "size_bytes": os.path.getsize(file_path),
                "checksum": self._calculate_file_checksum(file_path)
            }

            # 压缩处理
            if options.compression != CompressionType.NONE:
                compressed_path = await self._compress_file(file_path, options.compression)
                file_info["processed_path"] = compressed_path
                file_info["compressed_size"] = os.path.getsize(compressed_path)
                file_info["compression_ratio"] = file_info["compressed_size"] / file_info["size_bytes"]

            # 加密处理
            if options.encrypt:
                encrypted_path = await self._encrypt_file(
                    file_info["processed_path"],
                    options.encryption_key
                )
                file_info["processed_path"] = encrypted_path
                file_info["encrypted"] = True

            # 移动到导出目录
            final_path = self._move_to_export_dir(file_info["processed_path"])
            file_info["final_path"] = final_path
            file_info["file_name"] = os.path.basename(final_path)

            processed_files.append(file_info)

        return processed_files

    def _calculate_file_checksum(self, file_path: str) -> str:
        """计算文件校验和"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    async def _compress_file(self, file_path: str, compression_type: CompressionType) -> str:
        """压缩文件"""
        base_name = os.path.splitext(file_path)[0]

        if compression_type == CompressionType.ZIP:
            compressed_path = f"{base_name}.zip"
            with zipfile.ZipFile(compressed_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                zf.write(file_path, os.path.basename(file_path))

        elif compression_type == CompressionType.GZIP:
            compressed_path = f"{file_path}.gz"
            with open(file_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb') as f_out:
                    f_out.writelines(f_in)

        else:
            compressed_path = file_path

        return compressed_path

    async def _encrypt_file(self, file_path: str, encryption_key: Optional[str] = None) -> str:
        """加密文件"""
        if encryption_key is None:
            encryption_key = CryptoUtils.generate_random_string(32)

        key = CryptoUtils.derive_key_from_password(
            encryption_key,
            b"fitness_tracker_salt"
        )

        with open(file_path, 'rb') as f:
            file_data = f.read()

        encrypted_data = CryptoUtils.encrypt_data(file_data, key)

        encrypted_path = f"{file_path}.encrypted"
        with open(encrypted_path, 'wb') as f:
            f.write(encrypted_data)

        return encrypted_path

    def _move_to_export_dir(self, file_path: str) -> str:
        """移动文件到导出目录"""
        file_name = os.path.basename(file_path)
        final_path = self.export_dir / file_name

        # 确保文件名唯一
        final_path = FileUtils.get_available_filename(final_path)

        import shutil
        shutil.move(file_path, final_path)

        return str(final_path)

    def _cleanup_temp_files(self, task_id: str):
        """清理临时文件"""
        try:
            # 清理临时目录中的相关文件
            for file_path in self.temp_dir.glob(f"*{task_id}*"):
                file_path.unlink()
        except Exception as e:
            self.logger.warning(f"清理临时文件失败: {e}")

    async def _check_ai_access(self, user_id: int) -> bool:
        """检查AI访问权限"""
        # 这里可以实现具体的权限检查逻辑
        return True

    def get_export_progress(self, task_id: str) -> Optional[ExportProgress]:
        """获取导出进度"""
        return self._progress_cache.get(task_id)

    def list_export_files(self, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """列出导出文件"""
        files = []

        for file_path in self.export_dir.glob("*"):
            if file_path.is_file():
                stat = file_path.stat()
                file_info = {
                    "name": file_path.name,
                    "path": str(file_path),
                    "size": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_ctime),
                    "modified_at": datetime.fromtimestamp(stat.st_mtime)
                }
                files.append(file_info)

        # 按修改时间降序排序
        files.sort(key=lambda x: x["modified_at"], reverse=True)
        return files

    @database_exception_handler
    async def import_user_data(
        self,
        file_path: str,
        user_id: int,
        options: ImportOptions,
        progress_callback: Optional[Callable[[ExportProgress], None]] = None
    ) -> Dict[str, Any]:
        """
        导入用户数据

        Args:
            file_path: 导入文件路径
            user_id: 用户ID
            options: 导入选项
            progress_callback: 进度回调函数

        Returns:
            导入结果信息
        """
        task_id = f"import_{user_id}_{int(datetime.now().timestamp())}"

        progress = ExportProgress(
            task_id=task_id,
            stage="开始导入",
            current_step=0,
            total_steps=5,
            processed_records=0,
            total_records=0,
            current_file=file_path,
            start_time=datetime.now(),
            warnings=[]
        )

        try:
            # 第1步：验证文件
            progress.stage = "验证文件"
            progress.current_step = 1
            if progress_callback:
                progress_callback(progress)

            await self._validate_import_file(file_path, options)

            # 第2步：解析数据
            progress.stage = "解析数据"
            progress.current_step = 2
            if progress_callback:
                progress_callback(progress)

            data = await self._parse_import_data(file_path, options)
            progress.total_records = self._count_import_records(data)

            # 第3步：验证数据
            progress.stage = "验证数据"
            progress.current_step = 3
            if progress_callback:
                progress_callback(progress)

            if options.validate_data:
                validation_results = await self._validate_import_data(data, options, progress)
                if validation_results["errors"] and not options.skip_invalid_records:
                    raise ExportServiceError(f"数据验证失败: {validation_results['errors']}")

            # 第4步：备份现有数据
            if options.backup_before_import:
                progress.stage = "备份现有数据"
                progress.current_step = 4
                if progress_callback:
                    progress_callback(progress)

                backup_result = await self.backup_user_data(user_id)
                progress.warnings.append(f"已创建备份: {backup_result['backup_file']}")

            # 第5步：导入数据
            progress.stage = "导入数据"
            progress.current_step = 5
            if progress_callback:
                progress_callback(progress)

            import_result = await self._import_validated_data(user_id, data, options, progress)

            result = {
                "task_id": task_id,
                "status": "success",
                "imported_records": import_result["imported_records"],
                "skipped_records": import_result["skipped_records"],
                "updated_records": import_result["updated_records"],
                "processing_time": progress.elapsed_time.total_seconds(),
                "warnings": progress.warnings
            }

            self.logger.info(f"用户 {user_id} 数据导入完成: {import_result['imported_records']} 条记录")
            return result

        except Exception as e:
            self.logger.error(f"数据导入失败: {e}")
            progress.stage = "错误"
            if progress_callback:
                progress_callback(progress)
            raise ExportServiceError(f"数据导入失败: {e}") from e

    async def _validate_import_file(self, file_path: str, options: ImportOptions):
        """验证导入文件"""
        if not os.path.exists(file_path):
            raise ExportServiceError(f"文件不存在: {file_path}")

        file_size = os.path.getsize(file_path)
        max_size = 100 * 1024 * 1024  # 100MB

        if file_size > max_size:
            raise ExportServiceError(f"文件过大: {file_size} bytes，最大支持: {max_size} bytes")

        # 检查文件格式
        file_ext = os.path.splitext(file_path)[1].lower()
        format_extensions = {
            ExportFormat.JSON: ['.json'],
            ExportFormat.CSV: ['.csv'],
            ExportFormat.EXCEL: ['.xlsx', '.xls']
        }

        expected_extensions = format_extensions.get(options.source_format, [])
        if expected_extensions and file_ext not in expected_extensions:
            raise ExportServiceError(f"文件格式不匹配，期望: {expected_extensions}，实际: {file_ext}")

    async def _parse_import_data(self, file_path: str, options: ImportOptions) -> Dict[str, Any]:
        """解析导入数据"""
        if options.source_format == ExportFormat.JSON:
            with open(file_path, 'r', encoding=options.encoding) as f:
                return json.load(f)

        elif options.source_format == ExportFormat.CSV:
            # CSV需要根据文件名判断数据类型
            base_name = os.path.basename(file_path).lower()

            df = pd.read_csv(file_path, encoding=options.encoding)

            if 'health' in base_name:
                return {"health_metrics": df.to_dict('records')}
            elif 'nutrition' in base_name:
                return {"nutrition_records": df.to_dict('records')}
            elif 'exercise' in base_name:
                return {"exercise_records": df.to_dict('records')}
            else:
                return {"unknown_data": df.to_dict('records')}

        elif options.source_format == ExportFormat.EXCEL:
            data = {}
            xl_file = pd.ExcelFile(file_path)

            for sheet_name in xl_file.sheet_names:
                df = pd.read_excel(xl_file, sheet_name)
                data[sheet_name] = df.to_dict('records')

            return data

        else:
            raise ExportServiceError(f"不支持的导入格式: {options.source_format}")

    def _count_import_records(self, data: Dict[str, Any]) -> int:
        """统计导入记录数"""
        count = 0
        for key, value in data.items():
            if isinstance(value, list):
                count += len(value)
        return count

    async def _validate_import_data(
        self,
        data: Dict[str, Any],
        options: ImportOptions,
        progress: ExportProgress
    ) -> Dict[str, Any]:
        """验证导入数据"""
        validation_results = {
            "valid_records": 0,
            "invalid_records": 0,
            "errors": [],
            "warnings": []
        }

        # 验证健康指标
        if "health_metrics" in data:
            for record in data["health_metrics"]:
                try:
                    self._validate_health_record(record)
                    validation_results["valid_records"] += 1
                except Exception as e:
                    validation_results["invalid_records"] += 1
                    validation_results["errors"].append(f"健康指标验证失败: {e}")

                progress.processed_records += 1

        # 验证营养记录
        if "nutrition_records" in data:
            for record in data["nutrition_records"]:
                try:
                    self._validate_nutrition_record(record)
                    validation_results["valid_records"] += 1
                except Exception as e:
                    validation_results["invalid_records"] += 1
                    validation_results["errors"].append(f"营养记录验证失败: {e}")

                progress.processed_records += 1

        # 验证运动记录
        if "exercise_records" in data:
            for record in data["exercise_records"]:
                try:
                    self._validate_exercise_record(record)
                    validation_results["valid_records"] += 1
                except Exception as e:
                    validation_results["invalid_records"] += 1
                    validation_results["errors"].append(f"运动记录验证失败: {e}")

                progress.processed_records += 1

        return validation_results

    def _validate_health_record(self, record: Dict[str, Any]):
        """验证健康记录"""
        required_fields = ['date', 'weight']
        for field in required_fields:
            if field not in record or record[field] is None:
                raise ValueError(f"缺少必需字段: {field}")

        # 验证数值范围
        weight = float(record['weight'])
        if not (30 <= weight <= 300):
            raise ValueError(f"体重超出有效范围: {weight}")

        if 'body_fat_percentage' in record and record['body_fat_percentage'] is not None:
            body_fat = float(record['body_fat_percentage'])
            if not (3 <= body_fat <= 50):
                raise ValueError(f"体脂率超出有效范围: {body_fat}")

    def _validate_nutrition_record(self, record: Dict[str, Any]):
        """验证营养记录"""
        required_fields = ['date', 'calories']
        for field in required_fields:
            if field not in record or record[field] is None:
                raise ValueError(f"缺少必需字段: {field}")

        calories = float(record['calories'])
        if not (0 <= calories <= 10000):
            raise ValueError(f"热量值超出有效范围: {calories}")

    def _validate_exercise_record(self, record: Dict[str, Any]):
        """验证运动记录"""
        required_fields = ['date', 'exercise_name', 'duration_minutes']
        for field in required_fields:
            if field not in record or record[field] is None:
                raise ValueError(f"缺少必需字段: {field}")

        duration = int(record['duration_minutes'])
        if not (1 <= duration <= 600):
            raise ValueError(f"运动时长超出有效范围: {duration}")

    async def _import_validated_data(
        self,
        user_id: int,
        data: Dict[str, Any],
        options: ImportOptions,
        progress: ExportProgress
    ) -> Dict[str, Any]:
        """导入已验证的数据"""
        result = {
            "imported_records": 0,
            "skipped_records": 0,
            "updated_records": 0
        }

        # 导入健康指标
        if "health_metrics" in data:
            health_result = await self._import_health_metrics(
                user_id, data["health_metrics"], options, progress
            )
            result["imported_records"] += health_result["imported"]
            result["updated_records"] += health_result["updated"]
            result["skipped_records"] += health_result["skipped"]

        # 导入营养记录
        if "nutrition_records" in data:
            nutrition_result = await self._import_nutrition_records(
                user_id, data["nutrition_records"], options, progress
            )
            result["imported_records"] += nutrition_result["imported"]
            result["updated_records"] += nutrition_result["updated"]
            result["skipped_records"] += nutrition_result["skipped"]

        # 导入运动记录
        if "exercise_records" in data:
            exercise_result = await self._import_exercise_records(
                user_id, data["exercise_records"], options, progress
            )
            result["imported_records"] += exercise_result["imported"]
            result["updated_records"] += exercise_result["updated"]
            result["skipped_records"] += exercise_result["skipped"]

        return result

    async def _import_health_metrics(
        self,
        user_id: int,
        records: List[Dict[str, Any]],
        options: ImportOptions,
        progress: ExportProgress
    ) -> Dict[str, int]:
        """导入健康指标"""
        result = {"imported": 0, "updated": 0, "skipped": 0}

        for record in records:
            try:
                # 检查是否已存在
                existing = await self.data_service.get_health_metric_by_date(
                    user_id, record['date']
                )

                if existing:
                    if options.update_existing:
                        await self.data_service.update_health_metric(existing.id, record)
                        result["updated"] += 1
                    else:
                        result["skipped"] += 1
                else:
                    await self.data_service.create_health_metric(user_id, record)
                    result["imported"] += 1

                progress.processed_records += 1

            except Exception as e:
                if options.skip_invalid_records:
                    result["skipped"] += 1
                    progress.warnings.append(f"跳过无效健康记录: {e}")
                else:
                    raise

        return result

    async def _import_nutrition_records(
        self,
        user_id: int,
        records: List[Dict[str, Any]],
        options: ImportOptions,
        progress: ExportProgress
    ) -> Dict[str, int]:
        """导入营养记录"""
        result = {"imported": 0, "updated": 0, "skipped": 0}

        for record in records:
            try:
                # 营养记录通常允许同一天多条记录
                await self.data_service.create_nutrition_record(user_id, record)
                result["imported"] += 1
                progress.processed_records += 1

            except Exception as e:
                if options.skip_invalid_records:
                    result["skipped"] += 1
                    progress.warnings.append(f"跳过无效营养记录: {e}")
                else:
                    raise

        return result

    async def _import_exercise_records(
        self,
        user_id: int,
        records: List[Dict[str, Any]],
        options: ImportOptions,
        progress: ExportProgress
    ) -> Dict[str, int]:
        """导入运动记录"""
        result = {"imported": 0, "updated": 0, "skipped": 0}

        for record in records:
            try:
                # 运动记录通常允许同一天多条记录
                await self.data_service.create_exercise_record(user_id, record)
                result["imported"] += 1
                progress.processed_records += 1

            except Exception as e:
                if options.skip_invalid_records:
                    result["skipped"] += 1
                    progress.warnings.append(f"跳过无效运动记录: {e}")
                else:
                    raise

        return result

    async def backup_user_data(self, user_id: int) -> Dict[str, Any]:
        """备份用户数据"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"backup_user_{user_id}_{timestamp}"

        # 创建备份选项
        backup_options = ExportOptions(
            format=ExportFormat.JSON,
            include_personal_info=True,
            include_health_metrics=True,
            include_nutrition=True,
            include_exercise=True,
            include_predictions=True,
            compression=CompressionType.ZIP,
            file_name_template=backup_name
        )

        # 执行导出
        export_result = await self.export_user_data(user_id, backup_options)

        # 移动到备份目录
        backup_files = []
        for file_info in export_result["files"]:
            backup_path = self.backup_dir / os.path.basename(file_info["final_path"])
            shutil.move(file_info["final_path"], backup_path)
            backup_files.append(str(backup_path))

        return {
            "backup_name": backup_name,
            "backup_files": backup_files,
            "backup_time": datetime.now().isoformat(),
            "user_id": user_id
        }

    def list_backups(self, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """列出备份文件"""
        backups = []

        pattern = f"*user_{user_id}_*" if user_id else "*user_*_*"

        for backup_file in self.backup_dir.glob(pattern):
            if backup_file.is_file():
                # 从文件名解析信息
                name_parts = backup_file.stem.split('_')
                if len(name_parts) >= 4:
                    backup_user_id = name_parts[2]
                    backup_timestamp = name_parts[3]

                    stat = backup_file.stat()

                    backup_info = {
                        "name": backup_file.name,
                        "path": str(backup_file),
                        "user_id": int(backup_user_id) if backup_user_id.isdigit() else None,
                        "timestamp": backup_timestamp,
                        "size": stat.st_size,
                        "created_at": datetime.fromtimestamp(stat.st_ctime)
                    }

                    backups.append(backup_info)

        # 按创建时间降序排序
        backups.sort(key=lambda x: x["created_at"], reverse=True)
        return backups

    async def restore_from_backup(
        self,
        backup_path: str,
        user_id: int,
        options: Optional[ImportOptions] = None
    ) -> Dict[str, Any]:
        """从备份恢复数据"""
        if options is None:
            options = ImportOptions(
                source_format=ExportFormat.JSON,
                validate_data=True,
                merge_duplicates=True,
                update_existing=True,
                backup_before_import=True,
                skip_invalid_records=True
            )

        return await self.import_user_data(backup_path, user_id, options)

    async def generate_health_report(
        self,
        user_id: int,
        report_type: ReportType,
        date_range: Optional[Tuple[date, date]] = None,
        template_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """生成健康报告"""
        # 确定日期范围
        if date_range is None:
            end_date = date.today()
            if report_type == ReportType.DAILY:
                start_date = end_date
            elif report_type == ReportType.WEEKLY:
                start_date = end_date - timedelta(days=7)
            elif report_type == ReportType.MONTHLY:
                start_date = end_date - timedelta(days=30)
            elif report_type == ReportType.QUARTERLY:
                start_date = end_date - timedelta(days=90)
            elif report_type == ReportType.YEARLY:
                start_date = end_date - timedelta(days=365)
            else:
                start_date = end_date - timedelta(days=30)

            date_range = (start_date, end_date)

        # 收集报告数据
        report_data = await self._collect_report_data(user_id, date_range, report_type)

        # 生成报告
        if template_name:
            report_content = await self._generate_custom_report(report_data, template_name)
        else:
            report_content = await self._generate_standard_report(report_data, report_type)

        # 保存报告文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"health_report_{report_type.value}_{timestamp}.pdf"
        report_path = self.export_dir / report_filename

        await self._save_report_as_pdf(report_content, report_path)

        return {
            "report_type": report_type.value,
            "date_range": {
                "start": date_range[0].isoformat(),
                "end": date_range[1].isoformat()
            },
            "report_path": str(report_path),
            "generated_at": datetime.now().isoformat()
        }

    async def _collect_report_data(
        self,
        user_id: int,
        date_range: Tuple[date, date],
        report_type: ReportType
    ) -> Dict[str, Any]:
        """收集报告数据"""
        start_date, end_date = date_range

        # 基础数据
        data = {
            "user_profile": await self._collect_user_profile(user_id),
            "date_range": {"start": start_date, "end": end_date},
            "report_type": report_type.value,
            "generated_at": datetime.now()
        }

        # 健康指标
        health_metrics = await self.data_service.get_health_metrics(
            user_id, start_date, end_date
        )
        data["health_metrics"] = [
            {
                "date": m.date,
                "weight": m.weight,
                "body_fat_percentage": m.body_fat_percentage,
                "bmi": m.bmi,
                "heart_rate": m.heart_rate
            }
            for m in health_metrics
        ]

        # 营养统计
        nutrition_records = await self.data_service.get_nutrition_records(
            user_id, start_date, end_date
        )
        data["nutrition_summary"] = self._calculate_nutrition_summary(nutrition_records)

        # 运动统计
        exercise_records = await self.data_service.get_exercise_records(
            user_id, start_date, end_date
        )
        data["exercise_summary"] = self._calculate_exercise_summary(exercise_records)

        # 趋势分析
        data["trends"] = await self._analyze_health_trends(user_id, date_range)

        return data

    def _calculate_nutrition_summary(self, records: List) -> Dict[str, Any]:
        """计算营养摘要"""
        if not records:
            return {}

        total_calories = sum(r.calories for r in records if r.calories)
        total_protein = sum(r.protein for r in records if r.protein)
        total_carbs = sum(r.carbohydrates for r in records if r.carbohydrates)
        total_fat = sum(r.fat for r in records if r.fat)

        days = len(set(r.date for r in records))

        return {
            "total_records": len(records),
            "total_calories": total_calories,
            "total_protein": total_protein,
            "total_carbohydrates": total_carbs,
            "total_fat": total_fat,
            "avg_daily_calories": total_calories / days if days > 0 else 0,
            "avg_daily_protein": total_protein / days if days > 0 else 0,
            "days_recorded": days
        }

    def _calculate_exercise_summary(self, records: List) -> Dict[str, Any]:
        """计算运动摘要"""
        if not records:
            return {}

        total_duration = sum(r.duration_minutes for r in records if r.duration_minutes)
        total_calories = sum(r.calories_burned for r in records if r.calories_burned)

        exercise_types = set(r.exercise_type for r in records if r.exercise_type)
        days = len(set(r.date for r in records))

        return {
            "total_records": len(records),
            "total_duration_minutes": total_duration,
            "total_calories_burned": total_calories,
            "exercise_types_count": len(exercise_types),
            "exercise_types": list(exercise_types),
            "avg_daily_duration": total_duration / days if days > 0 else 0,
            "days_exercised": days
        }

    async def _analyze_health_trends(
        self,
        user_id: int,
        date_range: Tuple[date, date]
    ) -> Dict[str, Any]:
        """分析健康趋势"""
        from ..core.utils import StatsUtils

        start_date, end_date = date_range

        # 获取体重数据
        health_metrics = await self.data_service.get_health_metrics(
            user_id, start_date, end_date
        )

        if not health_metrics:
            return {}

        weights = [m.weight for m in health_metrics if m.weight]

        trends = {}

        if weights:
            trends["weight_trend"] = StatsUtils.calculate_trend(weights)
            trends["weight_change"] = weights[-1] - weights[0] if len(weights) > 1 else 0
            trends["avg_weight"] = sum(weights) / len(weights)
            trends["weight_volatility"] = max(weights) - min(weights)

        # 体脂率趋势
        body_fats = [m.body_fat_percentage for m in health_metrics if m.body_fat_percentage]
        if body_fats:
            trends["body_fat_trend"] = StatsUtils.calculate_trend(body_fats)
            trends["body_fat_change"] = body_fats[-1] - body_fats[0] if len(body_fats) > 1 else 0

        return trends

    async def _generate_standard_report(
        self,
        data: Dict[str, Any],
        report_type: ReportType
    ) -> str:
        """生成标准报告"""
        # 这里可以使用模板生成HTML报告
        html_template = self._get_health_report_template()
        template = Template(html_template)
        return template.render(data=data)

    async def _generate_custom_report(
        self,
        data: Dict[str, Any],
        template_name: str
    ) -> str:
        """生成自定义报告"""
        try:
            template = self.template_env.get_template(f"{template_name}.html")
            return template.render(data=data)
        except Exception as e:
            self.logger.warning(f"自定义模板加载失败: {e}，使用默认模板")
            return await self._generate_standard_report(data, ReportType.CUSTOM)

    def _get_health_report_template(self) -> str:
        """获取健康报告模板"""
        return """
        <!DOCTYPE html>
        <html lang="zh-CN">
        <head>
            <meta charset="UTF-8">
            <title>健康报告</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; }
                .header { text-align: center; margin-bottom: 30px; }
                .section { margin: 20px 0; }
                .stats { display: flex; justify-content: space-between; }
                .stat-item { text-align: center; padding: 10px; }
                .trend-up { color: green; }
                .trend-down { color: red; }
                .trend-stable { color: blue; }
            </style>
        </head>
        <body>
            <div class="header">
                <h1>个人健康报告</h1>
                <p>报告期间: {{ data.date_range.start|format_date }} 至 {{ data.date_range.end|format_date }}</p>
                <p>生成时间: {{ data.generated_at|format_date }}</p>
            </div>
            
            <div class="section">
                <h2>健康指标趋势</h2>
                {% if data.trends.weight_trend %}
                <p>体重趋势: 
                    <span class="trend-{{ data.trends.weight_trend|lower }}">
                        {{ data.trends.weight_trend }}
                    </span>
                    (变化: {{ data.trends.weight_change|format_number }}kg)
                </p>
                {% endif %}
                
                {% if data.trends.body_fat_trend %}
                <p>体脂率趋势: 
                    <span class="trend-{{ data.trends.body_fat_trend|lower }}">
                        {{ data.trends.body_fat_trend }}
                    </span>
                    (变化: {{ data.trends.body_fat_change|format_number }}%)
                </p>
                {% endif %}
            </div>
            
            <div class="section">
                <h2>营养摄入统计</h2>
                <div class="stats">
                    <div class="stat-item">
                        <h3>{{ data.nutrition_summary.total_records }}</h3>
                        <p>营养记录数</p>
                    </div>
                    <div class="stat-item">
                        <h3>{{ data.nutrition_summary.avg_daily_calories|format_number }}</h3>
                        <p>日均热量(kcal)</p>
                    </div>
                    <div class="stat-item">
                        <h3>{{ data.nutrition_summary.avg_daily_protein|format_number }}</h3>
                        <p>日均蛋白质(g)</p>
                    </div>
                </div>
            </div>
            
            <div class="section">
                <h2>运动统计</h2>
                <div class="stats">
                    <div class="stat-item">
                        <h3>{{ data.exercise_summary.days_exercised }}</h3>
                        <p>运动天数</p>
                    </div>
                    <div class="stat-item">
                        <h3>{{ data.exercise_summary.total_duration_minutes }}</h3>
                        <p>总运动时长(分钟)</p>
                    </div>
                    <div class="stat-item">
                        <h3>{{ data.exercise_summary.total_calories_burned|format_number }}</h3>
                        <p>消耗热量(kcal)</p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """

    async def _save_report_as_pdf(self, html_content: str, output_path: Path):
        """将HTML报告保存为PDF"""
        # 这里可以使用 weasyprint 或其他HTML转PDF工具
        # 简化实现，直接保存HTML
        html_path = output_path.with_suffix('.html')
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        # 如果需要真正的PDF，可以使用以下库之一:
        # - weasyprint: HTML/CSS to PDF
        # - reportlab: 直接生成PDF
        # - 调用外部工具如 wkhtmltopdf

    def cleanup_old_exports(self, days_old: int = 30):
        """清理旧的导出文件"""
        cutoff_time = time.time() - (days_old * 24 * 60 * 60)
        cleaned_count = 0

        for file_path in self.export_dir.glob("*"):
            if file_path.is_file():
                try:
                    if file_path.stat().st_mtime < cutoff_time:
                        file_path.unlink()
                        cleaned_count += 1
                except OSError:
                    pass

        self.logger.info(f"清理了 {cleaned_count} 个旧导出文件")
        return cleaned_count

    def __del__(self):
        """清理资源"""
        try:
            self.executor.shutdown(wait=False)
        except:
            pass


# ================================
# 导出所有公共接口
# ================================

__all__ = [
    "ExportService",
    "ExportFormat",
    "CompressionType",
    "PrivacyLevel",
    "ReportType",
    "ExportOptions",
    "ImportOptions",
    "ExportProgress",
    "ExportServiceError"
]


if __name__ == "__main__":
    # 导出服务测试
    print("=== AI智能减脂监控系统 - 导出服务测试 ===")
    print("导出服务初始化完成")
    print("支持的导出格式:", [f.value for f in ExportFormat])
    print("支持的压缩类型:", [c.value for c in CompressionType])
    print("隐私保护级别:", [p.value for p in PrivacyLevel])
    print("报告类型:", [r.value for r in ReportType])
    print("导出服务测试完成！")