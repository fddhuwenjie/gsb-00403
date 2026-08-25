"""
============================================================
成绩服务层 (Grade Service)
============================================================
职责：
  - 成绩录入（关联学生和课程）
  - 成绩修改（自动记录修改日志）
  - 成绩作废与恢复
  - 成绩查询（按学生/课程/班级）
  - 批量成绩录入
  - 成绩统计（平均分、最高分、最低分、及格率等）
============================================================
"""

import logging
from database.db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class GradeService:
    """
    成绩管理服务类
    封装所有成绩相关的数据库操作
    核心约束：一人一课一类型的唯一性
    """

    def __init__(self, db_manager: DatabaseManager):
        """
        初始化成绩服务

        Args:
            db_manager: 数据库管理器实例
        """
        self.db = db_manager

    def get_all(self) -> list:
        """
        获取所有成绩（联表查询学生姓名和课程名称）

        Returns:
            list[dict]: 成绩信息列表
        """
        sql = """
            SELECT g.id, g.student_id, s.name AS student_name,
                   g.course_id, c.course_name,
                   g.score, g.exam_type, g.is_valid,
                   g.created_at, g.updated_at
            FROM grades g
            LEFT JOIN students s ON g.student_id = s.student_id
            LEFT JOIN courses c ON g.course_id = c.course_id
            ORDER BY g.student_id ASC, g.course_id ASC
        """
        return self.db.execute_query(sql)

    def get_by_id(self, grade_id: int) -> dict:
        """
        根据成绩ID查询单条成绩记录（联表查询）

        Args:
            grade_id: 成绩记录的主键 ID

        Returns:
            dict: 成绩信息，未找到则返回 None
        """
        sql = """
            SELECT g.id, g.student_id, s.name AS student_name,
                   g.course_id, c.course_name,
                   g.score, g.exam_type, g.is_valid,
                   g.created_at, g.updated_at
            FROM grades g
            LEFT JOIN students s ON g.student_id = s.student_id
            LEFT JOIN courses c ON g.course_id = c.course_id
            WHERE g.id = ?
        """
        results = self.db.execute_query(sql, (grade_id,))
        return results[0] if results else None

    def search(self, keyword: str) -> list:
        """
        搜索成绩（按学号、姓名、课程号、课程名模糊匹配）

        Args:
            keyword: 搜索关键词

        Returns:
            list[dict]: 匹配的成绩列表
        """
        sql = """
            SELECT g.id, g.student_id, s.name AS student_name,
                   g.course_id, c.course_name,
                   g.score, g.exam_type, g.is_valid,
                   g.created_at, g.updated_at
            FROM grades g
            LEFT JOIN students s ON g.student_id = s.student_id
            LEFT JOIN courses c ON g.course_id = c.course_id
            WHERE g.student_id LIKE ? OR s.name LIKE ?
               OR g.course_id LIKE ? OR c.course_name LIKE ?
            ORDER BY g.student_id ASC
        """
        pattern = f"%{keyword}%"
        return self.db.execute_query(sql, (pattern, pattern, pattern, pattern))

    def get_by_student(self, student_id: str) -> list:
        """
        获取某学生的所有成绩

        Args:
            student_id: 学号

        Returns:
            list[dict]: 该学生的成绩列表
        """
        sql = """
            SELECT g.id, g.student_id, s.name AS student_name,
                   g.course_id, c.course_name,
                   g.score, g.exam_type, g.is_valid,
                   g.created_at, g.updated_at
            FROM grades g
            LEFT JOIN students s ON g.student_id = s.student_id
            LEFT JOIN courses c ON g.course_id = c.course_id
            WHERE g.student_id = ?
            ORDER BY g.course_id ASC
        """
        return self.db.execute_query(sql, (student_id,))

    def create(self, data: dict) -> int:
        """
        录入成绩

        Args:
            data: 成绩数据字典，包含 student_id, course_id, score, exam_type

        Returns:
            int: 新记录 rowid

        Raises:
            ValueError: 重复录入或参数无效
        """
        student_id = data.get("student_id", "")
        course_id = data.get("course_id", "")
        exam_type = data.get("exam_type", "期末")
        score = float(data.get("score", 0))

        # 必填校验
        if not student_id or not course_id:
            raise ValueError("学号和课程号为必填项")

        # 分数范围校验 (0-100)
        if score < 0 or score > 100:
            raise ValueError("成绩分数必须在 0-100 之间")

        # 唯一性校验：一人一课一类型
        existing = self.db.execute_query(
            """SELECT id FROM grades
               WHERE student_id = ? AND course_id = ? AND exam_type = ?""",
            (student_id, course_id, exam_type)
        )
        if existing:
            raise ValueError(
                f"学号 {student_id} 课程 {course_id} 的{exam_type}成绩已存在"
            )

        # 插入成绩记录
        sql = """
            INSERT INTO grades (student_id, course_id, score, exam_type)
            VALUES (?, ?, ?, ?)
        """
        grade_id = self.db.execute_insert(
            sql, (student_id, course_id, score, exam_type)
        )

        # 记录成绩修改日志：录入操作
        self._log_grade_change(
            grade_id, student_id, course_id, exam_type,
            0, score, "录入", f"录入成绩: {score}分"
        )

        logger.info(f"录入成绩: {student_id}/{course_id}/{exam_type} = {score}")
        return grade_id

    def update(self, grade_id: int, new_score: float) -> int:
        """
        修改成绩（自动记录修改日志）

        Args:
            grade_id: 成绩记录ID
            new_score: 新的分数

        Returns:
            int: 受影响行数

        Raises:
            ValueError: 成绩不存在或分数无效
        """
        # 分数范围校验
        if new_score < 0 or new_score > 100:
            raise ValueError("成绩分数必须在 0-100 之间")

        # 查询当前记录
        results = self.db.execute_query(
            "SELECT * FROM grades WHERE id = ?", (grade_id,)
        )
        if not results:
            raise ValueError(f"成绩记录 ID={grade_id} 不存在")

        old_record = results[0]
        old_score = old_record["score"]

        # 更新成绩
        sql = """
            UPDATE grades SET score = ?,
                   updated_at = datetime('now', 'localtime')
            WHERE id = ?
        """
        result = self.db.execute_update(sql, (new_score, grade_id))

        # 记录修改日志
        self._log_grade_change(
            grade_id, old_record["student_id"], old_record["course_id"],
            old_record["exam_type"], old_score, new_score,
            "修改", f"成绩由 {old_score} 修改为 {new_score}"
        )

        logger.info(f"修改成绩 ID={grade_id}: {old_score} -> {new_score}")
        return result

    def invalidate(self, grade_id: int) -> int:
        """
        作废成绩

        Args:
            grade_id: 成绩记录ID

        Returns:
            int: 受影响行数
        """
        # 查询当前记录
        results = self.db.execute_query(
            "SELECT * FROM grades WHERE id = ?", (grade_id,)
        )
        if not results:
            raise ValueError(f"成绩记录 ID={grade_id} 不存在")

        record = results[0]

        # 更新 is_valid 为 0（作废）
        sql = """
            UPDATE grades SET is_valid = 0,
                   updated_at = datetime('now', 'localtime')
            WHERE id = ?
        """
        result = self.db.execute_update(sql, (grade_id,))

        # 记录日志
        self._log_grade_change(
            grade_id, record["student_id"], record["course_id"],
            record["exam_type"], record["score"], record["score"],
            "作废", f"成绩 {record['score']}分 已作废"
        )

        logger.info(f"作废成绩 ID={grade_id}")
        return result

    def restore(self, grade_id: int) -> int:
        """
        恢复作废的成绩

        Args:
            grade_id: 成绩记录ID

        Returns:
            int: 受影响行数
        """
        results = self.db.execute_query(
            "SELECT * FROM grades WHERE id = ?", (grade_id,)
        )
        if not results:
            raise ValueError(f"成绩记录 ID={grade_id} 不存在")

        record = results[0]

        # 更新 is_valid 为 1（恢复）
        sql = """
            UPDATE grades SET is_valid = 1,
                   updated_at = datetime('now', 'localtime')
            WHERE id = ?
        """
        result = self.db.execute_update(sql, (grade_id,))

        # 记录日志
        self._log_grade_change(
            grade_id, record["student_id"], record["course_id"],
            record["exam_type"], record["score"], record["score"],
            "恢复", f"成绩 {record['score']}分 已恢复"
        )

        logger.info(f"恢复成绩 ID={grade_id}")
        return result

    def delete(self, grade_id: int) -> int:
        """
        删除成绩记录

        Args:
            grade_id: 成绩记录ID

        Returns:
            int: 受影响行数
        """
        sql = "DELETE FROM grades WHERE id = ?"
        result = self.db.execute_update(sql, (grade_id,))
        logger.info(f"删除成绩 ID={grade_id}")
        return result

    def get_grade_logs(self, grade_id: int = None) -> list:
        """
        获取成绩修改日志

        Args:
            grade_id: 可选，指定成绩ID过滤

        Returns:
            list[dict]: 修改日志列表
        """
        if grade_id:
            sql = """
                SELECT * FROM grade_logs
                WHERE grade_id = ?
                ORDER BY created_at DESC
            """
            return self.db.execute_query(sql, (grade_id,))
        else:
            sql = """
                SELECT * FROM grade_logs
                ORDER BY created_at DESC
                LIMIT 500
            """
            return self.db.execute_query(sql)

    def get_statistics(self, course_id: str = None) -> dict:
        """
        获取成绩统计信息

        Args:
            course_id: 可选，按课程统计

        Returns:
            dict: 统计信息（平均分、最高分、最低分、及格率等）
        """
        where_clause = "WHERE is_valid = 1"
        params = ()
        if course_id:
            where_clause += " AND course_id = ?"
            params = (course_id,)

        sql = f"""
            SELECT
                COUNT(*) as total_count,
                ROUND(AVG(score), 2) as avg_score,
                MAX(score) as max_score,
                MIN(score) as min_score,
                SUM(CASE WHEN score >= 60 THEN 1 ELSE 0 END) as pass_count
            FROM grades
            {where_clause}
        """
        results = self.db.execute_query(sql, params)
        if results:
            stats = results[0]
            total = stats["total_count"] or 0
            pass_count = stats["pass_count"] or 0
            stats["pass_rate"] = round(
                (pass_count / total * 100), 2
            ) if total > 0 else 0
            return stats
        return {}

    def batch_create(self, records: list) -> tuple:
        """
        批量录入成绩

        Args:
            records: 成绩数据字典列表

        Returns:
            tuple: (成功数, 失败数, 错误信息列表)
        """
        success_count = 0
        fail_count = 0
        errors = []

        for idx, record in enumerate(records, start=1):
            try:
                self.create(record)
                success_count += 1
            except Exception as e:
                fail_count += 1
                errors.append(f"第{idx}行: {str(e)}")

        logger.info(f"批量录入成绩: 成功{success_count}, 失败{fail_count}")
        return success_count, fail_count, errors

    def _log_grade_change(self, grade_id, student_id, course_id,
                          exam_type, old_score, new_score,
                          operation, detail):
        """
        记录成绩变更日志（内部方法）

        Args:
            grade_id: 成绩ID
            student_id: 学号
            course_id: 课程号
            exam_type: 考试类型
            old_score: 原分数
            new_score: 新分数
            operation: 操作类型
            detail: 变更详情
        """
        sql = """
            INSERT INTO grade_logs (grade_id, student_id, course_id,
                                    exam_type, old_score, new_score,
                                    operation, detail)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """
        self.db.execute_insert(
            sql,
            (grade_id, student_id, course_id, exam_type,
             old_score, new_score, operation, detail)
        )
