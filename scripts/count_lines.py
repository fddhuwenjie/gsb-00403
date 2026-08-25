"""
============================================================
代码行统计工具（替代 SourceCounter）
============================================================
职责：
  - 递归扫描指定目录的 Python 源文件
  - 统计每个文件的：总行数 / 代码行 / 注释行 / 空行
  - 计算项目整体注释率（要求 ≥20%）
  - 生成 Markdown 格式表格报告
============================================================
"""

import os
import sys
from datetime import datetime


def count_lines(filepath):
    """
    统计单个 Python 文件的行数分类

    Args:
        filepath: 源文件路径

    Returns:
        dict: {total, code, comment, blank}
    """
    total = 0
    code = 0
    comment = 0
    blank = 0
    in_docstring = False
    docstring_char = None

    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                total += 1
                stripped = line.strip()

                # 空行
                if not stripped:
                    blank += 1
                    continue

                # 多行字符串/文档字符串处理
                if in_docstring:
                    comment += 1
                    if docstring_char in stripped:
                        in_docstring = False
                    continue

                # 检查文档字符串开始
                if stripped.startswith('"""') or stripped.startswith("'''"):
                    docstring_char = stripped[:3]
                    comment += 1
                    # 检查是否在同一行结束（排除仅为 """ 的情况）
                    remaining = stripped[3:]
                    if docstring_char not in remaining:
                        in_docstring = True
                    continue

                # 单行注释
                if stripped.startswith("#"):
                    comment += 1
                    continue

                # 代码行（可能含行尾注释）
                code += 1
                # 行尾注释也算有注释贡献
                if "#" in stripped:
                    # 简单判断：如果 # 不在字符串内，算一行注释
                    comment_idx = stripped.find("#")
                    before_hash = stripped[:comment_idx]
                    if before_hash.count('"') % 2 == 0 and before_hash.count("'") % 2 == 0:
                        comment += 1

    except Exception as e:
        print(f"  [WARN] 读取失败: {filepath}: {e}")

    return {"total": total, "code": code, "comment": comment, "blank": blank}


def scan_directory(directory, extensions=None):
    """
    递归扫描目录，统计所有源文件

    Args:
        directory: 扫描目录
        extensions: 文件扩展名列表（默认 ['.py']）

    Returns:
        list[dict]: 每个文件的统计结果
    """
    if extensions is None:
        extensions = [".py"]

    results = []
    for root, dirs, files in os.walk(directory):
        # 跳过隐藏目录和 __pycache__
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]

        for fname in sorted(files):
            ext = os.path.splitext(fname)[1].lower()
            if ext in extensions:
                fpath = os.path.join(root, fname)
                stats = count_lines(fpath)
                rel_path = os.path.relpath(fpath, directory)
                stats["file"] = rel_path
                results.append(stats)

    return results


def generate_report(scan_dir, output_dir):
    """
    生成代码行统计报告

    Args:
        scan_dir: 要扫描的代码目录
        output_dir: 报告输出目录
    """
    print("=" * 50)
    print("  代码行统计工具 (SourceCounter 替代)")
    print("=" * 50)
    print()

    results = scan_directory(scan_dir)

    if not results:
        print("[WARN] 未找到源文件")
        return

    # 汇总
    sum_total = sum(r["total"] for r in results)
    sum_code = sum(r["code"] for r in results)
    sum_comment = sum(r["comment"] for r in results)
    sum_blank = sum(r["blank"] for r in results)
    comment_rate = (sum_comment / max(1, sum_total)) * 100

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = []
    lines.append("# 代码行统计报告")
    lines.append("")
    lines.append(f"**统计时间**: {now}")
    lines.append("")
    lines.append(f"**扫描目录**: `backend/`")
    lines.append("")
    lines.append("## 汇总统计")
    lines.append("")
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 源文件数 | {len(results)} |")
    lines.append(f"| 总行数 | {sum_total} |")
    lines.append(f"| 代码行 | {sum_code} |")
    lines.append(f"| 注释行 | {sum_comment} |")
    lines.append(f"| 空行 | {sum_blank} |")
    lines.append(f"| **注释率** | **{comment_rate:.1f}%** |")
    lines.append("")

    if comment_rate >= 20:
        lines.append(f"✅ **注释率达标**（要求 ≥20%，实际 {comment_rate:.1f}%）")
    else:
        lines.append(f"⚠️ **注释率未达标**（要求 ≥20%，实际 {comment_rate:.1f}%）")

    lines.append("")
    lines.append("## 文件明细")
    lines.append("")
    lines.append("| 文件 | 总行数 | 代码行 | 注释行 | 空行 | 注释率 |")
    lines.append("|------|--------|--------|--------|------|--------|")

    for r in results:
        rate = (r["comment"] / max(1, r["total"])) * 100
        lines.append(f"| `{r['file']}` | {r['total']} | {r['code']} | {r['comment']} | {r['blank']} | {rate:.1f}% |")

    lines.append("")
    lines.append("---")
    lines.append("*报告由 count_lines.py 自动生成（等效 SourceCounter 统计）*")

    os.makedirs(output_dir, exist_ok=True)
    report_path = os.path.join(output_dir, "code_statistics.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"  源文件数: {len(results)}")
    print(f"  总行数:   {sum_total}")
    print(f"  代码行:   {sum_code}")
    print(f"  注释行:   {sum_comment}")
    print(f"  空行:     {sum_blank}")
    print(f"  注释率:   {comment_rate:.1f}%")
    print()
    print(f"  报告已保存到: {os.path.abspath(report_path)}")


if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo_dir = os.path.dirname(script_dir)
    scan_dir = os.path.join(repo_dir, "backend")
    output_dir = os.path.join(repo_dir, "docs")
    generate_report(scan_dir, output_dir)
