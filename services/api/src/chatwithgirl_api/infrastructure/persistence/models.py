# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:56
# @Author: MrWu
# @File: models.py
# @Software: Codex


from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class UtcDateTime(TypeDecorator[datetime]):
    """在 SQLite 中以无时区值存储并以 UTC 感知时间返回。"""

    impl = DateTime
    cache_ok = True

    # 将感知时间统一转换为 SQLite 可稳定保存的 UTC 无时区值。
    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        del dialect
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("数据库时间必须包含时区信息。")
        return value.astimezone(UTC).replace(tzinfo=None)

    # 将 SQLite 读取的无时区值恢复为 UTC 感知时间。
    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        del dialect
        if value is None:
            return None
        return value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    """ChatWithGirl 持久化模型的声明式基类。"""


class ContactModel(Base):
    """联系人档案持久化模型。"""

    __tablename__ = "contacts"
    __table_args__ = (
        CheckConstraint(
            "relationship_stage IN "
            "('unknown','stranger','new_contact','familiar','mutual_interest','dating','stable')",
            name="ck_contacts_relationship_stage",
        ),
        CheckConstraint("is_archived IN (0,1)", name="ck_contacts_is_archived"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    alias: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    relationship_stage: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)


class ConversationModel(Base):
    """联系人会话持久化模型。"""

    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint(
            "source IN ('manual','clipboard','screenshot','import')",
            name="ck_conversations_source",
        ),
        Index("idx_conversations_contact_time", "contact_id", "last_message_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    last_message_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)


class MessageModel(Base):
    """会话消息持久化模型。"""

    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint(
            "sender_type IN ('owner','contact','system')",
            name="ck_messages_sender_type",
        ),
        CheckConstraint(
            "content_type IN ('text','image','voice_transcript','system_note')",
            name="ck_messages_content_type",
        ),
        CheckConstraint(
            "source IN ('manual','clipboard','screenshot','import')",
            name="ck_messages_source",
        ),
        Index(
            "idx_messages_dedupe",
            "conversation_id",
            "raw_hash",
            unique=True,
            sqlite_where=text("raw_hash IS NOT NULL"),
        ),
        Index("idx_messages_conversation_time", "conversation_id", "sent_at", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    sender_type: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    sent_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    raw_hash: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)


class ContactMemoryModel(Base):
    """联系人长期记忆持久化模型。"""

    __tablename__ = "contact_memories"
    __table_args__ = (
        CheckConstraint(
            "memory_type IN ('fact','preference','event','topic','boundary','relationship_note')",
            name="ck_contact_memories_type",
        ),
        CheckConstraint(
            "status IN ('active','superseded','deleted')",
            name="ck_contact_memories_status",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_contact_memories_confidence",
        ),
        Index("idx_contact_memories_lookup", "contact_id", "status", "memory_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False
    )
    memory_type: Mapped[str] = mapped_column(String(32), nullable=False)
    memory_key: Mapped[str] = mapped_column(String(200), nullable=False)
    memory_value: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    source_message_id: Mapped[int | None] = mapped_column(
        ForeignKey("messages.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    valid_from: Mapped[datetime | None] = mapped_column(UtcDateTime())
    valid_to: Mapped[datetime | None] = mapped_column(UtcDateTime())
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)


class RelationshipSnapshotModel(Base):
    """联系人关系证据快照持久化模型。"""

    __tablename__ = "relationship_snapshots"
    __table_args__ = (
        CheckConstraint(
            "stage IN "
            "('unknown','stranger','new_contact','familiar','mutual_interest','dating','stable')",
            name="ck_relationship_snapshots_stage",
        ),
        CheckConstraint(
            "contact_initiative IS NULL OR (contact_initiative >= 0 AND contact_initiative <= 100)",
            name="ck_relationship_snapshots_contact_initiative",
        ),
        CheckConstraint(
            "owner_initiative IS NULL OR (owner_initiative >= 0 AND owner_initiative <= 100)",
            name="ck_relationship_snapshots_owner_initiative",
        ),
        CheckConstraint(
            "warmth IS NULL OR (warmth >= 0 AND warmth <= 100)",
            name="ck_relationship_snapshots_warmth",
        ),
        CheckConstraint(
            "reciprocity IS NULL OR (reciprocity >= 0 AND reciprocity <= 100)",
            name="ck_relationship_snapshots_reciprocity",
        ),
        Index("idx_relationship_contact_time", "contact_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    contact_initiative: Mapped[int | None] = mapped_column(Integer)
    owner_initiative: Mapped[int | None] = mapped_column(Integer)
    warmth: Mapped[int | None] = mapped_column(Integer)
    reciprocity: Mapped[int | None] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
