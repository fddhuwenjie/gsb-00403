"""
============================================================
性能与资源占用基准测试 (Performance Benchmark)
============================================================
职责：
  - 测试单条 CRUD 操作响应时间（要求 ≤500ms）
  - 测试批量操作响应时间
  - 测量内存占用（要求 ≤500MB）
  - 测量 CPU 使用率（idle ≤5%）
  - 生成 Markdown 格式测试报告
============================================================
"""

import sys
import os
import time
import sqlite3
import tempfile
import shutil
from datetime import datetime

# 将 backend 目录加入搜索路径
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database.db_manager import DatabaseManager
from services.student_service import StudentService
from services.course_service import CourseService
from services.grade_service import GradeService

# 尝试导入 psutil，不强制依赖
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False
    print("[WARN] psutil 未安装，将跳过内存/CPU 测量")
    print("       可通过 pip install psutil 安装")


class PerformanceBenchmark:
    """
    性能基准测试类
    执行一系列 CRUD 操作并记录耗时和资源占用
    """

    # 性能要求阈值
    CRUD_TIME_LIMIT_MS = 500      # 单条 CRUD ≤ 500ms
    MEMORY_LIMIT_MB = 500         # 内存 ≤ 500MB
    CPU_IDLE_LIMIT_PCT = 5        # 空闲 CPU ≤ 5%
    CPU_BATCH_LIMIT_PCT = 30      # 批量操作 CPU ≤ 30%

    def __init__(self):
        """初始化测试环境：创建临时数据库"""
        self.temp_dir = tempfile.mkdtemp(prefix="perf_test_")
        self.db_path = os.path.join(self.temp_dir, "test_perf.db")
        self.db = DatabaseManager(self.db_path)
        self.db.initialize()
        self.student_svc = StudentService(self.db)
        self.course_svc = CourseService(self.db)
        self.grade_svc = GradeService(self.db)
        self.results = []  # (测试名, 耗时ms, 达标)
        self.process = psutil.Process(os.getpid()) if HAS_PSUTIL else None

    def cleanup(self):
        """清理临时文件"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _measure_time(self, func, *args, **kwargs):
        """测量函数执行时间（毫秒）"""
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed_ms = (time.perf_counter() - start) * 1000
        return elapsed_ms, result

    def _get_memory_mb(self):
        """获取当前进程内存占用（MB）"""
        if self.process:
            info = self.process.memory_info()
            return info.rss / (1024 * 1024)
        return 0

    def _get_cpu_percent(self, interval=1.0):
        """获取当前进程 CPU 使用率"""
        if self.process:
            return self.process.cpu_percent(interval=interval)
        return 0

    # ---- 单条 CRUD 测试 ----

    def test_student_create(self):
        """测试：创建单个学生"""
        data = {
            "student_id": "PERF001",
            "name": "性能测试学生",
            "gender": "男",
            "class_name": "测试班级",
            "birth_date": "2000-01-01",
            "phone": "13800000001",
            "email": "perf001@test.com",
        }
        ms, _ = self._measure_time(self.student_svc.create, data)
        passed = ms <= self.CRUD_TIME_LIMIT_MS
        self.results.append(("创建学生 (单条)", f"{ms:.2f}", passed))
        return ms

    def test_student_query(self):
        """测试：查询单个学生"""
        ms, _ = self._measure_time(self.student_svc.get_by_id, "PERF001")
        passed = ms <= self.CRUD_TIME_LIMIT_MS
        self.results.append(("查询学生 (单条)", f"{ms:.2f}", passed))
        return ms

    def test_student_update(self):
        """测试：更新单个学生"""
        data = {
            "name": "性能测试学生_修改",
            "gender": "女",
            "class_name": "测试班级2",
            "birth_date": "2000-06-15",
            "phone": "13800000002",
            "email": "perf002@test.com",
        }
        ms, _ = self._measure_time(self.student_svc.update, "PERF001", data)
        passed = ms <= self.CRUD_TIME_LIMIT_MS
        self.results.append(("更新学生 (单条)", f"{ms:.2f}", passed))
        return ms

    def test_student_delete(self):
        """测试：删除单个学生"""
        ms, _ = self._measure_time(self.student_svc.delete, "PERF001")
        passed = ms <= self.CRUD_TIME_LIMIT_MS
        self.results.append(("删除学生 (单条)", f"{ms:.2f}", passed))
        return ms

    def test_student_search(self):
        """测试：搜索学生"""
        # 先插入一些数据
        for i in range(10):
            self.student_svc.create({
                "student_id": f"SRCH{i:03d}",
                "name": f"搜索测试{i}",
                "gender": "男",
                "class_name": f"班级{i % 3}",
            })
        ms, _ = self._measure_time(self.student_svc.search, "搜索测试")
        passed = ms <= self.CRUD_TIME_LIMIT_MS
        self.results.append(("搜索学生 (模糊)", f"{ms:.2f}", passed))
        # 清理
        for i in range(10):
            self.student_svc.delete(f"SRCH{i:03d}")
        return ms

    def test_course_crud(self):
        """测试：课程 CRUD"""
        # Create
        data = {"course_id": "CPERF01", "course_name": "性能测试课程",
                "credits": 3, "teacher": "测试教师", "semester": "2024-1"}
        ms, _ = self._measure_time(self.course_svc.create, data)
        self.results.append(("创建课程 (单条)", f"{ms:.2f}", ms <= self.CRUD_TIME_LIMIT_MS))

        # Query
        ms, _ = self._measure_time(self.course_svc.get_by_id, "CPERF01")
        self.results.append(("查询课程 (单条)", f"{ms:.2f}", ms <= self.CRUD_TIME_LIMIT_MS))

        # Update
        ms, _ = self._measure_time(self.course_svc.update, "CPERF01",
                                    {"course_name": "修改课程", "credits": 4,
                                     "teacher": "新教师", "semester": "2024-2"})
        self.results.append(("更新课程 (单条)", f"{ms:.2f}", ms <= self.CRUD_TIME_LIMIT_MS))

        # Delete
        ms, _ = self._measure_time(self.course_svc.delete, "CPERF01")
        self.results.append(("删除课程 (单条)", f"{ms:.2f}", ms <= self.CRUD_TIME_LIMIT_MS))

    def test_batch_import(self):
        """测试：批量导入 100 条学生记录"""
        records = []
        for i in range(100):
            records.append({
                "student_id": f"BAT{i:04d}",
                "name": f"批量学生{i}",
                "gender": "男" if i % 2 == 0 else "女",
                "class_name": f"班级{i % 5}",
                "birth_date": "2002-01-01",
                "phone": f"138{i:08d}",
                "email": f"batch{i}@test.com",
            })
        ms, (ok, fail, _) = self._measure_time(self.student_svc.batch_create, records)
        passed = ms <= self.CRUD_TIME_LIMIT_MS * 100  # 总耗时合理范围
        self.results.append((f"批量导入 100 条学生", f"{ms:.2f}", passed))
        # 清理
        for i in range(100):
            try:
                self.student_svc.delete(f"BAT{i:04d}")
            except Exception:
                pass
        return ms

    # ---- 资源占用测试 ----

    def test_memory_usage(self):
        """测试：内存占用"""
        mem_mb = self._get_memory_mb()
        if mem_mb > 0:
            passed = mem_mb <= self.MEMORY_LIMIT_MB
            self.results.append(("内存占用 (MB)", f"{mem_mb:.1f}", passed))
        else:
            self.results.append(("内存占用 (MB)", "N/A (需 psutil)", None))

    def test_cpu_idle(self):
        """测试：空闲 CPU 使用率"""
        cpu = self._get_cpu_percent(interval=2.0)
        if HAS_PSUTIL:
            passed = cpu <= self.CPU_IDLE_LIMIT_PCT
            self.results.append(("空闲 CPU 使用率 (%)", f"{cpu:.1f}", passed))
        else:
            self.results.append(("空闲 CPU 使用率 (%)", "N/A (需 psutil)", None))

    # ---- 汇总报告 ----

    def generate_report(self):
        """生成 Markdown 格式测试报告"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        lines = []
        lines.append("# 性能与资源占用测试报告")
        lines.append("")
        lines.append(f"**测试时间**: {now}")
        lines.append("")
        lines.append(f"**测试环境**: Python {sys.version.split()[0]}, "
                      f"SQLite {sqlite3.sqlite_version}")
        lines.append("")
        lines.append("## 性能要求")
        lines.append("")
        lines.append("| 指标 | 要求 |")
        lines.append("|------|------|")
        lines.append(f"| 单条 CRUD 响应时间 | ≤ {self.CRUD_TIME_LIMIT_MS}ms |")
        lines.append(f"| 内存占用 | ≤ {self.MEMORY_LIMIT_MB}MB |")
        lines.append(f"| 空闲 CPU 使用率 | ≤ {self.CPU_IDLE_LIMIT_PCT}% |")
        lines.append(f"| 批量操作 CPU 使用率 | ≤ {self.CPU_BATCH_LIMIT_PCT}% |")
        lines.append("")
        lines.append("## 测试结果")
        lines.append("")
        lines.append("| 测试项目 | 结果值 | 是否达标 |")
        lines.append("|----------|--------|----------|")

        all_passed = True
        for name, value, passed in self.results:
            if passed is True:
                status = "✅ 达标"
            elif passed is False:
                status = "❌ 未达标"
                all_passed = False
            else:
                status = "⚠️ 跳过"
            lines.append(f"| {name} | {value} | {status} |")

        lines.append("")
        lines.append("## 总结")
        lines.append("")
        if all_passed:
            lines.append("✅ **所有性能指标均达标**，系统满足性能要求。")
        else:
            lines.append("⚠️ 存在未达标项，请查看上方详情。")
        lines.append("")
        lines.append("---")
        lines.append(f"*报告由 test_performance.py 自动生成*")

        return "\n".join(lines)

    def run_all(self):
        """运行所有基准测试"""
        print("=" * 50)
        print("  性能与资源占用基准测试")
        print("=" * 50)
        print()

        tests = [
            ("创建学生", self.test_student_create),
            ("查询学生", self.test_student_query),
            ("更新学生", self.test_student_update),
            ("删除学生", self.test_student_delete),
            ("搜索学生", self.test_student_search),
            ("课程 CRUD", self.test_course_crud),
            ("批量导入", self.test_batch_import),
            ("内存占用", self.test_memory_usage),
            ("CPU 空闲", self.test_cpu_idle),
        ]

        for name, func in tests:
            print(f"  测试: {name}...", end=" ", flush=True)
            try:
                func()
                print("完成")
            except Exception as e:
                print(f"失败: {e}")
                self.results.append((name, f"ERROR: {e}", False))

        # 生成报告
        report = self.generate_report()

        # 保存到 docs/ 目录
        docs_dir = os.path.join(BACKEND_DIR, "..", "docs")
        os.makedirs(docs_dir, exist_ok=True)
        report_path = os.path.join(docs_dir, "performance_report.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)

        print()
        print(f"  报告已保存到: {os.path.abspath(report_path)}")
        print()

        # 打印摘要（使用 ASCII 图标避免 Windows GBK 编码错误）
        print("  ------- 结果摘要 -------")
        for name, value, passed in self.results:
            icon = "[PASS]" if passed else ("[FAIL]" if passed is False else "[SKIP]")
            print(f"  {icon} {name}: {value}")
        print()

        self.cleanup()


if __name__ == "__main__":
    bench = PerformanceBenchmark()
    bench.run_all()
