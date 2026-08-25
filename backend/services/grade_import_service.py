"""
============================================================
成绩导入服务层 (Grade Import Service)
============================================================
职责：
  - 解析成绩记录并生成导入预览（新增/更新/格式错误/重复）
  - 用户确认后按批次写入数据库（生成批次号与操作日志）
  - 支持在下一次导入前撤销最近一批导入

设计约束：
  - 成绩数据一律落库到现有 grades 数据模型，不使用内存列表
  - 界面层与导入逻辑分离：本模块不依赖任何 UI 组件
  - 批次与明细记录在 import_batches / import_batch_items 两张表
============================================================
"""

import logging
import math
from datetime import datetime

logger = logging.getLogger(__name__)

# 允许的考试类型（与成绩录入保持一致）
VALID_EXAM_TYPES = ("期中", "期末", "总评")
# 分数合法区间
SCORE_MIN = 0
SCORE_MAX = 100


class GradeImportService:
    """
    成绩导入服务类
    封装解析预览、批次写入与撤销逻辑，成绩全部落库到 grades 表
    """

    def __init__(self, db_manager, grade_service=None, log_service=None):
        """
        初始化导入服务

        Args:
            db_manager: 数据库管理器实例
            grade_service: 可选，成绩服务（用于查询辅助，本模块不强依赖）
            log_service: 可选，系统日志服务
        """
        self.db = db_manager
        self.grade_svc = grade_service
        self.log_svc = log_service

    def preview(self, records: list) -> dict:
        """
        解析成绩记录并分类，生成导入预览（只读，不写库）

        将每条记录归入四类之一：
          - new: 合法且数据库中不存在，将新增
          - update: 合法且数据库中已存在，将更新分数
          - error: 存在格式或业务错误（缺字段/非法分数/学生或课程不存在）
          - duplicate: 与本文件中已出现的 (学号,课程号,考试类型) 重复

        Args:
            records: 记录字典列表，字段 student_id/course_id/score/exam_type

        Returns:
            dict: {"new": [...], "update": [...], "error": [...],
                   "duplicate": [...]}，每条附带 row(行号) 与 reason(错误原因)
        """
        result = {"new": [], "update": [], "error": [], "duplicate": []}
        seen_keys = set()

        for idx, raw in enumerate(records, start=1):
            item = self._normalize(raw, idx)
            key = (item["student_id"], item["course_id"], item["exam_type"])

            # 文件内重复检测（优先于其它分类）
            if key in seen_keys and item["student_id"] and item["course_id"]:
                item["reason"] = "文件内重复记录（相同学号/课程号/考试类型）"
                result["duplicate"].append(item)
                continue

            # 格式与业务校验
            error = self._validate(item)
            if error:
                item["reason"] = error
                result["error"].append(item)
                # 合法的键才纳入去重集合，非法记录不占用键
                continue

            seen_keys.add(key)

            # 是否已存在决定新增或更新
            existing = self._find_existing(
                item["student_id"], item["course_id"], item["exam_type"]
            )
            if existing:
                item["grade_id"] = existing["id"]
                item["old_score"] = existing["score"]
                result["update"].append(item)
            else:
                result["new"].append(item)

        logger.info(
            "导入预览: 新增%d 更新%d 错误%d 重复%d",
            len(result["new"]), len(result["update"]),
            len(result["error"]), len(result["duplicate"])
        )
        return result

    def commit(self, preview: dict, source_file: str = "") -> dict:
        """
        将预览中的新增与更新记录按批次写入数据库

        全部操作在单个事务内完成，生成唯一批次号并记录明细，
        同时写入成绩变更日志(grade_logs)与系统操作日志(system_logs)。

        Args:
            preview: preview() 返回的分类结果
            source_file: 来源文件路径（用于日志展示）

        Returns:
            dict: {"batch_no", "insert_count", "update_count"}

        Raises:
            ValueError: 没有任何可写入（新增或更新）的记录
        """
        to_insert = preview.get("new", [])
        to_update = preview.get("update", [])

        # 无可写入记录时不创建空批次，直接返回明确提示
        if not to_insert and not to_update:
            raise ValueError("没有可导入的记录（无新增或更新），未创建批次")

        batch_no = self._generate_batch_no()

        with self.db.transaction() as conn:
            # 0. 归档此前所有“已导入”批次，确保只能撤销最近一次导入
            conn.execute(
                "UPDATE import_batches SET status = '已归档' "
                "WHERE status = '已导入'"
            )

            # 1. 创建批次记录
            conn.execute(
                """INSERT INTO import_batches
                   (batch_no, source_file, insert_count, update_count, status)
                   VALUES (?, ?, ?, ?, '已导入')""",
                (batch_no, source_file, len(to_insert), len(to_update))
            )

            # 2. 写入新增成绩
            for item in to_insert:
                cursor = conn.execute(
                    """INSERT INTO grades (student_id, course_id, score, exam_type)
                       VALUES (?, ?, ?, ?)""",
                    (item["student_id"], item["course_id"],
                     item["score"], item["exam_type"])
                )
                grade_id = cursor.lastrowid
                self._record_item(
                    conn, batch_no, grade_id, item, "新增", None, item["score"]
                )
                self._record_grade_log(
                    conn, grade_id, item, 0, item["score"],
                    "录入", f"[批次{batch_no}] 导入录入成绩: {item['score']}分"
                )

            # 3. 更新已存在成绩
            for item in to_update:
                grade_id = item["grade_id"]
                old_score = item["old_score"]
                conn.execute(
                    """UPDATE grades SET score = ?,
                           updated_at = datetime('now', 'localtime')
                       WHERE id = ?""",
                    (item["score"], grade_id)
                )
                self._record_item(
                    conn, batch_no, grade_id, item, "更新",
                    old_score, item["score"]
                )
                self._record_grade_log(
                    conn, grade_id, item, old_score, item["score"],
                    "修改",
                    f"[批次{batch_no}] 导入更新成绩: {old_score} -> {item['score']}"
                )

            # 4. 系统操作日志
            conn.execute(
                """INSERT INTO system_logs (module, operation, detail)
                   VALUES ('成绩管理', '导入', ?)""",
                (f"批次{batch_no} 导入成绩: 新增{len(to_insert)}条, "
                 f"更新{len(to_update)}条",)
            )

        logger.info(
            "导入提交完成: 批次%s 新增%d 更新%d",
            batch_no, len(to_insert), len(to_update)
        )
        return {
            "batch_no": batch_no,
            "insert_count": len(to_insert),
            "update_count": len(to_update),
        }

    def get_last_batch(self) -> dict:
        """
        获取最近一条可撤销（状态为已导入）的批次

        Returns:
            dict: 批次记录，无则返回 None
        """
        rows = self.db.execute_query(
            """SELECT * FROM import_batches
               WHERE status = '已导入'
               ORDER BY id DESC LIMIT 1"""
        )
        return rows[0] if rows else None

    def can_undo(self) -> bool:
        """
        是否存在可撤销的导入批次

        Returns:
            bool: True 表示可撤销
        """
        return self.get_last_batch() is not None

    def undo_last_batch(self) -> dict:
        """
        撤销最近一批导入

        依据批次明细回滚：删除新增的成绩，将更新的成绩还原为旧分数，
        随后把批次标记为“已撤销”并记录系统日志。整个过程在单事务中完成。

        Returns:
            dict: {"batch_no", "undo_insert", "undo_update"}

        Raises:
            ValueError: 没有可撤销的批次
        """
        batch = self.get_last_batch()
        if not batch:
            raise ValueError("没有可撤销的导入批次")

        batch_no = batch["batch_no"]
        items = self.db.execute_query(
            "SELECT * FROM import_batch_items WHERE batch_no = ? ORDER BY id DESC",
            (batch_no,)
        )

        undo_insert = 0
        undo_update = 0
        with self.db.transaction() as conn:
            for item in items:
                if item["action"] == "新增":
                    # 删除该批次新增的成绩
                    conn.execute(
                        "DELETE FROM grades WHERE id = ?", (item["grade_id"],)
                    )
                    undo_insert += 1
                elif item["action"] == "更新":
                    # 还原为更新前分数
                    conn.execute(
                        """UPDATE grades SET score = ?,
                               updated_at = datetime('now', 'localtime')
                           WHERE id = ?""",
                        (item["old_score"], item["grade_id"])
                    )
                    undo_update += 1

            # 标记批次已撤销
            conn.execute(
                "UPDATE import_batches SET status = '已撤销' WHERE batch_no = ?",
                (batch_no,)
            )

            # 系统操作日志
            conn.execute(
                """INSERT INTO system_logs (module, operation, detail)
                   VALUES ('成绩管理', '撤销导入', ?)""",
                (f"撤销批次{batch_no}: 回滚新增{undo_insert}条, "
                 f"还原更新{undo_update}条",)
            )

        logger.info(
            "撤销导入完成: 批次%s 回滚新增%d 还原更新%d",
            batch_no, undo_insert, undo_update
        )
        return {
            "batch_no": batch_no,
            "undo_insert": undo_insert,
            "undo_update": undo_update,
        }

    # ------------------------------------------------------------------
    # 内部辅助方法
    # ------------------------------------------------------------------

    def _normalize(self, raw: dict, row: int) -> dict:
        """将原始记录规范化为统一结构（内部方法）"""
        return {
            "row": row,
            "student_id": str(raw.get("student_id", "") or "").strip(),
            "course_id": str(raw.get("course_id", "") or "").strip(),
            "score_raw": str(raw.get("score", "") or "").strip(),
            "exam_type": str(raw.get("exam_type", "") or "").strip() or "期末",
            "score": None,
            "reason": "",
        }

    def _validate(self, item: dict) -> str:
        """校验单条记录，返回错误原因字符串（无错返回空串，内部方法）"""
        if not item["student_id"] or not item["course_id"]:
            return "学号和课程号为必填项"

        if item["exam_type"] not in VALID_EXAM_TYPES:
            return f"考试类型非法（应为 {'/'.join(VALID_EXAM_TYPES)}）"

        # 分数解析与范围校验
        try:
            score = float(item["score_raw"])
        except (ValueError, TypeError):
            return f"成绩非法：'{item['score_raw']}' 不是有效数字"
        # 拒绝 NaN、正负无穷等非有限数值（float() 可解析 'nan'/'inf'）
        if not math.isfinite(score):
            return f"成绩非法：'{item['score_raw']}' 不是有限数值"
        if score < SCORE_MIN or score > SCORE_MAX:
            return f"成绩超出范围：{score}（应在 {SCORE_MIN}-{SCORE_MAX} 之间）"
        item["score"] = score

        # 外键校验：学生与课程必须存在
        if not self._exists("students", "student_id", item["student_id"]):
            return f"学号 {item['student_id']} 不存在"
        if not self._exists("courses", "course_id", item["course_id"]):
            return f"课程号 {item['course_id']} 不存在"

        return ""

    def _exists(self, table: str, column: str, value: str) -> bool:
        """检查某表中是否存在指定键值（内部方法）"""
        rows = self.db.execute_query(
            f"SELECT 1 FROM {table} WHERE {column} = ? LIMIT 1", (value,)
        )
        return bool(rows)

    def _find_existing(self, student_id: str, course_id: str,
                       exam_type: str) -> dict:
        """查询已存在的成绩记录（内部方法）"""
        rows = self.db.execute_query(
            """SELECT id, score FROM grades
               WHERE student_id = ? AND course_id = ? AND exam_type = ?""",
            (student_id, course_id, exam_type)
        )
        return rows[0] if rows else None

    def _record_item(self, conn, batch_no, grade_id, item,
                     action, old_score, new_score):
        """写入批次明细记录（内部方法）"""
        conn.execute(
            """INSERT INTO import_batch_items
               (batch_no, grade_id, student_id, course_id, exam_type,
                action, old_score, new_score)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (batch_no, grade_id, item["student_id"], item["course_id"],
             item["exam_type"], action, old_score, new_score)
        )

    def _record_grade_log(self, conn, grade_id, item,
                          old_score, new_score, operation, detail):
        """写入成绩变更日志(grade_logs)（内部方法）"""
        conn.execute(
            """INSERT INTO grade_logs (grade_id, student_id, course_id,
                   exam_type, old_score, new_score, operation, detail)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (grade_id, item["student_id"], item["course_id"],
             item["exam_type"], old_score, new_score, operation, detail)
        )

    def _generate_batch_no(self) -> str:
        """生成唯一批次号（内部方法）"""
        return "IMP" + datetime.now().strftime("%Y%m%d%H%M%S%f")
