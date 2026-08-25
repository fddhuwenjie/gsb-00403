"""
============================================================
成绩导入预览对话框 (Grade Import Preview Dialog)
============================================================
职责：
  - 选择 CSV 文件并解析预览
  - 分类展示新增/更新/格式错误/重复记录
  - 用户确认后触发写库（写库逻辑由 GradeImportService 完成）
  - 提供“撤销最近一批”入口

设计约束：
  - 本对话框只负责界面与交互，不直接操作数据库
  - 解析、写库、撤销全部委托给 GradeImportService
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QWidget, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from utils.export_utils import import_from_csv, import_from_excel

# 成绩导入列顺序（与既有约定一致）
GRADE_HEADERS = ["student_id", "course_id", "score", "exam_type"]


class ImportPreviewDialog(QDialog):
    """
    成绩导入预览对话框
    先预览分类结果，用户确认后才写入数据库，并支持撤销最近一批
    """

    def __init__(self, parent: QWidget, import_service, log_service=None):
        """
        初始化导入预览对话框

        Args:
            parent: 父窗口
            import_service: GradeImportService 实例（承担全部导入逻辑）
            log_service: 可选，系统日志服务
        """
        super().__init__(parent)
        self.setWindowTitle("成绩导入预览与撤销")
        self.setModal(True)
        self.setMinimumSize(720, 520)

        self._svc = import_service
        self._log_svc = log_service
        self._file_path = ""
        self._preview = None
        self._committed = False  # 本次会话是否已写入

        self._setup_ui()
        self._refresh_undo_state()

    def _setup_ui(self):
        """构建预览对话框 UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(28, 24, 28, 20)

        title = QLabel("成绩导入预览与撤销")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        layout.addWidget(title)

        hint = QLabel(
            "列顺序：学号, 课程号, 成绩, 考试类型(期中/期末/总评)。\n"
            "先解析预览，确认无误后再写入数据库。"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("font-size: 11px; opacity: 0.7;")
        layout.addWidget(hint)

        # ---- 文件选择区 ----
        file_layout = QHBoxLayout()
        self.file_label = QLabel("未选择文件")
        self.file_label.setMinimumHeight(34)
        file_layout.addWidget(self.file_label, 1)
        select_btn = QPushButton("选择CSV文件")
        select_btn.setMinimumHeight(34)
        select_btn.setCursor(Qt.PointingHandCursor)
        select_btn.clicked.connect(self._on_select_file)
        file_layout.addWidget(select_btn)
        layout.addLayout(file_layout)

        # ---- 预览分类标签页 ----
        self.tabs = QTabWidget()
        self.tab_tables = {}
        for key, name in [
            ("new", "新增"), ("update", "更新"),
            ("error", "格式错误"), ("duplicate", "重复"),
        ]:
            table = self._make_table(key)
            self.tab_tables[key] = table
            self.tabs.addTab(table, name)
        layout.addWidget(self.tabs, 1)

        # ---- 汇总标签 ----
        self.summary_label = QLabel("请选择文件以生成预览")
        self.summary_label.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.summary_label)

        # ---- 按钮区 ----
        btn_layout = QHBoxLayout()

        self.undo_btn = QPushButton("撤销最近一批")
        self.undo_btn.setMinimumHeight(38)
        self.undo_btn.setCursor(Qt.PointingHandCursor)
        self.undo_btn.clicked.connect(self._on_undo)
        btn_layout.addWidget(self.undo_btn)

        btn_layout.addStretch()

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

        layout.addLayout(btn_layout)

    def _make_table(self, key: str) -> QTableWidget:
        """创建一个分类预览表格（内部方法）"""
        table = QTableWidget()
        cols = ["行号", "学号", "课程号", "成绩", "考试类型"]
        if key == "update":
            cols = ["行号", "学号", "课程号", "原分数", "新分数", "考试类型"]
        elif key == "error" or key == "duplicate":
            cols = ["行号", "学号", "课程号", "成绩", "考试类型", "原因"]
        table.setColumnCount(len(cols))
        table.setHorizontalHeaderLabels(cols)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        return table

    def _on_select_file(self):
        """选择文件并立即解析生成预览"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择成绩CSV文件", "",
            "CSV 文件 (*.csv);;Excel 文件 (*.xlsx);;所有文件 (*)"
        )
        if not filepath:
            return
        self._file_path = filepath
        filename = filepath.replace("\\", "/").split("/")[-1]
        self.file_label.setText(f"已选择: {filename}")
        self._parse_and_preview()

    def _parse_and_preview(self):
        """读取文件并调用服务生成预览分类结果"""
        if self._file_path.endswith(".xlsx"):
            records = import_from_excel(self._file_path, GRADE_HEADERS)
        else:
            records = import_from_csv(self._file_path, GRADE_HEADERS)

        self._preview = self._svc.preview(records)
        self._render_preview()

        writable = len(self._preview["new"]) + len(self._preview["update"])
        self.confirm_btn.setEnabled(writable > 0)
        self.summary_label.setText(
            f"新增 {len(self._preview['new'])} 条，"
            f"更新 {len(self._preview['update'])} 条，"
            f"格式错误 {len(self._preview['error'])} 条，"
            f"重复 {len(self._preview['duplicate'])} 条"
        )

    def _render_preview(self):
        """将预览结果填充到各分类表格（内部方法）"""
        for key, table in self.tab_tables.items():
            items = self._preview.get(key, [])
            table.setRowCount(len(items))
            for r, it in enumerate(items):
                if key == "update":
                    values = [it["row"], it["student_id"], it["course_id"],
                              it.get("old_score", ""), it["score"],
                              it["exam_type"]]
                elif key in ("error", "duplicate"):
                    score_show = it["score"] if it["score"] is not None \
                        else it["score_raw"]
                    values = [it["row"], it["student_id"], it["course_id"],
                              score_show, it["exam_type"], it.get("reason", "")]
                else:  # new
                    values = [it["row"], it["student_id"], it["course_id"],
                              it["score"], it["exam_type"]]
                for c, v in enumerate(values):
                    table.setItem(r, c, QTableWidgetItem(str(v)))

    def _on_confirm(self):
        """用户确认后写入数据库"""
        from ui.dialogs.toast import Toast

        if not self._preview:
            return
        try:
            result = self._svc.commit(self._preview, self._file_path)
        except ValueError as e:
            # 无可写入记录等边界情况：给出明确提示，不写库
            Toast.warning(self.window(), str(e))
            return
        self._committed = True
        Toast.success(
            self.window(),
            f"导入成功：批次{result['batch_no']}，"
            f"新增{result['insert_count']}条，更新{result['update_count']}条"
        )
        # 写库后禁用确认，避免重复导入；刷新撤销按钮
        self.confirm_btn.setEnabled(False)
        self._refresh_undo_state()

    def _on_undo(self):
        """撤销最近一批导入"""
        from ui.dialogs.toast import Toast
        from ui.dialogs.confirm_dialog import ConfirmDialog

        batch = self._svc.get_last_batch()
        if not batch:
            Toast.warning(self.window(), "没有可撤销的导入批次")
            return
        ok = ConfirmDialog.ask(
            self, "确认撤销",
            f"确定撤销最近一批导入（批次 {batch['batch_no']}）？\n"
            f"将回滚新增 {batch['insert_count']} 条、还原更新 "
            f"{batch['update_count']} 条。"
        )
        if not ok:
            return
        result = self._svc.undo_last_batch()
        self._committed = True  # 数据已变更，调用方需刷新列表
        Toast.success(
            self.window(),
            f"已撤销批次{result['batch_no']}：回滚新增"
            f"{result['undo_insert']}条，还原更新{result['undo_update']}条"
        )
        self._refresh_undo_state()

    def _refresh_undo_state(self):
        """根据是否存在可撤销批次刷新撤销按钮状态（内部方法）"""
        self.undo_btn.setEnabled(self._svc.can_undo())

    def committed(self) -> bool:
        """
        本次会话是否发生过写库（供调用方决定是否刷新列表）

        Returns:
            bool: True 表示已写入或撤销过数据
        """
        return self._committed
