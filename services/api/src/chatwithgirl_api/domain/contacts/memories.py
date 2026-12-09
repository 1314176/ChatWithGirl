# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:26
# @Author: MrWu
# @File: memories.py
# @Software: Codex


import math
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from chatwithgirl_api.domain.shared.identifiers import require_uuid
from chatwithgirl_api.domain.shared.time_values import normalize_utc
from chatwithgirl_api.shared.errors import ConflictError, ValidationError


class MemoryType(StrEnum):
    """联系人长期记忆的业务类型。"""

    FACT = "fact"
    PREFERENCE = "preference"
    EVENT = "event"
    TOPIC = "topic"
    BOUNDARY = "boundary"
    RELATIONSHIP_NOTE = "relationship_note"


class MemoryStatus(StrEnum):
    """联系人记忆的生命周期状态。"""

    ACTIVE = "active"
    SUPERSEDED = "superseded"
    DELETED = "deleted"


# 规范化记忆键和值并拒绝空白文本。
def _normalize_memory_text(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(internal_message=f"字段 {field_name} 必须是非空字符串。")
    return value.strip()


# 校验记忆置信度位于闭区间零到一。
def _normalize_confidence(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(internal_message="字段 confidence 必须是数字。")
    normalized_value = float(value)
    if not math.isfinite(normalized_value) or not 0.0 <= normalized_value <= 1.0:
        raise ValidationError(internal_message="字段 confidence 必须位于 0 到 1 之间。")
    return normalized_value


@dataclass(slots=True)
class ContactMemory:
    """携带来源、置信度和有效期的联系人长期记忆。"""

    public_id: UUID
    contact_id: UUID
    memory_type: MemoryType
    memory_key: str
    memory_value: str
    confidence: float
    source_message_id: UUID | None
    status: MemoryStatus
    valid_from: datetime | None
    valid_to: datetime | None
    created_at: datetime
    updated_at: datetime

    # 校验记忆来源、置信度、生命周期与时间轴不变量。
    def __post_init__(self) -> None:
        require_uuid(self.public_id, "public_id")
        require_uuid(self.contact_id, "contact_id")
        if not isinstance(self.memory_type, MemoryType):
            raise ValidationError(internal_message="字段 memory_type 无效。")
        self.memory_key = _normalize_memory_text(self.memory_key, "memory_key")
        self.memory_value = _normalize_memory_text(self.memory_value, "memory_value")
        self.confidence = _normalize_confidence(self.confidence)
        if self.source_message_id is not None:
            require_uuid(self.source_message_id, "source_message_id")
        if not isinstance(self.status, MemoryStatus):
            raise ValidationError(internal_message="字段 status 无效。")
        if self.status is MemoryStatus.ACTIVE and self.source_message_id is None:
            raise ValidationError(internal_message="活动记忆必须携带来源消息。")
        if self.valid_from is not None:
            self.valid_from = normalize_utc(self.valid_from, "valid_from")
        if self.valid_to is not None:
            self.valid_to = normalize_utc(self.valid_to, "valid_to")
        if (
            self.valid_from is not None
            and self.valid_to is not None
            and self.valid_to < self.valid_from
        ):
            raise ValidationError(internal_message="valid_to 不能早于 valid_from。")
        self.created_at = normalize_utc(self.created_at, "created_at")
        self.updated_at = normalize_utc(self.updated_at, "updated_at")
        if self.updated_at < self.created_at:
            raise ValidationError(internal_message="updated_at 不能早于 created_at。")

    # 创建一条活动状态且带来源消息的联系人记忆。
    @classmethod
    def create(
        cls,
        *,
        public_id: UUID,
        contact_id: UUID,
        memory_type: MemoryType,
        memory_key: str,
        memory_value: str,
        confidence: float,
        source_message_id: UUID,
        now: datetime,
        valid_from: datetime | None = None,
    ) -> "ContactMemory":
        """创建可安全进入上下文的活动记忆。"""
        normalized_now = normalize_utc(now, "now")
        return cls(
            public_id=public_id,
            contact_id=contact_id,
            memory_type=memory_type,
            memory_key=memory_key,
            memory_value=memory_value,
            confidence=confidence,
            source_message_id=source_message_id,
            status=MemoryStatus.ACTIVE,
            valid_from=valid_from,
            valid_to=None,
            created_at=normalized_now,
            updated_at=normalized_now,
        )

    # 判断记忆在指定时间是否可以进入联系人上下文。
    def is_active_at(self, moment: datetime) -> bool:
        """同时依据状态和有效期判断记忆是否有效。"""
        normalized_moment = normalize_utc(moment, "moment")
        if self.status is not MemoryStatus.ACTIVE:
            return False
        if self.valid_from is not None and normalized_moment < self.valid_from:
            return False
        return self.valid_to is None or normalized_moment <= self.valid_to

    # 将旧记忆标记为被新事实取代并结束有效期。
    def supersede(self, *, now: datetime) -> bool:
        """结束活动记忆，保留其历史证据用于审计。"""
        if self.status is MemoryStatus.SUPERSEDED:
            return False
        if self.status is MemoryStatus.DELETED:
            raise ConflictError(user_message="已删除的记忆不能再被替代。")
        normalized_now = self._validated_change_time(now)
        self.status = MemoryStatus.SUPERSEDED
        self.valid_to = normalized_now
        self.updated_at = normalized_now
        return True

    # 将记忆标记为删除并保留最小审计状态。
    def mark_deleted(self, *, now: datetime) -> bool:
        """停止使用记忆而不在领域层执行物理删除。"""
        if self.status is MemoryStatus.DELETED:
            return False
        normalized_now = self._validated_change_time(now)
        self.status = MemoryStatus.DELETED
        self.valid_to = normalized_now
        self.updated_at = normalized_now
        return True

    # 确保记忆生命周期时间不会倒退。
    def _validated_change_time(self, now: datetime) -> datetime:
        normalized_now = normalize_utc(now, "now")
        if normalized_now < self.updated_at:
            raise ValidationError(internal_message="变更时间不能早于当前 updated_at。")
        return normalized_now
