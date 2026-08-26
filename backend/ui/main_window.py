"""
============================================================
主窗口 (Main Window)
============================================================
职责：
  - QMainWindow 主框架：菜单栏、工具栏、中间部件、状态栏
  - 使用 QTabWidget 组织四个功能标签页
  - 菜单和工具栏操作绑定
  - 换肤功能集成
  - 状态栏实时时钟显示
============================================================
"""

import os
import logging
from datetime import datetime

from PySide6.QtWidgets import (
    QMainWindow, QTabWidget, QToolBar, QStatusBar,
    QLabel, QWidget, QMenuBar, QFileDialog, QStyle
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QFont, QIcon

from database.db_manager import DatabaseManager
from services.student_service import StudentService
from services.course_service import CourseService
from services.grade_service import GradeService
from services.grade_import_service import GradeImportService
from services.log_service import LogService
from ui.student_view import StudentView
from ui.course_view import CourseView
from ui.grade_view import GradeView
from ui.log_view import LogView
from ui.themes.theme_manager import ThemeManager
from ui.dialogs.toast import Toast
from ui.dialogs.confirm_dialog import ConfirmDialog

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """
    应用程序主窗口
    集成菜单栏、工具栏、标签页和状态栏
    """

    def __init__(self, db_manager: DatabaseManager,
                 theme_manager: ThemeManager):
        """
        初始化主窗口

        Args:
            db_manager: 数据库管理器
            theme_manager: 主题管理器
        """
        super().__init__()
        self.db_manager = db_manager
        self.theme_manager = theme_manager

        # 初始化服务层
        self.student_svc = StudentService(db_manager)
        self.course_svc = CourseService(db_manager)
        self.grade_svc = GradeService(db_manager)
        self.log_svc = LogService(db_manager)
        self.grade_import_svc = GradeImportService(db_manager, self.log_svc)

        # 窗口基本设置
        self.setWindowTitle("学生成绩管理系统 v1.0")
        self.setMinimumSize(1100, 700)
        self.resize(1280, 800)

        # 构建 UI 组件
        self._setup_menu_bar()
        self._setup_toolbar()
        self._setup_central_widget()
        self._setup_status_bar()

        # 启动状态栏时钟
        self._start_clock()

        # 记录启动日志
        self.log_svc.log("系统", "启动", "学生成绩管理系统启动")
        logger.info("主窗口初始化完成")

    # ============================================================
    # 菜单栏
    # ============================================================

    def _setup_menu_bar(self):
        """
        设置菜单栏
        包含：文件、管理、系统 三个一级菜单
        """
        menu_bar = self.menuBar()
        menu_bar.setFont(QFont("Microsoft YaHei", 10))

        # ---- 文件菜单 ----
        file_menu = menu_bar.addMenu("文件(&F)")

        # 导入（使用 Qt 标准图标代替 emoji，确保跨平台一致性）
        import_action = QAction(
            self.style().standardIcon(QStyle.SP_DialogOpenButton),
            "导入数据...", self
        )
        import_action.setShortcut("Ctrl+I")
        import_action.triggered.connect(self._on_import)
        file_menu.addAction(import_action)

        # 导出
        export_action = QAction(
            self.style().standardIcon(QStyle.SP_DialogSaveButton),
            "导出数据...", self
        )
        export_action.setShortcut("Ctrl+E")
        export_action.triggered.connect(self._on_export)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        # 退出
        exit_action = QAction(
            self.style().standardIcon(QStyle.SP_DialogCloseButton),
            "退出(&X)", self
        )
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self._on_exit)
        file_menu.addAction(exit_action)

        # ---- 管理菜单 ----
        manage_menu = menu_bar.addMenu("管理(&M)")

        student_action = QAction(
            self.style().standardIcon(QStyle.SP_FileIcon),
            "学生管理", self
        )
        student_action.triggered.connect(lambda: self.tab_widget.setCurrentIndex(0))
        manage_menu.addAction(student_action)

        course_action = QAction(
            self.style().standardIcon(QStyle.SP_DirIcon),
            "课程管理", self
        )
        course_action.triggered.connect(lambda: self.tab_widget.setCurrentIndex(1))
        manage_menu.addAction(course_action)

        grade_action = QAction(
            self.style().standardIcon(QStyle.SP_FileDialogDetailedView),
            "成绩管理", self
        )
        grade_action.triggered.connect(lambda: self.tab_widget.setCurrentIndex(2))
        manage_menu.addAction(grade_action)

        manage_menu.addSeparator()

        log_action = QAction(
            self.style().standardIcon(QStyle.SP_FileDialogListView),
            "系统日志", self
        )
        log_action.triggered.connect(lambda: self.tab_widget.setCurrentIndex(3))
        manage_menu.addAction(log_action)

        # ---- 系统菜单 ----
        system_menu = menu_bar.addMenu("系统(&S)")

        # 换肤子菜单（使用 Qt 标准图标）
        theme_menu = system_menu.addMenu(
            self.style().standardIcon(QStyle.SP_DesktopIcon),
            "换肤"
        )
        themes = self.theme_manager.get_available_themes()
        for key, info in themes.items():
            theme_action = QAction(f"  {info['name']}", self)
            # 使用默认参数捕获 key，避免闭包陷阱
            theme_action.triggered.connect(
                lambda checked, k=key: self._on_switch_theme(k)
            )
            theme_menu.addAction(theme_action)

        system_menu.addSeparator()

        # 关于
        about_action = QAction(
            self.style().standardIcon(QStyle.SP_MessageBoxInformation),
            "关于", self
        )
        about_action.triggered.connect(self._on_about)
        system_menu.addAction(about_action)

    # ============================================================
    # 工具栏
    # ============================================================

    def _setup_toolbar(self):
        """
        设置工具栏
        提供常用操作的快捷按钮
        """
        toolbar = QToolBar("主工具栏")
        toolbar.setMovable(False)
        toolbar.setFont(QFont("Microsoft YaHei", 10))
        toolbar.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.addToolBar(toolbar)

        # 学生管理按钮（使用 Qt 标准图标代替 emoji）
        student_btn = QAction(
            self.style().standardIcon(QStyle.SP_FileIcon),
            "学生", self
        )
        student_btn.setToolTip("切换到学生管理")
        student_btn.triggered.connect(
            lambda: self.tab_widget.setCurrentIndex(0)
        )
        toolbar.addAction(student_btn)

        # 课程管理按钮
        course_btn = QAction(
            self.style().standardIcon(QStyle.SP_DirIcon),
            "课程", self
        )
        course_btn.setToolTip("切换到课程管理")
        course_btn.triggered.connect(
            lambda: self.tab_widget.setCurrentIndex(1)
        )
        toolbar.addAction(course_btn)

        # 成绩管理按钮
        grade_btn = QAction(
            self.style().standardIcon(QStyle.SP_FileDialogDetailedView),
            "成绩", self
        )
        grade_btn.setToolTip("切换到成绩管理")
        grade_btn.triggered.connect(
            lambda: self.tab_widget.setCurrentIndex(2)
        )
        toolbar.addAction(grade_btn)

        toolbar.addSeparator()

        # 日志查看按钮
        log_btn = QAction(
            self.style().standardIcon(QStyle.SP_FileDialogListView),
            "日志", self
        )
        log_btn.setToolTip("查看系统操作日志")
        log_btn.triggered.connect(
            lambda: self.tab_widget.setCurrentIndex(3)
        )
        toolbar.addAction(log_btn)

        toolbar.addSeparator()

        # 换肤按钮
        theme_btn = QAction(
            self.style().standardIcon(QStyle.SP_DesktopIcon),
            "换肤", self
        )
        theme_btn.setToolTip("切换界面主题")
        theme_btn.triggered.connect(self._on_toggle_theme)
        toolbar.addAction(theme_btn)

    # ============================================================
    # 中间部件（标签页）
    # ============================================================

    def _setup_central_widget(self):
        """
        设置中间部件
        使用 QTabWidget 容纳四个管理标签页
        """
        self.tab_widget = QTabWidget()
        self.tab_widget.setFont(QFont("Microsoft YaHei", 10))

        # 学生管理标签页
        self.student_view = StudentView(
            self.student_svc, self.log_svc, self
        )
        self.tab_widget.addTab(self.student_view, "学生管理")

        # 课程管理标签页
        self.course_view = CourseView(
            self.course_svc, self.log_svc, self
        )
        self.tab_widget.addTab(self.course_view, "课程管理")

        # 成绩管理标签页
        self.grade_view = GradeView(
            self.student_svc, self.course_svc,
            self.grade_svc, self.log_svc,
            self.grade_import_svc, self
        )
        self.tab_widget.addTab(self.grade_view, "成绩管理")

        # 系统日志标签页
        self.log_view = LogView(self.log_svc, self)
        self.tab_widget.addTab(self.log_view, "系统日志")

        # 标签页切换时刷新数据
        self.tab_widget.currentChanged.connect(self._on_tab_changed)

        self.setCentralWidget(self.tab_widget)

    # ============================================================
    # 状态栏
    # ============================================================

    def _setup_status_bar(self):
        """
        设置状态栏
        显示数据库连接状态和实时时钟
        """
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # 数据库状态
        self.db_status_label = QLabel("  数据库: 已连接 ✓  ")
        self.status_bar.addWidget(self.db_status_label)

        # 当前主题
        self.theme_label = QLabel(
            f"  主题: {self.theme_manager.get_current_theme_name()}  "
        )
        self.status_bar.addWidget(self.theme_label)

        # 弹性空间
        spacer = QLabel("")
        self.status_bar.addWidget(spacer, 1)

        # 实时时钟
        self.clock_label = QLabel()
        self.status_bar.addPermanentWidget(self.clock_label)

    def _start_clock(self):
        """启动状态栏实时时钟（每秒更新）"""
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)
        self._update_clock()

    def _update_clock(self):
        """更新时钟显示"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.clock_label.setText(f"  {now}  ")

    # ============================================================
    # 事件处理
    # ============================================================

    def _on_tab_changed(self, index: int):
        """
        标签页切换事件：刷新目标页数据

        Args:
            index: 目标标签页索引
        """
        # 切换时刷新对应标签页的数据
        if index == 0:
            self.student_view.refresh_data()
        elif index == 1:
            self.course_view.refresh_data()
        elif index == 2:
            self.grade_view.refresh_data()
        elif index == 3:
            self.log_view.refresh_data()

    def _on_switch_theme(self, theme_key: str):
        """
        切换主题

        Args:
            theme_key: 主题标识
        """
        if self.theme_manager.apply_theme(theme_key):
            name = self.theme_manager.get_current_theme_name()
            self.theme_label.setText(f"  主题: {name}  ")
            self.log_svc.log("系统", "换肤", f"切换主题: {name}")
            Toast.success(self, f"已切换至 {name} 主题")
        else:
            Toast.error(self, "主题切换失败")

    def _on_toggle_theme(self):
        """快速切换主题（在两个主题间循环）"""
        new_key = self.theme_manager.toggle_theme()
        name = self.theme_manager.get_current_theme_name()
        self.theme_label.setText(f"  主题: {name}  ")
        self.log_svc.log("系统", "换肤", f"切换主题: {name}")
        Toast.success(self, f"已切换至 {name} 主题")

    def _on_import(self):
        """菜单 → 导入"""
        # 切换到当前活跃的标签页并触发导入
        idx = self.tab_widget.currentIndex()
        if idx == 0:
            self.student_view._on_import()
        elif idx == 1:
            self.course_view._on_import()
        elif idx == 2:
            self.grade_view._on_import()
        else:
            Toast.info(self, "请先切换到学生/课程/成绩标签页")

    def _on_export(self):
        """菜单 → 导出"""
        idx = self.tab_widget.currentIndex()
        if idx == 0:
            self.student_view._on_export_excel()
        elif idx == 1:
            self.course_view._on_export_excel()
        elif idx == 2:
            self.grade_view._on_export_excel()
        else:
            Toast.info(self, "请先切换到学生/课程/成绩标签页")

    def _on_about(self):
        """关于对话框"""
        ConfirmDialog.info(
            self, "关于",
            "学生成绩管理系统 v1.0\n\n"
            "基于 PySide6 (Qt6) 开发\n"
            "数据库: SQLite\n\n"
            "功能模块:\n"
            "• 学生信息管理 (CRUD + 批量导入/导出)\n"
            "• 课程信息管理 (CRUD + 选课关联)\n"
            "• 成绩信息管理 (录入/修改/作废/恢复/日志)\n"
            "• 系统操作日志\n"
            "• 双主题换肤 (深色科技/浅色清新)"
        )

    def _on_exit(self):
        """退出程序"""
        confirmed = ConfirmDialog.ask(
            self, "确认退出", "确定要退出学生成绩管理系统吗？"
        )
        if confirmed:
            self.log_svc.log("系统", "关闭", "系统正常退出")
            self.close()

    def closeEvent(self, event):
        """
        窗口关闭事件
        记录日志并清理资源
        """
        self.log_svc.log("系统", "关闭", "系统关闭")
        # 停止时钟定时器
        if hasattr(self, 'clock_timer'):
            self.clock_timer.stop()
        event.accept()
