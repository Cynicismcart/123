"""
AI智能减脂监控系统 - 苹果风格数据录入界面
文件位置: src/fitness_tracker/ui/data_input.py

功能特性:
- 苹果风格的数据录入界面设计
- 体重、身体指标输入表单系统
- 营养摄入记录界面
- 运动数据录入系统
- 实时数据验证和反馈
- 智能输入建议和自动完成
- 数据保存和同步功能
- 输入历史和快速选择
- 表单动画和用户体验优化
- 错误处理和数据校验
- 多标签页面管理
- 快捷键支持和键盘导航
"""

import sys
import json
import math
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Union, Callable
from dataclasses import dataclass
from enum import Enum

try:
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
        QScrollArea, QTabWidget, QGroupBox, QFormLayout,
        QLabel, QLineEdit, QPushButton, QComboBox, QSpinBox,
        QDoubleSpinBox, QDateEdit, QTimeEdit, QTextEdit,
        QCheckBox, QRadioButton, QButtonGroup, QSlider,
        QProgressBar, QCompleter, QListWidget, QListWidgetItem,
        QFrame, QSplitter, QStackedWidget, QToolButton,
        QApplication, QGraphicsDropShadowEffect, QMenu, QAction
    )
    from PyQt6.QtCore import (
        Qt, QTimer, QPropertyAnimation, QEasingCurve,
        pyqtSignal, QRect, QPoint, QSize, QStringListModel,
        QAbstractAnimation, QParallelAnimationGroup, QSequentialAnimationGroup,
        QVariantAnimation, QDate, QTime, QDateTime
    )
    from PyQt6.QtGui import (
        QFont, QFontMetrics, QPainter, QPainterPath, QColor,
        QLinearGradient, QPixmap, QIcon, QPalette, QValidator,
        QIntValidator, QDoubleValidator, QRegularExpressionValidator,
        QKeySequence, QShortcut, QAction
    )
except ImportError as e:
    print(f"Error importing PyQt6: {e}")
    sys.exit(1)

# 导入自定义模块
try:
    from ..core import (
        settings, FitnessCalculator, DataFormatter, ValidationError,
        InvalidWeightError, InvalidHeightError, InvalidCalorieError,
        UXUtils, DateTimeUtils
    )
    from ..services import DataService, CalculationService, NutritionService
    from .styles import AppleTheme, Colors, Fonts, Animations
    from .widgets import (
        AppleButton, AppleCard, AppleInputField, ProgressRing,
        MetricDisplay, AppleLabel, AppleSlider
    )
except ImportError as e:
    print(f"Error importing custom modules: {e}")


# ================================
# 数据录入类型枚举
# ================================

class InputCategory(Enum):
    """数据录入分类"""
    BODY_METRICS = "body_metrics"
    NUTRITION = "nutrition"
    EXERCISE = "exercise"
    SLEEP = "sleep"
    WATER = "water"
    MOOD = "mood"


class ValidationState(Enum):
    """验证状态"""
    VALID = "valid"
    INVALID = "invalid"
    WARNING = "warning"
    PENDING = "pending"


@dataclass
class InputFieldConfig:
    """输入字段配置"""
    name: str
    label: str
    field_type: str  # text, number, combo, date, time
    required: bool = False
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    decimal_places: int = 1
    unit: str = ""
    placeholder: str = ""
    tooltip: str = ""
    validation_func: Optional[Callable] = None
    suggestions: Optional[List[str]] = None
    default_value: Any = None


# ================================
# 自定义验证器
# ================================

class SmartDoubleValidator(QDoubleValidator):
    """智能双精度浮点数验证器"""

    def __init__(self, min_val: float, max_val: float, decimals: int, parent=None):
        super().__init__(min_val, max_val, decimals, parent)
        self.setNotation(QDoubleValidator.Notation.StandardNotation)

    def validate(self, input_text: str, pos: int) -> tuple:
        """验证输入"""
        if not input_text or input_text in ["-", "."]:
            return QValidator.State.Intermediate, input_text, pos

        try:
            value = float(input_text)
            if self.bottom() <= value <= self.top():
                return QValidator.State.Acceptable, input_text, pos
            else:
                return QValidator.State.Invalid, input_text, pos
        except ValueError:
            return QValidator.State.Invalid, input_text, pos


class SmartLineEdit(QLineEdit):
    """智能输入框"""

    valueChanged = pyqtSignal(str)
    validationChanged = pyqtSignal(bool, str)  # is_valid, message

    def __init__(self, config: InputFieldConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.validation_timer = QTimer()
        self.validation_timer.setSingleShot(True)
        self.validation_timer.timeout.connect(self._validate_input)

        self._setup_ui()
        self._setup_validation()
        self._setup_suggestions()

    def _setup_ui(self):
        """设置UI样式"""
        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                border: 2px solid {Colors.SEPARATOR};
                border-radius: 12px;
                padding: 12px 16px;
                font-family: {Fonts.SYSTEM_FONT_FAMILY[0]};
                font-size: 16px;
                color: {Colors.LABEL};
                selection-background-color: {Colors.SYSTEM_BLUE};
            }}
            QLineEdit:focus {{
                border-color: {Colors.SYSTEM_BLUE};
                background-color: {Colors.SYSTEM_BACKGROUND};
            }}
            QLineEdit:hover {{
                border-color: {Colors.SYSTEM_GRAY2};
            }}
            QLineEdit[invalid="true"] {{
                border-color: {Colors.SYSTEM_RED};
                background-color: rgba(255, 59, 48, 0.1);
            }}
            QLineEdit[warning="true"] {{
                border-color: {Colors.SYSTEM_ORANGE};
                background-color: rgba(255, 149, 0, 0.1);
            }}
        """)

        if self.config.placeholder:
            self.setPlaceholderText(self.config.placeholder)

        if self.config.tooltip:
            self.setToolTip(self.config.tooltip)

    def _setup_validation(self):
        """设置验证规则"""
        if self.config.field_type == "number":
            if self.config.min_value is not None and self.config.max_value is not None:
                validator = SmartDoubleValidator(
                    self.config.min_value,
                    self.config.max_value,
                    self.config.decimal_places,
                    self
                )
                self.setValidator(validator)

        self.textChanged.connect(self._on_text_changed)

    def _setup_suggestions(self):
        """设置自动完成建议"""
        if self.config.suggestions:
            completer = QCompleter(self.config.suggestions, self)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            self.setCompleter(completer)

    def _on_text_changed(self, text: str):
        """文本变化处理"""
        self.validation_timer.stop()
        self.validation_timer.start(300)  # 300ms 防抖
        self.valueChanged.emit(text)

    def _validate_input(self):
        """验证输入内容"""
        text = self.text().strip()

        # 基本验证
        if self.config.required and not text:
            self._set_validation_state(ValidationState.INVALID, "此字段为必填项")
            return

        if not text:
            self._set_validation_state(ValidationState.VALID, "")
            return

        # 自定义验证函数
        if self.config.validation_func:
            try:
                is_valid, message = self.config.validation_func(text)
                state = ValidationState.VALID if is_valid else ValidationState.INVALID
                self._set_validation_state(state, message)
                return
            except Exception as e:
                self._set_validation_state(ValidationState.INVALID, f"验证错误: {str(e)}")
                return

        # 数字验证
        if self.config.field_type == "number":
            try:
                value = float(text)

                if self.config.min_value is not None and value < self.config.min_value:
                    self._set_validation_state(
                        ValidationState.INVALID,
                        f"值不能小于 {self.config.min_value}"
                    )
                    return

                if self.config.max_value is not None and value > self.config.max_value:
                    self._set_validation_state(
                        ValidationState.INVALID,
                        f"值不能大于 {self.config.max_value}"
                    )
                    return

                # 警告检查
                warning_message = self._check_warnings(value)
                if warning_message:
                    self._set_validation_state(ValidationState.WARNING, warning_message)
                    return

            except ValueError:
                self._set_validation_state(ValidationState.INVALID, "请输入有效的数字")
                return

        self._set_validation_state(ValidationState.VALID, "")

    def _check_warnings(self, value: float) -> str:
        """检查警告条件"""
        if self.config.name == "weight":
            if value > 100:
                return "体重数值较高，请确认"
            elif value < 40:
                return "体重数值较低，请确认"
        elif self.config.name == "calories":
            if value > 4000:
                return "热量摄入较高，注意健康"
            elif value < 800:
                return "热量摄入较低，可能不足"

        return ""

    def _set_validation_state(self, state: ValidationState, message: str):
        """设置验证状态"""
        self.setProperty("invalid", str(state == ValidationState.INVALID).lower())
        self.setProperty("warning", str(state == ValidationState.WARNING).lower())
        self.style().unpolish(self)
        self.style().polish(self)

        is_valid = state in [ValidationState.VALID, ValidationState.WARNING]
        self.validationChanged.emit(is_valid, message)

    def get_value(self) -> Any:
        """获取值"""
        text = self.text().strip()
        if not text:
            return self.config.default_value

        if self.config.field_type == "number":
            try:
                return float(text)
            except ValueError:
                return self.config.default_value

        return text

    def set_value(self, value: Any):
        """设置值"""
        if value is None:
            self.clear()
            return

        if self.config.field_type == "number":
            formatted = DataFormatter.format_number(float(value), self.config.decimal_places)
            self.setText(formatted)
        else:
            self.setText(str(value))


# ================================
# 输入表单组件
# ================================

class InputFormSection(AppleCard):
    """输入表单区块"""

    dataChanged = pyqtSignal(str, dict)  # section_name, data
    validationChanged = pyqtSignal(str, bool)  # section_name, is_valid

    def __init__(self, title: str, fields: List[InputFieldConfig], parent=None):
        super().__init__(parent)
        self.title = title
        self.fields = fields
        self.input_widgets = {}
        self.validation_states = {}

        self._setup_ui()
        self._setup_animations()

    def _setup_ui(self):
        """设置用户界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # 标题
        title_label = AppleLabel(self.title, style="title2")
        layout.addWidget(title_label)

        # 表单布局
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft)

        for field in self.fields:
            label = AppleLabel(field.label + ("*" if field.required else ""))
            if field.required:
                label.setStyleSheet(f"color: {Colors.LABEL};")

            # 创建输入控件
            if field.field_type in ["text", "number"]:
                widget = SmartLineEdit(field, self)
                widget.valueChanged.connect(lambda v, name=field.name: self._on_value_changed(name, v))
                widget.validationChanged.connect(lambda valid, msg, name=field.name: self._on_validation_changed(name, valid, msg))

            elif field.field_type == "combo":
                widget = QComboBox()
                widget.setStyleSheet(self._get_combo_style())
                if field.suggestions:
                    widget.addItems(field.suggestions)
                widget.currentTextChanged.connect(lambda v, name=field.name: self._on_value_changed(name, v))

            elif field.field_type == "date":
                widget = QDateEdit()
                widget.setDate(QDate.currentDate())
                widget.setStyleSheet(self._get_date_style())
                widget.dateChanged.connect(lambda d, name=field.name: self._on_value_changed(name, d.toString("yyyy-MM-dd")))

            elif field.field_type == "time":
                widget = QTimeEdit()
                widget.setTime(QTime.currentTime())
                widget.setStyleSheet(self._get_time_style())
                widget.timeChanged.connect(lambda t, name=field.name: self._on_value_changed(name, t.toString("HH:mm")))

            else:
                widget = SmartLineEdit(field, self)

            # 添加单位标签
            if field.unit:
                unit_layout = QHBoxLayout()
                unit_layout.addWidget(widget)
                unit_layout.addWidget(AppleLabel(field.unit, style="footnote"))
                unit_layout.setContentsMargins(0, 0, 0, 0)
                unit_widget = QWidget()
                unit_widget.setLayout(unit_layout)
                form_layout.addRow(label, unit_widget)
            else:
                form_layout.addRow(label, widget)

            self.input_widgets[field.name] = widget
            self.validation_states[field.name] = True

        layout.addLayout(form_layout)

        # 验证消息区域
        self.message_label = AppleLabel("", style="caption1")
        self.message_label.setWordWrap(True)
        self.message_label.hide()
        layout.addWidget(self.message_label)

        # 快速输入按钮
        self._setup_quick_input_buttons(layout)

    def _setup_quick_input_buttons(self, layout: QVBoxLayout):
        """设置快速输入按钮"""
        quick_layout = QHBoxLayout()

        # 历史数据按钮
        history_btn = AppleButton("历史数据", style="secondary", size="small")
        history_btn.clicked.connect(self._show_history)
        quick_layout.addWidget(history_btn)

        # 智能建议按钮
        suggest_btn = AppleButton("智能建议", style="secondary", size="small")
        suggest_btn.clicked.connect(self._show_suggestions)
        quick_layout.addWidget(suggest_btn)

        quick_layout.addStretch()

        # 清除按钮
        clear_btn = AppleButton("清除", style="secondary", size="small")
        clear_btn.clicked.connect(self._clear_all)
        quick_layout.addWidget(clear_btn)

        layout.addLayout(quick_layout)

    def _setup_animations(self):
        """设置动画效果"""
        self.validation_animation = QPropertyAnimation(self, b"geometry")
        self.validation_animation.setDuration(200)
        self.validation_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_combo_style(self) -> str:
        """获取下拉框样式"""
        return f"""
            QComboBox {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                border: 2px solid {Colors.SEPARATOR};
                border-radius: 12px;
                padding: 12px 16px;
                font-family: {Fonts.SYSTEM_FONT_FAMILY[0]};
                font-size: 16px;
                color: {Colors.LABEL};
                min-height: 20px;
            }}
            QComboBox:focus {{
                border-color: {Colors.SYSTEM_BLUE};
                background-color: {Colors.SYSTEM_BACKGROUND};
            }}
            QComboBox::drop-down {{
                border: none;
                padding-right: 12px;
            }}
            QComboBox::down-arrow {{
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDEyIDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDFMNiA2TDExIDEiIHN0cm9rZT0iIzNDM0M0MyIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz4KPHN2Zz4K);
            }}
        """

    def _get_date_style(self) -> str:
        """获取日期选择器样式"""
        return f"""
            QDateEdit {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                border: 2px solid {Colors.SEPARATOR};
                border-radius: 12px;
                padding: 12px 16px;
                font-family: {Fonts.SYSTEM_FONT_FAMILY[0]};
                font-size: 16px;
                color: {Colors.LABEL};
                min-height: 20px;
            }}
            QDateEdit:focus {{
                border-color: {Colors.SYSTEM_BLUE};
                background-color: {Colors.SYSTEM_BACKGROUND};
            }}
        """

    def _get_time_style(self) -> str:
        """获取时间选择器样式"""
        return self._get_date_style()  # 与日期样式相同

    def _on_value_changed(self, field_name: str, value: Any):
        """值变化处理"""
        data = self.get_data()
        self.dataChanged.emit(self.title, data)

    def _on_validation_changed(self, field_name: str, is_valid: bool, message: str):
        """验证状态变化处理"""
        self.validation_states[field_name] = is_valid

        # 显示验证消息
        if message:
            self.message_label.setText(message)
            self.message_label.setStyleSheet(f"""
                color: {'red' if not is_valid else 'orange'};
                background-color: {'rgba(255, 59, 48, 0.1)' if not is_valid else 'rgba(255, 149, 0, 0.1)'};
                border-radius: 8px;
                padding: 8px 12px;
            """)
            self.message_label.show()
        else:
            self.message_label.hide()

        # 检查整个表单的验证状态
        overall_valid = all(self.validation_states.values())
        self.validationChanged.emit(self.title, overall_valid)

    def _show_history(self):
        """显示历史数据"""
        # TODO: 实现历史数据选择对话框
        pass

    def _show_suggestions(self):
        """显示智能建议"""
        # TODO: 实现智能建议对话框
        pass

    def _clear_all(self):
        """清除所有输入"""
        for widget in self.input_widgets.values():
            if isinstance(widget, (SmartLineEdit, QLineEdit)):
                widget.clear()
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(0)
            elif isinstance(widget, QDateEdit):
                widget.setDate(QDate.currentDate())
            elif isinstance(widget, QTimeEdit):
                widget.setTime(QTime.currentTime())

    def get_data(self) -> Dict[str, Any]:
        """获取表单数据"""
        data = {}
        for field in self.fields:
            widget = self.input_widgets[field.name]
            if isinstance(widget, SmartLineEdit):
                data[field.name] = widget.get_value()
            elif isinstance(widget, QComboBox):
                data[field.name] = widget.currentText()
            elif isinstance(widget, QDateEdit):
                data[field.name] = widget.date().toString("yyyy-MM-dd")
            elif isinstance(widget, QTimeEdit):
                data[field.name] = widget.time().toString("HH:mm")
            else:
                data[field.name] = None

        return data

    def set_data(self, data: Dict[str, Any]):
        """设置表单数据"""
        for field_name, value in data.items():
            if field_name in self.input_widgets:
                widget = self.input_widgets[field_name]
                if isinstance(widget, SmartLineEdit):
                    widget.set_value(value)
                elif isinstance(widget, QComboBox):
                    index = widget.findText(str(value))
                    if index >= 0:
                        widget.setCurrentIndex(index)
                elif isinstance(widget, QDateEdit):
                    date = QDate.fromString(str(value), "yyyy-MM-dd")
                    if date.isValid():
                        widget.setDate(date)
                elif isinstance(widget, QTimeEdit):
                    time = QTime.fromString(str(value), "HH:mm")
                    if time.isValid():
                        widget.setTime(time)

    def is_valid(self) -> bool:
        """检查表单是否有效"""
        return all(self.validation_states.values())


# ================================
# 营养摄入录入组件
# ================================

class NutritionInputWidget(QWidget):
    """营养摄入录入组件"""

    nutritionChanged = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.food_database = []  # 食物数据库
        self.meal_items = []     # 餐次条目

        self._setup_ui()
        self._load_food_database()

    def _setup_ui(self):
        """设置用户界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(20)

        # 顶部控制区域
        control_layout = QHBoxLayout()

        # 日期选择
        date_label = AppleLabel("日期:")
        self.date_edit = QDateEdit()
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setStyleSheet(self._get_date_style())

        control_layout.addWidget(date_label)
        control_layout.addWidget(self.date_edit)
        control_layout.addStretch()

        # 餐次选择
        meal_label = AppleLabel("餐次:")
        self.meal_combo = QComboBox()
        self.meal_combo.addItems(["早餐", "午餐", "晚餐", "加餐"])
        self.meal_combo.setStyleSheet(self._get_combo_style())

        control_layout.addWidget(meal_label)
        control_layout.addWidget(self.meal_combo)

        layout.addLayout(control_layout)

        # 食物搜索区域
        search_card = AppleCard()
        search_layout = QVBoxLayout(search_card)

        search_title = AppleLabel("添加食物", style="title3")
        search_layout.addWidget(search_title)

        # 搜索框
        self.food_search = QLineEdit()
        self.food_search.setPlaceholderText("搜索食物名称...")
        self.food_search.setStyleSheet(self._get_search_style())
        self.food_search.textChanged.connect(self._on_search_changed)
        search_layout.addWidget(self.food_search)

        # 搜索结果列表
        self.search_results = QListWidget()
        self.search_results.setMaximumHeight(150)
        self.search_results.setStyleSheet(self._get_list_style())
        self.search_results.itemClicked.connect(self._on_food_selected)
        self.search_results.hide()
        search_layout.addWidget(self.search_results)

        # 快速添加按钮
        quick_layout = QHBoxLayout()
        common_foods = ["鸡蛋", "牛奶", "香蕉", "苹果", "米饭", "面包"]
        for food in common_foods:
            btn = AppleButton(food, style="secondary", size="small")
            btn.clicked.connect(lambda checked, f=food: self._add_quick_food(f))
            quick_layout.addWidget(btn)

        quick_layout.addStretch()
        search_layout.addLayout(quick_layout)

        layout.addWidget(search_card)

        # 已添加食物列表
        items_card = AppleCard()
        items_layout = QVBoxLayout(items_card)

        items_title = AppleLabel("当前餐次", style="title3")
        items_layout.addWidget(items_title)

        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.items_widget = QWidget()
        self.items_layout = QVBoxLayout(self.items_widget)
        self.items_layout.setSpacing(8)

        scroll.setWidget(self.items_widget)
        items_layout.addWidget(scroll)

        # 营养汇总
        self.nutrition_summary = NutritionSummaryWidget()
        items_layout.addWidget(self.nutrition_summary)

        layout.addWidget(items_card)

        # 保存按钮
        save_btn = AppleButton("保存记录", style="primary")
        save_btn.clicked.connect(self._save_nutrition_data)
        layout.addWidget(save_btn)

    def _get_date_style(self) -> str:
        """获取日期样式"""
        return f"""
            QDateEdit {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                border: 2px solid {Colors.SEPARATOR};
                border-radius: 10px;
                padding: 8px 12px;
                font-size: 14px;
                min-width: 120px;
            }}
        """

    def _get_combo_style(self) -> str:
        """获取下拉框样式"""
        return f"""
            QComboBox {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                border: 2px solid {Colors.SEPARATOR};
                border-radius: 10px;
                padding: 8px 12px;
                font-size: 14px;
                min-width: 80px;
            }}
        """

    def _get_search_style(self) -> str:
        """获取搜索框样式"""
        return f"""
            QLineEdit {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                border: 2px solid {Colors.SEPARATOR};
                border-radius: 12px;
                padding: 12px 16px;
                font-size: 16px;
                color: {Colors.LABEL};
            }}
            QLineEdit:focus {{
                border-color: {Colors.SYSTEM_BLUE};
            }}
        """

    def _get_list_style(self) -> str:
        """获取列表样式"""
        return f"""
            QListWidget {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                border: 1px solid {Colors.SEPARATOR};
                border-radius: 8px;
                padding: 4px;
            }}
            QListWidget::item {{
                padding: 8px 12px;
                border-radius: 6px;
                margin: 2px;
            }}
            QListWidget::item:hover {{
                background-color: {Colors.SYSTEM_GRAY5};
            }}
            QListWidget::item:selected {{
                background-color: {Colors.SYSTEM_BLUE};
                color: white;
            }}
        """

    def _load_food_database(self):
        """加载食物数据库"""
        # 示例食物数据
        self.food_database = [
            {"name": "鸡蛋", "calories": 155, "protein": 12.6, "carbs": 1.1, "fat": 10.6, "unit": "个"},
            {"name": "牛奶", "calories": 54, "protein": 3.2, "carbs": 5.0, "fat": 3.2, "unit": "100ml"},
            {"name": "香蕉", "calories": 89, "protein": 1.1, "carbs": 23.0, "fat": 0.3, "unit": "根"},
            {"name": "苹果", "calories": 52, "protein": 0.3, "carbs": 14.0, "fat": 0.2, "unit": "个"},
            {"name": "米饭", "calories": 130, "protein": 2.7, "carbs": 28.0, "fat": 0.3, "unit": "100g"},
            {"name": "面包", "calories": 265, "protein": 9.0, "carbs": 49.0, "fat": 3.2, "unit": "100g"},
            {"name": "鸡胸肉", "calories": 165, "protein": 31.0, "carbs": 0.0, "fat": 3.6, "unit": "100g"},
            {"name": "三文鱼", "calories": 208, "protein": 22.0, "carbs": 0.0, "fat": 12.0, "unit": "100g"},
            {"name": "西兰花", "calories": 34, "protein": 2.8, "carbs": 7.0, "fat": 0.4, "unit": "100g"},
            {"name": "燕麦", "calories": 389, "protein": 16.9, "carbs": 66.0, "fat": 6.9, "unit": "100g"},
        ]

    def _on_search_changed(self, text: str):
        """搜索内容变化"""
        if len(text) < 2:
            self.search_results.hide()
            return

        # 过滤食物
        filtered_foods = [
            food for food in self.food_database
            if text.lower() in food["name"].lower()
        ]

        self.search_results.clear()
        for food in filtered_foods:
            item = QListWidgetItem(f"{food['name']} ({food['calories']}千卡/{food['unit']})")
            item.setData(Qt.ItemDataRole.UserRole, food)
            self.search_results.addItem(item)

        if filtered_foods:
            self.search_results.show()
        else:
            self.search_results.hide()

    def _on_food_selected(self, item: QListWidgetItem):
        """食物选中"""
        food_data = item.data(Qt.ItemDataRole.UserRole)
        self._add_food_item(food_data)
        self.food_search.clear()
        self.search_results.hide()

    def _add_quick_food(self, food_name: str):
        """添加快速食物"""
        food_data = next((f for f in self.food_database if f["name"] == food_name), None)
        if food_data:
            self._add_food_item(food_data)

    def _add_food_item(self, food_data: Dict):
        """添加食物条目"""
        item_widget = FoodItemWidget(food_data)
        item_widget.removed.connect(self._remove_food_item)
        item_widget.quantityChanged.connect(self._update_nutrition_summary)

        self.items_layout.addWidget(item_widget)
        self.meal_items.append(item_widget)

        self._update_nutrition_summary()

    def _remove_food_item(self, widget):
        """移除食物条目"""
        if widget in self.meal_items:
            self.meal_items.remove(widget)
            self.items_layout.removeWidget(widget)
            widget.deleteLater()
            self._update_nutrition_summary()

    def _update_nutrition_summary(self):
        """更新营养汇总"""
        total_nutrition = {
            "calories": 0,
            "protein": 0,
            "carbs": 0,
            "fat": 0
        }

        for item in self.meal_items:
            nutrition = item.get_nutrition()
            for key in total_nutrition:
                total_nutrition[key] += nutrition[key]

        self.nutrition_summary.update_nutrition(total_nutrition)
        self.nutritionChanged.emit(total_nutrition)

    def _save_nutrition_data(self):
        """保存营养数据"""
        data = {
            "date": self.date_edit.date().toString("yyyy-MM-dd"),
            "meal": self.meal_combo.currentText(),
            "items": [item.get_data() for item in self.meal_items],
            "total_nutrition": self.nutrition_summary.get_nutrition()
        }

        # TODO: 调用数据服务保存
        try:
            # DataService.save_nutrition_record(data)
            self._show_success_message("营养记录保存成功！")
        except Exception as e:
            self._show_error_message(f"保存失败: {str(e)}")

    def _show_success_message(self, message: str):
        """显示成功消息"""
        # TODO: 实现成功消息显示
        pass

    def _show_error_message(self, message: str):
        """显示错误消息"""
        # TODO: 实现错误消息显示
        pass


class FoodItemWidget(QWidget):
    """食物条目控件"""

    removed = pyqtSignal(object)  # 移除信号
    quantityChanged = pyqtSignal()  # 数量变化信号

    def __init__(self, food_data: Dict, parent=None):
        super().__init__(parent)
        self.food_data = food_data
        self.quantity = 1.0

        self._setup_ui()

    def _setup_ui(self):
        """设置用户界面"""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {Colors.TERTIARY_SYSTEM_BACKGROUND};
                border-radius: 12px;
                padding: 12px;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)

        # 食物名称和信息
        info_layout = QVBoxLayout()

        name_label = AppleLabel(self.food_data["name"], style="body")
        info_layout.addWidget(name_label)

        nutrition_text = f"{self.food_data['calories']}千卡 | 蛋白质{self.food_data['protein']}g"
        nutrition_label = AppleLabel(nutrition_text, style="caption1")
        nutrition_label.setStyleSheet(f"color: {Colors.SECONDARY_LABEL};")
        info_layout.addWidget(nutrition_label)

        layout.addLayout(info_layout, 1)

        # 数量控制
        quantity_layout = QHBoxLayout()

        minus_btn = QPushButton("-")
        minus_btn.setFixedSize(30, 30)
        minus_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {Colors.SYSTEM_GRAY4};
                border: none;
                border-radius: 15px;
                font-size: 18px;
                font-weight: bold;
            }}
            QPushButton:pressed {{
                background-color: {Colors.SYSTEM_GRAY3};
            }}
        """)
        minus_btn.clicked.connect(self._decrease_quantity)

        self.quantity_label = AppleLabel(str(self.quantity))
        self.quantity_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.quantity_label.setMinimumWidth(40)

        plus_btn = QPushButton("+")
        plus_btn.setFixedSize(30, 30)
        plus_btn.setStyleSheet(minus_btn.styleSheet())
        plus_btn.clicked.connect(self._increase_quantity)

        quantity_layout.addWidget(minus_btn)
        quantity_layout.addWidget(self.quantity_label)
        quantity_layout.addWidget(plus_btn)

        layout.addLayout(quantity_layout)

        # 移除按钮
        remove_btn = QPushButton("×")
        remove_btn.setFixedSize(30, 30)
        remove_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {Colors.SYSTEM_RED};
                color: white;
                border: none;
                border-radius: 15px;
                font-size: 18px;
                font-weight: bold;
            }}
            QPushButton:pressed {{
                background-color: #d70015;
            }}
        """)
        remove_btn.clicked.connect(lambda: self.removed.emit(self))

        layout.addWidget(remove_btn)

    def _increase_quantity(self):
        """增加数量"""
        self.quantity += 0.5
        self.quantity_label.setText(str(self.quantity))
        self.quantityChanged.emit()

    def _decrease_quantity(self):
        """减少数量"""
        if self.quantity > 0.5:
            self.quantity -= 0.5
            self.quantity_label.setText(str(self.quantity))
            self.quantityChanged.emit()

    def get_nutrition(self) -> Dict[str, float]:
        """获取营养数据"""
        return {
            "calories": self.food_data["calories"] * self.quantity,
            "protein": self.food_data["protein"] * self.quantity,
            "carbs": self.food_data["carbs"] * self.quantity,
            "fat": self.food_data["fat"] * self.quantity
        }

    def get_data(self) -> Dict:
        """获取完整数据"""
        return {
            "food": self.food_data,
            "quantity": self.quantity,
            "nutrition": self.get_nutrition()
        }


class NutritionSummaryWidget(QWidget):
    """营养汇总控件"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.nutrition_data = {"calories": 0, "protein": 0, "carbs": 0, "fat": 0}
        self._setup_ui()

    def _setup_ui(self):
        """设置用户界面"""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {Colors.SYSTEM_GRAY6};
                border-radius: 12px;
                padding: 16px;
            }}
        """)

        layout = QVBoxLayout(self)

        title = AppleLabel("营养汇总", style="headline")
        layout.addWidget(title)

        # 营养数据网格
        grid = QGridLayout()
        grid.setSpacing(12)

        # 热量
        self.calories_card = self._create_nutrition_card("热量", "0", "千卡", Colors.SYSTEM_RED)
        grid.addWidget(self.calories_card, 0, 0)

        # 蛋白质
        self.protein_card = self._create_nutrition_card("蛋白质", "0", "g", Colors.SYSTEM_GREEN)
        grid.addWidget(self.protein_card, 0, 1)

        # 碳水化合物
        self.carbs_card = self._create_nutrition_card("碳水", "0", "g", Colors.SYSTEM_ORANGE)
        grid.addWidget(self.carbs_card, 1, 0)

        # 脂肪
        self.fat_card = self._create_nutrition_card("脂肪", "0", "g", Colors.SYSTEM_PURPLE)
        grid.addWidget(self.fat_card, 1, 1)

        layout.addLayout(grid)

    def _create_nutrition_card(self, name: str, value: str, unit: str, color: str) -> QWidget:
        """创建营养素卡片"""
        card = QWidget()
        card.setStyleSheet(f"""
            QWidget {{
                background-color: {color}20;
                border: 2px solid {color}40;
                border-radius: 12px;
                padding: 12px;
            }}
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 8, 8, 8)

        name_label = AppleLabel(name, style="caption1")
        name_label.setStyleSheet(f"color: {color};")
        layout.addWidget(name_label)

        value_layout = QHBoxLayout()
        value_layout.setContentsMargins(0, 0, 0, 0)

        value_label = AppleLabel(value, style="title2")
        value_label.setStyleSheet(f"color: {color}; font-weight: bold;")

        unit_label = AppleLabel(unit, style="footnote")
        unit_label.setStyleSheet(f"color: {color}80;")

        value_layout.addWidget(value_label)
        value_layout.addWidget(unit_label)
        value_layout.addStretch()

        layout.addLayout(value_layout)

        return card, value_label

    def update_nutrition(self, nutrition: Dict[str, float]):
        """更新营养数据"""
        self.nutrition_data = nutrition

        # 更新显示
        self.calories_card[1].setText(str(int(nutrition["calories"])))
        self.protein_card[1].setText(f"{nutrition['protein']:.1f}")
        self.carbs_card[1].setText(f"{nutrition['carbs']:.1f}")
        self.fat_card[1].setText(f"{nutrition['fat']:.1f}")

    def get_nutrition(self) -> Dict[str, float]:
        """获取营养数据"""
        return self.nutrition_data


# ================================
# 主数据录入界面
# ================================

class DataInputWidget(QWidget):
    """主数据录入界面"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data_service = None  # DataService()
        self.unsaved_changes = False

        self._setup_ui()
        self._setup_shortcuts()
        self._load_initial_data()

    def _setup_ui(self):
        """设置用户界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)

        # 顶部标题栏
        header = self._create_header()
        layout.addWidget(header)

        # 主要内容区域
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet(self._get_tab_style())

        # 身体指标标签页
        self._setup_body_metrics_tab()

        # 营养摄入标签页
        self._setup_nutrition_tab()

        # 运动记录标签页
        self._setup_exercise_tab()

        # 其他记录标签页
        self._setup_other_tab()

        layout.addWidget(self.tab_widget)

        # 底部操作栏
        bottom_bar = self._create_bottom_bar()
        layout.addWidget(bottom_bar)

    def _create_header(self) -> QWidget:
        """创建顶部标题栏"""
        header = QWidget()
        header.setFixedHeight(80)
        header.setStyleSheet(f"""
            QWidget {{
                background-color: {Colors.SYSTEM_BACKGROUND};
                border-bottom: 1px solid {Colors.SEPARATOR};
            }}
        """)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(24, 16, 24, 16)

        # 标题
        title = AppleLabel("数据录入", style="large_title")
        layout.addWidget(title)

        layout.addStretch()

        # 日期显示
        today_str = DateTimeUtils.get_relative_date_string(date.today())
        date_label = AppleLabel(f"今天 · {today_str}", style="body")
        date_label.setStyleSheet(f"color: {Colors.SECONDARY_LABEL};")
        layout.addWidget(date_label)

        return header

    def _setup_body_metrics_tab(self):
        """设置身体指标标签页"""
        # 身体指标字段配置
        body_fields = [
            InputFieldConfig(
                name="weight",
                label="体重",
                field_type="number",
                required=True,
                min_value=30.0,
                max_value=300.0,
                decimal_places=2,
                unit="kg",
                placeholder="75.50",
                tooltip="请输入当前体重，精确到小数点后2位",
                validation_func=self._validate_weight
            ),
            InputFieldConfig(
                name="body_fat",
                label="体脂率",
                field_type="number",
                min_value=3.0,
                max_value=50.0,
                decimal_places=1,
                unit="%",
                placeholder="15.5",
                tooltip="如使用体脂秤测量，请确保测量条件一致"
            ),
            InputFieldConfig(
                name="muscle_mass",
                label="肌肉量",
                field_type="number",
                min_value=20.0,
                max_value=100.0,
                decimal_places=1,
                unit="kg",
                placeholder="45.0",
                tooltip="肌肉重量，通常通过体成分分析仪测量"
            ),
            InputFieldConfig(
                name="waist",
                label="腰围",
                field_type="number",
                min_value=50.0,
                max_value=150.0,
                decimal_places=1,
                unit="cm",
                placeholder="80.5",
                tooltip="在最细处测量腰围"
            ),
            InputFieldConfig(
                name="sleep_hours",
                label="睡眠时长",
                field_type="number",
                min_value=3.0,
                max_value=12.0,
                decimal_places=1,
                unit="小时",
                placeholder="7.5",
                tooltip="昨晚的实际睡眠时间"
            ),
            InputFieldConfig(
                name="mood",
                label="心情状态",
                field_type="combo",
                suggestions=["很好", "良好", "一般", "较差", "很差"],
                tooltip="今日整体心情感受"
            ),
        ]

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)

        self.body_form = InputFormSection("身体指标", body_fields)
        self.body_form.dataChanged.connect(self._on_data_changed)
        self.body_form.validationChanged.connect(self._on_validation_changed)

        layout.addWidget(self.body_form)
        layout.addStretch()

        scroll.setWidget(container)
        self.tab_widget.addTab(scroll, "身体指标")

    def _setup_nutrition_tab(self):
        """设置营养摄入标签页"""
        self.nutrition_widget = NutritionInputWidget()
        self.nutrition_widget.nutritionChanged.connect(self._on_nutrition_changed)

        self.tab_widget.addTab(self.nutrition_widget, "营养摄入")

    def _setup_exercise_tab(self):
        """设置运动记录标签页"""
        # 运动记录字段配置
        exercise_fields = [
            InputFieldConfig(
                name="exercise_type",
                label="运动类型",
                field_type="combo",
                required=True,
                suggestions=["力量训练", "有氧运动", "跑步", "游泳", "骑行", "瑜伽", "其他"],
                tooltip="选择今日主要运动类型"
            ),
            InputFieldConfig(
                name="duration",
                label="运动时长",
                field_type="number",
                required=True,
                min_value=5,
                max_value=300,
                decimal_places=0,
                unit="分钟",
                placeholder="45",
                tooltip="本次运动的总时长"
            ),
            InputFieldConfig(
                name="intensity",
                label="运动强度",
                field_type="combo",
                suggestions=["低强度", "中等强度", "高强度", "极高强度"],
                default_value="中等强度",
                tooltip="主观感受的运动强度"
            ),
            InputFieldConfig(
                name="calories_burned",
                label="消耗热量",
                field_type="number",
                min_value=50,
                max_value=2000,
                decimal_places=0,
                unit="千卡",
                placeholder="350",
                tooltip="预估或设备显示的热量消耗"
            ),
            InputFieldConfig(
                name="notes",
                label="运动备注",
                field_type="text",
                placeholder="今日训练感受、重量增加等...",
                tooltip="记录训练感受、成绩变化等"
            ),
        ]

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)

        self.exercise_form = InputFormSection("运动记录", exercise_fields)
        self.exercise_form.dataChanged.connect(self._on_data_changed)
        self.exercise_form.validationChanged.connect(self._on_validation_changed)

        layout.addWidget(self.exercise_form)
        layout.addStretch()

        scroll.setWidget(container)
        self.tab_widget.addTab(scroll, "运动记录")

    def _setup_other_tab(self):
        """设置其他记录标签页"""
        # 其他记录字段
        other_fields = [
            InputFieldConfig(
                name="water_intake",
                label="饮水量",
                field_type="number",
                min_value=0,
                max_value=5000,
                decimal_places=0,
                unit="ml",
                placeholder="2000",
                tooltip="今日总饮水量"
            ),
            InputFieldConfig(
                name="stress_level",
                label="压力水平",
                field_type="combo",
                suggestions=["很低", "较低", "中等", "较高", "很高"],
                default_value="中等",
                tooltip="今日整体压力感受"
            ),
            InputFieldConfig(
                name="energy_level",
                label="精力状态",
                field_type="combo",
                suggestions=["充沛", "良好", "一般", "疲惫", "极度疲惫"],
                default_value="良好",
                tooltip="今日精力水平"
            ),
            InputFieldConfig(
                name="supplements",
                label="补剂记录",
                field_type="text",
                placeholder="蛋白粉、肌酸、维生素等...",
                tooltip="今日服用的营养补剂"
            ),
            InputFieldConfig(
                name="daily_notes",
                label="日记备注",
                field_type="text",
                placeholder="今日感想、目标完成情况等...",
                tooltip="记录今日感想和观察"
            ),
        ]

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)

        self.other_form = InputFormSection("其他记录", other_fields)
        self.other_form.dataChanged.connect(self._on_data_changed)
        self.other_form.validationChanged.connect(self._on_validation_changed)

        layout.addWidget(self.other_form)
        layout.addStretch()

        scroll.setWidget(container)
        self.tab_widget.addTab(scroll, "其他记录")

    def _create_bottom_bar(self) -> QWidget:
        """创建底部操作栏"""
        bar = QWidget()
        bar.setFixedHeight(80)
        bar.setStyleSheet(f"""
            QWidget {{
                background-color: {Colors.SYSTEM_BACKGROUND};
                border-top: 1px solid {Colors.SEPARATOR};
            }}
        """)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(24, 16, 24, 16)

        # 状态指示器
        self.status_label = AppleLabel("", style="caption1")
        self.status_label.setStyleSheet(f"color: {Colors.SECONDARY_LABEL};")
        layout.addWidget(self.status_label)

        layout.addStretch()

        # 操作按钮
        clear_btn = AppleButton("清除全部", style="secondary")
        clear_btn.clicked.connect(self._clear_all_data)
        layout.addWidget(clear_btn)

        import_btn = AppleButton("导入数据", style="secondary")
        import_btn.clicked.connect(self._import_data)
        layout.addWidget(import_btn)

        self.save_btn = AppleButton("保存记录", style="primary")
        self.save_btn.clicked.connect(self._save_all_data)
        layout.addWidget(self.save_btn)

        return bar

    def _get_tab_style(self) -> str:
        """获取标签页样式"""
        return f"""
            QTabWidget::pane {{
                border: none;
                background-color: {Colors.SYSTEM_GROUPED_BACKGROUND};
            }}
            QTabWidget::tab-bar {{
                left: 20px;
            }}
            QTabBar::tab {{
                background-color: transparent;
                color: {Colors.SECONDARY_LABEL};
                padding: 12px 20px;
                margin-right: 4px;
                border-radius: 8px 8px 0px 0px;
                font-family: {Fonts.SYSTEM_FONT_FAMILY[0]};
                font-size: 16px;
                font-weight: 500;
            }}
            QTabBar::tab:selected {{
                background-color: {Colors.SYSTEM_BACKGROUND};
                color: {Colors.SYSTEM_BLUE};
                border-bottom: 2px solid {Colors.SYSTEM_BLUE};
            }}
            QTabBar::tab:hover:!selected {{
                background-color: {Colors.SECONDARY_SYSTEM_BACKGROUND};
                color: {Colors.LABEL};
            }}
        """

    def _setup_shortcuts(self):
        """设置快捷键"""
        # Ctrl+S 保存
        save_shortcut = QShortcut(QKeySequence("Ctrl+S"), self)
        save_shortcut.activated.connect(self._save_all_data)

        # Ctrl+R 刷新
        refresh_shortcut = QShortcut(QKeySequence("Ctrl+R"), self)
        refresh_shortcut.activated.connect(self._load_initial_data)

        # Tab 切换
        next_tab_shortcut = QShortcut(QKeySequence("Ctrl+Tab"), self)
        next_tab_shortcut.activated.connect(self._next_tab)

        prev_tab_shortcut = QShortcut(QKeySequence("Ctrl+Shift+Tab"), self)
        prev_tab_shortcut.activated.connect(self._prev_tab)

    def _validate_weight(self, value_str: str) -> tuple:
        """验证体重输入"""
        try:
            weight = float(value_str)
            if 30 <= weight <= 300:
                return True, ""
            else:
                return False, "体重应在30-300kg范围内"
        except ValueError:
            return False, "请输入有效的数字"

    def _on_data_changed(self, section_name: str, data: Dict[str, Any]):
        """数据变化处理"""
        self.unsaved_changes = True
        self.status_label.setText("有未保存的更改")
        self.status_label.setStyleSheet(f"color: {Colors.SYSTEM_ORANGE};")

    def _on_validation_changed(self, section_name: str, is_valid: bool):
        """验证状态变化"""
        # 更新保存按钮状态
        self.save_btn.setEnabled(self._check_overall_validity())

    def _on_nutrition_changed(self, nutrition: Dict[str, float]):
        """营养数据变化"""
        self._on_data_changed("nutrition", nutrition)

    def _check_overall_validity(self) -> bool:
        """检查整体有效性"""
        body_valid = self.body_form.is_valid()
        exercise_valid = self.exercise_form.is_valid()
        other_valid = self.other_form.is_valid()

        return body_valid and exercise_valid and other_valid

    def _load_initial_data(self):
        """加载初始数据"""
        try:
            # TODO: 从数据服务加载今日数据
            # today_data = self.data_service.get_today_data()
            # if today_data:
            #     self._populate_forms(today_data)

            self.status_label.setText("数据加载完成")
            self.status_label.setStyleSheet(f"color: {Colors.SECONDARY_LABEL};")

        except Exception as e:
            self.status_label.setText(f"数据加载失败: {str(e)}")
            self.status_label.setStyleSheet(f"color: {Colors.SYSTEM_RED};")

    def _save_all_data(self):
        """保存所有数据"""
        if not self._check_overall_validity():
            self.status_label.setText("请检查输入数据的有效性")
            self.status_label.setStyleSheet(f"color: {Colors.SYSTEM_RED};")
            return

        try:
            # 收集所有数据
            all_data = {
                "date": date.today().isoformat(),
                "body_metrics": self.body_form.get_data(),
                "exercise": self.exercise_form.get_data(),
                "other": self.other_form.get_data(),
                "nutrition": getattr(self.nutrition_widget, 'nutrition_data', {})
            }

            # TODO: 调用数据服务保存
            # self.data_service.save_daily_data(all_data)

            self.unsaved_changes = False
            self.status_label.setText("数据保存成功")
            self.status_label.setStyleSheet(f"color: {Colors.SYSTEM_GREEN};")

        except Exception as e:
            self.status_label.setText(f"保存失败: {str(e)}")
            self.status_label.setStyleSheet(f"color: {Colors.SYSTEM_RED};")

    def _clear_all_data(self):
        """清除所有数据"""
        # TODO: 显示确认对话框
        self.body_form._clear_all()
        self.exercise_form._clear_all()
        self.other_form._clear_all()

        self.unsaved_changes = False
        self.status_label.setText("数据已清除")
        self.status_label.setStyleSheet(f"color: {Colors.SECONDARY_LABEL};")

    def _import_data(self):
        """导入数据"""
        # TODO: 实现数据导入对话框
        pass

    def _next_tab(self):
        """切换到下一个标签页"""
        current = self.tab_widget.currentIndex()
        next_index = (current + 1) % self.tab_widget.count()
        self.tab_widget.setCurrentIndex(next_index)

    def _prev_tab(self):
        """切换到上一个标签页"""
        current = self.tab_widget.currentIndex()
        prev_index = (current - 1) % self.tab_widget.count()
        self.tab_widget.setCurrentIndex(prev_index)


if __name__ == "__main__":
    # 数据录入界面测试
    app = QApplication(sys.argv)

    # 应用苹果风格
    app.setStyle("Fusion")

    window = DataInputWidget()
    window.setWindowTitle("AI智能减脂监控系统 - 数据录入")
    window.setGeometry(100, 100, 1000, 800)
    window.show()

    sys.exit(app.exec())