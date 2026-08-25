"""
============================================================
导入导出工具 (Export/Import Utilities)
============================================================
职责：
  - 学生/课程/成绩数据的 Excel (.xlsx) 导出
  - 学生/课程/成绩数据的 CSV (.csv) 导出
  - 从 Excel / CSV 文件批量导入数据
  - 统一的错误处理和格式校验
============================================================
"""

import csv
import os
import logging
from datetime import datetime

# Excel 读写库
try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter  # 安全获取列字母（支持超过26列）
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

logger = logging.getLogger(__name__)


# ============================================================
# Excel 导出函数
# ============================================================

def export_to_excel(data: list, headers: list, header_names: list,
                    filepath: str, sheet_name: str = "Sheet1") -> bool:
    """
    将数据导出为 Excel 文件

    Args:
        data: 数据列表，每项为字典
        headers: 字段键名列表 (对应数据字典的 key)
        header_names: 列标题中文名称列表
        filepath: 导出文件完整路径
        sheet_name: 工作表名称

    Returns:
        bool: 是否导出成功
    """
    if not HAS_OPENPYXL:
        logger.error("未安装 openpyxl 库，无法导出 Excel")
        return False

    try:
        wb = Workbook()
        ws = wb.active
        ws.title = sheet_name

        # ---- 写入表头行 ----
        # 表头样式：加粗、居中、蓝色背景
        header_font = Font(name="微软雅黑", bold=True, size=11, color="FFFFFF")
        header_fill = PatternFill(start_color="0078D4", end_color="0078D4",
                                  fill_type="solid")
        header_align = Alignment(horizontal="center", vertical="center")
        # 边框样式
        thin_border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin")
        )

        for col_idx, name in enumerate(header_names, start=1):
            cell = ws.cell(row=1, column=col_idx, value=name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border

        # ---- 写入数据行 ----
        data_font = Font(name="微软雅黑", size=10)
        data_align = Alignment(horizontal="center", vertical="center")

        for row_idx, record in enumerate(data, start=2):
            for col_idx, key in enumerate(headers, start=1):
                value = record.get(key, "")
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = data_font
                cell.alignment = data_align
                cell.border = thin_border

        # ---- 自动调整列宽 ----
        for col_idx in range(1, len(headers) + 1):
            max_length = len(str(header_names[col_idx - 1]))
            for row in ws.iter_rows(min_row=2, min_col=col_idx,
                                     max_col=col_idx):
                for cell in row:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
            # 中文字符宽度补偿，使用 get_column_letter 安全获取列标识
            ws.column_dimensions[get_column_letter(col_idx)].width = max_length + 4

        # 保存文件
        wb.save(filepath)
        logger.info(f"Excel 导出成功: {filepath}")
        return True

    except Exception as e:
        logger.error(f"Excel 导出失败: {e}")
        return False


# ============================================================
# CSV 导出函数
# ============================================================

def export_to_csv(data: list, headers: list, header_names: list,
                  filepath: str) -> bool:
    """
    将数据导出为 CSV 文件 (UTF-8 BOM 编码，兼容 Excel 打开)

    Args:
        data: 数据列表，每项为字典
        headers: 字段键名列表
        header_names: 列标题中文名称列表
        filepath: 导出文件完整路径

    Returns:
        bool: 是否导出成功
    """
    try:
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            # 写入表头
            writer.writerow(header_names)
            # 写入数据行
            for record in data:
                row = [record.get(key, "") for key in headers]
                writer.writerow(row)

        logger.info(f"CSV 导出成功: {filepath}")
        return True

    except Exception as e:
        logger.error(f"CSV 导出失败: {e}")
        return False


# ============================================================
# Excel 导入函数
# ============================================================

def import_from_excel(filepath: str, expected_headers: list) -> list:
    """
    从 Excel 文件导入数据

    Args:
        filepath: Excel 文件路径
        expected_headers: 期望的表头键名列表 (与列顺序对应)

    Returns:
        list[dict]: 导入的数据列表，每项为字典
                     若导入失败则返回空列表
    """
    if not HAS_OPENPYXL:
        logger.error("未安装 openpyxl 库，无法导入 Excel")
        return []

    try:
        wb = load_workbook(filepath, read_only=True, data_only=True)
        ws = wb.active
        result = []

        rows = list(ws.iter_rows(values_only=True))
        if len(rows) < 2:
            logger.warning("Excel 文件中没有数据行")
            return []

        # 跳过表头（第1行），从第2行开始读取
        for row_idx, row in enumerate(rows[1:], start=2):
            record = {}
            for col_idx, key in enumerate(expected_headers):
                # 处理列数不足的情况
                value = row[col_idx] if col_idx < len(row) else ""
                record[key] = value if value is not None else ""
            result.append(record)

        wb.close()
        logger.info(f"Excel 导入成功: {filepath}, 共 {len(result)} 条记录")
        return result

    except Exception as e:
        logger.error(f"Excel 导入失败: {e}")
        return []


# ============================================================
# CSV 导入函数
# ============================================================

def import_from_csv(filepath: str, expected_headers: list) -> list:
    """
    从 CSV 文件导入数据

    Args:
        filepath: CSV 文件路径
        expected_headers: 期望的表头键名列表 (与列顺序对应)

    Returns:
        list[dict]: 导入的数据列表
    """
    try:
        result = []
        # 尝试多种编码方式读取
        for encoding in ["utf-8-sig", "utf-8", "gbk", "gb2312"]:
            try:
                with open(filepath, "r", encoding=encoding) as f:
                    reader = csv.reader(f)
                    rows = list(reader)
                    break  # 成功读取则跳出尝试循环
            except UnicodeDecodeError:
                continue
        else:
            logger.error(f"无法识别文件编码: {filepath}")
            return []

        if len(rows) < 2:
            logger.warning("CSV 文件中没有数据行")
            return []

        # 跳过表头，读取数据行
        for row in rows[1:]:
            record = {}
            for col_idx, key in enumerate(expected_headers):
                value = row[col_idx] if col_idx < len(row) else ""
                record[key] = value.strip() if value else ""
            result.append(record)

        logger.info(f"CSV 导入成功: {filepath}, 共 {len(result)} 条记录")
        return result

    except Exception as e:
        logger.error(f"CSV 导入失败: {e}")
        return []
