"""
============================================================
系统日志服务层 (Log Service)
============================================================
职责：
  - 记录系统操作日志（模块、操作类型、详情）
  - 日志查询与筛选
  - 日志分页查询
============================================================
"""

import logging
from database.db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class LogService:
    """
    系统日志服务类
    记录和查询所有系统操作日志
    """

    def __init__(self, db_manager: DatabaseManager):
        """
        初始化日志服务

        Args:
            db_manager: 数据库管理器实例
        """
        self.db = db_manager

    def log(self, module: str, operation: str, detail: str):
        """
        记录一条系统操作日志

        Args:
            module: 操作模块 (如: 学生管理/课程管理/成绩管理/系统)
            operation: 操作类型 (如: 增加/删除/修改/查询/导入/导出/换肤)
            detail: 操作详情描述
        """
        sql = """
            INSERT INTO system_logs (module, operation, detail)
            VALUES (?, ?, ?)
        """
        try:
            self.db.execute_insert(sql, (module, operation, detail))
            logger.info(f"系统日志: [{module}] {operation} - {detail}")
        except Exception as e:
            # 日志记录失败不应影响主流程
            logger.error(f"系统日志记录失败: {e}")

    def get_all(self, limit: int = 500) -> list:
        """
        获取所有系统日志（按时间倒序）

        Args:
            limit: 最大返回条数，默认500

        Returns:
            list[dict]: 日志记录列表
        """
        sql = """
            SELECT id, module, operation, detail, created_at
            FROM system_logs
            ORDER BY created_at DESC
            LIMIT ?
        """
        return self.db.execute_query(sql, (limit,))

    def search(self, keyword: str = "", module: str = "") -> list:
        """
        搜索系统日志

        Args:
            keyword: 关键词（模糊匹配操作和详情）
            module: 模块筛选

        Returns:
            list[dict]: 匹配的日志列表
        """
        conditions = []
        params = []

        # 按模块筛选
        if module:
            conditions.append("module = ?")
            params.append(module)

        # 按关键词模糊搜索
        if keyword:
            conditions.append(
                "(operation LIKE ? OR detail LIKE ?)"
            )
            params.extend([f"%{keyword}%", f"%{keyword}%"])

        # 构建 SQL
        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        sql = f"""
            SELECT id, module, operation, detail, created_at
            FROM system_logs
            {where_clause}
            ORDER BY created_at DESC
            LIMIT 500
        """
        return self.db.execute_query(sql, tuple(params))

    def get_modules(self) -> list:
        """
        获取所有已使用的模块名称列表

        Returns:
            list[str]: 模块名称列表
        """
        sql = "SELECT DISTINCT module FROM system_logs ORDER BY module"
        results = self.db.execute_query(sql)
        return [r["module"] for r in results]

    def clear_logs(self) -> int:
        """
        清空所有系统日志

        Returns:
            int: 删除的日志条数
        """
        sql = "DELETE FROM system_logs"
        count = self.db.execute_update(sql)
        logger.info(f"清空系统日志: 共删除 {count} 条")
        return count
