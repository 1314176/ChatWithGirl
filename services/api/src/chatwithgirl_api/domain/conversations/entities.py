# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:20
# @Author: MrWu
# @File: entities.py
# @Software: Codex


from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from chatwithgirl_api.domain.shared.identifiers import require_uuid
from chatwithgirl_api.domain.shared.time_values import normalize_utc
from chatwithgirl_api.shared.errors import ConflictError, ValidationError


class ConversationSource(StrEnum):
    """会话及消息进入应用的来源。"""

    MANUAL = "manual"
    CLIPBOARD = "clipboard"
    SCREENSHOT = "screenshot"
    IMPORT = "import"


class SenderType(StrEnum):
    """消息发送方在当前会话中的角色。"""

    OWNER = "owner"
    CONTACT = "contact"
    SYSTEM = "system"


class ContentType(StrEnum):
    """消息正文的数据类型。"""

    TEXT = "text"
    IMAGE = "image"
    VOICE_TRANSCRIPT = "voice_transcript"
    SYSTEM_NOTE = "system_note"


# 规范化允许为空的会话标题。
def _normalize_title(value: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(internal_message="字段 title 必须是字符串。")
    return value.strip()


# 规范化可选消息哈希，空白内容视为未提供。
def _normalize_raw_hash(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(internal_message="字段 raw_hash 必须是字符串或 None。")
    normalized_value = value.strip()
    return normalized_value or None


@dataclass(slots=True)
class Message:
    """保留原始聊天正文及其联系人作用域的消息实体。"""

    public_id: UUID
    conversation_id: UUID
    contact_id: UUID
    sender_type: SenderType
    content: str
    content_type: ContentType
    sent_at: datetime | None
    source: ConversationSource
    raw_hash: str | None
    created_at: datetime

    # 校验消息作用域、枚举和值对象并统一时间格式。
    def __post_init__(self) -> None:
        require_uuid(self.public_id, "public_id")
        require_uuid(self.conversation_id, "conversation_id")
        require_uuid(self.contact_id, "contact_id")
        if not isinstance(self.sender_type, SenderType):
            raise ValidationError(internal_message="字段 sender_type 无效。")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValidationError(user_message="消息内容不能为空。")
        if not isinstance(self.content_type, ContentType):
            raise ValidationError(internal_message="字段 content_type 无效。")
        if not isinstance(self.source, ConversationSource):
            raise ValidationError(internal_message="字段 source 无效。")
        if self.sent_at is not None:
            self.sent_at = normalize_utc(self.sent_at, "sent_at")
        self.raw_hash = _normalize_raw_hash(self.raw_hash)
        self.created_at = normalize_utc(self.created_at, "created_at")

    # 使用应用层提供的标识和时间创建不可跨联系人的消息。
    @classmethod
    def create(
        cls,
        *,
        public_id: UUID,
        conversation_id: UUID,
        contact_id: UUID,
        sender_type: SenderType,
        content: str,
        now: datetime,
        content_type: ContentType = ContentType.TEXT,
        sent_at: datetime | None = None,
        source: ConversationSource = ConversationSource.MANUAL,
        raw_hash: str | None = None,
    ) -> "Message":
        """创建一条保留原始正文的联系人作用域消息。"""
        return cls(
            public_id=public_id,
            conversation_id=conversation_id,
            contact_id=contact_id,
            sender_type=sender_type,
            content=content,
            content_type=content_type,
            sent_at=sent_at,
            source=source,
            raw_hash=raw_hash,
            created_at=now,
        )


@dataclass(slots=True)
class Conversation:
    """维护联系人作用域和消息时间范围的会话实体。"""

    public_id: UUID
    contact_id: UUID
    title: str
    source: ConversationSource
    started_at: datetime | None
    last_message_at: datetime | None
    created_at: datetime
    updated_at: datetime

    # 校验会话作用域、来源及时间轴不变量。
    def __post_init__(self) -> None:
        require_uuid(self.public_id, "public_id")
        require_uuid(self.contact_id, "contact_id")
        self.title = _normalize_title(self.title)
        if not isinstance(self.source, ConversationSource):
            raise ValidationError(internal_message="字段 source 无效。")
        if self.started_at is not None:
            self.started_at = normalize_utc(self.started_at, "started_at")
        if self.last_message_at is not None:
            self.last_message_at = normalize_utc(self.last_message_at, "last_message_at")
        self.created_at = normalize_utc(self.created_at, "created_at")
        self.updated_at = normalize_utc(self.updated_at, "updated_at")
        if self.updated_at < self.created_at:
            raise ValidationError(internal_message="updated_at 不能早于 created_at。")
        if (
            self.started_at is not None
            and self.last_message_at is not None
            and self.last_message_at < self.started_at
        ):
            raise ValidationError(internal_message="last_message_at 不能早于 started_at。")

    # 创建一个尚未包含消息的新会话。
    @classmethod
    def create(
        cls,
        *,
        public_id: UUID,
        contact_id: UUID,
        now: datetime,
        title: str = "",
        source: ConversationSource = ConversationSource.MANUAL,
    ) -> "Conversation":
        """创建属于指定联系人的空会话。"""
        normalized_now = normalize_utc(now, "now")
        return cls(
            public_id=public_id,
            contact_id=contact_id,
            title=title,
            source=source,
            started_at=None,
            last_message_at=None,
            created_at=normalized_now,
            updated_at=normalized_now,
        )

    # 修改会话标题，无变化时跳过更新时间写入。
    def rename(self, title: str, *, now: datetime) -> bool:
        """更新用户可见的会话标题。"""
        normalized_title = _normalize_title(title)
        if normalized_title == self.title:
            return False
        self.title = normalized_title
        self.updated_at = self._validated_change_time(now)
        return True

    # 将消息登记到会话并强制校验联系人和会话作用域。
    def register_message(self, message: Message, *, now: datetime) -> None:
        """更新会话的首末消息时间，不接收跨作用域消息。"""
        if message.contact_id != self.contact_id:
            raise ConflictError(user_message="消息与当前联系人不匹配。")
        if message.conversation_id != self.public_id:
            raise ConflictError(user_message="消息与当前会话不匹配。")
        message_time = message.sent_at or message.created_at
        if self.started_at is None or message_time < self.started_at:
            self.started_at = message_time
        if self.last_message_at is None or message_time > self.last_message_at:
            self.last_message_at = message_time
        self.updated_at = self._validated_change_time(now)

    # 确保会话更新时间不会因错误时钟发生倒退。
    def _validated_change_time(self, now: datetime) -> datetime:
        normalized_now = normalize_utc(now, "now")
        if normalized_now < self.updated_at:
            raise ValidationError(internal_message="变更时间不能早于当前 updated_at。")
        return normalized_now
