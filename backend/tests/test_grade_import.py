"""
============================================================
成绩导入预览与撤销功能测试 (Grade Import Tests)
============================================================
职责：
  - 测试正常导入（新增 + 更新）
  - 测试重复记录识别
  - 测试非法成绩格式错误
  - 测试撤销最近一批导入
  - 测试批次号生成和日志记录
============================================================
"""

import sys
import os
import tempfile
import shutil
import unittest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database.db_manager import DatabaseManager
from services.student_service import StudentService
from services.course_service import CourseService
from services.grade_service import GradeService
from services.grade_import_service import GradeImportService


class TestGradeImport(unittest.TestCase):
    """成绩导入预览与撤销测试用例"""

    def setUp(self):
        """初始化测试环境：临时数据库和基础数据"""
        self.temp_dir = tempfile.mkdtemp(prefix="grade_import_test_")
        self.db_path = os.path.join(self.temp_dir, "test_import.db")
        self.db = DatabaseManager(self.db_path)
        self.db.initialize()

        self.student_svc = StudentService(self.db)
        self.course_svc = CourseService(self.db)
        self.grade_svc = GradeService(self.db)
        self.import_svc = GradeImportService(self.db)

        self.student_svc.create({
            "student_id": "S001", "name": "张三",
            "gender": "男", "class_name": "计科1班"
        })
        self.student_svc.create({
            "student_id": "S002", "name": "李四",
            "gender": "女", "class_name": "计科1班"
        })
        self.course_svc.create({
            "course_id": "C001", "course_name": "高等数学",
            "credits": 4, "teacher": "王老师", "semester": "2024-1"
        })
        self.course_svc.create({
            "course_id": "C002", "course_name": "大学英语",
            "credits": 3, "teacher": "李老师", "semester": "2024-1"
        })

    def tearDown(self):
        """清理临时文件"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _write_csv(self, rows: list) -> str:
        """
        写入临时 CSV 文件

        Args:
            rows: CSV 数据行（包含表头）

        Returns:
            str: 临时文件路径
        """
        filepath = os.path.join(self.temp_dir, "test_grades.csv")
        import csv
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            for row in rows:
                writer.writerow(row)
        return filepath

    def test_normal_import_new_records(self):
        """测试正常导入：新增记录"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.5", "期末"],
            ["S002", "C001", "92.0", "期末"],
            ["S001", "C002", "78.0", "期中"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["total"], 3)
        self.assertEqual(preview["summary"]["new_count"], 3)
        self.assertEqual(preview["summary"]["update_count"], 0)
        self.assertEqual(preview["summary"]["error_count"], 0)
        self.assertEqual(preview["summary"]["duplicate_count"], 0)

        result = self.import_svc.confirm_import(preview)

        self.assertIn("batch_no", result)
        self.assertTrue(result["batch_no"].startswith("IMP"))
        self.assertEqual(result["new_count"], 3)
        self.assertEqual(result["update_count"], 0)

        grades = self.grade_svc.get_all()
        self.assertEqual(len(grades), 3)

        batch = self.import_svc.get_last_batch_info()
        self.assertIsNotNone(batch)
        self.assertEqual(batch["status"], "active")
        self.assertEqual(batch["new_count"], 3)

    def test_normal_import_update_records(self):
        """测试正常导入：更新已有成绩记录"""
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 80.0, "exam_type": "期末"
        })

        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "95.0", "期末"],
            ["S002", "C002", "88.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["new_count"], 1)
        self.assertEqual(preview["summary"]["update_count"], 1)

        update_rec = preview["update_records"][0]
        self.assertEqual(update_rec["old_score"], 80.0)
        self.assertEqual(update_rec["new_score"], 95.0)

        result = self.import_svc.confirm_import(preview)
        self.assertEqual(result["new_count"], 1)
        self.assertEqual(result["update_count"], 1)

        grades = self.grade_svc.get_all()
        s001_grade = [g for g in grades if g["student_id"] == "S001"][0]
        self.assertEqual(s001_grade["score"], 95.0)

    def test_duplicate_records_in_csv(self):
        """测试重复记录：同一CSV内学号+课程号+考试类型重复"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.0", "期末"],
            ["S001", "C001", "90.0", "期末"],
            ["S002", "C001", "78.0", "期末"],
            ["S002", "C001", "82.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["total"], 4)
        self.assertEqual(preview["summary"]["new_count"], 2)
        self.assertEqual(preview["summary"]["duplicate_count"], 2)

        dup_records = preview["duplicate_records"]
        self.assertEqual(len(dup_records), 2)
        self.assertEqual(dup_records[0]["first_row"], 2)
        self.assertEqual(dup_records[0]["row_number"], 3)

    def test_invalid_score_format(self):
        """测试非法成绩：非数字、超出范围、空值"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "abc", "期末"],
            ["S002", "C001", "105", "期末"],
            ["S001", "C002", "-5", "期末"],
            ["S002", "C002", "", "期末"],
            ["S001", "C001", "88", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["error_count"], 4)
        self.assertEqual(preview["summary"]["new_count"], 1)

        errors = preview["error_records"]
        self.assertEqual(len(errors), 4)

        error_msgs = [e["errors"][0] for e in errors]
        self.assertTrue(any("格式无效" in m for m in error_msgs))
        self.assertTrue(any("0-100" in m for m in error_msgs))
        self.assertTrue(any("不能为空" in m for m in error_msgs))

    def test_invalid_exam_type(self):
        """测试非法考试类型"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85", "月考"],
            ["S002", "C001", "90", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["error_count"], 1)
        self.assertIn("考试类型无效", preview["error_records"][0]["errors"][0])

    def test_missing_required_fields(self):
        """测试必填字段缺失"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["", "C001", "85", "期末"],
            ["S001", "", "90", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["error_count"], 2)
        self.assertTrue(
            any("学号不能为空" in e["errors"][0]
                for e in preview["error_records"])
        )

    def test_undo_inserted_records(self):
        """测试撤销：删除新增的成绩记录"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.0", "期末"],
            ["S002", "C001", "92.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.import_svc.confirm_import(preview)

        self.assertEqual(len(self.grade_svc.get_all()), 2)

        undo_result = self.import_svc.undo_last_batch()

        self.assertEqual(undo_result["deleted_count"], 2)
        self.assertEqual(undo_result["restored_count"], 0)
        self.assertEqual(len(self.grade_svc.get_all()), 0)

        batch = self.import_svc.get_last_batch_info()
        self.assertEqual(batch["status"], "undone")
        self.assertIsNotNone(batch["undone_at"])

    def test_undo_updated_records(self):
        """测试撤销：恢复被更新的成绩到原值"""
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 70.0, "exam_type": "期末"
        })

        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "95.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.import_svc.confirm_import(preview)

        grades = self.grade_svc.get_all()
        self.assertEqual(grades[0]["score"], 95.0)

        undo_result = self.import_svc.undo_last_batch()

        self.assertEqual(undo_result["deleted_count"], 0)
        self.assertEqual(undo_result["restored_count"], 1)

        grades = self.grade_svc.get_all()
        self.assertEqual(grades[0]["score"], 70.0)

    def test_undo_mixed_records(self):
        """测试撤销：混合新增和更新"""
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 70.0, "exam_type": "期末"
        })

        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "88.0", "期末"],
            ["S002", "C001", "92.0", "期末"],
            ["S001", "C002", "75.0", "期中"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        result = self.import_svc.confirm_import(preview)

        self.assertEqual(result["new_count"], 2)
        self.assertEqual(result["update_count"], 1)
        self.assertEqual(len(self.grade_svc.get_all()), 3)

        undo_result = self.import_svc.undo_last_batch()

        self.assertEqual(undo_result["deleted_count"], 2)
        self.assertEqual(undo_result["restored_count"], 1)
        self.assertEqual(len(self.grade_svc.get_all()), 1)

        remaining = self.grade_svc.get_all()[0]
        self.assertEqual(remaining["score"], 70.0)

    def test_undo_without_active_batch(self):
        """测试无活动批次时撤销应抛出异常"""
        with self.assertRaises(ValueError) as ctx:
            self.import_svc.undo_last_batch()
        self.assertIn("没有可撤销", str(ctx.exception))

    def test_undo_only_latest_active_batch(self):
        """测试撤销后不能再次撤销（状态为 undone）"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.import_svc.confirm_import(preview)
        self.import_svc.undo_last_batch()

        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()

    def test_has_undoable_batch(self):
        """测试检查是否有可撤销批次"""
        self.assertFalse(self.import_svc.has_undoable_batch())

        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.import_svc.confirm_import(preview)
        self.assertTrue(self.import_svc.has_undoable_batch())

        self.import_svc.undo_last_batch()
        self.assertFalse(self.import_svc.has_undoable_batch())

    def test_batch_no_generation(self):
        """测试批次号生成格式"""
        batch_no = self.import_svc._generate_batch_no()
        self.assertTrue(batch_no.startswith("IMP"))
        self.assertGreater(len(batch_no), 10)

    def test_import_logs_recorded(self):
        """测试导入操作记录了成绩变更日志"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.import_svc.confirm_import(preview)

        logs = self.grade_svc.get_grade_logs()
        operations = [log["operation"] for log in logs]
        self.assertIn("录入", operations)

    def test_undo_logs_recorded(self):
        """测试撤销操作记录了日志"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.import_svc.confirm_import(preview)
        self.import_svc.undo_last_batch()

        logs = self.grade_svc.get_grade_logs()
        operations = [log["operation"] for log in logs]
        self.assertIn("撤销", operations)

    def test_batch_list(self):
        """测试获取批次列表"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85.0", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.import_svc.confirm_import(preview)

        batches = self.import_svc.get_batch_list()
        self.assertEqual(len(batches), 1)
        self.assertEqual(batches[0]["filename"], "test_grades.csv")

    def test_empty_csv(self):
        """测试空 CSV 文件"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.assertEqual(preview["summary"]["total"], 0)

    def test_default_exam_type(self):
        """测试考试类型默认为期末"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "85", ""],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)
        self.assertEqual(preview["summary"]["new_count"], 1)
        self.assertEqual(preview["new_records"][0]["exam_type"], "期末")

    def test_nan_score_is_error(self):
        """回归测试：NaN 成绩归入格式错误，不能写入数据库"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "nan", "期末"],
            ["S002", "C001", "85", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["error_count"], 1)
        self.assertEqual(preview["summary"]["new_count"], 1)
        error_rec = preview["error_records"][0]
        self.assertTrue(
            any("有限数值" in e for e in error_rec["errors"]),
            f"NaN 应提示非有限数值，实际: {error_rec['errors']}"
        )

        result = self.import_svc.confirm_import(preview)
        self.assertEqual(result["new_count"], 1)
        grades = self.grade_svc.get_all()
        self.assertEqual(len(grades), 1)
        self.assertEqual(grades[0]["score"], 85.0)

    def test_inf_score_is_error(self):
        """回归测试：正无穷和负无穷成绩归入格式错误"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "inf", "期末"],
            ["S002", "C001", "-inf", "期末"],
            ["S001", "C002", "90", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["error_count"], 2)
        self.assertEqual(preview["summary"]["new_count"], 1)
        for err in preview["error_records"]:
            self.assertTrue(
                any("有限数值" in e for e in err["errors"]),
                f"无穷值应提示非有限数值，实际: {err['errors']}"
            )

        result = self.import_svc.confirm_import(preview)
        self.assertEqual(result["new_count"], 1)

    def test_overflow_score_is_error(self):
        """回归测试：溢出为无穷的超大数字归入格式错误"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "1e400", "期末"],
            ["S002", "C001", "1e309", "期末"],
            ["S001", "C002", "77", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["error_count"], 2)
        self.assertEqual(preview["summary"]["new_count"], 1)
        for err in preview["error_records"]:
            self.assertTrue(len(err["errors"]) > 0,
                            f"溢出值必须有错误信息，实际: {err['errors']}")

        result = self.import_svc.confirm_import(preview)
        self.assertEqual(result["new_count"], 1)
        grades = self.grade_svc.get_all()
        self.assertEqual(len(grades), 1)
        for g in grades:
            self.assertTrue(g["score"] == 77.0 or g["score"] == 77)

    def test_infinity_string_variations(self):
        """回归测试：各种无穷表示法（Infinity, infinity, INF）"""
        csv_rows = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "Infinity", "期末"],
            ["S002", "C001", "infinity", "期末"],
            ["S001", "C002", "INF", "期末"],
        ]
        filepath = self._write_csv(csv_rows)

        preview = self.import_svc.preview(filepath)

        self.assertEqual(preview["summary"]["new_count"], 0)
        self.assertEqual(preview["summary"]["error_count"], 3)
        for err in preview["error_records"]:
            self.assertTrue(
                any("有限数值" in e for e in err["errors"]),
                f"应识别为非有限数值，实际: {err['errors']}"
            )

    def test_consecutive_imports_unique_batch_no(self):
        """回归测试：同一秒内连续导入生成不同批次号"""
        batch_nos = []
        for i in range(5):
            csv_rows = [
                ["学号", "课程号", "成绩", "考试类型"],
                ["S001", "C001", str(70 + i), "期末"],
            ]
            filepath = self._write_csv(csv_rows)
            preview = self.import_svc.preview(filepath)
            result = self.import_svc.confirm_import(preview)
            batch_nos.append(result["batch_no"])

        self.assertEqual(len(batch_nos), 5)
        self.assertEqual(len(set(batch_nos)), 5,
                         f"批次号必须唯一，实际: {batch_nos}")
        for bn in batch_nos:
            self.assertTrue(bn.startswith("IMP"))
            self.assertGreater(len(bn), 17)

    def test_old_batch_superseded_after_new_import(self):
        """回归测试：新批次导入后旧批次变为 superseded，不可撤销"""
        csv_rows_a = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "70", "期末"],
        ]
        filepath_a = self._write_csv(csv_rows_a)
        preview_a = self.import_svc.preview(filepath_a)
        result_a = self.import_svc.confirm_import(preview_a)

        self.assertTrue(self.import_svc.has_undoable_batch())
        batch_a = self.import_svc.get_last_batch_info()
        self.assertEqual(batch_a["status"], "active")

        csv_rows_b = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S002", "C001", "85", "期末"],
        ]
        filepath_b = self._write_csv(csv_rows_b)
        preview_b = self.import_svc.preview(filepath_b)
        result_b = self.import_svc.confirm_import(preview_b)

        self.assertNotEqual(result_a["batch_no"], result_b["batch_no"])

        batches = self.import_svc.get_batch_list()
        batch_a_record = [b for b in batches
                          if b["batch_no"] == result_a["batch_no"]][0]
        batch_b_record = [b for b in batches
                          if b["batch_no"] == result_b["batch_no"]][0]
        self.assertEqual(batch_a_record["status"], "superseded")
        self.assertEqual(batch_b_record["status"], "active")

        self.assertTrue(self.import_svc.has_undoable_batch())

        undo_result = self.import_svc.undo_last_batch()
        self.assertEqual(undo_result["batch_no"], result_b["batch_no"])
        self.assertEqual(undo_result["deleted_count"], 1)

        self.assertFalse(self.import_svc.has_undoable_batch())

        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()

        grades = self.grade_svc.get_all()
        self.assertEqual(len(grades), 1)
        self.assertEqual(grades[0]["student_id"], "S001")

    def test_superseded_batch_not_undoable_even_if_was_active(self):
        """回归测试：被新批次取代的旧批次即使有新增记录也无法撤销"""
        csv_rows_a = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S001", "C001", "70", "期末"],
        ]
        filepath_a = self._write_csv(csv_rows_a)
        self.import_svc.confirm_import(
            self.import_svc.preview(filepath_a)
        )

        csv_rows_b = [
            ["学号", "课程号", "成绩", "考试类型"],
            ["S002", "C001", "95", "期末"],
            ["S001", "C002", "88", "期中"],
        ]
        filepath_b = self._write_csv(csv_rows_b)
        self.import_svc.confirm_import(
            self.import_svc.preview(filepath_b)
        )

        undo_result = self.import_svc.undo_last_batch()
        self.assertEqual(undo_result["deleted_count"], 2)

        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()

        grades = self.grade_svc.get_all()
        self.assertEqual(len(grades), 1)
        self.assertEqual(grades[0]["student_id"], "S001")


if __name__ == "__main__":
    unittest.main(verbosity=2)
