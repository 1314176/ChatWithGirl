# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:20
# @Author: MrWu
# @File: time_values.py
# @Software: Codex


from datetime import UTC, datetime

from chatwithgirl_api.shared.errors import ValidationError


# 校验时间包含时区并统一转换为 UTC。
def normalize_utc(value: datetime, field_name: str) -> datetime:
    """返回统一为 UTC 的时区感知时间。"""
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValidationError(internal_message=f"字段 {field_name} 必须是时区感知时间。")
    return value.astimezone(UTC)
