"""
============================================================
数据库管理器 (Database Manager)
============================================================
职责：
  - SQLite 数据库连接管理
  - 数据表初始化
  - 事务操作封装
  - 通用查询方法

数据表设计：
  - students: 学生基本信息表
  - courses: 课程信息表
  - student_courses: 选课关联表 (多对多)
  - grades: 成绩表 (唯一约束: student_id + course_id + exam_type)
  - grade_logs: 成绩修改日志表
  - system_logs: 系统操作日志表
============================================================
"""

import sqlite3
import os
import logging
from datetime import datetime
from contextlib import contextmanager

# 配置日志输出
logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    数据库管理器类
    负责 SQLite 数据库的连接、初始化和事务管理
    使用 WAL 模式提高并发性能
    """

    def __init__(self, db_path: str):
        """
        初始化数据库管理器

        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        # 确保数据库目录存在
        db_dir = os.path.dirname(db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        logger.info(f"数据库路径: {self.db_path}")

    def get_connection(self) -> sqlite3.Connection:
        """
        获取数据库连接
        每次返回新连接，启用 WAL 模式和外键约束

        Returns:
            sqlite3.Connection: 数据库连接对象
        """
        conn = sqlite3.connect(self.db_path)
        # 启用 WAL 模式，提高并发读写性能
        conn.execute("PRAGMA journal_mode=WAL")
        # 启用外键约束
        conn.execute("PRAGMA foreign_keys=ON")
        # 返回字典形式的行数据
        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def transaction(self):
        """
        事务上下文管理器
        自动提交或回滚事务，保证数据一致性

        Usage:
            with db_manager.transaction() as conn:
                conn.execute("INSERT INTO ...")
        """
        conn = self.get_connection()
        try:
            yield conn
            # 正常执行则提交事务
            conn.commit()
        except Exception as e:
            # 异常时回滚事务
            conn.rollback()
            logger.error(f"事务回滚: {e}")
            raise
        finally:
            conn.close()

    def execute_query(self, sql: str, params: tuple = ()) -> list:
        """
        执行查询SQL，返回结果列表

        Args:
            sql: SQL查询语句
            params: 查询参数元组

        Returns:
            list[dict]: 查询结果列表
        """
        conn = self.get_connection()
        try:
            cursor = conn.execute(sql, params)
            # 将 Row 对象转为字典列表
            results = [dict(row) for row in cursor.fetchall()]
            return results
        except Exception as e:
            logger.error(f"查询失败: {sql}, 错误: {e}")
            raise
        finally:
            conn.close()

    def execute_insert(self, sql: str, params: tuple = ()) -> int:
        """
        执行插入SQL，返回新插入行的ID

        Args:
            sql: INSERT SQL语句
            params: 插入参数元组

        Returns:
            int: 新插入行的 rowid
        """
        with self.transaction() as conn:
            cursor = conn.execute(sql, params)
            return cursor.lastrowid

    def execute_update(self, sql: str, params: tuple = ()) -> int:
        """
        执行更新/删除SQL，返回受影响行数

        Args:
            sql: UPDATE/DELETE SQL语句
            params: 参数元组

        Returns:
            int: 受影响的行数
        """
        with self.transaction() as conn:
            cursor = conn.execute(sql, params)
            return cursor.rowcount

    def initialize(self):
        """
        初始化数据库表结构
        包括6张表：students, courses, student_courses, grades, grade_logs, system_logs
        使用 IF NOT EXISTS 确保幂等性
        """
        with self.transaction() as conn:
            # ============ 学生表 ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id  TEXT    UNIQUE NOT NULL,   -- 学号 (唯一标识)
                    name        TEXT    NOT NULL,           -- 姓名
                    gender      TEXT    DEFAULT '男',       -- 性别
                    class_name  TEXT    DEFAULT '',         -- 班级
                    birth_date  TEXT    DEFAULT '',         -- 出生日期
                    phone       TEXT    DEFAULT '',         -- 联系电话
                    email       TEXT    DEFAULT '',         -- 电子邮箱
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime')),
                    updated_at  TEXT    DEFAULT (datetime('now', 'localtime'))
                )
            """)

            # ============ 课程表 ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS courses (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_id   TEXT    UNIQUE NOT NULL,   -- 课程号 (唯一标识)
                    course_name TEXT    NOT NULL,           -- 课程名称
                    credits     REAL    DEFAULT 0,          -- 学分
                    teacher     TEXT    DEFAULT '',         -- 授课教师
                    semester    TEXT    DEFAULT '',         -- 学期
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime')),
                    updated_at  TEXT    DEFAULT (datetime('now', 'localtime'))
                )
            """)

            # ============ 选课关联表 (多对多关系) ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS student_courses (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id  TEXT    NOT NULL,           -- 学号
                    course_id   TEXT    NOT NULL,           -- 课程号
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (student_id) REFERENCES students(student_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (course_id) REFERENCES courses(course_id)
                        ON DELETE CASCADE,
                    UNIQUE(student_id, course_id)           -- 同一学生不能重复选同一课程
                )
            """)

            # ============ 成绩表 ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS grades (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id  TEXT    NOT NULL,           -- 学号
                    course_id   TEXT    NOT NULL,           -- 课程号
                    score       REAL    DEFAULT 0,          -- 成绩分数
                    exam_type   TEXT    DEFAULT '期末',     -- 考试类型: 期中/期末/总评
                    is_valid    INTEGER DEFAULT 1,          -- 是否有效: 1=有效, 0=作废
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime')),
                    updated_at  TEXT    DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (student_id) REFERENCES students(student_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (course_id) REFERENCES courses(course_id)
                        ON DELETE CASCADE,
                    UNIQUE(student_id, course_id, exam_type) -- 一人一课一类型唯一
                )
            """)

            # ============ 成绩修改日志表 ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS grade_logs (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    grade_id    INTEGER,                    -- 关联成绩ID
                    student_id  TEXT    DEFAULT '',         -- 学号
                    course_id   TEXT    DEFAULT '',         -- 课程号
                    exam_type   TEXT    DEFAULT '',         -- 考试类型
                    old_score   REAL    DEFAULT 0,          -- 修改前分数
                    new_score   REAL    DEFAULT 0,          -- 修改后分数
                    operation   TEXT    DEFAULT '',         -- 操作: 录入/修改/作废/恢复
                    detail      TEXT    DEFAULT '',         -- 操作详情
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (grade_id) REFERENCES grades(id)
                        ON DELETE SET NULL
                )
            """)

            # ============ 导入批次表 ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS import_batches (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_no        TEXT    UNIQUE NOT NULL,  -- 批次号
                    filename        TEXT    DEFAULT '',       -- 导入文件名
                    total_records   INTEGER DEFAULT 0,        -- 总记录数
                    new_count       INTEGER DEFAULT 0,        -- 新增数
                    update_count    INTEGER DEFAULT 0,        -- 更新数
                    error_count     INTEGER DEFAULT 0,        -- 格式错误数
                    duplicate_count INTEGER DEFAULT 0,        -- 重复记录数
                    status          TEXT    DEFAULT 'active', -- active/undone
                    created_at      TEXT    DEFAULT (datetime('now', 'localtime')),
                    undone_at       TEXT                      -- 撤销时间
                )
            """)

            # ============ 导入批次明细表 ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS import_batch_items (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id    INTEGER NOT NULL,             -- 关联批次ID
                    grade_id    INTEGER,                      -- 关联成绩ID
                    operation   TEXT    NOT NULL,             -- insert/update
                    old_score   REAL,                         -- 更新前分数
                    student_id  TEXT    NOT NULL,             -- 学号
                    course_id   TEXT    NOT NULL,             -- 课程号
                    score       REAL,                         -- 成绩分数
                    exam_type   TEXT    DEFAULT '期末',       -- 考试类型
                    row_number  INTEGER,                      -- CSV行号
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (batch_id) REFERENCES import_batches(id)
                        ON DELETE CASCADE
                )
            """)

            # ============ 系统操作日志表 ============
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_logs (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    module      TEXT    DEFAULT '',         -- 模块: 学生管理/课程管理/成绩管理/系统
                    operation   TEXT    DEFAULT '',         -- 操作: 增加/删除/修改/查询/导入/导出/换肤
                    detail      TEXT    DEFAULT '',         -- 操作详情描述
                    created_at  TEXT    DEFAULT (datetime('now', 'localtime'))
                )
            """)

            # 创建常用索引以加速查询
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_students_name
                ON students(name)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_grades_student
                ON grades(student_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_grades_course
                ON grades(course_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_system_logs_module
                ON system_logs(module)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_system_logs_time
                ON system_logs(created_at)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_import_batches_status
                ON import_batches(status)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_import_batch_items_batch
                ON import_batch_items(batch_id)
            """)

            logger.info("数据库表结构初始化完成")

    def check_seed_data_exists(self) -> bool:
        """
        检查是否已存在种子数据
        通过查询学生表记录数来判断

        Returns:
            bool: 是否已有种子数据
        """
        result = self.execute_query("SELECT COUNT(*) as cnt FROM students")
        return result[0]['cnt'] > 0
