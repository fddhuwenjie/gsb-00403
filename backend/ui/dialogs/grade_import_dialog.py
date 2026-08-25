"""
============================================================
成绩导入预览对话框 (Grade Import Preview Dialog)
============================================================
职责：
  - 选择 CSV / Excel 文件并调用 GradeImportService 处理
  - CSV：分类预览（新增/更新/格式错误/重复），确认后按批次写入
  - Excel (.xlsx)：沿用原有解析方法直接导入（与旧版行为一致）
  - 支持撤销最近一批 CSV 导入
说明：
  - 本模块仅负责界面展示与交互，导入逻辑全部在
    services.grade_import_service 中实现
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox,
    QFileDialog, QWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox,
    QTextEdit
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

from services.grade_import_service import GradeImportService

# 预览类别与显示颜色
CATEGORY_STYLE = {
    "新增": QColor("#2e7d32"),
    "更新": QColor("#1565c0"),
    "格式错误": QColor("#c62828"),
    "重复": QColor("#ef6c00"),
}


class GradeImportDialog(QDialog):
    """
    成绩导入预览对话框
    先解析预览，确认后才写入；支持撤销最近一批导入
    """

    # 预览表格列定义
    COLUMNS = [
        ("row", "行号"),
        ("category", "类别"),
        ("student_id", "学号"),
        ("course_id", "课程号"),
        ("score", "成绩"),
        ("exam_type", "考试类型"),
        ("remark", "说明"),
    ]

    def __init__(self, parent: QWidget,
                 import_service: GradeImportService,
                 on_committed=None):
        """
        初始化导入预览对话框

        Args:
            parent: 父窗口
            import_service: 成绩导入服务实例
            on_committed: 写入或撤销成功后的回调（用于刷新列表）
        """
        super().__init__(parent)
        self.setWindowTitle("成绩导入预览")
        self.setModal(True)
        self.setMinimumWidth(780)
        self.setMinimumHeight(520)

        self.import_svc = import_service
        self._on_committed = on_committed
        self._file_path = ""
        self._analysis = None      # 当前预览分类结果
        self._preview_rows = []    # 展开后的预览行

        self._setup_ui()
        self._refresh_undo_state()

    def _setup_ui(self):
        """构建对话框 UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(24, 20, 24, 20)

        # ---- 标题 ----
        title_label = QLabel("成绩导入 - 预览确认")
        title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        main_layout.addWidget(title_label)

        # ---- 文件选择区 ----
        file_layout = QHBoxLayout()
        self.file_label = QLabel("未选择文件（支持 .csv / .xlsx）")
        self.file_label.setMinimumHeight(36)
        file_layout.addWidget(self.file_label, 1)

        select_btn = QPushButton("选择文件")
        select_btn.setMinimumHeight(36)
        select_btn.setCursor(Qt.PointingHandCursor)
        select_btn.clicked.connect(self._on_select_file)
        file_layout.addWidget(select_btn)
        main_layout.addLayout(file_layout)

        # ---- 格式说明 ----
        hint_label = QLabel(
            "列顺序: 学号, 课程号, 成绩, 考试类型(期中/期末/总评，可空默认为期末)\n"
            "• CSV (.csv)：先解析预览，确认后按批次写入，可撤销\n"
            "• Excel (.xlsx)：沿用原有方式直接导入"
        )
        hint_label.setStyleSheet("font-size: 11px; opacity: 0.7;")
        main_layout.addWidget(hint_label)

        # ---- 统计摘要 ----
        self.summary_label = QLabel("请先选择文件进行解析")
        self.summary_label.setMinimumHeight(28)
        main_layout.addWidget(self.summary_label)

        # ---- 类别筛选 ----
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("显示类别："))
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["全部", "新增", "更新", "格式错误", "重复"])
        self.filter_combo.setMinimumHeight(32)
        self.filter_combo.currentTextChanged.connect(self._fill_table)
        filter_layout.addWidget(self.filter_combo)
        filter_layout.addStretch()
        main_layout.addLayout(filter_layout)

        # ---- 预览表格 ----
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels([c[1] for c in self.COLUMNS])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        main_layout.addWidget(self.table, 1)

        # ---- 日志输出区（Excel 直接导入结果等） ----
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setPlaceholderText("导入结果将显示在此处...")
        self.log_text.setMaximumHeight(110)
        main_layout.addWidget(self.log_text)

        # ---- 按钮区 ----
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.undo_btn = QPushButton("撤销上一批导入")
        self.undo_btn.setMinimumWidth(130)
        self.undo_btn.setMinimumHeight(38)
        self.undo_btn.setCursor(Qt.PointingHandCursor)
        self.undo_btn.clicked.connect(self._on_undo)
        btn_layout.addWidget(self.undo_btn)

        close_btn = QPushButton("关 闭")
        close_btn.setMinimumWidth(100)
        close_btn.setMinimumHeight(38)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.reject)
        btn_layout.addWidget(close_btn)

        self.confirm_btn = QPushButton("确认导入")
        self.confirm_btn.setObjectName("primaryButton")
        self.confirm_btn.setMinimumWidth(100)
        self.confirm_btn.setMinimumHeight(38)
        self.confirm_btn.setCursor(Qt.PointingHandCursor)
        self.confirm_btn.setEnabled(False)
        self.confirm_btn.clicked.connect(self._on_confirm)
        btn_layout.addWidget(self.confirm_btn)

        main_layout.addLayout(btn_layout)

    # --------------------------------------------------------
    # 文件解析与预览
    # --------------------------------------------------------

    def _on_select_file(self):
        """选择文件：CSV 走解析预览流程，Excel 沿用原有直接导入"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择成绩导入文件", "",
            "数据文件 (*.csv *.xlsx);;CSV 文件 (*.csv);;Excel 文件 (*.xlsx)"
        )
        if not filepath:
            return
        if filepath.lower().endswith(".xlsx"):
            self._import_excel(filepath)
        elif filepath.lower().endswith(".csv"):
            self._parse_csv(filepath)
        else:
            QMessageBox.warning(self, "格式不支持", "仅支持 .csv 或 .xlsx 文件")

    def _parse_csv(self, filepath: str):
        """
        解析 CSV 文件并展示分类预览

        Args:
            filepath: CSV 文件路径
        """
        try:
            analysis = self.import_svc.analyze_csv(filepath)
        except Exception as e:
            QMessageBox.warning(self, "解析失败", f"无法解析文件：\n{e}")
            return

        self._file_path = filepath
        self._analysis = analysis
        self.file_label.setText(f"已选择: {filepath.split('/')[-1]}")
        self.log_text.clear()
        self._build_preview_rows()
        self._fill_table()
        self._update_summary()
        self.confirm_btn.setEnabled(
            bool(analysis["new"] or analysis["update"]))

    def _import_excel(self, filepath: str):
        """
        沿用原有方式直接导入 Excel（无预览，与旧版行为一致）

        Args:
            filepath: Excel 文件路径
        """
        answer = QMessageBox.question(
            self, "Excel 直接导入",
            "Excel 文件将沿用原有方式直接导入（无预览与批次撤销）。\n继续吗？"
        )
        if answer != QMessageBox.Yes:
            return
        try:
            success, fail, errors = self.import_svc.import_excel_legacy(filepath)
        except Exception as e:
            QMessageBox.warning(self, "导入失败", str(e))
            return

        self._reset_preview()
        self.file_label.setText(f"已选择: {filepath.split('/')[-1]}")
        self.log_text.clear()
        self.log_text.append(f"✓ Excel 导入完成: 成功 {success} 条, 失败 {fail} 条")
        for err in errors[:20]:
            self.log_text.append(f"  ✗ {err}")
        if len(errors) > 20:
            self.log_text.append(f"  ... 共 {len(errors)} 条错误")
        self.summary_label.setText(
            f"Excel 直接导入完成：成功 {success} 条，失败 {fail} 条")
        if self._on_committed:
            self._on_committed()

    def _build_preview_rows(self):
        """将分类结果展开为统一的预览行列表"""
        rows = []
        for item in self._analysis["new"]:
            rows.append(self._make_row("新增", item, ""))
        for item in self._analysis["update"]:
            remark = f"原成绩 {item['old_score']} -> {item['score']}"
            rows.append(self._make_row("更新", item, remark))
        for item in self._analysis["error"]:
            rows.append(self._make_row("格式错误", item["raw"],
                                       item["reason"], item["row"]))
        for item in self._analysis["duplicate"]:
            rows.append(self._make_row("重复", item["raw"],
                                       item["reason"], item["row"]))
        self._preview_rows = rows

    def _make_row(self, category: str, data: dict,
                  remark: str, row_no=None) -> dict:
        """
        构造一条预览行

        Args:
            category: 类别名称
            data: 成绩数据或原始记录
            remark: 说明文字
            row_no: 行号，缺省取 data 中的 row 字段

        Returns:
            dict: 预览行
        """
        return {
            "row": row_no if row_no is not None else data.get("row", ""),
            "category": category,
            "student_id": data.get("student_id", ""),
            "course_id": data.get("course_id", ""),
            "score": data.get("score", ""),
            "exam_type": data.get("exam_type", ""),
            "remark": remark,
        }

    def _fill_table(self):
        """按筛选类别填充预览表格"""
        filter_text = self.filter_combo.currentText()
        rows = [r for r in self._preview_rows
                if filter_text == "全部" or r["category"] == filter_text]

        self.table.setRowCount(len(rows))
        for row_idx, row in enumerate(rows):
            for col_idx, (key, _) in enumerate(self.COLUMNS):
                item = QTableWidgetItem(str(row.get(key, "")))
                item.setTextAlignment(Qt.AlignCenter)
                if key == "category":
                    item.setForeground(CATEGORY_STYLE.get(row["category"]))
                self.table.setItem(row_idx, col_idx, item)

    def _update_summary(self):
        """更新顶部分类统计摘要"""
        a = self._analysis
        self.summary_label.setText(
            f"解析完成：新增 {len(a['new'])} 条 | 更新 {len(a['update'])} 条 | "
            f"格式错误 {len(a['error'])} 条（不会导入） | "
            f"重复 {len(a['duplicate'])} 条（不会导入）"
        )

    # --------------------------------------------------------
    # 确认导入与撤销
    # --------------------------------------------------------

    def _on_confirm(self):
        """确认导入：写入数据库并记录批次"""
        if not self._analysis:
            return
        count = len(self._analysis["new"]) + len(self._analysis["update"])
        answer = QMessageBox.question(
            self, "确认导入",
            f"将写入 {count} 条成绩记录，确认导入吗？"
        )
        if answer != QMessageBox.Yes:
            return
        try:
            result = self.import_svc.confirm_import(
                self._analysis, self._file_path)
        except Exception as e:
            QMessageBox.critical(self, "导入失败", str(e))
            return

        QMessageBox.information(
            self, "导入完成",
            f"批次号: {result['batch_no']}\n"
            f"新增 {result['new_count']} 条, 更新 {result['update_count']} 条"
        )
        self._reset_preview()
        self._refresh_undo_state()
        if self._on_committed:
            self._on_committed()

    def _on_undo(self):
        """撤销最近一批导入"""
        batch = self.import_svc.get_active_batch()
        if not batch:
            QMessageBox.information(self, "提示", "没有可撤销的导入批次")
            return
        answer = QMessageBox.question(
            self, "撤销导入",
            f"将撤销批次 {batch['batch_no']}：\n"
            f"删除本批新增 {batch['new_count']} 条，"
            f"恢复本批更新 {batch['update_count']} 条。\n确认撤销吗？"
        )
        if answer != QMessageBox.Yes:
            return
        try:
            result = self.import_svc.undo_last_batch()
        except Exception as e:
            QMessageBox.critical(self, "撤销失败", str(e))
            return

        QMessageBox.information(
            self, "撤销完成",
            f"批次 {result['batch_no']} 已撤销：\n"
            f"删除新增 {result['removed']} 条, 恢复更新 {result['restored']} 条"
        )
        self._refresh_undo_state()
        if self._on_committed:
            self._on_committed()

    def _reset_preview(self):
        """清空当前预览状态"""
        self._analysis = None
        self._preview_rows = []
        self._file_path = ""
        self.file_label.setText("未选择文件（支持 .csv / .xlsx）")
        self.summary_label.setText("请先选择文件进行解析")
        self.table.setRowCount(0)
        self.confirm_btn.setEnabled(False)

    def _refresh_undo_state(self):
        """根据是否存在可撤销批次更新撤销按钮状态"""
        batch = self.import_svc.get_active_batch()
        self.undo_btn.setEnabled(batch is not None)
        if batch:
            self.undo_btn.setText(f"撤销批次 {batch['batch_no']}")
        else:
            self.undo_btn.setText("撤销上一批导入")
