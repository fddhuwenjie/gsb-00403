"""
============================================================
自定义确认对话框 (Custom Confirm Dialog)
============================================================
职责：
  - 替代原生 confirm/prompt 对话框
  - 与主题风格一致
  - 支持自定义标题和消息内容
  - 支持多按钮配置
============================================================
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QWidget
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class ConfirmDialog(QDialog):
    """
    自定义确认对话框
    替代 QMessageBox 的原生弹窗

    用法:
        result = ConfirmDialog.ask(parent, "确认删除", "确定要删除该学生?")
        if result:  # 用户点击了确认
            ...
    """

    def __init__(self, parent: QWidget, title: str, message: str,
                 confirm_text: str = "确 定",
                 cancel_text: str = "取 消",
                 danger: bool = False):
        """
        初始化确认对话框

        Args:
            parent: 父窗口
            title: 对话框标题
            message: 提示消息内容
            confirm_text: 确认按钮文本
            cancel_text: 取消按钮文本
            danger: 是否为危险操作（按钮为红色）
        """
        super().__init__(parent)
        self.setWindowTitle(title)
        # 设置模态和窗口标志
        self.setModal(True)
        self.setWindowFlags(
            Qt.Dialog | Qt.FramelessWindowHint
        )
        self.setMinimumWidth(400)
        self.setMaximumWidth(600)
        self._danger = danger

        # 构建 UI
        self._setup_ui(title, message, confirm_text, cancel_text)

    def _setup_ui(self, title: str, message: str,
                  confirm_text: str, cancel_text: str):
        """
        构建对话框 UI 布局

        Args:
            title: 标题文本
            message: 消息文本
            confirm_text: 确认按钮文本
            cancel_text: 取消按钮文本
        """
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(32, 28, 32, 24)

        # ---- 标题区 ----
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        title_label.setAlignment(Qt.AlignLeft)
        layout.addWidget(title_label)

        # ---- 消息内容 ----
        msg_label = QLabel(message)
        msg_label.setFont(QFont("Microsoft YaHei", 12))
        msg_label.setWordWrap(True)
        msg_label.setAlignment(Qt.AlignLeft)
        layout.addWidget(msg_label)

        # ---- 间距 ----
        layout.addSpacing(8)

        # ---- 按钮区 ----
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        btn_layout.addStretch()

        # 取消按钮
        self.cancel_btn = QPushButton(cancel_text)
        self.cancel_btn.setMinimumWidth(100)
        self.cancel_btn.setMinimumHeight(36)
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        # 确认按钮
        self.confirm_btn = QPushButton(confirm_text)
        self.confirm_btn.setMinimumWidth(100)
        self.confirm_btn.setMinimumHeight(36)
        self.confirm_btn.setCursor(Qt.PointingHandCursor)
        # 根据是否为危险操作，设置不同的对象名
        if self._danger:
            self.confirm_btn.setObjectName("dangerButton")
        else:
            self.confirm_btn.setObjectName("primaryButton")
        self.confirm_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.confirm_btn)

        layout.addLayout(btn_layout)

    @classmethod
    def ask(cls, parent: QWidget, title: str, message: str,
            danger: bool = False) -> bool:
        """
        类方法：显示确认对话框并返回结果

        Args:
            parent: 父窗口
            title: 标题
            message: 提示信息
            danger: 是否危险操作

        Returns:
            bool: 用户是否点击确认
        """
        dialog = cls(parent, title, message, danger=danger)
        result = dialog.exec()
        return result == QDialog.Accepted

    @classmethod
    def info(cls, parent: QWidget, title: str, message: str):
        """
        类方法：显示信息对话框（仅确认按钮）

        Args:
            parent: 父窗口
            title: 标题
            message: 提示信息
        """
        dialog = cls(parent, title, message,
                     confirm_text="知道了", cancel_text="")
        # 隐藏取消按钮
        dialog.cancel_btn.hide()
        dialog.exec()
