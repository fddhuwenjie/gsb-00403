"""
============================================================
系统日志视图 (System Log View)
============================================================
职责：
  - 系统操作日志列表展示
  - 按模块/关键词筛选日志
  - 刷新和清空功能
============================================================
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QPushButton, QLineEdit, QLabel, QComboBox
)
from PySide6.QtCore import Qt

from services.log_service import LogService
from ui.dialogs.toast import Toast
from ui.dialogs.confirm_dialog import ConfirmDialog


class LogView(QWidget):
    """
    系统日志查看标签页
    展示所有系统操作日志，支持按模块和关键词筛选
    """

    # 日志表格列
    COLUMNS = [
        ("id", "ID"),
        ("module", "模块"),
        ("operation", "操作"),
        ("detail", "详情"),
        ("created_at", "时间"),
    ]

    def __init__(self, log_service: LogService, parent=None):
        """
        初始化日志视图

        Args:
            log_service: 日志服务实例
            parent: 父窗口
        """
        super().__init__(parent)
        self.log_svc = log_service
        self._setup_ui()
        self.refresh_data()

    def _setup_ui(self):
        """构建 UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # ============ 筛选栏 ============
        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(8)

        # 模块筛选
        module_label = QLabel("模块：")
        filter_layout.addWidget(module_label)

        self.module_combo = QComboBox()
        self.module_combo.addItem("全部", "")
        self.module_combo.addItem("学生管理", "学生管理")
        self.module_combo.addItem("课程管理", "课程管理")
        self.module_combo.addItem("成绩管理", "成绩管理")
        self.module_combo.addItem("系统", "系统")
        self.module_combo.setMinimumHeight(36)
        self.module_combo.setMinimumWidth(120)
        self.module_combo.currentIndexChanged.connect(self._on_filter_changed)
        filter_layout.addWidget(self.module_combo)

        # 关键词搜索
        search_label = QLabel("搜索：")
        filter_layout.addWidget(search_label)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入关键词筛选日志...")
        self.search_input.setMinimumHeight(36)
        self.search_input.textChanged.connect(self._on_filter_changed)
        filter_layout.addWidget(self.search_input, 1)

        # 刷新按钮
        refresh_btn = QPushButton("刷 新")
        refresh_btn.setMinimumHeight(36)
        refresh_btn.setCursor(Qt.PointingHandCursor)
        refresh_btn.clicked.connect(self._on_refresh)
        filter_layout.addWidget(refresh_btn)

        main_layout.addLayout(filter_layout)

        # ============ 日志表格 ============
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels([c[1] for c in self.COLUMNS])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSortingEnabled(True)
        # 隐藏 ID 列
        self.table.setColumnHidden(0, True)
        # 列宽设置
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        # "详情"列占更多空间
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)

        main_layout.addWidget(self.table, 1)

        # ============ 底部 ============
        btn_layout = QHBoxLayout()
        self.count_label = QLabel("共 0 条日志")
        btn_layout.addWidget(self.count_label)
        btn_layout.addStretch()

        # 清空日志按钮
        clear_btn = QPushButton("[清空日志]")
        clear_btn.setObjectName("dangerButton")
        clear_btn.setMinimumHeight(36)
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self._on_clear)
        btn_layout.addWidget(clear_btn)

        main_layout.addLayout(btn_layout)

    def _on_refresh(self):
        """刷新按钮点击：刷新数据并弹出 Toast 提示"""
        self.refresh_data()
        Toast.success(self.window(), "日志已刷新")

    def refresh_data(self):
        """刷新日志数据"""
        module = self.module_combo.currentData() or ""
        keyword = self.search_input.text().strip()

        if module or keyword:
            data = self.log_svc.search(keyword=keyword, module=module)
        else:
            data = self.log_svc.get_all()

        self._fill_table(data)

    def _fill_table(self, data: list):
        """填充日志表格"""
        self.table.setRowCount(len(data))
        for row_idx, record in enumerate(data):
            for col_idx, (key, _) in enumerate(self.COLUMNS):
                value = str(record.get(key, ""))
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, col_idx, item)
        self.count_label.setText(f"共 {len(data)} 条日志")

    def _on_filter_changed(self):
        """筛选条件变化时刷新"""
        self.refresh_data()

    def _on_clear(self):
        """清空日志"""
        confirmed = ConfirmDialog.ask(
            self, "确认清空",
            "确定要清空所有系统日志吗？\n此操作不可撤销！",
            danger=True
        )
        if confirmed:
            try:
                count = self.log_svc.clear_logs()
                Toast.success(self.window(), f"已清空 {count} 条日志")
                self.refresh_data()
            except Exception as e:
                Toast.error(self.window(), f"清空失败: {e}")
