"""
============================================================
学生成绩管理系统 - 主入口
Student Grade Management System - Main Entry Point
============================================================
职责：
  - 初始化 Qt 应用程序
  - 配置日志系统
  - 初始化数据库和种子数据
  - 加载主题
  - 创建并显示主窗口
============================================================
"""

import sys
import os
import logging

# 配置 Python 日志系统（在导入其他模块前设置）
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger("main")

# 将 backend 目录加入 Python 模块搜索路径
# 确保无论从何处启动都能正确导入子模块
if getattr(sys, 'frozen', False):
    # PyInstaller 打包模式
    base_dir = os.path.dirname(sys.executable)
else:
    # 开发模式
    base_dir = os.path.dirname(os.path.abspath(__file__))

# 确保 backend 目录在 sys.path 中
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QLocale
from PySide6.QtGui import QFont

from utils.path_utils import get_db_path
from database.db_manager import DatabaseManager
from database.seed_data import inject_seed_data
from ui.main_window import MainWindow
from ui.themes.theme_manager import ThemeManager


def main():
    """
    应用程序主函数
    初始化所有组件并启动 Qt 事件循环
    """
    logger.info("=" * 50)
    logger.info("学生成绩管理系统 启动中...")
    logger.info("=" * 50)

    # ---- 1. 创建 QApplication ----
    app = QApplication(sys.argv)
    app.setApplicationName("学生成绩管理系统")
    app.setApplicationVersion("1.0.0")

    # 设置中文区域（让日历、日期选择器等控件显示中文）
    chinese_locale = QLocale(QLocale.Chinese, QLocale.China)
    QLocale.setDefault(chinese_locale)

    # 设置默认字体
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    # ---- 2. 初始化数据库 ----
    db_path = get_db_path()
    logger.info(f"数据库路径: {db_path}")

    db_manager = DatabaseManager(db_path)
    db_manager.initialize()
    logger.info("数据库初始化完成")

    # ---- 3. 注入种子数据 ----
    inject_seed_data(db_manager)

    # ---- 4. 初始化主题管理器 ----
    theme_manager = ThemeManager(app)
    # 默认应用深色科技主题
    theme_manager.apply_theme("dark_cyber")
    logger.info("主题加载完成")

    # ---- 5. 创建并显示主窗口 ----
    window = MainWindow(db_manager, theme_manager)
    window.show()
    logger.info("主窗口已显示")
    logger.info("=" * 50)

    # ---- 6. 启动 Qt 事件循环 ----
    exit_code = app.exec()

    logger.info("应用程序已退出")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
