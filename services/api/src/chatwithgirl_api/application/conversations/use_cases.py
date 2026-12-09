# -*- coding: utf-8 -*-
# @Time: 2026/12/09 10:46
# @Author: MrWu
# @File: use_cases.py
# @Software: Codex


import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from chatwithgirl_api.application.unit_of_work import UnitOfWork
from chatwithgirl_api.domain.conversations.entities import Conversation, Message
from chatwithgirl_api.domain.conversations.entities import ConversationSource as ConversationSource
from chatwithgirl_api.domain.conversations.entities import SenderType as SenderType
from chatwithgirl_api.domain.shared.time_values import normalize_utc
from chatwithgirl_api.shared.errors import ConflictError, NotFoundError, ValidationError

_SPEAKER_LINE = re.compile(r"^([^：:]{1,30})[：:](.*)$")


@dataclass(frozen=True, slots=True)
class ConversationView:
    """可供客户端读取的会话档案与时间范围。"""

    public_id: UUID
    contact_id: UUID
    title: str
    source: ConversationSource
    started_at: datetime | None
    last_message_at: datetime | None
    created_at: datetime
    updated_at: datetime

    # 将会话实体转换为独立于事务的响应快照。
    @classmethod
    def from_conversation(cls, conversation: Conversation) -> "ConversationView":
        return cls(
            public_id=conversation.public_id,
            contact_id=conversation.contact_id,
            title=conversation.title,
            source=conversation.source,
            started_at=conversation.started_at,
            last_message_at=conversation.last_message_at,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
        )


@dataclass(frozen=True, slots=True)
class MessageDraft:
    """完成发送方校正、可提交到目标会话的文本消息。"""

    sender_type: SenderType
    content: str
    sent_at: datetime | None
    source: ConversationSource
    import_key: UUID | None

    # 为指定了客户端导入标识的消息生成可在当前会话中重用的键。
    @property
    def raw_hash(self) -> str | None:
        return None if self.import_key is None else f"import-key:{self.import_key}"


@dataclass(frozen=True, slots=True)
class MessageView:
    """客户端可见的消息内容与排序信息。"""

    public_id: UUID
    sender_type: SenderType
    content: str
    content_type: str
    source: ConversationSource
    sent_at: datetime | None
    created_at: datetime

    # 转换消息快照，避免暴露仓储内部去重键。
    @classmethod
    def from_message(cls, message: Message) -> "MessageView":
        return cls(
            public_id=message.public_id,
            sender_type=message.sender_type,
            content=message.content,
            content_type=message.content_type,
            source=message.source,
            sent_at=message.sent_at,
            created_at=message.created_at,
        )


@dataclass(frozen=True, slots=True)
class MessageImportResult:
    """批次新写入的消息与跳过的重复条数。"""

    messages: list[MessageView]
    skipped: int


@dataclass(frozen=True, slots=True)
class ParsedMessage:
    """从带说话人标记的文本中解析出的消息行。"""

    sender_label: str
    sender_type: SenderType
    content: str


# 查询交互可见的联系人，待永久删除数据与不存在数据使用同一错误。
def _require_visible_contact(uow: UnitOfWork, contact_id: UUID) -> None:
    if uow.contacts.get(contact_id) is None:
        raise NotFoundError(user_message="未找到联系人。")


# 校验联系人可见性并读取其作用域内的会话。
def _require_conversation(uow: UnitOfWork, contact_id: UUID, conversation_id: UUID) -> Conversation:
    _require_visible_contact(uow, contact_id)
    conversation = uow.conversations.get(contact_id, conversation_id)
    if conversation is None:
        raise NotFoundError(user_message="未找到会话。")
    return conversation


# 比对由客户端导入标识关联的实际消息内容与来源。
def _matches_import(existing: Message, candidate: Message) -> bool:
    return (
        existing.sender_type == candidate.sender_type
        and existing.content == candidate.content
        and existing.content_type == candidate.content_type
        and existing.source == candidate.source
        and existing.sent_at == candidate.sent_at
    )


# 将连续聊天文本按行首说话人标记拆分，续行并入当前消息。
def parse_chat_text(text: str) -> list[ParsedMessage]:
    if not isinstance(text, str) or not text.strip():
        raise ValidationError(user_message="请粘贴聊天文本。")
    messages: list[ParsedMessage] = []
    current_label: str | None = None
    current_content: list[str] = []
    for line in text.splitlines():
        stripped_line = line.strip()
        if not stripped_line:
            if current_label is not None and current_content:
                current_content.append("")
            continue
        speaker_match = _SPEAKER_LINE.match(stripped_line)
        label = speaker_match.group(1).strip() if speaker_match is not None else ""
        content = speaker_match.group(2).strip() if speaker_match is not None else ""
        if label and label[0].isdigit():
            label = ""
        if label:
            if current_label is not None:
                normalized_content = "\n".join(current_content).strip()
                if normalized_content:
                    messages.append(
                        ParsedMessage(
                            current_label,
                            SenderType.OWNER if current_label == "我" else SenderType.CONTACT,
                            normalized_content,
                        )
                    )
            current_label = label
            current_content = [content.strip()] if content.strip() else []
        elif current_label is not None:
            current_content.append(stripped_line)
        else:
            raise ValidationError(user_message="每段聊天消息都需要“我：”或联系人名称作为开头。")
    if current_label is not None:
        normalized_content = "\n".join(current_content).strip()
        if normalized_content:
            messages.append(
                ParsedMessage(
                    current_label,
                    SenderType.OWNER if current_label == "我" else SenderType.CONTACT,
                    normalized_content,
                )
            )
    if not messages:
        raise ValidationError(user_message="没有解析到有效的聊天消息。")
    return messages


class ConversationService:
    """在联系人范围内管理会话并原子导入文本消息。"""

    # 使用工作单元工厂为每个会话操作建立独立事务。
    def __init__(self, unit_of_work: Callable[[], UnitOfWork]) -> None:
        self._unit_of_work = unit_of_work

    # 为指定联系人建立空会话。
    def create(
        self, contact_id: UUID, *, title: str, source: ConversationSource
    ) -> ConversationView:
        with self._unit_of_work() as uow:
            _require_visible_contact(uow, contact_id)
            conversation = Conversation.create(
                public_id=uuid4(),
                contact_id=contact_id,
                title=title,
                source=source,
                now=datetime.now(UTC),
            )
            uow.conversations.add(conversation)
            uow.commit()
        return ConversationView.from_conversation(conversation)

    # 按最后活动时间列出指定联系人名下的会话。
    def list_conversations(self, contact_id: UUID) -> list[ConversationView]:
        with self._unit_of_work() as uow:
            _require_visible_contact(uow, contact_id)
            return [
                ConversationView.from_conversation(conversation)
                for conversation in uow.conversations.list_for_contact(contact_id)
            ]

    # 读取指定联系人下的单个会话。
    def get(self, contact_id: UUID, conversation_id: UUID) -> ConversationView:
        with self._unit_of_work() as uow:
            return ConversationView.from_conversation(
                _require_conversation(uow, contact_id, conversation_id)
            )

    # 更新会话标题，内容相同时跳过持久化。
    def rename(self, contact_id: UUID, conversation_id: UUID, *, title: str) -> ConversationView:
        with self._unit_of_work() as uow:
            conversation = _require_conversation(uow, contact_id, conversation_id)
            if conversation.rename(title, now=datetime.now(UTC)):
                uow.conversations.save(conversation)
                uow.commit()
            return ConversationView.from_conversation(conversation)

    # 按会话和有效消息时间检索最近一段历史。
    def list_messages(
        self,
        contact_id: UUID,
        conversation_id: UUID,
        *,
        limit: int,
        since: datetime | None = None,
        before: datetime | None = None,
    ) -> list[MessageView]:
        start = normalize_utc(since, "since") if since is not None else None
        end = normalize_utc(before, "before") if before is not None else None
        if start is not None and end is not None and start >= end:
            raise ValidationError(user_message="起始时间必须早于结束时间。")
        with self._unit_of_work() as uow:
            _require_conversation(uow, contact_id, conversation_id)
            return [
                MessageView.from_message(message)
                for message in uow.messages.list_recent(
                    contact_id,
                    conversation_id,
                    limit=limit,
                    since=start,
                    before=end,
                )
            ]

    # 原子保存通过校验的非重复消息，并同步更新会话首末消息时间。
    def import_messages(
        self, contact_id: UUID, conversation_id: UUID, drafts: Sequence[MessageDraft]
    ) -> MessageImportResult:
        with self._unit_of_work() as uow:
            conversation = _require_conversation(uow, contact_id, conversation_id)
            now = datetime.now(UTC)
            candidates = [
                Message.create(
                    public_id=uuid4(),
                    conversation_id=conversation_id,
                    contact_id=contact_id,
                    sender_type=draft.sender_type,
                    content=draft.content,
                    now=now,
                    sent_at=draft.sent_at,
                    source=draft.source,
                    raw_hash=draft.raw_hash,
                )
                for draft in drafts
            ]
            raw_hashes = [
                message.raw_hash for message in candidates if message.raw_hash is not None
            ]
            seen = uow.messages.find_imported(contact_id, conversation_id, raw_hashes)
            new_messages: list[Message] = []
            for message in candidates:
                if message.raw_hash is not None:
                    existing = seen.get(message.raw_hash)
                    if existing is not None:
                        if not _matches_import(existing, message):
                            raise ConflictError(user_message="导入标识已用于不同的消息。")
                        continue
                    seen[message.raw_hash] = message
                conversation.register_message(message, now=now)
                new_messages.append(message)

            if new_messages:
                uow.conversations.save(conversation)
                uow.messages.add_many(contact_id, conversation_id, new_messages)
                uow.commit()
            return MessageImportResult(
                messages=[MessageView.from_message(message) for message in new_messages],
                skipped=len(drafts) - len(new_messages),
            )
