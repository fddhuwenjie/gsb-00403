"""
============================================================
主题管理器 (Theme Manager)
============================================================
职责：
  - 加载和切换 QSS 样式表
  - 管理可用主题列表
  - 提供当前主题信息
============================================================
"""

import os
import logging
from PySide6.QtWidgets import QApplication
from utils.path_utils import get_resource_path

logger = logging.getLogger(__name__)


class ThemeManager:
    """
    主题管理器
    负责加载 QSS 样式文件并应用到应用程序
    """

    # 可用主题定义
    THEMES = {
        "dark_cyber": {
            "name": "深色科技",
            "file": "ui/themes/dark_cyber.qss",
            "description": "深色赛博朋克风格主题"
        },
        "light_clean": {
            "name": "浅色清新",
            "file": "ui/themes/light_clean.qss",
            "description": "浅色现代简洁主题"
        },
    }

    def __init__(self, app: QApplication):
        """
        初始化主题管理器

        Args:
            app: QApplication 实例
        """
        self.app = app
        # 当前主题标识
        self.current_theme = ""

    def get_available_themes(self) -> dict:
        """
        获取所有可用主题

        Returns:
            dict: 主题字典 {标识: {name, file, description}}
        """
        return self.THEMES

    def get_current_theme(self) -> str:
        """
        获取当前主题标识

        Returns:
            str: 当前主题标识
        """
        return self.current_theme

    def get_current_theme_name(self) -> str:
        """
        获取当前主题的中文名称

        Returns:
            str: 中文主题名称
        """
        theme_info = self.THEMES.get(self.current_theme, {})
        return theme_info.get("name", "未知")

    def apply_theme(self, theme_key: str) -> bool:
        """
        应用指定主题

        Args:
            theme_key: 主题标识 (如 "dark_cyber"、"light_clean")

        Returns:
            bool: 是否应用成功
        """
        if theme_key not in self.THEMES:
            logger.error(f"主题不存在: {theme_key}")
            return False

        theme_info = self.THEMES[theme_key]
        qss_path = get_resource_path(theme_info["file"])

        # 读取 QSS 文件
        try:
            if not os.path.exists(qss_path):
                logger.error(f"QSS 文件不存在: {qss_path}")
                return False

            with open(qss_path, "r", encoding="utf-8") as f:
                stylesheet = f.read()

            # 替换路径占位符，确保图标路径正确
            theme_dir = os.path.dirname(qss_path).replace("\\", "/")
            stylesheet = stylesheet.replace("{{THEME_DIR}}", theme_dir)

            # 应用样式表
            self.app.setStyleSheet(stylesheet)
            self.current_theme = theme_key
            logger.info(f"已切换主题: {theme_info['name']}")
            return True

        except Exception as e:
            logger.error(f"主题加载失败: {e}")
            return False

    def toggle_theme(self) -> str:
        """
        切换主题（在两个主题之间循环切换）

        Returns:
            str: 切换后的主题标识
        """
        theme_keys = list(self.THEMES.keys())
        # 找到当前主题的索引
        current_idx = 0
        if self.current_theme in theme_keys:
            current_idx = theme_keys.index(self.current_theme)

        # 切换到下一个主题
        next_idx = (current_idx + 1) % len(theme_keys)
        next_theme = theme_keys[next_idx]

        self.apply_theme(next_theme)
        return next_theme
