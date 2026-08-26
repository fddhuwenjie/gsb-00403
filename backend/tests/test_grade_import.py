"""
============================================================
成绩导入预览与撤销功能测试 (Grade Import Tests)
============================================================
覆盖场景：
  - 正常导入（预览分类 + 确认写入 grades 表 + 批次号 + 日志）
  - 重复记录（文件内重复 + 数据库已存在判定为更新）
  - 非法成绩 / 格式错误（非数字、超范围、缺字段、外键不存在等）
  - 撤销最近一批（删除新增、恢复更新、重复撤销报错、新批次锁定旧批次）
  - 预览阶段不写数据库
============================================================
"""

import sys
import os
import math
import tempfile
import shutil
import unittest

# 将 backend 目录加入搜索路径
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database.db_manager import DatabaseManager
from services.student_service import StudentService
from services.course_service import CourseService
from services.grade_service import GradeService
from services.log_service import LogService
from services.grade_import_service import GradeImportService


class GradeImportTestBase(unittest.TestCase):
    """测试基类：搭建临时数据库与基础学生/课程数据"""

    def setUp(self):
        """创建临时数据库并初始化表结构和基础数据"""
        self.temp_dir = tempfile.mkdtemp(prefix="grade_import_test_")
        self.db_path = os.path.join(self.temp_dir, "test_import.db")
        self.db = DatabaseManager(self.db_path)
        self.db.initialize()

        self.student_svc = StudentService(self.db)
        self.course_svc = CourseService(self.db)
        self.grade_svc = GradeService(self.db)
        self.log_svc = LogService(self.db)
        self.import_svc = GradeImportService(self.db, self.log_svc)

        # 基础数据：两名学生、两门课程
        self.student_svc.create({"student_id": "S001", "name": "张三"})
        self.student_svc.create({"student_id": "S002", "name": "李四"})
        self.course_svc.create({"course_id": "C001", "course_name": "高等数学"})
        self.course_svc.create({"course_id": "C002", "course_name": "大学英语"})

    def tearDown(self):
        """清理临时目录"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def write_csv(self, rows: list) -> str:
        """将数据行写入临时 CSV 文件（含表头），返回文件路径"""
        filepath = os.path.join(self.temp_dir, "grades.csv")
        with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
            f.write("学号,课程号,成绩,考试类型\n")
            for row in rows:
                f.write(",".join(str(c) for c in row) + "\n")
        return filepath

    def get_grade(self, student_id: str, course_id: str,
                  exam_type: str = "期末"):
        """按唯一键查询成绩记录，不存在返回 None"""
        rows = self.db.execute_query(
            """SELECT * FROM grades
               WHERE student_id = ? AND course_id = ? AND exam_type = ?""",
            (student_id, course_id, exam_type)
        )
        return rows[0] if rows else None

    def count_grades(self) -> int:
        """统计 grades 表当前记录总数"""
        return self.db.execute_query("SELECT COUNT(*) AS cnt FROM grades")[0]["cnt"]


class TestNormalImport(GradeImportTestBase):
    """正常导入场景"""

    def test_preview_classifies_new_and_update(self):
        """预览应正确区分新增与更新记录"""
        # 数据库中先存在一条 S001/C001/期末 = 80 的成绩
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 80, "exam_type": "期末"
        })

        path = self.write_csv([
            ("S001", "C001", 90, "期末"),   # 更新
            ("S001", "C002", 85, "期末"),   # 新增
            ("S002", "C001", 70, "期中"),   # 新增
        ])
        preview = self.import_svc.preview_csv(path)

        self.assertEqual(preview["total"], 3)
        self.assertEqual(len(preview["new_records"]), 2)
        self.assertEqual(len(preview["update_records"]), 1)
        self.assertEqual(len(preview["error_records"]), 0)
        self.assertEqual(len(preview["duplicate_records"]), 0)

        upd = preview["update_records"][0]
        self.assertEqual(upd["student_id"], "S001")
        self.assertEqual(upd["old_score"], 80)
        self.assertEqual(upd["new_score"], 90)

    def test_preview_does_not_write_db(self):
        """仅预览不确认时，数据库不应发生任何变化"""
        before = self.count_grades()
        path = self.write_csv([
            ("S001", "C001", 90, "期末"),
            ("S002", "C002", 70, "期中"),
        ])
        self.import_svc.preview_csv(path)

        self.assertEqual(self.count_grades(), before)
        self.assertIsNone(self.get_grade("S001", "C001"))
        # 不应产生批次记录
        batches = self.db.execute_query(
            "SELECT COUNT(*) AS cnt FROM grade_import_batches"
        )
        self.assertEqual(batches[0]["cnt"], 0)

    def test_commit_writes_grades_and_batch_log(self):
        """确认导入后成绩写入 grades 表，并生成批次号与操作日志"""
        path = self.write_csv([
            ("S001", "C001", 90, "期末"),
            ("S002", "C002", 70.5, "期中"),
        ])
        preview = self.import_svc.preview_csv(path)
        result = self.import_svc.commit_preview(preview)

        # 返回批次号且格式正确
        self.assertTrue(result["batch_no"].startswith("IMP"))
        self.assertEqual(result["new_count"], 2)
        self.assertEqual(result["update_count"], 0)

        # 成绩确实写入 grades 表（复用现有数据模型）
        g1 = self.get_grade("S001", "C001", "期末")
        g2 = self.get_grade("S002", "C002", "期中")
        self.assertIsNotNone(g1)
        self.assertEqual(g1["score"], 90)
        self.assertIsNotNone(g2)
        self.assertEqual(g2["score"], 70.5)

        # 批次主记录与明细
        batch = self.db.execute_query(
            "SELECT * FROM grade_import_batches WHERE batch_no = ?",
            (result["batch_no"],)
        )[0]
        self.assertEqual(batch["status"], "active")
        self.assertEqual(batch["new_count"], 2)
        items = self.db.execute_query(
            "SELECT COUNT(*) AS cnt FROM grade_import_items WHERE batch_no = ?",
            (result["batch_no"],)
        )
        self.assertEqual(items[0]["cnt"], 2)

        # 成绩变更日志（录入）与系统操作日志均已记录
        grade_logs = self.db.execute_query(
            "SELECT COUNT(*) AS cnt FROM grade_logs WHERE operation = '录入'"
        )
        self.assertEqual(grade_logs[0]["cnt"], 2)
        sys_logs = self.db.execute_query(
            "SELECT * FROM system_logs WHERE operation = '导入'"
        )
        self.assertEqual(len(sys_logs), 1)
        self.assertIn(result["batch_no"], sys_logs[0]["detail"])

    def test_commit_update_changes_score(self):
        """确认导入后更新类记录应覆盖原成绩并记录修改日志"""
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 80, "exam_type": "期末"
        })
        path = self.write_csv([("S001", "C001", 95, "期末")])
        preview = self.import_svc.preview_csv(path)
        self.import_svc.commit_preview(preview)

        grade = self.get_grade("S001", "C001")
        self.assertEqual(grade["score"], 95)
        mod_logs = self.db.execute_query(
            "SELECT COUNT(*) AS cnt FROM grade_logs WHERE operation = '修改'"
        )
        self.assertEqual(mod_logs[0]["cnt"], 1)


class TestDuplicateRecords(GradeImportTestBase):
    """重复记录场景"""

    def test_in_file_duplicates_are_flagged(self):
        """同一文件内重复键的后续行应标记为重复记录"""
        path = self.write_csv([
            ("S002", "C002", 70, "期末"),   # 第2行：新增
            ("S002", "C002", 75, "期末"),   # 第3行：与第2行重复
        ])
        preview = self.import_svc.preview_csv(path)

        self.assertEqual(len(preview["new_records"]), 1)
        self.assertEqual(len(preview["duplicate_records"]), 1)
        dup = preview["duplicate_records"][0]
        self.assertEqual(dup["line_no"], 3)
        self.assertIn("第 2 行", dup["reason"])

    def test_duplicates_not_committed(self):
        """重复记录不应写入数据库"""
        path = self.write_csv([
            ("S002", "C002", 70, "期末"),
            ("S002", "C002", 75, "期末"),
        ])
        preview = self.import_svc.preview_csv(path)
        result = self.import_svc.commit_preview(preview)

        self.assertEqual(result["new_count"], 1)
        self.assertEqual(result["duplicate_count"], 1)
        self.assertEqual(self.count_grades(), 1)
        grade = self.get_grade("S002", "C002")
        self.assertEqual(grade["score"], 70)  # 保留第一条

    def test_existing_db_grade_is_update_not_duplicate(self):
        """数据库已存在的同键成绩应归类为更新而非重复"""
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 60, "exam_type": "期末"
        })
        path = self.write_csv([
            ("S001", "C001", 88, "期末"),
        ])
        preview = self.import_svc.preview_csv(path)

        self.assertEqual(len(preview["update_records"]), 1)
        self.assertEqual(len(preview["new_records"]), 0)
        self.assertEqual(len(preview["duplicate_records"]), 0)


class TestInvalidRecords(GradeImportTestBase):
    """非法成绩与格式错误场景"""

    def test_format_errors_are_classified(self):
        """各类格式错误应进入错误分类并附带原因"""
        path = self.write_csv([
            ("S001", "C001", "abc", "期末"),   # 非数字
            ("S001", "C001", 150, "期末"),     # 超范围
            ("S001", "C001", -5, "期末"),      # 负数
            ("S999", "C001", 80, "期末"),      # 学号不存在
            ("S001", "C999", 80, "期末"),      # 课程号不存在
            ("S001", "C001", 80, "月考"),      # 非法考试类型
            ("", "C001", 80, "期末"),          # 学号为空
            ("S002", "C002", 60, "期末"),      # 唯一合法行
        ])
        preview = self.import_svc.preview_csv(path)

        self.assertEqual(len(preview["error_records"]), 7)
        self.assertEqual(len(preview["new_records"]), 1)

        reasons = " ".join(e["reason"] for e in preview["error_records"])
        self.assertIn("不是有效数字", reasons)
        self.assertIn("0-100", reasons)
        self.assertIn("不存在", reasons)
        self.assertIn("考试类型", reasons)
        self.assertIn("学号不能为空", reasons)

    def test_invalid_records_not_committed(self):
        """确认导入时只有合法记录写入，错误记录被跳过"""
        path = self.write_csv([
            ("S001", "C001", "bad", "期末"),
            ("S001", "C001", 101, "期末"),
            ("S002", "C002", 66, "期末"),
        ])
        preview = self.import_svc.preview_csv(path)
        result = self.import_svc.commit_preview(preview)

        self.assertEqual(result["new_count"], 1)
        self.assertEqual(result["error_count"], 2)
        self.assertEqual(self.count_grades(), 1)
        self.assertIsNotNone(self.get_grade("S002", "C002"))
        self.assertIsNone(self.get_grade("S001", "C001"))

    def test_commit_empty_preview_raises(self):
        """全部为错误记录时确认导入应抛出异常"""
        path = self.write_csv([
            ("S001", "C001", "bad", "期末"),
        ])
        preview = self.import_svc.preview_csv(path)
        with self.assertRaises(ValueError):
            self.import_svc.commit_preview(preview)

    def test_non_finite_scores_are_format_errors(self):
        """NaN、正负无穷等非有限数值必须归入格式错误"""
        path = self.write_csv([
            ("S001", "C001", "nan", "期末"),        # NaN
            ("S001", "C002", "NaN", "期末"),        # NaN 大写
            ("S002", "C001", "inf", "期末"),        # 正无穷
            ("S002", "C002", "-inf", "期末"),       # 负无穷
            ("S001", "C001", "infinity", "期中"),   # 无穷大的另一种写法
            ("S001", "C002", "1e999", "总评"),      # 溢出为正无穷
            ("S002", "C001", "-1e999", "期中"),     # 溢出为负无穷
        ])
        preview = self.import_svc.preview_csv(path)

        # 全部归入格式错误，没有任何可导入记录
        self.assertEqual(len(preview["error_records"]), 7)
        self.assertEqual(len(preview["new_records"]), 0)
        self.assertEqual(len(preview["update_records"]), 0)

        for err in preview["error_records"]:
            self.assertIn("有限数值", err["reason"])

    def test_non_finite_scores_not_committed(self):
        """非有限数值不能写入数据库，合法记录不受影响"""
        path = self.write_csv([
            ("S001", "C001", "nan", "期末"),        # 非有限，拒绝
            ("S001", "C002", "inf", "期末"),        # 非有限，拒绝
            ("S002", "C002", 66, "期末"),           # 合法，应写入
        ])
        preview = self.import_svc.preview_csv(path)
        result = self.import_svc.commit_preview(preview)

        self.assertEqual(result["new_count"], 1)
        self.assertEqual(result["error_count"], 2)
        self.assertEqual(self.count_grades(), 1)
        self.assertIsNone(self.get_grade("S001", "C001"))
        self.assertIsNone(self.get_grade("S001", "C002"))
        self.assertEqual(self.get_grade("S002", "C002")["score"], 66)

        # 数据库中不存在任何非有限分数
        rows = self.db.execute_query("SELECT score FROM grades")
        for row in rows:
            self.assertTrue(
                math.isfinite(row["score"]),
                f"数据库中存在非有限成绩: {row['score']}"
            )

    def test_non_finite_update_target_not_modified(self):
        """更新类记录成绩为非有限值时应被拦截，原成绩保持不变"""
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 80, "exam_type": "期末"
        })
        path = self.write_csv([
            ("S001", "C001", "nan", "期末"),
        ])
        preview = self.import_svc.preview_csv(path)

        self.assertEqual(len(preview["error_records"]), 1)
        self.assertEqual(len(preview["update_records"]), 0)
        # 原成绩不受影响
        self.assertEqual(self.get_grade("S001", "C001")["score"], 80)


class TestUndoImport(GradeImportTestBase):
    """撤销导入场景"""

    def test_undo_deletes_new_and_restores_update(self):
        """撤销应删除新增成绩、恢复更新前分数，并标记批次状态"""
        # 原有成绩 S001/C001/期末 = 80
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 80, "exam_type": "期末"
        })

        path = self.write_csv([
            ("S001", "C001", 90, "期末"),   # 更新
            ("S002", "C002", 70, "期末"),   # 新增
        ])
        preview = self.import_svc.preview_csv(path)
        result = self.import_svc.commit_preview(preview)
        batch_no = result["batch_no"]

        # 导入后状态
        self.assertEqual(self.get_grade("S001", "C001")["score"], 90)
        self.assertIsNotNone(self.get_grade("S002", "C002"))
        self.assertTrue(self.import_svc.can_undo())

        # 撤销
        undo_result = self.import_svc.undo_last_batch()
        self.assertEqual(undo_result["batch_no"], batch_no)
        self.assertEqual(undo_result["deleted_count"], 1)
        self.assertEqual(undo_result["restored_count"], 1)

        # 新增记录已删除，更新记录恢复为原分数
        self.assertIsNone(self.get_grade("S002", "C002"))
        self.assertEqual(self.get_grade("S001", "C001")["score"], 80)

        # 批次状态变为 undone，且记录了撤销日志
        self.assertFalse(self.import_svc.can_undo())
        batch = self.db.execute_query(
            "SELECT * FROM grade_import_batches WHERE batch_no = ?",
            (batch_no,)
        )[0]
        self.assertEqual(batch["status"], "undone")
        self.assertTrue(batch["undone_at"])
        undo_logs = self.db.execute_query(
            "SELECT COUNT(*) AS cnt FROM system_logs WHERE operation = '撤销'"
        )
        self.assertEqual(undo_logs[0]["cnt"], 1)

    def test_undo_without_batch_raises(self):
        """没有可撤销批次时应抛出异常"""
        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()

    def test_cannot_undo_twice(self):
        """同一批次不能重复撤销"""
        path = self.write_csv([("S001", "C001", 90, "期末")])
        preview = self.import_svc.preview_csv(path)
        self.import_svc.commit_preview(preview)

        self.import_svc.undo_last_batch()
        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()

    def test_new_import_locks_previous_batch(self):
        """下一次导入后，上一批次被锁定且不可撤销，撤销只影响最新批次"""
        # 第一批：新增 S001/C001 = 90
        path1 = self.write_csv([("S001", "C001", 90, "期末")])
        self.import_svc.commit_preview(self.import_svc.preview_csv(path1))

        # 第二批：新增 S002/C002 = 70
        path2 = self.write_csv([("S002", "C002", 70, "期末")])
        result2 = self.import_svc.commit_preview(self.import_svc.preview_csv(path2))

        # 历史批次应被锁定
        history = self.import_svc.get_batch_history()
        self.assertEqual(history[0]["batch_no"], result2["batch_no"])
        self.assertEqual(history[0]["status"], "active")
        self.assertEqual(history[1]["status"], "locked")

        # 撤销只作用于最新批次
        undo_result = self.import_svc.undo_last_batch()
        self.assertEqual(undo_result["batch_no"], result2["batch_no"])
        self.assertIsNone(self.get_grade("S002", "C002"))
        # 第一批的数据不受影响
        self.assertEqual(self.get_grade("S001", "C001")["score"], 90)

        # 锁定的批次无法再撤销
        self.assertFalse(self.import_svc.can_undo())
        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()


if __name__ == "__main__":
    unittest.main(verbosity=2)
