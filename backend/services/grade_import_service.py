"""
============================================================
成绩导入服务层 (Grade Import Service)
============================================================
职责：
  - 解析 CSV 成绩数据
  - 预览分类：新增、更新、格式错误、重复记录
  - 用户确认后写入数据库
  - 生成导入批次号和操作日志
  - 支持撤销最近一批导入
============================================================
"""

import csv
import math
import os
import logging
import uuid
from datetime import datetime

from database.db_manager import DatabaseManager

logger = logging.getLogger(__name__)

VALID_EXAM_TYPES = {"期中", "期末", "总评"}


class GradeImportService:
    """
    成绩导入服务类
    负责 CSV 成绩的预览解析、确认写入和撤销操作
    """

    def __init__(self, db_manager: DatabaseManager):
        """
        初始化成绩导入服务

        Args:
            db_manager: 数据库管理器实例
        """
        self.db = db_manager

    def parse_csv(self, filepath: str) -> list:
        """
        解析 CSV 文件，返回原始记录列表

        Args:
            filepath: CSV 文件路径

        Returns:
            list[dict]: 原始记录列表，每项包含 student_id, course_id, score, exam_type
        """
        records = []
        for encoding in ["utf-8-sig", "utf-8", "gbk", "gb2312"]:
            try:
                with open(filepath, "r", encoding=encoding) as f:
                    reader = csv.reader(f)
                    rows = list(reader)
                    break
            except UnicodeDecodeError:
                continue
        else:
            logger.error(f"无法识别文件编码: {filepath}")
            return []

        if len(rows) < 2:
            return []

        for row_idx, row in enumerate(rows[1:], start=2):
            record = {
                "student_id": row[0].strip() if len(row) > 0 and row[0] else "",
                "course_id": row[1].strip() if len(row) > 1 and row[1] else "",
                "score_str": row[2].strip() if len(row) > 2 and row[2] else "",
                "exam_type": row[3].strip() if len(row) > 3 and row[3] else "期末",
                "row_number": row_idx,
            }
            records.append(record)

        return records

    def preview(self, filepath: str) -> dict:
        """
        预览 CSV 导入数据，分类为新增、更新、错误和重复记录

        Args:
            filepath: CSV 文件路径

        Returns:
            dict: 包含 new_records, update_records, error_records,
                  duplicate_records, summary, filename
        """
        filename = os.path.basename(filepath)
        raw_records = self.parse_csv(filepath)

        new_records = []
        update_records = []
        error_records = []
        duplicate_records = []
        seen_keys = {}

        for record in raw_records:
            row_num = record["row_number"]
            student_id = record["student_id"]
            course_id = record["course_id"]
            score_str = record["score_str"]
            exam_type = record["exam_type"]

            errors = []

            if not student_id:
                errors.append("学号不能为空")
            if not course_id:
                errors.append("课程号不能为空")

            score = None
            if score_str:
                try:
                    score = float(score_str)
                except (ValueError, OverflowError):
                    errors.append(f"成绩格式无效: '{score_str}'")
                else:
                    if not math.isfinite(score):
                        errors.append(f"成绩必须为有限数值: '{score_str}'")
                    elif score < 0 or score > 100:
                        errors.append("成绩必须在 0-100 之间")
            else:
                errors.append("成绩不能为空")

            if exam_type and exam_type not in VALID_EXAM_TYPES:
                errors.append(f"考试类型无效: '{exam_type}'，应为 期中/期末/总评")

            if errors:
                error_records.append({
                    "row_number": row_num,
                    "student_id": student_id,
                    "course_id": course_id,
                    "score_str": score_str,
                    "exam_type": exam_type,
                    "errors": errors,
                })
                continue

            key = (student_id, course_id, exam_type)

            if key in seen_keys:
                duplicate_records.append({
                    "row_number": row_num,
                    "student_id": student_id,
                    "course_id": course_id,
                    "score": score,
                    "exam_type": exam_type,
                    "first_row": seen_keys[key],
                })
                continue
            seen_keys[key] = row_num

            existing = self.db.execute_query(
                """SELECT id, score FROM grades
                   WHERE student_id = ? AND course_id = ? AND exam_type = ?""",
                (student_id, course_id, exam_type)
            )

            if existing:
                update_records.append({
                    "row_number": row_num,
                    "grade_id": existing[0]["id"],
                    "student_id": student_id,
                    "course_id": course_id,
                    "old_score": existing[0]["score"],
                    "new_score": score,
                    "exam_type": exam_type,
                })
            else:
                new_records.append({
                    "row_number": row_num,
                    "student_id": student_id,
                    "course_id": course_id,
                    "score": score,
                    "exam_type": exam_type,
                })

        summary = {
            "total": len(raw_records),
            "new_count": len(new_records),
            "update_count": len(update_records),
            "error_count": len(error_records),
            "duplicate_count": len(duplicate_records),
        }

        return {
            "filename": filename,
            "filepath": filepath,
            "new_records": new_records,
            "update_records": update_records,
            "error_records": error_records,
            "duplicate_records": duplicate_records,
            "summary": summary,
        }

    def confirm_import(self, preview_data: dict) -> dict:
        """
        确认导入：将预览中的新增和更新记录写入数据库。
        新批次导入后，上一批 active 批次将被标记为 superseded，不可撤销。

        Args:
            preview_data: preview() 返回的预览数据

        Returns:
            dict: 包含 batch_no, batch_id, new_count, update_count, filename
        """
        filename = preview_data["filename"]
        new_records = preview_data["new_records"]
        update_records = preview_data["update_records"]

        with self.db.transaction() as conn:
            conn.execute(
                """UPDATE import_batches SET status = 'superseded'
                   WHERE status = 'active'"""
            )

            batch_no = self._generate_unique_batch_no(conn)

            cursor = conn.execute(
                """INSERT INTO import_batches
                   (batch_no, filename, total_records, new_count,
                    update_count, error_count, duplicate_count, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'active')""",
                (batch_no, filename,
                 preview_data["summary"]["total"],
                 len(new_records), len(update_records),
                 preview_data["summary"]["error_count"],
                 preview_data["summary"]["duplicate_count"])
            )
            batch_id = cursor.lastrowid

            for record in new_records:
                cur = conn.execute(
                    """INSERT INTO grades
                       (student_id, course_id, score, exam_type)
                       VALUES (?, ?, ?, ?)""",
                    (record["student_id"], record["course_id"],
                     record["score"], record["exam_type"])
                )
                grade_id = cur.lastrowid

                conn.execute(
                    """INSERT INTO grade_logs
                       (grade_id, student_id, course_id, exam_type,
                        old_score, new_score, operation, detail)
                       VALUES (?, ?, ?, ?, 0, ?, '录入', ?)""",
                    (grade_id, record["student_id"], record["course_id"],
                     record["exam_type"], record["score"],
                     f"批量导入录入成绩: {record['score']}分 (批次{batch_no})")
                )

                conn.execute(
                    """INSERT INTO import_batch_items
                       (batch_id, grade_id, operation, student_id, course_id,
                        score, exam_type, row_number)
                       VALUES (?, ?, 'insert', ?, ?, ?, ?, ?)""",
                    (batch_id, grade_id, record["student_id"],
                     record["course_id"], record["score"],
                     record["exam_type"], record["row_number"])
                )

            for record in update_records:
                conn.execute(
                    """UPDATE grades SET score = ?,
                           updated_at = datetime('now', 'localtime')
                       WHERE id = ?""",
                    (record["new_score"], record["grade_id"])
                )

                conn.execute(
                    """INSERT INTO grade_logs
                       (grade_id, student_id, course_id, exam_type,
                        old_score, new_score, operation, detail)
                       VALUES (?, ?, ?, ?, ?, ?, '修改', ?)""",
                    (record["grade_id"], record["student_id"],
                     record["course_id"], record["exam_type"],
                     record["old_score"], record["new_score"],
                     f"批量导入修改成绩: {record['old_score']} -> "
                     f"{record['new_score']} (批次{batch_no})")
                )

                conn.execute(
                    """INSERT INTO import_batch_items
                       (batch_id, grade_id, operation, old_score,
                        student_id, course_id, score, exam_type, row_number)
                       VALUES (?, ?, 'update', ?, ?, ?, ?, ?, ?)""",
                    (batch_id, record["grade_id"], record["old_score"],
                     record["student_id"], record["course_id"],
                     record["new_score"], record["exam_type"],
                     record["row_number"])
                )

        logger.info(
            f"导入批次 {batch_no} 完成: 新增 {len(new_records)} 条, "
            f"更新 {len(update_records)} 条"
        )

        return {
            "batch_no": batch_no,
            "batch_id": batch_id,
            "new_count": len(new_records),
            "update_count": len(update_records),
            "filename": filename,
        }

    def undo_last_batch(self) -> dict:
        """
        撤销最近一批导入（仅当最近批次状态为 active 时可撤销）

        Returns:
            dict: 包含 batch_no, deleted_count, restored_count

        Raises:
            ValueError: 没有可撤销的批次
        """
        batch = self.db.execute_query(
            """SELECT * FROM import_batches
               WHERE status = 'active'
               ORDER BY id DESC LIMIT 1"""
        )

        if not batch:
            raise ValueError("没有可撤销的导入批次")

        batch = batch[0]
        batch_id = batch["id"]
        batch_no = batch["batch_no"]

        items = self.db.execute_query(
            """SELECT * FROM import_batch_items
               WHERE batch_id = ?
               ORDER BY id DESC""",
            (batch_id,)
        )

        deleted_count = 0
        restored_count = 0

        with self.db.transaction() as conn:
            for item in items:
                if item["operation"] == "insert":
                    conn.execute(
                        """INSERT INTO grade_logs
                           (grade_id, student_id, course_id, exam_type,
                            old_score, new_score, operation, detail)
                           VALUES (?, ?, ?, ?, ?, 0, '撤销', ?)""",
                        (item["grade_id"], item["student_id"],
                         item["course_id"], item["exam_type"],
                         item["score"],
                         f"撤销导入，删除成绩 (批次{batch_no})")
                    )

                    conn.execute(
                        "DELETE FROM grades WHERE id = ?",
                        (item["grade_id"],)
                    )
                    deleted_count += 1

                elif item["operation"] == "update":
                    conn.execute(
                        """UPDATE grades SET score = ?,
                               updated_at = datetime('now', 'localtime')
                           WHERE id = ?""",
                        (item["old_score"], item["grade_id"])
                    )
                    restored_count += 1

                    conn.execute(
                        """INSERT INTO grade_logs
                           (grade_id, student_id, course_id, exam_type,
                            old_score, new_score, operation, detail)
                           VALUES (?, ?, ?, ?, ?, ?, '撤销', ?)""",
                        (item["grade_id"], item["student_id"],
                         item["course_id"], item["exam_type"],
                         item["score"], item["old_score"],
                         f"撤销导入，恢复成绩为 {item['old_score']} "
                         f"(批次{batch_no})")
                    )

            conn.execute(
                """UPDATE import_batches
                   SET status = 'undone',
                       undone_at = datetime('now', 'localtime')
                   WHERE id = ?""",
                (batch_id,)
            )

        logger.info(
            f"撤销批次 {batch_no}: 删除新增 {deleted_count} 条, "
            f"恢复更新 {restored_count} 条"
        )

        return {
            "batch_no": batch_no,
            "deleted_count": deleted_count,
            "restored_count": restored_count,
        }

    def has_undoable_batch(self) -> bool:
        """
        检查是否存在可撤销的导入批次

        Returns:
            bool: 是否有可撤销的批次
        """
        latest = self.db.execute_query(
            "SELECT status FROM import_batches ORDER BY id DESC LIMIT 1"
        )
        return bool(latest and latest[0]["status"] == "active")

    def get_last_batch_info(self) -> dict:
        """
        获取最近一次导入批次的信息

        Returns:
            dict: 批次信息，无记录则返回 None
        """
        result = self.db.execute_query(
            """SELECT * FROM import_batches
               ORDER BY id DESC LIMIT 1"""
        )
        return result[0] if result else None

    def get_batch_list(self, limit: int = 50) -> list:
        """
        获取导入批次列表

        Args:
            limit: 最大返回条数

        Returns:
            list[dict]: 批次列表
        """
        return self.db.execute_query(
            """SELECT * FROM import_batches
               ORDER BY id DESC LIMIT ?""",
            (limit,)
        )

    def _generate_batch_no(self) -> str:
        """
        生成批次号，格式: IMP + 年月日时分秒 + 6位十六进制唯一标识

        Returns:
            str: 批次号
        """
        now = datetime.now()
        timestamp = now.strftime("%Y%m%d%H%M%S")
        unique_suffix = uuid.uuid4().hex[:6]
        return f"IMP{timestamp}{unique_suffix}"

    def _generate_unique_batch_no(self, conn) -> str:
        """
        在数据库事务内生成不冲突的批次号，最多重试 5 次

        Args:
            conn: 数据库连接对象

        Returns:
            str: 唯一批次号

        Raises:
            RuntimeError: 多次重试后仍无法生成唯一批次号
        """
        for _ in range(5):
            batch_no = self._generate_batch_no()
            row = conn.execute(
                "SELECT 1 FROM import_batches WHERE batch_no = ?",
                (batch_no,)
            ).fetchone()
            if row is None:
                return batch_no
        raise RuntimeError("无法生成唯一批次号，请稍后重试")
