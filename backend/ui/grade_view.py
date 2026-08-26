"""
============================================================
成绩管理视图 (Grade Management View)
============================================================
职责：
  - 成绩列表展示（联表显示学生姓名和课程名）
  - 搜索/筛选
  - 成绩录入/修改（自动记录修改日志）
  - 成绩作废/恢复
  - 查看修改日志
  - 批量导入/导出
============================================================
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QPushButton, QLineEdit, QLabel, QFileDialog,
    QDialog
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

from services.student_service import StudentService
from services.course_service import CourseService
from services.grade_service import GradeService
from services.log_service import LogService
from services.grade_import_service import GradeImportService
from ui.dialogs.grade_dialog import GradeDialog
from ui.dialogs.toast import Toast
from ui.dialogs.confirm_dialog import ConfirmDialog
from ui.dialogs.grade_import_preview_dialog import GradeImportPreviewDialog
from utils.export_utils import export_to_excel


class GradeView(QWidget):
    """
    成绩管理标签页视图
    包含搜索区、表格区和操作按钮区
    支持成绩作废/恢复和修改日志查看
    """

    # 表格列定义（包含联表字段）
    COLUMNS = [
        ("id", "ID"),
        ("student_id", "学号"),
        ("student_name", "学生姓名"),
        ("course_id", "课程号"),
        ("course_name", "课程名称"),
        ("score", "成绩"),
        ("exam_type", "考试类型"),
        ("is_valid", "状态"),
    ]

    def __init__(self, student_service: StudentService,
                 course_service: CourseService,
                 grade_service: GradeService,
                 log_service: LogService, parent=None):
        """
        初始化成绩管理视图

        Args:
            student_service: 学生服务
            course_service: 课程服务
            grade_service: 成绩服务
            log_service: 日志服务
            parent: 父窗口
        """
        super().__init__(parent)
        self.student_svc = student_service
        self.course_svc = course_service
        self.grade_svc = grade_service
        self.log_svc = log_service
        self.import_svc = GradeImportService(grade_service.db)
        self._setup_ui()
        self.refresh_data()

    def _setup_ui(self):
        """构建视图 UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # ============ 搜索栏 ============
        search_layout = QHBoxLayout()
        search_layout.setSpacing(8)

        search_label = QLabel("搜索：")
        search_layout.addWidget(search_label)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "输入学号、姓名、课程号或课程名搜索..."
        )
        self.search_input.setMinimumHeight(36)
        self.search_input.textChanged.connect(self._on_search)
        search_layout.addWidget(self.search_input, 1)

        refresh_btn = QPushButton("刷 新")
        refresh_btn.setMinimumHeight(36)
        refresh_btn.setCursor(Qt.PointingHandCursor)
        refresh_btn.clicked.connect(self._on_refresh)
        search_layout.addWidget(refresh_btn)

        main_layout.addLayout(search_layout)

        # ============ 数据表格 ============
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels([c[1] for c in self.COLUMNS])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSortingEnabled(True)
        # 隐藏 ID 列
        self.table.setColumnHidden(0, True)
        # 列宽
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)

        main_layout.addWidget(self.table, 1)

        # ============ 底部操作按钮 ============
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        # 统计
        self.count_label = QLabel("共 0 条记录")
        btn_layout.addWidget(self.count_label)

        # 统计信息
        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet("font-size: 11px; opacity: 0.8;")
        btn_layout.addWidget(self.stats_label)
        btn_layout.addStretch()

        # 导入
        import_btn = QPushButton("[导入成绩]")
        import_btn.setMinimumHeight(36)
        import_btn.setCursor(Qt.PointingHandCursor)
        import_btn.clicked.connect(self._on_import)
        btn_layout.addWidget(import_btn)

        # 导出 Excel
        export_btn = QPushButton("[导出Excel]")
        export_btn.setMinimumHeight(36)
        export_btn.setCursor(Qt.PointingHandCursor)
        export_btn.clicked.connect(self._on_export_excel)
        btn_layout.addWidget(export_btn)

        btn_layout.addSpacing(8)

        # 录入成绩
        add_btn = QPushButton("＋ 录入成绩")
        add_btn.setObjectName("primaryButton")
        add_btn.setMinimumHeight(36)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._on_add)
        btn_layout.addWidget(add_btn)

        # 修改成绩
        edit_btn = QPushButton("✎ 修改")
        edit_btn.setMinimumHeight(36)
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.clicked.connect(self._on_edit)
        btn_layout.addWidget(edit_btn)

        # 作废/恢复按钮
        invalidate_btn = QPushButton("⊘ 作废")
        invalidate_btn.setMinimumHeight(36)
        invalidate_btn.setCursor(Qt.PointingHandCursor)
        invalidate_btn.clicked.connect(self._on_invalidate)
        btn_layout.addWidget(invalidate_btn)

        restore_btn = QPushButton("↻ 恢复")
        restore_btn.setObjectName("successButton")
        restore_btn.setMinimumHeight(36)
        restore_btn.setCursor(Qt.PointingHandCursor)
        restore_btn.clicked.connect(self._on_restore)
        btn_layout.addWidget(restore_btn)

        # 查看修改日志
        log_btn = QPushButton("[修改日志]")
        log_btn.setMinimumHeight(36)
        log_btn.setCursor(Qt.PointingHandCursor)
        log_btn.clicked.connect(self._on_view_log)
        btn_layout.addWidget(log_btn)

        # 删除
        delete_btn = QPushButton("✕ 删除")
        delete_btn.setObjectName("dangerButton")
        delete_btn.setMinimumHeight(36)
        delete_btn.setCursor(Qt.PointingHandCursor)
        delete_btn.clicked.connect(self._on_delete)
        btn_layout.addWidget(delete_btn)

        main_layout.addLayout(btn_layout)

    def _on_refresh(self):
        """刷新按钮点击：刷新数据并弹出 Toast 提示"""
        self.refresh_data()
        Toast.success(self.window(), "数据已刷新")

    def refresh_data(self):
        """刷新表格数据和统计信息，支持搜索关键词过滤"""
        keyword = self.search_input.text().strip()
        if keyword:
            # 按关键词进行模糊搜索（学号/姓名/课程号/课程名）
            data = self.grade_svc.search(keyword)
        else:
            # 无搜索条件时显示全部成绩
            data = self.grade_svc.get_all()
        self._fill_table(data)
        # 同步更新底部统计信息（平均分/最高分/最低分/及格率）
        self._update_statistics()

    def _fill_table(self, data: list):
        """填充表格数据"""
        self.table.setRowCount(len(data))
        for row_idx, record in enumerate(data):
            for col_idx, (key, _) in enumerate(self.COLUMNS):
                value = record.get(key, "")
                # 状态列特殊处理
                if key == "is_valid":
                    value = "有效" if value == 1 else "已作废"
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter)
                # 作废的成绩用灰色显示
                if record.get("is_valid", 1) == 0:
                    item.setForeground(QColor("#94a3b8"))
                # 分数颜色标记
                if key == "score" and record.get("is_valid", 1) == 1:
                    score = float(record.get("score", 0))
                    if score < 60:
                        item.setForeground(QColor("#ef4444"))  # 不及格红色
                    elif score >= 90:
                        item.setForeground(QColor("#22c55e"))  # 优秀绿色
                self.table.setItem(row_idx, col_idx, item)

        self.count_label.setText(f"共 {len(data)} 条记录")

    def _update_statistics(self):
        """更新成绩统计信息"""
        stats = self.grade_svc.get_statistics()
        if stats and stats.get("total_count", 0) > 0:
            self.stats_label.setText(
                f"  |  平均分: {stats.get('avg_score', 0)} "
                f"  最高: {stats.get('max_score', 0)} "
                f"  最低: {stats.get('min_score', 0)} "
                f"  及格率: {stats.get('pass_rate', 0)}%"
            )
        else:
            self.stats_label.setText("")

    def _on_search(self, text: str):
        """搜索变化"""
        self.refresh_data()

    def _get_selected_grade_id(self) -> int:
        """获取选中行的成绩 ID"""
        row = self.table.currentRow()
        if row < 0:
            return 0
        item = self.table.item(row, 0)
        try:
            return int(item.text()) if item else 0
        except ValueError:
            return 0

    def _on_add(self):
        """录入成绩"""
        # 获取学生和课程列表供选择
        students = self.student_svc.get_all()
        courses = self.course_svc.get_all()
        if not students:
            Toast.warning(self.window(), "请先添加学生信息")
            return
        if not courses:
            Toast.warning(self.window(), "请先添加课程信息")
            return

        dialog = GradeDialog(
            self, title="录入成绩",
            students=students, courses=courses
        )
        if dialog.exec() == GradeDialog.Accepted:
            data = dialog.get_data()
            try:
                self.grade_svc.create(data)
                self.log_svc.log(
                    "成绩管理", "增加",
                    f"录入成绩: {data['student_id']}/{data['course_id']}"
                    f"/{data['exam_type']} = {data['score']}分"
                )
                Toast.success(self.window(), "成绩录入成功")
                self.refresh_data()
            except ValueError as e:
                Toast.error(self.window(), str(e))
            except Exception as e:
                Toast.error(self.window(), f"录入失败: {e}")

    def _on_edit(self):
        """修改成绩"""
        grade_id = self._get_selected_grade_id()
        if not grade_id:
            Toast.warning(self.window(), "请先选择要修改的成绩")
            return

        students = self.student_svc.get_all()
        courses = self.course_svc.get_all()

        # 直接按 ID 查询当前成绩记录（避免全量查询再遍历）
        current = self.grade_svc.get_by_id(grade_id)

        if not current:
            Toast.error(self.window(), "成绩记录不存在")
            return

        dialog = GradeDialog(
            self, title="修改成绩", data=current,
            students=students, courses=courses
        )
        if dialog.exec() == GradeDialog.Accepted:
            data = dialog.get_data()
            try:
                self.grade_svc.update(grade_id, data["score"])
                self.log_svc.log(
                    "成绩管理", "修改",
                    f"修改成绩 ID={grade_id}: "
                    f"{current.get('score')} -> {data['score']}分"
                )
                Toast.success(self.window(), "成绩修改成功")
                self.refresh_data()
            except ValueError as e:
                Toast.error(self.window(), str(e))
            except Exception as e:
                Toast.error(self.window(), f"修改失败: {e}")

    def _on_invalidate(self):
        """作废成绩"""
        grade_id = self._get_selected_grade_id()
        if not grade_id:
            Toast.warning(self.window(), "请先选择要作废的成绩")
            return

        confirmed = ConfirmDialog.ask(
            self, "确认作废", "确定要将该成绩标记为作废吗？"
        )
        if confirmed:
            try:
                self.grade_svc.invalidate(grade_id)
                self.log_svc.log("成绩管理", "作废", f"作废成绩 ID={grade_id}")
                Toast.success(self.window(), "成绩已作废")
                self.refresh_data()
            except Exception as e:
                Toast.error(self.window(), f"操作失败: {e}")

    def _on_restore(self):
        """恢复成绩"""
        grade_id = self._get_selected_grade_id()
        if not grade_id:
            Toast.warning(self.window(), "请先选择要恢复的成绩")
            return
        try:
            self.grade_svc.restore(grade_id)
            self.log_svc.log("成绩管理", "恢复", f"恢复成绩 ID={grade_id}")
            Toast.success(self.window(), "成绩已恢复")
            self.refresh_data()
        except Exception as e:
            Toast.error(self.window(), f"恢复失败: {e}")

    def _on_view_log(self):
        """查看成绩修改日志"""
        grade_id = self._get_selected_grade_id()
        logs = self.grade_svc.get_grade_logs(grade_id if grade_id else None)

        # 创建日志查看对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("成绩修改日志")
        dialog.setMinimumSize(600, 400)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 20, 24, 20)

        title = QLabel("成绩修改日志记录")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        layout.addWidget(title)

        # 日志表格
        log_table = QTableWidget()
        log_cols = ["学号", "课程号", "考试类型", "原分数",
                    "新分数", "操作", "详情", "时间"]
        log_table.setColumnCount(len(log_cols))
        log_table.setHorizontalHeaderLabels(log_cols)
        log_table.setRowCount(len(logs))
        log_table.setSelectionBehavior(QTableWidget.SelectRows)
        log_table.setEditTriggers(QTableWidget.NoEditTriggers)
        log_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        for row_idx, log in enumerate(logs):
            items = [
                str(log.get("student_id", "")),
                str(log.get("course_id", "")),
                str(log.get("exam_type", "")),
                str(log.get("old_score", "")),
                str(log.get("new_score", "")),
                str(log.get("operation", "")),
                str(log.get("detail", "")),
                str(log.get("created_at", "")),
            ]
            for col_idx, val in enumerate(items):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                log_table.setItem(row_idx, col_idx, item)

        layout.addWidget(log_table, 1)

        close_btn = QPushButton("关 闭")
        close_btn.setMinimumHeight(36)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(dialog.close)
        btn_lay = QHBoxLayout()
        btn_lay.addStretch()
        btn_lay.addWidget(close_btn)
        layout.addLayout(btn_lay)

        dialog.exec()

    def _on_delete(self):
        """删除成绩"""
        grade_id = self._get_selected_grade_id()
        if not grade_id:
            Toast.warning(self.window(), "请先选择要删除的成绩")
            return

        confirmed = ConfirmDialog.ask(
            self, "确认删除",
            "确定要永久删除该成绩记录吗？\n此操作不可撤销！",
            danger=True
        )
        if confirmed:
            try:
                self.grade_svc.delete(grade_id)
                self.log_svc.log("成绩管理", "删除", f"删除成绩 ID={grade_id}")
                Toast.success(self.window(), "成绩已删除")
                self.refresh_data()
            except Exception as e:
                Toast.error(self.window(), f"删除失败: {e}")

    def _on_import(self):
        """批量导入成绩（带预览和撤销）"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择成绩导入文件", "",
            "CSV 文件 (*.csv);;Excel 文件 (*.xlsx);;所有文件 (*)"
        )
        if not filepath:
            return

        if not filepath.endswith(".csv"):
            Toast.warning(self.window(), "请选择 CSV 格式文件")
            return

        try:
            preview_data = self.import_svc.preview(filepath)
        except Exception as e:
            Toast.error(self.window(), f"文件解析失败: {e}")
            return

        if preview_data["summary"]["total"] == 0:
            Toast.warning(self.window(), "文件中没有可导入的数据")
            return

        has_undoable = self.import_svc.has_undoable_batch()
        last_batch = self.import_svc.get_last_batch_info() if has_undoable else None

        dialog = GradeImportPreviewDialog(
            self, preview_data,
            has_undoable=has_undoable,
            last_batch_info=last_batch
        )
        dialog.exec()

        if dialog.is_undo_requested():
            self._do_undo()
            return

        if not dialog.is_confirmed():
            return

        try:
            result = self.import_svc.confirm_import(preview_data)
            self.log_svc.log(
                "成绩管理", "导入",
                f"批次{result['batch_no']}: "
                f"新增{result['new_count']}条, "
                f"更新{result['update_count']}条"
            )
            Toast.success(
                self.window(),
                f"导入成功 (批次{result['batch_no']})\n"
                f"新增 {result['new_count']} 条, 更新 {result['update_count']} 条\n"
                f"可在下次导入前撤销"
            )
            self.refresh_data()
        except Exception as e:
            Toast.error(self.window(), f"导入失败: {e}")

    def _do_undo(self):
        """执行撤销最近一批导入"""
        confirmed = ConfirmDialog.ask(
            self, "确认撤销",
            "确定要撤销最近一批导入吗？\n"
            "新增的记录将被删除，更新的成绩将恢复原值。",
            danger=True
        )
        if not confirmed:
            return

        try:
            result = self.import_svc.undo_last_batch()
            self.log_svc.log(
                "成绩管理", "撤销",
                f"撤销批次{result['batch_no']}: "
                f"删除新增{result['deleted_count']}条, "
                f"恢复更新{result['restored_count']}条"
            )
            Toast.success(
                self.window(),
                f"撤销成功 (批次{result['batch_no']})\n"
                f"删除新增 {result['deleted_count']} 条, "
                f"恢复更新 {result['restored_count']} 条"
            )
            self.refresh_data()
        except ValueError as e:
            Toast.warning(self.window(), str(e))
        except Exception as e:
            Toast.error(self.window(), f"撤销失败: {e}")

    def _on_export_excel(self):
        """导出成绩为 Excel"""
        data = self.grade_svc.get_all()
        if not data:
            Toast.warning(self.window(), "没有可导出的数据")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出 Excel", "成绩信息.xlsx", "Excel 文件 (*.xlsx)"
        )
        if filepath:
            headers = ["student_id", "student_name", "course_id",
                       "course_name", "score", "exam_type", "is_valid"]
            names = ["学号", "姓名", "课程号", "课程名", "成绩",
                     "考试类型", "状态"]
            # 处理状态显示
            for d in data:
                d["is_valid"] = "有效" if d.get("is_valid") == 1 else "已作废"
            if export_to_excel(data, headers, names, filepath, "成绩信息"):
                self.log_svc.log("成绩管理", "导出", f"导出Excel: {filepath}")
                Toast.success(self.window(), "Excel 导出成功")
            else:
                Toast.error(self.window(), "导出失败")
