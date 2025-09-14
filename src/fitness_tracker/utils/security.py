"""
AI智能减脂监控系统 - 数据安全和隐私保护系统
文件位置: src/fitness_tracker/utils/security.py

功能特性:
- 高级数据加密解密系统
- 用户认证和会话管理
- 健康数据隐私保护
- 安全存储和传输
- 数据脱敏和匿名化
- 安全审计和日志记录
- 防御攻击和入侵检测
- GDPR/HIPAA合规性支持
- 密钥管理和轮换
- 安全配置验证
- 多因素认证支持
- 数据备份加密
"""

import os
import hmac
import hashlib
import secrets
import base64
import json
import time
import uuid
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Union, Tuple, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum, IntEnum
from pathlib import Path
import logging
from contextlib import contextmanager

# 第三方安全库
try:
    from cryptography.fernet import Fernet, MultiFernet
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa, padding
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.backends import default_backend
    import bcrypt
    import pyotp
    import qrcode
    from PIL import Image
except ImportError as e:
    print(f"Warning: Security dependencies not available: {e}")
    print("Install with: pip install cryptography bcrypt pyotp qrcode[pil]")

# 导入项目模块
try:
    from ..core.config import settings
    from ..core.constants import ValidationRules, SecurityConfig
    from ..core.exceptions import SecurityError, ValidationError
    from ..core.utils import StringUtils, DateTimeUtils
except ImportError:
    # 开发时的相对导入处理
    pass


# ================================
# 安全级别和配置枚举
# ================================

class SecurityLevel(IntEnum):
    """安全级别枚举"""
    LOW = 1        # 基础安全
    MEDIUM = 2     # 标准安全
    HIGH = 3       # 高安全
    CRITICAL = 4   # 关键安全


class EncryptionAlgorithm(Enum):
    """加密算法枚举"""
    AES_256_GCM = "aes_256_gcm"
    CHACHA20_POLY1305 = "chacha20_poly1305"
    FERNET = "fernet"
    RSA_4096 = "rsa_4096"


class HashAlgorithm(Enum):
    """哈希算法枚举"""
    BCRYPT = "bcrypt"
    SCRYPT = "scrypt"
    PBKDF2_SHA256 = "pbkdf2_sha256"
    ARGON2 = "argon2"


class DataClassification(Enum):
    """数据分类级别"""
    PUBLIC = "public"           # 公开数据
    INTERNAL = "internal"       # 内部数据
    CONFIDENTIAL = "confidential"  # 机密数据
    RESTRICTED = "restricted"   # 限制数据
    PII = "pii"                # 个人识别信息
    PHI = "phi"                # 健康信息


class AuditEventType(Enum):
    """审计事件类型"""
    LOGIN = "login"
    LOGOUT = "logout"
    DATA_ACCESS = "data_access"
    DATA_MODIFY = "data_modify"
    DATA_DELETE = "data_delete"
    EXPORT = "export"
    IMPORT = "import"
    CONFIG_CHANGE = "config_change"
    SECURITY_VIOLATION = "security_violation"
    SYSTEM_ERROR = "system_error"


# ================================
# 安全配置和数据结构
# ================================

@dataclass
class SecuritySettings:
    """安全设置配置"""
    # 加密设置
    encryption_algorithm: EncryptionAlgorithm = EncryptionAlgorithm.AES_256_GCM
    key_rotation_days: int = 90
    master_key_path: str = "master.key"

    # 哈希设置
    password_hash_algorithm: HashAlgorithm = HashAlgorithm.BCRYPT
    hash_rounds: int = 12
    salt_length: int = 32

    # 会话设置
    session_timeout_minutes: int = 480  # 8小时
    max_concurrent_sessions: int = 3
    session_encryption: bool = True

    # 认证设置
    enable_2fa: bool = True
    max_login_attempts: int = 5
    lockout_duration_minutes: int = 30
    password_expiry_days: int = 90

    # 审计设置
    enable_audit_logging: bool = True
    audit_retention_days: int = 365
    sensitive_data_logging: bool = False

    # 数据保护设置
    auto_data_masking: bool = True
    pii_encryption_required: bool = True
    phi_encryption_required: bool = True

    # 合规设置
    gdpr_compliance: bool = True
    hipaa_compliance: bool = True
    data_retention_days: int = 2555  # 7年


@dataclass
class UserSession:
    """用户会话信息"""
    session_id: str
    user_id: str
    created_at: datetime
    last_activity: datetime
    ip_address: str
    user_agent: str
    is_active: bool = True
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    two_factor_verified: bool = False

    def is_expired(self, timeout_minutes: int = 480) -> bool:
        """检查会话是否过期"""
        timeout = timedelta(minutes=timeout_minutes)
        return datetime.now(timezone.utc) - self.last_activity > timeout

    def update_activity(self):
        """更新最后活动时间"""
        self.last_activity = datetime.now(timezone.utc)


@dataclass
class AuditLog:
    """审计日志记录"""
    event_id: str
    event_type: AuditEventType
    user_id: Optional[str]
    session_id: Optional[str]
    timestamp: datetime
    ip_address: str
    user_agent: str
    resource: str
    action: str
    result: str  # success, failure, error
    details: Dict[str, Any] = field(default_factory=dict)
    risk_score: int = 0  # 0-100

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        return data


# ================================
# 高级加密管理器
# ================================

class AdvancedEncryptionManager:
    """高级加密管理器"""

    def __init__(self, config: SecuritySettings):
        self.config = config
        self.logger = logging.getLogger(__name__ + ".AdvancedEncryptionManager")
        self._master_key: Optional[bytes] = None
        self._encryption_keys: Dict[str, bytes] = {}
        self._key_rotation_schedule: Dict[str, datetime] = {}
        self._lock = threading.RLock()

        self._initialize_encryption()

    def _initialize_encryption(self):
        """初始化加密系统"""
        try:
            # 加载或生成主密钥
            self._master_key = self._load_or_create_master_key()

            # 初始化数据加密密钥
            self._initialize_data_keys()

            self.logger.info("加密系统初始化成功")

        except Exception as e:
            self.logger.error(f"加密系统初始化失败: {e}")
            raise SecurityError(f"Failed to initialize encryption: {e}")

    def _load_or_create_master_key(self) -> bytes:
        """加载或创建主密钥"""
        key_path = Path(self.config.master_key_path)

        if key_path.exists():
            try:
                with open(key_path, 'rb') as f:
                    encrypted_key = f.read()

                # 使用硬件特征和环境变量解密主密钥
                derived_key = self._derive_key_from_environment()
                f = Fernet(derived_key)
                master_key = f.decrypt(encrypted_key)

                self.logger.info("主密钥加载成功")
                return master_key

            except Exception as e:
                self.logger.error(f"主密钥加载失败: {e}")
                raise SecurityError("Failed to load master key")
        else:
            # 生成新的主密钥
            master_key = Fernet.generate_key()

            # 使用环境派生密钥加密主密钥
            derived_key = self._derive_key_from_environment()
            f = Fernet(derived_key)
            encrypted_key = f.encrypt(master_key)

            # 确保目录存在
            key_path.parent.mkdir(parents=True, exist_ok=True)

            # 保存加密的主密钥
            with open(key_path, 'wb') as f:
                f.write(encrypted_key)

            # 设置严格的文件权限
            os.chmod(key_path, 0o600)

            self.logger.info("新主密钥生成并保存成功")
            return master_key

    def _derive_key_from_environment(self) -> bytes:
        """从环境派生密钥"""
        # 获取系统特征
        import platform
        import psutil

        system_info = f"{platform.machine()}{platform.processor()}"

        # 获取MAC地址作为硬件指纹
        import uuid
        mac = uuid.getnode()

        # 结合环境变量
        env_secret = os.environ.get('FITNESS_TRACKER_SECRET', 'default_secret')

        # 创建种子
        seed = f"{system_info}{mac}{env_secret}".encode()

        # 使用PBKDF2派生密钥
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b'fitness_tracker_salt',
            iterations=100000,
            backend=default_backend()
        )

        key = base64.urlsafe_b64encode(kdf.derive(seed))
        return key

    def _initialize_data_keys(self):
        """初始化数据加密密钥"""
        # 为不同类型的数据生成不同的密钥
        data_types = [
            "personal_info", "health_metrics", "exercise_data",
            "nutrition_data", "ai_models", "session_data"
        ]

        for data_type in data_types:
            self._encryption_keys[data_type] = self._derive_data_key(data_type)
            self._key_rotation_schedule[data_type] = datetime.now() + timedelta(
                days=self.config.key_rotation_days
            )

    def _derive_data_key(self, data_type: str) -> bytes:
        """为特定数据类型派生密钥"""
        if not self._master_key:
            raise SecurityError("Master key not available")

        # 使用HKDF派生数据密钥
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF

        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=data_type.encode(),
            backend=default_backend()
        )

        return hkdf.derive(self._master_key)

    def encrypt_data(
        self,
        data: Union[str, bytes, Dict],
        data_type: str = "general",
        classification: DataClassification = DataClassification.CONFIDENTIAL
    ) -> bytes:
        """
        加密数据

        Args:
            data: 要加密的数据
            data_type: 数据类型
            classification: 数据分类

        Returns:
            加密后的数据
        """
        with self._lock:
            try:
                # 检查是否需要密钥轮换
                self._check_key_rotation(data_type)

                # 准备数据
                if isinstance(data, dict):
                    data_bytes = json.dumps(data, ensure_ascii=False).encode('utf-8')
                elif isinstance(data, str):
                    data_bytes = data.encode('utf-8')
                else:
                    data_bytes = data

                # 获取加密密钥
                encryption_key = self._encryption_keys.get(data_type)
                if not encryption_key:
                    encryption_key = self._derive_data_key(data_type)
                    self._encryption_keys[data_type] = encryption_key

                # 根据算法选择加密方式
                if self.config.encryption_algorithm == EncryptionAlgorithm.FERNET:
                    f = Fernet(base64.urlsafe_b64encode(encryption_key))
                    encrypted_data = f.encrypt(data_bytes)

                elif self.config.encryption_algorithm == EncryptionAlgorithm.AES_256_GCM:
                    encrypted_data = self._encrypt_aes_gcm(data_bytes, encryption_key)

                else:
                    raise SecurityError(f"不支持的加密算法: {self.config.encryption_algorithm}")

                # 添加元数据头
                metadata = {
                    "algorithm": self.config.encryption_algorithm.value,
                    "data_type": data_type,
                    "classification": classification.value,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "version": "1.0"
                }

                metadata_bytes = json.dumps(metadata).encode('utf-8')
                metadata_length = len(metadata_bytes).to_bytes(4, byteorder='big')

                return metadata_length + metadata_bytes + encrypted_data

            except Exception as e:
                self.logger.error(f"数据加密失败: {e}")
                raise SecurityError(f"Encryption failed: {e}")

    def decrypt_data(
        self,
        encrypted_data: bytes,
        expected_type: Optional[str] = None
    ) -> Union[str, bytes, Dict]:
        """
        解密数据

        Args:
            encrypted_data: 加密的数据
            expected_type: 期望的数据类型

        Returns:
            解密后的数据
        """
        with self._lock:
            try:
                # 解析元数据
                metadata_length = int.from_bytes(encrypted_data[:4], byteorder='big')
                metadata_bytes = encrypted_data[4:4+metadata_length]
                actual_encrypted_data = encrypted_data[4+metadata_length:]

                metadata = json.loads(metadata_bytes.decode('utf-8'))

                # 验证数据类型
                if expected_type and metadata.get("data_type") != expected_type:
                    raise SecurityError("Data type mismatch")

                # 获取解密密钥
                data_type = metadata.get("data_type", "general")
                encryption_key = self._encryption_keys.get(data_type)
                if not encryption_key:
                    encryption_key = self._derive_data_key(data_type)

                # 根据算法解密
                algorithm = metadata.get("algorithm")
                if algorithm == EncryptionAlgorithm.FERNET.value:
                    f = Fernet(base64.urlsafe_b64encode(encryption_key))
                    decrypted_data = f.decrypt(actual_encrypted_data)

                elif algorithm == EncryptionAlgorithm.AES_256_GCM.value:
                    decrypted_data = self._decrypt_aes_gcm(actual_encrypted_data, encryption_key)

                else:
                    raise SecurityError(f"不支持的解密算法: {algorithm}")

                # 尝试解析为JSON
                try:
                    return json.loads(decrypted_data.decode('utf-8'))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    return decrypted_data

            except Exception as e:
                self.logger.error(f"数据解密失败: {e}")
                raise SecurityError(f"Decryption failed: {e}")

    def _encrypt_aes_gcm(self, data: bytes, key: bytes) -> bytes:
        """AES-GCM加密"""
        # 生成随机IV
        iv = os.urandom(12)  # 96位IV for GCM

        # 创建加密器
        cipher = Cipher(
            algorithms.AES(key),
            modes.GCM(iv),
            backend=default_backend()
        )
        encryptor = cipher.encryptor()

        # 加密数据
        ciphertext = encryptor.update(data) + encryptor.finalize()

        # 返回 IV + 认证标签 + 密文
        return iv + encryptor.tag + ciphertext

    def _decrypt_aes_gcm(self, encrypted_data: bytes, key: bytes) -> bytes:
        """AES-GCM解密"""
        # 解析IV、标签和密文
        iv = encrypted_data[:12]
        tag = encrypted_data[12:28]
        ciphertext = encrypted_data[28:]

        # 创建解密器
        cipher = Cipher(
            algorithms.AES(key),
            modes.GCM(iv, tag),
            backend=default_backend()
        )
        decryptor = cipher.decryptor()

        # 解密数据
        return decryptor.update(ciphertext) + decryptor.finalize()

    def _check_key_rotation(self, data_type: str):
        """检查是否需要密钥轮换"""
        if data_type in self._key_rotation_schedule:
            if datetime.now() >= self._key_rotation_schedule[data_type]:
                self._rotate_key(data_type)

    def _rotate_key(self, data_type: str):
        """轮换指定类型的密钥"""
        try:
            # 生成新密钥
            new_key = self._derive_data_key(f"{data_type}_rotated_{int(time.time())}")

            # 更新密钥
            old_key = self._encryption_keys.get(data_type)
            self._encryption_keys[data_type] = new_key

            # 更新轮换计划
            self._key_rotation_schedule[data_type] = datetime.now() + timedelta(
                days=self.config.key_rotation_days
            )

            self.logger.info(f"密钥轮换完成: {data_type}")

            # TODO: 在实际应用中，需要重新加密使用旧密钥的数据

        except Exception as e:
            self.logger.error(f"密钥轮换失败 {data_type}: {e}")

    def get_encryption_status(self) -> Dict[str, Any]:
        """获取加密系统状态"""
        return {
            "algorithm": self.config.encryption_algorithm.value,
            "keys_count": len(self._encryption_keys),
            "next_rotation": min(self._key_rotation_schedule.values()) if self._key_rotation_schedule else None,
            "master_key_loaded": self._master_key is not None
        }


# ================================
# 密码和认证管理器
# ================================

class AuthenticationManager:
    """认证管理器"""

    def __init__(self, config: SecuritySettings):
        self.config = config
        self.logger = logging.getLogger(__name__ + ".AuthenticationManager")
        self._failed_attempts: Dict[str, List[datetime]] = {}
        self._locked_accounts: Dict[str, datetime] = {}
        self._lock = threading.RLock()

    def hash_password(self, password: str, salt: Optional[bytes] = None) -> Tuple[bytes, bytes]:
        """
        哈希密码

        Args:
            password: 明文密码
            salt: 盐值，如果为None则生成新的

        Returns:
            (哈希值, 盐值)
        """
        if salt is None:
            salt = secrets.token_bytes(self.config.salt_length)

        if self.config.password_hash_algorithm == HashAlgorithm.BCRYPT:
            # bcrypt内置盐值处理
            password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt(rounds=self.config.hash_rounds))
            return password_hash, salt

        elif self.config.password_hash_algorithm == HashAlgorithm.SCRYPT:
            kdf = Scrypt(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                n=2**14,  # CPU/内存成本参数
                r=8,
                p=1,
                backend=default_backend()
            )
            password_hash = kdf.derive(password.encode('utf-8'))
            return password_hash, salt

        elif self.config.password_hash_algorithm == HashAlgorithm.PBKDF2_SHA256:
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
                backend=default_backend()
            )
            password_hash = kdf.derive(password.encode('utf-8'))
            return password_hash, salt

        else:
            raise SecurityError(f"不支持的哈希算法: {self.config.password_hash_algorithm}")

    def verify_password(self, password: str, password_hash: bytes, salt: bytes = None) -> bool:
        """
        验证密码

        Args:
            password: 明文密码
            password_hash: 哈希值
            salt: 盐值

        Returns:
            密码是否正确
        """
        try:
            if self.config.password_hash_algorithm == HashAlgorithm.BCRYPT:
                return bcrypt.checkpw(password.encode('utf-8'), password_hash)

            else:
                # 重新计算哈希并比较
                computed_hash, _ = self.hash_password(password, salt)
                return hmac.compare_digest(computed_hash, password_hash)

        except Exception as e:
            self.logger.error(f"密码验证失败: {e}")
            return False

    def check_password_strength(self, password: str) -> Dict[str, Any]:
        """
        检查密码强度

        Args:
            password: 密码

        Returns:
            密码强度分析结果
        """
        result = {
            "score": 0,
            "strength": "weak",
            "issues": [],
            "suggestions": []
        }

        # 长度检查
        if len(password) >= 12:
            result["score"] += 2
        elif len(password) >= 8:
            result["score"] += 1
        else:
            result["issues"].append("密码长度不足8位")
            result["suggestions"].append("使用至少8位字符")

        # 字符类型检查
        has_lower = any(c.islower() for c in password)
        has_upper = any(c.isupper() for c in password)
        has_digit = any(c.isdigit() for c in password)
        has_special = any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password)

        char_types = sum([has_lower, has_upper, has_digit, has_special])
        result["score"] += char_types

        if not has_lower:
            result["issues"].append("缺少小写字母")
        if not has_upper:
            result["issues"].append("缺少大写字母")
        if not has_digit:
            result["issues"].append("缺少数字")
        if not has_special:
            result["issues"].append("缺少特殊字符")
            result["suggestions"].append("添加特殊字符如!@#$%等")

        # 常见密码检查
        common_passwords = [
            "password", "123456", "123456789", "qwerty", "abc123",
            "password123", "admin", "root", "user", "guest"
        ]

        if password.lower() in common_passwords:
            result["score"] = 0
            result["issues"].append("使用了常见密码")
            result["suggestions"].append("避免使用常见密码")

        # 重复字符检查
        if len(set(password)) < len(password) * 0.6:
            result["score"] -= 1
            result["issues"].append("重复字符过多")

        # 确定强度等级
        if result["score"] >= 7:
            result["strength"] = "strong"
        elif result["score"] >= 5:
            result["strength"] = "medium"
        elif result["score"] >= 3:
            result["strength"] = "weak"
        else:
            result["strength"] = "very_weak"

        return result

    def is_account_locked(self, username: str) -> bool:
        """检查账户是否被锁定"""
        with self._lock:
            if username in self._locked_accounts:
                lockout_time = self._locked_accounts[username]
                if datetime.now() - lockout_time < timedelta(minutes=self.config.lockout_duration_minutes):
                    return True
                else:
                    # 锁定期已过，移除锁定
                    del self._locked_accounts[username]
                    if username in self._failed_attempts:
                        del self._failed_attempts[username]

            return False

    def record_failed_login(self, username: str):
        """记录登录失败"""
        with self._lock:
            now = datetime.now()

            if username not in self._failed_attempts:
                self._failed_attempts[username] = []

            # 添加失败记录
            self._failed_attempts[username].append(now)

            # 清理1小时前的记录
            cutoff_time = now - timedelta(hours=1)
            self._failed_attempts[username] = [
                attempt for attempt in self._failed_attempts[username]
                if attempt > cutoff_time
            ]

            # 检查是否需要锁定账户
            if len(self._failed_attempts[username]) >= self.config.max_login_attempts:
                self._locked_accounts[username] = now
                self.logger.warning(f"账户锁定: {username}")

    def clear_failed_attempts(self, username: str):
        """清除失败登录记录"""
        with self._lock:
            if username in self._failed_attempts:
                del self._failed_attempts[username]
            if username in self._locked_accounts:
                del self._locked_accounts[username]

    def generate_2fa_secret(self, username: str) -> Tuple[str, str]:
        """
        生成2FA密钥

        Args:
            username: 用户名

        Returns:
            (密钥, QR码URL)
        """
        secret = pyotp.random_base32()

        # 生成QR码URL
        totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            username,
            issuer_name="AI智能减脂监控系统"
        )

        return secret, totp_uri

    def verify_2fa_token(self, secret: str, token: str, window: int = 1) -> bool:
        """
        验证2FA令牌

        Args:
            secret: 2FA密钥
            token: 用户输入的令牌
            window: 时间窗口（允许前后几个时间段的令牌）

        Returns:
            令牌是否有效
        """
        try:
            totp = pyotp.TOTP(secret)
            return totp.verify(token, valid_window=window)
        except Exception as e:
            self.logger.error(f"2FA验证失败: {e}")
            return False

    def generate_2fa_qr_code(self, totp_uri: str, output_path: str):
        """
        生成2FA二维码图片

        Args:
            totp_uri: TOTP URI
            output_path: 输出文件路径
        """
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(totp_uri)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")
            img.save(output_path)

        except Exception as e:
            self.logger.error(f"2FA二维码生成失败: {e}")
            raise SecurityError(f"Failed to generate 2FA QR code: {e}")


# ================================
# 会话管理器
# ================================

class SessionManager:
    """会话管理器"""

    def __init__(self, config: SecuritySettings, encryption_manager: AdvancedEncryptionManager):
        self.config = config
        self.encryption_manager = encryption_manager
        self.logger = logging.getLogger(__name__ + ".SessionManager")
        self._sessions: Dict[str, UserSession] = {}
        self._user_sessions: Dict[str, List[str]] = {}  # user_id -> session_ids
        self._lock = threading.RLock()

        # 启动会话清理定时器
        self._start_cleanup_timer()

    def create_session(
        self,
        user_id: str,
        ip_address: str,
        user_agent: str,
        security_level: SecurityLevel = SecurityLevel.MEDIUM
    ) -> UserSession:
        """
        创建新会话

        Args:
            user_id: 用户ID
            ip_address: IP地址
            user_agent: 用户代理
            security_level: 安全级别

        Returns:
            用户会话对象
        """
        with self._lock:
            # 检查并发会话限制
            user_session_ids = self._user_sessions.get(user_id, [])
            active_sessions = [
                sid for sid in user_session_ids
                if sid in self._sessions and self._sessions[sid].is_active
            ]

            if len(active_sessions) >= self.config.max_concurrent_sessions:
                # 移除最旧的会话
                oldest_session_id = min(
                    active_sessions,
                    key=lambda sid: self._sessions[sid].created_at
                )
                self.invalidate_session(oldest_session_id)

            # 创建新会话
            session_id = self._generate_session_id()
            now = datetime.now(timezone.utc)

            session = UserSession(
                session_id=session_id,
                user_id=user_id,
                created_at=now,
                last_activity=now,
                ip_address=ip_address,
                user_agent=user_agent,
                security_level=security_level
            )

            # 存储会话
            self._sessions[session_id] = session

            if user_id not in self._user_sessions:
                self._user_sessions[user_id] = []
            self._user_sessions[user_id].append(session_id)

            self.logger.info(f"会话创建成功: {session_id} for user {user_id}")
            return session

    def get_session(self, session_id: str) -> Optional[UserSession]:
        """获取会话"""
        with self._lock:
            session = self._sessions.get(session_id)
            if session and session.is_active:
                # 检查会话是否过期
                if session.is_expired(self.config.session_timeout_minutes):
                    self.invalidate_session(session_id)
                    return None

                # 更新最后活动时间
                session.update_activity()
                return session

            return None

    def validate_session(
        self,
        session_id: str,
        ip_address: str = None,
        user_agent: str = None
    ) -> bool:
        """
        验证会话

        Args:
            session_id: 会话ID
            ip_address: IP地址（可选验证）
            user_agent: 用户代理（可选验证）

        Returns:
            会话是否有效
        """
        session = self.get_session(session_id)
        if not session:
            return False

        # IP地址验证（可选）
        if ip_address and session.ip_address != ip_address:
            self.logger.warning(f"会话IP地址不匹配: {session_id}")
            # 对于高安全级别，IP变化时使会话无效
            if session.security_level >= SecurityLevel.HIGH:
                self.invalidate_session(session_id)
                return False

        # 用户代理验证（可选）
        if user_agent and session.user_agent != user_agent:
            self.logger.warning(f"会话用户代理不匹配: {session_id}")
            # 对于关键安全级别，用户代理变化时使会话无效
            if session.security_level >= SecurityLevel.CRITICAL:
                self.invalidate_session(session_id)
                return False

        return True

    def invalidate_session(self, session_id: str):
        """使会话无效"""
        with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                session.is_active = False

                # 从用户会话列表中移除
                user_id = session.user_id
                if user_id in self._user_sessions:
                    self._user_sessions[user_id] = [
                        sid for sid in self._user_sessions[user_id]
                        if sid != session_id
                    ]

                self.logger.info(f"会话已失效: {session_id}")

    def invalidate_user_sessions(self, user_id: str):
        """使用户的所有会话无效"""
        with self._lock:
            session_ids = self._user_sessions.get(user_id, []).copy()
            for session_id in session_ids:
                self.invalidate_session(session_id)

    def _generate_session_id(self) -> str:
        """生成安全的会话ID"""
        # 使用加密安全的随机数生成器
        random_bytes = secrets.token_bytes(32)
        timestamp = str(int(time.time())).encode()

        # 结合时间戳和随机数
        combined = random_bytes + timestamp

        # 使用SHA-256哈希
        hash_obj = hashlib.sha256(combined)

        # 返回Base64编码的哈希值
        return base64.urlsafe_b64encode(hash_obj.digest()).decode('ascii').rstrip('=')

    def _start_cleanup_timer(self):
        """启动会话清理定时器"""
        def cleanup_expired_sessions():
            try:
                with self._lock:
                    current_time = datetime.now(timezone.utc)
                    expired_sessions = []

                    for session_id, session in self._sessions.items():
                        if (session.is_expired(self.config.session_timeout_minutes) or
                            not session.is_active):
                            expired_sessions.append(session_id)

                    for session_id in expired_sessions:
                        self.invalidate_session(session_id)
                        del self._sessions[session_id]

                    if expired_sessions:
                        self.logger.info(f"清理过期会话: {len(expired_sessions)}个")

            except Exception as e:
                self.logger.error(f"会话清理失败: {e}")

            # 每5分钟清理一次
            timer = threading.Timer(300, cleanup_expired_sessions)
            timer.daemon = True
            timer.start()

        # 立即启动第一次清理
        cleanup_expired_sessions()

    def get_session_stats(self) -> Dict[str, Any]:
        """获取会话统计信息"""
        with self._lock:
            active_sessions = [s for s in self._sessions.values() if s.is_active]

            return {
                "total_sessions": len(self._sessions),
                "active_sessions": len(active_sessions),
                "unique_users": len(set(s.user_id for s in active_sessions)),
                "security_levels": {
                    level.name: len([s for s in active_sessions if s.security_level == level])
                    for level in SecurityLevel
                },
                "oldest_session": min([s.created_at for s in active_sessions]) if active_sessions else None
            }


# ================================
# 数据脱敏和匿名化工具
# ================================

class DataPrivacyManager:
    """数据隐私管理器"""

    def __init__(self, config: SecuritySettings):
        self.config = config
        self.logger = logging.getLogger(__name__ + ".DataPrivacyManager")

        # PII字段映射
        self.pii_fields = {
            "name", "email", "phone", "address", "id_number",
            "social_security", "passport", "username", "full_name"
        }

        # PHI字段映射（健康信息）
        self.phi_fields = {
            "weight", "height", "blood_pressure", "heart_rate",
            "body_fat", "medical_history", "medications", "allergies",
            "diagnosis", "treatment", "health_conditions"
        }

    def mask_sensitive_data(
        self,
        data: Union[str, Dict, List],
        data_classification: DataClassification = DataClassification.CONFIDENTIAL,
        mask_ratio: float = 0.7
    ) -> Union[str, Dict, List]:
        """
        脱敏敏感数据

        Args:
            data: 要脱敏的数据
            data_classification: 数据分类
            mask_ratio: 脱敏比例

        Returns:
            脱敏后的数据
        """
        if isinstance(data, str):
            return self._mask_string(data, mask_ratio)

        elif isinstance(data, dict):
            return self._mask_dict(data, data_classification, mask_ratio)

        elif isinstance(data, list):
            return [self.mask_sensitive_data(item, data_classification, mask_ratio) for item in data]

        else:
            return data

    def _mask_string(self, text: str, mask_ratio: float = 0.7) -> str:
        """脱敏字符串"""
        if len(text) <= 2:
            return "*" * len(text)

        visible_chars = max(1, int(len(text) * (1 - mask_ratio)))
        mask_chars = len(text) - visible_chars

        # 保留开头和结尾的部分字符
        if visible_chars >= 2:
            prefix_chars = visible_chars // 2
            suffix_chars = visible_chars - prefix_chars
            return text[:prefix_chars] + "*" * mask_chars + text[-suffix_chars:]
        else:
            return text[0] + "*" * mask_chars

    def _mask_dict(
        self,
        data: Dict,
        data_classification: DataClassification,
        mask_ratio: float
    ) -> Dict:
        """脱敏字典数据"""
        masked_data = {}

        for key, value in data.items():
            key_lower = key.lower()

            # 检查是否为敏感字段
            is_pii = any(pii_field in key_lower for pii_field in self.pii_fields)
            is_phi = any(phi_field in key_lower for phi_field in self.phi_fields)

            should_mask = False

            if data_classification == DataClassification.PII and is_pii:
                should_mask = True
            elif data_classification == DataClassification.PHI and (is_pii or is_phi):
                should_mask = True
            elif data_classification in [DataClassification.CONFIDENTIAL, DataClassification.RESTRICTED]:
                should_mask = is_pii or is_phi

            if should_mask and isinstance(value, (str, int, float)):
                masked_data[key] = self._mask_string(str(value), mask_ratio)
            elif isinstance(value, (dict, list)):
                masked_data[key] = self.mask_sensitive_data(value, data_classification, mask_ratio)
            else:
                masked_data[key] = value

        return masked_data

    def anonymize_health_data(self, health_data: Dict) -> Dict:
        """
        匿名化健康数据

        Args:
            health_data: 健康数据

        Returns:
            匿名化后的数据
        """
        anonymized = health_data.copy()

        # 移除直接标识符
        identifier_fields = ["user_id", "name", "email", "phone", "address"]
        for field in identifier_fields:
            if field in anonymized:
                del anonymized[field]

        # 生成匿名标识符
        if "user_id" in health_data:
            anonymized["anonymous_id"] = self._generate_anonymous_id(health_data["user_id"])

        # 数值范围化（减少精度以保护隐私）
        numeric_fields = ["weight", "height", "age"]
        for field in numeric_fields:
            if field in anonymized and isinstance(anonymized[field], (int, float)):
                anonymized[field] = self._round_to_range(anonymized[field], field)

        # 时间精度降低
        if "timestamp" in anonymized:
            # 降低到天级别精度
            if isinstance(anonymized["timestamp"], datetime):
                anonymized["timestamp"] = anonymized["timestamp"].date()

        return anonymized

    def _generate_anonymous_id(self, user_id: str) -> str:
        """生成匿名标识符"""
        # 使用一致的哈希，同一用户始终生成相同的匿名ID
        hash_obj = hashlib.sha256(f"anonymous_{user_id}".encode())
        return base64.urlsafe_b64encode(hash_obj.digest()[:16]).decode('ascii').rstrip('=')

    def _round_to_range(self, value: Union[int, float], field_type: str) -> Union[int, float]:
        """将数值舍入到范围"""
        if field_type == "weight":
            # 体重舍入到5kg范围
            return round(value / 5) * 5
        elif field_type == "height":
            # 身高舍入到5cm范围
            return round(value / 5) * 5
        elif field_type == "age":
            # 年龄舍入到5岁范围
            return round(value / 5) * 5
        else:
            return value

    def check_data_retention_compliance(self, data_timestamp: datetime) -> Dict[str, Any]:
        """
        检查数据保留合规性

        Args:
            data_timestamp: 数据时间戳

        Returns:
            合规性检查结果
        """
        now = datetime.now(timezone.utc)
        if data_timestamp.tzinfo is None:
            data_timestamp = data_timestamp.replace(tzinfo=timezone.utc)

        days_old = (now - data_timestamp).days
        retention_days = self.config.data_retention_days

        return {
            "days_old": days_old,
            "retention_limit": retention_days,
            "should_delete": days_old > retention_days,
            "days_until_deletion": max(0, retention_days - days_old),
            "compliance_status": "compliant" if days_old <= retention_days else "violation"
        }


# ================================
# 安全审计管理器
# ================================

class SecurityAuditManager:
    """安全审计管理器"""

    def __init__(self, config: SecuritySettings, encryption_manager: AdvancedEncryptionManager):
        self.config = config
        self.encryption_manager = encryption_manager
        self.logger = logging.getLogger(__name__ + ".SecurityAuditManager")
        self._audit_logs: List[AuditLog] = []
        self._lock = threading.RLock()

        # 高风险活动检测规则
        self.high_risk_patterns = {
            "rapid_login_attempts": {"threshold": 10, "window_minutes": 5},
            "bulk_data_access": {"threshold": 100, "window_minutes": 10},
            "unusual_hours": {"start_hour": 2, "end_hour": 6},
            "multiple_failed_exports": {"threshold": 3, "window_minutes": 15},
        }

    def log_event(
        self,
        event_type: AuditEventType,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        ip_address: str = "unknown",
        user_agent: str = "unknown",
        resource: str = "",
        action: str = "",
        result: str = "success",
        details: Optional[Dict[str, Any]] = None
    ) -> AuditLog:
        """
        记录审计事件

        Args:
            event_type: 事件类型
            user_id: 用户ID
            session_id: 会话ID
            ip_address: IP地址
            user_agent: 用户代理
            resource: 资源名称
            action: 操作名称
            result: 操作结果
            details: 详细信息

        Returns:
            审计日志记录
        """
        with self._lock:
            # 创建审计日志
            audit_log = AuditLog(
                event_id=str(uuid.uuid4()),
                event_type=event_type,
                user_id=user_id,
                session_id=session_id,
                timestamp=datetime.now(timezone.utc),
                ip_address=ip_address,
                user_agent=user_agent,
                resource=resource,
                action=action,
                result=result,
                details=details or {}
            )

            # 计算风险评分
            audit_log.risk_score = self._calculate_risk_score(audit_log)

            # 存储日志
            self._audit_logs.append(audit_log)

            # 检测可疑活动
            if audit_log.risk_score > 70:
                self._handle_high_risk_event(audit_log)

            # 记录到系统日志
            log_level = logging.WARNING if audit_log.risk_score > 50 else logging.INFO
            self.logger.log(
                log_level,
                f"审计事件: {event_type.value} - 用户: {user_id} - 风险: {audit_log.risk_score}"
            )

            # 如果启用，保存到文件
            if self.config.enable_audit_logging:
                self._save_audit_log(audit_log)

            return audit_log

    def _calculate_risk_score(self, audit_log: AuditLog) -> int:
        """计算事件风险评分（0-100）"""
        score = 0

        # 基础事件类型风险
        event_risk_scores = {
            AuditEventType.LOGIN: 10,
            AuditEventType.LOGOUT: 5,
            AuditEventType.DATA_ACCESS: 20,
            AuditEventType.DATA_MODIFY: 30,
            AuditEventType.DATA_DELETE: 50,
            AuditEventType.EXPORT: 40,
            AuditEventType.IMPORT: 35,
            AuditEventType.CONFIG_CHANGE: 45,
            AuditEventType.SECURITY_VIOLATION: 80,
            AuditEventType.SYSTEM_ERROR: 25,
        }

        score += event_risk_scores.get(audit_log.event_type, 10)

        # 失败操作增加风险
        if audit_log.result in ["failure", "error"]:
            score += 20

        # 非工作时间操作
        hour = audit_log.timestamp.hour
        if 2 <= hour <= 6:  # 凌晨2-6点
            score += 15

        # 检查近期活动模式
        recent_events = self._get_recent_events(audit_log.user_id, minutes=5)

        # 快速重复操作
        same_type_events = [e for e in recent_events if e.event_type == audit_log.event_type]
        if len(same_type_events) > 5:
            score += 25

        # 多次失败操作
        failed_events = [e for e in recent_events if e.result in ["failure", "error"]]
        if len(failed_events) > 3:
            score += 30

        # IP地址变化
        if audit_log.user_id:
            different_ips = set(e.ip_address for e in recent_events if e.user_id == audit_log.user_id)
            if len(different_ips) > 2:
                score += 20

        return min(score, 100)  # 限制最大值为100

    def _get_recent_events(self, user_id: Optional[str], minutes: int = 10) -> List[AuditLog]:
        """获取指定时间内的近期事件"""
        if not user_id:
            return []

        cutoff_time = datetime.now(timezone.utc) - timedelta(minutes=minutes)

        return [
            log for log in self._audit_logs
            if (log.user_id == user_id and
                log.timestamp >= cutoff_time)
        ]

    def _handle_high_risk_event(self, audit_log: AuditLog):
        """处理高风险事件"""
        self.logger.warning(
            f"检测到高风险事件: {audit_log.event_type.value} - "
            f"用户: {audit_log.user_id} - 风险评分: {audit_log.risk_score}"
        )

        # 可以在这里实现自动响应机制
        # 例如：临时锁定账户、发送警报、增强监控等

        # 记录安全违规事件
        if audit_log.risk_score > 90:
            self.log_event(
                event_type=AuditEventType.SECURITY_VIOLATION,
                user_id=audit_log.user_id,
                session_id=audit_log.session_id,
                ip_address=audit_log.ip_address,
                user_agent=audit_log.user_agent,
                resource="security_monitor",
                action="high_risk_detection",
                result="alert",
                details={
                    "original_event": audit_log.event_id,
                    "risk_score": audit_log.risk_score,
                    "automatic_response": "alert_generated"
                }
            )

    def _save_audit_log(self, audit_log: AuditLog):
        """保存审计日志到文件"""
        try:
            # 构建日志文件路径
            log_dir = Path("data/logs/audit")
            log_dir.mkdir(parents=True, exist_ok=True)

            log_file = log_dir / f"audit_{audit_log.timestamp.strftime('%Y%m%d')}.log"

            # 准备日志条目
            log_entry = json.dumps(audit_log.to_dict(), ensure_ascii=False, separators=(',', ':'))

            # 如果配置了加密，加密日志内容
            if self.config.enable_audit_logging:
                log_entry = self.encryption_manager.encrypt_data(
                    log_entry,
                    data_type="audit_log",
                    classification=DataClassification.CONFIDENTIAL
                )
                log_entry = base64.b64encode(log_entry).decode('ascii')

            # 写入文件
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry + '\n')

        except Exception as e:
            self.logger.error(f"审计日志保存失败: {e}")

    def get_audit_summary(self, days: int = 7) -> Dict[str, Any]:
        """
        获取审计摘要

        Args:
            days: 统计天数

        Returns:
            审计摘要信息
        """
        cutoff_time = datetime.now(timezone.utc) - timedelta(days=days)
        recent_logs = [log for log in self._audit_logs if log.timestamp >= cutoff_time]

        # 事件类型统计
        event_type_counts = {}
        for log in recent_logs:
            event_type_counts[log.event_type.value] = event_type_counts.get(log.event_type.value, 0) + 1

        # 用户活动统计
        user_activity = {}
        for log in recent_logs:
            if log.user_id:
                user_activity[log.user_id] = user_activity.get(log.user_id, 0) + 1

        # 风险事件统计
        high_risk_events = [log for log in recent_logs if log.risk_score > 70]

        # 失败操作统计
        failed_operations = [log for log in recent_logs if log.result in ["failure", "error"]]

        return {
            "period_days": days,
            "total_events": len(recent_logs),
            "event_type_distribution": event_type_counts,
            "top_active_users": sorted(user_activity.items(), key=lambda x: x[1], reverse=True)[:10],
            "high_risk_events": len(high_risk_events),
            "failed_operations": len(failed_operations),
            "average_risk_score": sum(log.risk_score for log in recent_logs) / len(recent_logs) if recent_logs else 0,
            "unique_users": len(set(log.user_id for log in recent_logs if log.user_id)),
            "unique_ips": len(set(log.ip_address for log in recent_logs))
        }

    def search_audit_logs(
        self,
        user_id: Optional[str] = None,
        event_type: Optional[AuditEventType] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        min_risk_score: Optional[int] = None,
        limit: int = 100
    ) -> List[AuditLog]:
        """
        搜索审计日志

        Args:
            user_id: 用户ID过滤
            event_type: 事件类型过滤
            start_time: 开始时间
            end_time: 结束时间
            min_risk_score: 最小风险评分
            limit: 返回结果限制

        Returns:
            匹配的审计日志列表
        """
        results = []

        for log in self._audit_logs:
            # 用户ID过滤
            if user_id and log.user_id != user_id:
                continue

            # 事件类型过滤
            if event_type and log.event_type != event_type:
                continue

            # 时间范围过滤
            if start_time and log.timestamp < start_time:
                continue

            if end_time and log.timestamp > end_time:
                continue

            # 风险评分过滤
            if min_risk_score and log.risk_score < min_risk_score:
                continue

            results.append(log)

            # 限制结果数量
            if len(results) >= limit:
                break

        # 按时间倒序排列
        results.sort(key=lambda x: x.timestamp, reverse=True)

        return results


# ================================
# 主安全管理器
# ================================

class SecurityManager:
    """主安全管理器 - 统一安全功能入口"""

    def __init__(self, config: Optional[SecuritySettings] = None):
        self.config = config or SecuritySettings()
        self.logger = logging.getLogger(__name__ + ".SecurityManager")

        # 初始化子模块
        self.encryption = AdvancedEncryptionManager(self.config)
        self.authentication = AuthenticationManager(self.config)
        self.sessions = SessionManager(self.config, self.encryption)
        self.privacy = DataPrivacyManager(self.config)
        self.audit = SecurityAuditManager(self.config, self.encryption)

        self.logger.info("安全管理器初始化完成")

    @contextmanager
    def secure_operation(
        self,
        operation_name: str,
        user_id: str = None,
        session_id: str = None,
        ip_address: str = "unknown",
        user_agent: str = "unknown"
    ):
        """
        安全操作上下文管理器

        Args:
            operation_name: 操作名称
            user_id: 用户ID
            session_id: 会话ID
            ip_address: IP地址
            user_agent: 用户代理
        """
        start_time = time.time()

        # 记录操作开始
        self.audit.log_event(
            event_type=AuditEventType.DATA_ACCESS,
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            user_agent=user_agent,
            resource=operation_name,
            action="start",
            result="success"
        )

        try:
            yield

            # 记录操作成功
            duration = time.time() - start_time
            self.audit.log_event(
                event_type=AuditEventType.DATA_ACCESS,
                user_id=user_id,
                session_id=session_id,
                ip_address=ip_address,
                user_agent=user_agent,
                resource=operation_name,
                action="complete",
                result="success",
                details={"duration_seconds": round(duration, 3)}
            )

        except Exception as e:
            # 记录操作失败
            duration = time.time() - start_time
            self.audit.log_event(
                event_type=AuditEventType.DATA_ACCESS,
                user_id=user_id,
                session_id=session_id,
                ip_address=ip_address,
                user_agent=user_agent,
                resource=operation_name,
                action="error",
                result="failure",
                details={
                    "duration_seconds": round(duration, 3),
                    "error": str(e),
                    "error_type": type(e).__name__
                }
            )
            raise

    def get_security_status(self) -> Dict[str, Any]:
        """获取完整的安全状态"""
        return {
            "encryption": self.encryption.get_encryption_status(),
            "sessions": self.sessions.get_session_stats(),
            "audit_summary": self.audit.get_audit_summary(days=1),
            "config": {
                "encryption_algorithm": self.config.encryption_algorithm.value,
                "2fa_enabled": self.config.enable_2fa,
                "audit_logging": self.config.enable_audit_logging,
                "gdpr_compliance": self.config.gdpr_compliance,
                "hipaa_compliance": self.config.hipaa_compliance
            }
        }

    def perform_security_health_check(self) -> Dict[str, Any]:
        """执行安全健康检查"""
        health_report = {
            "overall_status": "healthy",
            "checks": {},
            "recommendations": [],
            "warnings": [],
            "errors": []
        }

        # 检查加密状态
        encryption_status = self.encryption.get_encryption_status()
        if encryption_status["master_key_loaded"]:
            health_report["checks"]["encryption"] = "pass"
        else:
            health_report["checks"]["encryption"] = "fail"
            health_report["errors"].append("主密钥未加载")
            health_report["overall_status"] = "critical"

        # 检查会话管理
        session_stats = self.sessions.get_session_stats()
        if session_stats["active_sessions"] < 100:  # 示例阈值
            health_report["checks"]["sessions"] = "pass"
        else:
            health_report["checks"]["sessions"] = "warning"
            health_report["warnings"].append("活跃会话数量较高")

        # 检查审计日志
        audit_summary = self.audit.get_audit_summary(days=1)
        if audit_summary["high_risk_events"] == 0:
            health_report["checks"]["audit"] = "pass"
        else:
            health_report["checks"]["audit"] = "warning"
            health_report["warnings"].append(f"发现{audit_summary['high_risk_events']}个高风险事件")

        # 生成建议
        if not self.config.enable_2fa:
            health_report["recommendations"].append("建议启用双因素认证")

        if self.config.session_timeout_minutes > 480:
            health_report["recommendations"].append("会话超时时间过长，建议缩短")

        return health_report


# ================================
# 导出接口
# ================================

__all__ = [
    # 枚举和配置
    "SecurityLevel",
    "EncryptionAlgorithm",
    "HashAlgorithm",
    "DataClassification",
    "AuditEventType",
    "SecuritySettings",

    # 数据结构
    "UserSession",
    "AuditLog",

    # 核心管理器
    "SecurityManager",
    "AdvancedEncryptionManager",
    "AuthenticationManager",
    "SessionManager",
    "DataPrivacyManager",
    "SecurityAuditManager",
]


if __name__ == "__main__":
    # 安全系统测试
    print("=== AI智能减脂监控系统 - 安全模块测试 ===")

    # 创建安全配置
    config = SecuritySettings(
        enable_2fa=True,
        enable_audit_logging=True,
        gdpr_compliance=True,
        hipaa_compliance=True
    )

    # 初始化安全管理器
    security_manager = SecurityManager(config)

    print("✓ 安全管理器初始化成功")

    # 测试加密功能
    test_data = {"weight": 70.5, "height": 175, "age": 25}
    encrypted = security_manager.encryption.encrypt_data(
        test_data,
        data_type="health_metrics",
        classification=DataClassification.PHI
    )

    decrypted = security_manager.encryption.decrypt_data(encrypted, "health_metrics")
    print(f"✓ 加密解密测试成功: {decrypted}")

    # 测试密码哈希
    password = "SecurePassword123!"
    password_hash, salt = security_manager.authentication.hash_password(password)
    is_valid = security_manager.authentication.verify_password(password, password_hash, salt)
    print(f"✓ 密码哈希验证测试: {'通过' if is_valid else '失败'}")

    # 测试会话管理
    session = security_manager.sessions.create_session(
        user_id="test_user",
        ip_address="127.0.0.1",
        user_agent="Test Agent"
    )
    print(f"✓ 会话创建成功: {session.session_id[:8]}...")

    # 测试审计日志
    security_manager.audit.log_event(
        event_type=AuditEventType.LOGIN,
        user_id="test_user",
        session_id=session.session_id,
        ip_address="127.0.0.1",
        action="login_test",
        result="success"
    )
    print("✓ 审计日志记录成功")

    # 测试数据脱敏
    sensitive_data = {
        "name": "张三",
        "email": "zhangsan@example.com",
        "weight": 70.5,
        "phone": "13812345678"
    }

    masked_data = security_manager.privacy.mask_sensitive_data(
        sensitive_data,
        DataClassification.PII
    )
    print(f"✓ 数据脱敏测试: {masked_data}")

    # 安全状态检查
    status = security_manager.get_security_status()
    print(f"✓ 安全状态检查完成")

    # 健康检查
    health = security_manager.perform_security_health_check()
    print(f"✓ 安全健康检查: {health['overall_status']}")

    print("\n所有安全功能测试完成！")