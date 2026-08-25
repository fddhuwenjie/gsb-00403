"""
============================================================
成绩导入服务 (Grade Import Service)
============================================================
职责：
  - 解析 CSV 成绩文件并预分类（新增/更新/格式错误/重复）
  - 用户确认后按批次写入数据库（沿用 grades 表现有模型）
  - 为每批导入生成批次号与操作日志
  - 支持在下一次导入前撤销最近一批导入
  - 保留 Excel (.xlsx) 原有直接导入能力（沿用 utils.export_utils 解析）

数据表（由本模块自建，不影响既有表结构）：
  - import_batches: 导入批次表
  - import_batch_items: 批次明细表（记录每行写入内容，用于撤销）
============================================================
"""

import csv
import logging
import os
import uuid
from datetime import datetime

from database.db_manager import DatabaseManager
from services.grade_service import GradeService
from utils.export_utils import import_from_excel

logger = logging.getLogger(__name__)

# 合法考试类型
VALID_EXAM_TYPES = ("期中", "期末", "总评")

# 批次状态：active=可撤销, undone=已撤销, expired=已被新导入取代不可撤销
BATCH_ACTIVE = "active"
BATCH_UNDONE = "undone"
BATCH_EXPIRED = "expired"


class GradeImportService:
    """
    成绩导入服务类
    负责 CSV 解析、预览分类、批量写入与批次撤销
    与界面层完全解耦，可独立测试
    """

    # CSV 列顺序：学号, 课程号, 成绩, 考试类型
    CSV_HEADERS = ["student_id", "course_id", "score", "exam_type"]

    def __init__(self, db_manager: DatabaseManager,
                 grade_service: GradeService = None):
        """
        初始化导入服务

        Args:
            db_manager: 数据库管理器实例
            grade_service: 成绩服务实例，缺省时内部自建
        """
        self.db = db_manager
        self.grade_svc = grade_service or GradeService(db_manager)
        self._ensure_tables()

    def _ensure_tables(self):
        """创建导入批次表与批次明细表（幂等）"""
        with self.db.transaction() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS import_batches (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_no        TEXT    UNIQUE NOT NULL, -- 批次号
                    source_file     TEXT    DEFAULT '',      -- 来源文件名
                    new_count       INTEGER DEFAULT 0,       -- 新增条数
                    update_count    INTEGER DEFAULT 0,       -- 更新条数
                    error_count     INTEGER DEFAULT 0,       -- 格式错误条数
                    duplicate_count INTEGER DEFAULT 0,       -- 重复条数
                    status          TEXT    DEFAULT 'active',-- active/undone/expired
                    created_at      TEXT    DEFAULT (datetime('now', 'localtime'))
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS import_batch_items (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_no    TEXT    NOT NULL,            -- 所属批次号
                    action      TEXT    NOT NULL,            -- insert/update
                    grade_id    INTEGER,                     -- 成绩记录ID
                    student_id  TEXT    DEFAULT '',
                    course_id   TEXT    DEFAULT '',
                    exam_type   TEXT    DEFAULT '',
                    old_score   REAL,                        -- 更新前分数（新增为NULL）
                    new_score   REAL,                        -- 写入分数
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime'))
                )
            """)

    # --------------------------------------------------------
    # 解析与预览分类
    # --------------------------------------------------------

    def analyze_csv(self, filepath: str) -> dict:
        """
        解析 CSV 文件并对每行进行分类

        Args:
            filepath: CSV 文件路径（列顺序：学号,课程号,成绩,考试类型）

        Returns:
            dict: {new, update, error, duplicate} 四类记录列表
        """
        records = self._read_csv(filepath)
        return self.analyze_records(records)

    def analyze_records(self, records: list) -> dict:
        """
        对原始记录列表进行分类（新增/更新/格式错误/重复）

        Args:
            records: 原始字典列表，键为 student_id/course_id/score/exam_type

        Returns:
            dict: 分类结果，每项含行号、数据及说明
        """
        result = {"new": [], "update": [], "error": [], "duplicate": []}
        seen_keys = set()  # 文件内已出现的 (学号,课程号,考试类型)

        for row_no, raw in enumerate(records, start=2):  # 含表头，数据从第2行起
            item, reason = self._validate_row(raw)
            if reason:
                result["error"].append({"row": row_no, "raw": raw,
                                        "reason": reason})
                continue

            key = (item["student_id"], item["course_id"], item["exam_type"])
            if key in seen_keys:
                result["duplicate"].append({"row": row_no, "raw": raw,
                                            "reason": "文件内重复记录"})
                continue
            seen_keys.add(key)

            existing = self._find_existing_grade(*key)
            if existing:
                item["grade_id"] = existing["id"]
                item["old_score"] = existing["score"]
                item["row"] = row_no
                result["update"].append(item)
            else:
                item["row"] = row_no
                result["new"].append(item)

        return result

    def _read_csv(self, filepath: str) -> list:
        """
        按多种编码读取 CSV 文件为字典列表

        Args:
            filepath: CSV 文件路径

        Returns:
            list[dict]: 原始记录列表
        """
        for encoding in ["utf-8-sig", "utf-8", "gbk", "gb2312"]:
            try:
                with open(filepath, "r", encoding=encoding) as f:
                    rows = list(csv.reader(f))
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError(f"无法识别文件编码: {filepath}")

        records = []
        for row in rows[1:]:  # 跳过表头
            if not any(cell.strip() for cell in row):
                continue  # 跳过空行
            record = {}
            for idx, key in enumerate(self.CSV_HEADERS):
                value = row[idx] if idx < len(row) else ""
                record[key] = value.strip() if value else ""
            records.append(record)
        return records

    def _validate_row(self, raw: dict) -> tuple:
        """
        校验单行数据并规范化

        Args:
            raw: 原始字典记录

        Returns:
            tuple: (规范后的记录, 错误原因)；无误时错误原因为空串
        """
        student_id = raw.get("student_id", "").strip()
        course_id = raw.get("course_id", "").strip()
        score_text = raw.get("score", "").strip()
        exam_type = raw.get("exam_type", "").strip() or "期末"

        if not student_id or not course_id:
            return None, "学号或课程号为空"
        if exam_type not in VALID_EXAM_TYPES:
            return None, f"非法考试类型: {exam_type}"
        try:
            score = float(score_text)
        except ValueError:
            return None, f"成绩不是数字: {score_text}"
        if score < 0 or score > 100:
            return None, f"成绩超出 0-100 范围: {score}"
        if not self._exists("students", "student_id", student_id):
            return None, f"学号不存在: {student_id}"
        if not self._exists("courses", "course_id", course_id):
            return None, f"课程号不存在: {course_id}"

        return {
            "student_id": student_id,
            "course_id": course_id,
            "score": score,
            "exam_type": exam_type,
        }, ""

    def _exists(self, table: str, column: str, value: str) -> bool:
        """
        检查指定表中某字段值是否存在

        Args:
            table: 表名
            column: 字段名
            value: 待检查的值

        Returns:
            bool: 是否存在
        """
        sql = f"SELECT 1 FROM {table} WHERE {column} = ? LIMIT 1"
        return bool(self.db.execute_query(sql, (value,)))

    def _find_existing_grade(self, student_id: str, course_id: str,
                             exam_type: str) -> dict:
        """
        按一人一课一类型查找已有成绩记录

        Args:
            student_id: 学号
            course_id: 课程号
            exam_type: 考试类型

        Returns:
            dict: 已有成绩记录，未找到返回 None
        """
        sql = """
            SELECT id, score FROM grades
            WHERE student_id = ? AND course_id = ? AND exam_type = ?
        """
        results = self.db.execute_query(sql, (student_id, course_id, exam_type))
        return results[0] if results else None

    # --------------------------------------------------------
    # Excel 直接导入（保留原有导入能力）
    # --------------------------------------------------------

    def import_excel_legacy(self, filepath: str) -> tuple:
        """
        沿用原有方式直接导入 Excel 成绩（解析后立即写入，无预览批次）

        Args:
            filepath: Excel (.xlsx) 文件路径

        Returns:
            tuple: (成功数, 失败数, 错误信息列表)
        """
        records = import_from_excel(filepath, self.CSV_HEADERS)
        if not records:
            raise ValueError("Excel 文件中没有可导入的数据")
        success, fail, errors = self.grade_svc.batch_create(records)
        self._log_system(
            "导入",
            f"Excel直接导入成绩: 成功{success}条, 失败{fail}条, "
            f"来源: {os.path.basename(filepath)}"
        )
        logger.info(f"Excel 直接导入: 成功{success}, 失败{fail}")
        return success, fail, errors

    # --------------------------------------------------------
    # 确认导入
    # --------------------------------------------------------

    def confirm_import(self, analysis: dict, source_file: str = "") -> dict:
        """
        用户确认后将预览结果写入数据库，并生成批次与操作日志

        Args:
            analysis: analyze_records 的分类结果
            source_file: 来源文件名（仅用于日志展示）

        Returns:
            dict: {batch_no, new_count, update_count}
        """
        new_items = analysis.get("new", [])
        update_items = analysis.get("update", [])
        if not new_items and not update_items:
            raise ValueError("没有可写入的数据（新增和更新均为空）")

        batch_no = self._generate_batch_no()
        file_name = os.path.basename(source_file) if source_file else ""

        with self.db.transaction() as conn:
            # 新导入产生后，此前批次一律不可再撤销
            conn.execute(
                "UPDATE import_batches SET status = ? WHERE status = ?",
                (BATCH_EXPIRED, BATCH_ACTIVE)
            )
            conn.execute("""
                INSERT INTO import_batches
                    (batch_no, source_file, new_count, update_count,
                     error_count, duplicate_count, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (batch_no, file_name, len(new_items), len(update_items),
                  len(analysis.get("error", [])),
                  len(analysis.get("duplicate", [])), BATCH_ACTIVE))

            for item in new_items:
                cursor = conn.execute("""
                    INSERT INTO grades (student_id, course_id, score, exam_type)
                    VALUES (?, ?, ?, ?)
                """, (item["student_id"], item["course_id"],
                      item["score"], item["exam_type"]))
                self._insert_batch_item(
                    conn, batch_no, "insert", cursor.lastrowid, item, None)
                self._insert_grade_log(
                    conn, cursor.lastrowid, item, 0, item["score"],
                    "录入", f"[批次{batch_no}] 导入录入成绩: {item['score']}分")

            for item in update_items:
                conn.execute("""
                    UPDATE grades SET score = ?,
                           updated_at = datetime('now', 'localtime')
                    WHERE id = ?
                """, (item["score"], item["grade_id"]))
                self._insert_batch_item(
                    conn, batch_no, "update", item["grade_id"],
                    item, item["old_score"])
                self._insert_grade_log(
                    conn, item["grade_id"], item, item["old_score"],
                    item["score"], "修改",
                    f"[批次{batch_no}] 导入更新: {item['old_score']} -> {item['score']}")

        self._log_system(
            "导入",
            f"批次{batch_no}: 新增{len(new_items)}条, 更新{len(update_items)}条, "
            f"格式错误{len(analysis.get('error', []))}条, "
            f"重复{len(analysis.get('duplicate', []))}条, 来源: {file_name}"
        )
        logger.info(f"导入批次 {batch_no} 写入完成")
        return {"batch_no": batch_no, "new_count": len(new_items),
                "update_count": len(update_items)}

    def _generate_batch_no(self) -> str:
        """
        生成唯一批次号（时间戳 + 短随机串）

        Returns:
            str: 批次号，如 B20260825143022-A1B2
        """
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        suffix = uuid.uuid4().hex[:4].upper()
        return f"B{stamp}-{suffix}"

    def _insert_batch_item(self, conn, batch_no: str, action: str,
                           grade_id: int, item: dict, old_score):
        """
        写入一条批次明细（供撤销使用）

        Args:
            conn: 事务连接
            batch_no: 批次号
            action: insert/update
            grade_id: 成绩记录ID
            item: 写入的成绩数据
            old_score: 更新前分数，新增时为 None
        """
        conn.execute("""
            INSERT INTO import_batch_items
                (batch_no, action, grade_id, student_id, course_id,
                 exam_type, old_score, new_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (batch_no, action, grade_id, item["student_id"],
              item["course_id"], item["exam_type"], old_score, item["score"]))

    def _insert_grade_log(self, conn, grade_id: int, item: dict,
                          old_score, new_score, operation: str, detail: str):
        """
        在事务内写入一条成绩变更日志

        Args:
            conn: 事务连接
            grade_id: 成绩记录ID
            item: 成绩数据
            old_score: 原分数
            new_score: 新分数
            operation: 操作类型
            detail: 日志详情
        """
        conn.execute("""
            INSERT INTO grade_logs (grade_id, student_id, course_id,
                                    exam_type, old_score, new_score,
                                    operation, detail)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (grade_id, item["student_id"], item["course_id"],
              item["exam_type"], old_score, new_score, operation, detail))

    # --------------------------------------------------------
    # 撤销
    # --------------------------------------------------------

    def get_active_batch(self) -> dict:
        """
        获取当前可撤销的批次（最近一次且未撤销的导入）

        Returns:
            dict: 批次信息，无可撤销批次时返回 None
        """
        sql = """
            SELECT * FROM import_batches
            WHERE status = ?
            ORDER BY id DESC LIMIT 1
        """
        results = self.db.execute_query(sql, (BATCH_ACTIVE,))
        return results[0] if results else None

    def undo_last_batch(self) -> dict:
        """
        撤销最近一批导入：删除本批新增记录、恢复本批更新前的分数

        Returns:
            dict: {batch_no, removed, restored}

        Raises:
            ValueError: 没有可撤销的批次
        """
        batch = self.get_active_batch()
        if not batch:
            raise ValueError("没有可撤销的导入批次")
        batch_no = batch["batch_no"]

        items = self.db.execute_query(
            "SELECT * FROM import_batch_items WHERE batch_no = ? ORDER BY id DESC",
            (batch_no,)
        )
        removed = 0
        restored = 0

        with self.db.transaction() as conn:
            for item in items:
                if item["action"] == "insert":
                    cursor = conn.execute(
                        "DELETE FROM grades WHERE id = ?", (item["grade_id"],))
                    if cursor.rowcount > 0:
                        removed += 1
                        self._insert_grade_log(
                            conn, None, item, item["new_score"], 0,
                            "撤销", f"[批次{batch_no}] 撤销导入，删除成绩")
                elif item["action"] == "update":
                    cursor = conn.execute("""
                        UPDATE grades SET score = ?,
                               updated_at = datetime('now', 'localtime')
                        WHERE id = ?
                    """, (item["old_score"], item["grade_id"]))
                    if cursor.rowcount > 0:
                        restored += 1
                        self._insert_grade_log(
                            conn, item["grade_id"], item, item["new_score"],
                            item["old_score"], "撤销",
                            f"[批次{batch_no}] 撤销导入，分数恢复为 {item['old_score']}")

            conn.execute(
                "UPDATE import_batches SET status = ? WHERE batch_no = ?",
                (BATCH_UNDONE, batch_no))

        self._log_system(
            "撤销导入",
            f"批次{batch_no}: 删除新增{removed}条, 恢复更新{restored}条"
        )
        logger.info(f"撤销批次 {batch_no}: 删除{removed}, 恢复{restored}")
        return {"batch_no": batch_no, "removed": removed, "restored": restored}

    def _log_system(self, operation: str, detail: str):
        """
        写入系统操作日志（成绩管理模块）

        Args:
            operation: 操作类型
            detail: 操作详情
        """
        self.db.execute_insert(
            "INSERT INTO system_logs (module, operation, detail) VALUES (?, ?, ?)",
            ("成绩管理", operation, detail)
        )
