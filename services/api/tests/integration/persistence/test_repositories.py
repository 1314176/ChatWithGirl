# -*- coding: utf-8 -*-
# @Time: 2026/08/18 16:25
# @Author: MrWu
# @File: test_repositories.py
# @Software: Codex


from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from chatwithgirl_api.application.unit_of_work import UnitOfWork
from chatwithgirl_api.domain.contacts.entities import Contact, RelationshipStage
from chatwithgirl_api.domain.contacts.memories import ContactMemory, MemoryStatus, MemoryType
from chatwithgirl_api.domain.contacts.relationships import RelationshipSnapshot
from chatwithgirl_api.domain.conversations.entities import Conversation, Message, SenderType
from chatwithgirl_api.infrastructure.persistence.database import (
    create_session_factory,
    create_sqlite_engine,
)
from chatwithgirl_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from chatwithgirl_api.shared.errors import ConflictError, PersistenceError

_PROJECT_ROOT = Path(__file__).resolve().parents[5]
_MIGRATIONS_ROOT = _PROJECT_ROOT / "services" / "api" / "migrations"
_ALEMBIC_INI = _MIGRATIONS_ROOT / "alembic.ini"
_NOW = datetime(2026, 8, 18, 8, 0, tzinfo=UTC)

type PersistenceContext = tuple[Engine, sessionmaker[Session], Path]


# 创建指向临时 SQLite 文件的 Alembic 配置。
def _create_alembic_config(database_path: Path) -> Config:
    configuration = Config(str(_ALEMBIC_INI))
    configuration.set_main_option("script_location", str(_MIGRATIONS_ROOT))
    configuration.set_main_option(
        "sqlalchemy.url",
        f"sqlite+pysqlite:///{database_path.as_posix()}",
    )
    return configuration


# 通过正式迁移创建临时数据库并在测试后释放连接。
@pytest.fixture
def persistence(tmp_path: Path) -> Iterator[PersistenceContext]:
    database_path = tmp_path / "chatwithgirl.db"
    command.upgrade(_create_alembic_config(database_path), "head")
    engine = create_sqlite_engine(database_path)
    try:
        yield engine, create_session_factory(engine), database_path
    finally:
        engine.dispose()


# 验证空数据库可以升级、启用 SQLite 约束并回滚到基线。
def test_migration_upgrade_and_downgrade(tmp_path: Path) -> None:
    database_path = tmp_path / "migration.db"
    configuration = _create_alembic_config(database_path)

    command.upgrade(configuration, "head")
    command.check(configuration)
    engine = create_sqlite_engine(database_path)
    assert set(inspect(engine).get_table_names()) == {
        "alembic_version",
        "contact_memories",
        "contacts",
        "conversations",
        "messages",
        "relationship_snapshots",
    }
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
        assert connection.execute(text("PRAGMA journal_mode")).scalar_one() == "wal"
        assert connection.execute(text("PRAGMA synchronous")).scalar_one() == 1
        assert connection.execute(text("PRAGMA busy_timeout")).scalar_one() == 5000
    engine.dispose()

    command.downgrade(configuration, "base")
    downgraded_engine = create_sqlite_engine(database_path)
    assert inspect(downgraded_engine).get_table_names() == ["alembic_version"]
    downgraded_engine.dispose()


# 构建一组具有完整外键关系的领域实体。
def _build_domain_graph() -> tuple[
    Contact,
    Conversation,
    Message,
    ContactMemory,
    RelationshipSnapshot,
]:
    contact = Contact.create(
        public_id=uuid4(),
        display_name="小林",
        alias="林林",
        now=_NOW,
    )
    conversation = Conversation.create(
        public_id=uuid4(),
        contact_id=contact.public_id,
        title="周末安排",
        now=_NOW,
    )
    message = Message.create(
        public_id=uuid4(),
        conversation_id=conversation.public_id,
        contact_id=contact.public_id,
        sender_type=SenderType.CONTACT,
        content="周六一起去看展吗？",
        sent_at=_NOW + timedelta(minutes=1),
        raw_hash="sha256:message-1",
        now=_NOW + timedelta(minutes=1),
    )
    conversation.register_message(message, now=_NOW + timedelta(minutes=1))
    memory = ContactMemory.create(
        public_id=uuid4(),
        contact_id=contact.public_id,
        memory_type=MemoryType.PREFERENCE,
        memory_key="休闲活动",
        memory_value="喜欢看展",
        confidence=0.95,
        source_message_id=message.public_id,
        valid_from=_NOW,
        now=_NOW + timedelta(minutes=1),
    )
    snapshot = RelationshipSnapshot.create(
        public_id=uuid4(),
        contact_id=contact.public_id,
        stage=RelationshipStage.FAMILIAR,
        evidence_message_ids=[message.public_id],
        warmth=82,
        reciprocity=76,
        summary="互动自然且主动。",
        now=_NOW + timedelta(minutes=1),
    )
    return contact, conversation, message, memory, snapshot


# 验证五类仓储在同一事务内完成新增、查询、更新和级联删除。
def test_repositories_complete_crud(persistence: PersistenceContext) -> None:
    engine, session_factory, _database_path = persistence
    contact, conversation, message, memory, snapshot = _build_domain_graph()

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        assert isinstance(unit_of_work, UnitOfWork)
        unit_of_work.contacts.add(contact)
        unit_of_work.conversations.add(conversation)
        unit_of_work.messages.add_many(contact.public_id, conversation.public_id, [message])
        unit_of_work.memories.add(memory)
        unit_of_work.relationship_snapshots.add(snapshot)
        unit_of_work.commit()

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        loaded_contact = unit_of_work.contacts.get(contact.public_id)
        loaded_conversation = unit_of_work.conversations.get(
            contact.public_id,
            conversation.public_id,
        )
        recent_messages = unit_of_work.messages.list_recent(
            contact.public_id,
            conversation.public_id,
            limit=10,
        )
        active_memories = unit_of_work.memories.list_active(
            contact.public_id,
            at=_NOW + timedelta(minutes=2),
            limit=10,
        )
        latest_snapshot = unit_of_work.relationship_snapshots.get_latest(contact.public_id)

        assert loaded_contact == contact
        assert loaded_contact is not None and loaded_contact.created_at.tzinfo is UTC
        assert loaded_conversation == conversation
        assert unit_of_work.conversations.list_for_contact(contact.public_id) == [conversation]
        assert recent_messages == [message]
        assert unit_of_work.messages.has_raw_hash(
            contact.public_id,
            conversation.public_id,
            "sha256:message-1",
        )
        assert active_memories == [memory]
        assert latest_snapshot == snapshot

        loaded_contact.archive(now=_NOW + timedelta(minutes=2))
        unit_of_work.contacts.save(loaded_contact)
        assert loaded_conversation is not None
        loaded_conversation.rename("新的周末安排", now=_NOW + timedelta(minutes=2))
        unit_of_work.conversations.save(loaded_conversation)
        loaded_memory = unit_of_work.memories.get(contact.public_id, memory.public_id)
        assert loaded_memory is not None
        loaded_memory.supersede(now=_NOW + timedelta(minutes=2))
        unit_of_work.memories.save(loaded_memory)
        unit_of_work.commit()

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        assert unit_of_work.contacts.list() == []
        assert unit_of_work.contacts.list(include_archived=True) == [loaded_contact]
        assert (
            unit_of_work.conversations.get(
                contact.public_id,
                conversation.public_id,
            )
            == loaded_conversation
        )
        assert (
            unit_of_work.memories.list_active(
                contact.public_id,
                at=_NOW + timedelta(minutes=3),
                limit=10,
            )
            == []
        )
        persisted_memory = unit_of_work.memories.get(contact.public_id, memory.public_id)
        assert persisted_memory is not None
        assert persisted_memory.status is MemoryStatus.SUPERSEDED
        unit_of_work.contacts.delete_permanently(contact.public_id)
        unit_of_work.commit()

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        assert unit_of_work.contacts.get(contact.public_id, include_deleted=True) is None
    with engine.connect() as connection:
        for table_name in (
            "contacts",
            "conversations",
            "messages",
            "contact_memories",
            "relationship_snapshots",
        ):
            count = connection.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar_one()
            assert count == 0


# 验证未提交事务自动回滚且重复公开标识转换为冲突错误。
def test_unit_of_work_rollback_and_integrity_error(persistence: PersistenceContext) -> None:
    _engine, session_factory, _database_path = persistence
    contact_id = uuid4()
    first_contact = Contact.create(public_id=contact_id, display_name="甲", now=_NOW)

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        unit_of_work.contacts.add(first_contact)

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        assert unit_of_work.contacts.get(contact_id) is None
        unit_of_work.contacts.add(first_contact)
        unit_of_work.commit()

    duplicate_contact = Contact.create(public_id=contact_id, display_name="乙", now=_NOW)
    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        unit_of_work.contacts.add(duplicate_contact)
        with pytest.raises(ConflictError, match="IntegrityError"):
            unit_of_work.commit()


# 验证并发软删除后，旧事务无法提交会覆盖删除状态的档案更新。
def test_stale_contact_update_cannot_undo_deletion(persistence: PersistenceContext) -> None:
    _engine, session_factory, _database_path = persistence
    contact = Contact.create(public_id=uuid4(), display_name="甲", now=_NOW)
    with SqlAlchemyUnitOfWork(session_factory) as setup:
        setup.contacts.add(contact)
        setup.commit()

    with SqlAlchemyUnitOfWork(session_factory) as stale:
        stale_contact = stale.contacts.get(contact.public_id)
        assert stale_contact is not None
        with SqlAlchemyUnitOfWork(session_factory) as deleting:
            deleted_contact = deleting.contacts.get(contact.public_id)
            assert deleted_contact is not None
            deleted_contact.mark_for_deletion(now=_NOW + timedelta(seconds=1))
            deleting.contacts.save(deleted_contact)
            deleting.commit()

        stale_contact.update_profile(
            display_name="旧事务的更新", alias=None, notes="", now=_NOW + timedelta(seconds=2)
        )
        stale.contacts.save(stale_contact)
        with pytest.raises(PersistenceError):
            stale.commit()

    with SqlAlchemyUnitOfWork(session_factory) as verification:
        persisted = verification.contacts.get(contact.public_id, include_deleted=True)
        assert persisted == deleted_contact


# 验证联系人作用域可以阻止跨联系人读取会话。
def test_repository_contact_scope_isolation(persistence: PersistenceContext) -> None:
    _engine, session_factory, _database_path = persistence
    contact, conversation, _message, _memory, _snapshot = _build_domain_graph()
    other_contact_id = UUID("00000000-0000-4000-8000-000000000099")
    other_contact = Contact.create(
        public_id=other_contact_id,
        display_name="另一位联系人",
        now=_NOW,
    )

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        unit_of_work.contacts.add(contact)
        unit_of_work.contacts.add(other_contact)
        unit_of_work.conversations.add(conversation)
        unit_of_work.commit()

    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        assert unit_of_work.conversations.get(other_contact_id, conversation.public_id) is None
