# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:26
# @Author: MrWu
# @File: test_memories.py
# @Software: Codex


from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from chatwithgirl_api.domain.contacts.memories import ContactMemory, MemoryStatus, MemoryType
from chatwithgirl_api.shared.errors import ConflictError, ValidationError

_CONTACT_ID = UUID("12345678-1234-5678-1234-567812345678")
_MEMORY_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
_MESSAGE_ID = UUID("11111111-2222-3333-4444-555555555555")
_NOW = datetime(2026, 8, 17, 12, 0, tzinfo=UTC)


# 创建供记忆生命周期测试复用的活动记忆。
def _create_memory(*, confidence: float = 0.8) -> ContactMemory:
    return ContactMemory.create(
        public_id=_MEMORY_ID,
        contact_id=_CONTACT_ID,
        memory_type=MemoryType.PREFERENCE,
        memory_key="favorite_food",
        memory_value="甜品",
        confidence=confidence,
        source_message_id=_MESSAGE_ID,
        now=_NOW,
        valid_from=_NOW,
    )


# 验证活动记忆始终携带来源消息和置信度。
def test_create_memory_keeps_source_and_confidence() -> None:
    memory = _create_memory()

    assert memory.source_message_id == _MESSAGE_ID
    assert memory.confidence == 0.8
    assert memory.status is MemoryStatus.ACTIVE
    assert memory.is_active_at(_NOW) is True


# 验证置信度超出范围时拒绝创建记忆。
def test_create_memory_rejects_invalid_confidence() -> None:
    with pytest.raises(ValidationError):
        _create_memory(confidence=1.1)


# 验证活动记忆缺少来源消息时不能进入领域层。
def test_active_memory_requires_source_message() -> None:
    with pytest.raises(ValidationError):
        ContactMemory(
            public_id=_MEMORY_ID,
            contact_id=_CONTACT_ID,
            memory_type=MemoryType.FACT,
            memory_key="city",
            memory_value="杭州",
            confidence=0.9,
            source_message_id=None,
            status=MemoryStatus.ACTIVE,
            valid_from=None,
            valid_to=None,
            created_at=_NOW,
            updated_at=_NOW,
        )


# 验证被替代的记忆会结束有效期且操作幂等。
def test_supersede_memory_ends_validity() -> None:
    memory = _create_memory()
    superseded_at = _NOW + timedelta(days=1)

    assert memory.supersede(now=superseded_at) is True
    assert memory.supersede(now=superseded_at) is False
    assert memory.status is MemoryStatus.SUPERSEDED
    assert memory.valid_to == superseded_at
    assert memory.is_active_at(superseded_at) is False


# 验证已删除记忆不能再执行替代操作。
def test_deleted_memory_cannot_be_superseded() -> None:
    memory = _create_memory()

    assert memory.mark_deleted(now=_NOW + timedelta(minutes=1)) is True
    assert memory.mark_deleted(now=_NOW + timedelta(minutes=1)) is False
    with pytest.raises(ConflictError):
        memory.supersede(now=_NOW + timedelta(minutes=2))
