"""
============================================================
通用输入校验模块 (Validators)
============================================================
职责：
  - 邮箱格式正则校验
  - 中国手机号格式正则校验
  - 提供前端和后端统一的校验逻辑
============================================================
"""

import re
import logging

logger = logging.getLogger(__name__)

# ---- 正则表达式定义 ----

# 邮箱正则：支持常见格式 user@domain.com
# 参考 RFC 5322 简化版
EMAIL_PATTERN = re.compile(
    r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
)

# 中国手机号正则：1开头，第二位3-9，共11位数字
PHONE_PATTERN = re.compile(
    r'^1[3-9]\d{9}$'
)


def validate_email(email: str) -> tuple:
    """
    验证邮箱格式

    Args:
        email: 邮箱地址字符串

    Returns:
        tuple: (is_valid: bool, error_message: str)
               校验通过时 error_message 为空字符串
    """
    # 空值不校验（邮箱为非必填字段）
    if not email or not email.strip():
        return True, ""

    email = email.strip()

    # 长度校验
    if len(email) > 254:
        return False, "邮箱地址过长（最多254个字符）"

    # 正则校验
    if not EMAIL_PATTERN.match(email):
        return False, "邮箱格式不正确（示例: user@example.com）"

    return True, ""


def validate_phone(phone: str) -> tuple:
    """
    验证手机号格式（中国大陆）

    Args:
        phone: 手机号字符串

    Returns:
        tuple: (is_valid: bool, error_message: str)
               校验通过时 error_message 为空字符串
    """
    # 空值不校验（手机号为非必填字段）
    if not phone or not phone.strip():
        return True, ""

    phone = phone.strip()

    # 正则校验
    if not PHONE_PATTERN.match(phone):
        return False, "手机号格式不正确（应为1开头的11位数字，如: 13800138000）"

    return True, ""


def validate_student_contacts(phone: str = "", email: str = "") -> list:
    """
    批量校验学生联系方式

    Args:
        phone: 手机号
        email: 邮箱

    Returns:
        list: 错误信息列表，空列表表示全部通过
    """
    errors = []

    phone_valid, phone_err = validate_phone(phone)
    if not phone_valid:
        errors.append(phone_err)

    email_valid, email_err = validate_email(email)
    if not email_valid:
        errors.append(email_err)

    return errors
