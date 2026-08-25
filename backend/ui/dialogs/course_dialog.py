"""
============================================================
课程信息表单对话框 (Course Form Dialog)
============================================================
职责：
  - 课程信息的新增/编辑表单
  - 表单校验（课程号唯一、必填项）
  - 学分输入控制
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QDoubleSpinBox,
    QWidget
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class CourseDialog(QDialog):
    """
    课程信息表单对话框
    用于新增或编辑课程信息
    """

    def __init__(self, parent: QWidget, title: str = "新增课程",
                 data: dict = None):
        """
        初始化课程表单对话框

        Args:
            parent: 父窗口
            title: 对话框标题
            data: 编辑模式下的初始数据
        """
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(480)
        self._data = data or {}
        self._is_edit = data is not None

        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        """构建表单 UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(32, 28, 32, 24)

        # ---- 标题区 ----
        title_text = "编辑课程信息" if self._is_edit else "新增课程信息"
        title_label = QLabel(title_text)
        title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        main_layout.addWidget(title_label)

        # ---- 表单区域 ----
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignRight)
        form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        # 课程号
        self.course_id_input = QLineEdit()
        self.course_id_input.setPlaceholderText("如: CS101")
        self.course_id_input.setMinimumHeight(36)
        form_layout.addRow("课程号：", self.course_id_input)
        # 编辑模式下课程号不可修改
        if self._is_edit:
            self.course_id_input.setReadOnly(True)

        # 课程名称
        self.course_name_input = QLineEdit()
        self.course_name_input.setPlaceholderText("请输入课程名称")
        self.course_name_input.setMinimumHeight(36)
        form_layout.addRow("课程名称：", self.course_name_input)

        # 学分
        self.credits_input = QDoubleSpinBox()
        self.credits_input.setRange(0.5, 10.0)
        self.credits_input.setSingleStep(0.5)
        self.credits_input.setValue(3.0)
        self.credits_input.setMinimumHeight(36)
        form_layout.addRow("学  分：", self.credits_input)

        # 授课教师
        self.teacher_input = QLineEdit()
        self.teacher_input.setPlaceholderText("请输入授课教师姓名")
        self.teacher_input.setMinimumHeight(36)
        form_layout.addRow("授课教师：", self.teacher_input)

        # 学期
        self.semester_input = QLineEdit()
        self.semester_input.setPlaceholderText("如: 2024-2025第一学期")
        self.semester_input.setMinimumHeight(36)
        form_layout.addRow("学  期：", self.semester_input)

        main_layout.addLayout(form_layout)

        # ---- 按钮区 ----
        main_layout.addSpacing(12)
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("取 消")
        cancel_btn.setMinimumWidth(100)
        cancel_btn.setMinimumHeight(38)
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("保 存")
        save_btn.setObjectName("primaryButton")
        save_btn.setMinimumWidth(100)
        save_btn.setMinimumHeight(38)
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(save_btn)

        main_layout.addLayout(btn_layout)

    def _load_data(self):
        """加载初始数据到表单"""
        if not self._data:
            return
        self.course_id_input.setText(str(self._data.get("course_id", "")))
        self.course_name_input.setText(str(self._data.get("course_name", "")))
        self.credits_input.setValue(float(self._data.get("credits", 3.0)))
        self.teacher_input.setText(str(self._data.get("teacher", "")))
        self.semester_input.setText(str(self._data.get("semester", "")))

    def _on_save(self):
        """保存按钮：校验必填项"""
        if not self.course_id_input.text().strip():
            self.course_id_input.setFocus()
            return
        if not self.course_name_input.text().strip():
            self.course_name_input.setFocus()
            return
        self.accept()

    def get_data(self) -> dict:
        """
        获取表单数据

        Returns:
            dict: 课程信息字典
        """
        return {
            "course_id": self.course_id_input.text().strip(),
            "course_name": self.course_name_input.text().strip(),
            "credits": self.credits_input.value(),
            "teacher": self.teacher_input.text().strip(),
            "semester": self.semester_input.text().strip(),
        }
