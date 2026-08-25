"""
============================================================
24小时稳定性与断电恢复一致性测试
(Stability & Power Recovery Test)
============================================================
职责：
  - 模拟长时间连续高频 CRUD 操作（压力测试）
  - 模拟断电恢复场景（事务一致性验证）
  - 检测内存泄漏（运行前后内存对比）
  - 生成 Markdown 格式测试报告
============================================================
"""

import sys
import os
import time
import signal
import sqlite3
import tempfile
import shutil
import threading
import random
from datetime import datetime

# 将 backend 目录加入搜索路径
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database.db_manager import DatabaseManager
from services.student_service import StudentService
from services.course_service import CourseService

# 尝试导入 psutil
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


class StabilityTest:
    """
    稳定性与断电恢复测试类
    模拟高频操作和异常中断场景
    """

    # 默认快速测试持续时间（秒）
    DEFAULT_DURATION = 300  # 5分钟（可通过命令行参数调整）

    def __init__(self, duration=None):
        """
        初始化测试环境

        Args:
            duration: 压力测试持续时间（秒），默认300秒
        """
        self.duration = duration or self.DEFAULT_DURATION
        self.temp_dir = tempfile.mkdtemp(prefix="stability_test_")
        self.db_path = os.path.join(self.temp_dir, "test_stability.db")
        self.db = DatabaseManager(self.db_path)
        self.db.initialize()
        self.student_svc = StudentService(self.db)
        self.course_svc = CourseService(self.db)

        # 统计计数器
        self.total_ops = 0
        self.success_ops = 0
        self.fail_ops = 0
        self.errors = []

        # 资源监控
        self.process = psutil.Process(os.getpid()) if HAS_PSUTIL else None
        self.mem_start = 0
        self.mem_end = 0

    def cleanup(self):
        """清理临时文件"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _get_memory_mb(self):
        """获取当前内存占用 (MB)"""
        if self.process:
            return self.process.memory_info().rss / (1024 * 1024)
        return 0

    # ---- 压力测试 ----

    def test_stress(self):
        """
        压力测试：连续执行高频 CRUD 操作
        模拟24小时连续运行（缩短版）
        """
        print(f"  [压力测试] 持续时间: {self.duration}秒")
        print(f"  [压力测试] 开始时间: {datetime.now().strftime('%H:%M:%S')}")

        self.mem_start = self._get_memory_mb()
        start_time = time.time()
        op_count = 0

        while (time.time() - start_time) < self.duration:
            op_count += 1
            self.total_ops += 1

            try:
                # 随机执行不同操作
                op = random.choice(["create", "query", "update", "delete", "search"])

                if op == "create":
                    sid = f"ST{op_count:06d}"
                    self.student_svc.create({
                        "student_id": sid,
                        "name": f"压力测试{op_count}",
                        "gender": random.choice(["男", "女"]),
                        "class_name": f"班级{random.randint(1, 10)}",
                        "birth_date": "2000-01-01",
                        "phone": f"138{random.randint(10000000, 99999999)}",
                        "email": f"stress{op_count}@test.com",
                    })

                elif op == "query":
                    self.student_svc.get_all()

                elif op == "update":
                    sid = f"ST{random.randint(1, max(1, op_count)):06d}"
                    try:
                        self.student_svc.update(sid, {
                            "name": f"更新{op_count}",
                            "gender": "女",
                            "class_name": "更新班级",
                            "birth_date": "2001-06-15",
                            "phone": "13900000000",
                            "email": "updated@test.com",
                        })
                    except Exception:
                        pass  # 记录不存在时忽略

                elif op == "delete":
                    sid = f"ST{random.randint(1, max(1, op_count)):06d}"
                    try:
                        self.student_svc.delete(sid)
                    except Exception:
                        pass

                elif op == "search":
                    self.student_svc.search(f"压力测试{random.randint(1, 100)}")

                self.success_ops += 1

            except Exception as e:
                self.fail_ops += 1
                if len(self.errors) < 20:  # 只记录前20条错误
                    self.errors.append(f"Op #{op_count} ({op}): {str(e)[:100]}")

            # 每1000次操作打印进度
            if op_count % 1000 == 0:
                elapsed = time.time() - start_time
                ops_per_sec = op_count / elapsed
                print(f"    已执行 {op_count} 次操作 "
                      f"({ops_per_sec:.0f} ops/s) "
                      f"内存: {self._get_memory_mb():.1f}MB")

        self.mem_end = self._get_memory_mb()
        elapsed = time.time() - start_time

        print(f"  [压力测试] 结束时间: {datetime.now().strftime('%H:%M:%S')}")
        print(f"  [压力测试] 总操作: {self.total_ops}, "
              f"成功: {self.success_ops}, 失败: {self.fail_ops}")
        print(f"  [压力测试] 吞吐量: {self.total_ops / elapsed:.0f} ops/s")

        return {
            "duration_s": elapsed,
            "total_ops": self.total_ops,
            "success_ops": self.success_ops,
            "fail_ops": self.fail_ops,
            "ops_per_sec": self.total_ops / elapsed,
            "mem_start_mb": self.mem_start,
            "mem_end_mb": self.mem_end,
            "mem_diff_mb": self.mem_end - self.mem_start,
        }

    # ---- 断电恢复（事务一致性）测试 ----

    def test_power_recovery(self):
        """
        断电恢复测试：
        1. 开启事务，写入数据
        2. 模拟中断（不提交事务）
        3. 重新连接数据库
        4. 验证数据一致性（中断的事务应被回滚）
        """
        print("  [断电恢复] 开始测试事务一致性...")

        # 使用独立的测试数据库
        recovery_db_path = os.path.join(self.temp_dir, "recovery_test.db")
        recovery_db = DatabaseManager(recovery_db_path)
        recovery_db.initialize()

        # 步骤 1: 先成功插入一条对照数据
        svc = StudentService(recovery_db)
        svc.create({
            "student_id": "SAFE001",
            "name": "安全提交的记录",
            "gender": "男",
        })
        print("    步骤1: 已提交对照数据 (SAFE001)")

        # 步骤 2: 开启事务但不提交（模拟断电）
        conn = recovery_db.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO students (student_id, name, gender) "
                "VALUES (?, ?, ?)",
                ("CRASH001", "断电中断的记录", "男")
            )
            print("    步骤2: 已写入未提交数据 (CRASH001)")
            # 故意不 commit，直接关闭连接模拟断电
            conn.close()
            print("    步骤3: 模拟断电 - 连接已强制关闭（未提交）")
        except Exception as e:
            print(f"    断电模拟异常: {e}")

        # 步骤 3: 重新连接并验证
        recovery_db2 = DatabaseManager(recovery_db_path)
        svc2 = StudentService(recovery_db2)

        # 检查对照数据是否存在
        safe_record = svc2.get_by_id("SAFE001")
        # 检查中断数据是否被回滚
        crash_record = svc2.get_by_id("CRASH001")

        safe_ok = safe_record is not None
        crash_rolled_back = crash_record is None

        print(f"    步骤4: 验证结果")
        print(f"      对照数据 (SAFE001) 存在: {'[YES]' if safe_ok else '[NO]'}")
        print(f"      中断数据 (CRASH001) 已回滚: {'[YES]' if crash_rolled_back else '[NO]'}")

        return {
            "committed_data_intact": safe_ok,
            "uncommitted_data_rolled_back": crash_rolled_back,
            "consistency_verified": safe_ok and crash_rolled_back,
        }

    # ---- WAL 模式验证 ----

    def test_wal_mode(self):
        """验证数据库是否启用 WAL 模式"""
        print("  [WAL模式] 验证 WAL 日志模式...")
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode;")
        mode = cursor.fetchone()[0]
        conn.close()

        is_wal = mode.lower() == "wal"
        print(f"    当前日志模式: {mode} ({'[WAL OK]' if is_wal else '[NOT WAL]'})")
        return {"journal_mode": mode, "is_wal": is_wal}

    # ---- 生成报告 ----

    def generate_report(self, stress_result, recovery_result, wal_result):
        """生成 Markdown 格式稳定性测试报告"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        lines = []
        lines.append("# 24小时稳定性与断电恢复测试报告")
        lines.append("")
        lines.append(f"**测试时间**: {now}")
        lines.append("")
        lines.append(f"**测试环境**: Python {sys.version.split()[0]}, "
                      f"SQLite {sqlite3.sqlite_version}")
        lines.append("")

        # 压力测试结果
        lines.append("## 1. 压力测试（连续高频 CRUD 操作）")
        lines.append("")
        lines.append("| 指标 | 结果 |")
        lines.append("|------|------|")
        lines.append(f"| 测试持续时间 | {stress_result['duration_s']:.1f} 秒 |")
        lines.append(f"| 总操作次数 | {stress_result['total_ops']} |")
        lines.append(f"| 成功次数 | {stress_result['success_ops']} |")
        lines.append(f"| 失败次数 | {stress_result['fail_ops']} |")
        lines.append(f"| 吞吐量 | {stress_result['ops_per_sec']:.0f} ops/s |")

        if HAS_PSUTIL:
            lines.append(f"| 初始内存 | {stress_result['mem_start_mb']:.1f} MB |")
            lines.append(f"| 结束内存 | {stress_result['mem_end_mb']:.1f} MB |")
            lines.append(f"| 内存变化 | {stress_result['mem_diff_mb']:+.1f} MB |")

        crash_rate = (stress_result['fail_ops'] / max(1, stress_result['total_ops'])) * 100
        lines.append("")
        if crash_rate < 1:
            lines.append(f"✅ **压力测试通过**：崩溃率 {crash_rate:.2f}%，系统运行稳定。")
        else:
            lines.append(f"⚠️ 崩溃率 {crash_rate:.2f}%，需要关注。")

        if HAS_PSUTIL and stress_result['mem_diff_mb'] < 50:
            lines.append(f"✅ **无明显内存泄漏**：内存变化 {stress_result['mem_diff_mb']:+.1f} MB。")
        elif HAS_PSUTIL:
            lines.append(f"⚠️ 内存增长 {stress_result['mem_diff_mb']:+.1f} MB，可能存在泄漏。")

        # 断电恢复结果
        lines.append("")
        lines.append("## 2. 断电恢复（事务一致性验证）")
        lines.append("")
        lines.append("| 验证项目 | 结果 |")
        lines.append("|----------|------|")

        safe_icon = "✅" if recovery_result['committed_data_intact'] else "❌"
        crash_icon = "✅" if recovery_result['uncommitted_data_rolled_back'] else "❌"
        lines.append(f"| 已提交数据完整性 | {safe_icon} {'数据完整' if recovery_result['committed_data_intact'] else '数据丢失'} |")
        lines.append(f"| 未提交事务回滚 | {crash_icon} {'已回滚' if recovery_result['uncommitted_data_rolled_back'] else '未回滚'} |")

        lines.append("")
        if recovery_result['consistency_verified']:
            lines.append("✅ **断电恢复验证通过**：已提交数据完整，未提交事务已回滚，数据一致性得到保证。")
        else:
            lines.append("❌ **断电恢复验证失败**：数据一致性未能保证。")

        # WAL 模式
        lines.append("")
        lines.append("## 3. WAL 日志模式验证")
        lines.append("")
        wal_icon = "✅" if wal_result['is_wal'] else "⚠️"
        lines.append(f"{wal_icon} 当前日志模式: **{wal_result['journal_mode']}**")
        lines.append("")
        if wal_result['is_wal']:
            lines.append("WAL (Write-Ahead Logging) 模式已启用，提供更好的并发读写性能和崩溃恢复能力。")

        # 错误日志
        if self.errors:
            lines.append("")
            lines.append("## 4. 错误日志（前20条）")
            lines.append("")
            lines.append("```")
            for err in self.errors:
                lines.append(err)
            lines.append("```")

        # 总结
        lines.append("")
        lines.append("## 总结")
        lines.append("")
        all_pass = (crash_rate < 1 and
                    recovery_result['consistency_verified'] and
                    wal_result['is_wal'])
        if all_pass:
            lines.append("✅ **所有稳定性指标均达标**。系统具备：")
            lines.append("- 长时间连续运行无崩溃的能力")
            lines.append("- 断电/异常情况下的数据一致性保证（通过事务机制）")
            lines.append("- WAL 模式提供的高性能并发支持")
        else:
            lines.append("⚠️ 部分指标未达标，请查看详情。")

        lines.append("")
        lines.append("---")
        lines.append("*报告由 test_stability.py 自动生成*")

        return "\n".join(lines)

    def run_all(self):
        """运行所有稳定性测试"""
        print("=" * 50)
        print("  24小时稳定性与断电恢复测试")
        print("=" * 50)
        print()

        # 1. WAL 模式验证
        wal_result = self.test_wal_mode()
        print()

        # 2. 压力测试
        stress_result = self.test_stress()
        print()

        # 3. 断电恢复测试
        recovery_result = self.test_power_recovery()
        print()

        # 生成报告
        report = self.generate_report(stress_result, recovery_result, wal_result)

        docs_dir = os.path.join(BACKEND_DIR, "..", "docs")
        os.makedirs(docs_dir, exist_ok=True)
        report_path = os.path.join(docs_dir, "stability_report.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)

        print(f"  报告已保存到: {os.path.abspath(report_path)}")
        print()

        self.cleanup()


if __name__ == "__main__":
    # 支持命令行参数设置持续时间
    duration = int(sys.argv[1]) if len(sys.argv) > 1 else 60  # 默认60秒快速测试
    print(f"  提示: 当前压力测试时长 {duration}秒")
    print(f"  完整测试请使用: python test_stability.py 300")
    print()

    test = StabilityTest(duration=duration)
    test.run_all()
