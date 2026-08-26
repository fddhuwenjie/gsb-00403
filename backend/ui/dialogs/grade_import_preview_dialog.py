"""
============================================================
成绩导入预览对话框 (Grade Import Preview Dialog)
============================================================
职责：
  - 展示 CSV 导入预览结果
  - 分类显示新增、更新、格式错误、重复记录
  - 用户确认后执行写入
  - 支持撤销最近一批导入
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QWidget, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor


class GradeImportPreviewDialog(QDialog):
    """
    成绩导入预览对话框
    展示导入数据的分类预览，支持确认导入和撤销操作
    """

    def __init__(self, parent: QWidget, preview_data: dict,
                 has_undoable: bool = False,
                 last_batch_info: dict = None):
        """
        初始化预览对话框

        Args:
            parent: 父窗口
            preview_data: 预览数据字典
            has_undoable: 是否有可撤销的批次
            last_batch_info: 最近批次信息
        """
        super().__init__(parent)
        self.setWindowTitle("成绩导入预览")
        self.setModal(True)
        self.setMinimumSize(820, 600)
        self._preview = preview_data
        self._has_undoable = has_undoable
        self._last_batch = last_batch_info
        self._confirmed = False
        self._undo_requested = False

        self._setup_ui()
        self._fill_data()

    def _setup_ui(self):
        """构建对话框 UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 20, 24, 18)

        title = QLabel("成绩导入预览")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        layout.addWidget(title)

        filename = self._preview.get("filename", "")
        file_label = QLabel(f"文件: {filename}")
        file_label.setStyleSheet("font-size: 12px; opacity: 0.8;")
        layout.addWidget(file_label)

        summary = self._preview["summary"]
        summary_layout = QHBoxLayout()
        summary_layout.setSpacing(10)

        self._add_summary_card(summary_layout, "总记录", summary["total"], "#64748b")
        self._add_summary_card(summary_layout, "新增", summary["new_count"], "#22c55e")
        self._add_summary_card(summary_layout, "更新", summary["update_count"], "#3b82f6")
        self._add_summary_card(summary_layout, "格式错误", summary["error_count"], "#ef4444")
        self._add_summary_card(summary_layout, "重复", summary["duplicate_count"], "#f59e0b")

        layout.addLayout(summary_layout)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: rgba(148,163,184,0.3);")
        layout.addWidget(line)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        self.new_table = self._create_table(
            ["行号", "学号", "课程号", "成绩", "考试类型"]
        )
        self.tabs.addTab(self.new_table, f"新增记录 ({summary['new_count']})")

        self.update_table = self._create_table(
            ["行号", "学号", "课程号", "原成绩", "新成绩", "考试类型"]
        )
        self.tabs.addTab(self.update_table, f"更新记录 ({summary['update_count']})")

        self.error_table = self._create_table(
            ["行号", "学号", "课程号", "成绩", "考试类型", "错误原因"]
        )
        self.tabs.addTab(self.error_table, f"格式错误 ({summary['error_count']})")

        self.dup_table = self._create_table(
            ["行号", "学号", "课程号", "成绩", "考试类型", "首次出现行"]
        )
        self.tabs.addTab(self.dup_table, f"重复记录 ({summary['duplicate_count']})")

        btn_layout = QHBoxLayout()

        if self._has_undoable and self._last_batch:
            undo_btn = QPushButton("↶ 撤销上一批导入")
            undo_btn.setObjectName("warningButton")
            undo_btn.setMinimumHeight(38)
            undo_btn.setCursor(Qt.PointingHandCursor)
            undo_btn.setToolTip(
                f"批次号: {self._last_batch.get('batch_no', '')}\n"
                f"新增: {self._last_batch.get('new_count', 0)}  "
                f"更新: {self._last_batch.get('update_count', 0)}"
            )
            undo_btn.clicked.connect(self._on_undo)
            btn_layout.addWidget(undo_btn)

        btn_layout.addStretch()

        cancel_btn = QPushButton("取 消")
        cancel_btn.setMinimumWidth(100)
        cancel_btn.setMinimumHeight(38)
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        self.confirm_btn = QPushButton("确认导入")
        self.confirm_btn.setObjectName("primaryButton")
        self.confirm_btn.setMinimumWidth(120)
        self.confirm_btn.setMinimumHeight(38)
        self.confirm_btn.setCursor(Qt.PointingHandCursor)

        can_import = summary["new_count"] > 0 or summary["update_count"] > 0
        self.confirm_btn.setEnabled(can_import)
        self.confirm_btn.clicked.connect(self._on_confirm)
        btn_layout.addWidget(self.confirm_btn)

        layout.addLayout(btn_layout)

    def _add_summary_card(self, layout, label, count, color):
        """添加统计卡片到布局"""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(148,163,184,0.08);
                border-radius: 8px;
                padding: 8px 14px;
            }}
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(2)
        card_layout.setContentsMargins(14, 8, 14, 8)

        count_label = QLabel(str(count))
        count_label.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        count_label.setStyleSheet(f"color: {color};")
        count_label.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(count_label)

        text_label = QLabel(label)
        text_label.setStyleSheet("font-size: 11px; opacity: 0.7;")
        text_label.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(text_label)

        layout.addWidget(card)

    def _create_table(self, headers) -> QTableWidget:
        """创建带表头的表格"""
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        return table

    def _fill_data(self):
        """填充预览数据到各分类表格"""
        new_records = self._preview["new_records"]
        self.new_table.setRowCount(len(new_records))
        for row, rec in enumerate(new_records):
            values = [
                str(rec["row_number"]), rec["student_id"],
                rec["course_id"], str(rec["score"]), rec["exam_type"]
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                self.new_table.setItem(row, col, item)

        update_records = self._preview["update_records"]
        self.update_table.setRowCount(len(update_records))
        for row, rec in enumerate(update_records):
            values = [
                str(rec["row_number"]), rec["student_id"],
                rec["course_id"], str(rec["old_score"]),
                str(rec["new_score"]), rec["exam_type"]
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                if col == 3:
                    item.setForeground(QColor("#ef4444"))
                elif col == 4:
                    item.setForeground(QColor("#22c55e"))
                self.update_table.setItem(row, col, item)

        error_records = self._preview["error_records"]
        self.error_table.setRowCount(len(error_records))
        for row, rec in enumerate(error_records):
            values = [
                str(rec["row_number"]), rec["student_id"],
                rec["course_id"], rec["score_str"],
                rec["exam_type"], "; ".join(rec["errors"])
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                if col == 5:
                    item.setForeground(QColor("#ef4444"))
                self.error_table.setItem(row, col, item)

        dup_records = self._preview["duplicate_records"]
        self.dup_table.setRowCount(len(dup_records))
        for row, rec in enumerate(dup_records):
            values = [
                str(rec["row_number"]), rec["student_id"],
                rec["course_id"], str(rec["score"]),
                rec["exam_type"], f"第 {rec['first_row']} 行"
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                if col == 5:
                    item.setForeground(QColor("#f59e0b"))
                self.dup_table.setItem(row, col, item)

    def _on_confirm(self):
        """确认导入按钮"""
        self._confirmed = True
        self.accept()

    def _on_undo(self):
        """撤销按钮"""
        self._undo_requested = True
        self.reject()

    def is_confirmed(self) -> bool:
        """
        获取用户是否确认导入

        Returns:
            bool: 是否确认
        """
        return self._confirmed

    def is_undo_requested(self) -> bool:
        """
        获取用户是否请求撤销

        Returns:
            bool: 是否请求撤销
        """
        return self._undo_requested
