"""
============================================================
学生管理视图 (Student Management View)
============================================================
职责：
  - 学生信息列表展示（QTableWidget）
  - 搜索/筛选功能
  - 新增/编辑/删除操作
  - 批量导入/导出
  - 所有操作记录系统日志
============================================================
"""

import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QPushButton, QLineEdit, QLabel, QFileDialog
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from services.student_service import StudentService
from services.log_service import LogService
from ui.dialogs.student_dialog import StudentDialog
from ui.dialogs.toast import Toast
from ui.dialogs.confirm_dialog import ConfirmDialog
from ui.dialogs.import_dialog import ImportDialog
from utils.export_utils import (
    export_to_excel, export_to_csv,
    import_from_excel, import_from_csv
)
from utils.path_utils import get_export_dir


class StudentView(QWidget):
    """
    学生管理标签页视图
    包含搜索区、表格区和操作按钮区
    """

    # 表格列定义
    COLUMNS = [
        ("student_id", "学号"),
        ("name", "姓名"),
        ("gender", "性别"),
        ("class_name", "班级"),
        ("birth_date", "出生日期"),
        ("phone", "联系电话"),
        ("email", "邮箱"),
    ]

    def __init__(self, student_service: StudentService,
                 log_service: LogService, parent=None):
        """
        初始化学生管理视图

        Args:
            student_service: 学生服务实例
            log_service: 日志服务实例
            parent: 父窗口
        """
        super().__init__(parent)
        self.student_svc = student_service  # 学生业务服务实例
        self.log_svc = log_service          # 日志服务实例
        self._setup_ui()                    # 构建界面布局
        self.refresh_data()                 # 初始加载数据

    def _setup_ui(self):
        """构建视图 UI 布局"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # ============ 搜索栏 ============
        search_layout = QHBoxLayout()
        search_layout.setSpacing(8)

        search_label = QLabel("搜索：")
        search_layout.addWidget(search_label)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入学号、姓名或班级进行搜索...")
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
        # 表格设置
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSortingEnabled(True)
        # 列宽自适应
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)

        main_layout.addWidget(self.table, 1)  # stretch=1 让表格占据剩余空间

        # ============ 底部操作按钮 ============
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        # 统计标签
        self.count_label = QLabel("共 0 条记录")
        btn_layout.addWidget(self.count_label)
        btn_layout.addStretch()

        # 导入按钮
        import_btn = QPushButton("[导入]")
        import_btn.setMinimumHeight(36)
        import_btn.setCursor(Qt.PointingHandCursor)
        import_btn.clicked.connect(self._on_import)
        btn_layout.addWidget(import_btn)

        # 导出 Excel 按钮
        export_excel_btn = QPushButton("[导出Excel]")
        export_excel_btn.setMinimumHeight(36)
        export_excel_btn.setCursor(Qt.PointingHandCursor)
        export_excel_btn.clicked.connect(self._on_export_excel)
        btn_layout.addWidget(export_excel_btn)

        # 导出 CSV 按钮
        export_csv_btn = QPushButton("[导出CSV]")
        export_csv_btn.setMinimumHeight(36)
        export_csv_btn.setCursor(Qt.PointingHandCursor)
        export_csv_btn.clicked.connect(self._on_export_csv)
        btn_layout.addWidget(export_csv_btn)

        # 分隔
        btn_layout.addSpacing(16)

        # 新增按钮
        add_btn = QPushButton("＋ 新增学生")
        add_btn.setObjectName("primaryButton")
        add_btn.setMinimumHeight(36)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._on_add)
        btn_layout.addWidget(add_btn)

        # 编辑按钮
        edit_btn = QPushButton("✎ 编辑")
        edit_btn.setMinimumHeight(36)
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.clicked.connect(self._on_edit)
        btn_layout.addWidget(edit_btn)

        # 删除按钮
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
            data = self.student_svc.search(keyword)
        else:
            data = self.student_svc.get_all()

        self._fill_table(data)

    def _fill_table(self, data: list):
        """
        填充表格数据

        Args:
            data: 学生数据列表
        """
        self.table.setRowCount(len(data))
        for row_idx, record in enumerate(data):
            for col_idx, (key, _) in enumerate(self.COLUMNS):
                value = str(record.get(key, ""))
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, col_idx, item)

        # 更新底部统计信息：显示当前表格中的记录数量
        self.count_label.setText(f"共 {len(data)} 条记录")

    def _on_search(self, text: str):
        """搜索框文本变化时刷新"""
        self.refresh_data()

    def _get_selected_student_id(self) -> str:
        """
        获取当前选中行的学号

        Returns:
            str: 学号，未选中返回空字符串
        """
        row = self.table.currentRow()
        if row < 0:
            return ""
        item = self.table.item(row, 0)
        return item.text() if item else ""

    def _on_add(self):
        """新增学生"""
        dialog = StudentDialog(
            self, title="新增学生",
            auto_id_func=self.student_svc.generate_student_id
        )
        if dialog.exec() == StudentDialog.Accepted:
            data = dialog.get_data()
            try:
                self.student_svc.create(data)
                # 记录系统日志
                self.log_svc.log(
                    "学生管理", "增加",
                    f"新增学生: {data['student_id']} - {data['name']}"
                )
                Toast.success(self.window(), "学生添加成功")
                self.refresh_data()
            except ValueError as e:
                Toast.error(self.window(), str(e))
            except Exception as e:
                Toast.error(self.window(), f"操作失败: {e}")

    def _on_edit(self):
        """编辑学生"""
        student_id = self._get_selected_student_id()
        if not student_id:
            Toast.warning(self.window(), "请先选择要编辑的学生")
            return

        # 获取当前数据
        current = self.student_svc.get_by_id(student_id)
        if not current:
            Toast.error(self.window(), "学生信息不存在")
            return

        dialog = StudentDialog(self, title="编辑学生", data=current)
        if dialog.exec() == StudentDialog.Accepted:
            data = dialog.get_data()
            try:
                self.student_svc.update(student_id, data)
                self.log_svc.log(
                    "学生管理", "修改",
                    f"修改学生: {student_id} - {data['name']}"
                )
                Toast.success(self.window(), "学生信息更新成功")
                self.refresh_data()
            except Exception as e:
                Toast.error(self.window(), f"更新失败: {e}")

    def _on_delete(self):
        """删除学生"""
        student_id = self._get_selected_student_id()
        if not student_id:
            Toast.warning(self.window(), "请先选择要删除的学生")
            return

        # 确认对话框
        confirmed = ConfirmDialog.ask(
            self, "确认删除",
            f"确定要删除学号为 {student_id} 的学生吗？\n"
            f"该操作将同时删除关联的选课和成绩记录！",
            danger=True
        )
        if confirmed:
            try:
                self.student_svc.delete(student_id)
                self.log_svc.log(
                    "学生管理", "删除",
                    f"删除学生: {student_id}"
                )
                Toast.success(self.window(), "学生删除成功")
                self.refresh_data()
            except Exception as e:
                Toast.error(self.window(), f"删除失败: {e}")

    def _on_import(self):
        """批量导入"""
        dialog = ImportDialog(self, import_type="student")

        def do_import():
            filepath = dialog.get_file_path()
            if not filepath:
                return
            # 根据文件扩展名自动选择导入方式（Excel 或 CSV）
            headers = ["student_id", "name", "gender",
                       "class_name", "birth_date", "phone", "email"]
            if filepath.endswith(".xlsx"):
                # 使用 openpyxl 解析 Excel 文件
                records = import_from_excel(filepath, headers)
            elif filepath.endswith(".csv"):
                # 使用 csv 模块解析 CSV 文件（支持多种编码）
                records = import_from_csv(filepath, headers)
            else:
                dialog.append_log("不支持的文件格式")
                return

            if not records:
                dialog.append_log("文件中没有可导入的数据")
                return

            # 执行批量导入
            success, fail, errors = self.student_svc.batch_create(records)
            dialog.set_import_result(success, fail, errors)
            # 记录日志
            self.log_svc.log(
                "学生管理", "导入",
                f"批量导入学生: 成功{success}条, 失败{fail}条"
            )
            self.refresh_data()

        dialog.import_btn.clicked.connect(do_import)
        dialog.exec()

    def _on_export_excel(self):
        """导出为 Excel"""
        data = self.student_svc.get_all()
        if not data:
            Toast.warning(self.window(), "没有可导出的数据")
            return

        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出 Excel", "学生信息.xlsx",
            "Excel 文件 (*.xlsx)"
        )
        if filepath:
            headers = [c[0] for c in self.COLUMNS]
            names = [c[1] for c in self.COLUMNS]
            if export_to_excel(data, headers, names, filepath, "学生信息"):
                self.log_svc.log("学生管理", "导出", f"导出Excel: {filepath}")
                Toast.success(self.window(), "Excel 导出成功")
            else:
                Toast.error(self.window(), "导出失败")

    def _on_export_csv(self):
        """导出为 CSV"""
        data = self.student_svc.get_all()
        if not data:
            Toast.warning(self.window(), "没有可导出的数据")
            return

        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出 CSV", "学生信息.csv",
            "CSV 文件 (*.csv)"
        )
        if filepath:
            headers = [c[0] for c in self.COLUMNS]
            names = [c[1] for c in self.COLUMNS]
            if export_to_csv(data, headers, names, filepath):
                self.log_svc.log("学生管理", "导出", f"导出CSV: {filepath}")
                Toast.success(self.window(), "CSV 导出成功")
            else:
                Toast.error(self.window(), "导出失败")
