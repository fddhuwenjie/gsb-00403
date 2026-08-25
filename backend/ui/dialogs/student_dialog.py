"""
============================================================
学生信息表单对话框 (Student Form Dialog)
============================================================
职责：
  - 学生信息的新增/编辑表单
  - 学号自动生成功能
  - 表单校验（学号唯一、必填项、邮箱/手机格式）
  - 统一的表单样式与布局
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QComboBox,
    QDateEdit, QWidget
)
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QFont

# 导入通用校验模块（邮箱/手机号正则校验）
from utils.validators import validate_email, validate_phone


class StudentDialog(QDialog):
    """
    学生信息表单对话框
    用于新增或编辑学生信息
    """

    def __init__(self, parent: QWidget, title: str = "新增学生",
                 data: dict = None, auto_id_func=None):
        """
        初始化学生表单对话框

        Args:
            parent: 父窗口
            title: 对话框标题
            data: 编辑模式下的初始数据 (None表示新增)
            auto_id_func: 自动生成学号的回调函数
        """
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(500)
        self._data = data or {}
        self._auto_id_func = auto_id_func
        self._is_edit = data is not None

        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        """构建表单 UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(32, 28, 32, 24)

        # ---- 标题 ----
        title_text = "编辑学生信息" if self._is_edit else "新增学生信息"
        title_label = QLabel(title_text)
        title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        main_layout.addWidget(title_label)

        # ---- 表单区域 ----
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignRight)
        form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        # 学号 (新增时可自动生成)
        id_layout = QHBoxLayout()
        self.student_id_input = QLineEdit()
        self.student_id_input.setPlaceholderText("输入学号或点击自动生成")
        self.student_id_input.setMinimumHeight(36)
        id_layout.addWidget(self.student_id_input)

        if not self._is_edit and self._auto_id_func:
            self.auto_id_btn = QPushButton("自动生成")
            self.auto_id_btn.setMinimumHeight(36)
            self.auto_id_btn.setMinimumWidth(80)
            self.auto_id_btn.clicked.connect(self._on_auto_id)
            id_layout.addWidget(self.auto_id_btn)

        form_layout.addRow("学  号：", id_layout)

        # 编辑模式下学号不可修改
        if self._is_edit:
            self.student_id_input.setReadOnly(True)

        # 姓名
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("请输入学生姓名")
        self.name_input.setMinimumHeight(36)
        form_layout.addRow("姓  名：", self.name_input)

        # 性别
        self.gender_combo = QComboBox()
        self.gender_combo.addItems(["男", "女"])
        self.gender_combo.setMinimumHeight(36)
        form_layout.addRow("性  别：", self.gender_combo)

        # 班级
        self.class_input = QLineEdit()
        self.class_input.setPlaceholderText("请输入班级名称")
        self.class_input.setMinimumHeight(36)
        form_layout.addRow("班  级：", self.class_input)

        # 出生日期
        self.birth_date = QDateEdit()
        self.birth_date.setCalendarPopup(True)
        self.birth_date.setDate(QDate(2005, 1, 1))
        self.birth_date.setDisplayFormat("yyyy-MM-dd")
        self.birth_date.setMinimumHeight(36)
        form_layout.addRow("出生日期：", self.birth_date)

        # 联系电话
        phone_container = QVBoxLayout()
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("请输入联系电话（如: 13800138000）")
        self.phone_input.setMinimumHeight(36)
        phone_container.addWidget(self.phone_input)
        # 手机号格式校验错误提示标签
        self.phone_error_label = QLabel("")
        self.phone_error_label.setStyleSheet("color: red; font-size: 11px;")
        self.phone_error_label.setVisible(False)
        phone_container.addWidget(self.phone_error_label)
        form_layout.addRow("联系电话：", phone_container)

        # 电子邮箱
        email_container = QVBoxLayout()
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("请输入电子邮箱（如: user@example.com）")
        self.email_input.setMinimumHeight(36)
        email_container.addWidget(self.email_input)
        # 邮箱格式校验错误提示标签
        self.email_error_label = QLabel("")
        self.email_error_label.setStyleSheet("color: red; font-size: 11px;")
        self.email_error_label.setVisible(False)
        email_container.addWidget(self.email_error_label)
        form_layout.addRow("电子邮箱：", email_container)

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
        """从初始数据加载到表单控件"""
        if not self._data:
            return
        self.student_id_input.setText(str(self._data.get("student_id", "")))
        self.name_input.setText(str(self._data.get("name", "")))
        # 性别
        gender = str(self._data.get("gender", "男"))
        idx = self.gender_combo.findText(gender)
        if idx >= 0:
            self.gender_combo.setCurrentIndex(idx)
        self.class_input.setText(str(self._data.get("class_name", "")))
        # 出生日期
        birth = str(self._data.get("birth_date", ""))
        if birth:
            date = QDate.fromString(birth, "yyyy-MM-dd")
            if date.isValid():
                self.birth_date.setDate(date)
        self.phone_input.setText(str(self._data.get("phone", "")))
        self.email_input.setText(str(self._data.get("email", "")))

    def _on_auto_id(self):
        """自动生成学号"""
        if self._auto_id_func:
            new_id = self._auto_id_func()
            self.student_id_input.setText(new_id)

    def _clear_validation_errors(self):
        """清除所有校验错误提示"""
        self.phone_error_label.setVisible(False)
        self.phone_error_label.setText("")
        self.phone_input.setStyleSheet("")
        self.email_error_label.setVisible(False)
        self.email_error_label.setText("")
        self.email_input.setStyleSheet("")

    def _on_save(self):
        """
        保存按钮点击：校验并接受对话框
        包含必填项校验和邮箱/手机号格式正则校验（前端校验）
        """
        # 清除之前的错误提示
        self._clear_validation_errors()

        # 必填项校验
        if not self.student_id_input.text().strip():
            self.student_id_input.setFocus()
            return
        if not self.name_input.text().strip():
            self.name_input.setFocus()
            return

        # ---- 手机号格式校验（正则） ----
        phone = self.phone_input.text().strip()
        phone_valid, phone_err = validate_phone(phone)
        if not phone_valid:
            self.phone_error_label.setText(phone_err)
            self.phone_error_label.setVisible(True)
            self.phone_input.setStyleSheet("border: 1px solid red;")
            self.phone_input.setFocus()
            return

        # ---- 邮箱格式校验（正则） ----
        email = self.email_input.text().strip()
        email_valid, email_err = validate_email(email)
        if not email_valid:
            self.email_error_label.setText(email_err)
            self.email_error_label.setVisible(True)
            self.email_input.setStyleSheet("border: 1px solid red;")
            self.email_input.setFocus()
            return

        self.accept()

    def get_data(self) -> dict:
        """
        获取表单数据

        Returns:
            dict: 表单填写的学生信息
        """
        return {
            "student_id": self.student_id_input.text().strip(),
            "name": self.name_input.text().strip(),
            "gender": self.gender_combo.currentText(),
            "class_name": self.class_input.text().strip(),
            "birth_date": self.birth_date.date().toString("yyyy-MM-dd"),
            "phone": self.phone_input.text().strip(),
            "email": self.email_input.text().strip(),
        }
