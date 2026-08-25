"""
============================================================
成绩导入预览与撤销测试 (Grade Import Preview & Undo Tests)
============================================================
职责：
  - 验证正常导入（新增/更新）预览与写库
  - 验证重复记录（文件内重复）识别
  - 验证非法成绩与不存在学号/课程的错误识别
  - 验证撤销最近一批导入的回滚正确性

运行方式：
  pytest backend/tests/test_grade_import.py -v
============================================================
"""

import sys
import os
import tempfile
import shutil

import pytest

# 将 backend 目录加入搜索路径
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database.db_manager import DatabaseManager
from services.student_service import StudentService
from services.course_service import CourseService
from services.grade_service import GradeService
from services.grade_import_service import GradeImportService
from utils.export_utils import import_from_csv


@pytest.fixture
def env():
    """构建临时数据库与服务，预置学生和课程数据"""
    temp_dir = tempfile.mkdtemp(prefix="import_test_")
    db_path = os.path.join(temp_dir, "test.db")
    db = DatabaseManager(db_path)
    db.initialize()

    student_svc = StudentService(db)
    course_svc = CourseService(db)
    grade_svc = GradeService(db)
    import_svc = GradeImportService(db, grade_svc)

    # 预置两名学生和两门课程（满足成绩外键约束）
    student_svc.create({"student_id": "S001", "name": "张三"})
    student_svc.create({"student_id": "S002", "name": "李四"})
    course_svc.create({"course_id": "C001", "course_name": "高等数学"})
    course_svc.create({"course_id": "C002", "course_name": "线性代数"})

    yield {
        "db": db,
        "grade_svc": grade_svc,
        "import_svc": import_svc,
    }
    shutil.rmtree(temp_dir, ignore_errors=True)


def _rec(student_id, course_id, score, exam_type="期末"):
    """构造一条导入记录字典"""
    return {"student_id": student_id, "course_id": course_id,
            "score": score, "exam_type": exam_type}


# ---------------------------------------------------------------------------
# 场景一：正常导入（新增 + 更新）
# ---------------------------------------------------------------------------

def test_normal_import_insert(env):
    """正常导入应识别为新增并成功写库"""
    svc = env["import_svc"]
    preview = svc.preview([_rec("S001", "C001", "88"),
                           _rec("S002", "C002", "72")])

    assert len(preview["new"]) == 2
    assert len(preview["update"]) == 0
    assert len(preview["error"]) == 0
    assert len(preview["duplicate"]) == 0

    result = svc.commit(preview, "test.csv")
    assert result["insert_count"] == 2
    assert result["batch_no"].startswith("IMP")

    grades = env["grade_svc"].get_all()
    assert len(grades) == 2
    scores = {g["student_id"]: g["score"] for g in grades}
    assert scores["S001"] == 88
    assert scores["S002"] == 72


def test_normal_import_update(env):
    """对已存在成绩再次导入应识别为更新并覆盖分数"""
    svc = env["import_svc"]
    # 先写入一条
    svc.commit(svc.preview([_rec("S001", "C001", "60")]))

    # 同一 (学号,课程,类型) 再导入，视为更新
    preview = svc.preview([_rec("S001", "C001", "95")])
    assert len(preview["new"]) == 0
    assert len(preview["update"]) == 1
    assert preview["update"][0]["old_score"] == 60

    result = svc.commit(preview)
    assert result["update_count"] == 1

    grades = env["grade_svc"].get_all()
    assert len(grades) == 1  # 未新增，仅更新
    assert grades[0]["score"] == 95


# ---------------------------------------------------------------------------
# 场景二：重复记录（文件内重复）
# ---------------------------------------------------------------------------

def test_duplicate_records(env):
    """文件内相同学号/课程/考试类型应归入重复类，不重复写库"""
    svc = env["import_svc"]
    preview = svc.preview([
        _rec("S001", "C001", "80"),
        _rec("S001", "C001", "90"),  # 与上一条重复
    ])

    assert len(preview["new"]) == 1
    assert len(preview["duplicate"]) == 1
    assert "重复" in preview["duplicate"][0]["reason"]

    svc.commit(preview)
    grades = env["grade_svc"].get_all()
    assert len(grades) == 1
    assert grades[0]["score"] == 80  # 仅写入首条


# ---------------------------------------------------------------------------
# 场景三：非法成绩 / 非法数据
# ---------------------------------------------------------------------------

def test_invalid_score_out_of_range(env):
    """超出 0-100 的分数应判为错误"""
    svc = env["import_svc"]
    preview = svc.preview([_rec("S001", "C001", "150")])
    assert len(preview["error"]) == 1
    assert "范围" in preview["error"][0]["reason"]


def test_invalid_score_not_number(env):
    """非数字分数应判为错误"""
    svc = env["import_svc"]
    preview = svc.preview([_rec("S001", "C001", "abc")])
    assert len(preview["error"]) == 1
    assert "有效数字" in preview["error"][0]["reason"]


def test_invalid_missing_student(env):
    """不存在的学号应判为错误"""
    svc = env["import_svc"]
    preview = svc.preview([_rec("S999", "C001", "80")])
    assert len(preview["error"]) == 1
    assert "不存在" in preview["error"][0]["reason"]


def test_invalid_exam_type(env):
    """非法考试类型应判为错误"""
    svc = env["import_svc"]
    preview = svc.preview([_rec("S001", "C001", "80", "小测")])
    assert len(preview["error"]) == 1
    assert "考试类型" in preview["error"][0]["reason"]


def test_error_records_not_written(env):
    """错误记录不应写入数据库，合法记录正常写入"""
    svc = env["import_svc"]
    preview = svc.preview([
        _rec("S001", "C001", "80"),      # 合法
        _rec("S001", "C002", "999"),     # 非法分数
    ])
    svc.commit(preview)
    grades = env["grade_svc"].get_all()
    assert len(grades) == 1


# ---------------------------------------------------------------------------
# 场景四：撤销最近一批
# ---------------------------------------------------------------------------

def test_undo_insert(env):
    """撤销后新增的成绩应被删除"""
    svc = env["import_svc"]
    svc.commit(svc.preview([_rec("S001", "C001", "80"),
                            _rec("S002", "C002", "70")]))
    assert len(env["grade_svc"].get_all()) == 2
    assert svc.can_undo() is True

    result = svc.undo_last_batch()
    assert result["undo_insert"] == 2
    assert len(env["grade_svc"].get_all()) == 0
    # 撤销后该批次不再可撤销
    assert svc.can_undo() is False


def test_undo_restores_updated_score(env):
    """撤销更新批次应把成绩还原为旧分数"""
    svc = env["import_svc"]
    svc.commit(svc.preview([_rec("S001", "C001", "60")]))
    # 第二批更新分数
    svc.commit(svc.preview([_rec("S001", "C001", "95")]))
    assert env["grade_svc"].get_all()[0]["score"] == 95

    # 撤销最近一批（更新批），应还原为 60
    svc.undo_last_batch()
    grades = env["grade_svc"].get_all()
    assert len(grades) == 1
    assert grades[0]["score"] == 60


def test_undo_only_last_batch(env):
    """连续两批导入，撤销只影响最近一批"""
    svc = env["import_svc"]
    svc.commit(svc.preview([_rec("S001", "C001", "80")]))   # 批次1
    svc.commit(svc.preview([_rec("S002", "C002", "70")]))   # 批次2

    svc.undo_last_batch()  # 撤销批次2
    grades = env["grade_svc"].get_all()
    assert len(grades) == 1
    assert grades[0]["student_id"] == "S001"


def test_undo_without_batch_raises(env):
    """无批次时撤销应抛出异常"""
    svc = env["import_svc"]
    with pytest.raises(ValueError):
        svc.undo_last_batch()


def test_batch_and_logs_recorded(env):
    """每批导入应生成批次记录和系统日志"""
    svc = env["import_svc"]
    result = svc.commit(svc.preview([_rec("S001", "C001", "80")]), "grades.csv")

    batches = env["db"].execute_query("SELECT * FROM import_batches")
    assert len(batches) == 1
    assert batches[0]["batch_no"] == result["batch_no"]
    assert batches[0]["source_file"] == "grades.csv"

    logs = env["db"].execute_query(
        "SELECT * FROM system_logs WHERE operation = '导入'"
    )
    assert len(logs) == 1

    # 成绩变更日志也应记录
    grade_logs = env["db"].execute_query("SELECT * FROM grade_logs")
    assert len(grade_logs) == 1


# ---------------------------------------------------------------------------
# 场景五：边界校验（空批次 / 非有限成绩 / 旧批次归档）
# ---------------------------------------------------------------------------

def test_commit_empty_preview_raises(env):
    """预览中没有任何新增或更新时应拒绝提交且不创建批次"""
    svc = env["import_svc"]
    # 全部为错误记录，无可写入内容
    preview = svc.preview([_rec("S999", "C001", "80")])
    assert len(preview["new"]) == 0 and len(preview["update"]) == 0

    with pytest.raises(ValueError):
        svc.commit(preview)

    # 未创建任何批次
    batches = env["db"].execute_query("SELECT * FROM import_batches")
    assert len(batches) == 0


def test_reject_nan_score(env):
    """NaN 成绩应判为错误"""
    svc = env["import_svc"]
    preview = svc.preview([_rec("S001", "C001", "nan")])
    assert len(preview["error"]) == 1
    assert "有限" in preview["error"][0]["reason"]


def test_reject_infinity_score(env):
    """正/负无穷成绩应判为错误"""
    svc = env["import_svc"]
    preview = svc.preview([
        _rec("S001", "C001", "inf"),
        _rec("S002", "C002", "-inf"),
    ])
    assert len(preview["error"]) == 2
    for it in preview["error"]:
        assert "有限" in it["reason"]


def test_new_batch_archives_previous(env):
    """新批次生成后旧批次应被归档，只能撤销最近一次导入"""
    svc = env["import_svc"]
    r1 = svc.commit(svc.preview([_rec("S001", "C001", "80")]))  # 批次1
    r2 = svc.commit(svc.preview([_rec("S002", "C002", "70")]))  # 批次2

    # 最近可撤销批次应为批次2
    last = svc.get_last_batch()
    assert last["batch_no"] == r2["batch_no"]

    # 批次1已归档，不再可撤销
    batch1 = env["db"].execute_query(
        "SELECT status FROM import_batches WHERE batch_no = ?", (r1["batch_no"],)
    )[0]
    assert batch1["status"] == "已归档"

    # 撤销一次后，批次1仍不可撤销（已归档），can_undo 为 False
    svc.undo_last_batch()
    assert svc.can_undo() is False
    # 批次1的成绩仍在，未被此前撤销影响
    grades = env["grade_svc"].get_all()
    assert len(grades) == 1
    assert grades[0]["student_id"] == "S001"


# ---------------------------------------------------------------------------
# 场景六：真实 CSV 文件解析
# ---------------------------------------------------------------------------

def test_import_real_csv_file(env, tmp_path):
    """从真实 CSV 文件解析并完成预览与写库"""
    svc = env["import_svc"]
    csv_file = tmp_path / "grades.csv"
    csv_file.write_text(
        "学号,课程号,成绩,考试类型\n"
        "S001,C001,88,期末\n"
        "S002,C002,not_a_number,期末\n"   # 非法：非数字
        "S001,C002,95,期中\n",
        encoding="utf-8-sig",
    )

    headers = ["student_id", "course_id", "score", "exam_type"]
    records = import_from_csv(str(csv_file), headers)
    assert len(records) == 3

    preview = svc.preview(records)
    assert len(preview["new"]) == 2       # S001/C001, S001/C002
    assert len(preview["error"]) == 1     # 非数字成绩

    svc.commit(preview, str(csv_file))
    grades = env["grade_svc"].get_all()
    assert len(grades) == 2


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
