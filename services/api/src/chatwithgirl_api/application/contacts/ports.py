# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:45
# @Author: MrWu
# @File: ports.py
# @Software: Codex


from collections.abc import Sequence
from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from chatwithgirl_api.domain.contacts.entities import Contact
from chatwithgirl_api.domain.contacts.memories import ContactMemory
from chatwithgirl_api.domain.contacts.relationships import RelationshipSnapshot


@runtime_checkable
class ContactRepository(Protocol):  # pragma: no cover - Protocol 仅定义适配器契约
    """联系人持久化适配器必须满足的应用端口。"""

    # 将新联系人加入当前工作单元。
    def add(self, contact: Contact) -> None:
        """登记一个尚未持久化的新联系人。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 保存已修改的联系人状态。
    def save(self, contact: Contact) -> None:
        """登记联系人实体的状态变更。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 按公开 UUID 查询联系人并可选择包含待删除数据。
    def get(self, public_id: UUID, *, include_deleted: bool = False) -> Contact | None:
        """返回匹配联系人，未找到时返回 None。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 查询联系人列表并显式控制归档和待删除数据。
    def list(
        self,
        *,
        include_archived: bool = False,
        include_deleted: bool = False,
    ) -> Sequence[Contact]:
        """按更新时间倒序返回联系人快照。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 在显式确认后的工作单元内永久删除联系人。
    def delete_permanently(self, public_id: UUID) -> None:
        """永久删除联系人及由数据库约束级联的数据。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约


@runtime_checkable
class MemoryRepository(Protocol):  # pragma: no cover - Protocol 仅定义适配器契约
    """所有查询都显式携带联系人作用域的长期记忆仓储端口。"""

    # 将新联系人记忆加入当前工作单元。
    def add(self, memory: ContactMemory) -> None:
        """登记一条尚未持久化的联系人记忆。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 保存已修改的记忆生命周期状态。
    def save(self, memory: ContactMemory) -> None:
        """登记记忆实体的状态变更。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 在指定联系人作用域内按公开 UUID 查询记忆。
    def get(self, contact_id: UUID, memory_id: UUID) -> ContactMemory | None:
        """返回联系人所属记忆，未找到时返回 None。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 查询指定时刻有效的联系人记忆。
    def list_active(
        self,
        contact_id: UUID,
        *,
        at: datetime,
        limit: int,
    ) -> Sequence[ContactMemory]:
        """按相关性和更新时间返回可进入上下文的记忆。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约


@runtime_checkable
class RelationshipSnapshotRepository(Protocol):  # pragma: no cover - Protocol 仅定义适配器契约
    """仅在联系人作用域内读写关系快照的仓储端口。"""

    # 将新的不可变关系快照加入当前工作单元。
    def add(self, snapshot: RelationshipSnapshot) -> None:
        """登记一份尚未持久化的关系快照。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约

    # 查询指定联系人的最新关系快照。
    def get_latest(self, contact_id: UUID) -> RelationshipSnapshot | None:
        """返回最新快照，尚无快照时返回 None。"""
        ...  # pragma: no cover - Protocol 仅定义适配器契约
