"""
============================================================
成绩导入预览对话框 (Grade Import Preview Dialog)
============================================================
职责：
  - 选择成绩 CSV 文件
  - 调用 GradeImportService 解析并分类预览
    （新增 / 更新 / 格式错误 / 重复记录）
  - 用户确认后才写入数据库，并展示批次号
  - 支持在对话框内撤销最近一批导入

说明：
  - 本模块只负责界面交互，所有导入/撤销逻辑均在
    services.grade_import_service 中实现
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QWidget,
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

from ui.dialogs.toast import Toast


class GradeImportDialog(QDialog):
    """
    成绩导入预览对话框
    先预览分类结果，用户确认后才提交写入，提交后可撤销本批
    """

    def __init__(self, parent: QWidget, import_service):
        """
        初始化导入预览对话框

        Args:
            parent: 父窗口
            import_service: GradeImportService 实例（导入逻辑服务）
        """
        super().__init__(parent)
        self.import_svc = import_service
        self._file_path = ""        # 当前选择的 CSV 路径
        self._preview = None        # 最近一次预览结果
        self._batch_no = ""         # 本次对话框内成功导入的批次号
        self.changed = False        # 数据是否发生变更（供父视图判断是否刷新）

        self.setWindowTitle("成绩导入（预览 / 确认 / 撤销）")
        self.setModal(True)
        self.setMinimumWidth(720)
        self.setMinimumHeight(560)

        self._setup_ui()

    # ============================================================
    # UI 构建
    # ============================================================

    def _setup_ui(self):
        """构建对话框界面"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(24, 20, 24, 18)

        # ---- 标题 ----
        title_label = QLabel("成绩导入预览")
        title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        main_layout.addWidget(title_label)

        # ---- 文件选择区 ----
        file_layout = QHBoxLayout()
        self.file_label = QLabel("未选择文件")
        self.file_label.setMinimumHeight(34)
        file_layout.addWidget(self.file_label, 1)

        select_btn = QPushButton("选择 CSV 文件")
        select_btn.setMinimumHeight(34)
        select_btn.setCursor(Qt.PointingHandCursor)
        select_btn.clicked.connect(self._on_select_file)
        file_layout.addWidget(select_btn)

        self.preview_btn = QPushButton("解析预览")
        self.preview_btn.setObjectName("primaryButton")
        self.preview_btn.setMinimumHeight(34)
        self.preview_btn.setCursor(Qt.PointingHandCursor)
        self.preview_btn.setEnabled(False)
        self.preview_btn.clicked.connect(self._on_preview)
        file_layout.addWidget(self.preview_btn)
        main_layout.addLayout(file_layout)

        # ---- 格式说明 ----
        hint_label = QLabel(
            "CSV 列顺序: 学号, 课程号, 成绩, 考试类型(期中/期末/总评，留空默认期末)；"
            "第1行为表头。导入前请确保学生和课程已存在。"
        )
        hint_label.setWordWrap(True)
        hint_label.setStyleSheet("font-size: 11px; opacity: 0.7;")
        main_layout.addWidget(hint_label)

        # ---- 统计摘要 ----
        self.summary_label = QLabel("请选择文件并点击「解析预览」")
        self.summary_label.setMinimumHeight(28)
        self.summary_label.setStyleSheet("font-size: 12px;")
        main_layout.addWidget(self.summary_label)

        # ---- 分类结果选项卡 ----
        self.tab_widget = QTabWidget()
        self.new_table = self._create_table(
            ["行号", "学号", "课程号", "成绩", "考试类型"]
        )
        self.update_table = self._create_table(
            ["行号", "学号", "课程号", "考试类型", "原成绩", "新成绩"]
        )
        self.error_table = self._create_table(
            ["行号", "学号", "课程号", "成绩(原文)", "考试类型", "错误原因"]
        )
        self.duplicate_table = self._create_table(
            ["行号", "学号", "课程号", "成绩", "考试类型", "重复说明"]
        )
        self.tab_widget.addTab(self.new_table, "新增 (0)")
        self.tab_widget.addTab(self.update_table, "更新 (0)")
        self.tab_widget.addTab(self.error_table, "格式错误 (0)")
        self.tab_widget.addTab(self.duplicate_table, "重复记录 (0)")
        main_layout.addWidget(self.tab_widget, 1)

        # ---- 批次状态 ----
        self.batch_label = QLabel("")
        self.batch_label.setStyleSheet("font-size: 12px; color: #22c55e;")
        main_layout.addWidget(self.batch_label)

        # ---- 按钮区 ----
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        close_btn = QPushButton("关 闭")
        close_btn.setMinimumWidth(96)
        close_btn.setMinimumHeight(36)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.reject)
        btn_layout.addWidget(close_btn)

        self.undo_btn = QPushButton("撤销本批导入")
        self.undo_btn.setObjectName("dangerButton")
        self.undo_btn.setMinimumWidth(120)
        self.undo_btn.setMinimumHeight(36)
        self.undo_btn.setCursor(Qt.PointingHandCursor)
        self.undo_btn.setEnabled(False)
        self.undo_btn.clicked.connect(self._on_undo)
        btn_layout.addWidget(self.undo_btn)

        self.confirm_btn = QPushButton("确认导入")
        self.confirm_btn.setObjectName("primaryButton")
        self.confirm_btn.setMinimumWidth(110)
        self.confirm_btn.setMinimumHeight(36)
        self.confirm_btn.setCursor(Qt.PointingHandCursor)
        self.confirm_btn.setEnabled(False)
        self.confirm_btn.clicked.connect(self._on_confirm)
        btn_layout.addWidget(self.confirm_btn)

        main_layout.addLayout(btn_layout)

    def _create_table(self, headers: list) -> QTableWidget:
        """创建一个只读、整行选择的预览表格"""
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        return table

    # ============================================================
    # 事件处理
    # ============================================================

    def _on_select_file(self):
        """打开文件选择对话框，限定 CSV 文件"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择成绩 CSV 文件", "", "CSV 文件 (*.csv);;所有文件 (*)"
        )
        if not filepath:
            return
        self._file_path = filepath
        self._preview = None
        self._batch_no = ""
        filename = filepath.replace("\\", "/").split("/")[-1]
        self.file_label.setText(f"已选择: {filename}")
        self.preview_btn.setEnabled(True)
        self.confirm_btn.setEnabled(False)
        self.undo_btn.setEnabled(False)
        self.batch_label.setText("")
        self.summary_label.setText("文件已选择，请点击「解析预览」")
        self._clear_tables()

    def _on_preview(self):
        """解析 CSV 并填充分类预览表格（不写数据库）"""
        if not self._file_path:
            return
        try:
            self._preview = self.import_svc.preview_csv(self._file_path)
        except Exception as e:
            Toast.error(self.window(), f"解析失败: {e}")
            return

        if self._preview["total"] == 0:
            Toast.warning(self.window(), "文件中没有可导入的数据行")
            return

        self._fill_preview(self._preview)

    def _on_confirm(self):
        """用户确认后提交导入，写入数据库并生成批次号"""
        if not self._preview:
            return
        try:
            result = self.import_svc.commit_preview(self._preview)
        except ValueError as e:
            Toast.warning(self.window(), str(e))
            return
        except Exception as e:
            Toast.error(self.window(), f"导入失败: {e}")
            return

        self._batch_no = result["batch_no"]
        self.changed = True
        self.batch_label.setText(
            f"✓ 导入成功，批次号: {result['batch_no']}  "
            f"（新增 {result['new_count']} 条，更新 {result['update_count']} 条）"
        )
        self.confirm_btn.setEnabled(False)
        self.preview_btn.setEnabled(False)
        self.undo_btn.setEnabled(True)
        self.undo_btn.setFocus()
        Toast.success(
            self.window(),
            f"导入成功: 批次 {result['batch_no']}，可在下次导入前撤销"
        )

    def _on_undo(self):
        """撤销最近一批导入（删除新增、恢复更新前分数）"""
        try:
            result = self.import_svc.undo_last_batch()
        except ValueError as e:
            Toast.warning(self.window(), str(e))
            return
        except Exception as e:
            Toast.error(self.window(), f"撤销失败: {e}")
            return

        self.changed = True
        self.batch_label.setText(
            f"↶ 已撤销批次 {result['batch_no']}："
            f"删除新增 {result['deleted_count']} 条，"
            f"恢复更新 {result['restored_count']} 条"
        )
        self.batch_label.setStyleSheet("font-size: 12px; color: #f59e0b;")
        self.undo_btn.setEnabled(False)
        self.confirm_btn.setEnabled(False)
        Toast.success(self.window(), "已撤销最近一批导入")

    # ============================================================
    # 表格填充
    # ============================================================

    def _clear_tables(self):
        """清空所有预览表格和选项卡计数"""
        for table in (self.new_table, self.update_table,
                      self.error_table, self.duplicate_table):
            table.setRowCount(0)
        for idx in range(self.tab_widget.count()):
            title = self.tab_widget.tabText(idx).split(" (")[0]
            self.tab_widget.setTabText(idx, f"{title} (0)")

    def _fill_table(self, table: QTableWidget, rows: list, keys: list):
        """按指定字段键将记录行填充到表格"""
        table.setRowCount(len(rows))
        for row_idx, record in enumerate(rows):
            for col_idx, key in enumerate(keys):
                item = QTableWidgetItem(str(record.get(key, "")))
                item.setTextAlignment(Qt.AlignCenter)
                # 错误/重复表格中的原因列用红色突出
                if key in ("reason",) :
                    item.setForeground(QColor("#ef4444"))
                table.setItem(row_idx, col_idx, item)

    def _fill_preview(self, preview: dict):
        """根据预览结果填充四个分类表格、选项卡标题和统计摘要"""
        new_recs = preview["new_records"]
        upd_recs = preview["update_records"]
        err_recs = preview["error_records"]
        dup_recs = preview["duplicate_records"]

        self._fill_table(
            self.new_table, new_recs,
            ["line_no", "student_id", "course_id", "score", "exam_type"]
        )
        self._fill_table(
            self.update_table, upd_recs,
            ["line_no", "student_id", "course_id", "exam_type",
             "old_score", "new_score"]
        )
        self._fill_table(
            self.error_table, err_recs,
            ["line_no", "student_id", "course_id", "score_raw",
             "exam_type", "reason"]
        )
        self._fill_table(
            self.duplicate_table, dup_recs,
            ["line_no", "student_id", "course_id", "score",
             "exam_type", "reason"]
        )

        # 更新选项卡计数
        titles = [
            f"新增 ({len(new_recs)})",
            f"更新 ({len(upd_recs)})",
            f"格式错误 ({len(err_recs)})",
            f"重复记录 ({len(dup_recs)})",
        ]
        for idx, title in enumerate(titles):
            self.tab_widget.setTabText(idx, title)

        # 有格式错误或重复时自动切到对应选项卡提醒用户
        if err_recs:
            self.tab_widget.setCurrentIndex(2)
        elif dup_recs:
            self.tab_widget.setCurrentIndex(3)
        else:
            self.tab_widget.setCurrentIndex(0)

        # 摘要信息
        valid_count = len(new_recs) + len(upd_recs)
        self.summary_label.setText(
            f"共解析 {preview['total']} 行："
            f"<span style='color:#22c55e;'>新增 {len(new_recs)}</span> | "
            f"<span style='color:#3b82f6;'>更新 {len(upd_recs)}</span> | "
            f"<span style='color:#ef4444;'>格式错误 {len(err_recs)}</span> | "
            f"<span style='color:#f59e0b;'>重复 {len(dup_recs)}</span>"
            f"&nbsp;&nbsp;确认后将写入 {valid_count} 条有效记录"
        )
        self.confirm_btn.setEnabled(valid_count > 0)
        self.undo_btn.setEnabled(False)
        self.batch_label.setText("")
