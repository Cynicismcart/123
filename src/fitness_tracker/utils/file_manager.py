"""
AI智能减脂监控系统 - 文件管理系统
文件位置: src/fitness_tracker/utils/file_manager.py

功能特性:
- 完整的文件系统操作管理
- 数据导入导出功能
- 智能备份和恢复系统
- 临时文件生命周期管理
- 多格式文件支持和转换
- 文件压缩和解压缩
- 文件监控和自动同步
- 文件完整性验证
- 批量文件操作
- 安全删除和隐私保护
- 文件版本管理和历史追踪
- 高级搜索和分类
- 性能优化和错误恢复
- 进度回调和用户反馈
"""

import os
import sys
import shutil
import json
import csv
import gzip
import zipfile
import tarfile
import hashlib
import threading
import time
import tempfile
import pickle
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from typing import (
    Dict, List, Tuple, Any, Optional, Union, Callable, Iterator,
    Set, NamedTuple, Protocol, TypeVar, Generic
)
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

# 第三方库
try:
    import pandas as pd
    import numpy as np
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font, Alignment, Border, Side
    import qrcode
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table
    from reportlab.lib.styles import getSampleStyleSheet
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    import magic  # python-magic for file type detection
    from cryptography.fernet import Fernet
except ImportError as e:
    print(f"Warning: Some optional dependencies not available: {e}")

# 导入项目模块
try:
    from ..core.config import settings
    from ..core.constants import FileConstants, ValidationRules
    from ..core.exceptions import FileOperationError, ValidationError
    from ..core.utils import FileUtils, CryptoUtils, DataFormatter
    from .security import DataEncryption, AuditLogger
except ImportError:
    # 开发时的相对导入处理
    pass


# ================================
# 类型定义和枚举
# ================================

class FileType(Enum):
    """文件类型枚举"""
    CSV = "csv"
    JSON = "json"
    XLSX = "xlsx"
    XLS = "xls"
    PDF = "pdf"
    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"
    GIF = "gif"
    TXT = "txt"
    LOG = "log"
    ZIP = "zip"
    TAR = "tar"
    GZ = "gz"
    SQLITE = "sqlite"
    PICKLE = "pkl"
    UNKNOWN = "unknown"


class FileOperation(Enum):
    """文件操作类型"""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    COPY = "copy"
    MOVE = "move"
    COMPRESS = "compress"
    EXTRACT = "extract"
    BACKUP = "backup"
    RESTORE = "restore"


class CompressionType(Enum):
    """压缩类型"""
    ZIP = "zip"
    TAR = "tar"
    TAR_GZ = "tar.gz"
    TAR_BZ2 = "tar.bz2"
    GZIP = "gzip"


class BackupStrategy(Enum):
    """备份策略"""
    FULL = "full"           # 完整备份
    INCREMENTAL = "incremental"  # 增量备份
    DIFFERENTIAL = "differential"  # 差异备份
    MIRROR = "mirror"       # 镜像备份


class FileStatus(IntEnum):
    """文件状态"""
    UNKNOWN = 0
    CREATED = 1
    MODIFIED = 2
    ACCESSED = 3
    DELETED = 4
    CORRUPTED = 5
    RECOVERED = 6


@dataclass
class FileMetadata:
    """文件元数据"""
    path: Path
    size: int
    created_at: datetime
    modified_at: datetime
    accessed_at: datetime
    checksum: str
    file_type: FileType
    status: FileStatus = FileStatus.UNKNOWN
    version: int = 1
    tags: Set[str] = field(default_factory=set)
    description: Optional[str] = None
    encrypted: bool = False
    compressed: bool = False
    backup_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "path": str(self.path),
            "size": self.size,
            "created_at": self.created_at.isoformat(),
            "modified_at": self.modified_at.isoformat(),
            "accessed_at": self.accessed_at.isoformat(),
            "checksum": self.checksum,
            "file_type": self.file_type.value,
            "status": self.status.value,
            "version": self.version,
            "tags": list(self.tags),
            "description": self.description,
            "encrypted": self.encrypted,
            "compressed": self.compressed,
            "backup_count": self.backup_count
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FileMetadata':
        """从字典创建"""
        return cls(
            path=Path(data["path"]),
            size=data["size"],
            created_at=datetime.fromisoformat(data["created_at"]),
            modified_at=datetime.fromisoformat(data["modified_at"]),
            accessed_at=datetime.fromisoformat(data["accessed_at"]),
            checksum=data["checksum"],
            file_type=FileType(data["file_type"]),
            status=FileStatus(data["status"]),
            version=data.get("version", 1),
            tags=set(data.get("tags", [])),
            description=data.get("description"),
            encrypted=data.get("encrypted", False),
            compressed=data.get("compressed", False),
            backup_count=data.get("backup_count", 0)
        )


@dataclass
class OperationResult:
    """操作结果"""
    success: bool
    operation: FileOperation
    file_path: Path
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = field(default_factory=datetime.now)
    duration: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "operation": self.operation.value,
            "file_path": str(self.file_path),
            "message": self.message,
            "details": self.details,
            "timestamp": self.timestamp.isoformat(),
            "duration": self.duration
        }


class ProgressCallback(Protocol):
    """进度回调协议"""
    def __call__(self, current: int, total: int, message: str = "") -> None:
        """进度回调函数"""
        ...


# ================================
# 文件监控系统
# ================================

class FileChangeHandler(FileSystemEventHandler):
    """文件变更处理器"""

    def __init__(self, file_manager: 'FileManager'):
        super().__init__()
        self.file_manager = file_manager
        self.logger = logging.getLogger(__name__)

    def on_created(self, event):
        """文件创建事件"""
        if not event.is_directory:
            self.logger.info(f"文件创建: {event.src_path}")
            self.file_manager._update_file_index(Path(event.src_path))

    def on_modified(self, event):
        """文件修改事件"""
        if not event.is_directory:
            self.logger.info(f"文件修改: {event.src_path}")
            self.file_manager._update_file_index(Path(event.src_path))

    def on_deleted(self, event):
        """文件删除事件"""
        if not event.is_directory:
            self.logger.info(f"文件删除: {event.src_path}")
            self.file_manager._remove_from_index(Path(event.src_path))

    def on_moved(self, event):
        """文件移动事件"""
        if not event.is_directory:
            self.logger.info(f"文件移动: {event.src_path} -> {event.dest_path}")
            self.file_manager._remove_from_index(Path(event.src_path))
            self.file_manager._update_file_index(Path(event.dest_path))


# ================================
# 文件导入导出器
# ================================

class FileImporter:
    """文件导入器"""

    def __init__(self, encryption: Optional[DataEncryption] = None):
        self.encryption = encryption
        self.logger = logging.getLogger(__name__)

    def import_csv(
        self,
        file_path: Path,
        encoding: str = "utf-8",
        delimiter: str = ",",
        validate_data: bool = True
    ) -> pd.DataFrame:
        """
        导入CSV文件

        Args:
            file_path: 文件路径
            encoding: 编码格式
            delimiter: 分隔符
            validate_data: 是否验证数据

        Returns:
            DataFrame对象
        """
        try:
            # 读取CSV文件
            df = pd.read_csv(
                file_path,
                encoding=encoding,
                delimiter=delimiter,
                parse_dates=True,
                infer_datetime_format=True
            )

            # 数据验证
            if validate_data:
                df = self._validate_fitness_data(df)

            self.logger.info(f"成功导入CSV文件: {file_path} ({len(df)} 行)")
            return df

        except Exception as e:
            self.logger.error(f"CSV导入失败: {e}")
            raise FileOperationError(f"CSV导入失败: {e}", str(file_path))

    def import_excel(
        self,
        file_path: Path,
        sheet_name: Optional[str] = None,
        validate_data: bool = True
    ) -> Union[pd.DataFrame, Dict[str, pd.DataFrame]]:
        """
        导入Excel文件

        Args:
            file_path: 文件路径
            sheet_name: 工作表名称
            validate_data: 是否验证数据

        Returns:
            DataFrame或包含多个DataFrame的字典
        """
        try:
            if sheet_name:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
                if validate_data:
                    df = self._validate_fitness_data(df)
                return df
            else:
                # 读取所有工作表
                excel_file = pd.ExcelFile(file_path)
                dfs = {}
                for sheet in excel_file.sheet_names:
                    df = pd.read_excel(file_path, sheet_name=sheet)
                    if validate_data:
                        df = self._validate_fitness_data(df)
                    dfs[sheet] = df
                return dfs

        except Exception as e:
            self.logger.error(f"Excel导入失败: {e}")
            raise FileOperationError(f"Excel导入失败: {e}", str(file_path))

    def import_json(
        self,
        file_path: Path,
        validate_data: bool = True
    ) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        """
        导入JSON文件

        Args:
            file_path: 文件路径
            validate_data: 是否验证数据

        Returns:
            JSON数据
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if validate_data:
                data = self._validate_json_data(data)

            self.logger.info(f"成功导入JSON文件: {file_path}")
            return data

        except Exception as e:
            self.logger.error(f"JSON导入失败: {e}")
            raise FileOperationError(f"JSON导入失败: {e}", str(file_path))

    def _validate_fitness_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """验证健身数据"""
        # 清理数据
        df = df.dropna(how='all')  # 删除完全空白的行

        # 验证数值范围
        if 'weight' in df.columns:
            invalid_weight = (
                (df['weight'] < ValidationRules.WEIGHT_MIN_KG) |
                (df['weight'] > ValidationRules.WEIGHT_MAX_KG)
            )
            if invalid_weight.any():
                self.logger.warning(f"发现无效体重数据: {invalid_weight.sum()} 条")
                df = df[~invalid_weight]

        if 'calories' in df.columns:
            invalid_calories = (
                (df['calories'] < ValidationRules.CALORIES_MIN) |
                (df['calories'] > ValidationRules.CALORIES_MAX)
            )
            if invalid_calories.any():
                self.logger.warning(f"发现无效热量数据: {invalid_calories.sum()} 条")
                df = df[~invalid_calories]

        return df

    def _validate_json_data(self, data: Any) -> Any:
        """验证JSON数据"""
        # 基本的数据验证逻辑
        if isinstance(data, dict):
            # 验证必要字段
            if 'user_id' in data and not isinstance(data['user_id'], (int, str)):
                raise ValidationError("无效的用户ID格式")

        return data


class FileExporter:
    """文件导出器"""

    def __init__(self, encryption: Optional[DataEncryption] = None):
        self.encryption = encryption
        self.logger = logging.getLogger(__name__)

    def export_csv(
        self,
        data: pd.DataFrame,
        file_path: Path,
        encoding: str = "utf-8",
        index: bool = False
    ) -> bool:
        """
        导出CSV文件

        Args:
            data: 要导出的数据
            file_path: 目标文件路径
            encoding: 编码格式
            index: 是否包含索引

        Returns:
            是否成功
        """
        try:
            # 确保目录存在
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 导出CSV
            data.to_csv(file_path, encoding=encoding, index=index)

            self.logger.info(f"成功导出CSV文件: {file_path} ({len(data)} 行)")
            return True

        except Exception as e:
            self.logger.error(f"CSV导出失败: {e}")
            raise FileOperationError(f"CSV导出失败: {e}", str(file_path))

    def export_excel(
        self,
        data: Union[pd.DataFrame, Dict[str, pd.DataFrame]],
        file_path: Path,
        include_charts: bool = True,
        apply_styling: bool = True
    ) -> bool:
        """
        导出Excel文件

        Args:
            data: 要导出的数据
            file_path: 目标文件路径
            include_charts: 是否包含图表
            apply_styling: 是否应用样式

        Returns:
            是否成功
        """
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                if isinstance(data, pd.DataFrame):
                    data.to_excel(writer, sheet_name='数据', index=False)
                    if apply_styling:
                        self._apply_excel_styling(writer, '数据', data)
                else:
                    for sheet_name, df in data.items():
                        df.to_excel(writer, sheet_name=sheet_name, index=False)
                        if apply_styling:
                            self._apply_excel_styling(writer, sheet_name, df)

            self.logger.info(f"成功导出Excel文件: {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"Excel导出失败: {e}")
            raise FileOperationError(f"Excel导出失败: {e}", str(file_path))

    def export_json(
        self,
        data: Union[Dict[str, Any], List[Dict[str, Any]]],
        file_path: Path,
        pretty_print: bool = True
    ) -> bool:
        """
        导出JSON文件

        Args:
            data: 要导出的数据
            file_path: 目标文件路径
            pretty_print: 是否美化输出

        Returns:
            是否成功
        """
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, 'w', encoding='utf-8') as f:
                if pretty_print:
                    json.dump(data, f, ensure_ascii=False, indent=2, default=str)
                else:
                    json.dump(data, f, ensure_ascii=False, default=str)

            self.logger.info(f"成功导出JSON文件: {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"JSON导出失败: {e}")
            raise FileOperationError(f"JSON导出失败: {e}", str(file_path))

    def export_pdf_report(
        self,
        data: Dict[str, Any],
        file_path: Path,
        template: str = "default"
    ) -> bool:
        """
        导出PDF报告

        Args:
            data: 报告数据
            file_path: 目标文件路径
            template: 报告模板

        Returns:
            是否成功
        """
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 创建PDF文档
            doc = SimpleDocTemplate(str(file_path), pagesize=A4)
            styles = getSampleStyleSheet()
            story = []

            # 添加标题
            title = Paragraph("健身数据分析报告", styles['Title'])
            story.append(title)
            story.append(Spacer(1, 12))

            # 添加内容
            for section, content in data.items():
                # 节标题
                section_title = Paragraph(section, styles['Heading2'])
                story.append(section_title)

                # 内容
                if isinstance(content, dict):
                    # 表格数据
                    table_data = [[k, str(v)] for k, v in content.items()]
                    table = Table(table_data)
                    story.append(table)
                else:
                    # 文本内容
                    para = Paragraph(str(content), styles['Normal'])
                    story.append(para)

                story.append(Spacer(1, 12))

            # 构建PDF
            doc.build(story)

            self.logger.info(f"成功导出PDF报告: {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"PDF导出失败: {e}")
            raise FileOperationError(f"PDF导出失败: {e}", str(file_path))

    def _apply_excel_styling(self, writer, sheet_name: str, data: pd.DataFrame):
        """应用Excel样式"""
        workbook = writer.book
        worksheet = writer.sheets[sheet_name]

        # 标题行样式
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = openpyxl.styles.PatternFill(
            start_color="366092", end_color="366092", fill_type="solid"
        )

        for col_num, column_title in enumerate(data.columns, 1):
            cell = worksheet.cell(row=1, column=col_num)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")

        # 自动调整列宽
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width


# ================================
# 备份管理系统
# ================================

class BackupManager:
    """备份管理器"""

    def __init__(self, backup_dir: Path, max_backups: int = 30):
        self.backup_dir = backup_dir
        self.max_backups = max_backups
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
        self._lock = threading.Lock()

    def create_backup(
        self,
        source_path: Path,
        strategy: BackupStrategy = BackupStrategy.FULL,
        compress: bool = True,
        encrypt: bool = False,
        progress_callback: Optional[ProgressCallback] = None
    ) -> Path:
        """
        创建备份

        Args:
            source_path: 源路径
            strategy: 备份策略
            compress: 是否压缩
            encrypt: 是否加密
            progress_callback: 进度回调

        Returns:
            备份文件路径
        """
        with self._lock:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            source_name = source_path.name

            if compress:
                backup_name = f"{source_name}_{strategy.value}_{timestamp}.tar.gz"
            else:
                backup_name = f"{source_name}_{strategy.value}_{timestamp}"

            backup_path = self.backup_dir / backup_name

            try:
                if progress_callback:
                    progress_callback(0, 100, "开始备份...")

                if strategy == BackupStrategy.FULL:
                    self._create_full_backup(source_path, backup_path, compress, progress_callback)
                elif strategy == BackupStrategy.INCREMENTAL:
                    self._create_incremental_backup(source_path, backup_path, compress, progress_callback)
                elif strategy == BackupStrategy.DIFFERENTIAL:
                    self._create_differential_backup(source_path, backup_path, compress, progress_callback)
                elif strategy == BackupStrategy.MIRROR:
                    self._create_mirror_backup(source_path, backup_path, progress_callback)

                # 加密备份
                if encrypt:
                    encrypted_path = self._encrypt_backup(backup_path)
                    backup_path.unlink()  # 删除未加密的备份
                    backup_path = encrypted_path

                # 清理旧备份
                self._cleanup_old_backups()

                if progress_callback:
                    progress_callback(100, 100, "备份完成")

                self.logger.info(f"备份创建成功: {backup_path}")
                return backup_path

            except Exception as e:
                self.logger.error(f"备份创建失败: {e}")
                if backup_path.exists():
                    backup_path.unlink()
                raise FileOperationError(f"备份创建失败: {e}", str(source_path))

    def restore_backup(
        self,
        backup_path: Path,
        target_path: Path,
        decrypt: bool = False,
        progress_callback: Optional[ProgressCallback] = None
    ) -> bool:
        """
        恢复备份

        Args:
            backup_path: 备份文件路径
            target_path: 恢复目标路径
            decrypt: 是否需要解密
            progress_callback: 进度回调

        Returns:
            是否成功
        """
        try:
            if progress_callback:
                progress_callback(0, 100, "开始恢复...")

            # 解密备份
            if decrypt:
                backup_path = self._decrypt_backup(backup_path)

            # 确保目标目录存在
            target_path.parent.mkdir(parents=True, exist_ok=True)

            # 解压缩和恢复
            if backup_path.suffix == '.gz':
                with tarfile.open(backup_path, 'r:gz') as tar:
                    tar.extractall(target_path.parent)
            elif backup_path.suffix == '.zip':
                with zipfile.ZipFile(backup_path, 'r') as zip_file:
                    zip_file.extractall(target_path.parent)
            else:
                # 直接复制
                if backup_path.is_file():
                    shutil.copy2(backup_path, target_path)
                else:
                    shutil.copytree(backup_path, target_path, dirs_exist_ok=True)

            if progress_callback:
                progress_callback(100, 100, "恢复完成")

            self.logger.info(f"备份恢复成功: {backup_path} -> {target_path}")
            return True

        except Exception as e:
            self.logger.error(f"备份恢复失败: {e}")
            raise FileOperationError(f"备份恢复失败: {e}", str(backup_path))

    def list_backups(self, source_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        列出备份

        Args:
            source_name: 源文件名筛选

        Returns:
            备份列表
        """
        backups = []

        for backup_file in self.backup_dir.iterdir():
            if backup_file.is_file():
                if source_name and not backup_file.name.startswith(source_name):
                    continue

                stat = backup_file.stat()
                backup_info = {
                    "name": backup_file.name,
                    "path": str(backup_file),
                    "size": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_ctime),
                    "modified_at": datetime.fromtimestamp(stat.st_mtime),
                    "strategy": self._extract_strategy_from_name(backup_file.name),
                    "compressed": backup_file.suffix in ['.gz', '.zip', '.tar'],
                    "encrypted": backup_file.suffix == '.enc'
                }
                backups.append(backup_info)

        # 按创建时间排序
        backups.sort(key=lambda x: x["created_at"], reverse=True)
        return backups

    def _create_full_backup(
        self,
        source_path: Path,
        backup_path: Path,
        compress: bool,
        progress_callback: Optional[ProgressCallback]
    ):
        """创建完整备份"""
        if compress:
            with tarfile.open(backup_path, 'w:gz') as tar:
                tar.add(source_path, arcname=source_path.name)
        else:
            if source_path.is_file():
                shutil.copy2(source_path, backup_path)
            else:
                shutil.copytree(source_path, backup_path)

        if progress_callback:
            progress_callback(90, 100, "压缩完成")

    def _create_incremental_backup(
        self,
        source_path: Path,
        backup_path: Path,
        compress: bool,
        progress_callback: Optional[ProgressCallback]
    ):
        """创建增量备份"""
        # 找到最后一次备份
        last_backup = self._find_last_backup(source_path.name)

        if last_backup is None:
            # 如果没有上次备份，创建完整备份
            self._create_full_backup(source_path, backup_path, compress, progress_callback)
            return

        # 创建增量备份
        last_backup_time = last_backup["created_at"]

        if compress:
            with tarfile.open(backup_path, 'w:gz') as tar:
                self._add_modified_files(tar, source_path, last_backup_time)
        else:
            # 简化的增量备份逻辑
            backup_path.mkdir(exist_ok=True)
            self._copy_modified_files(source_path, backup_path, last_backup_time)

    def _create_differential_backup(
        self,
        source_path: Path,
        backup_path: Path,
        compress: bool,
        progress_callback: Optional[ProgressCallback]
    ):
        """创建差异备份"""
        # 找到最后一次完整备份
        last_full_backup = self._find_last_full_backup(source_path.name)

        if last_full_backup is None:
            # 如果没有完整备份，创建一个
            self._create_full_backup(source_path, backup_path, compress, progress_callback)
            return

        # 创建差异备份
        last_full_time = last_full_backup["created_at"]

        if compress:
            with tarfile.open(backup_path, 'w:gz') as tar:
                self._add_modified_files(tar, source_path, last_full_time)
        else:
            backup_path.mkdir(exist_ok=True)
            self._copy_modified_files(source_path, backup_path, last_full_time)

    def _create_mirror_backup(
        self,
        source_path: Path,
        backup_path: Path,
        progress_callback: Optional[ProgressCallback]
    ):
        """创建镜像备份"""
        if source_path.is_file():
            shutil.copy2(source_path, backup_path)
        else:
            shutil.copytree(source_path, backup_path, dirs_exist_ok=True)

    def _find_last_backup(self, source_name: str) -> Optional[Dict[str, Any]]:
        """查找最后一次备份"""
        backups = self.list_backups(source_name)
        return backups[0] if backups else None

    def _find_last_full_backup(self, source_name: str) -> Optional[Dict[str, Any]]:
        """查找最后一次完整备份"""
        backups = self.list_backups(source_name)
        for backup in backups:
            if backup["strategy"] == BackupStrategy.FULL.value:
                return backup
        return None

    def _add_modified_files(self, tar: tarfile.TarFile, source_path: Path, since: datetime):
        """添加修改过的文件到tar档案"""
        for file_path in source_path.rglob('*'):
            if file_path.is_file():
                mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                if mtime > since:
                    arcname = file_path.relative_to(source_path.parent)
                    tar.add(file_path, arcname=str(arcname))

    def _copy_modified_files(self, source_path: Path, backup_path: Path, since: datetime):
        """复制修改过的文件"""
        for file_path in source_path.rglob('*'):
            if file_path.is_file():
                mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                if mtime > since:
                    rel_path = file_path.relative_to(source_path)
                    target_file = backup_path / rel_path
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(file_path, target_file)

    def _encrypt_backup(self, backup_path: Path) -> Path:
        """加密备份"""
        encrypted_path = backup_path.with_suffix(backup_path.suffix + '.enc')

        # 使用Fernet加密
        key = Fernet.generate_key()
        fernet = Fernet(key)

        with open(backup_path, 'rb') as infile, \
             open(encrypted_path, 'wb') as outfile:
            # 先写入密钥（实际应用中应该安全存储密钥）
            outfile.write(key + b'\n')
            # 加密并写入数据
            data = infile.read()
            encrypted_data = fernet.encrypt(data)
            outfile.write(encrypted_data)

        return encrypted_path

    def _decrypt_backup(self, encrypted_path: Path) -> Path:
        """解密备份"""
        decrypted_path = encrypted_path.with_suffix('')

        with open(encrypted_path, 'rb') as infile:
            # 读取密钥
            key = infile.readline().strip()
            fernet = Fernet(key)

            # 解密数据
            encrypted_data = infile.read()
            decrypted_data = fernet.decrypt(encrypted_data)

            with open(decrypted_path, 'wb') as outfile:
                outfile.write(decrypted_data)

        return decrypted_path

    def _extract_strategy_from_name(self, filename: str) -> str:
        """从文件名提取备份策略"""
        for strategy in BackupStrategy:
            if strategy.value in filename:
                return strategy.value
        return BackupStrategy.FULL.value

    def _cleanup_old_backups(self):
        """清理旧备份"""
        backups = list(self.backup_dir.iterdir())
        backups.sort(key=lambda x: x.stat().st_mtime, reverse=True)

        # 保留最新的max_backups个备份
        for backup in backups[self.max_backups:]:
            try:
                backup.unlink()
                self.logger.info(f"删除旧备份: {backup}")
            except Exception as e:
                self.logger.warning(f"删除备份失败: {backup} - {e}")


# ================================
# 文件压缩和解压缩
# ================================

class CompressionManager:
    """压缩管理器"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def compress_files(
        self,
        source_paths: List[Path],
        output_path: Path,
        compression_type: CompressionType = CompressionType.ZIP,
        compression_level: int = 6,
        progress_callback: Optional[ProgressCallback] = None
    ) -> Path:
        """
        压缩文件

        Args:
            source_paths: 源文件路径列表
            output_path: 输出路径
            compression_type: 压缩类型
            compression_level: 压缩级别 (0-9)
            progress_callback: 进度回调

        Returns:
            压缩文件路径
        """
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)

            total_files = len(source_paths)

            if compression_type == CompressionType.ZIP:
                return self._compress_zip(source_paths, output_path, compression_level, progress_callback)
            elif compression_type in [CompressionType.TAR, CompressionType.TAR_GZ, CompressionType.TAR_BZ2]:
                return self._compress_tar(source_paths, output_path, compression_type, progress_callback)
            elif compression_type == CompressionType.GZIP:
                if len(source_paths) == 1:
                    return self._compress_gzip(source_paths[0], output_path, compression_level)
                else:
                    raise ValueError("GZIP只支持单个文件压缩")

        except Exception as e:
            self.logger.error(f"文件压缩失败: {e}")
            raise FileOperationError(f"文件压缩失败: {e}", str(output_path))

    def extract_files(
        self,
        archive_path: Path,
        extract_to: Path,
        progress_callback: Optional[ProgressCallback] = None
    ) -> bool:
        """
        解压缩文件

        Args:
            archive_path: 压缩文件路径
            extract_to: 解压目标路径
            progress_callback: 进度回调

        Returns:
            是否成功
        """
        try:
            extract_to.mkdir(parents=True, exist_ok=True)

            if archive_path.suffix.lower() == '.zip':
                return self._extract_zip(archive_path, extract_to, progress_callback)
            elif archive_path.suffix.lower() in ['.tar', '.gz', '.bz2']:
                return self._extract_tar(archive_path, extract_to, progress_callback)
            else:
                raise ValueError(f"不支持的压缩格式: {archive_path.suffix}")

        except Exception as e:
            self.logger.error(f"文件解压失败: {e}")
            raise FileOperationError(f"文件解压失败: {e}", str(archive_path))

    def _compress_zip(
        self,
        source_paths: List[Path],
        output_path: Path,
        compression_level: int,
        progress_callback: Optional[ProgressCallback]
    ) -> Path:
        """ZIP压缩"""
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=compression_level) as zip_file:
            for i, source_path in enumerate(source_paths):
                if progress_callback:
                    progress_callback(i, len(source_paths), f"压缩: {source_path.name}")

                if source_path.is_file():
                    zip_file.write(source_path, source_path.name)
                elif source_path.is_dir():
                    for file_path in source_path.rglob('*'):
                        if file_path.is_file():
                            arcname = file_path.relative_to(source_path.parent)
                            zip_file.write(file_path, str(arcname))

        return output_path

    def _compress_tar(
        self,
        source_paths: List[Path],
        output_path: Path,
        compression_type: CompressionType,
        progress_callback: Optional[ProgressCallback]
    ) -> Path:
        """TAR压缩"""
        mode_map = {
            CompressionType.TAR: 'w',
            CompressionType.TAR_GZ: 'w:gz',
            CompressionType.TAR_BZ2: 'w:bz2'
        }

        mode = mode_map[compression_type]

        with tarfile.open(output_path, mode) as tar_file:
            for i, source_path in enumerate(source_paths):
                if progress_callback:
                    progress_callback(i, len(source_paths), f"压缩: {source_path.name}")

                tar_file.add(source_path, arcname=source_path.name)

        return output_path

    def _compress_gzip(
        self,
        source_path: Path,
        output_path: Path,
        compression_level: int
    ) -> Path:
        """GZIP压缩"""
        with open(source_path, 'rb') as infile, \
             gzip.open(output_path, 'wb', compresslevel=compression_level) as outfile:
            shutil.copyfileobj(infile, outfile)

        return output_path

    def _extract_zip(
        self,
        archive_path: Path,
        extract_to: Path,
        progress_callback: Optional[ProgressCallback]
    ) -> bool:
        """ZIP解压"""
        with zipfile.ZipFile(archive_path, 'r') as zip_file:
            members = zip_file.namelist()

            for i, member in enumerate(members):
                if progress_callback:
                    progress_callback(i, len(members), f"解压: {member}")

                zip_file.extract(member, extract_to)

        return True

    def _extract_tar(
        self,
        archive_path: Path,
        extract_to: Path,
        progress_callback: Optional[ProgressCallback]
    ) -> bool:
        """TAR解压"""
        with tarfile.open(archive_path, 'r:*') as tar_file:
            members = tar_file.getmembers()

            for i, member in enumerate(members):
                if progress_callback:
                    progress_callback(i, len(members), f"解压: {member.name}")

                tar_file.extract(member, extract_to)

        return True


# ================================
# 主文件管理器
# ================================

class FileManager:
    """主文件管理器"""

    def __init__(
        self,
        base_dir: Optional[Path] = None,
        enable_monitoring: bool = True,
        enable_encryption: bool = True
    ):
        # 初始化基础设置
        self.base_dir = base_dir or Path.cwd()
        self.enable_monitoring = enable_monitoring
        self.enable_encryption = enable_encryption

        # 创建必要的目录
        self.temp_dir = self.base_dir / "temp"
        self.backup_dir = self.base_dir / "backups"
        self.export_dir = self.base_dir / "exports"
        self.cache_dir = self.base_dir / "cache"

        for directory in [self.temp_dir, self.backup_dir, self.export_dir, self.cache_dir]:
            directory.mkdir(parents=True, exist_ok=True)

        # 初始化组件
        self.logger = logging.getLogger(__name__)
        self.importer = FileImporter()
        self.exporter = FileExporter()
        self.backup_manager = BackupManager(self.backup_dir)
        self.compression_manager = CompressionManager()

        # 文件索引
        self.file_index: Dict[str, FileMetadata] = {}
        self._index_lock = threading.Lock()

        # 监控系统
        self.observer = None
        if enable_monitoring:
            self._setup_file_monitoring()

        # 加密组件
        if enable_encryption:
            try:
                self.encryption = DataEncryption()
            except:
                self.encryption = None
                self.logger.warning("加密组件初始化失败")

        # 审计日志
        try:
            self.audit_logger = AuditLogger()
        except:
            self.audit_logger = None
            self.logger.warning("审计日志组件初始化失败")

        # 初始化文件索引
        self._build_file_index()

        self.logger.info("文件管理器初始化完成")

    def _setup_file_monitoring(self):
        """设置文件监控"""
        try:
            from watchdog.observers import Observer

            self.observer = Observer()
            event_handler = FileChangeHandler(self)
            self.observer.schedule(event_handler, str(self.base_dir), recursive=True)
            self.observer.start()

            self.logger.info("文件监控已启动")
        except ImportError:
            self.logger.warning("文件监控功能不可用 - 缺少watchdog依赖")
        except Exception as e:
            self.logger.error(f"文件监控启动失败: {e}")

    def _build_file_index(self):
        """构建文件索引"""
        self.logger.info("开始构建文件索引...")

        with self._index_lock:
            self.file_index.clear()

            for file_path in self.base_dir.rglob('*'):
                if file_path.is_file() and not file_path.name.startswith('.'):
                    try:
                        metadata = self._create_file_metadata(file_path)
                        self.file_index[str(file_path)] = metadata
                    except Exception as e:
                        self.logger.warning(f"无法索引文件 {file_path}: {e}")

        self.logger.info(f"文件索引构建完成 - 共索引 {len(self.file_index)} 个文件")

    def _create_file_metadata(self, file_path: Path) -> FileMetadata:
        """创建文件元数据"""
        stat = file_path.stat()

        # 计算文件校验和
        checksum = self._calculate_checksum(file_path)

        # 检测文件类型
        file_type = self._detect_file_type(file_path)

        return FileMetadata(
            path=file_path,
            size=stat.st_size,
            created_at=datetime.fromtimestamp(stat.st_ctime),
            modified_at=datetime.fromtimestamp(stat.st_mtime),
            accessed_at=datetime.fromtimestamp(stat.st_atime),
            checksum=checksum,
            file_type=file_type,
            status=FileStatus.CREATED
        )

    def _calculate_checksum(self, file_path: Path, algorithm: str = "sha256") -> str:
        """计算文件校验和"""
        hash_obj = hashlib.new(algorithm)

        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    hash_obj.update(chunk)
            return hash_obj.hexdigest()
        except Exception as e:
            self.logger.warning(f"计算校验和失败 {file_path}: {e}")
            return ""

    def _detect_file_type(self, file_path: Path) -> FileType:
        """检测文件类型"""
        suffix = file_path.suffix.lower().lstrip('.')

        # 尝试从扩展名映射
        for file_type in FileType:
            if file_type.value == suffix:
                return file_type

        # 使用python-magic检测MIME类型
        try:
            import magic
            mime_type = magic.from_file(str(file_path), mime=True)

            if mime_type.startswith('image/'):
                if 'png' in mime_type:
                    return FileType.PNG
                elif 'jpeg' in mime_type:
                    return FileType.JPG
                elif 'gif' in mime_type:
                    return FileType.GIF
            elif mime_type == 'application/json':
                return FileType.JSON
            elif mime_type == 'text/csv':
                return FileType.CSV
            elif 'excel' in mime_type or 'spreadsheet' in mime_type:
                return FileType.XLSX
        except:
            pass

        return FileType.UNKNOWN

    def _update_file_index(self, file_path: Path):
        """更新文件索引"""
        if file_path.exists() and file_path.is_file():
            with self._index_lock:
                try:
                    metadata = self._create_file_metadata(file_path)
                    self.file_index[str(file_path)] = metadata
                    self.logger.debug(f"文件索引已更新: {file_path}")
                except Exception as e:
                    self.logger.warning(f"更新文件索引失败 {file_path}: {e}")

    def _remove_from_index(self, file_path: Path):
        """从索引中移除文件"""
        with self._index_lock:
            if str(file_path) in self.file_index:
                del self.file_index[str(file_path)]
                self.logger.debug(f"文件已从索引移除: {file_path}")

    # ================================
    # 公共API方法
    # ================================

    def create_file(
        self,
        file_path: Path,
        content: Union[str, bytes, Any] = "",
        overwrite: bool = False,
        encrypt: bool = False
    ) -> OperationResult:
        """
        创建文件

        Args:
            file_path: 文件路径
            content: 文件内容
            overwrite: 是否覆盖
            encrypt: 是否加密

        Returns:
            操作结果
        """
        start_time = time.time()

        try:
            # 检查文件是否存在
            if file_path.exists() and not overwrite:
                raise FileExistsError(f"文件已存在: {file_path}")

            # 确保目录存在
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 写入内容
            if isinstance(content, str):
                mode = 'w'
                encoding = 'utf-8'
            else:
                mode = 'wb'
                encoding = None

            if encrypt and self.encryption:
                # 加密内容
                if isinstance(content, str):
                    content = content.encode('utf-8')
                encrypted_content = self.encryption.encrypt_data(content)

                with open(file_path, 'wb') as f:
                    f.write(encrypted_content)
            else:
                with open(file_path, mode, encoding=encoding) as f:
                    f.write(content)

            # 更新索引
            self._update_file_index(file_path)

            # 记录审计日志
            if self.audit_logger:
                self.audit_logger.log_operation(
                    operation="CREATE_FILE",
                    resource=str(file_path),
                    details={"size": file_path.stat().st_size, "encrypted": encrypt}
                )

            duration = time.time() - start_time

            return OperationResult(
                success=True,
                operation=FileOperation.CREATE,
                file_path=file_path,
                message=f"文件创建成功",
                duration=duration
            )

        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(f"文件创建失败 {file_path}: {e}")

            return OperationResult(
                success=False,
                operation=FileOperation.CREATE,
                file_path=file_path,
                message=f"文件创建失败: {e}",
                duration=duration
            )

    def read_file(
        self,
        file_path: Path,
        decrypt: bool = False,
        encoding: str = 'utf-8'
    ) -> Union[str, bytes, None]:
        """
        读取文件

        Args:
            file_path: 文件路径
            decrypt: 是否解密
            encoding: 编码格式

        Returns:
            文件内容
        """
        try:
            if not file_path.exists():
                raise FileNotFoundError(f"文件不存在: {file_path}")

            if decrypt and self.encryption:
                with open(file_path, 'rb') as f:
                    encrypted_content = f.read()

                decrypted_content = self.encryption.decrypt_data(encrypted_content)

                try:
                    return decrypted_content.decode(encoding)
                except UnicodeDecodeError:
                    return decrypted_content
            else:
                # 尝试文本模式读取
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    # 如果文本模式失败，使用二进制模式
                    with open(file_path, 'rb') as f:
                        return f.read()

        except Exception as e:
            self.logger.error(f"文件读取失败 {file_path}: {e}")
            raise FileOperationError(f"文件读取失败: {e}", str(file_path))

    def delete_file(
        self,
        file_path: Path,
        secure_delete: bool = False,
        create_backup: bool = True
    ) -> OperationResult:
        """
        删除文件

        Args:
            file_path: 文件路径
            secure_delete: 是否安全删除
            create_backup: 是否创建备份

        Returns:
            操作结果
        """
        start_time = time.time()

        try:
            if not file_path.exists():
                raise FileNotFoundError(f"文件不存在: {file_path}")

            # 创建备份
            backup_path = None
            if create_backup:
                backup_path = self.backup_manager.create_backup(
                    file_path,
                    strategy=BackupStrategy.FULL,
                    compress=True
                )

            # 安全删除
            if secure_delete:
                self._secure_delete(file_path)
            else:
                file_path.unlink()

            # 从索引中移除
            self._remove_from_index(file_path)

            # 记录审计日志
            if self.audit_logger:
                self.audit_logger.log_operation(
                    operation="DELETE_FILE",
                    resource=str(file_path),
                    details={"secure_delete": secure_delete, "backup": str(backup_path) if backup_path else None}
                )

            duration = time.time() - start_time

            return OperationResult(
                success=True,
                operation=FileOperation.DELETE,
                file_path=file_path,
                message="文件删除成功",
                details={"backup_path": str(backup_path) if backup_path else None},
                duration=duration
            )

        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(f"文件删除失败 {file_path}: {e}")

            return OperationResult(
                success=False,
                operation=FileOperation.DELETE,
                file_path=file_path,
                message=f"文件删除失败: {e}",
                duration=duration
            )

    def _secure_delete(self, file_path: Path, passes: int = 3):
        """安全删除文件"""
        file_size = file_path.stat().st_size

        with open(file_path, 'r+b') as f:
            for _ in range(passes):
                f.seek(0)
                f.write(os.urandom(file_size))
                f.flush()
                os.fsync(f.fileno())

        file_path.unlink()

    def copy_file(
        self,
        source_path: Path,
        target_path: Path,
        overwrite: bool = False,
        progress_callback: Optional[ProgressCallback] = None
    ) -> OperationResult:
        """
        复制文件

        Args:
            source_path: 源文件路径
            target_path: 目标文件路径
            overwrite: 是否覆盖
            progress_callback: 进度回调

        Returns:
            操作结果
        """
        start_time = time.time()

        try:
            if not source_path.exists():
                raise FileNotFoundError(f"源文件不存在: {source_path}")

            if target_path.exists() and not overwrite:
                raise FileExistsError(f"目标文件已存在: {target_path}")

            # 确保目标目录存在
            target_path.parent.mkdir(parents=True, exist_ok=True)

            # 复制文件
            if progress_callback:
                FileUtils.copy_with_progress(source_path, target_path, progress_callback)
            else:
                shutil.copy2(source_path, target_path)

            # 更新索引
            self._update_file_index(target_path)

            duration = time.time() - start_time

            return OperationResult(
                success=True,
                operation=FileOperation.COPY,
                file_path=target_path,
                message="文件复制成功",
                duration=duration
            )

        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(f"文件复制失败 {source_path} -> {target_path}: {e}")

            return OperationResult(
                success=False,
                operation=FileOperation.COPY,
                file_path=target_path,
                message=f"文件复制失败: {e}",
                duration=duration
            )

    def move_file(
        self,
        source_path: Path,
        target_path: Path,
        overwrite: bool = False
    ) -> OperationResult:
        """
        移动文件

        Args:
            source_path: 源文件路径
            target_path: 目标文件路径
            overwrite: 是否覆盖

        Returns:
            操作结果
        """
        start_time = time.time()

        try:
            if not source_path.exists():
                raise FileNotFoundError(f"源文件不存在: {source_path}")

            if target_path.exists() and not overwrite:
                raise FileExistsError(f"目标文件已存在: {target_path}")

            # 确保目标目录存在
            target_path.parent.mkdir(parents=True, exist_ok=True)

            # 移动文件
            shutil.move(str(source_path), str(target_path))

            # 更新索引
            self._remove_from_index(source_path)
            self._update_file_index(target_path)

            duration = time.time() - start_time

            return OperationResult(
                success=True,
                operation=FileOperation.MOVE,
                file_path=target_path,
                message="文件移动成功",
                duration=duration
            )

        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(f"文件移动失败 {source_path} -> {target_path}: {e}")

            return OperationResult(
                success=False,
                operation=FileOperation.MOVE,
                file_path=target_path,
                message=f"文件移动失败: {e}",
                duration=duration
            )

    def search_files(
        self,
        query: str,
        search_in_content: bool = False,
        file_types: Optional[List[FileType]] = None,
        size_range: Optional[Tuple[int, int]] = None,
        date_range: Optional[Tuple[datetime, datetime]] = None
    ) -> List[FileMetadata]:
        """
        搜索文件

        Args:
            query: 搜索查询
            search_in_content: 是否搜索文件内容
            file_types: 文件类型筛选
            size_range: 文件大小范围
            date_range: 日期范围

        Returns:
            匹配的文件列表
        """
        results = []
        query_lower = query.lower()

        with self._index_lock:
            for file_path_str, metadata in self.file_index.items():
                # 文件名匹配
                if query_lower in metadata.path.name.lower():
                    if self._matches_filters(metadata, file_types, size_range, date_range):
                        results.append(metadata)
                        continue

                # 标签匹配
                if any(query_lower in tag.lower() for tag in metadata.tags):
                    if self._matches_filters(metadata, file_types, size_range, date_range):
                        results.append(metadata)
                        continue

                # 内容搜索
                if search_in_content and metadata.file_type in [FileType.TXT, FileType.JSON, FileType.CSV]:
                    try:
                        content = self.read_file(metadata.path)
                        if isinstance(content, str) and query_lower in content.lower():
                            if self._matches_filters(metadata, file_types, size_range, date_range):
                                results.append(metadata)
                    except Exception:
                        pass  # 忽略读取失败的文件

        return results

    def _matches_filters(
        self,
        metadata: FileMetadata,
        file_types: Optional[List[FileType]],
        size_range: Optional[Tuple[int, int]],
        date_range: Optional[Tuple[datetime, datetime]]
    ) -> bool:
        """检查文件是否匹配筛选条件"""
        if file_types and metadata.file_type not in file_types:
            return False

        if size_range:
            min_size, max_size = size_range
            if not (min_size <= metadata.size <= max_size):
                return False

        if date_range:
            start_date, end_date = date_range
            if not (start_date <= metadata.modified_at <= end_date):
                return False

        return True

    def get_file_info(self, file_path: Path) -> Optional[FileMetadata]:
        """获取文件信息"""
        with self._index_lock:
            return self.file_index.get(str(file_path))

    def list_files(
        self,
        directory: Optional[Path] = None,
        recursive: bool = True,
        include_hidden: bool = False
    ) -> List[FileMetadata]:
        """
        列出文件

        Args:
            directory: 目录路径
            recursive: 是否递归
            include_hidden: 是否包含隐藏文件

        Returns:
            文件列表
        """
        if directory is None:
            directory = self.base_dir

        files = []

        with self._index_lock:
            for file_path_str, metadata in self.file_index.items():
                file_path = Path(file_path_str)

                # 检查是否在指定目录下
                try:
                    if recursive:
                        file_path.relative_to(directory)
                    else:
                        if file_path.parent != directory:
                            continue
                except ValueError:
                    continue  # 不在指定目录下

                # 检查是否包含隐藏文件
                if not include_hidden and file_path.name.startswith('.'):
                    continue

                files.append(metadata)

        return files

    def cleanup_temp_files(self, older_than_hours: int = 24):
        """清理临时文件"""
        cutoff_time = datetime.now() - timedelta(hours=older_than_hours)

        for temp_file in self.temp_dir.rglob('*'):
            if temp_file.is_file():
                try:
                    file_time = datetime.fromtimestamp(temp_file.stat().st_mtime)
                    if file_time < cutoff_time:
                        temp_file.unlink()
                        self.logger.info(f"清理临时文件: {temp_file}")
                except Exception as e:
                    self.logger.warning(f"清理临时文件失败 {temp_file}: {e}")

    def get_storage_stats(self) -> Dict[str, Any]:
        """获取存储统计"""
        stats = {
            "total_files": len(self.file_index),
            "total_size": 0,
            "file_types": {},
            "largest_files": [],
            "oldest_files": [],
            "newest_files": []
        }

        files_by_size = []
        files_by_date = []

        with self._index_lock:
            for metadata in self.file_index.values():
                stats["total_size"] += metadata.size

                # 按文件类型统计
                file_type = metadata.file_type.value
                if file_type not in stats["file_types"]:
                    stats["file_types"][file_type] = {"count": 0, "size": 0}

                stats["file_types"][file_type]["count"] += 1
                stats["file_types"][file_type]["size"] += metadata.size

                files_by_size.append(metadata)
                files_by_date.append(metadata)

        # 最大文件
        files_by_size.sort(key=lambda x: x.size, reverse=True)
        stats["largest_files"] = [
            {"path": str(f.path), "size": f.size}
            for f in files_by_size[:5]
        ]

        # 最旧和最新文件
        files_by_date.sort(key=lambda x: x.modified_at)
        stats["oldest_files"] = [
            {"path": str(f.path), "modified_at": f.modified_at.isoformat()}
            for f in files_by_date[:5]
        ]

        files_by_date.reverse()
        stats["newest_files"] = [
            {"path": str(f.path), "modified_at": f.modified_at.isoformat()}
            for f in files_by_date[:5]
        ]

        return stats

    def verify_file_integrity(self, file_path: Path) -> bool:
        """验证文件完整性"""
        metadata = self.get_file_info(file_path)
        if not metadata:
            return False

        # 重新计算校验和
        current_checksum = self._calculate_checksum(file_path)

        return current_checksum == metadata.checksum

    def repair_file_index(self):
        """修复文件索引"""
        self.logger.info("开始修复文件索引...")

        # 重建索引
        self._build_file_index()

        # 验证索引中的文件是否仍然存在
        invalid_entries = []

        with self._index_lock:
            for file_path_str, metadata in self.file_index.items():
                if not Path(file_path_str).exists():
                    invalid_entries.append(file_path_str)

        # 移除无效条目
        for file_path_str in invalid_entries:
            del self.file_index[file_path_str]

        self.logger.info(f"文件索引修复完成 - 移除 {len(invalid_entries)} 个无效条目")

    def shutdown(self):
        """关闭文件管理器"""
        self.logger.info("正在关闭文件管理器...")

        # 停止文件监控
        if self.observer:
            self.observer.stop()
            self.observer.join()

        # 清理临时文件
        self.cleanup_temp_files()

        # 保存文件索引
        try:
            index_file = self.cache_dir / "file_index.json"
            index_data = {path: metadata.to_dict() for path, metadata in self.file_index.items()}

            with open(index_file, 'w', encoding='utf-8') as f:
                json.dump(index_data, f, ensure_ascii=False, indent=2, default=str)

            self.logger.info("文件索引已保存")
        except Exception as e:
            self.logger.error(f"保存文件索引失败: {e}")

        self.logger.info("文件管理器已关闭")


# ================================
# 导出所有类和函数
# ================================

__all__ = [
    # 枚举和数据类
    'FileType',
    'FileOperation',
    'CompressionType',
    'BackupStrategy',
    'FileStatus',
    'FileMetadata',
    'OperationResult',

    # 协议
    'ProgressCallback',

    # 核心组件
    'FileImporter',
    'FileExporter',
    'BackupManager',
    'CompressionManager',
    'FileManager',

    # 监控
    'FileChangeHandler',
]


if __name__ == "__main__":
    # 文件管理器测试
    print("=== AI智能减脂监控系统 - 文件管理器测试 ===")

    # 创建测试目录
    test_dir = Path("test_file_manager")
    test_dir.mkdir(exist_ok=True)

    try:
        # 初始化文件管理器
        fm = FileManager(base_dir=test_dir, enable_monitoring=False)

        # 测试文件创建
        test_file = test_dir / "test.txt"
        result = fm.create_file(test_file, "这是测试内容")
        print(f"文件创建: {'✓' if result.success else '✗'} {result.message}")

        # 测试文件读取
        content = fm.read_file(test_file)
        print(f"文件读取: {'✓' if content else '✗'} 内容长度: {len(content) if content else 0}")

        # 测试文件搜索
        search_results = fm.search_files("test")
        print(f"文件搜索: 找到 {len(search_results)} 个文件")

        # 测试存储统计
        stats = fm.get_storage_stats()
        print(f"存储统计: {stats['total_files']} 个文件, {stats['total_size']} 字节")

        # 清理
        fm.shutdown()
        shutil.rmtree(test_dir)

        print("文件管理器测试完成！")

    except Exception as e:
        print(f"测试失败: {e}")
        if test_dir.exists():
            shutil.rmtree(test_dir)