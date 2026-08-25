"""
============================================================
课程服务层 (Course Service)
============================================================
职责：
  - 课程信息的 CRUD 操作
  - 课程号唯一性校验
  - 选课关系管理（多对多）
  - 按条件搜索课程
============================================================
"""

import logging
from database.db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class CourseService:
    """
    课程信息服务类
    封装所有课程相关的数据库操作
    """

    def __init__(self, db_manager: DatabaseManager):
        """
        初始化课程服务

        Args:
            db_manager: 数据库管理器实例
        """
        self.db = db_manager

    def get_all(self) -> list:
        """
        获取所有课程信息

        Returns:
            list[dict]: 课程信息列表
        """
        sql = """
            SELECT id, course_id, course_name, credits,
                   teacher, semester, created_at, updated_at
            FROM courses
            ORDER BY course_id ASC
        """
        return self.db.execute_query(sql)

    def get_by_id(self, course_id: str) -> dict:
        """
        根据课程号查询课程

        Args:
            course_id: 课程号

        Returns:
            dict: 课程信息，未找到则返回 None
        """
        sql = "SELECT * FROM courses WHERE course_id = ?"
        results = self.db.execute_query(sql, (course_id,))
        return results[0] if results else None

    def search(self, keyword: str) -> list:
        """
        搜索课程（支持按课程号、课程名、教师模糊搜索）

        Args:
            keyword: 搜索关键词

        Returns:
            list[dict]: 匹配的课程列表
        """
        sql = """
            SELECT id, course_id, course_name, credits,
                   teacher, semester, created_at, updated_at
            FROM courses
            WHERE course_id LIKE ? OR course_name LIKE ? OR teacher LIKE ?
            ORDER BY course_id ASC
        """
        pattern = f"%{keyword}%"
        return self.db.execute_query(sql, (pattern, pattern, pattern))

    def create(self, data: dict) -> int:
        """
        创建新课程

        Args:
            data: 课程信息字典

        Returns:
            int: 新记录的 rowid

        Raises:
            ValueError: 课程号重复或必填字段为空
        """
        # 校验课程号唯一性
        if self.get_by_id(data.get("course_id", "")):
            raise ValueError(f"课程号 {data['course_id']} 已存在")

        # 校验必填字段
        if not data.get("course_id") or not data.get("course_name"):
            raise ValueError("课程号和课程名称为必填项")

        sql = """
            INSERT INTO courses (course_id, course_name, credits,
                                 teacher, semester)
            VALUES (?, ?, ?, ?, ?)
        """
        params = (
            data["course_id"],
            data["course_name"],
            float(data.get("credits", 0)),
            data.get("teacher", ""),
            data.get("semester", ""),
        )
        result = self.db.execute_insert(sql, params)
        logger.info(f"创建课程: {data['course_id']} - {data['course_name']}")
        return result

    def update(self, course_id: str, data: dict) -> int:
        """
        更新课程信息

        Args:
            course_id: 要更新的课程号
            data: 更新的字段字典

        Returns:
            int: 受影响行数
        """
        sql = """
            UPDATE courses SET
                course_name = ?, credits = ?, teacher = ?,
                semester = ?,
                updated_at = datetime('now', 'localtime')
            WHERE course_id = ?
        """
        params = (
            data.get("course_name", ""),
            float(data.get("credits", 0)),
            data.get("teacher", ""),
            data.get("semester", ""),
            course_id,
        )
        result = self.db.execute_update(sql, params)
        logger.info(f"更新课程: {course_id}")
        return result

    def delete(self, course_id: str) -> int:
        """
        删除课程（级联删除选课关系和成绩）

        Args:
            course_id: 要删除的课程号

        Returns:
            int: 受影响行数
        """
        sql = "DELETE FROM courses WHERE course_id = ?"
        result = self.db.execute_update(sql, (course_id,))
        logger.info(f"删除课程: {course_id}")
        return result

    # ============================================================
    # 选课关系管理
    # ============================================================

    def enroll_student(self, student_id: str, course_id: str) -> int:
        """
        学生选课

        Args:
            student_id: 学号
            course_id: 课程号

        Returns:
            int: 新记录 rowid

        Raises:
            ValueError: 重复选课
        """
        # 检查是否已选过
        sql = """SELECT id FROM student_courses
                 WHERE student_id = ? AND course_id = ?"""
        existing = self.db.execute_query(sql, (student_id, course_id))
        if existing:
            raise ValueError(f"学生 {student_id} 已选修课程 {course_id}")

        sql = """INSERT INTO student_courses (student_id, course_id)
                 VALUES (?, ?)"""
        result = self.db.execute_insert(sql, (student_id, course_id))
        logger.info(f"学生选课: {student_id} -> {course_id}")
        return result

    def unenroll_student(self, student_id: str, course_id: str) -> int:
        """
        取消学生选课

        Args:
            student_id: 学号
            course_id: 课程号

        Returns:
            int: 受影响行数
        """
        sql = """DELETE FROM student_courses
                 WHERE student_id = ? AND course_id = ?"""
        result = self.db.execute_update(sql, (student_id, course_id))
        logger.info(f"取消选课: {student_id} -> {course_id}")
        return result

    def get_enrolled_students(self, course_id: str) -> list:
        """
        获取某课程的所有选课学生

        Args:
            course_id: 课程号

        Returns:
            list[dict]: 选课学生列表
        """
        sql = """
            SELECT s.student_id, s.name, s.gender, s.class_name
            FROM students s
            INNER JOIN student_courses sc ON s.student_id = sc.student_id
            WHERE sc.course_id = ?
            ORDER BY s.student_id ASC
        """
        return self.db.execute_query(sql, (course_id,))

    def get_student_courses(self, student_id: str) -> list:
        """
        获取某学生的所有选课

        Args:
            student_id: 学号

        Returns:
            list[dict]: 选课课程列表
        """
        sql = """
            SELECT c.course_id, c.course_name, c.credits,
                   c.teacher, c.semester
            FROM courses c
            INNER JOIN student_courses sc ON c.course_id = sc.course_id
            WHERE sc.student_id = ?
            ORDER BY c.course_id ASC
        """
        return self.db.execute_query(sql, (student_id,))

    def batch_create(self, records: list) -> tuple:
        """
        批量创建课程记录

        Args:
            records: 课程信息字典列表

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

        logger.info(f"批量导入课程: 成功{success_count}, 失败{fail_count}")
        return success_count, fail_count, errors
