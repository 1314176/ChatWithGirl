# -*- coding: utf-8 -*-
# @Time: 2026/08/18 16:04
# @Author: MrWu
# @File: repositories.py
# @Software: Codex


import json
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from chatwithgirl_api.domain.contacts.entities import Contact, RelationshipStage
from chatwithgirl_api.domain.contacts.memories import ContactMemory, MemoryStatus, MemoryType
from chatwithgirl_api.domain.contacts.relationships import RelationshipSnapshot
from chatwithgirl_api.domain.conversations.entities import (
    ContentType,
    Conversation,
    ConversationSource,
    Message,
    SenderType,
)
from chatwithgirl_api.infrastructure.persistence.models import (
    ContactMemoryModel,
    ContactModel,
    ConversationModel,
    MessageModel,
    RelationshipSnapshotModel,
    UtcDateTime,
)
from chatwithgirl_api.shared.errors import (
    ConflictError,
    NotFoundError,
    PersistenceError,
    ValidationError,
)


# 查找公开标识对应的联系人持久化记录。
def _find_contact_model(session: Session, public_id: UUID) -> ContactModel | None:
    return session.scalar(select(ContactModel).where(ContactModel.public_id == str(public_id)))


# 获取公开标识对应的联系人记录，不存在时抛出稳定业务错误。
def _require_contact_model(session: Session, public_id: UUID) -> ContactModel:
    row = _find_contact_model(session, public_id)
    if row is None:
        raise NotFoundError(user_message="未找到联系人。")
    return row


# 在联系人作用域内查找会话持久化记录。
def _find_conversation_model(
    session: Session,
    contact_id: UUID,
    conversation_id: UUID,
) -> ConversationModel | None:
    return session.scalar(
        select(ConversationModel)
        .join(ContactModel, ConversationModel.contact_id == ContactModel.id)
        .where(
            ContactModel.public_id == str(contact_id),
            ConversationModel.public_id == str(conversation_id),
        )
    )


# 获取联系人作用域内的会话记录，不存在时抛出稳定业务错误。
def _require_conversation_model(
    session: Session,
    contact_id: UUID,
    conversation_id: UUID,
) -> ConversationModel:
    row = _find_conversation_model(session, contact_id, conversation_id)
    if row is None:
        raise NotFoundError(user_message="未找到会话。")
    return row


# 校验仓储分页上限为正整数。
def _require_positive_limit(limit: int) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise ValidationError(internal_message="字段 limit 必须是正整数。")


# 将联系人数据库记录还原为领域实体。
def _contact_to_domain(row: ContactModel) -> Contact:
    return Contact(
        public_id=UUID(row.public_id),
        display_name=row.display_name,
        alias=row.alias,
        notes=row.notes,
        relationship_stage=RelationshipStage(row.relationship_stage),
        is_archived=row.is_archived,
        deleted_at=row.deleted_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# 将会话数据库记录还原为领域实体。
def _conversation_to_domain(row: ConversationModel, contact_id: UUID) -> Conversation:
    return Conversation(
        public_id=UUID(row.public_id),
        contact_id=contact_id,
        title=row.title,
        source=ConversationSource(row.source),
        started_at=row.started_at,
        last_message_at=row.last_message_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# 将消息数据库记录还原为领域实体。
def _message_to_domain(
    row: MessageModel,
    contact_id: UUID,
    conversation_id: UUID,
) -> Message:
    return Message(
        public_id=UUID(row.public_id),
        conversation_id=conversation_id,
        contact_id=contact_id,
        sender_type=SenderType(row.sender_type),
        content=row.content,
        content_type=ContentType(row.content_type),
        sent_at=row.sent_at,
        source=ConversationSource(row.source),
        raw_hash=row.raw_hash,
        created_at=row.created_at,
    )


# 查询记忆来源消息的公开标识。
def _load_source_message_id(session: Session, source_message_id: int | None) -> UUID | None:
    if source_message_id is None:
        return None
    public_id = session.scalar(
        select(MessageModel.public_id).where(MessageModel.id == source_message_id)
    )
    if public_id is None:
        raise PersistenceError(internal_message="联系人记忆引用的来源消息不存在。")
    return UUID(public_id)


# 将联系人记忆数据库记录还原为领域实体。
def _memory_to_domain(
    session: Session,
    row: ContactMemoryModel,
    contact_id: UUID,
) -> ContactMemory:
    return ContactMemory(
        public_id=UUID(row.public_id),
        contact_id=contact_id,
        memory_type=MemoryType(row.memory_type),
        memory_key=row.memory_key,
        memory_value=row.memory_value,
        confidence=row.confidence,
        source_message_id=_load_source_message_id(session, row.source_message_id),
        status=MemoryStatus(row.status),
        valid_from=row.valid_from,
        valid_to=row.valid_to,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# 将关系证据的 JSON 文本还原为公开消息标识集合。
def _deserialize_evidence(value: str) -> tuple[UUID, ...]:
    try:
        payload: object = json.loads(value)
        if not isinstance(payload, list) or not all(isinstance(item, str) for item in payload):
            raise ValueError("证据必须是字符串数组。")
        return tuple(UUID(item) for item in payload)
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise PersistenceError(internal_message="关系快照证据数据无效。") from error


# 将关系快照数据库记录还原为领域实体。
def _relationship_to_domain(
    row: RelationshipSnapshotModel,
    contact_id: UUID,
) -> RelationshipSnapshot:
    return RelationshipSnapshot(
        public_id=UUID(row.public_id),
        contact_id=contact_id,
        stage=RelationshipStage(row.stage),
        contact_initiative=row.contact_initiative,
        owner_initiative=row.owner_initiative,
        warmth=row.warmth,
        reciprocity=row.reciprocity,
        summary=row.summary,
        evidence_message_ids=_deserialize_evidence(row.evidence_json),
        created_at=row.created_at,
    )


class SqlAlchemyContactRepository:
    """使用 SQLAlchemy 会话实现联系人仓储端口。"""

    # 绑定当前工作单元持有的数据库会话。
    def __init__(self, session: Session) -> None:
        self._session = session

    # 将新联系人加入当前数据库会话。
    def add(self, contact: Contact) -> None:
        self._session.add(
            ContactModel(
                public_id=str(contact.public_id),
                display_name=contact.display_name,
                alias=contact.alias,
                notes=contact.notes,
                relationship_stage=contact.relationship_stage.value,
                is_archived=contact.is_archived,
                deleted_at=contact.deleted_at,
                created_at=contact.created_at,
                updated_at=contact.updated_at,
            )
        )

    # 将联系人当前状态同步到已有数据库记录。
    def save(self, contact: Contact) -> None:
        row = _require_contact_model(self._session, contact.public_id)
        row.display_name = contact.display_name
        row.alias = contact.alias
        row.notes = contact.notes
        row.relationship_stage = contact.relationship_stage.value
        row.is_archived = contact.is_archived
        row.deleted_at = contact.deleted_at
        row.updated_at = contact.updated_at

    # 按公开标识读取联系人并控制软删除可见性。
    def get(self, public_id: UUID, *, include_deleted: bool = False) -> Contact | None:
        row = _find_contact_model(self._session, public_id)
        if row is None or (row.deleted_at is not None and not include_deleted):
            return None
        return _contact_to_domain(row)

    # 按更新时间倒序读取符合生命周期条件的联系人。
    def list(
        self,
        *,
        include_archived: bool = False,
        include_deleted: bool = False,
    ) -> Sequence[Contact]:
        statement = select(ContactModel)
        if not include_archived:
            statement = statement.where(ContactModel.is_archived.is_(False))
        if not include_deleted:
            statement = statement.where(ContactModel.deleted_at.is_(None))
        rows = self._session.scalars(
            statement.order_by(ContactModel.updated_at.desc(), ContactModel.id.desc())
        )
        return [_contact_to_domain(row) for row in rows]

    # 永久删除联系人并交由数据库级联清理所属数据。
    def delete_permanently(self, public_id: UUID) -> None:
        row = _find_contact_model(self._session, public_id)
        if row is not None:
            self._session.delete(row)


class SqlAlchemyConversationRepository:
    """使用 SQLAlchemy 会话实现会话仓储端口。"""

    # 绑定当前工作单元持有的数据库会话。
    def __init__(self, session: Session) -> None:
        self._session = session

    # 将新会话加入所属联系人作用域。
    def add(self, conversation: Conversation) -> None:
        contact = _require_contact_model(self._session, conversation.contact_id)
        self._session.add(
            ConversationModel(
                public_id=str(conversation.public_id),
                contact_id=contact.id,
                title=conversation.title,
                source=conversation.source.value,
                started_at=conversation.started_at,
                last_message_at=conversation.last_message_at,
                created_at=conversation.created_at,
                updated_at=conversation.updated_at,
            )
        )

    # 将会话当前状态同步到联系人作用域内的已有记录。
    def save(self, conversation: Conversation) -> None:
        row = _require_conversation_model(
            self._session,
            conversation.contact_id,
            conversation.public_id,
        )
        row.title = conversation.title
        row.source = conversation.source.value
        row.started_at = conversation.started_at
        row.last_message_at = conversation.last_message_at
        row.updated_at = conversation.updated_at

    # 在联系人作用域内读取单个会话。
    def get(self, contact_id: UUID, conversation_id: UUID) -> Conversation | None:
        row = _find_conversation_model(self._session, contact_id, conversation_id)
        return None if row is None else _conversation_to_domain(row, contact_id)

    # 按最后活动时间倒序读取联系人的全部会话。
    def list_for_contact(self, contact_id: UUID) -> Sequence[Conversation]:
        contact = _require_contact_model(self._session, contact_id)
        activity_time = func.coalesce(
            ConversationModel.last_message_at,
            ConversationModel.created_at,
        )
        rows = self._session.scalars(
            select(ConversationModel)
            .where(ConversationModel.contact_id == contact.id)
            .order_by(activity_time.desc(), ConversationModel.id.desc())
        )
        return [_conversation_to_domain(row, contact_id) for row in rows]


class SqlAlchemyMessageRepository:
    """使用 SQLAlchemy 会话实现消息仓储端口。"""

    # 绑定当前工作单元持有的数据库会话。
    def __init__(self, session: Session) -> None:
        self._session = session

    # 在联系人和会话双重作用域内批量加入消息。
    def add_many(
        self,
        contact_id: UUID,
        conversation_id: UUID,
        messages: Sequence[Message],
    ) -> None:
        conversation = _require_conversation_model(self._session, contact_id, conversation_id)
        for message in messages:
            if message.contact_id != contact_id or message.conversation_id != conversation_id:
                raise ConflictError(user_message="消息与当前联系人或会话不匹配。")
            self._session.add(
                MessageModel(
                    public_id=str(message.public_id),
                    conversation_id=conversation.id,
                    sender_type=message.sender_type.value,
                    content=message.content,
                    content_type=message.content_type.value,
                    sent_at=message.sent_at,
                    source=message.source.value,
                    raw_hash=message.raw_hash,
                    created_at=message.created_at,
                )
            )

    # 按时间正序返回指定时间范围内最近的一段会话消息。
    def list_recent(
        self,
        contact_id: UUID,
        conversation_id: UUID,
        *,
        limit: int,
        since: datetime | None = None,
        before: datetime | None = None,
    ) -> Sequence[Message]:
        _require_positive_limit(limit)
        conversation = _require_conversation_model(self._session, contact_id, conversation_id)
        message_time = func.coalesce(
            MessageModel.sent_at, MessageModel.created_at, type_=UtcDateTime()
        )
        statement = select(MessageModel).where(MessageModel.conversation_id == conversation.id)
        if since is not None:
            statement = statement.where(message_time >= since)
        if before is not None:
            statement = statement.where(message_time < before)
        statement = statement.order_by(message_time.desc(), MessageModel.id.desc()).limit(limit)
        rows = list(self._session.scalars(statement))
        rows.reverse()
        return [_message_to_domain(row, contact_id, conversation_id) for row in rows]

    # 仅在目标联系人和会话内查询已经保存的导入标识。
    def find_imported(
        self, contact_id: UUID, conversation_id: UUID, raw_hashes: Sequence[str]
    ) -> dict[str, Message]:
        if not raw_hashes:
            return {}
        conversation = _require_conversation_model(self._session, contact_id, conversation_id)
        rows = self._session.scalars(
            select(MessageModel).where(
                MessageModel.conversation_id == conversation.id,
                MessageModel.raw_hash.in_(raw_hashes),
            )
        )
        return {
            row.raw_hash: _message_to_domain(row, contact_id, conversation_id)
            for row in rows
            if row.raw_hash is not None
        }

    # 检查会话内是否已经存在指定导入哈希。
    def has_raw_hash(self, contact_id: UUID, conversation_id: UUID, raw_hash: str) -> bool:
        conversation = _require_conversation_model(self._session, contact_id, conversation_id)
        message_id = self._session.scalar(
            select(MessageModel.id).where(
                MessageModel.conversation_id == conversation.id,
                MessageModel.raw_hash == raw_hash,
            )
        )
        return message_id is not None


class SqlAlchemyMemoryRepository:
    """使用 SQLAlchemy 会话实现联系人长期记忆仓储端口。"""

    # 绑定当前工作单元持有的数据库会话。
    def __init__(self, session: Session) -> None:
        self._session = session

    # 查找联系人作用域内的来源消息记录。
    def _require_source_message(self, contact_id: UUID, message_id: UUID) -> MessageModel:
        row = self._session.scalar(
            select(MessageModel)
            .join(ConversationModel, MessageModel.conversation_id == ConversationModel.id)
            .join(ContactModel, ConversationModel.contact_id == ContactModel.id)
            .where(
                ContactModel.public_id == str(contact_id),
                MessageModel.public_id == str(message_id),
            )
        )
        if row is None:
            raise NotFoundError(user_message="未找到记忆来源消息。")
        return row

    # 将新记忆加入联系人作用域并绑定来源消息。
    def add(self, memory: ContactMemory) -> None:
        contact = _require_contact_model(self._session, memory.contact_id)
        source = (
            None
            if memory.source_message_id is None
            else self._require_source_message(memory.contact_id, memory.source_message_id)
        )
        self._session.add(
            ContactMemoryModel(
                public_id=str(memory.public_id),
                contact_id=contact.id,
                memory_type=memory.memory_type.value,
                memory_key=memory.memory_key,
                memory_value=memory.memory_value,
                confidence=memory.confidence,
                source_message_id=None if source is None else source.id,
                status=memory.status.value,
                valid_from=memory.valid_from,
                valid_to=memory.valid_to,
                created_at=memory.created_at,
                updated_at=memory.updated_at,
            )
        )

    # 将记忆当前生命周期状态同步到已有记录。
    def save(self, memory: ContactMemory) -> None:
        contact = _require_contact_model(self._session, memory.contact_id)
        row = self._session.scalar(
            select(ContactMemoryModel).where(
                ContactMemoryModel.contact_id == contact.id,
                ContactMemoryModel.public_id == str(memory.public_id),
            )
        )
        if row is None:
            raise NotFoundError(user_message="未找到联系人记忆。")
        source = (
            None
            if memory.source_message_id is None
            else self._require_source_message(memory.contact_id, memory.source_message_id)
        )
        row.memory_type = memory.memory_type.value
        row.memory_key = memory.memory_key
        row.memory_value = memory.memory_value
        row.confidence = memory.confidence
        row.source_message_id = None if source is None else source.id
        row.status = memory.status.value
        row.valid_from = memory.valid_from
        row.valid_to = memory.valid_to
        row.updated_at = memory.updated_at

    # 在联系人作用域内读取单条记忆。
    def get(self, contact_id: UUID, memory_id: UUID) -> ContactMemory | None:
        contact = _require_contact_model(self._session, contact_id)
        row = self._session.scalar(
            select(ContactMemoryModel).where(
                ContactMemoryModel.contact_id == contact.id,
                ContactMemoryModel.public_id == str(memory_id),
            )
        )
        return None if row is None else _memory_to_domain(self._session, row, contact_id)

    # 按置信度和更新时间读取指定时刻有效的联系人记忆。
    def list_active(
        self,
        contact_id: UUID,
        *,
        at: datetime,
        limit: int,
    ) -> Sequence[ContactMemory]:
        _require_positive_limit(limit)
        contact = _require_contact_model(self._session, contact_id)
        rows = self._session.scalars(
            select(ContactMemoryModel)
            .where(
                ContactMemoryModel.contact_id == contact.id,
                ContactMemoryModel.status == MemoryStatus.ACTIVE.value,
                or_(
                    ContactMemoryModel.valid_from.is_(None),
                    ContactMemoryModel.valid_from <= at,
                ),
                or_(
                    ContactMemoryModel.valid_to.is_(None),
                    ContactMemoryModel.valid_to >= at,
                ),
            )
            .order_by(
                ContactMemoryModel.confidence.desc(),
                ContactMemoryModel.updated_at.desc(),
            )
            .limit(limit)
        )
        return [_memory_to_domain(self._session, row, contact_id) for row in rows]


class SqlAlchemyRelationshipSnapshotRepository:
    """使用 SQLAlchemy 会话实现关系快照仓储端口。"""

    # 绑定当前工作单元持有的数据库会话。
    def __init__(self, session: Session) -> None:
        self._session = session

    # 验证快照引用的消息均属于目标联系人。
    def _validate_evidence(self, snapshot: RelationshipSnapshot, contact: ContactModel) -> None:
        expected_ids = {str(message_id) for message_id in snapshot.evidence_message_ids}
        persisted_ids = set(
            self._session.scalars(
                select(MessageModel.public_id)
                .join(ConversationModel, MessageModel.conversation_id == ConversationModel.id)
                .where(
                    ConversationModel.contact_id == contact.id,
                    MessageModel.public_id.in_(expected_ids),
                )
            )
        )
        if persisted_ids != expected_ids:
            raise NotFoundError(user_message="关系快照包含不存在的证据消息。")

    # 将新的不可变关系快照加入联系人作用域。
    def add(self, snapshot: RelationshipSnapshot) -> None:
        contact = _require_contact_model(self._session, snapshot.contact_id)
        self._validate_evidence(snapshot, contact)
        evidence_json = json.dumps(
            [str(message_id) for message_id in snapshot.evidence_message_ids],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        self._session.add(
            RelationshipSnapshotModel(
                public_id=str(snapshot.public_id),
                contact_id=contact.id,
                stage=snapshot.stage.value,
                contact_initiative=snapshot.contact_initiative,
                owner_initiative=snapshot.owner_initiative,
                warmth=snapshot.warmth,
                reciprocity=snapshot.reciprocity,
                summary=snapshot.summary,
                evidence_json=evidence_json,
                created_at=snapshot.created_at,
            )
        )

    # 按创建时间倒序读取联系人的最新关系快照。
    def get_latest(self, contact_id: UUID) -> RelationshipSnapshot | None:
        contact = _require_contact_model(self._session, contact_id)
        row = self._session.scalar(
            select(RelationshipSnapshotModel)
            .where(RelationshipSnapshotModel.contact_id == contact.id)
            .order_by(
                RelationshipSnapshotModel.created_at.desc(),
                RelationshipSnapshotModel.id.desc(),
            )
            .limit(1)
        )
        return None if row is None else _relationship_to_domain(row, contact_id)
