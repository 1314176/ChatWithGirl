# -*- coding: utf-8 -*-
# @Time: 2026/08/18 16:14
# @Author: MrWu
# @File: 20260818_0001_initial_persistence.py
# @Software: Codex


"""建立联系人、会话、消息、记忆与关系快照核心表。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260818_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# 创建首批领域模型对应的持久化表与索引。
def upgrade() -> None:
    op.create_table(
        "contacts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("alias", sa.String(length=200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("relationship_stage", sa.String(length=32), nullable=False),
        sa.Column("is_archived", sa.Boolean(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "relationship_stage IN "
            "('unknown','stranger','new_contact','familiar','mutual_interest','dating','stable')",
            name="ck_contacts_relationship_stage",
        ),
        sa.CheckConstraint("is_archived IN (0,1)", name="ck_contacts_is_archived"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_table(
        "conversations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("last_message_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "source IN ('manual','clipboard','screenshot','import')",
            name="ck_conversations_source",
        ),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index(
        "idx_conversations_contact_time",
        "conversations",
        ["contact_id", "last_message_at"],
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.Column("sender_type", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("raw_hash", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "sender_type IN ('owner','contact','system')",
            name="ck_messages_sender_type",
        ),
        sa.CheckConstraint(
            "content_type IN ('text','image','voice_transcript','system_note')",
            name="ck_messages_content_type",
        ),
        sa.CheckConstraint(
            "source IN ('manual','clipboard','screenshot','import')",
            name="ck_messages_source",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index(
        "idx_messages_conversation_time",
        "messages",
        ["conversation_id", "sent_at", "id"],
    )
    op.create_index(
        "idx_messages_dedupe",
        "messages",
        ["conversation_id", "raw_hash"],
        unique=True,
        sqlite_where=sa.text("raw_hash IS NOT NULL"),
    )
    op.create_table(
        "contact_memories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=False),
        sa.Column("memory_type", sa.String(length=32), nullable=False),
        sa.Column("memory_key", sa.String(length=200), nullable=False),
        sa.Column("memory_value", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source_message_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("valid_from", sa.DateTime(), nullable=True),
        sa.Column("valid_to", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "memory_type IN ('fact','preference','event','topic','boundary','relationship_note')",
            name="ck_contact_memories_type",
        ),
        sa.CheckConstraint(
            "status IN ('active','superseded','deleted')",
            name="ck_contact_memories_status",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_contact_memories_confidence",
        ),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["source_message_id"],
            ["messages.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index(
        "idx_contact_memories_lookup",
        "contact_memories",
        ["contact_id", "status", "memory_type"],
    )
    op.create_table(
        "relationship_snapshots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("contact_initiative", sa.Integer(), nullable=True),
        sa.Column("owner_initiative", sa.Integer(), nullable=True),
        sa.Column("warmth", sa.Integer(), nullable=True),
        sa.Column("reciprocity", sa.Integer(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "stage IN "
            "('unknown','stranger','new_contact','familiar','mutual_interest','dating','stable')",
            name="ck_relationship_snapshots_stage",
        ),
        sa.CheckConstraint(
            "contact_initiative IS NULL OR (contact_initiative >= 0 AND contact_initiative <= 100)",
            name="ck_relationship_snapshots_contact_initiative",
        ),
        sa.CheckConstraint(
            "owner_initiative IS NULL OR (owner_initiative >= 0 AND owner_initiative <= 100)",
            name="ck_relationship_snapshots_owner_initiative",
        ),
        sa.CheckConstraint(
            "warmth IS NULL OR (warmth >= 0 AND warmth <= 100)",
            name="ck_relationship_snapshots_warmth",
        ),
        sa.CheckConstraint(
            "reciprocity IS NULL OR (reciprocity >= 0 AND reciprocity <= 100)",
            name="ck_relationship_snapshots_reciprocity",
        ),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index(
        "idx_relationship_contact_time",
        "relationship_snapshots",
        ["contact_id", "created_at"],
    )


# 按外键依赖逆序删除首批持久化表与索引。
def downgrade() -> None:
    op.drop_index("idx_relationship_contact_time", table_name="relationship_snapshots")
    op.drop_table("relationship_snapshots")
    op.drop_index("idx_contact_memories_lookup", table_name="contact_memories")
    op.drop_table("contact_memories")
    op.drop_index("idx_messages_dedupe", table_name="messages")
    op.drop_index("idx_messages_conversation_time", table_name="messages")
    op.drop_table("messages")
    op.drop_index("idx_conversations_contact_time", table_name="conversations")
    op.drop_table("conversations")
    op.drop_table("contacts")
