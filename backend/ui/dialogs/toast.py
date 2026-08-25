"""
============================================================
自定义 Toast 通知 (Custom Toast Notification)
============================================================
职责：
  - 替代原生 alert() 弹窗
  - 支持成功/错误/警告/信息四种类型
  - 自动淡入淡出动画
  - 可设置显示时长
============================================================
"""

from PySide6.QtWidgets import QLabel, QWidget, QHBoxLayout, QGraphicsOpacityEffect
from PySide6.QtCore import QTimer, Qt, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont


class Toast(QLabel):
    """
    自定义 Toast 通知组件
    在父窗口顶部居中显示，自动消失

    用法:
        Toast.show_message(parent, "操作成功", Toast.SUCCESS)
    """

    # Toast 类型常量
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    # 各类型对应的样式配色
    STYLES = {
        "success": {
            "bg": "#052e16",      # 深绿
            "border": "#22c55e",  # 绿色
            "color": "#bbf7d0",   # 浅绿
            "icon": "✓"
        },
        "error": {
            "bg": "#450a0a",      # 深红
            "border": "#ef4444",  # 红色
            "color": "#fecaca",   # 浅红
            "icon": "✗"
        },
        "warning": {
            "bg": "#451a03",      # 深橙
            "border": "#f59e0b",  # 琥珀
            "color": "#fde68a",   # 浅黄
            "icon": "⚠"
        },
        "info": {
            "bg": "#0c1e3a",      # 深蓝
            "border": "#0ea5e9",  # 天蓝
            "color": "#bae6fd",   # 浅蓝
            "icon": "ℹ"
        },
    }

    def __init__(self, parent: QWidget, message: str,
                 toast_type: str = "info", duration: int = 3000):
        """
        初始化 Toast

        Args:
            parent: 父窗口
            message: 显示的消息文本
            toast_type: 类型 (success/error/warning/info)
            duration: 显示时长(毫秒)
        """
        super().__init__(parent)
        self.duration = duration
        self._setup_style(toast_type)
        self._setup_content(message, toast_type)
        self._setup_animation()

    def _setup_style(self, toast_type: str):
        """
        设置 Toast 样式

        Args:
            toast_type: 类型标识
        """
        style = self.STYLES.get(toast_type, self.STYLES["info"])

        self.setStyleSheet(f"""
            QLabel {{
                background-color: {style['bg']};
                color: {style['color']};
                border: 1px solid {style['border']};
                border-radius: 8px;
                padding: 12px 24px;
                font-size: 14px;
            }}
        """)

    def _setup_content(self, message: str, toast_type: str):
        """
        设置 Toast 显示内容

        Args:
            message: 消息文本
            toast_type: 类型标识
        """
        style = self.STYLES.get(toast_type, self.STYLES["info"])
        icon = style["icon"]
        self.setText(f" {icon}  {message}")
        self.setAlignment(Qt.AlignCenter)
        self.setFont(QFont("Microsoft YaHei", 11))

        # 根据文本长度调整尺寸
        self.adjustSize()
        min_width = max(self.width() + 40, 200)
        self.setFixedWidth(min(min_width, 600))
        self.setFixedHeight(48)

    def _setup_animation(self):
        """设置淡入淡出动画效果"""
        # 创建透明度效果
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(0.0)

        # 淡入动画
        self.fade_in = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_in.setDuration(300)
        self.fade_in.setStartValue(0.0)
        self.fade_in.setEndValue(0.95)
        self.fade_in.setEasingCurve(QEasingCurve.OutCubic)

        # 淡出动画
        self.fade_out = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_out.setDuration(500)
        self.fade_out.setStartValue(0.95)
        self.fade_out.setEndValue(0.0)
        self.fade_out.setEasingCurve(QEasingCurve.InCubic)
        self.fade_out.finished.connect(self.deleteLater)

    def show_toast(self):
        """显示 Toast 并设置自动消失定时器"""
        # 在父窗口中居中定位
        parent = self.parentWidget()
        if parent:
            x = (parent.width() - self.width()) // 2
            y = 80  # 距顶部 80px
            self.move(x, y)

        self.show()
        self.raise_()
        # 启动淡入动画
        self.fade_in.start()

        # 设置自动消失定时器
        QTimer.singleShot(self.duration, self._start_fade_out)

    def _start_fade_out(self):
        """开始淡出动画"""
        self.fade_out.start()

    @classmethod
    def show_message(cls, parent: QWidget, message: str,
                     toast_type: str = "info", duration: int = 3000):
        """
        类方法：快速显示一条 Toast 消息

        Args:
            parent: 父窗口
            message: 消息文本
            toast_type: 类型 (success/error/warning/info)
            duration: 显示时长

        Returns:
            Toast: Toast 实例
        """
        toast = cls(parent, message, toast_type, duration)
        toast.show_toast()
        return toast

    @classmethod
    def success(cls, parent, message, duration=3000):
        """显示成功提示"""
        return cls.show_message(parent, message, cls.SUCCESS, duration)

    @classmethod
    def error(cls, parent, message, duration=4000):
        """显示错误提示"""
        return cls.show_message(parent, message, cls.ERROR, duration)

    @classmethod
    def warning(cls, parent, message, duration=3500):
        """显示警告提示"""
        return cls.show_message(parent, message, cls.WARNING, duration)

    @classmethod
    def info(cls, parent, message, duration=3000):
        """显示信息提示"""
        return cls.show_message(parent, message, cls.INFO, duration)
