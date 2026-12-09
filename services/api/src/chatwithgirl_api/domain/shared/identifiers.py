# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:26
# @Author: MrWu
# @File: identifiers.py
# @Software: Codex


from uuid import UUID

from chatwithgirl_api.shared.errors import ValidationError


# 校验公开标识是 UUID，避免基础设施内部主键泄露到领域层。
def require_uuid(value: UUID, field_name: str) -> None:
    """拒绝非 UUID 的领域公开标识。"""
    if not isinstance(value, UUID):
        raise ValidationError(internal_message=f"字段 {field_name} 必须是 UUID。")
