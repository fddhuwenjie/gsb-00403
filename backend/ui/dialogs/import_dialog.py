"""
============================================================
批量导入对话框 (Import Dialog)
============================================================
职责：
  - 选择导入文件（Excel / CSV）
  - 选择导入目标（学生/课程/成绩）
  - 显示导入预览和结果
  - 处理导入进度反馈
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox,
    QFileDialog, QWidget, QTextEdit
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class ImportDialog(QDialog):
    """
    批量导入对话框
    支持从 Excel/CSV 文件导入学生、课程或成绩数据
    """

    def __init__(self, parent: QWidget, import_type: str = "student"):
        """
        初始化导入对话框

        Args:
            parent: 父窗口
            import_type: 导入类型 (student/course/grade)
        """
        super().__init__(parent)
        self.setWindowTitle("批量导入")
        self.setModal(True)
        self.setMinimumWidth(550)
        self.setMinimumHeight(400)
        self._import_type = import_type
        self._file_path = ""

        self._setup_ui()

    def _setup_ui(self):
        """构建导入对话框 UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(32, 28, 32, 24)

        # ---- 标题 ----
        title_label = QLabel("批量导入数据")
        title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        main_layout.addWidget(title_label)

        # ---- 导入类型选择 ----
        type_layout = QHBoxLayout()
        type_label = QLabel("导入类型：")
        self.type_combo = QComboBox()
        self.type_combo.addItem("学生信息", "student")
        self.type_combo.addItem("课程信息", "course")
        self.type_combo.addItem("成绩信息", "grade")
        self.type_combo.setMinimumHeight(36)
        # 设置默认选项
        for i in range(self.type_combo.count()):
            if self.type_combo.itemData(i) == self._import_type:
                self.type_combo.setCurrentIndex(i)
                break
        type_layout.addWidget(type_label)
        type_layout.addWidget(self.type_combo, 1)
        main_layout.addLayout(type_layout)

        # ---- 文件选择区 ----
        file_layout = QHBoxLayout()
        self.file_label = QLabel("未选择文件")
        self.file_label.setMinimumHeight(36)
        file_layout.addWidget(self.file_label, 1)

        select_btn = QPushButton("选择文件")
        select_btn.setMinimumHeight(36)
        select_btn.setCursor(Qt.PointingHandCursor)
        select_btn.clicked.connect(self._on_select_file)
        file_layout.addWidget(select_btn)
        main_layout.addLayout(file_layout)

        # ---- 格式说明 ----
        hint_label = QLabel()
        hint_label.setWordWrap(True)
        hint_label.setText(
            "支持格式: Excel (.xlsx) / CSV (.csv)\n"
            "• 学生导入列顺序: 学号, 姓名, 性别, 班级, 出生日期, 电话, 邮箱\n"
            "• 课程导入列顺序: 课程号, 课程名, 学分, 教师, 学期\n"
            "• 成绩导入列顺序: 学号, 课程号, 成绩, 考试类型(期中/期末/总评)"
        )
        hint_label.setStyleSheet("font-size: 11px; opacity: 0.7;")
        main_layout.addWidget(hint_label)

        # ---- 日志输出区 ----
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setPlaceholderText("导入结果将显示在此处...")
        self.log_text.setMaximumHeight(150)
        main_layout.addWidget(self.log_text)

        # ---- 按钮区 ----
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        close_btn = QPushButton("关 闭")
        close_btn.setMinimumWidth(100)
        close_btn.setMinimumHeight(38)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.reject)
        btn_layout.addWidget(close_btn)

        self.import_btn = QPushButton("开始导入")
        self.import_btn.setObjectName("primaryButton")
        self.import_btn.setMinimumWidth(100)
        self.import_btn.setMinimumHeight(38)
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.setEnabled(False)
        btn_layout.addWidget(self.import_btn)

        main_layout.addLayout(btn_layout)

    def _on_select_file(self):
        """打开文件选择对话框"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择导入文件",
            "",
            "Excel 文件 (*.xlsx);;CSV 文件 (*.csv);;所有文件 (*)"
        )
        if filepath:
            self._file_path = filepath
            # 显示文件名
            filename = filepath.split("/")[-1].split("\\")[-1]
            self.file_label.setText(f"已选择: {filename}")
            self.import_btn.setEnabled(True)

    def get_file_path(self) -> str:
        """
        获取选择的文件路径

        Returns:
            str: 文件路径
        """
        return self._file_path

    def get_import_type(self) -> str:
        """
        获取导入类型

        Returns:
            str: 导入类型标识 (student/course/grade)
        """
        return self.type_combo.currentData()

    def append_log(self, message: str):
        """
        追加日志消息

        Args:
            message: 日志文本
        """
        self.log_text.append(message)

    def set_import_result(self, success: int, fail: int, errors: list):
        """
        设置导入结果

        Args:
            success: 成功条数
            fail: 失败条数
            errors: 错误信息列表
        """
        self.log_text.clear()
        self.log_text.append(f"✓ 导入完成: 成功 {success} 条, 失败 {fail} 条")
        if errors:
            self.log_text.append("\n--- 错误详情 ---")
            for err in errors[:20]:  # 最多显示20条错误
                self.log_text.append(f"  ✗ {err}")
            if len(errors) > 20:
                self.log_text.append(f"  ... 共 {len(errors)} 条错误")
