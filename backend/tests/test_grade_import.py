"""
============================================================
成绩导入预览与撤销测试 (Grade Import Preview & Undo Test)
============================================================
覆盖场景：
  - 正常导入（新增 + 更新，确认后写入数据库并生成批次日志）
  - 重复记录（文件内重复行被分类为重复且不导入）
  - 非法成绩（非数字 / 超范围成绩被分类为格式错误且不导入）
  - 撤销（删除本批新增、恢复本批更新；新导入后旧批次不可再撤销）

运行方式：
    cd backend && python -m unittest tests.test_grade_import -v
============================================================
"""

import csv
import os
import sys
import tempfile
import unittest

# 将 backend 目录加入搜索路径
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database.db_manager import DatabaseManager
from services.grade_service import GradeService
from services.grade_import_service import GradeImportService
from utils.export_utils import import_from_csv

# openpyxl 为可选依赖，缺失时跳过 Excel 回归用例
try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


class TestGradeImport(unittest.TestCase):
    """成绩导入预览与撤销功能测试"""

    def setUp(self):
        """每个用例使用独立的临时数据库，并预置学生/课程数据"""
        self.temp_dir = tempfile.mkdtemp(prefix="grade_import_test_")
        db_path = os.path.join(self.temp_dir, "test.db")
        self.db = DatabaseManager(db_path)
        self.db.initialize()
        self.grade_svc = GradeService(self.db)
        self.import_svc = GradeImportService(self.db, self.grade_svc)

        # 预置基础数据：2 名学生、2 门课程、1 条已有成绩
        self.db.execute_insert(
            "INSERT INTO students (student_id, name) VALUES (?, ?)",
            ("S001", "张三"))
        self.db.execute_insert(
            "INSERT INTO students (student_id, name) VALUES (?, ?)",
            ("S002", "李四"))
        self.db.execute_insert(
            "INSERT INTO courses (course_id, course_name) VALUES (?, ?)",
            ("C001", "数学"))
        self.db.execute_insert(
            "INSERT INTO courses (course_id, course_name) VALUES (?, ?)",
            ("C002", "英语"))
        self.grade_svc.create({
            "student_id": "S001", "course_id": "C001",
            "score": 80, "exam_type": "期末"
        })

    def tearDown(self):
        """清理临时数据库文件"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _write_csv(self, rows: list) -> str:
        """
        将数据行写入临时 CSV 文件

        Args:
            rows: 数据行列表（每行为 学号,课程号,成绩,考试类型）

        Returns:
            str: CSV 文件路径
        """
        path = os.path.join(self.temp_dir, "import.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["学号", "课程号", "成绩", "考试类型"])
            writer.writerows(rows)
        return path

    def _grade_count(self) -> int:
        """
        查询成绩表记录总数

        Returns:
            int: grades 表行数
        """
        return self.db.execute_query(
            "SELECT COUNT(*) AS cnt FROM grades")[0]["cnt"]

    def _get_score(self, student_id: str, course_id: str,
                   exam_type: str) -> float:
        """
        查询指定成绩分数

        Returns:
            float: 当前分数，记录不存在返回 None
        """
        rows = self.db.execute_query(
            "SELECT score FROM grades "
            "WHERE student_id=? AND course_id=? AND exam_type=?",
            (student_id, course_id, exam_type))
        return rows[0]["score"] if rows else None

    # --------------------------------------------------------
    # 场景 1：正常导入（新增 + 更新）
    # --------------------------------------------------------

    def test_normal_import(self):
        """正常导入：新增与更新分类正确，确认后写入并生成批次与日志"""
        path = self._write_csv([
            ["S001", "C001", "90", "期末"],   # 已存在 -> 更新
            ["S002", "C001", "85", "期末"],   # 新增
            ["S001", "C002", "70", "期中"],   # 新增
        ])
        analysis = self.import_svc.analyze_csv(path)

        # 确认前：数据库不应有任何变化
        self.assertEqual(len(analysis["new"]), 2)
        self.assertEqual(len(analysis["update"]), 1)
        self.assertEqual(len(analysis["error"]), 0)
        self.assertEqual(len(analysis["duplicate"]), 0)
        self.assertEqual(self._grade_count(), 1)
        self.assertEqual(self._get_score("S001", "C001", "期末"), 80)

        # 确认后写入
        result = self.import_svc.confirm_import(analysis, path)
        self.assertEqual(self._grade_count(), 3)
        self.assertEqual(self._get_score("S001", "C001", "期末"), 90)
        self.assertEqual(self._get_score("S002", "C001", "期末"), 85)

        # 批次号与操作日志
        batch = self.import_svc.get_active_batch()
        self.assertIsNotNone(batch)
        self.assertEqual(batch["batch_no"], result["batch_no"])
        logs = self.db.execute_query(
            "SELECT * FROM system_logs WHERE operation='导入' AND detail LIKE ?",
            (f"%{result['batch_no']}%",))
        self.assertEqual(len(logs), 1)

    # --------------------------------------------------------
    # 场景 2：重复记录
    # --------------------------------------------------------

    def test_duplicate_records(self):
        """重复记录：文件内重复行被识别且仅首行导入"""
        path = self._write_csv([
            ["S002", "C002", "88", "期末"],
            ["S002", "C002", "66", "期末"],   # 文件内重复
            ["S002", "C002", "77", "期末"],   # 文件内重复
        ])
        analysis = self.import_svc.analyze_csv(path)

        self.assertEqual(len(analysis["new"]), 1)
        self.assertEqual(len(analysis["duplicate"]), 2)

        self.import_svc.confirm_import(analysis, path)
        self.assertEqual(self._grade_count(), 2)
        # 仅首行生效
        self.assertEqual(self._get_score("S002", "C002", "期末"), 88)

    # --------------------------------------------------------
    # 场景 3：非法成绩
    # --------------------------------------------------------

    def test_invalid_score(self):
        """非法成绩：非数字与超范围成绩被分类为格式错误且不导入"""
        path = self._write_csv([
            ["S002", "C001", "abc", "期末"],   # 非数字
            ["S002", "C001", "150", "期中"],   # 超范围
            ["S002", "C002", "-5", "期末"],    # 负数
            ["S002", "C002", "92", "期末"],    # 正常
        ])
        analysis = self.import_svc.analyze_csv(path)

        self.assertEqual(len(analysis["error"]), 3)
        self.assertEqual(len(analysis["new"]), 1)

        self.import_svc.confirm_import(analysis, path)
        # 只有正常行入库
        self.assertEqual(self._grade_count(), 2)
        self.assertEqual(self._get_score("S002", "C002", "期末"), 92)
        self.assertIsNone(self._get_score("S002", "C001", "期末"))

    # --------------------------------------------------------
    # 场景 4：撤销
    # --------------------------------------------------------

    def test_undo_last_batch(self):
        """撤销：删除本批新增、恢复本批更新；再次撤销与新导入后均不可撤"""
        path = self._write_csv([
            ["S001", "C001", "95", "期末"],   # 更新 80 -> 95
            ["S002", "C001", "85", "期末"],   # 新增
        ])
        analysis = self.import_svc.analyze_csv(path)
        self.import_svc.confirm_import(analysis, path)
        self.assertEqual(self._grade_count(), 2)

        # 撤销最近一批
        result = self.import_svc.undo_last_batch()
        self.assertEqual(result["removed"], 1)
        self.assertEqual(result["restored"], 1)
        self.assertEqual(self._grade_count(), 1)
        self.assertEqual(self._get_score("S001", "C001", "期末"), 80)
        self.assertIsNone(self._get_score("S002", "C001", "期末"))

        # 已撤销的批次不能再次撤销
        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()

        # 新导入后，之前的批次不可再撤销（只能撤销最近一批）
        path1 = self._write_csv([["S002", "C001", "85", "期末"]])
        self.import_svc.confirm_import(
            self.import_svc.analyze_csv(path1), path1)
        first_batch = self.import_svc.get_active_batch()

        path2 = self._write_csv([["S002", "C002", "76", "期末"]])
        self.import_svc.confirm_import(
            self.import_svc.analyze_csv(path2), path2)
        second_batch = self.import_svc.get_active_batch()

        self.assertNotEqual(first_batch["batch_no"],
                            second_batch["batch_no"])
        # 撤销的是第二批，第一批随之过期
        self.import_svc.undo_last_batch()
        self.assertIsNone(self._get_score("S002", "C002", "期末"))
        self.assertEqual(self._get_score("S002", "C001", "期末"), 85)
        with self.assertRaises(ValueError):
            self.import_svc.undo_last_batch()


class TestGradeImportCompat(unittest.TestCase):
    """CSV 新流程与 Excel 原有导入能力的兼容性回归测试"""

    def setUp(self):
        """每个用例使用独立的临时数据库，并预置学生/课程数据"""
        self.temp_dir = tempfile.mkdtemp(prefix="grade_import_compat_")
        db_path = os.path.join(self.temp_dir, "test.db")
        self.db = DatabaseManager(db_path)
        self.db.initialize()
        self.grade_svc = GradeService(self.db)
        self.import_svc = GradeImportService(self.db, self.grade_svc)

        self.db.execute_insert(
            "INSERT INTO students (student_id, name) VALUES (?, ?)",
            ("S001", "张三"))
        self.db.execute_insert(
            "INSERT INTO students (student_id, name) VALUES (?, ?)",
            ("S002", "李四"))
        self.db.execute_insert(
            "INSERT INTO courses (course_id, course_name) VALUES (?, ?)",
            ("C001", "数学"))

    def tearDown(self):
        """清理临时数据库文件"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _write_csv(self, rows: list) -> str:
        """
        将数据行写入临时 CSV 文件

        Args:
            rows: 数据行列表

        Returns:
            str: CSV 文件路径
        """
        path = os.path.join(self.temp_dir, "import.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["学号", "课程号", "成绩", "考试类型"])
            writer.writerows(rows)
        return path

    def _write_xlsx(self, rows: list) -> str:
        """
        将数据行写入临时 Excel 文件（需 openpyxl）

        Args:
            rows: 数据行列表

        Returns:
            str: Excel 文件路径
        """
        path = os.path.join(self.temp_dir, "import.xlsx")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["学号", "课程号", "成绩", "考试类型"])
        for row in rows:
            ws.append(row)
        wb.save(path)
        return path

    def _grade_count(self) -> int:
        """
        查询成绩表记录总数

        Returns:
            int: grades 表行数
        """
        return self.db.execute_query(
            "SELECT COUNT(*) AS cnt FROM grades")[0]["cnt"]

    def test_csv_parse_compat(self):
        """CSV 兼容：新流程解析结果与原有 import_from_csv 工具保持一致"""
        rows = [["S001", "C001", "90", "期末"],
                ["S002", "C001", "85", ""]]
        path = self._write_csv(rows)

        # 原有工具解析
        legacy = import_from_csv(
            path, GradeImportService.CSV_HEADERS)
        # 新流程解析
        analysis = self.import_svc.analyze_csv(path)

        self.assertEqual(len(legacy), 2)
        self.assertEqual(len(analysis["new"]), 2)
        self.assertEqual(len(analysis["error"]), 0)
        # 两种方式读出的学号/成绩一致；空考试类型均按期末处理
        self.assertEqual(legacy[0]["student_id"],
                         analysis["new"][0]["student_id"])
        self.assertEqual(float(legacy[0]["score"]),
                         analysis["new"][0]["score"])
        self.assertEqual(analysis["new"][1]["exam_type"], "期末")

    @unittest.skipUnless(HAS_OPENPYXL, "未安装 openpyxl，跳过 Excel 回归测试")
    def test_excel_legacy_import(self):
        """Excel 兼容：沿用原有解析直接导入，行为与旧版一致且不产生批次"""
        path = self._write_xlsx([
            ["S001", "C001", 90, "期末"],
            ["S002", "C001", 85, "期中"],
            ["S002", "C001", 85, "期中"],   # 重复 -> 旧行为：计为失败
        ])
        success, fail, errors = self.import_svc.import_excel_legacy(path)

        self.assertEqual(success, 2)
        self.assertEqual(fail, 1)
        self.assertEqual(len(errors), 1)
        self.assertEqual(self._grade_count(), 2)

        # 原入口语义：已存在的记录再次导入会报错而非覆盖
        success2, fail2, _ = self.import_svc.import_excel_legacy(path)
        self.assertEqual(success2, 0)
        self.assertEqual(fail2, 3)

        # Excel 直接导入不生成可撤销批次
        self.assertIsNone(self.import_svc.get_active_batch())

        # 写入了系统操作日志
        logs = self.db.execute_query(
            "SELECT * FROM system_logs WHERE operation='导入' "
            "AND detail LIKE '%Excel直接导入%'")
        self.assertTrue(len(logs) >= 1)

    @unittest.skipUnless(HAS_OPENPYXL, "未安装 openpyxl，跳过 Excel 回归测试")
    def test_csv_and_excel_coexist(self):
        """混合兼容：CSV 批次导入与 Excel 直接导入可先后执行互不影响"""
        csv_path = self._write_csv([["S001", "C001", "90", "期末"]])
        analysis = self.import_svc.analyze_csv(csv_path)
        self.import_svc.confirm_import(analysis, csv_path)
        self.assertIsNotNone(self.import_svc.get_active_batch())

        xlsx_path = self._write_xlsx([["S002", "C001", "85", "期中"]])
        success, fail, _ = self.import_svc.import_excel_legacy(xlsx_path)
        self.assertEqual((success, fail), (1, 0))
        self.assertEqual(self._grade_count(), 2)

        # CSV 批次仍可正常撤销，Excel 导入的记录不受影响
        self.import_svc.undo_last_batch()
        self.assertEqual(self._grade_count(), 1)
        rows = self.db.execute_query(
            "SELECT * FROM grades WHERE student_id='S002'")
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
