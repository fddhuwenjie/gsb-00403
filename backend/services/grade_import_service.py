"""
============================================================
成绩导入服务层 (Grade Import Service)
============================================================
职责：
  - 解析 CSV 成绩文件并分类预览（新增 / 更新 / 格式错误 / 重复记录）
  - 用户确认后在单个事务内写入 grades 表（复用现有成绩数据模型）
  - 每批导入生成唯一批次号，记录批次信息、明细与系统操作日志
  - 支持在下一次导入前撤销最近一批（删除新增、恢复更新前分数）

设计说明：
  - 本模块只包含导入业务逻辑，不依赖任何 UI 组件
  - 成绩数据始终存储在 grades 表中，批次信息存储在
    grade_import_batches / grade_import_items 表中，不使用内存列表
============================================================
"""

import os
import math
import uuid
import logging
from datetime import datetime

from database.db_manager import DatabaseManager
from utils.export_utils import import_from_csv

logger = logging.getLogger(__name__)

# CSV 列顺序对应的字段键名
GRADE_CSV_HEADERS = ["student_id", "course_id", "score", "exam_type"]

# 合法的考试类型
VALID_EXAM_TYPES = ("期中", "期末", "总评")


class GradeImportService:
    """
    成绩导入服务类
    提供 CSV 预览、确认导入和批次撤销能力，所有数据落库
    """

    def __init__(self, db_manager: DatabaseManager, log_service=None):
        """
        初始化成绩导入服务

        Args:
            db_manager: 数据库管理器实例
            log_service: 可选的系统日志服务，用于记录导入/撤销操作日志
        """
        self.db = db_manager
        self.log_svc = log_service

    # ============================================================
    # 预览阶段（只读，不写数据库）
    # ============================================================

    def preview_csv(self, filepath: str) -> dict:
        """
        解析 CSV 文件并分类预览，不写入数据库

        Args:
            filepath: CSV 文件路径

        Returns:
            dict: 预览结果，包含 new/update/error/duplicate 四类记录
        """
        records = import_from_csv(filepath, GRADE_CSV_HEADERS)

        preview = {
            "file_name": os.path.basename(filepath),
            "total": len(records),
            "new_records": [],
            "update_records": [],
            "error_records": [],
            "duplicate_records": [],
        }

        # 记录本文件内已出现的合法记录键，用于检测文件内重复
        seen_keys = {}

        for idx, raw in enumerate(records, start=2):  # 第1行是表头，数据从第2行起
            student_id = str(raw.get("student_id", "")).strip()
            course_id = str(raw.get("course_id", "")).strip()
            score_raw = str(raw.get("score", "")).strip()
            exam_type = str(raw.get("exam_type", "")).strip() or "期末"

            # ---- 格式校验 ----
            error_reason = self._validate_row(
                student_id, course_id, score_raw, exam_type
            )
            if error_reason:
                preview["error_records"].append({
                    "line_no": idx,
                    "student_id": student_id,
                    "course_id": course_id,
                    "score_raw": score_raw,
                    "exam_type": exam_type,
                    "reason": error_reason,
                })
                continue

            score = float(score_raw)
            key = (student_id, course_id, exam_type)

            # ---- 文件内重复校验 ----
            if key in seen_keys:
                preview["duplicate_records"].append({
                    "line_no": idx,
                    "student_id": student_id,
                    "course_id": course_id,
                    "score": score,
                    "exam_type": exam_type,
                    "reason": f"与第 {seen_keys[key]} 行记录重复"
                              f"（同一学号/课程号/考试类型）",
                })
                continue
            seen_keys[key] = idx

            # ---- 与数据库比对：新增 or 更新 ----
            existing = self._find_grade(student_id, course_id, exam_type)
            if existing:
                preview["update_records"].append({
                    "line_no": idx,
                    "grade_id": existing["id"],
                    "student_id": student_id,
                    "course_id": course_id,
                    "exam_type": exam_type,
                    "old_score": existing["score"],
                    "new_score": score,
                })
            else:
                preview["new_records"].append({
                    "line_no": idx,
                    "student_id": student_id,
                    "course_id": course_id,
                    "score": score,
                    "exam_type": exam_type,
                })

        logger.info(
            f"导入预览 {preview['file_name']}: 共 {preview['total']} 行, "
            f"新增 {len(preview['new_records'])}, "
            f"更新 {len(preview['update_records'])}, "
            f"错误 {len(preview['error_records'])}, "
            f"重复 {len(preview['duplicate_records'])}"
        )
        return preview

    def _validate_row(self, student_id, course_id, score_raw, exam_type) -> str:
        """
        校验单行数据格式，返回错误原因（空字符串表示通过）

        Args:
            student_id: 学号
            course_id: 课程号
            score_raw: 成绩原始文本
            exam_type: 考试类型

        Returns:
            str: 错误原因，校验通过时为空字符串
        """
        if not student_id:
            return "学号不能为空"
        if not course_id:
            return "课程号不能为空"

        # 成绩必须是 0-100 的有限数字
        try:
            score = float(score_raw)
        except (ValueError, TypeError):
            return f"成绩格式错误: '{score_raw}' 不是有效数字"
        # NaN/正负无穷（含 1e999 等溢出值）一律视为格式错误，
        # 注意 NaN 的任何比较均为 False，必须用 isfinite 显式拦截
        if not math.isfinite(score):
            return f"成绩必须为有限数值，不能为 NaN 或无穷大（当前: {score_raw}）"
        if score < 0 or score > 100:
            return f"成绩必须在 0-100 之间（当前: {score_raw}）"

        if exam_type not in VALID_EXAM_TYPES:
            return f"考试类型必须为 期中/期末/总评（当前: {exam_type}）"

        # 外键关联校验：学生和课程必须已存在
        if not self._student_exists(student_id):
            return f"学号 {student_id} 不存在，请先在学生管理中添加"
        if not self._course_exists(course_id):
            return f"课程号 {course_id} 不存在，请先在课程管理中添加"

        return ""

    def _student_exists(self, student_id: str) -> bool:
        """判断指定学号的学生是否存在"""
        rows = self.db.execute_query(
            "SELECT 1 FROM students WHERE student_id = ? LIMIT 1",
            (student_id,)
        )
        return len(rows) > 0

    def _course_exists(self, course_id: str) -> bool:
        """判断指定课程号的课程是否存在"""
        rows = self.db.execute_query(
            "SELECT 1 FROM courses WHERE course_id = ? LIMIT 1",
            (course_id,)
        )
        return len(rows) > 0

    def _find_grade(self, student_id: str, course_id: str,
                    exam_type: str) -> dict:
        """
        按 学号+课程号+考试类型 查询已有成绩

        Returns:
            dict: 成绩记录（含 id 和 score），不存在返回 None
        """
        rows = self.db.execute_query(
            """SELECT id, score FROM grades
               WHERE student_id = ? AND course_id = ? AND exam_type = ?
               LIMIT 1""",
            (student_id, course_id, exam_type)
        )
        return rows[0] if rows else None

    # ============================================================
    # 提交阶段（用户确认后写入数据库）
    # ============================================================

    def commit_preview(self, preview: dict) -> dict:
        """
        将预览结果中的新增/更新记录写入数据库（单事务）

        Args:
            preview: preview_csv 返回的预览结果字典

        Returns:
            dict: 提交结果，包含批次号和各类记录条数
        """
        new_records = preview.get("new_records", [])
        update_records = preview.get("update_records", [])

        if not new_records and not update_records:
            raise ValueError("没有可导入的有效记录（新增/更新均为空）")

        batch_no = self._generate_batch_no()

        with self.db.transaction() as conn:
            # 新批次生效后，历史批次即被锁定，不可再撤销
            conn.execute(
                "UPDATE grade_import_batches SET status = 'locked' "
                "WHERE status = 'active'"
            )

            # 写入批次主记录
            conn.execute(
                """INSERT INTO grade_import_batches
                   (batch_no, file_name, new_count, update_count,
                    error_count, duplicate_count, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'active')""",
                (batch_no, preview.get("file_name", ""),
                 len(new_records), len(update_records),
                 len(preview.get("error_records", [])),
                 len(preview.get("duplicate_records", [])))
            )

            # ---- 写入新增成绩 ----
            for rec in new_records:
                cursor = conn.execute(
                    """INSERT INTO grades (student_id, course_id, score, exam_type)
                       VALUES (?, ?, ?, ?)""",
                    (rec["student_id"], rec["course_id"],
                     rec["score"], rec["exam_type"])
                )
                grade_id = cursor.lastrowid
                self._insert_grade_log(
                    conn, grade_id, rec["student_id"], rec["course_id"],
                    rec["exam_type"], 0, rec["score"], "录入",
                    f"导入录入成绩: {rec['score']}分 (批次 {batch_no})"
                )
                conn.execute(
                    """INSERT INTO grade_import_items
                       (batch_no, action, grade_id, student_id, course_id,
                        exam_type, old_score, new_score)
                       VALUES (?, 'insert', ?, ?, ?, ?, 0, ?)""",
                    (batch_no, grade_id, rec["student_id"],
                     rec["course_id"], rec["exam_type"], rec["score"])
                )

            # ---- 写入更新成绩 ----
            for rec in update_records:
                conn.execute(
                    """UPDATE grades SET score = ?,
                           updated_at = datetime('now', 'localtime')
                       WHERE id = ?""",
                    (rec["new_score"], rec["grade_id"])
                )
                self._insert_grade_log(
                    conn, rec["grade_id"], rec["student_id"],
                    rec["course_id"], rec["exam_type"],
                    rec["old_score"], rec["new_score"], "修改",
                    f"导入更新成绩: {rec['old_score']} -> {rec['new_score']}分 "
                    f"(批次 {batch_no})"
                )
                conn.execute(
                    """INSERT INTO grade_import_items
                       (batch_no, action, grade_id, student_id, course_id,
                        exam_type, old_score, new_score)
                       VALUES (?, 'update', ?, ?, ?, ?, ?, ?)""",
                    (batch_no, rec["grade_id"], rec["student_id"],
                     rec["course_id"], rec["exam_type"],
                     rec["old_score"], rec["new_score"])
                )

        # 事务提交成功后记录系统日志
        self._write_system_log(
            "导入",
            f"成绩导入批次 {batch_no} (文件: {preview.get('file_name', '')}): "
            f"新增 {len(new_records)} 条, 更新 {len(update_records)} 条, "
            f"格式错误 {len(preview.get('error_records', []))} 条, "
            f"重复 {len(preview.get('duplicate_records', []))} 条"
        )
        logger.info(f"成绩导入提交成功: 批次 {batch_no}")

        return {
            "batch_no": batch_no,
            "new_count": len(new_records),
            "update_count": len(update_records),
            "error_count": len(preview.get("error_records", [])),
            "duplicate_count": len(preview.get("duplicate_records", [])),
        }

    def _generate_batch_no(self) -> str:
        """
        生成唯一导入批次号，格式: IMP + 年月日时分秒 + 6位随机串

        Returns:
            str: 批次号，如 IMP20260826143025A1B2C3
        """
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        suffix = uuid.uuid4().hex[:6].upper()
        return f"IMP{timestamp}{suffix}"

    def _insert_grade_log(self, conn, grade_id, student_id, course_id,
                          exam_type, old_score, new_score,
                          operation, detail):
        """在给定事务连接内写入一条成绩变更日志"""
        conn.execute(
            """INSERT INTO grade_logs
               (grade_id, student_id, course_id, exam_type,
                old_score, new_score, operation, detail)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (grade_id, student_id, course_id, exam_type,
             old_score, new_score, operation, detail)
        )

    # ============================================================
    # 撤销阶段
    # ============================================================

    def can_undo(self) -> bool:
        """判断当前是否存在可撤销的最近导入批次"""
        return self.get_last_active_batch() is not None

    def get_last_active_batch(self) -> dict:
        """
        查询最近一个可撤销（active）的导入批次

        Returns:
            dict: 批次信息，无可用批次时返回 None
        """
        rows = self.db.execute_query(
            """SELECT * FROM grade_import_batches
               WHERE status = 'active'
               ORDER BY id DESC LIMIT 1"""
        )
        return rows[0] if rows else None

    def undo_last_batch(self) -> dict:
        """
        撤销最近一批导入：删除该批新增的成绩，恢复该批更新前的分数

        Returns:
            dict: 撤销结果，包含批次号、删除条数和恢复条数

        Raises:
            ValueError: 没有可撤销的批次时抛出
        """
        batch = self.get_last_active_batch()
        if not batch:
            raise ValueError("没有可撤销的导入批次（仅允许在下一次导入前撤销最近一批）")

        batch_no = batch["batch_no"]
        items = self.db.execute_query(
            "SELECT * FROM grade_import_items WHERE batch_no = ? ORDER BY id",
            (batch_no,)
        )

        deleted_count = 0
        restored_count = 0

        with self.db.transaction() as conn:
            for item in items:
                if item["action"] == "insert":
                    # 新增的成绩：直接删除（grade_logs 通过外键 SET NULL 保留审计痕迹）
                    conn.execute(
                        "DELETE FROM grades WHERE id = ?",
                        (item["grade_id"],)
                    )
                    deleted_count += 1
                elif item["action"] == "update":
                    # 更新的成绩：恢复为导入前分数
                    conn.execute(
                        """UPDATE grades SET score = ?,
                               updated_at = datetime('now', 'localtime')
                           WHERE id = ?""",
                        (item["old_score"], item["grade_id"])
                    )
                    self._insert_grade_log(
                        conn, item["grade_id"], item["student_id"],
                        item["course_id"], item["exam_type"],
                        item["new_score"], item["old_score"], "撤销",
                        f"撤销导入批次 {batch_no}，成绩恢复为 "
                        f"{item['old_score']}分"
                    )
                    restored_count += 1

            # 标记批次为已撤销
            conn.execute(
                """UPDATE grade_import_batches
                   SET status = 'undone',
                       undone_at = datetime('now', 'localtime')
                   WHERE batch_no = ?""",
                (batch_no,)
            )

        self._write_system_log(
            "撤销",
            f"撤销成绩导入批次 {batch_no}: 删除新增 {deleted_count} 条, "
            f"恢复更新 {restored_count} 条"
        )
        logger.info(
            f"撤销导入批次 {batch_no}: 删除 {deleted_count} 条, "
            f"恢复 {restored_count} 条"
        )

        return {
            "batch_no": batch_no,
            "deleted_count": deleted_count,
            "restored_count": restored_count,
        }

    # ============================================================
    # 批次查询
    # ============================================================

    def get_batch_history(self, limit: int = 50) -> list:
        """
        查询导入批次历史（按时间倒序）

        Args:
            limit: 最多返回条数

        Returns:
            list[dict]: 批次记录列表
        """
        return self.db.execute_query(
            """SELECT * FROM grade_import_batches
               ORDER BY id DESC LIMIT ?""",
            (limit,)
        )

    def _write_system_log(self, operation: str, detail: str):
        """通过日志服务记录系统操作日志（日志服务缺失时静默跳过）"""
        if self.log_svc:
            try:
                self.log_svc.log("成绩管理", operation, detail)
            except Exception as e:
                logger.error(f"记录导入操作日志失败: {e}")
