"""
AI智能减脂监控系统 - 苹果风格主窗口系统
文件位置: src/fitness_tracker/ui/main_window.py

功能特性:
- 完整的苹果风格主窗口实现
- 响应式侧边栏导航系统
- 页面切换和路由管理
- 菜单栏、工具栏、状态栏集成
- 主题切换和设置持久化
- 窗口状态管理和动画效果
- 系统托盘和后台运行
- 快捷键绑定和用户交互
- 响应式布局适配
- 数据实时同步和显示
"""

import sys
import os
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable, Union
from datetime import datetime, date
from enum import Enum
import logging

# PyQt6 核心模块
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QSplitter, QFrame, QLabel, QPushButton, QMenuBar, QMenu, QToolBar,
    QStatusBar, QSystemTrayIcon, QApplication, QMessageBox, QDialog,
    QProgressBar, QSizeGrip, QScrollArea, QTabWidget, QGroupBox,
    QGridLayout, QSpacerItem, QSizePolicy, QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect, QRubberBand, QDesktopWidget
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve,
    QRect, QSize, QPoint, QSettings, QEvent, QObject, QParallelAnimationGroup,
    QSequentialAnimationGroup, QVariantAnimation, QAbstractAnimation,
    pyqtProperty, QByteArray, QUrl, QStandardPaths
)
from PyQt6.QtGui import (
    QIcon, QPixmap, QPainter, QPalette, QColor, QFont, QFontMetrics,
    QLinearGradient, QBrush, QPen, QAction, QKeySequence, QShortcut,
    QCursor, QMovie, QClipboard, QScreen, QGuiApplication, QPainterPath,
    QRegion, QPolygon, QTransform
)

# 导入项目模块
try:
    from ..core import (
        settings, FitnessTrackerException, DataFormatter, DateTimeUtils,
        AppConstants, ThemeConstants, MessageConstants, ErrorCode,
        exception_handler, StatsUtils, FileUtils
    )
    from .styles import AppleTheme, AppleColors, AppleFonts
    from .widgets import (
        AppleButton, AppleCard, ProgressRing, MetricDisplay, InputField,
        AppleStyleNavigationBar, AppleStyleSidebar
    )
    from .charts import (
        WeightChart, PredictionChart, NutritionChart, ChartWidget
    )
    from ..services import (
        DataService, CalculationService, AIService, NutritionService
    )
    from ..models import UserModel, HealthMetricsModel, NutritionModel
except ImportError as e:
    print(f"Import error: {e}")
    # 为开发环境提供模拟导入
    pass


class WindowState(Enum):
    """窗口状态枚举"""
    NORMAL = "normal"
    MINIMIZED = "minimized"
    MAXIMIZED = "maximized"
    FULLSCREEN = "fullscreen"
    HIDDEN = "hidden"


class NavigationPage(Enum):
    """导航页面枚举"""
    DASHBOARD = "dashboard"
    DATA_INPUT = "data_input"
    ANALYTICS = "analytics"
    PREDICTIONS = "predictions"
    NUTRITION = "nutrition"
    EXERCISE = "exercise"
    SETTINGS = "settings"
    PROFILE = "profile"


class MainWindow(QMainWindow):
    """苹果风格主窗口类"""

    # 信号定义
    window_state_changed = pyqtSignal(WindowState)
    page_changed = pyqtSignal(NavigationPage)
    theme_changed = pyqtSignal(str)  # light, dark, auto
    data_updated = pyqtSignal(dict)
    user_action = pyqtSignal(str, dict)  # action_name, action_data

    def __init__(self, parent=None):
        """初始化主窗口"""
        super().__init__(parent)

        # 窗口属性
        self.current_page = NavigationPage.DASHBOARD
        self.window_state = WindowState.NORMAL
        self.is_sidebar_collapsed = False
        self.is_fullscreen_mode = False
        self.previous_geometry = None

        # 组件引用
        self.central_widget = None
        self.sidebar = None
        self.content_stack = None
        self.status_bar = None
        self.system_tray = None
        self.loading_overlay = None

        # 动画组
        self.animation_group = None
        self.sidebar_animation = None
        self.page_transition_animation = None

        # 数据服务
        self.data_service = None
        self.ai_service = None

        # 页面实例
        self.page_widgets = {}

        # 定时器
        self.auto_save_timer = QTimer()
        self.status_update_timer = QTimer()
        self.sync_timer = QTimer()

        # 设置和状态
        self.app_settings = QSettings()
        self.logger = logging.getLogger(f"{__name__}.MainWindow")

        # 初始化界面
        self._initialize_window()
        self._setup_ui()
        self._setup_services()
        self._setup_animations()
        self._setup_shortcuts()
        self._setup_system_tray()
        self._setup_timers()
        self._restore_window_state()
        self._connect_signals()

        self.logger.info("主窗口初始化完成")

    def _initialize_window(self):
        """初始化窗口基本属性"""
        try:
            # 设置窗口标题和图标
            self.setWindowTitle(f"{settings.app_name} v{settings.app_version}")

            # 设置窗口图标
            icon_path = Path(__file__).parent.parent.parent / "resources" / "icons" / "app_icon.ico"
            if icon_path.exists():
                self.setWindowIcon(QIcon(str(icon_path)))

            # 设置窗口大小和位置
            self.setMinimumSize(
                settings.ui.min_window_width,
                settings.ui.min_window_height
            )

            self.resize(
                settings.ui.default_window_width,
                settings.ui.default_window_height
            )

            # 居中显示
            self._center_window()

            # 设置窗口属性
            self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
            self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, True)
            self.setAcceptDrops(True)

            # 应用苹果风格
            self._apply_apple_style()

        except Exception as e:
            self.logger.error(f"窗口初始化失败: {e}")
            raise

    def _setup_ui(self):
        """设置用户界面"""
        try:
            # 创建中央部件
            self.central_widget = QWidget()
            self.setCentralWidget(self.central_widget)

            # 创建主布局
            main_layout = QHBoxLayout(self.central_widget)
            main_layout.setContentsMargins(0, 0, 0, 0)
            main_layout.setSpacing(0)

            # 创建分割器
            splitter = QSplitter(Qt.Orientation.Horizontal)
            splitter.setChildrenCollapsible(False)
            main_layout.addWidget(splitter)

            # 创建侧边栏
            self._create_sidebar()
            splitter.addWidget(self.sidebar)

            # 创建内容区域
            self._create_content_area()
            splitter.addWidget(self.content_area)

            # 设置分割器比例
            splitter.setSizes([280, 920])  # 侧边栏:内容区域 = 280:920
            splitter.setStretchFactor(0, 0)  # 侧边栏不拉伸
            splitter.setStretchFactor(1, 1)  # 内容区域可拉伸

            # 创建菜单栏
            self._create_menu_bar()

            # 创建工具栏
            self._create_toolbar()

            # 创建状态栏
            self._create_status_bar()

            # 创建加载遮罩
            self._create_loading_overlay()

            self.logger.info("用户界面创建完成")

        except Exception as e:
            self.logger.error(f"UI设置失败: {e}")
            raise

    def _create_sidebar(self):
        """创建侧边栏"""
        self.sidebar = AppleStyleSidebar()
        self.sidebar.setFixedWidth(280)

        # 配置导航项
        nav_items = [
            {
                "id": NavigationPage.DASHBOARD,
                "title": "仪表板",
                "icon": "dashboard.svg",
                "description": "数据概览和趋势分析"
            },
            {
                "id": NavigationPage.DATA_INPUT,
                "title": "数据录入",
                "icon": "data_input.svg",
                "description": "记录体重、饮食和运动"
            },
            {
                "id": NavigationPage.ANALYTICS,
                "title": "数据分析",
                "icon": "analytics.svg",
                "description": "详细的数据分析和报告"
            },
            {
                "id": NavigationPage.PREDICTIONS,
                "title": "AI预测",
                "icon": "predictions.svg",
                "description": "智能预测和建议"
            },
            {
                "id": NavigationPage.NUTRITION,
                "title": "营养管理",
                "icon": "nutrition.svg",
                "description": "营养摄入和计划"
            },
            {
                "id": NavigationPage.EXERCISE,
                "title": "运动记录",
                "icon": "exercise.svg",
                "description": "运动计划和执行"
            },
            {
                "id": NavigationPage.SETTINGS,
                "title": "设置",
                "icon": "settings.svg",
                "description": "应用程序设置"
            }
        ]

        # 添加导航项
        for item in nav_items:
            self.sidebar.add_navigation_item(
                item["id"],
                item["title"],
                item["icon"],
                item.get("description", "")
            )

        # 连接导航信号
        self.sidebar.navigation_changed.connect(self._on_navigation_changed)

        # 设置默认选中项
        self.sidebar.set_active_item(NavigationPage.DASHBOARD)

    def _create_content_area(self):
        """创建内容区域"""
        # 内容区域容器
        self.content_area = QFrame()
        self.content_area.setFrameStyle(QFrame.Shape.NoFrame)

        # 内容布局
        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # 创建内容标题栏
        self._create_content_header()
        content_layout.addWidget(self.content_header)

        # 创建页面堆栈
        self.content_stack = QStackedWidget()
        self.content_stack.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self.content_stack)

        # 初始化页面
        self._initialize_pages()

    def _create_content_header(self):
        """创建内容标题栏"""
        self.content_header = QFrame()
        self.content_header.setFixedHeight(60)
        self.content_header.setStyleSheet(f"""
            QFrame {{
                background-color: {AppleColors.secondary_system_background};
                border-bottom: 1px solid {AppleColors.separator};
            }}
        """)

        header_layout = QHBoxLayout(self.content_header)
        header_layout.setContentsMargins(24, 0, 24, 0)

        # 页面标题
        self.page_title = QLabel("仪表板")
        self.page_title.setFont(AppleFonts.get_font("title_1", 28, bold=True))
        self.page_title.setStyleSheet(f"color: {AppleColors.label_primary};")
        header_layout.addWidget(self.page_title)

        # 弹簧间隔
        header_layout.addStretch()

        # 页面操作按钮
        self.page_action_buttons = QHBoxLayout()
        header_layout.addLayout(self.page_action_buttons)

        # 刷新按钮
        self.refresh_button = AppleButton("刷新", button_type="secondary")
        self.refresh_button.clicked.connect(self._refresh_current_page)
        self.page_action_buttons.addWidget(self.refresh_button)

        # 导出按钮
        self.export_button = AppleButton("导出", button_type="outline")
        self.export_button.clicked.connect(self._export_current_page_data)
        self.page_action_buttons.addWidget(self.export_button)

    def _initialize_pages(self):
        """初始化所有页面"""
        try:
            # 仪表板页面
            self._create_dashboard_page()

            # 数据录入页面
            self._create_data_input_page()

            # 数据分析页面
            self._create_analytics_page()

            # AI预测页面
            self._create_predictions_page()

            # 营养管理页面
            self._create_nutrition_page()

            # 运动记录页面
            self._create_exercise_page()

            # 设置页面
            self._create_settings_page()

            # 默认显示仪表板
            self.content_stack.setCurrentWidget(
                self.page_widgets[NavigationPage.DASHBOARD]
            )

        except Exception as e:
            self.logger.error(f"页面初始化失败: {e}")

    def _create_dashboard_page(self):
        """创建仪表板页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameStyle(QFrame.Shape.NoFrame)

        # 仪表板内容
        dashboard_widget = QWidget()
        dashboard_layout = QVBoxLayout(dashboard_widget)
        dashboard_layout.setContentsMargins(24, 24, 24, 24)
        dashboard_layout.setSpacing(24)

        # 快速统计卡片行
        stats_row = QHBoxLayout()

        # 当前体重卡片
        weight_card = MetricDisplay(
            title="当前体重",
            value="70.5",
            unit="kg",
            trend="+0.2",
            color=AppleColors.system_blue
        )
        stats_row.addWidget(weight_card)

        # BMI卡片
        bmi_card = MetricDisplay(
            title="BMI指数",
            value="22.6",
            unit="",
            trend="正常",
            color=AppleColors.system_green
        )
        stats_row.addWidget(bmi_card)

        # 今日热量卡片
        calories_card = MetricDisplay(
            title="今日热量",
            value="1,847",
            unit="kcal",
            trend="目标: 2,100",
            color=AppleColors.system_orange
        )
        stats_row.addWidget(calories_card)

        # 训练天数卡片
        training_card = MetricDisplay(
            title="训练天数",
            value="12",
            unit="天",
            trend="本月",
            color=AppleColors.system_purple
        )
        stats_row.addWidget(training_card)

        dashboard_layout.addLayout(stats_row)

        # 图表区域
        charts_row = QHBoxLayout()

        # 体重趋势图表
        weight_chart = WeightChart()
        weight_chart.setMinimumHeight(300)
        charts_row.addWidget(weight_chart, 2)

        # 营养摄入饼图
        nutrition_chart = NutritionChart()
        nutrition_chart.setMinimumHeight(300)
        charts_row.addWidget(nutrition_chart, 1)

        dashboard_layout.addLayout(charts_row)

        # AI预测区域
        prediction_card = AppleCard("AI预测分析")
        prediction_layout = QVBoxLayout(prediction_card)

        # 预测图表
        prediction_chart = PredictionChart()
        prediction_chart.setMinimumHeight(200)
        prediction_layout.addWidget(prediction_chart)

        dashboard_layout.addWidget(prediction_card)

        # 设置滚动区域
        page.setWidget(dashboard_widget)

        self.page_widgets[NavigationPage.DASHBOARD] = page
        self.content_stack.addWidget(page)

    def _create_data_input_page(self):
        """创建数据录入页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameStyle(QFrame.Shape.NoFrame)

        # 数据录入内容
        input_widget = QWidget()
        input_layout = QVBoxLayout(input_widget)
        input_layout.setContentsMargins(24, 24, 24, 24)
        input_layout.setSpacing(24)

        # 今日数据录入卡片
        today_card = AppleCard(f"今日数据录入 - {DateTimeUtils.format_date(date.today())}")
        today_layout = QGridLayout(today_card)
        today_layout.setSpacing(16)

        # 体重输入
        weight_label = QLabel("体重 (kg)")
        weight_label.setFont(AppleFonts.get_font("headline"))
        today_layout.addWidget(weight_label, 0, 0)

        self.weight_input = InputField(
            placeholder="输入当前体重",
            input_type="number",
            decimal_places=2
        )
        today_layout.addWidget(self.weight_input, 0, 1)

        # 体脂率输入
        bodyfat_label = QLabel("体脂率 (%)")
        bodyfat_label.setFont(AppleFonts.get_font("headline"))
        today_layout.addWidget(bodyfat_label, 1, 0)

        self.bodyfat_input = InputField(
            placeholder="输入体脂率（可选）",
            input_type="number",
            decimal_places=1
        )
        today_layout.addWidget(self.bodyfat_input, 1, 1)

        # 保存按钮
        save_button = AppleButton("保存今日数据", button_type="primary")
        save_button.clicked.connect(self._save_daily_data)
        today_layout.addWidget(save_button, 2, 0, 1, 2)

        input_layout.addWidget(today_card)

        # 营养录入卡片
        nutrition_card = AppleCard("营养摄入")
        nutrition_layout = QGridLayout(nutrition_card)

        # 热量输入
        calories_label = QLabel("热量 (kcal)")
        calories_label.setFont(AppleFonts.get_font("headline"))
        nutrition_layout.addWidget(calories_label, 0, 0)

        self.calories_input = InputField(
            placeholder="今日总热量摄入",
            input_type="integer"
        )
        nutrition_layout.addWidget(self.calories_input, 0, 1)

        # 蛋白质输入
        protein_label = QLabel("蛋白质 (g)")
        protein_label.setFont(AppleFonts.get_font("headline"))
        nutrition_layout.addWidget(protein_label, 1, 0)

        self.protein_input = InputField(
            placeholder="蛋白质摄入量",
            input_type="number",
            decimal_places=1
        )
        nutrition_layout.addWidget(self.protein_input, 1, 1)

        # 碳水化合物输入
        carbs_label = QLabel("碳水化合物 (g)")
        carbs_label.setFont(AppleFonts.get_font("headline"))
        nutrition_layout.addWidget(carbs_label, 2, 0)

        self.carbs_input = InputField(
            placeholder="碳水化合物摄入量",
            input_type="number",
            decimal_places=1
        )
        nutrition_layout.addWidget(self.carbs_input, 2, 1)

        # 脂肪输入
        fat_label = QLabel("脂肪 (g)")
        fat_label.setFont(AppleFonts.get_font("headline"))
        nutrition_layout.addWidget(fat_label, 3, 0)

        self.fat_input = InputField(
            placeholder="脂肪摄入量",
            input_type="number",
            decimal_places=1
        )
        nutrition_layout.addWidget(self.fat_input, 3, 1)

        input_layout.addWidget(nutrition_card)

        # 运动录入卡片
        exercise_card = AppleCard("运动记录")
        exercise_layout = QGridLayout(exercise_card)

        # 力量训练时长
        strength_label = QLabel("力量训练 (分钟)")
        strength_label.setFont(AppleFonts.get_font("headline"))
        exercise_layout.addWidget(strength_label, 0, 0)

        self.strength_input = InputField(
            placeholder="力量训练时长",
            input_type="integer"
        )
        exercise_layout.addWidget(self.strength_input, 0, 1)

        # 有氧运动时长
        cardio_label = QLabel("有氧运动 (分钟)")
        cardio_label.setFont(AppleFonts.get_font("headline"))
        exercise_layout.addWidget(cardio_label, 1, 0)

        self.cardio_input = InputField(
            placeholder="有氧运动时长",
            input_type="integer"
        )
        exercise_layout.addWidget(self.cardio_input, 1, 1)

        input_layout.addWidget(exercise_card)

        # 设置滚动区域
        page.setWidget(input_widget)

        self.page_widgets[NavigationPage.DATA_INPUT] = page
        self.content_stack.addWidget(page)

    def _create_analytics_page(self):
        """创建数据分析页面"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)

        # 分析页面内容
        analysis_label = QLabel("数据分析功能正在开发中...")
        analysis_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        analysis_label.setFont(AppleFonts.get_font("title_2"))
        layout.addWidget(analysis_label)

        self.page_widgets[NavigationPage.ANALYTICS] = page
        self.content_stack.addWidget(page)

    def _create_predictions_page(self):
        """创建AI预测页面"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)

        # AI预测页面内容
        prediction_label = QLabel("AI预测功能正在开发中...")
        prediction_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        prediction_label.setFont(AppleFonts.get_font("title_2"))
        layout.addWidget(prediction_label)

        self.page_widgets[NavigationPage.PREDICTIONS] = page
        self.content_stack.addWidget(page)

    def _create_nutrition_page(self):
        """创建营养管理页面"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)

        # 营养管理页面内容
        nutrition_label = QLabel("营养管理功能正在开发中...")
        nutrition_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nutrition_label.setFont(AppleFonts.get_font("title_2"))
        layout.addWidget(nutrition_label)

        self.page_widgets[NavigationPage.NUTRITION] = page
        self.content_stack.addWidget(page)

    def _create_exercise_page(self):
        """创建运动记录页面"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)

        # 运动记录页面内容
        exercise_label = QLabel("运动记录功能正在开发中...")
        exercise_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        exercise_label.setFont(AppleFonts.get_font("title_2"))
        layout.addWidget(exercise_label)

        self.page_widgets[NavigationPage.EXERCISE] = page
        self.content_stack.addWidget(page)

    def _create_settings_page(self):
        """创建设置页面"""
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameStyle(QFrame.Shape.NoFrame)

        settings_widget = QWidget()
        settings_layout = QVBoxLayout(settings_widget)
        settings_layout.setContentsMargins(24, 24, 24, 24)
        settings_layout.setSpacing(24)

        # 外观设置
        appearance_card = AppleCard("外观设置")
        appearance_layout = QVBoxLayout(appearance_card)

        # 主题切换
        theme_layout = QHBoxLayout()
        theme_label = QLabel("主题模式")
        theme_label.setFont(AppleFonts.get_font("headline"))
        theme_layout.addWidget(theme_label)

        theme_layout.addStretch()

        # 主题按钮组
        self.light_theme_btn = AppleButton("浅色", button_type="outline")
        self.dark_theme_btn = AppleButton("深色", button_type="outline")
        self.auto_theme_btn = AppleButton("自动", button_type="outline")

        self.light_theme_btn.clicked.connect(lambda: self._change_theme("light"))
        self.dark_theme_btn.clicked.connect(lambda: self._change_theme("dark"))
        self.auto_theme_btn.clicked.connect(lambda: self._change_theme("auto"))

        theme_layout.addWidget(self.light_theme_btn)
        theme_layout.addWidget(self.dark_theme_btn)
        theme_layout.addWidget(self.auto_theme_btn)

        appearance_layout.addLayout(theme_layout)
        settings_layout.addWidget(appearance_card)

        # 数据设置
        data_card = AppleCard("数据设置")
        data_layout = QVBoxLayout(data_card)

        # 数据备份按钮
        backup_button = AppleButton("备份数据", button_type="secondary")
        backup_button.clicked.connect(self._backup_data)
        data_layout.addWidget(backup_button)

        # 数据导出按钮
        export_button = AppleButton("导出数据", button_type="outline")
        export_button.clicked.connect(self._export_all_data)
        data_layout.addWidget(export_button)

        settings_layout.addWidget(data_card)

        # 关于
        about_card = AppleCard("关于")
        about_layout = QVBoxLayout(about_card)

        app_info = QLabel(f"{settings.app_name}\n版本: {settings.app_version}\n© 2025 AI Fitness Lab")
        app_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        about_layout.addWidget(app_info)

        settings_layout.addWidget(about_card)

        page.setWidget(settings_widget)

        self.page_widgets[NavigationPage.SETTINGS] = page
        self.content_stack.addWidget(page)

    def _create_menu_bar(self):
        """创建菜单栏"""
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu("文件")

        # 新建记录
        new_action = QAction("新建记录", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self._new_record)
        file_menu.addAction(new_action)

        file_menu.addSeparator()

        # 导入数据
        import_action = QAction("导入数据...", self)
        import_action.triggered.connect(self._import_data)
        file_menu.addAction(import_action)

        # 导出数据
        export_action = QAction("导出数据...", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.triggered.connect(self._export_all_data)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        # 退出
        quit_action = QAction("退出", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # 编辑菜单
        edit_menu = menubar.addMenu("编辑")

        # 撤销
        undo_action = QAction("撤销", self)
        undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        edit_menu.addAction(undo_action)

        # 重做
        redo_action = QAction("重做", self)
        redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        edit_menu.addAction(redo_action)

        edit_menu.addSeparator()

        # 设置
        settings_action = QAction("设置...", self)
        settings_action.setShortcut(QKeySequence.StandardKey.Preferences)
        settings_action.triggered.connect(lambda: self._navigate_to_page(NavigationPage.SETTINGS))
        edit_menu.addAction(settings_action)

        # 视图菜单
        view_menu = menubar.addMenu("视图")

        # 全屏
        fullscreen_action = QAction("全屏", self)
        fullscreen_action.setShortcut(QKeySequence.StandardKey.FullScreen)
        fullscreen_action.triggered.connect(self._toggle_fullscreen)
        view_menu.addAction(fullscreen_action)

        # 显示/隐藏侧边栏
        sidebar_action = QAction("显示/隐藏侧边栏", self)
        sidebar_action.setShortcut(QKeySequence("Ctrl+\\"))
        sidebar_action.triggered.connect(self._toggle_sidebar)
        view_menu.addAction(sidebar_action)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助")

        # 用户指南
        guide_action = QAction("用户指南", self)
        guide_action.triggered.connect(self._show_user_guide)
        help_menu.addAction(guide_action)

        # 关于
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _create_toolbar(self):
        """创建工具栏"""
        toolbar = self.addToolBar("主工具栏")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)

        # 返回按钮
        back_action = QAction("←", self)
        back_action.setToolTip("返回")
        back_action.triggered.connect(self._go_back)
        toolbar.addAction(back_action)

        # 前进按钮
        forward_action = QAction("→", self)
        forward_action.setToolTip("前进")
        forward_action.triggered.connect(self._go_forward)
        toolbar.addAction(forward_action)

        toolbar.addSeparator()

        # 刷新按钮
        refresh_action = QAction("⟳", self)
        refresh_action.setToolTip("刷新")
        refresh_action.triggered.connect(self._refresh_current_page)
        toolbar.addAction(refresh_action)

        toolbar.addSeparator()

        # 搜索框
        # search_widget = QLineEdit()
        # search_widget.setPlaceholderText("搜索...")
        # search_widget.setFixedWidth(200)
        # toolbar.addWidget(search_widget)

    def _create_status_bar(self):
        """创建状态栏"""
        self.status_bar = self.statusBar()

        # 状态消息
        self.status_message = QLabel("就绪")
        self.status_bar.addWidget(self.status_message)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedWidth(200)
        self.status_bar.addPermanentWidget(self.progress_bar)

        # 连接状态
        self.connection_status = QLabel("●")
        self.connection_status.setStyleSheet(f"color: {AppleColors.system_green};")
        self.connection_status.setToolTip("数据库连接正常")
        self.status_bar.addPermanentWidget(self.connection_status)

        # 版本信息
        version_label = QLabel(f"v{settings.app_version}")
        version_label.setStyleSheet(f"color: {AppleColors.secondary_label};")
        self.status_bar.addPermanentWidget(version_label)

    def _create_loading_overlay(self):
        """创建加载遮罩"""
        self.loading_overlay = QWidget(self)
        self.loading_overlay.setStyleSheet(f"""
            background-color: rgba(0, 0, 0, 0.5);
        """)
        self.loading_overlay.hide()

        # 加载动画
        loading_layout = QVBoxLayout(self.loading_overlay)
        loading_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        loading_label = QLabel("加载中...")
        loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_label.setStyleSheet(f"""
            color: white;
            font-size: 18px;
            font-weight: bold;
        """)
        loading_layout.addWidget(loading_label)

        # 进度环
        loading_ring = ProgressRing()
        loading_ring.setFixedSize(64, 64)
        loading_layout.addWidget(loading_ring)

    def _setup_services(self):
        """设置数据服务"""
        try:
            self.data_service = DataService()
            self.ai_service = AIService()
            self.logger.info("数据服务初始化完成")
        except Exception as e:
            self.logger.error(f"数据服务初始化失败: {e}")

    def _setup_animations(self):
        """设置动画"""
        # 侧边栏折叠动画
        self.sidebar_animation = QPropertyAnimation(self.sidebar, b"maximumWidth")
        self.sidebar_animation.setDuration(300)
        self.sidebar_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        # 页面过渡动画
        self.page_transition_animation = QVariantAnimation()
        self.page_transition_animation.setDuration(200)
        self.page_transition_animation.setEasingCurve(QEasingCurve.Type.OutQuad)

        # 动画组
        self.animation_group = QParallelAnimationGroup()

    def _setup_shortcuts(self):
        """设置快捷键"""
        # 页面导航快捷键
        shortcuts = {
            "Ctrl+1": NavigationPage.DASHBOARD,
            "Ctrl+2": NavigationPage.DATA_INPUT,
            "Ctrl+3": NavigationPage.ANALYTICS,
            "Ctrl+4": NavigationPage.PREDICTIONS,
            "Ctrl+5": NavigationPage.NUTRITION,
            "Ctrl+6": NavigationPage.EXERCISE,
            "Ctrl+,": NavigationPage.SETTINGS,
        }

        for key, page in shortcuts.items():
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(lambda p=page: self._navigate_to_page(p))

        # 其他快捷键
        QShortcut(QKeySequence("F11"), self, self._toggle_fullscreen)
        QShortcut(QKeySequence("Escape"), self, self._escape_key_pressed)

    def _setup_system_tray(self):
        """设置系统托盘"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.system_tray = QSystemTrayIcon(self)

        # 设置托盘图标
        icon_path = Path(__file__).parent.parent.parent / "resources" / "icons" / "app_icon.ico"
        if icon_path.exists():
            self.system_tray.setIcon(QIcon(str(icon_path)))

        # 创建托盘菜单
        tray_menu = QMenu()

        # 显示主窗口
        show_action = tray_menu.addAction("显示主窗口")
        show_action.triggered.connect(self.show_and_raise)

        # 快速记录
        quick_record_action = tray_menu.addAction("快速记录")
        quick_record_action.triggered.connect(self._show_quick_record)

        tray_menu.addSeparator()

        # 退出
        quit_action = tray_menu.addAction("退出")
        quit_action.triggered.connect(QApplication.instance().quit)

        self.system_tray.setContextMenu(tray_menu)

        # 连接双击事件
        self.system_tray.activated.connect(self._tray_icon_activated)

        self.system_tray.show()

    def _setup_timers(self):
        """设置定时器"""
        # 自动保存定时器
        self.auto_save_timer.timeout.connect(self._auto_save)
        self.auto_save_timer.start(settings.ui.auto_save_interval * 1000)  # 转换为毫秒

        # 状态更新定时器
        self.status_update_timer.timeout.connect(self._update_status)
        self.status_update_timer.start(5000)  # 5秒更新一次

        # 数据同步定时器
        self.sync_timer.timeout.connect(self._sync_data)
        self.sync_timer.start(60000)  # 1分钟同步一次

    def _connect_signals(self):
        """连接信号"""
        # 窗口状态变化信号
        self.window_state_changed.connect(self._on_window_state_changed)

        # 页面变化信号
        self.page_changed.connect(self._on_page_changed)

        # 主题变化信号
        self.theme_changed.connect(self._on_theme_changed)

    def _apply_apple_style(self):
        """应用苹果风格"""
        # 设置窗口样式
        self.setStyleSheet(AppleTheme.get_main_window_style())

        # 设置无边框窗口（可选）
        # self.setWindowFlag(Qt.WindowType.FramelessWindowHint)

    def _center_window(self):
        """窗口居中显示"""
        screen = QGuiApplication.primaryScreen()
        if screen:
            screen_geometry = screen.availableGeometry()
            window_geometry = self.frameGeometry()
            center_point = screen_geometry.center()
            window_geometry.moveCenter(center_point)
            self.move(window_geometry.topLeft())

    def _restore_window_state(self):
        """恢复窗口状态"""
        try:
            # 恢复窗口几何属性
            geometry = self.app_settings.value("window/geometry")
            if geometry:
                self.restoreGeometry(geometry)

            # 恢复窗口状态
            state = self.app_settings.value("window/state")
            if state:
                self.restoreState(state)

            # 恢复当前页面
            last_page = self.app_settings.value("window/last_page", NavigationPage.DASHBOARD.value)
            if last_page in [page.value for page in NavigationPage]:
                self._navigate_to_page(NavigationPage(last_page))

        except Exception as e:
            self.logger.warning(f"恢复窗口状态失败: {e}")

    def _save_window_state(self):
        """保存窗口状态"""
        try:
            # 保存窗口几何属性
            self.app_settings.setValue("window/geometry", self.saveGeometry())
            self.app_settings.setValue("window/state", self.saveState())
            self.app_settings.setValue("window/last_page", self.current_page.value)
            self.app_settings.sync()
        except Exception as e:
            self.logger.error(f"保存窗口状态失败: {e}")

    @exception_handler(reraise=False)
    def _on_navigation_changed(self, page_id):
        """导航变化处理"""
        if isinstance(page_id, str):
            page_id = NavigationPage(page_id)

        self._navigate_to_page(page_id)

    def _navigate_to_page(self, page: NavigationPage):
        """导航到指定页面"""
        if page == self.current_page:
            return

        # 更新当前页面
        previous_page = self.current_page
        self.current_page = page

        # 更新页面标题
        page_titles = {
            NavigationPage.DASHBOARD: "仪表板",
            NavigationPage.DATA_INPUT: "数据录入",
            NavigationPage.ANALYTICS: "数据分析",
            NavigationPage.PREDICTIONS: "AI预测",
            NavigationPage.NUTRITION: "营养管理",
            NavigationPage.EXERCISE: "运动记录",
            NavigationPage.SETTINGS: "设置"
        }

        self.page_title.setText(page_titles.get(page, "未知页面"))

        # 切换页面
        if page in self.page_widgets:
            self._animate_page_transition(
                self.page_widgets[previous_page],
                self.page_widgets[page]
            )

        # 更新侧边栏选中状态
        self.sidebar.set_active_item(page)

        # 发出页面变化信号
        self.page_changed.emit(page)

        self.logger.info(f"页面切换: {previous_page.value} -> {page.value}")

    def _animate_page_transition(self, from_widget, to_widget):
        """页面切换动画"""
        # 设置当前页面
        self.content_stack.setCurrentWidget(to_widget)

        # TODO: 添加页面切换动画效果
        # 可以实现淡入淡出或滑动效果

    def _on_page_changed(self, page: NavigationPage):
        """页面变化处理"""
        # 更新页面特定的操作按钮
        self._update_page_actions(page)

        # 刷新页面数据
        self._refresh_page_data(page)

    def _update_page_actions(self, page: NavigationPage):
        """更新页面操作按钮"""
        # 清除现有按钮
        for i in reversed(range(self.page_action_buttons.count())):
            child = self.page_action_buttons.takeAt(i)
            if child.widget():
                child.widget().deleteLater()

        # 根据页面添加相应按钮
        if page == NavigationPage.DASHBOARD:
            refresh_btn = AppleButton("刷新", button_type="secondary")
            refresh_btn.clicked.connect(self._refresh_current_page)
            self.page_action_buttons.addWidget(refresh_btn)

        elif page == NavigationPage.DATA_INPUT:
            save_btn = AppleButton("保存", button_type="primary")
            save_btn.clicked.connect(self._save_daily_data)
            self.page_action_buttons.addWidget(save_btn)

        elif page == NavigationPage.ANALYTICS:
            export_btn = AppleButton("导出报告", button_type="secondary")
            export_btn.clicked.connect(self._export_analytics_report)
            self.page_action_buttons.addWidget(export_btn)

    def _refresh_page_data(self, page: NavigationPage):
        """刷新页面数据"""
        try:
            if page == NavigationPage.DASHBOARD:
                self._refresh_dashboard_data()
            elif page == NavigationPage.DATA_INPUT:
                self._load_today_data()
            # 其他页面的数据刷新...

        except Exception as e:
            self.logger.error(f"刷新页面数据失败: {e}")

    def _refresh_dashboard_data(self):
        """刷新仪表板数据"""
        # TODO: 实现仪表板数据刷新
        pass

    def _load_today_data(self):
        """加载今日数据"""
        # TODO: 实现今日数据加载
        pass

    @exception_handler(reraise=False)
    def _save_daily_data(self):
        """保存每日数据"""
        try:
            # 获取输入数据
            weight = self.weight_input.get_value()
            bodyfat = self.bodyfat_input.get_value()
            calories = self.calories_input.get_value()
            protein = self.protein_input.get_value()
            carbs = self.carbs_input.get_value()
            fat = self.fat_input.get_value()
            strength_duration = self.strength_input.get_value()
            cardio_duration = self.cardio_input.get_value()

            # 验证数据
            if not weight:
                self._show_message("请输入体重数据", "warning")
                return

            # 保存数据
            data = {
                "date": date.today(),
                "weight": weight,
                "body_fat_percentage": bodyfat,
                "calories": calories,
                "protein": protein,
                "carbohydrates": carbs,
                "fat": fat,
                "strength_training_duration": strength_duration,
                "cardio_duration": cardio_duration
            }

            # 使用数据服务保存
            if self.data_service:
                self.data_service.save_daily_record(data)

            self._show_message("数据保存成功！", "success")

            # 清空输入框
            self._clear_input_fields()

            # 触发数据更新信号
            self.data_updated.emit(data)

        except Exception as e:
            self.logger.error(f"保存数据失败: {e}")
            self._show_message(f"保存失败: {e}", "error")

    def _clear_input_fields(self):
        """清空输入框"""
        for field in [self.weight_input, self.bodyfat_input, self.calories_input,
                      self.protein_input, self.carbs_input, self.fat_input,
                      self.strength_input, self.cardio_input]:
            field.clear()

    def _change_theme(self, theme: str):
        """切换主题"""
        try:
            # 更新配置
            settings.theme_mode = theme

            # 应用新主题
            if theme == "light":
                AppleTheme.set_light_theme()
            elif theme == "dark":
                AppleTheme.set_dark_theme()
            else:  # auto
                AppleTheme.set_auto_theme()

            # 重新应用样式
            self._apply_apple_style()

            # 发出主题变化信号
            self.theme_changed.emit(theme)

            self.logger.info(f"主题切换为: {theme}")

        except Exception as e:
            self.logger.error(f"主题切换失败: {e}")

    def _on_theme_changed(self, theme: str):
        """主题变化处理"""
        # 更新主题按钮状态
        buttons = [self.light_theme_btn, self.dark_theme_btn, self.auto_theme_btn]
        for btn in buttons:
            btn.setProperty("selected", False)

        if theme == "light":
            self.light_theme_btn.setProperty("selected", True)
        elif theme == "dark":
            self.dark_theme_btn.setProperty("selected", True)
        else:
            self.auto_theme_btn.setProperty("selected", True)

        # 刷新样式
        for btn in buttons:
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _toggle_sidebar(self):
        """切换侧边栏显示/隐藏"""
        if self.is_sidebar_collapsed:
            # 展开侧边栏
            self.sidebar_animation.setStartValue(60)  # 折叠宽度
            self.sidebar_animation.setEndValue(280)   # 正常宽度
            self.is_sidebar_collapsed = False
        else:
            # 折叠侧边栏
            self.sidebar_animation.setStartValue(280) # 正常宽度
            self.sidebar_animation.setEndValue(60)    # 折叠宽度
            self.is_sidebar_collapsed = True

        self.sidebar_animation.start()

    def _toggle_fullscreen(self):
        """切换全屏模式"""
        if self.is_fullscreen_mode:
            self.showNormal()
            self.window_state = WindowState.NORMAL
            self.is_fullscreen_mode = False
        else:
            self.showFullScreen()
            self.window_state = WindowState.FULLSCREEN
            self.is_fullscreen_mode = True

        self.window_state_changed.emit(self.window_state)

    def _on_window_state_changed(self, state: WindowState):
        """窗口状态变化处理"""
        self.logger.info(f"窗口状态变化: {state.value}")

    def _escape_key_pressed(self):
        """Escape键处理"""
        if self.is_fullscreen_mode:
            self._toggle_fullscreen()

    def _tray_icon_activated(self, reason):
        """托盘图标激活处理"""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_and_raise()

    def show_and_raise(self):
        """显示并置顶窗口"""
        self.show()
        self.raise_()
        self.activateWindow()

    def _show_quick_record(self):
        """显示快速记录对话框"""
        # TODO: 实现快速记录对话框
        self.show_and_raise()
        self._navigate_to_page(NavigationPage.DATA_INPUT)

    def _refresh_current_page(self):
        """刷新当前页面"""
        self._refresh_page_data(self.current_page)
        self._show_message("页面已刷新", "info")

    def _export_current_page_data(self):
        """导出当前页面数据"""
        # TODO: 实现数据导出
        self._show_message("导出功能正在开发中", "info")

    def _new_record(self):
        """新建记录"""
        self._navigate_to_page(NavigationPage.DATA_INPUT)

    def _import_data(self):
        """导入数据"""
        # TODO: 实现数据导入
        self._show_message("导入功能正在开发中", "info")

    def _export_all_data(self):
        """导出所有数据"""
        # TODO: 实现全部数据导出
        self._show_message("导出功能正在开发中", "info")

    def _backup_data(self):
        """备份数据"""
        # TODO: 实现数据备份
        self._show_message("备份功能正在开发中", "info")

    def _export_analytics_report(self):
        """导出分析报告"""
        # TODO: 实现分析报告导出
        self._show_message("报告导出功能正在开发中", "info")

    def _go_back(self):
        """返回"""
        # TODO: 实现页面历史返回
        pass

    def _go_forward(self):
        """前进"""
        # TODO: 实现页面历史前进
        pass

    def _show_user_guide(self):
        """显示用户指南"""
        QMessageBox.information(self, "用户指南", "用户指南功能正在开发中...")

    def _show_about(self):
        """显示关于对话框"""
        about_text = f"""
        <h3>{settings.app_name}</h3>
        <p>版本: {settings.app_version}</p>
        <p>基于人工智能的智能减脂监控系统</p>
        <p>© 2025 AI Fitness Lab. All rights reserved.</p>
        <p>Built with PyQt6 and Python</p>
        """

        QMessageBox.about(self, "关于", about_text)

    def _show_message(self, message: str, message_type: str = "info"):
        """显示状态消息"""
        self.status_message.setText(message)

        # 根据消息类型设置颜色
        colors = {
            "info": AppleColors.label_primary,
            "success": AppleColors.system_green,
            "warning": AppleColors.system_orange,
            "error": AppleColors.system_red
        }

        color = colors.get(message_type, AppleColors.label_primary)
        self.status_message.setStyleSheet(f"color: {color};")

        # 3秒后恢复默认状态
        QTimer.singleShot(3000, lambda: self.status_message.setText("就绪"))

    def _auto_save(self):
        """自动保存"""
        try:
            # 执行自动保存逻辑
            self._save_window_state()
            self.logger.debug("自动保存完成")
        except Exception as e:
            self.logger.error(f"自动保存失败: {e}")

    def _update_status(self):
        """更新状态信息"""
        try:
            # 更新连接状态
            if self.data_service and self.data_service.is_connected():
                self.connection_status.setStyleSheet(f"color: {AppleColors.system_green};")
                self.connection_status.setToolTip("数据库连接正常")
            else:
                self.connection_status.setStyleSheet(f"color: {AppleColors.system_red};")
                self.connection_status.setToolTip("数据库连接异常")

        except Exception as e:
            self.logger.error(f"状态更新失败: {e}")

    def _sync_data(self):
        """同步数据"""
        try:
            # 执行数据同步逻辑
            if self.data_service:
                self.data_service.sync()
            self.logger.debug("数据同步完成")
        except Exception as e:
            self.logger.error(f"数据同步失败: {e}")

    def show_loading(self, message: str = "加载中..."):
        """显示加载遮罩"""
        self.loading_overlay.findChild(QLabel).setText(message)
        self.loading_overlay.resize(self.size())
        self.loading_overlay.show()

    def hide_loading(self):
        """隐藏加载遮罩"""
        self.loading_overlay.hide()

    # 事件处理
    def closeEvent(self, event):
        """窗口关闭事件"""
        try:
            # 保存窗口状态
            self._save_window_state()

            # 停止定时器
            for timer in [self.auto_save_timer, self.status_update_timer, self.sync_timer]:
                timer.stop()

            # 关闭服务连接
            if self.data_service:
                self.data_service.close()

            # 隐藏到系统托盘（可选）
            if self.system_tray and self.system_tray.isVisible():
                self.hide()
                event.ignore()
                return

            self.logger.info("应用程序正常关闭")
            event.accept()

        except Exception as e:
            self.logger.error(f"关闭事件处理失败: {e}")
            event.accept()

    def resizeEvent(self, event):
        """窗口大小改变事件"""
        super().resizeEvent(event)

        # 调整加载遮罩大小
        if self.loading_overlay:
            self.loading_overlay.resize(self.size())

    def changeEvent(self, event):
        """窗口状态改变事件"""
        super().changeEvent(event)

        if event.type() == QEvent.Type.WindowStateChange:
            if self.isMinimized():
                self.window_state = WindowState.MINIMIZED
            elif self.isMaximized():
                self.window_state = WindowState.MAXIMIZED
            elif self.isFullScreen():
                self.window_state = WindowState.FULLSCREEN
            else:
                self.window_state = WindowState.NORMAL

            self.window_state_changed.emit(self.window_state)


if __name__ == "__main__":
    # 主窗口测试
    import sys
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv)

    # 设置应用程序属性
    app.setApplicationName("AI智能减脂监控系统")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("AI Fitness Lab")

    # 创建主窗口
    main_window = MainWindow()
    main_window.show()

    # 运行应用
    sys.exit(app.exec())