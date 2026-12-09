# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:45
# @Author: MrWu
# @File: ports.py
# @Software: Codex


from collections.abc import Sequence
from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from chatwithgirl_api.domain.conversations.entities import Conversation, Message


@runtime_checkable
class ConversationRepository(Protocol):  # pragma: no cover - Protocol 仅定义适配器契约
    """所有查询都显式携带联系人作用域的会话仓储端口。"""

    # 将新会话加入当前工作单元。
    def add(self, conversation: Conversation) -> None:
        """登记一个尚未持久化的新会话。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 保存已修改的会话状态。
    def save(self, conversation: Conversation) -> None:
        """登记会话实体的状态变更。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 在指定联系人作用域内按公开 UUID 查询会话。
    def get(self, contact_id: UUID, conversation_id: UUID) -> Conversation | None:
        """返回联系人所属会话，未找到时返回 None。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 查询指定联系人的全部会话。
    def list_for_contact(self, contact_id: UUID) -> Sequence[Conversation]:
        """按最后消息时间倒序返回联系人会话。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约


@runtime_checkable
class MessageRepository(Protocol):  # pragma: no cover - Protocol 仅定义适配器契约
    """所有查询都显式携带联系人和会话作用域的消息仓储端口。"""

    # 在同一联系人和会话作用域内批量加入消息。
    def add_many(
        self,
        contact_id: UUID,
        conversation_id: UUID,
        messages: Sequence[Message],
    ) -> None:
        """登记一次原子导入产生的消息集合。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 查询会话最近消息，可限制返回数量和消息时间范围。
    def list_recent(
        self,
        contact_id: UUID,
        conversation_id: UUID,
        *,
        limit: int,
        since: datetime | None = None,
        before: datetime | None = None,
    ) -> Sequence[Message]:
        """按时间正序返回最近一段消息。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 批量读取当前会话中已经导入的消息，供重试时比对原始内容。
    def find_imported(
        self, contact_id: UUID, conversation_id: UUID, raw_hashes: Sequence[str]
    ) -> dict[str, Message]:
        """以导入哈希为键返回当前联系人及会话下的消息。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 在当前会话作用域内检查原始消息哈希是否存在。
    def has_raw_hash(self, contact_id: UUID, conversation_id: UUID, raw_hash: str) -> bool:
        """返回消息导入哈希是否已经持久化。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约
