"""
============================================================
成绩信息表单对话框 (Grade Form Dialog)
============================================================
职责：
  - 成绩录入/编辑表单
  - 学生和课程选择（下拉框联动）
  - 考试类型选择
  - 分数输入与校验 (0-100)
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QPushButton, QComboBox, QDoubleSpinBox,
    QWidget
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class GradeDialog(QDialog):
    """
    成绩信息表单对话框
    用于新增或编辑成绩记录
    """

    def __init__(self, parent: QWidget, title: str = "录入成绩",
                 data: dict = None,
                 students: list = None,
                 courses: list = None):
        """
        初始化成绩表单对话框

        Args:
            parent: 父窗口
            title: 对话框标题
            data: 编辑模式下的初始数据
            students: 学生列表 [{student_id, name}, ...]
            courses: 课程列表 [{course_id, course_name}, ...]
        """
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(480)
        self._data = data or {}
        self._students = students or []
        self._courses = courses or []
        self._is_edit = data is not None

        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        """构建表单 UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(32, 28, 32, 24)

        # ---- 标题区 ----
        title_text = "修改成绩" if self._is_edit else "录入新成绩"
        title_label = QLabel(title_text)
        title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        main_layout.addWidget(title_label)

        # ---- 表单区域 ----
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignRight)
        form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        # 学生选择
        self.student_combo = QComboBox()
        self.student_combo.setMinimumHeight(36)
        # 填充学生下拉选项
        for stu in self._students:
            display = f"{stu['student_id']} - {stu['name']}"
            self.student_combo.addItem(display, stu['student_id'])
        form_layout.addRow("学  生：", self.student_combo)
        # 编辑模式下不可更改学生
        if self._is_edit:
            self.student_combo.setEnabled(False)

        # 课程选择
        self.course_combo = QComboBox()
        self.course_combo.setMinimumHeight(36)
        # 填充课程下拉选项
        for crs in self._courses:
            display = f"{crs['course_id']} - {crs['course_name']}"
            self.course_combo.addItem(display, crs['course_id'])
        form_layout.addRow("课  程：", self.course_combo)
        if self._is_edit:
            self.course_combo.setEnabled(False)

        # 考试类型
        self.exam_type_combo = QComboBox()
        self.exam_type_combo.addItems(["期末", "期中", "总评"])
        self.exam_type_combo.setMinimumHeight(36)
        form_layout.addRow("考试类型：", self.exam_type_combo)
        if self._is_edit:
            self.exam_type_combo.setEnabled(False)

        # 分数
        self.score_input = QDoubleSpinBox()
        self.score_input.setRange(0, 100)
        self.score_input.setSingleStep(0.5)
        self.score_input.setValue(0)
        self.score_input.setDecimals(1)
        self.score_input.setMinimumHeight(36)
        form_layout.addRow("成  绩：", self.score_input)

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
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(save_btn)

        main_layout.addLayout(btn_layout)

    def _load_data(self):
        """加载编辑模式下的初始数据"""
        if not self._data:
            return
        # 设置学生下拉框
        student_id = str(self._data.get("student_id", ""))
        for i in range(self.student_combo.count()):
            if self.student_combo.itemData(i) == student_id:
                self.student_combo.setCurrentIndex(i)
                break
        # 设置课程下拉框
        course_id = str(self._data.get("course_id", ""))
        for i in range(self.course_combo.count()):
            if self.course_combo.itemData(i) == course_id:
                self.course_combo.setCurrentIndex(i)
                break
        # 设置考试类型
        exam_type = str(self._data.get("exam_type", "期末"))
        idx = self.exam_type_combo.findText(exam_type)
        if idx >= 0:
            self.exam_type_combo.setCurrentIndex(idx)
        # 设置分数
        self.score_input.setValue(float(self._data.get("score", 0)))

    def get_data(self) -> dict:
        """
        获取表单数据

        Returns:
            dict: 成绩信息字典
        """
        return {
            "student_id": self.student_combo.currentData() or "",
            "course_id": self.course_combo.currentData() or "",
            "exam_type": self.exam_type_combo.currentText(),
            "score": self.score_input.value(),
        }
