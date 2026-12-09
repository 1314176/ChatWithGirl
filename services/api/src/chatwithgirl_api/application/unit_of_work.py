# -*- coding: utf-8 -*-
# @Time: 2026/08/18 14:30
# @Author: MrWu
# @File: unit_of_work.py
# @Software: Codex


from types import TracebackType
from typing import Protocol, Self, runtime_checkable

from chatwithgirl_api.application.contacts.ports import (
    ContactRepository,
    MemoryRepository,
    RelationshipSnapshotRepository,
)
from chatwithgirl_api.application.conversations.ports import (
    ConversationRepository,
    MessageRepository,
)


@runtime_checkable
class UnitOfWork(Protocol):  # pragma: no cover - Protocol 仅定义事务边界契约
    """一次业务事务中可用的仓储集合与提交控制端口。"""

    contacts: ContactRepository
    memories: MemoryRepository
    relationship_snapshots: RelationshipSnapshotRepository
    conversations: ConversationRepository
    messages: MessageRepository

    # 进入工作单元并返回当前事务上下文。
    def __enter__(self) -> Self:
        """开始一个由基础设施层管理的事务。"""
        ...  # pragma: no cover - Protocol 仅定义事务边界契约

    # 退出工作单元并释放事务相关资源。
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """结束事务上下文且不抑制业务异常。"""
        ...  # pragma: no cover - Protocol 仅定义事务边界契约

    # 提交当前工作单元登记的全部变更。
    def commit(self) -> None:
        """原子提交当前事务。"""
        ...  # pragma: no cover - Protocol 仅定义事务边界契约

    # 回滚当前工作单元尚未提交的全部变更。
    def rollback(self) -> None:
        """撤销当前事务中的未提交变更。"""
        ...  # pragma: no cover - Protocol 仅定义事务边界契约
