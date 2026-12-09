# -*- coding: utf-8 -*-
# @Time: 2026/08/18 16:04
# @Author: MrWu
# @File: unit_of_work.py
# @Software: Codex


from types import TracebackType
from typing import Self

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from chatwithgirl_api.application.contacts.ports import (
    ContactRepository,
    MemoryRepository,
    RelationshipSnapshotRepository,
)
from chatwithgirl_api.application.conversations.ports import (
    ConversationRepository,
    MessageRepository,
)
from chatwithgirl_api.infrastructure.persistence.repositories import (
    SqlAlchemyContactRepository,
    SqlAlchemyConversationRepository,
    SqlAlchemyMemoryRepository,
    SqlAlchemyMessageRepository,
    SqlAlchemyRelationshipSnapshotRepository,
)
from chatwithgirl_api.shared.errors import ConflictError, PersistenceError


class SqlAlchemyUnitOfWork:
    """为一次应用用例提供仓储集合和原子事务边界。"""

    contacts: ContactRepository
    memories: MemoryRepository
    relationship_snapshots: RelationshipSnapshotRepository
    conversations: ConversationRepository
    messages: MessageRepository

    # 保存会话工厂并等待进入事务上下文。
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None

    # 创建数据库会话并组装共享该事务的全部仓储。
    def __enter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("工作单元不能重复进入。")
        self._session = self._session_factory()
        self.contacts = SqlAlchemyContactRepository(self._session)
        self.memories = SqlAlchemyMemoryRepository(self._session)
        self.relationship_snapshots = SqlAlchemyRelationshipSnapshotRepository(self._session)
        self.conversations = SqlAlchemyConversationRepository(self._session)
        self.messages = SqlAlchemyMessageRepository(self._session)
        return self

    # 回滚未提交变更、关闭数据库会话并转换事务内的数据库异常。
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, traceback
        session = self._session
        if session is None:
            return
        try:
            session.rollback()
        finally:
            session.close()
            self._session = None
        if isinstance(exc_value, SQLAlchemyError):
            raise PersistenceError(
                internal_message=f"数据库操作失败：{type(exc_value).__name__}"
            ) from exc_value

    # 获取已进入上下文的数据库会话。
    def _require_session(self) -> Session:
        if self._session is None:
            raise RuntimeError("工作单元尚未进入事务上下文。")
        return self._session

    # 原子提交当前工作单元并将数据库异常转换为稳定错误。
    def commit(self) -> None:
        session = self._require_session()
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise ConflictError(
                user_message="数据已存在或状态冲突。",
                internal_message=f"数据库完整性约束失败：{type(error.orig).__name__}",
            ) from error
        except SQLAlchemyError as error:
            session.rollback()
            raise PersistenceError(
                internal_message=f"数据库提交失败：{type(error).__name__}"
            ) from error

    # 回滚当前工作单元尚未提交的全部变更。
    def rollback(self) -> None:
        self._require_session().rollback()
