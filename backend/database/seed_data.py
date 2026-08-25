"""
============================================================
种子数据注入器 (Seed Data Injector)
============================================================
职责：
  - 在数据库初始化后注入示例数据
  - 防止空白界面，提升首次使用体验
  - 包含5名学生、4门课程、选课关系和部分成绩
============================================================
"""

import logging
from database.db_manager import DatabaseManager

# 日志记录器
logger = logging.getLogger(__name__)


def inject_seed_data(db_manager: DatabaseManager):
    """
    注入种子数据到数据库
    仅在数据库为空时执行，避免重复注入

    Args:
        db_manager: 数据库管理器实例
    """
    # 检查是否已有数据，避免重复注入
    if db_manager.check_seed_data_exists():
        logger.info("数据库已有数据，跳过种子数据注入")
        return

    logger.info("开始注入种子数据...")

    with db_manager.transaction() as conn:
        # ============ 插入学生数据 (5名学生) ============
        students = [
            ("2024001", "张伟",   "男", "计算机2401", "2005-03-15", "13800001001", "zhangwei@edu.cn"),
            ("2024002", "李娜",   "女", "计算机2401", "2005-07-22", "13800001002", "lina@edu.cn"),
            ("2024003", "王磊",   "男", "计算机2402", "2004-11-08", "13800001003", "wanglei@edu.cn"),
            ("2024004", "赵静",   "女", "计算机2402", "2005-01-30", "13800001004", "zhaojing@edu.cn"),
            ("2024005", "陈浩",   "男", "软件2401",   "2005-05-12", "13800001005", "chenhao@edu.cn"),
        ]
        conn.executemany(
            """INSERT INTO students (student_id, name, gender, class_name,
               birth_date, phone, email) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            students
        )
        logger.info(f"注入 {len(students)} 条学生数据")

        # ============ 插入课程数据 (4门课程) ============
        courses = [
            ("CS101", "高等数学",     4.0, "李教授",   "2024-2025第一学期"),
            ("CS102", "大学英语",     3.0, "王教授",   "2024-2025第一学期"),
            ("CS201", "数据结构",     3.5, "张教授",   "2024-2025第一学期"),
            ("CS202", "数据库原理",   3.0, "赵教授",   "2024-2025第二学期"),
        ]
        conn.executemany(
            """INSERT INTO courses (course_id, course_name, credits,
               teacher, semester) VALUES (?, ?, ?, ?, ?)""",
            courses
        )
        logger.info(f"注入 {len(courses)} 条课程数据")

        # ============ 插入选课关系 ============
        enrollments = [
            # 张伟选了3门课
            ("2024001", "CS101"), ("2024001", "CS102"), ("2024001", "CS201"),
            # 李娜选了3门课
            ("2024002", "CS101"), ("2024002", "CS102"), ("2024002", "CS201"),
            # 王磊选了2门课
            ("2024003", "CS101"), ("2024003", "CS201"),
            # 赵静选了3门课
            ("2024004", "CS101"), ("2024004", "CS102"), ("2024004", "CS202"),
            # 陈浩选了2门课
            ("2024005", "CS201"), ("2024005", "CS202"),
        ]
        conn.executemany(
            "INSERT INTO student_courses (student_id, course_id) VALUES (?, ?)",
            enrollments
        )
        logger.info(f"注入 {len(enrollments)} 条选课关系")

        # ============ 插入成绩数据 ============
        grades = [
            # 张伟的期末成绩
            ("2024001", "CS101", 92.0,  "期末"),
            ("2024001", "CS102", 85.5,  "期末"),
            ("2024001", "CS201", 88.0,  "期末"),
            # 李娜的期末成绩
            ("2024002", "CS101", 95.0,  "期末"),
            ("2024002", "CS102", 91.0,  "期末"),
            # 王磊的期中成绩
            ("2024003", "CS101", 78.0,  "期中"),
            ("2024003", "CS201", 82.5,  "期中"),
        ]
        conn.executemany(
            """INSERT INTO grades (student_id, course_id, score, exam_type)
               VALUES (?, ?, ?, ?)""",
            grades
        )
        logger.info(f"注入 {len(grades)} 条成绩数据")

        # ============ 插入系统日志 ============
        conn.execute(
            """INSERT INTO system_logs (module, operation, detail)
               VALUES ('系统', '初始化', '系统首次启动，注入种子数据')"""
        )

    logger.info("种子数据注入完成")
