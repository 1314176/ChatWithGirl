# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:20
# @Author: MrWu
# @File: test_entities.py
# @Software: Codex


from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest

from chatwithgirl_api.domain.conversations.entities import (
    Conversation,
    ConversationSource,
    Message,
    SenderType,
)
from chatwithgirl_api.shared.errors import ConflictError, ValidationError

_CONTACT_ID = UUID("12345678-1234-5678-1234-567812345678")
_OTHER_CONTACT_ID = UUID("87654321-4321-8765-4321-876543218765")
_CONVERSATION_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
_MESSAGE_ID = UUID("11111111-2222-3333-4444-555555555555")
_NOW = datetime(2026, 8, 17, 12, 0, tzinfo=UTC)


# 创建供会话领域测试复用的消息实体。
def _create_message(
    *,
    contact_id: UUID = _CONTACT_ID,
    conversation_id: UUID = _CONVERSATION_ID,
    sent_at: datetime | None = None,
) -> Message:
    return Message.create(
        public_id=_MESSAGE_ID,
        conversation_id=conversation_id,
        contact_id=contact_id,
        sender_type=SenderType.CONTACT,
        content="  今天上班好累\n真的不想动  ",
        now=_NOW,
        sent_at=sent_at,
        source=ConversationSource.CLIPBOARD,
        raw_hash="  hash-1  ",
    )


# 验证消息保留原始正文并将时间与哈希规范化。
def test_create_message_preserves_source_text_and_normalizes_values() -> None:
    china_timezone = timezone(timedelta(hours=8))
    message = _create_message(sent_at=datetime(2026, 8, 17, 20, 0, tzinfo=china_timezone))

    assert message.content == "  今天上班好累\n真的不想动  "
    assert message.sent_at == _NOW
    assert message.raw_hash == "hash-1"
    assert message.contact_id == _CONTACT_ID


# 验证空白消息不能成为事实源。
def test_create_message_rejects_blank_content() -> None:
    with pytest.raises(ValidationError):
        Message.create(
            public_id=_MESSAGE_ID,
            conversation_id=_CONVERSATION_ID,
            contact_id=_CONTACT_ID,
            sender_type=SenderType.OWNER,
            content="  \n  ",
            now=_NOW,
        )


# 验证会话标题更新具备无变化跳过语义。
def test_rename_conversation_is_idempotent() -> None:
    conversation = Conversation.create(
        public_id=_CONVERSATION_ID,
        contact_id=_CONTACT_ID,
        now=_NOW,
        title="  日常聊天  ",
    )

    assert conversation.title == "日常聊天"
    assert conversation.rename("日常聊天", now=_NOW + timedelta(minutes=1)) is False
    assert conversation.rename("工作聊天", now=_NOW + timedelta(minutes=1)) is True
    assert conversation.title == "工作聊天"
    assert conversation.updated_at == _NOW + timedelta(minutes=1)


# 验证登记消息会维护会话的最早和最新消息时间。
def test_register_message_updates_conversation_time_range() -> None:
    conversation = Conversation.create(
        public_id=_CONVERSATION_ID,
        contact_id=_CONTACT_ID,
        now=_NOW,
    )
    latest_message = _create_message(sent_at=_NOW + timedelta(minutes=2))
    earlier_message = _create_message(sent_at=_NOW + timedelta(minutes=1))

    conversation.register_message(latest_message, now=_NOW + timedelta(minutes=3))
    conversation.register_message(earlier_message, now=_NOW + timedelta(minutes=4))

    assert conversation.started_at == _NOW + timedelta(minutes=1)
    assert conversation.last_message_at == _NOW + timedelta(minutes=2)
    assert conversation.updated_at == _NOW + timedelta(minutes=4)


# 验证跨联系人消息不能登记到当前会话。
def test_register_message_rejects_cross_contact_scope() -> None:
    conversation = Conversation.create(
        public_id=_CONVERSATION_ID,
        contact_id=_CONTACT_ID,
        now=_NOW,
    )
    message = _create_message(contact_id=_OTHER_CONTACT_ID)

    with pytest.raises(ConflictError):
        conversation.register_message(message, now=_NOW)


# 验证属于其他会话的消息不能登记到当前会话。
def test_register_message_rejects_cross_conversation_scope() -> None:
    conversation = Conversation.create(
        public_id=_CONVERSATION_ID,
        contact_id=_CONTACT_ID,
        now=_NOW,
    )
    other_conversation_id = UUID("99999999-8888-7777-6666-555555555555")
    message = _create_message(conversation_id=other_conversation_id)

    with pytest.raises(ConflictError):
        conversation.register_message(message, now=_NOW)


# 验证会话变更时间不能倒退。
def test_conversation_rejects_time_regression() -> None:
    conversation = Conversation.create(
        public_id=_CONVERSATION_ID,
        contact_id=_CONTACT_ID,
        now=_NOW,
    )

    with pytest.raises(ValidationError):
        conversation.rename("新标题", now=_NOW - timedelta(seconds=1))
