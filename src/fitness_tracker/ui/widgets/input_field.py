"""
AI智能减脂监控系统 - 苹果风格输入框组件
文件位置: src/fitness_tracker/ui/widgets/input_field.py

功能特性:
- 完整的苹果风格输入框组件系统
- 多种输入类型支持（文本、数字、日期、选择等）
- 实时数据验证和格式化
- 优雅的错误提示和成功状态
- 自动完成和智能建议
- 清除按钮和快捷操作
- 动画过渡效果
- 键盘导航和可访问性
- 与健身数据验证规则深度集成
- 响应式布局和自适应设计
"""

import sys
import re
import math
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional, Union, Callable, Set
from enum import Enum
from decimal import Decimal, InvalidOperation

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel,
    QCompleter, QComboBox, QSpinBox, QDoubleSpinBox,
    QDateEdit, QTimeEdit, QTextEdit, QPushButton, QFrame,
    QGraphicsOpacityEffect, QListWidget, QListWidgetItem,
    QScrollArea, QApplication, QSizePolicy, QSpacerItem
)
from PyQt6.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect,
    QSize, QPoint, pyqtSignal, QRegularExpression, QDate,
    QStringListModel, QAbstractAnimation, QParallelAnimationGroup,
    QSequentialAnimationGroup, QVariantAnimation, QThread
)
from PyQt6.QtGui import (
    QFont, QFontMetrics, QPalette, QColor, QPainter, QPaintEvent,
    QResizeEvent, QFocusEvent, QKeyEvent, QMouseEvent, QEnterEvent,
    QValidator, QRegularExpressionValidator, QIntValidator,
    QDoubleValidator, QPen, QBrush, QPixmap, QIcon, QTextCursor,
    QTextDocument, QSyntaxHighlighter
)

# 导入项目模块
try:
    from ...core import (
        ValidationRules, ValidationError, InvalidWeightError,
        InvalidHeightError, InvalidAgeError, InvalidBodyFatError,
        InvalidCalorieError, FitnessCalculator, DataFormatter,
        StringUtils, settings
    )
    from ..styles import AppleColors, AppleFonts, get_color, get_font
except ImportError:
    # 开发时的模拟导入
    print("Warning: Could not import core modules, using fallbacks")

    class ValidationRules:
        WEIGHT_MIN_KG = 30.0
        WEIGHT_MAX_KG = 300.0
        HEIGHT_MIN_CM = 100.0
        HEIGHT_MAX_CM = 250.0
        AGE_MIN = 16
        AGE_MAX = 100
        BODY_FAT_MIN = 3.0
        BODY_FAT_MAX = 50.0
        CALORIES_MIN = 500
        CALORIES_MAX = 8000


class InputFieldType(Enum):
    """输入框类型枚举"""
    TEXT = "text"                    # 普通文本
    PASSWORD = "password"            # 密码
    EMAIL = "email"                  # 邮箱
    NUMBER = "number"                # 普通数字
    INTEGER = "integer"              # 整数
    DECIMAL = "decimal"              # 小数
    WEIGHT = "weight"                # 体重
    HEIGHT = "height"                # 身高
    AGE = "age"                      # 年龄
    BODY_FAT = "body_fat"           # 体脂率
    CALORIES = "calories"            # 热量
    DURATION = "duration"            # 时长
    DATE = "date"                    # 日期
    TIME = "time"                    # 时间
    PHONE = "phone"                  # 电话
    SEARCH = "search"                # 搜索
    SELECT = "select"                # 选择
    MULTI_SELECT = "multi_select"    # 多选
    TEXTAREA = "textarea"            # 多行文本


class InputFieldState(Enum):
    """输入框状态枚举"""
    NORMAL = "normal"
    FOCUSED = "focused"
    ERROR = "error"
    SUCCESS = "success"
    DISABLED = "disabled"
    LOADING = "loading"


class ValidationResult:
    """验证结果类"""

    def __init__(self, is_valid: bool, message: str = "", suggestions: List[str] = None):
        self.is_valid = is_valid
        self.message = message
        self.suggestions = suggestions or []
        self.timestamp = datetime.now()


class InputFieldValidator:
    """输入框验证器"""

    @staticmethod
    def validate_text(value: str, min_length: int = 0, max_length: int = 1000) -> ValidationResult:
        """验证文本输入"""
        if len(value) < min_length:
            return ValidationResult(False, f"至少需要{min_length}个字符")
        if len(value) > max_length:
            return ValidationResult(False, f"不能超过{max_length}个字符")
        return ValidationResult(True)

    @staticmethod
    def validate_email(value: str) -> ValidationResult:
        """验证邮箱格式"""
        if not value:
            return ValidationResult(False, "请输入邮箱地址")

        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, value):
            return ValidationResult(
                False,
                "邮箱格式不正确",
                ["请输入有效的邮箱地址，如：user@example.com"]
            )
        return ValidationResult(True, "邮箱格式正确")

    @staticmethod
    def validate_weight(value: str) -> ValidationResult:
        """验证体重输入"""
        try:
            weight = float(value)
            if weight < ValidationRules.WEIGHT_MIN_KG:
                return ValidationResult(
                    False,
                    f"体重不能低于{ValidationRules.WEIGHT_MIN_KG}公斤",
                    ["请检查输入是否正确", "如有特殊情况请咨询专业人士"]
                )
            if weight > ValidationRules.WEIGHT_MAX_KG:
                return ValidationResult(
                    False,
                    f"体重不能超过{ValidationRules.WEIGHT_MAX_KG}公斤",
                    ["请检查输入是否正确"]
                )
            return ValidationResult(True, "体重数值正常")
        except (ValueError, TypeError):
            return ValidationResult(False, "请输入有效的数字")

    @staticmethod
    def validate_height(value: str) -> ValidationResult:
        """验证身高输入"""
        try:
            height = float(value)
            if height < ValidationRules.HEIGHT_MIN_CM:
                return ValidationResult(
                    False,
                    f"身高不能低于{ValidationRules.HEIGHT_MIN_CM}厘米"
                )
            if height > ValidationRules.HEIGHT_MAX_CM:
                return ValidationResult(
                    False,
                    f"身高不能超过{ValidationRules.HEIGHT_MAX_CM}厘米"
                )
            return ValidationResult(True, "身高数值正常")
        except (ValueError, TypeError):
            return ValidationResult(False, "请输入有效的数字")

    @staticmethod
    def validate_age(value: str) -> ValidationResult:
        """验证年龄输入"""
        try:
            age = int(value)
            if age < ValidationRules.AGE_MIN:
                return ValidationResult(
                    False,
                    f"年龄不能低于{ValidationRules.AGE_MIN}岁"
                )
            if age > ValidationRules.AGE_MAX:
                return ValidationResult(
                    False,
                    f"年龄不能超过{ValidationRules.AGE_MAX}岁"
                )
            return ValidationResult(True, "年龄数值正常")
        except (ValueError, TypeError):
            return ValidationResult(False, "请输入有效的整数")

    @staticmethod
    def validate_body_fat(value: str) -> ValidationResult:
        """验证体脂率输入"""
        try:
            body_fat = float(value)
            if body_fat < ValidationRules.BODY_FAT_MIN:
                return ValidationResult(
                    False,
                    f"体脂率不能低于{ValidationRules.BODY_FAT_MIN}%",
                    ["体脂率过低可能影响健康"]
                )
            if body_fat > ValidationRules.BODY_FAT_MAX:
                return ValidationResult(
                    False,
                    f"体脂率不能超过{ValidationRules.BODY_FAT_MAX}%"
                )
            return ValidationResult(True, "体脂率数值正常")
        except (ValueError, TypeError):
            return ValidationResult(False, "请输入有效的数字")

    @staticmethod
    def validate_calories(value: str) -> ValidationResult:
        """验证热量输入"""
        try:
            calories = float(value)
            if calories < ValidationRules.CALORIES_MIN:
                return ValidationResult(
                    False,
                    f"热量不能低于{ValidationRules.CALORIES_MIN}千卡",
                    ["热量过低可能影响健康"]
                )
            if calories > ValidationRules.CALORIES_MAX:
                return ValidationResult(
                    False,
                    f"热量不能超过{ValidationRules.CALORIES_MAX}千卡"
                )
            return ValidationResult(True, "热量数值正常")
        except (ValueError, TypeError):
            return ValidationResult(False, "请输入有效的数字")


class AppleInputField(QWidget):
    """苹果风格输入框基类"""

    # 信号定义
    textChanged = pyqtSignal(str)
    valueChanged = pyqtSignal(object)
    validationChanged = pyqtSignal(bool, str)
    focusIn = pyqtSignal()
    focusOut = pyqtSignal()
    returnPressed = pyqtSignal()

    def __init__(
        self,
        input_type: InputFieldType = InputFieldType.TEXT,
        label: str = "",
        placeholder: str = "",
        required: bool = False,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)

        # 基本属性
        self.input_type = input_type
        self.label_text = label
        self.placeholder_text = placeholder
        self.required = required
        self.current_state = InputFieldState.NORMAL
        self.validation_result = ValidationResult(True)

        # 样式配置
        self.colors = self._load_colors()
        self.fonts = self._load_fonts()

        # 输入相关属性
        self.min_value = None
        self.max_value = None
        self.decimal_places = 2
        self.suffix = ""
        self.prefix = ""

        # 自动完成
        self.auto_complete_enabled = False
        self.suggestions = []
        self.completer = None

        # 动画
        self.animations = {}
        self.animation_duration = 200

        # 验证
        self.validation_enabled = True
        self.real_time_validation = True
        self.custom_validator = None

        # 内部组件
        self.main_layout = None
        self.label_widget = None
        self.input_container = None
        self.input_widget = None
        self.clear_button = None
        self.error_label = None
        self.success_label = None

        # 计时器
        self.validation_timer = QTimer()
        self.validation_timer.setSingleShot(True)
        self.validation_timer.timeout.connect(self._perform_validation)

        self._init_ui()
        self._setup_styles()
        self._connect_signals()

    def _load_colors(self) -> Dict[str, QColor]:
        """加载颜色配置"""
        try:
            return {
                'primary': get_color('system_blue'),
                'success': get_color('system_green'),
                'error': get_color('system_red'),
                'warning': get_color('system_orange'),
                'background': get_color('system_background'),
                'secondary_background': get_color('secondary_system_background'),
                'label': get_color('label'),
                'secondary_label': get_color('secondary_label'),
                'tertiary_label': get_color('tertiary_label'),
                'separator': get_color('separator')
            }
        except:
            # 备用颜色
            return {
                'primary': QColor('#007AFF'),
                'success': QColor('#34C759'),
                'error': QColor('#FF3B30'),
                'warning': QColor('#FF9500'),
                'background': QColor('#FFFFFF'),
                'secondary_background': QColor('#F2F2F7'),
                'label': QColor('#000000'),
                'secondary_label': QColor('#3C3C43'),
                'tertiary_label': QColor('#3C3C4399'),
                'separator': QColor('#C6C6C8')
            }

    def _load_fonts(self) -> Dict[str, QFont]:
        """加载字体配置"""
        try:
            return {
                'body': get_font('body'),
                'callout': get_font('callout'),
                'subhead': get_font('subhead'),
                'footnote': get_font('footnote'),
                'caption': get_font('caption')
            }
        except:
            # 备用字体
            base_font = QFont("SF Pro Display", 17)
            return {
                'body': base_font,
                'callout': QFont("SF Pro Display", 16),
                'subhead': QFont("SF Pro Display", 15),
                'footnote': QFont("SF Pro Display", 13),
                'caption': QFont("SF Pro Display", 12)
            }

    def _init_ui(self):
        """初始化用户界面"""
        self.setMinimumHeight(70)

        # 主布局
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(8)

        # 标签
        if self.label_text:
            self.label_widget = QLabel(self.label_text)
            self.label_widget.setFont(self.fonts['subhead'])
            self.label_widget.setStyleSheet(f"color: {self.colors['label'].name()};")
            self.main_layout.addWidget(self.label_widget)

        # 输入容器
        self.input_container = QFrame()
        self.input_container.setFixedHeight(44)  # 标准苹果输入框高度
        self.input_container_layout = QHBoxLayout(self.input_container)
        self.input_container_layout.setContentsMargins(12, 0, 12, 0)
        self.input_container_layout.setSpacing(8)

        # 创建具体的输入控件
        self._create_input_widget()

        # 清除按钮
        self.clear_button = QPushButton()
        self.clear_button.setFixedSize(20, 20)
        self.clear_button.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 10px;
                color: #8E8E93;
            }
            QPushButton:hover {
                background-color: rgba(142, 142, 147, 0.1);
            }
        """)
        self.clear_button.setText("✕")
        self.clear_button.hide()
        self.clear_button.clicked.connect(self.clear)

        self.input_container_layout.addWidget(self.input_widget)
        self.input_container_layout.addWidget(self.clear_button)

        self.main_layout.addWidget(self.input_container)

        # 错误和成功提示标签
        self.error_label = QLabel()
        self.error_label.setFont(self.fonts['footnote'])
        self.error_label.setStyleSheet(f"color: {self.colors['error'].name()};")
        self.error_label.hide()
        self.main_layout.addWidget(self.error_label)

        self.success_label = QLabel()
        self.success_label.setFont(self.fonts['footnote'])
        self.success_label.setStyleSheet(f"color: {self.colors['success'].name()};")
        self.success_label.hide()
        self.main_layout.addWidget(self.success_label)

        # 建议列表（用于自动完成）
        self.suggestions_widget = QListWidget()
        self.suggestions_widget.setMaximumHeight(150)
        self.suggestions_widget.hide()
        self.main_layout.addWidget(self.suggestions_widget)

    def _create_input_widget(self):
        """创建具体的输入控件"""
        if self.input_type == InputFieldType.TEXTAREA:
            self.input_widget = QTextEdit()
            self.input_widget.setMaximumHeight(100)
        elif self.input_type in [InputFieldType.SELECT, InputFieldType.MULTI_SELECT]:
            self.input_widget = QComboBox()
            if self.input_type == InputFieldType.MULTI_SELECT:
                # 多选需要特殊处理
                pass
        elif self.input_type == InputFieldType.DATE:
            self.input_widget = QDateEdit()
            self.input_widget.setDate(QDate.currentDate())
            self.input_widget.setCalendarPopup(True)
        elif self.input_type == InputFieldType.TIME:
            self.input_widget = QTimeEdit()
        elif self.input_type in [
            InputFieldType.INTEGER, InputFieldType.AGE,
            InputFieldType.DURATION, InputFieldType.CALORIES
        ]:
            self.input_widget = QSpinBox()
            self._setup_number_input()
        elif self.input_type in [
            InputFieldType.DECIMAL, InputFieldType.WEIGHT,
            InputFieldType.HEIGHT, InputFieldType.BODY_FAT, InputFieldType.NUMBER
        ]:
            self.input_widget = QDoubleSpinBox()
            self._setup_decimal_input()
        else:
            # 默认文本输入
            self.input_widget = QLineEdit()
            self._setup_text_input()

    def _setup_text_input(self):
        """设置文本输入"""
        if isinstance(self.input_widget, QLineEdit):
            self.input_widget.setPlaceholderText(self.placeholder_text)

            # 根据输入类型设置验证器
            if self.input_type == InputFieldType.EMAIL:
                # 邮箱验证器
                email_regex = QRegularExpression(r'^[a-zA-Z0-9._%+-]*@?[a-zA-Z0-9.-]*\.?[a-zA-Z]*$')
                validator = QRegularExpressionValidator(email_regex)
                self.input_widget.setValidator(validator)
            elif self.input_type == InputFieldType.PHONE:
                # 电话号码验证器
                phone_regex = QRegularExpression(r'^[\d\-\+\(\)\s]*$')
                validator = QRegularExpressionValidator(phone_regex)
                self.input_widget.setValidator(validator)
            elif self.input_type == InputFieldType.PASSWORD:
                self.input_widget.setEchoMode(QLineEdit.EchoMode.Password)
            elif self.input_type == InputFieldType.SEARCH:
                self._setup_search_input()

    def _setup_number_input(self):
        """设置数字输入"""
        if isinstance(self.input_widget, QSpinBox):
            # 根据输入类型设置范围
            if self.input_type == InputFieldType.AGE:
                self.input_widget.setRange(ValidationRules.AGE_MIN, ValidationRules.AGE_MAX)
                self.input_widget.setSuffix(" 岁")
            elif self.input_type == InputFieldType.CALORIES:
                self.input_widget.setRange(ValidationRules.CALORIES_MIN, ValidationRules.CALORIES_MAX)
                self.input_widget.setSuffix(" 千卡")
            elif self.input_type == InputFieldType.DURATION:
                self.input_widget.setRange(1, 600)
                self.input_widget.setSuffix(" 分钟")
            else:
                self.input_widget.setRange(-999999, 999999)

            self.input_widget.setSpecialValueText("")

    def _setup_decimal_input(self):
        """设置小数输入"""
        if isinstance(self.input_widget, QDoubleSpinBox):
            self.input_widget.setDecimals(self.decimal_places)

            # 根据输入类型设置范围
            if self.input_type == InputFieldType.WEIGHT:
                self.input_widget.setRange(ValidationRules.WEIGHT_MIN_KG, ValidationRules.WEIGHT_MAX_KG)
                self.input_widget.setSuffix(" 公斤")
                self.input_widget.setDecimals(2)
            elif self.input_type == InputFieldType.HEIGHT:
                self.input_widget.setRange(ValidationRules.HEIGHT_MIN_CM, ValidationRules.HEIGHT_MAX_CM)
                self.input_widget.setSuffix(" 厘米")
                self.input_widget.setDecimals(1)
            elif self.input_type == InputFieldType.BODY_FAT:
                self.input_widget.setRange(ValidationRules.BODY_FAT_MIN, ValidationRules.BODY_FAT_MAX)
                self.input_widget.setSuffix(" %")
                self.input_widget.setDecimals(1)
            else:
                self.input_widget.setRange(-999999.99, 999999.99)

            self.input_widget.setSpecialValueText("")

    def _setup_search_input(self):
        """设置搜索输入"""
        if isinstance(self.input_widget, QLineEdit):
            # 添加搜索图标
            search_action = self.input_widget.addAction(
                self.style().standardIcon(self.style().StandardPixmap.SP_FileDialogDetailView),
                QLineEdit.ActionPosition.LeadingPosition
            )

            # 启用自动完成
            self.auto_complete_enabled = True

    def _setup_styles(self):
        """设置样式"""
        # 输入容器样式
        self._update_container_style()

        # 输入控件样式
        if isinstance(self.input_widget, (QLineEdit, QTextEdit)):
            self.input_widget.setStyleSheet("""
                QLineEdit, QTextEdit {
                    border: none;
                    background: transparent;
                    font-size: 17px;
                    color: #000000;
                }
                QLineEdit:focus, QTextEdit:focus {
                    background: transparent;
                }
            """)
        elif isinstance(self.input_widget, (QSpinBox, QDoubleSpinBox)):
            self.input_widget.setStyleSheet("""
                QSpinBox, QDoubleSpinBox {
                    border: none;
                    background: transparent;
                    font-size: 17px;
                    color: #000000;
                }
                QSpinBox::up-button, QDoubleSpinBox::up-button,
                QSpinBox::down-button, QDoubleSpinBox::down-button {
                    width: 0px;
                    height: 0px;
                }
            """)
        elif isinstance(self.input_widget, QComboBox):
            self.input_widget.setStyleSheet("""
                QComboBox {
                    border: none;
                    background: transparent;
                    font-size: 17px;
                    color: #000000;
                    padding-right: 20px;
                }
                QComboBox::drop-down {
                    border: none;
                    width: 20px;
                }
                QComboBox::down-arrow {
                    image: url(:/icons/chevron-down.svg);
                    width: 12px;
                    height: 12px;
                }
            """)
        elif isinstance(self.input_widget, (QDateEdit, QTimeEdit)):
            self.input_widget.setStyleSheet("""
                QDateEdit, QTimeEdit {
                    border: none;
                    background: transparent;
                    font-size: 17px;
                    color: #000000;
                }
            """)

    def _update_container_style(self):
        """更新容器样式"""
        if self.current_state == InputFieldState.FOCUSED:
            border_color = self.colors['primary'].name()
            background_color = self.colors['background'].name()
        elif self.current_state == InputFieldState.ERROR:
            border_color = self.colors['error'].name()
            background_color = "#FFF5F5"
        elif self.current_state == InputFieldState.SUCCESS:
            border_color = self.colors['success'].name()
            background_color = "#F0FFF4"
        elif self.current_state == InputFieldState.DISABLED:
            border_color = self.colors['separator'].name()
            background_color = self.colors['secondary_background'].name()
        else:
            border_color = self.colors['separator'].name()
            background_color = self.colors['background'].name()

        self.input_container.setStyleSheet(f"""
            QFrame {{
                background-color: {background_color};
                border: 1px solid {border_color};
                border-radius: 10px;
            }}
        """)

    def _connect_signals(self):
        """连接信号"""
        # 文本变化
        if isinstance(self.input_widget, QLineEdit):
            self.input_widget.textChanged.connect(self._on_text_changed)
            self.input_widget.returnPressed.connect(self.returnPressed)
        elif isinstance(self.input_widget, QTextEdit):
            self.input_widget.textChanged.connect(self._on_text_changed)
        elif isinstance(self.input_widget, (QSpinBox, QDoubleSpinBox)):
            self.input_widget.valueChanged.connect(self._on_value_changed)
        elif isinstance(self.input_widget, QComboBox):
            self.input_widget.currentTextChanged.connect(self._on_text_changed)
            self.input_widget.currentIndexChanged.connect(self._on_value_changed)
        elif isinstance(self.input_widget, (QDateEdit, QTimeEdit)):
            if hasattr(self.input_widget, 'dateChanged'):
                self.input_widget.dateChanged.connect(self._on_value_changed)
            if hasattr(self.input_widget, 'timeChanged'):
                self.input_widget.timeChanged.connect(self._on_value_changed)

        # 焦点事件需要通过事件过滤器处理
        self.input_widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        """事件过滤器"""
        if obj == self.input_widget:
            if event.type() == event.Type.FocusIn:
                self._on_focus_in()
            elif event.type() == event.Type.FocusOut:
                self._on_focus_out()

        return super().eventFilter(obj, event)

    def _on_text_changed(self, text: str = None):
        """文本变化处理"""
        if text is None:
            if isinstance(self.input_widget, QTextEdit):
                text = self.input_widget.toPlainText()
            else:
                text = self.input_widget.text() if hasattr(self.input_widget, 'text') else str(self.input_widget.currentText())

        # 显示/隐藏清除按钮
        if text and isinstance(self.input_widget, (QLineEdit, QTextEdit)):
            self.clear_button.show()
        else:
            self.clear_button.hide()

        # 实时验证
        if self.real_time_validation and self.validation_enabled:
            self.validation_timer.start(300)  # 延迟300ms验证

        # 发送信号
        self.textChanged.emit(text)

        # 自动完成
        if self.auto_complete_enabled and len(text) >= 2:
            self._update_suggestions(text)

    def _on_value_changed(self, value):
        """数值变化处理"""
        # 实时验证
        if self.real_time_validation and self.validation_enabled:
            self.validation_timer.start(300)

        # 发送信号
        self.valueChanged.emit(value)

    def _on_focus_in(self):
        """获得焦点"""
        self.current_state = InputFieldState.FOCUSED
        self._update_container_style()
        self._animate_focus_in()
        self.focusIn.emit()

    def _on_focus_out(self):
        """失去焦点"""
        # 执行验证
        if self.validation_enabled:
            self._perform_validation()

        # 更新状态
        if self.validation_result.is_valid:
            self.current_state = InputFieldState.NORMAL if not self.validation_result.message else InputFieldState.SUCCESS
        else:
            self.current_state = InputFieldState.ERROR

        self._update_container_style()
        self._animate_focus_out()
        self.focusOut.emit()

    def _animate_focus_in(self):
        """焦点进入动画"""
        # 容器放大动画
        self.scale_animation = QPropertyAnimation(self.input_container, b"geometry")
        self.scale_animation.setDuration(self.animation_duration)
        self.scale_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        current_rect = self.input_container.geometry()
        expanded_rect = QRect(
            current_rect.x() - 2,
            current_rect.y() - 1,
            current_rect.width() + 4,
            current_rect.height() + 2
        )

        self.scale_animation.setStartValue(current_rect)
        self.scale_animation.setEndValue(expanded_rect)
        self.scale_animation.start()

    def _animate_focus_out(self):
        """焦点离开动画"""
        # 容器恢复动画
        if hasattr(self, 'scale_animation'):
            self.scale_animation.stop()

        self.restore_animation = QPropertyAnimation(self.input_container, b"geometry")
        self.restore_animation.setDuration(self.animation_duration)
        self.restore_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        current_rect = self.input_container.geometry()
        normal_rect = QRect(
            current_rect.x() + 2,
            current_rect.y() + 1,
            current_rect.width() - 4,
            current_rect.height() - 2
        )

        self.restore_animation.setStartValue(current_rect)
        self.restore_animation.setEndValue(normal_rect)
        self.restore_animation.start()

    def _perform_validation(self):
        """执行验证"""
        if not self.validation_enabled:
            return

        value = self.get_value()

        # 必填检查
        if self.required and (not value or (isinstance(value, str) and not value.strip())):
            self.validation_result = ValidationResult(False, "此字段为必填项")
            self._show_validation_result()
            return

        # 如果是空值且非必填，则通过验证
        if not value or (isinstance(value, str) and not value.strip()):
            self.validation_result = ValidationResult(True)
            self._show_validation_result()
            return

        # 自定义验证器
        if self.custom_validator:
            try:
                self.validation_result = self.custom_validator(str(value))
                self._show_validation_result()
                return
            except Exception as e:
                self.validation_result = ValidationResult(False, f"验证错误: {str(e)}")
                self._show_validation_result()
                return

        # 内置验证
        try:
            if self.input_type == InputFieldType.EMAIL:
                self.validation_result = InputFieldValidator.validate_email(str(value))
            elif self.input_type == InputFieldType.WEIGHT:
                self.validation_result = InputFieldValidator.validate_weight(str(value))
            elif self.input_type == InputFieldType.HEIGHT:
                self.validation_result = InputFieldValidator.validate_height(str(value))
            elif self.input_type == InputFieldType.AGE:
                self.validation_result = InputFieldValidator.validate_age(str(value))
            elif self.input_type == InputFieldType.BODY_FAT:
                self.validation_result = InputFieldValidator.validate_body_fat(str(value))
            elif self.input_type == InputFieldType.CALORIES:
                self.validation_result = InputFieldValidator.validate_calories(str(value))
            else:
                self.validation_result = ValidationResult(True)
        except Exception as e:
            self.validation_result = ValidationResult(False, f"验证失败: {str(e)}")

        self._show_validation_result()

    def _show_validation_result(self):
        """显示验证结果"""
        # 隐藏所有提示
        self.error_label.hide()
        self.success_label.hide()

        if not self.validation_result.is_valid:
            # 显示错误
            self.error_label.setText(self.validation_result.message)
            self.error_label.show()

            # 添加建议
            if self.validation_result.suggestions:
                tooltip_text = "\n".join(self.validation_result.suggestions)
                self.error_label.setToolTip(tooltip_text)

            # 错误动画
            self._animate_error()

        elif self.validation_result.message:
            # 显示成功消息
            self.success_label.setText(self.validation_result.message)
            self.success_label.show()

        # 发送验证信号
        self.validationChanged.emit(
            self.validation_result.is_valid,
            self.validation_result.message
        )

    def _animate_error(self):
        """错误动画（摇晃效果）"""
        self.shake_animation = QPropertyAnimation(self.input_container, b"pos")
        self.shake_animation.setDuration(300)
        self.shake_animation.setLoopCount(2)

        start_pos = self.input_container.pos()

        self.shake_animation.setKeyValueAt(0, start_pos)
        self.shake_animation.setKeyValueAt(0.25, QPoint(start_pos.x() + 5, start_pos.y()))
        self.shake_animation.setKeyValueAt(0.75, QPoint(start_pos.x() - 5, start_pos.y()))
        self.shake_animation.setKeyValueAt(1, start_pos)

        self.shake_animation.start()

    def _update_suggestions(self, text: str):
        """更新自动完成建议"""
        if not self.suggestions or not text:
            self.suggestions_widget.hide()
            return

        # 过滤建议
        filtered = [s for s in self.suggestions if text.lower() in s.lower()]

        if not filtered:
            self.suggestions_widget.hide()
            return

        # 更新建议列表
        self.suggestions_widget.clear()
        for suggestion in filtered[:10]:  # 最多显示10个建议
            item = QListWidgetItem(suggestion)
            self.suggestions_widget.addItem(item)

        # 连接点击事件
        self.suggestions_widget.itemClicked.connect(self._on_suggestion_clicked)

        self.suggestions_widget.show()

    def _on_suggestion_clicked(self, item: QListWidgetItem):
        """建议被点击"""
        if isinstance(self.input_widget, QLineEdit):
            self.input_widget.setText(item.text())
        elif isinstance(self.input_widget, QComboBox):
            index = self.input_widget.findText(item.text())
            if index >= 0:
                self.input_widget.setCurrentIndex(index)

        self.suggestions_widget.hide()

    # 公共方法
    def get_value(self) -> Any:
        """获取当前值"""
        if isinstance(self.input_widget, QLineEdit):
            return self.input_widget.text()
        elif isinstance(self.input_widget, QTextEdit):
            return self.input_widget.toPlainText()
        elif isinstance(self.input_widget, (QSpinBox, QDoubleSpinBox)):
            return self.input_widget.value()
        elif isinstance(self.input_widget, QComboBox):
            return self.input_widget.currentData() or self.input_widget.currentText()
        elif isinstance(self.input_widget, QDateEdit):
            return self.input_widget.date().toPython()
        elif isinstance(self.input_widget, QTimeEdit):
            return self.input_widget.time().toPython()
        else:
            return None

    def set_value(self, value: Any):
        """设置值"""
        if isinstance(self.input_widget, QLineEdit):
            self.input_widget.setText(str(value) if value is not None else "")
        elif isinstance(self.input_widget, QTextEdit):
            self.input_widget.setPlainText(str(value) if value is not None else "")
        elif isinstance(self.input_widget, QSpinBox):
            if isinstance(value, (int, float)):
                self.input_widget.setValue(int(value))
        elif isinstance(self.input_widget, QDoubleSpinBox):
            if isinstance(value, (int, float)):
                self.input_widget.setValue(float(value))
        elif isinstance(self.input_widget, QComboBox):
            if isinstance(value, str):
                index = self.input_widget.findText(value)
                if index >= 0:
                    self.input_widget.setCurrentIndex(index)
        elif isinstance(self.input_widget, QDateEdit):
            if isinstance(value, date):
                self.input_widget.setDate(QDate.fromString(value.isoformat(), Qt.DateFormat.ISODate))
        elif isinstance(self.input_widget, QTimeEdit):
            if hasattr(value, 'hour') and hasattr(value, 'minute'):
                self.input_widget.setTime(value)

    def clear(self):
        """清除内容"""
        if isinstance(self.input_widget, QLineEdit):
            self.input_widget.clear()
        elif isinstance(self.input_widget, QTextEdit):
            self.input_widget.clear()
        elif isinstance(self.input_widget, (QSpinBox, QDoubleSpinBox)):
            self.input_widget.setValue(self.input_widget.minimum())
        elif isinstance(self.input_widget, QComboBox):
            self.input_widget.setCurrentIndex(-1)

        # 隐藏提示
        self.error_label.hide()
        self.success_label.hide()
        self.suggestions_widget.hide()

        # 重置状态
        self.current_state = InputFieldState.NORMAL
        self.validation_result = ValidationResult(True)
        self._update_container_style()

    def set_enabled(self, enabled: bool):
        """设置启用状态"""
        self.input_widget.setEnabled(enabled)
        self.current_state = InputFieldState.NORMAL if enabled else InputFieldState.DISABLED
        self._update_container_style()

    def set_suggestions(self, suggestions: List[str]):
        """设置自动完成建议"""
        self.suggestions = suggestions
        self.auto_complete_enabled = bool(suggestions)

        # 如果是QLineEdit，设置QCompleter
        if isinstance(self.input_widget, QLineEdit) and suggestions:
            if not self.completer:
                self.completer = QCompleter(suggestions, self)
                self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
                self.input_widget.setCompleter(self.completer)
            else:
                model = QStringListModel(suggestions, self.completer)
                self.completer.setModel(model)

    def set_validator(self, validator: Callable[[str], ValidationResult]):
        """设置自定义验证器"""
        self.custom_validator = validator

    def set_range(self, min_value: Union[int, float], max_value: Union[int, float]):
        """设置数值范围"""
        self.min_value = min_value
        self.max_value = max_value

        if isinstance(self.input_widget, QSpinBox):
            self.input_widget.setRange(int(min_value), int(max_value))
        elif isinstance(self.input_widget, QDoubleSpinBox):
            self.input_widget.setRange(float(min_value), float(max_value))

    def is_valid(self) -> bool:
        """检查是否有效"""
        return self.validation_result.is_valid

    def get_validation_message(self) -> str:
        """获取验证消息"""
        return self.validation_result.message

    def focus(self):
        """设置焦点"""
        self.input_widget.setFocus()


# 便利函数，用于快速创建特定类型的输入框
def create_weight_input(label: str = "体重", required: bool = True) -> AppleInputField:
    """创建体重输入框"""
    field = AppleInputField(
        input_type=InputFieldType.WEIGHT,
        label=label,
        placeholder="请输入体重",
        required=required
    )
    field.set_range(ValidationRules.WEIGHT_MIN_KG, ValidationRules.WEIGHT_MAX_KG)
    return field


def create_height_input(label: str = "身高", required: bool = True) -> AppleInputField:
    """创建身高输入框"""
    field = AppleInputField(
        input_type=InputFieldType.HEIGHT,
        label=label,
        placeholder="请输入身高",
        required=required
    )
    field.set_range(ValidationRules.HEIGHT_MIN_CM, ValidationRules.HEIGHT_MAX_CM)
    return field


def create_age_input(label: str = "年龄", required: bool = True) -> AppleInputField:
    """创建年龄输入框"""
    field = AppleInputField(
        input_type=InputFieldType.AGE,
        label=label,
        placeholder="请输入年龄",
        required=required
    )
    field.set_range(ValidationRules.AGE_MIN, ValidationRules.AGE_MAX)
    return field


def create_body_fat_input(label: str = "体脂率", required: bool = False) -> AppleInputField:
    """创建体脂率输入框"""
    field = AppleInputField(
        input_type=InputFieldType.BODY_FAT,
        label=label,
        placeholder="请输入体脂率",
        required=required
    )
    field.set_range(ValidationRules.BODY_FAT_MIN, ValidationRules.BODY_FAT_MAX)
    return field


def create_calories_input(label: str = "热量", required: bool = True) -> AppleInputField:
    """创建热量输入框"""
    field = AppleInputField(
        input_type=InputFieldType.CALORIES,
        label=label,
        placeholder="请输入热量",
        required=required
    )
    field.set_range(ValidationRules.CALORIES_MIN, ValidationRules.CALORIES_MAX)
    return field


def create_email_input(label: str = "邮箱", required: bool = False) -> AppleInputField:
    """创建邮箱输入框"""
    return AppleInputField(
        input_type=InputFieldType.EMAIL,
        label=label,
        placeholder="请输入邮箱地址",
        required=required
    )


def create_search_input(label: str = "搜索", placeholder: str = "搜索...") -> AppleInputField:
    """创建搜索输入框"""
    field = AppleInputField(
        input_type=InputFieldType.SEARCH,
        label=label,
        placeholder=placeholder,
        required=False
    )
    field.auto_complete_enabled = True
    return field


def create_date_input(label: str = "日期", required: bool = True) -> AppleInputField:
    """创建日期输入框"""
    return AppleInputField(
        input_type=InputFieldType.DATE,
        label=label,
        required=required
    )


if __name__ == "__main__":
    # 组件测试
    app = QApplication(sys.argv)

    # 创建测试窗口
    from PyQt6.QtWidgets import QMainWindow, QScrollArea

    window = QMainWindow()
    window.setWindowTitle("苹果风格输入框组件测试")
    window.setGeometry(100, 100, 400, 800)

    # 创建滚动区域
    scroll_area = QScrollArea()
    content_widget = QWidget()
    layout = QVBoxLayout(content_widget)

    # 测试各种输入框
    inputs = [
        create_weight_input(),
        create_height_input(),
        create_age_input(),
        create_body_fat_input(),
        create_calories_input(),
        create_email_input(),
        create_search_input(),
        create_date_input(),
        AppleInputField(InputFieldType.TEXT, "姓名", "请输入姓名", True),
        AppleInputField(InputFieldType.PASSWORD, "密码", "请输入密码", True),
        AppleInputField(InputFieldType.PHONE, "电话", "请输入电话号码"),
        AppleInputField(InputFieldType.TEXTAREA, "备注", "请输入备注信息"),
    ]

    for input_field in inputs:
        layout.addWidget(input_field)

        # 连接验证信号
        input_field.validationChanged.connect(
            lambda valid, msg: print(f"验证结果: {'有效' if valid else '无效'}, 消息: {msg}")
        )

    layout.addStretch()

    scroll_area.setWidget(content_widget)
    window.setCentralWidget(scroll_area)

    window.show()

    print("=== 苹果风格输入框组件测试启动 ===")
    print("请在窗口中测试各种输入框的功能：")
    print("- 输入验证")
    print("- 焦点效果")
    print("- 错误提示")
    print("- 清除按钮")
    print("- 动画效果")

    sys.exit(app.exec())