"""
============================================================
学生服务层 (Student Service)
============================================================
职责：
  - 学生信息的 CRUD 操作
  - 学号自动生成（基于年份+自增序号）
  - 学号唯一性校验
  - 按条件搜索学生
============================================================
"""

import logging
from datetime import datetime
from database.db_manager import DatabaseManager
from utils.validators import validate_email, validate_phone

logger = logging.getLogger(__name__)


class StudentService:
    """
    学生信息服务类
    封装所有学生相关的数据库操作
    """

    def __init__(self, db_manager: DatabaseManager):
        """
        初始化学生服务

        Args:
            db_manager: 数据库管理器实例
        """
        self.db = db_manager

    def get_all(self) -> list:
        """
        获取所有学生信息

        Returns:
            list[dict]: 学生信息列表
        """
        sql = """
            SELECT id, student_id, name, gender, class_name,
                   birth_date, phone, email, created_at, updated_at
            FROM students
            ORDER BY student_id ASC
        """
        return self.db.execute_query(sql)

    def get_by_id(self, student_id: str) -> dict:
        """
        根据学号查询学生

        Args:
            student_id: 学号

        Returns:
            dict: 学生信息，未找到则返回 None
        """
        sql = "SELECT * FROM students WHERE student_id = ?"
        results = self.db.execute_query(sql, (student_id,))
        return results[0] if results else None

    def search(self, keyword: str) -> list:
        """
        搜索学生（支持按学号、姓名、班级模糊搜索）

        Args:
            keyword: 搜索关键词

        Returns:
            list[dict]: 匹配的学生列表
        """
        sql = """
            SELECT id, student_id, name, gender, class_name,
                   birth_date, phone, email, created_at, updated_at
            FROM students
            WHERE student_id LIKE ? OR name LIKE ? OR class_name LIKE ?
            ORDER BY student_id ASC
        """
        pattern = f"%{keyword}%"
        return self.db.execute_query(sql, (pattern, pattern, pattern))

    def create(self, data: dict) -> int:
        """
        创建新学生记录

        Args:
            data: 学生信息字典，包含 student_id, name, gender 等字段

        Returns:
            int: 新记录的 rowid

        Raises:
            ValueError: 学号重复或必填字段为空
        """
        # 校验学号唯一性
        if self.get_by_id(data.get("student_id", "")):
            raise ValueError(f"学号 {data['student_id']} 已存在，请勿重复录入")

        # 校验必填字段
        if not data.get("student_id") or not data.get("name"):
            raise ValueError("学号和姓名为必填项")

        # 校验手机号格式（后端双重校验）
        phone_valid, phone_err = validate_phone(data.get("phone", ""))
        if not phone_valid:
            raise ValueError(phone_err)

        # 校验邮箱格式（后端双重校验）
        email_valid, email_err = validate_email(data.get("email", ""))
        if not email_valid:
            raise ValueError(email_err)

        sql = """
            INSERT INTO students (student_id, name, gender, class_name,
                                  birth_date, phone, email)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            data["student_id"],
            data["name"],
            data.get("gender", "男"),
            data.get("class_name", ""),
            data.get("birth_date", ""),
            data.get("phone", ""),
            data.get("email", ""),
        )
        result = self.db.execute_insert(sql, params)
        logger.info(f"创建学生: {data['student_id']} - {data['name']}")
        return result

    def update(self, student_id: str, data: dict) -> int:
        """
        更新学生信息

        Args:
            student_id: 要更新的学号
            data: 更新的字段字典

        Returns:
            int: 受影响行数
        """
        # 校验手机号格式（后端双重校验）
        phone_valid, phone_err = validate_phone(data.get("phone", ""))
        if not phone_valid:
            raise ValueError(phone_err)

        # 校验邮箱格式（后端双重校验）
        email_valid, email_err = validate_email(data.get("email", ""))
        if not email_valid:
            raise ValueError(email_err)

        sql = """
            UPDATE students SET
                name = ?, gender = ?, class_name = ?,
                birth_date = ?, phone = ?, email = ?,
                updated_at = datetime('now', 'localtime')
            WHERE student_id = ?
        """
        params = (
            data.get("name", ""),
            data.get("gender", "男"),
            data.get("class_name", ""),
            data.get("birth_date", ""),
            data.get("phone", ""),
            data.get("email", ""),
            student_id,
        )
        result = self.db.execute_update(sql, params)
        logger.info(f"更新学生: {student_id}")
        return result

    def delete(self, student_id: str) -> int:
        """
        删除学生记录（级联删除关联的选课和成绩）

        Args:
            student_id: 要删除的学号

        Returns:
            int: 受影响行数
        """
        sql = "DELETE FROM students WHERE student_id = ?"
        result = self.db.execute_update(sql, (student_id,))
        logger.info(f"删除学生: {student_id}")
        return result

    def generate_student_id(self) -> str:
        """
        自动生成学号
        格式: 当前年份 + 3位自增序号，如 2024001

        Returns:
            str: 生成的学号
        """
        year = datetime.now().strftime("%Y")
        # 查询当前年份最大学号
        sql = """
            SELECT student_id FROM students
            WHERE student_id LIKE ?
            ORDER BY student_id DESC LIMIT 1
        """
        results = self.db.execute_query(sql, (f"{year}%",))

        if results:
            # 提取序号并递增
            last_id = results[0]["student_id"]
            seq = int(last_id[4:]) + 1
        else:
            # 当年第一个学号
            seq = 1

        # 格式化为3位序号（不足前补零）
        new_id = f"{year}{seq:03d}"
        return new_id

    def batch_create(self, records: list) -> tuple:
        """
        批量创建学生记录

        Args:
            records: 学生信息字典列表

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

        logger.info(f"批量导入学生: 成功{success_count}, 失败{fail_count}")
        return success_count, fail_count, errors
