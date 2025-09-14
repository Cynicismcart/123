"""
AI智能减脂监控系统 - 苹果风格设置界面系统
文件位置: src/fitness_tracker/ui/settings.py

功能特性:
- 完整的用户设置管理界面
- 苹果iOS风格的设置分组和布局
- 个人信息和健康目标配置
- 应用程序主题和偏好设置
- AI模型和预测参数调整
- 数据导入导出和备份管理
- 隐私安全和权限控制
- 高级开发者选项
- 实时设置预览和验证
- 平滑动画和响应式设计
"""

import sys
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable, Union
from datetime import datetime, date
from enum import Enum

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout,
    QScrollArea, QGroupBox, QLabel, QPushButton, QLineEdit, QTextEdit,
    QComboBox, QSpinBox, QDoubleSpinBox, QSlider, QCheckBox, QRadioButton,
    QButtonGroup, QProgressBar, QFileDialog, QMessageBox, QDialog,
    QDialogButtonBox, QFrame, QSizePolicy, QApplication, QTabWidget,
    QDateEdit, QTimeEdit, QFontComboBox, QColorDialog, QSplitter
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve,
    QRect, QSize, QSettings, QStandardPaths, QUrl, QDate
)
from PyQt6.QtGui import (
    QFont, QPixmap, QIcon, QPalette, QColor, QPainter, QLinearGradient,
    QBrush, QPen, QDesktopServices, QAction, QValidator
)

# 导入自定义模块
try:
    from ..core import (
        settings, get_settings, FitnessCalculator, DataFormatter,
        DateTimeUtils, FileUtils, CryptoUtils, ValidationError,
        ThemeConstants, AppConstants, get_core_info
    )
    from .styles.apple_theme import AppleStyleSheet
    from .widgets.apple_button import AppleButton
    from .widgets.apple_card import AppleCard
    from .widgets.input_field import AppleInputField
    from .widgets.progress_ring import ProgressRing
except ImportError as e:
    print(f"Import error in settings.py: {e}")
    sys.exit(1)


class SettingsCategory(Enum):
    """设置分类枚举"""
    PERSONAL = "personal"
    APPEARANCE = "appearance"
    HEALTH = "health"
    AI_MODELS = "ai_models"
    DATA = "data"
    PRIVACY = "privacy"
    NOTIFICATIONS = "notifications"
    ADVANCED = "advanced"
    ABOUT = "about"


class SettingsPage(QWidget):
    """
    苹果风格设置页面主类

    功能特性:
    - iOS风格的设置分组界面
    - 实时设置预览和应用
    - 数据验证和错误处理
    - 设置导入导出功能
    - 动画过渡效果
    """

    # 信号定义
    settings_changed = pyqtSignal(str, object)  # 设置项, 新值
    theme_changed = pyqtSignal(str)  # 新主题
    restart_required = pyqtSignal(str)  # 需要重启的原因

    def __init__(self, parent=None):
        super().__init__(parent)

        self.logger = logging.getLogger(__name__)
        self.current_settings = get_settings()
        self.pending_changes = {}  # 待应用的更改
        self.validation_errors = {}  # 验证错误

        # UI组件
        self.scroll_area = None
        self.settings_tabs = None
        self.apply_button = None
        self.reset_button = None
        self.export_button = None
        self.import_button = None

        # 动画
        self.fade_animation = None
        self.slide_animation = None

        self.init_ui()
        self.load_current_settings()
        self.setup_connections()
        self.apply_theme()

        self.logger.info("设置页面初始化完成")

    def init_ui(self):
        """初始化用户界面"""
        self.setObjectName("SettingsPage")

        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 创建标题栏
        title_bar = self.create_title_bar()
        main_layout.addWidget(title_bar)

        # 创建内容区域
        content_widget = self.create_content_area()
        main_layout.addWidget(content_widget, 1)

        # 创建底部按钮栏
        button_bar = self.create_button_bar()
        main_layout.addWidget(button_bar)

    def create_title_bar(self) -> QWidget:
        """创建标题栏"""
        title_bar = QWidget()
        title_bar.setObjectName("SettingsTitleBar")
        title_bar.setFixedHeight(60)

        layout = QHBoxLayout(title_bar)
        layout.setContentsMargins(24, 0, 24, 0)

        # 设置标题
        title_label = QLabel("设置")
        title_label.setObjectName("SettingsTitle")
        title_label.setFont(QFont("SF Pro Display", 24, QFont.Weight.Bold))

        # 搜索框
        search_field = AppleInputField("搜索设置...")
        search_field.setFixedWidth(300)
        search_field.textChanged.connect(self.filter_settings)

        layout.addWidget(title_label)
        layout.addStretch()
        layout.addWidget(search_field)

        return title_bar

    def create_content_area(self) -> QWidget:
        """创建设置内容区域"""
        # 创建选项卡容器
        self.settings_tabs = QTabWidget()
        self.settings_tabs.setObjectName("SettingsTabs")
        self.settings_tabs.setTabPosition(QTabWidget.TabPosition.West)
        self.settings_tabs.setTabShape(QTabWidget.TabShape.Rounded)

        # 添加各个设置页面
        self.add_personal_settings()
        self.add_appearance_settings()
        self.add_health_settings()
        self.add_ai_model_settings()
        self.add_data_settings()
        self.add_privacy_settings()
        self.add_notifications_settings()
        self.add_advanced_settings()
        self.add_about_page()

        return self.settings_tabs

    def add_personal_settings(self):
        """添加个人信息设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setObjectName("PersonalSettingsPage")

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 个人信息卡片
        personal_card = AppleCard("个人信息")
        personal_layout = QFormLayout()

        # 姓名
        self.name_field = AppleInputField()
        self.name_field.setPlaceholderText("请输入您的姓名")
        personal_layout.addRow("姓名:", self.name_field)

        # 性别
        gender_layout = QHBoxLayout()
        self.gender_group = QButtonGroup()

        male_radio = QRadioButton("男性")
        female_radio = QRadioButton("女性")
        male_radio.setObjectName("GenderRadio")
        female_radio.setObjectName("GenderRadio")

        self.gender_group.addButton(male_radio, 0)
        self.gender_group.addButton(female_radio, 1)

        gender_layout.addWidget(male_radio)
        gender_layout.addWidget(female_radio)
        gender_layout.addStretch()

        personal_layout.addRow("性别:", gender_layout)

        # 出生日期
        self.birth_date = QDateEdit()
        self.birth_date.setDate(QDate(1990, 1, 1))
        self.birth_date.setMaximumDate(QDate.currentDate())
        self.birth_date.setCalendarPopup(True)
        personal_layout.addRow("出生日期:", self.birth_date)

        # 身高
        height_layout = QHBoxLayout()
        self.height_spinbox = QDoubleSpinBox()
        self.height_spinbox.setRange(100.0, 250.0)
        self.height_spinbox.setSuffix(" cm")
        self.height_spinbox.setDecimals(1)
        self.height_unit_combo = QComboBox()
        self.height_unit_combo.addItems(["厘米", "英尺"])

        height_layout.addWidget(self.height_spinbox, 2)
        height_layout.addWidget(self.height_unit_combo, 1)
        personal_layout.addRow("身高:", height_layout)

        # 活动水平
        self.activity_combo = QComboBox()
        self.activity_combo.addItems([
            "久坐 - 很少运动",
            "轻度活跃 - 每周1-3天轻度运动",
            "中度活跃 - 每周3-5天中等运动",
            "高度活跃 - 每周6-7天高强度运动",
            "极度活跃 - 每天高强度运动或体力工作"
        ])
        personal_layout.addRow("活动水平:", self.activity_combo)

        personal_card.set_content_layout(personal_layout)
        layout.addWidget(personal_card)

        # 健康目标卡片
        goals_card = AppleCard("健康目标")
        goals_layout = QFormLayout()

        # 主要目标
        self.goal_combo = QComboBox()
        self.goal_combo.addItems([
            "减脂塑形",
            "增肌增重",
            "维持体重",
            "提高体能",
            "健康管理"
        ])
        goals_layout.addRow("主要目标:", self.goal_combo)

        # 目标体重
        self.target_weight = QDoubleSpinBox()
        self.target_weight.setRange(30.0, 200.0)
        self.target_weight.setSuffix(" kg")
        self.target_weight.setDecimals(1)
        goals_layout.addRow("目标体重:", self.target_weight)

        # 目标体脂率
        self.target_body_fat = QDoubleSpinBox()
        self.target_body_fat.setRange(3.0, 50.0)
        self.target_body_fat.setSuffix(" %")
        self.target_body_fat.setDecimals(1)
        goals_layout.addRow("目标体脂率:", self.target_body_fat)

        # 每周减重目标
        self.weekly_goal = QDoubleSpinBox()
        self.weekly_goal.setRange(0.1, 2.0)
        self.weekly_goal.setSuffix(" kg/周")
        self.weekly_goal.setDecimals(1)
        goals_layout.addRow("每周目标:", self.weekly_goal)

        goals_card.set_content_layout(goals_layout)
        layout.addWidget(goals_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "👤 个人信息")

    def add_appearance_settings(self):
        """添加外观设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 主题设置卡片
        theme_card = AppleCard("主题外观")
        theme_layout = QVBoxLayout()

        # 主题选择
        theme_group_layout = QHBoxLayout()
        self.theme_group = QButtonGroup()

        light_btn = QRadioButton("浅色模式")
        dark_btn = QRadioButton("深色模式")
        auto_btn = QRadioButton("跟随系统")

        light_btn.setObjectName("ThemeRadio")
        dark_btn.setObjectName("ThemeRadio")
        auto_btn.setObjectName("ThemeRadio")

        self.theme_group.addButton(light_btn, 0)
        self.theme_group.addButton(dark_btn, 1)
        self.theme_group.addButton(auto_btn, 2)

        theme_group_layout.addWidget(light_btn)
        theme_group_layout.addWidget(dark_btn)
        theme_group_layout.addWidget(auto_btn)
        theme_group_layout.addStretch()

        theme_layout.addWidget(QLabel("主题模式:"))
        theme_layout.addLayout(theme_group_layout)

        # 主题预览
        preview_label = QLabel("主题预览")
        preview_label.setObjectName("SectionLabel")
        theme_layout.addWidget(preview_label)

        self.theme_preview = self.create_theme_preview()
        theme_layout.addWidget(self.theme_preview)

        theme_card.set_content_layout(theme_layout)
        layout.addWidget(theme_card)

        # 字体设置卡片
        font_card = AppleCard("字体设置")
        font_layout = QFormLayout()

        # 系统字体
        self.font_combo = QFontComboBox()
        font_layout.addRow("系统字体:", self.font_combo)

        # 字体大小
        self.font_size_slider = QSlider(Qt.Orientation.Horizontal)
        self.font_size_slider.setRange(10, 20)
        self.font_size_slider.setValue(14)
        self.font_size_label = QLabel("14")

        font_size_layout = QHBoxLayout()
        font_size_layout.addWidget(self.font_size_slider, 3)
        font_size_layout.addWidget(self.font_size_label, 1)

        font_layout.addRow("字体大小:", font_size_layout)

        font_card.set_content_layout(font_layout)
        layout.addWidget(font_card)

        # 显示设置卡片
        display_card = AppleCard("显示设置")
        display_layout = QFormLayout()

        # 动画效果
        self.animation_checkbox = QCheckBox("启用动画效果")
        self.animation_checkbox.setChecked(True)
        display_layout.addRow("", self.animation_checkbox)

        # 高对比度
        self.high_contrast_checkbox = QCheckBox("高对比度模式")
        display_layout.addRow("", self.high_contrast_checkbox)

        # 减少透明度
        self.reduce_transparency_checkbox = QCheckBox("减少透明度")
        display_layout.addRow("", self.reduce_transparency_checkbox)

        display_card.set_content_layout(display_layout)
        layout.addWidget(display_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "🎨 外观")

    def add_health_settings(self):
        """添加健康设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 营养目标卡片
        nutrition_card = AppleCard("营养目标")
        nutrition_layout = QFormLayout()

        # 每日热量目标
        self.calorie_goal = QSpinBox()
        self.calorie_goal.setRange(800, 5000)
        self.calorie_goal.setSuffix(" kcal")
        nutrition_layout.addRow("每日热量目标:", self.calorie_goal)

        # 蛋白质目标
        self.protein_goal = QDoubleSpinBox()
        self.protein_goal.setRange(0.5, 5.0)
        self.protein_goal.setSuffix(" g/kg")
        self.protein_goal.setDecimals(1)
        nutrition_layout.addRow("蛋白质目标:", self.protein_goal)

        # 宏量营养素比例
        macro_label = QLabel("宏量营养素比例")
        macro_label.setObjectName("SectionLabel")
        nutrition_layout.addRow("", macro_label)

        # 蛋白质比例
        self.protein_ratio_slider = QSlider(Qt.Orientation.Horizontal)
        self.protein_ratio_slider.setRange(15, 40)
        self.protein_ratio_slider.setValue(25)
        self.protein_ratio_label = QLabel("25%")

        protein_layout = QHBoxLayout()
        protein_layout.addWidget(self.protein_ratio_slider, 3)
        protein_layout.addWidget(self.protein_ratio_label, 1)
        nutrition_layout.addRow("蛋白质:", protein_layout)

        # 碳水化合物比例
        self.carb_ratio_slider = QSlider(Qt.Orientation.Horizontal)
        self.carb_ratio_slider.setRange(30, 70)
        self.carb_ratio_slider.setValue(45)
        self.carb_ratio_label = QLabel("45%")

        carb_layout = QHBoxLayout()
        carb_layout.addWidget(self.carb_ratio_slider, 3)
        carb_layout.addWidget(self.carb_ratio_label, 1)
        nutrition_layout.addRow("碳水化合物:", carb_layout)

        # 脂肪比例
        self.fat_ratio_slider = QSlider(Qt.Orientation.Horizontal)
        self.fat_ratio_slider.setRange(15, 40)
        self.fat_ratio_slider.setValue(30)
        self.fat_ratio_label = QLabel("30%")

        fat_layout = QHBoxLayout()
        fat_layout.addWidget(self.fat_ratio_slider, 3)
        fat_layout.addWidget(self.fat_ratio_label, 1)
        nutrition_layout.addRow("脂肪:", fat_layout)

        nutrition_card.set_content_layout(nutrition_layout)
        layout.addWidget(nutrition_card)

        # 运动设置卡片
        exercise_card = AppleCard("运动设置")
        exercise_layout = QFormLayout()

        # 每周运动目标
        self.weekly_exercise_goal = QSpinBox()
        self.weekly_exercise_goal.setRange(1, 14)
        self.weekly_exercise_goal.setSuffix(" 次")
        exercise_layout.addRow("每周运动目标:", self.weekly_exercise_goal)

        # 单次运动时长目标
        self.exercise_duration_goal = QSpinBox()
        self.exercise_duration_goal.setRange(15, 180)
        self.exercise_duration_goal.setSuffix(" 分钟")
        exercise_layout.addRow("单次运动时长:", self.exercise_duration_goal)

        # 偏好运动类型
        self.preferred_exercises = QComboBox()
        self.preferred_exercises.addItems([
            "有氧运动",
            "力量训练",
            "有氧+力量结合",
            "瑜伽/拉伸",
            "户外运动",
            "团体运动"
        ])
        exercise_layout.addRow("偏好运动类型:", self.preferred_exercises)

        exercise_card.set_content_layout(exercise_layout)
        layout.addWidget(exercise_card)

        # 健康监控卡片
        monitoring_card = AppleCard("健康监控")
        monitoring_layout = QFormLayout()

        # 自动记录体重
        self.auto_weight_checkbox = QCheckBox("启用智能体重趋势分析")
        monitoring_layout.addRow("", self.auto_weight_checkbox)

        # 心率监控
        self.heart_rate_checkbox = QCheckBox("启用心率区间监控")
        monitoring_layout.addRow("", self.heart_rate_checkbox)

        # 睡眠质量跟踪
        self.sleep_tracking_checkbox = QCheckBox("启用睡眠质量评估")
        monitoring_layout.addRow("", self.sleep_tracking_checkbox)

        monitoring_card.set_content_layout(monitoring_layout)
        layout.addWidget(monitoring_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "💪 健康")

    def add_ai_model_settings(self):
        """添加AI模型设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 预测设置卡片
        prediction_card = AppleCard("AI预测设置")
        prediction_layout = QFormLayout()

        # 预测精度
        self.prediction_accuracy = QSlider(Qt.Orientation.Horizontal)
        self.prediction_accuracy.setRange(70, 95)
        self.prediction_accuracy.setValue(85)
        self.prediction_accuracy_label = QLabel("85%")

        accuracy_layout = QHBoxLayout()
        accuracy_layout.addWidget(self.prediction_accuracy, 3)
        accuracy_layout.addWidget(self.prediction_accuracy_label, 1)
        prediction_layout.addRow("预测置信度:", accuracy_layout)

        # 预测时间范围
        self.prediction_horizon = QSpinBox()
        self.prediction_horizon.setRange(1, 30)
        self.prediction_horizon.setValue(7)
        self.prediction_horizon.setSuffix(" 天")
        prediction_layout.addRow("预测时间范围:", self.prediction_horizon)

        # 模型更新频率
        self.model_update_freq = QComboBox()
        self.model_update_freq.addItems([
            "每天",
            "每周",
            "每月",
            "手动更新"
        ])
        prediction_layout.addRow("模型更新频率:", self.model_update_freq)

        prediction_card.set_content_layout(prediction_layout)
        layout.addWidget(prediction_card)

        # 智能建议卡片
        suggestions_card = AppleCard("智能建议")
        suggestions_layout = QFormLayout()

        # 启用智能建议
        self.smart_suggestions_checkbox = QCheckBox("启用AI智能建议")
        self.smart_suggestions_checkbox.setChecked(True)
        suggestions_layout.addRow("", self.smart_suggestions_checkbox)

        # 建议频率
        self.suggestion_frequency = QComboBox()
        self.suggestion_frequency.addItems([
            "实时建议",
            "每日总结",
            "每周报告",
            "关闭建议"
        ])
        suggestions_layout.addRow("建议频率:", self.suggestion_frequency)

        # 建议类型
        suggestion_types_label = QLabel("建议类型")
        suggestion_types_label.setObjectName("SectionLabel")
        suggestions_layout.addRow("", suggestion_types_label)

        self.nutrition_suggestions = QCheckBox("营养建议")
        self.exercise_suggestions = QCheckBox("运动建议")
        self.lifestyle_suggestions = QCheckBox("生活方式建议")

        self.nutrition_suggestions.setChecked(True)
        self.exercise_suggestions.setChecked(True)
        self.lifestyle_suggestions.setChecked(True)

        suggestions_layout.addRow("", self.nutrition_suggestions)
        suggestions_layout.addRow("", self.exercise_suggestions)
        suggestions_layout.addRow("", self.lifestyle_suggestions)

        suggestions_card.set_content_layout(suggestions_layout)
        layout.addWidget(suggestions_card)

        # 模型管理卡片
        model_management_card = AppleCard("模型管理")
        model_management_layout = QVBoxLayout()

        # 模型状态
        model_status_layout = QHBoxLayout()
        model_status_layout.addWidget(QLabel("模型状态:"))

        self.model_status_label = QLabel("正常")
        self.model_status_label.setObjectName("StatusLabel")
        model_status_layout.addWidget(self.model_status_label)
        model_status_layout.addStretch()

        model_management_layout.addLayout(model_status_layout)

        # 模型操作按钮
        model_buttons_layout = QHBoxLayout()

        retrain_btn = AppleButton("重新训练", AppleButton.ButtonType.PRIMARY)
        retrain_btn.clicked.connect(self.retrain_models)

        reset_btn = AppleButton("重置模型", AppleButton.ButtonType.SECONDARY)
        reset_btn.clicked.connect(self.reset_models)

        model_buttons_layout.addWidget(retrain_btn)
        model_buttons_layout.addWidget(reset_btn)
        model_buttons_layout.addStretch()

        model_management_layout.addLayout(model_buttons_layout)

        model_management_card.set_content_layout(model_management_layout)
        layout.addWidget(model_management_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "🤖 AI模型")

    def add_data_settings(self):
        """添加数据管理设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 数据同步卡片
        sync_card = AppleCard("数据同步")
        sync_layout = QFormLayout()

        # 自动备份
        self.auto_backup_checkbox = QCheckBox("启用自动备份")
        self.auto_backup_checkbox.setChecked(True)
        sync_layout.addRow("", self.auto_backup_checkbox)

        # 备份频率
        self.backup_frequency = QComboBox()
        self.backup_frequency.addItems([
            "每天",
            "每周",
            "每月",
            "手动备份"
        ])
        sync_layout.addRow("备份频率:", self.backup_frequency)

        # 最大备份数量
        self.max_backups = QSpinBox()
        self.max_backups.setRange(1, 100)
        self.max_backups.setValue(30)
        sync_layout.addRow("最大备份数量:", self.max_backups)

        sync_card.set_content_layout(sync_layout)
        layout.addWidget(sync_card)

        # 导入导出卡片
        import_export_card = AppleCard("数据导入导出")
        import_export_layout = QVBoxLayout()

        # 导出选项
        export_section = QLabel("数据导出")
        export_section.setObjectName("SectionLabel")
        import_export_layout.addWidget(export_section)

        export_buttons_layout = QHBoxLayout()

        export_json_btn = AppleButton("导出为JSON", AppleButton.ButtonType.SECONDARY)
        export_json_btn.clicked.connect(lambda: self.export_data("json"))

        export_csv_btn = AppleButton("导出为CSV", AppleButton.ButtonType.SECONDARY)
        export_csv_btn.clicked.connect(lambda: self.export_data("csv"))

        export_pdf_btn = AppleButton("导出报告", AppleButton.ButtonType.SECONDARY)
        export_pdf_btn.clicked.connect(lambda: self.export_data("pdf"))

        export_buttons_layout.addWidget(export_json_btn)
        export_buttons_layout.addWidget(export_csv_btn)
        export_buttons_layout.addWidget(export_pdf_btn)
        export_buttons_layout.addStretch()

        import_export_layout.addLayout(export_buttons_layout)

        # 导入选项
        import_section = QLabel("数据导入")
        import_section.setObjectName("SectionLabel")
        import_export_layout.addWidget(import_section)

        import_buttons_layout = QHBoxLayout()

        import_json_btn = AppleButton("从JSON导入", AppleButton.ButtonType.SECONDARY)
        import_json_btn.clicked.connect(lambda: self.import_data("json"))

        import_csv_btn = AppleButton("从CSV导入", AppleButton.ButtonType.SECONDARY)
        import_csv_btn.clicked.connect(lambda: self.import_data("csv"))

        import_buttons_layout.addWidget(import_json_btn)
        import_buttons_layout.addWidget(import_csv_btn)
        import_buttons_layout.addStretch()

        import_export_layout.addLayout(import_buttons_layout)

        import_export_card.set_content_layout(import_export_layout)
        layout.addWidget(import_export_card)

        # 数据清理卡片
        cleanup_card = AppleCard("数据清理")
        cleanup_layout = QVBoxLayout()

        # 缓存清理
        cache_section = QLabel("缓存管理")
        cache_section.setObjectName("SectionLabel")
        cleanup_layout.addWidget(cache_section)

        cache_info_layout = QHBoxLayout()
        self.cache_size_label = QLabel("计算中...")
        cache_info_layout.addWidget(QLabel("缓存大小:"))
        cache_info_layout.addWidget(self.cache_size_label)
        cache_info_layout.addStretch()

        clear_cache_btn = AppleButton("清理缓存", AppleButton.ButtonType.DESTRUCTIVE)
        clear_cache_btn.clicked.connect(self.clear_cache)
        cache_info_layout.addWidget(clear_cache_btn)

        cleanup_layout.addLayout(cache_info_layout)

        # 数据重置
        reset_section = QLabel("数据重置")
        reset_section.setObjectName("SectionLabel")
        cleanup_layout.addWidget(reset_section)

        reset_warning = QLabel("⚠️ 以下操作不可逆，请谨慎操作")
        reset_warning.setObjectName("WarningLabel")
        cleanup_layout.addWidget(reset_warning)

        reset_buttons_layout = QHBoxLayout()

        reset_settings_btn = AppleButton("重置设置", AppleButton.ButtonType.DESTRUCTIVE)
        reset_settings_btn.clicked.connect(self.reset_settings)

        reset_all_btn = AppleButton("重置所有数据", AppleButton.ButtonType.DESTRUCTIVE)
        reset_all_btn.clicked.connect(self.reset_all_data)

        reset_buttons_layout.addWidget(reset_settings_btn)
        reset_buttons_layout.addWidget(reset_all_btn)
        reset_buttons_layout.addStretch()

        cleanup_layout.addLayout(reset_buttons_layout)

        cleanup_card.set_content_layout(cleanup_layout)
        layout.addWidget(cleanup_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "💾 数据")

    def add_privacy_settings(self):
        """添加隐私安全设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 数据保护卡片
        protection_card = AppleCard("数据保护")
        protection_layout = QFormLayout()

        # 数据加密
        self.encryption_checkbox = QCheckBox("启用数据加密")
        self.encryption_checkbox.setChecked(True)
        protection_layout.addRow("", self.encryption_checkbox)

        # 隐私模式
        self.privacy_mode_checkbox = QCheckBox("隐私模式（隐藏敏感数据）")
        protection_layout.addRow("", self.privacy_mode_checkbox)

        # 自动锁定
        self.auto_lock_checkbox = QCheckBox("启用自动锁定")
        protection_layout.addRow("", self.auto_lock_checkbox)

        # 锁定时间
        self.lock_timeout = QSpinBox()
        self.lock_timeout.setRange(1, 60)
        self.lock_timeout.setValue(15)
        self.lock_timeout.setSuffix(" 分钟")
        protection_layout.addRow("锁定超时:", self.lock_timeout)

        protection_card.set_content_layout(protection_layout)
        layout.addWidget(protection_card)

        # 权限管理卡片
        permissions_card = AppleCard("权限管理")
        permissions_layout = QFormLayout()

        # 数据分析权限
        self.analytics_permission = QCheckBox("允许匿名数据分析")
        permissions_layout.addRow("", self.analytics_permission)

        # 错误报告权限
        self.crash_report_permission = QCheckBox("发送错误报告")
        self.crash_report_permission.setChecked(True)
        permissions_layout.addRow("", self.crash_report_permission)

        # 使用统计权限
        self.usage_stats_permission = QCheckBox("收集使用统计")
        permissions_layout.addRow("", self.usage_stats_permission)

        permissions_card.set_content_layout(permissions_layout)
        layout.addWidget(permissions_card)

        # 安全日志卡片
        security_card = AppleCard("安全日志")
        security_layout = QVBoxLayout()

        # 日志记录选项
        self.security_logging_checkbox = QCheckBox("启用安全事件日志")
        self.security_logging_checkbox.setChecked(True)
        security_layout.addWidget(self.security_logging_checkbox)

        # 查看安全日志按钮
        view_logs_btn = AppleButton("查看安全日志", AppleButton.ButtonType.SECONDARY)
        view_logs_btn.clicked.connect(self.view_security_logs)
        security_layout.addWidget(view_logs_btn)

        security_card.set_content_layout(security_layout)
        layout.addWidget(security_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "🔒 隐私")

    def add_notifications_settings(self):
        """添加通知设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 通知总开关卡片
        master_card = AppleCard("通知设置")
        master_layout = QFormLayout()

        # 启用通知
        self.notifications_enabled = QCheckBox("启用通知")
        self.notifications_enabled.setChecked(True)
        master_layout.addRow("", self.notifications_enabled)

        # 免打扰模式
        self.do_not_disturb = QCheckBox("免打扰模式")
        master_layout.addRow("", self.do_not_disturb)

        # 免打扰时间段
        dnd_time_layout = QHBoxLayout()
        self.dnd_start_time = QTimeEdit()
        self.dnd_start_time.setTime(QTimeEdit.time().addHour(22))  # 22:00
        self.dnd_end_time = QTimeEdit()
        self.dnd_end_time.setTime(QTimeEdit.time().addHour(7))   # 07:00

        dnd_time_layout.addWidget(QLabel("从"))
        dnd_time_layout.addWidget(self.dnd_start_time)
        dnd_time_layout.addWidget(QLabel("到"))
        dnd_time_layout.addWidget(self.dnd_end_time)
        dnd_time_layout.addStretch()

        master_layout.addRow("免打扰时间:", dnd_time_layout)

        master_card.set_content_layout(master_layout)
        layout.addWidget(master_card)

        # 通知类型卡片
        types_card = AppleCard("通知类型")
        types_layout = QFormLayout()

        # 数据记录提醒
        self.data_reminder = QCheckBox("数据记录提醒")
        self.data_reminder.setChecked(True)
        types_layout.addRow("", self.data_reminder)

        # 运动提醒
        self.exercise_reminder = QCheckBox("运动提醒")
        self.exercise_reminder.setChecked(True)
        types_layout.addRow("", self.exercise_reminder)

        # 饮水提醒
        self.water_reminder = QCheckBox("饮水提醒")
        self.water_reminder.setChecked(True)
        types_layout.addRow("", self.water_reminder)

        # 目标达成提醒
        self.goal_achievement = QCheckBox("目标达成通知")
        self.goal_achievement.setChecked(True)
        types_layout.addRow("", self.goal_achievement)

        # AI建议通知
        self.ai_suggestions = QCheckBox("AI建议通知")
        self.ai_suggestions.setChecked(True)
        types_layout.addRow("", self.ai_suggestions)

        types_card.set_content_layout(types_layout)
        layout.addWidget(types_card)

        # 提醒频率卡片
        frequency_card = AppleCard("提醒频率")
        frequency_layout = QFormLayout()

        # 数据记录频率
        self.data_frequency = QComboBox()
        self.data_frequency.addItems([
            "每天一次",
            "每天两次",
            "每天三次",
            "自定义"
        ])
        frequency_layout.addRow("数据记录:", self.data_frequency)

        # 运动提醒频率
        self.exercise_frequency = QComboBox()
        self.exercise_frequency.addItems([
            "每天",
            "每周3次",
            "每周5次",
            "自定义"
        ])
        frequency_layout.addRow("运动提醒:", self.exercise_frequency)

        # 饮水提醒间隔
        self.water_interval = QSpinBox()
        self.water_interval.setRange(30, 240)
        self.water_interval.setValue(120)
        self.water_interval.setSuffix(" 分钟")
        frequency_layout.addRow("饮水间隔:", self.water_interval)

        frequency_card.set_content_layout(frequency_layout)
        layout.addWidget(frequency_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "🔔 通知")

    def add_advanced_settings(self):
        """添加高级设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # 开发者选项卡片
        developer_card = AppleCard("开发者选项")
        developer_layout = QFormLayout()

        # 调试模式
        self.debug_mode = QCheckBox("启用调试模式")
        developer_layout.addRow("", self.debug_mode)

        # 详细日志
        self.verbose_logging = QCheckBox("详细日志记录")
        developer_layout.addRow("", self.verbose_logging)

        # 性能监控
        self.performance_monitoring = QCheckBox("性能监控")
        developer_layout.addRow("", self.performance_monitoring)

        # 日志级别
        self.log_level = QComboBox()
        self.log_level.addItems([
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL"
        ])
        self.log_level.setCurrentText("INFO")
        developer_layout.addRow("日志级别:", self.log_level)

        developer_card.set_content_layout(developer_layout)
        layout.addWidget(developer_card)

        # 实验性功能卡片
        experimental_card = AppleCard("实验性功能")
        experimental_layout = QFormLayout()

        # 新AI算法
        self.experimental_ai = QCheckBox("启用实验性AI算法")
        experimental_layout.addRow("", self.experimental_ai)

        # 高级图表
        self.advanced_charts = QCheckBox("高级图表功能")
        experimental_layout.addRow("", self.advanced_charts)

        # Beta功能
        self.beta_features = QCheckBox("启用Beta功能")
        experimental_layout.addRow("", self.beta_features)

        experimental_card.set_content_layout(experimental_layout)
        layout.addWidget(experimental_card)

        # 系统信息卡片
        system_card = AppleCard("系统信息")
        system_layout = QVBoxLayout()

        # 获取系统信息
        core_info = get_core_info()

        info_text = f"""
        <b>应用版本:</b> {core_info.get('version', 'Unknown')}<br>
        <b>Python版本:</b> {core_info.get('python_version', 'Unknown')}<br>
        <b>运行环境:</b> {core_info.get('environment', 'Unknown')}<br>
        <b>数据目录:</b> {core_info.get('data_dir', 'Unknown')}<br>
        <b>初始化时间:</b> {core_info.get('initialization_time', 'Unknown')}
        """

        system_info_label = QLabel(info_text)
        system_info_label.setWordWrap(True)
        system_layout.addWidget(system_info_label)

        # 系统操作按钮
        system_buttons_layout = QHBoxLayout()

        check_updates_btn = AppleButton("检查更新", AppleButton.ButtonType.SECONDARY)
        check_updates_btn.clicked.connect(self.check_updates)

        system_diagnostics_btn = AppleButton("系统诊断", AppleButton.ButtonType.SECONDARY)
        system_diagnostics_btn.clicked.connect(self.run_diagnostics)

        system_buttons_layout.addWidget(check_updates_btn)
        system_buttons_layout.addWidget(system_diagnostics_btn)
        system_buttons_layout.addStretch()

        system_layout.addLayout(system_buttons_layout)

        system_card.set_content_layout(system_layout)
        layout.addWidget(system_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "⚙️ 高级")

    def add_about_page(self):
        """添加关于页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(24)
        layout.setContentsMargins(24, 24, 24, 24)

        # 应用信息卡片
        app_card = AppleCard()
        app_layout = QVBoxLayout()

        # 应用图标和名称
        header_layout = QHBoxLayout()

        # 应用图标
        icon_label = QLabel()
        icon_pixmap = QPixmap(64, 64)
        icon_pixmap.fill(QColor("#007AFF"))
        icon_label.setPixmap(icon_pixmap)

        # 应用信息
        info_layout = QVBoxLayout()
        app_name_label = QLabel("AI智能减脂监控系统")
        app_name_label.setFont(QFont("SF Pro Display", 20, QFont.Weight.Bold))

        version_label = QLabel(f"版本 {AppConstants.APP_VERSION}")
        version_label.setObjectName("SecondaryLabel")

        description_label = QLabel("基于人工智能的个人健康管理系统")
        description_label.setObjectName("SecondaryLabel")

        info_layout.addWidget(app_name_label)
        info_layout.addWidget(version_label)
        info_layout.addWidget(description_label)
        info_layout.addStretch()

        header_layout.addWidget(icon_label)
        header_layout.addLayout(info_layout)
        header_layout.addStretch()

        app_layout.addLayout(header_layout)

        # 功能特色
        features_label = QLabel("主要功能:")
        features_label.setFont(QFont("SF Pro Display", 16, QFont.Weight.Medium))
        app_layout.addWidget(features_label)

        features_text = """
        • 智能体重预测和趋势分析
        • 个性化营养建议和宏量配比
        • AI驱动的运动计划制定
        • 实时健康数据监控
        • 苹果风格的现代化界面
        • 数据隐私保护和本地存储
        """

        features_content = QLabel(features_text)
        features_content.setWordWrap(True)
        app_layout.addWidget(features_content)

        app_card.set_content_layout(app_layout)
        layout.addWidget(app_card)

        # 联系信息卡片
        contact_card = AppleCard("联系我们")
        contact_layout = QVBoxLayout()

        contact_info = """
        <b>技术支持:</b> support@fitness-ai-lab.com<br>
        <b>官方网站:</b> <a href="https://fitness-ai-lab.com">fitness-ai-lab.com</a><br>
        <b>用户手册:</b> <a href="https://docs.fitness-ai-lab.com">docs.fitness-ai-lab.com</a><br>
        <b>反馈建议:</b> feedback@fitness-ai-lab.com
        """

        contact_label = QLabel(contact_info)
        contact_label.setWordWrap(True)
        contact_label.setOpenExternalLinks(True)
        contact_layout.addWidget(contact_label)

        contact_card.set_content_layout(contact_layout)
        layout.addWidget(contact_card)

        # 法律信息卡片
        legal_card = AppleCard("法律信息")
        legal_layout = QVBoxLayout()

        legal_buttons_layout = QHBoxLayout()

        privacy_btn = AppleButton("隐私政策", AppleButton.ButtonType.SECONDARY)
        privacy_btn.clicked.connect(lambda: self.open_legal_document("privacy"))

        terms_btn = AppleButton("服务条款", AppleButton.ButtonType.SECONDARY)
        terms_btn.clicked.connect(lambda: self.open_legal_document("terms"))

        license_btn = AppleButton("开源许可", AppleButton.ButtonType.SECONDARY)
        license_btn.clicked.connect(lambda: self.open_legal_document("license"))

        legal_buttons_layout.addWidget(privacy_btn)
        legal_buttons_layout.addWidget(terms_btn)
        legal_buttons_layout.addWidget(license_btn)
        legal_buttons_layout.addStretch()

        legal_layout.addLayout(legal_buttons_layout)

        copyright_label = QLabel("© 2024 AI Fitness Lab. All rights reserved.")
        copyright_label.setObjectName("SecondaryLabel")
        legal_layout.addWidget(copyright_label)

        legal_card.set_content_layout(legal_layout)
        layout.addWidget(legal_card)

        layout.addStretch()
        page.setWidget(content)

        self.settings_tabs.addTab(page, "ℹ️ 关于")

    def create_theme_preview(self) -> QWidget:
        """创建主题预览窗口"""
        preview = QWidget()
        preview.setFixedHeight(120)
        preview.setObjectName("ThemePreview")

        layout = QVBoxLayout(preview)
        layout.setContentsMargins(16, 16, 16, 16)

        # 预览标题
        title = QLabel("主题预览")
        title.setFont(QFont("SF Pro Display", 14, QFont.Weight.Medium))
        layout.addWidget(title)

        # 预览内容
        content_layout = QHBoxLayout()

        # 示例卡片
        sample_card = AppleCard("示例卡片")
        sample_layout = QVBoxLayout()

        sample_label = QLabel("这是主题预览效果")
        sample_button = AppleButton("示例按钮", AppleButton.ButtonType.PRIMARY)
        sample_button.setFixedWidth(100)

        sample_layout.addWidget(sample_label)
        sample_layout.addWidget(sample_button)

        sample_card.set_content_layout(sample_layout)
        content_layout.addWidget(sample_card)

        layout.addLayout(content_layout)

        return preview

    def create_button_bar(self) -> QWidget:
        """创建底部按钮栏"""
        button_bar = QWidget()
        button_bar.setObjectName("SettingsButtonBar")
        button_bar.setFixedHeight(80)

        layout = QHBoxLayout(button_bar)
        layout.setContentsMargins(24, 16, 24, 16)

        # 左侧按钮
        self.import_button = AppleButton("导入设置", AppleButton.ButtonType.SECONDARY)
        self.import_button.clicked.connect(self.import_settings)

        self.export_button = AppleButton("导出设置", AppleButton.ButtonType.SECONDARY)
        self.export_button.clicked.connect(self.export_settings)

        layout.addWidget(self.import_button)
        layout.addWidget(self.export_button)
        layout.addStretch()

        # 右侧按钮
        self.reset_button = AppleButton("重置", AppleButton.ButtonType.DESTRUCTIVE)
        self.reset_button.clicked.connect(self.reset_to_defaults)

        self.apply_button = AppleButton("应用", AppleButton.ButtonType.PRIMARY)
        self.apply_button.clicked.connect(self.apply_settings)

        layout.addWidget(self.reset_button)
        layout.addWidget(self.apply_button)

        return button_bar

    def setup_connections(self):
        """设置信号连接"""
        # 主题切换
        self.theme_group.buttonClicked.connect(self.on_theme_changed)

        # 字体大小滑块
        self.font_size_slider.valueChanged.connect(
            lambda v: self.font_size_label.setText(str(v))
        )

        # 营养比例滑块联动
        self.protein_ratio_slider.valueChanged.connect(self.update_macro_ratios)
        self.carb_ratio_slider.valueChanged.connect(self.update_macro_ratios)
        self.fat_ratio_slider.valueChanged.connect(self.update_macro_ratios)

        # 预测精度显示
        self.prediction_accuracy.valueChanged.connect(
            lambda v: self.prediction_accuracy_label.setText(f"{v}%")
        )

        # 设置页面切换
        self.settings_tabs.currentChanged.connect(self.on_tab_changed)

        # 所有输入控件的值变化监听
        self.setup_change_tracking()

    def setup_change_tracking(self):
        """设置更改跟踪"""
        # 为所有输入控件添加变化监听
        widgets_to_track = [
            self.name_field, self.height_spinbox, self.target_weight,
            self.calorie_goal, self.protein_goal, self.weekly_exercise_goal,
            self.exercise_duration_goal, self.prediction_horizon
        ]

        for widget in widgets_to_track:
            if hasattr(widget, 'textChanged'):
                widget.textChanged.connect(self.mark_changes)
            elif hasattr(widget, 'valueChanged'):
                widget.valueChanged.connect(self.mark_changes)

    def load_current_settings(self):
        """加载当前设置"""
        try:
            # 加载个人信息
            user_data = getattr(self.current_settings, 'user_data', {})

            if 'name' in user_data:
                self.name_field.setText(user_data['name'])

            if 'gender' in user_data:
                gender_index = 0 if user_data['gender'] == 'male' else 1
                self.gender_group.button(gender_index).setChecked(True)

            if 'height' in user_data:
                self.height_spinbox.setValue(user_data['height'])

            # 加载主题设置
            theme_mode = self.current_settings.theme_mode.value
            if theme_mode == 'light':
                self.theme_group.button(0).setChecked(True)
            elif theme_mode == 'dark':
                self.theme_group.button(1).setChecked(True)
            else:
                self.theme_group.button(2).setChecked(True)

            # 加载其他设置...

            self.logger.info("设置加载完成")

        except Exception as e:
            self.logger.error(f"设置加载失败: {e}")

    def mark_changes(self):
        """标记设置已更改"""
        sender = self.sender()
        if sender:
            widget_name = sender.objectName()
            if hasattr(sender, 'text'):
                value = sender.text()
            elif hasattr(sender, 'value'):
                value = sender.value()
            elif hasattr(sender, 'isChecked'):
                value = sender.isChecked()
            else:
                value = None

            self.pending_changes[widget_name] = value
            self.apply_button.setEnabled(len(self.pending_changes) > 0)

    def on_theme_changed(self, button):
        """主题切换处理"""
        theme_id = self.theme_group.id(button)
        theme_names = ['light', 'dark', 'auto']
        new_theme = theme_names[theme_id]

        self.theme_changed.emit(new_theme)
        self.update_theme_preview(new_theme)

    def update_theme_preview(self, theme: str):
        """更新主题预览"""
        # 更新预览效果
        if hasattr(self, 'theme_preview'):
            # 应用新主题到预览
            pass

    def update_macro_ratios(self):
        """更新宏量营养素比例显示"""
        protein = self.protein_ratio_slider.value()
        carbs = self.carb_ratio_slider.value()
        fat = self.fat_ratio_slider.value()

        # 确保总和为100%
        total = protein + carbs + fat
        if total != 100:
            # 自动调整其他比例
            pass

        self.protein_ratio_label.setText(f"{protein}%")
        self.carb_ratio_label.setText(f"{carbs}%")
        self.fat_ratio_label.setText(f"{fat}%")

    def filter_settings(self, search_text: str):
        """过滤设置项"""
        # 实现设置搜索功能
        search_text = search_text.lower()

        for i in range(self.settings_tabs.count()):
            tab_text = self.settings_tabs.tabText(i).lower()
            should_show = search_text in tab_text or not search_text

            # 隐藏/显示标签页
            if should_show:
                self.settings_tabs.setTabVisible(i, True)
            else:
                self.settings_tabs.setTabVisible(i, False)

    def on_tab_changed(self, index: int):
        """标签页切换处理"""
        tab_name = self.settings_tabs.tabText(index)
        self.logger.debug(f"切换到设置页面: {tab_name}")

        # 可以在这里加载特定页面的数据
        if "数据" in tab_name:
            self.update_cache_size()

    def update_cache_size(self):
        """更新缓存大小显示"""
        try:
            from ..core.utils import CacheUtils
            cache_info = CacheUtils.cache_info()
            size_mb = cache_info.get('memory_usage', 0) / (1024 * 1024)
            self.cache_size_label.setText(f"{size_mb:.1f} MB")
        except Exception as e:
            self.cache_size_label.setText("计算失败")

    def apply_settings(self):
        """应用设置更改"""
        try:
            if not self.pending_changes:
                return

            # 验证设置
            validation_errors = self.validate_settings()
            if validation_errors:
                self.show_validation_errors(validation_errors)
                return

            # 应用更改
            for key, value in self.pending_changes.items():
                self.settings_changed.emit(key, value)

            # 保存设置到文件
            self.current_settings.save_to_file()

            # 清空待应用更改
            self.pending_changes.clear()
            self.apply_button.setEnabled(False)

            # 显示成功消息
            QMessageBox.information(
                self,
                "设置已保存",
                "您的设置已成功保存并应用！"
            )

            self.logger.info("设置应用成功")

        except Exception as e:
            self.logger.error(f"设置应用失败: {e}")
            QMessageBox.critical(
                self,
                "设置保存失败",
                f"保存设置时发生错误：{str(e)}"
            )

    def validate_settings(self) -> Dict[str, str]:
        """验证设置有效性"""
        errors = {}

        # 验证个人信息
        if hasattr(self, 'height_spinbox'):
            height = self.height_spinbox.value()
            if not (100 <= height <= 250):
                errors['height'] = "身高必须在100-250厘米之间"

        if hasattr(self, 'target_weight'):
            weight = self.target_weight.value()
            if not (30 <= weight <= 200):
                errors['target_weight'] = "目标体重必须在30-200公斤之间"

        # 验证营养目标
        if hasattr(self, 'calorie_goal'):
            calories = self.calorie_goal.value()
            if not (800 <= calories <= 5000):
                errors['calorie_goal'] = "热量目标必须在800-5000千卡之间"

        return errors

    def show_validation_errors(self, errors: Dict[str, str]):
        """显示验证错误"""
        error_text = "设置验证失败：\n\n"
        for field, error in errors.items():
            error_text += f"• {error}\n"

        QMessageBox.warning(self, "设置验证失败", error_text)

    def reset_to_defaults(self):
        """重置为默认设置"""
        reply = QMessageBox.question(
            self,
            "重置设置",
            "确定要将所有设置重置为默认值吗？\n此操作不可撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                # 重置设置
                self.current_settings = get_settings()
                self.load_current_settings()
                self.pending_changes.clear()
                self.apply_button.setEnabled(False)

                QMessageBox.information(
                    self,
                    "重置完成",
                    "所有设置已重置为默认值。"
                )

                self.logger.info("设置已重置为默认值")

            except Exception as e:
                self.logger.error(f"设置重置失败: {e}")
                QMessageBox.critical(
                    self,
                    "重置失败",
                    f"重置设置时发生错误：{str(e)}"
                )

    def export_settings(self):
        """导出设置"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出设置",
            f"fitness_tracker_settings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            "JSON文件 (*.json)"
        )

        if file_path:
            try:
                settings_dict = self.current_settings.to_dict()
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(settings_dict, f, indent=2, ensure_ascii=False, default=str)

                QMessageBox.information(
                    self,
                    "导出成功",
                    f"设置已成功导出到：\n{file_path}"
                )

            except Exception as e:
                QMessageBox.critical(
                    self,
                    "导出失败",
                    f"导出设置时发生错误：{str(e)}"
                )

    def import_settings(self):
        """导入设置"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "导入设置",
            "",
            "JSON文件 (*.json)"
        )

        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    settings_dict = json.load(f)

                # 验证导入的设置
                # 这里可以添加设置验证逻辑

                reply = QMessageBox.question(
                    self,
                    "导入设置",
                    "确定要导入这些设置吗？\n当前设置将被覆盖。",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )

                if reply == QMessageBox.StandardButton.Yes:
                    # 应用导入的设置
                    self.load_current_settings()

                    QMessageBox.information(
                        self,
                        "导入成功",
                        "设置已成功导入并应用。"
                    )

            except Exception as e:
                QMessageBox.critical(
                    self,
                    "导入失败",
                    f"导入设置时发生错误：{str(e)}"
                )

    def apply_theme(self):
        """应用主题样式"""
        style_sheet = AppleStyleSheet.get_settings_style()
        self.setStyleSheet(style_sheet)

    # 其他功能方法
    def retrain_models(self):
        """重新训练AI模型"""
        # 实现模型重训练逻辑
        pass

    def reset_models(self):
        """重置AI模型"""
        # 实现模型重置逻辑
        pass

    def export_data(self, format_type: str):
        """导出数据"""
        # 实现数据导出逻辑
        pass

    def import_data(self, format_type: str):
        """导入数据"""
        # 实现数据导入逻辑
        pass

    def clear_cache(self):
        """清理缓存"""
        try:
            from ..core.utils import CacheUtils
            CacheUtils.clear_cache()
            self.update_cache_size()

            QMessageBox.information(
                self,
                "缓存已清理",
                "应用缓存已成功清理。"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "清理失败",
                f"清理缓存时发生错误：{str(e)}"
            )

    def reset_settings(self):
        """重置设置"""
        # 实现设置重置逻辑
        pass

    def reset_all_data(self):
        """重置所有数据"""
        # 实现数据重置逻辑
        pass

    def view_security_logs(self):
        """查看安全日志"""
        # 实现安全日志查看
        pass

    def check_updates(self):
        """检查更新"""
        # 实现更新检查逻辑
        pass

    def run_diagnostics(self):
        """运行系统诊断"""
        # 实现系统诊断逻辑
        pass

    def open_legal_document(self, doc_type: str):
        """打开法律文档"""
        urls = {
            'privacy': 'https://fitness-ai-lab.com/privacy',
            'terms': 'https://fitness-ai-lab.com/terms',
            'license': 'https://fitness-ai-lab.com/license'
        }

        if doc_type in urls:
            QDesktopServices.openUrl(QUrl(urls[doc_type]))


if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv)

    # 创建设置页面
    settings_page = SettingsPage()
    settings_page.show()

    sys.exit(app.exec())