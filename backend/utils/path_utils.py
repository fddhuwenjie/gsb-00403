"""
============================================================
路径工具函数 (Path Utilities)
============================================================
职责：
  - 兼容 PyInstaller 打包和普通 Python 运行的路径解析
  - 提供数据库路径、资源路径的统一获取方法
  - 使用 getattr(sys, 'frozen', False) 判断运行模式
============================================================
"""

import sys
import os


def get_base_path() -> str:
    """
    获取应用程序的基础路径

    PyInstaller 打包后：sys._MEIPASS 临时解压目录
    普通运行：当前脚本所在目录的上级目录（backend/）

    Returns:
        str: 基础路径
    """
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包模式：使用可执行文件所在目录
        return os.path.dirname(sys.executable)
    else:
        # 开发模式：使用当前文件所在目录的上级（backend/）
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_resource_path(relative_path: str) -> str:
    """
    获取资源文件的绝对路径
    兼容 PyInstaller 打包和开发模式

    Args:
        relative_path: 相对于 backend/ 目录的资源路径

    Returns:
        str: 资源文件的绝对路径
    """
    if getattr(sys, 'frozen', False):
        # 打包模式：资源文件在临时解压目录
        base = sys._MEIPASS
    else:
        # 开发模式
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative_path)


def get_db_path() -> str:
    """
    获取 SQLite 数据库文件路径
    Docker 环境下使用 /app/data/ 目录
    本地运行使用 backend/data/ 目录

    Returns:
        str: 数据库文件完整路径
    """
    # Docker 环境判断
    if os.path.exists("/app/data"):
        data_dir = "/app/data"
    else:
        # 本地运行：在应用根目录下创建 data 文件夹
        data_dir = os.path.join(get_base_path(), "data")

    # 确保目录存在
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "student_grade.db")


def get_export_dir() -> str:
    """
    获取导出文件目录路径
    Docker 环境下使用 /app/exports/ 目录
    本地运行使用 backend/exports/ 目录

    Returns:
        str: 导出目录路径
    """
    # Docker 环境判断
    if os.path.exists("/app/exports"):
        export_dir = "/app/exports"
    else:
        export_dir = os.path.join(get_base_path(), "exports")

    # 确保目录存在
    os.makedirs(export_dir, exist_ok=True)
    return export_dir
