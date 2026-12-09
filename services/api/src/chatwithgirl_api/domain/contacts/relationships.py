# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:26
# @Author: MrWu
# @File: relationships.py
# @Software: Codex


from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from chatwithgirl_api.domain.contacts.entities import RelationshipStage
from chatwithgirl_api.domain.shared.identifiers import require_uuid
from chatwithgirl_api.domain.shared.time_values import normalize_utc
from chatwithgirl_api.shared.errors import ValidationError


# 校验可选关系指标位于零到一百之间。
def _normalize_metric(value: int | None, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
        raise ValidationError(internal_message=f"字段 {field_name} 必须位于 0 到 100 之间。")
    return value


# 校验关系快照至少包含一条可追溯消息证据。
def _normalize_evidence(message_ids: Sequence[UUID]) -> tuple[UUID, ...]:
    evidence = tuple(message_ids)
    if not evidence:
        raise ValidationError(internal_message="关系快照必须包含至少一条消息证据。")
    for message_id in evidence:
        require_uuid(message_id, "evidence_message_id")
    return evidence


@dataclass(frozen=True, slots=True)
class RelationshipSnapshot:
    """仅描述有证据的关系状态，不直接修改联系人关系阶段。"""

    public_id: UUID
    contact_id: UUID
    stage: RelationshipStage
    contact_initiative: int | None
    owner_initiative: int | None
    warmth: int | None
    reciprocity: int | None
    summary: str
    evidence_message_ids: tuple[UUID, ...]
    created_at: datetime

    # 校验关系指标、证据来源和创建时间。
    def __post_init__(self) -> None:
        require_uuid(self.public_id, "public_id")
        require_uuid(self.contact_id, "contact_id")
        if not isinstance(self.stage, RelationshipStage):
            raise ValidationError(internal_message="字段 stage 无效。")
        object.__setattr__(
            self,
            "contact_initiative",
            _normalize_metric(self.contact_initiative, "contact_initiative"),
        )
        object.__setattr__(
            self,
            "owner_initiative",
            _normalize_metric(self.owner_initiative, "owner_initiative"),
        )
        object.__setattr__(self, "warmth", _normalize_metric(self.warmth, "warmth"))
        object.__setattr__(
            self,
            "reciprocity",
            _normalize_metric(self.reciprocity, "reciprocity"),
        )
        if not isinstance(self.summary, str):
            raise ValidationError(internal_message="字段 summary 必须是字符串。")
        object.__setattr__(
            self,
            "evidence_message_ids",
            _normalize_evidence(self.evidence_message_ids),
        )
        object.__setattr__(self, "created_at", normalize_utc(self.created_at, "created_at"))

    # 创建一份不会直接推进联系人关系阶段的证据快照。
    @classmethod
    def create(
        cls,
        *,
        public_id: UUID,
        contact_id: UUID,
        stage: RelationshipStage,
        evidence_message_ids: Sequence[UUID],
        now: datetime,
        contact_initiative: int | None = None,
        owner_initiative: int | None = None,
        warmth: int | None = None,
        reciprocity: int | None = None,
        summary: str = "",
    ) -> "RelationshipSnapshot":
        """基于消息证据创建不可变关系快照。"""
        return cls(
            public_id=public_id,
            contact_id=contact_id,
            stage=stage,
            contact_initiative=contact_initiative,
            owner_initiative=owner_initiative,
            warmth=warmth,
            reciprocity=reciprocity,
            summary=summary,
            evidence_message_ids=tuple(evidence_message_ids),
            created_at=now,
        )
