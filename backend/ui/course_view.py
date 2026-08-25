"""
============================================================
课程管理视图 (Course Management View)
============================================================
职责：
  - 课程信息列表展示
  - 搜索/筛选
  - 新增/编辑/删除课程
  - 查看选课学生
  - 批量导入/导出
============================================================
"""

import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QPushButton, QLineEdit, QLabel, QFileDialog
)
from PySide6.QtCore import Qt

from services.course_service import CourseService
from services.log_service import LogService
from ui.dialogs.course_dialog import CourseDialog
from ui.dialogs.toast import Toast
from ui.dialogs.confirm_dialog import ConfirmDialog
from ui.dialogs.import_dialog import ImportDialog
from utils.export_utils import (
    export_to_excel, export_to_csv,
    import_from_excel, import_from_csv
)


class CourseView(QWidget):
    """
    课程管理标签页视图
    包含搜索区、表格区和操作按钮区
    """

    # 表格列定义
    COLUMNS = [
        ("course_id", "课程号"),
        ("course_name", "课程名称"),
        ("credits", "学分"),
        ("teacher", "授课教师"),
        ("semester", "学期"),
    ]

    def __init__(self, course_service: CourseService,
                 log_service: LogService, parent=None):
        """
        初始化课程管理视图

        Args:
            course_service: 课程服务实例
            log_service: 日志服务实例
            parent: 父窗口
        """
        super().__init__(parent)
        self.course_svc = course_service  # 课程业务服务实例
        self.log_svc = log_service        # 日志服务实例
        self._setup_ui()                  # 构建界面布局
        self.refresh_data()               # 初始加载课程列表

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
            "输入课程号、课程名或教师进行搜索..."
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
        # 列宽自适应
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)

        main_layout.addWidget(self.table, 1)  # stretch=1 使表格填充剩余空间

        # ============ 底部操作按钮 ============
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        # 统计
        self.count_label = QLabel("共 0 条记录")
        btn_layout.addWidget(self.count_label)
        btn_layout.addStretch()

        # 导入按钮
        import_btn = QPushButton("[导入]")
        import_btn.setMinimumHeight(36)
        import_btn.setCursor(Qt.PointingHandCursor)
        import_btn.clicked.connect(self._on_import)
        btn_layout.addWidget(import_btn)

        # 导出 Excel
        export_excel_btn = QPushButton("[导出Excel]")
        export_excel_btn.setMinimumHeight(36)
        export_excel_btn.setCursor(Qt.PointingHandCursor)
        export_excel_btn.clicked.connect(self._on_export_excel)
        btn_layout.addWidget(export_excel_btn)

        # 导出 CSV
        export_csv_btn = QPushButton("[导出CSV]")
        export_csv_btn.setMinimumHeight(36)
        export_csv_btn.setCursor(Qt.PointingHandCursor)
        export_csv_btn.clicked.connect(self._on_export_csv)
        btn_layout.addWidget(export_csv_btn)

        btn_layout.addSpacing(16)

        # 新增
        add_btn = QPushButton("＋ 新增课程")
        add_btn.setObjectName("primaryButton")
        add_btn.setMinimumHeight(36)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._on_add)
        btn_layout.addWidget(add_btn)

        # 编辑
        edit_btn = QPushButton("✎ 编辑")
        edit_btn.setMinimumHeight(36)
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.clicked.connect(self._on_edit)
        btn_layout.addWidget(edit_btn)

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
        """刷新表格数据"""
        keyword = self.search_input.text().strip()
        if keyword:
            data = self.course_svc.search(keyword)
        else:
            data = self.course_svc.get_all()
        self._fill_table(data)

    def _fill_table(self, data: list):
        """填充表格"""
        self.table.setRowCount(len(data))
        for row_idx, record in enumerate(data):
            for col_idx, (key, _) in enumerate(self.COLUMNS):
                value = str(record.get(key, ""))
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, col_idx, item)
        # 更新底部统计标签：显示当前结果集的20条数
        self.count_label.setText(f"共 {len(data)} 条记录")

    def _on_search(self, text: str):
        """搜索变化时刷新"""
        self.refresh_data()

    def _get_selected_course_id(self) -> str:
        """获取选中行的课程号"""
        row = self.table.currentRow()
        if row < 0:
            return ""
        item = self.table.item(row, 0)
        return item.text() if item else ""

    def _on_add(self):
        """新增课程"""
        dialog = CourseDialog(self, title="新增课程")
        if dialog.exec() == CourseDialog.Accepted:
            data = dialog.get_data()
            try:
                self.course_svc.create(data)
                self.log_svc.log(
                    "课程管理", "增加",
                    f"新增课程: {data['course_id']} - {data['course_name']}"
                )
                Toast.success(self.window(), "课程添加成功")
                self.refresh_data()
            except ValueError as e:
                Toast.error(self.window(), str(e))
            except Exception as e:
                Toast.error(self.window(), f"操作失败: {e}")

    def _on_edit(self):
        """编辑课程"""
        course_id = self._get_selected_course_id()
        if not course_id:
            Toast.warning(self.window(), "请先选择要编辑的课程")
            return

        current = self.course_svc.get_by_id(course_id)
        if not current:
            Toast.error(self.window(), "课程信息不存在")
            return

        dialog = CourseDialog(self, title="编辑课程", data=current)
        if dialog.exec() == CourseDialog.Accepted:
            data = dialog.get_data()
            try:
                self.course_svc.update(course_id, data)
                self.log_svc.log(
                    "课程管理", "修改",
                    f"修改课程: {course_id} - {data['course_name']}"
                )
                Toast.success(self.window(), "课程信息更新成功")
                self.refresh_data()
            except Exception as e:
                Toast.error(self.window(), f"更新失败: {e}")

    def _on_delete(self):
        """删除课程"""
        course_id = self._get_selected_course_id()
        if not course_id:
            Toast.warning(self.window(), "请先选择要删除的课程")
            return

        confirmed = ConfirmDialog.ask(
            self, "确认删除",
            f"确定要删除课程 {course_id} 吗？\n"
            f"关联的选课和成绩记录也将被删除！",
            danger=True
        )
        if confirmed:
            try:
                self.course_svc.delete(course_id)
                self.log_svc.log("课程管理", "删除", f"删除课程: {course_id}")
                Toast.success(self.window(), "课程删除成功")
                self.refresh_data()
            except Exception as e:
                Toast.error(self.window(), f"删除失败: {e}")

    def _on_import(self):
        """批量导入课程"""
        dialog = ImportDialog(self, import_type="course")

        def do_import():
            filepath = dialog.get_file_path()
            if not filepath:
                return
            headers = ["course_id", "course_name", "credits",
                       "teacher", "semester"]
            if filepath.endswith(".xlsx"):
                records = import_from_excel(filepath, headers)
            elif filepath.endswith(".csv"):
                records = import_from_csv(filepath, headers)
            else:
                dialog.append_log("不支持的文件格式")
                return

            if not records:
                dialog.append_log("文件中没有可导入的数据")
                return

            success, fail, errors = self.course_svc.batch_create(records)
            dialog.set_import_result(success, fail, errors)
            self.log_svc.log(
                "课程管理", "导入",
                f"批量导入课程: 成功{success}条, 失败{fail}条"
            )
            self.refresh_data()

        dialog.import_btn.clicked.connect(do_import)
        dialog.exec()

    def _on_export_excel(self):
        """导出 Excel"""
        data = self.course_svc.get_all()
        if not data:
            Toast.warning(self.window(), "没有可导出的数据")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出 Excel", "课程信息.xlsx", "Excel 文件 (*.xlsx)"
        )
        if filepath:
            headers = [c[0] for c in self.COLUMNS]
            names = [c[1] for c in self.COLUMNS]
            if export_to_excel(data, headers, names, filepath, "课程信息"):
                self.log_svc.log("课程管理", "导出", f"导出Excel: {filepath}")
                Toast.success(self.window(), "Excel 导出成功")
            else:
                Toast.error(self.window(), "导出失败")

    def _on_export_csv(self):
        """导出 CSV"""
        data = self.course_svc.get_all()
        if not data:
            Toast.warning(self.window(), "没有可导出的数据")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出 CSV", "课程信息.csv", "CSV 文件 (*.csv)"
        )
        if filepath:
            headers = [c[0] for c in self.COLUMNS]
            names = [c[1] for c in self.COLUMNS]
            if export_to_csv(data, headers, names, filepath):
                self.log_svc.log("课程管理", "导出", f"导出CSV: {filepath}")
                Toast.success(self.window(), "CSV 导出成功")
            else:
                Toast.error(self.window(), "导出失败")
