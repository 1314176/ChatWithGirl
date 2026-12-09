# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:26
# @Author: MrWu
# @File: test_relationships.py
# @Software: Codex


from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from uuid import UUID

import pytest

from chatwithgirl_api.domain.contacts.entities import RelationshipStage
from chatwithgirl_api.domain.contacts.relationships import RelationshipSnapshot
from chatwithgirl_api.shared.errors import ValidationError

_CONTACT_ID = UUID("12345678-1234-5678-1234-567812345678")
_SNAPSHOT_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
_MESSAGE_ID = UUID("11111111-2222-3333-4444-555555555555")
_NOW = datetime(2026, 8, 17, 12, 0, tzinfo=UTC)


# 验证关系快照携带证据且创建后不可变。
def test_relationship_snapshot_is_evidence_based_and_immutable() -> None:
    snapshot = RelationshipSnapshot.create(
        public_id=_SNAPSHOT_ID,
        contact_id=_CONTACT_ID,
        stage=RelationshipStage.FAMILIAR,
        evidence_message_ids=[_MESSAGE_ID],
        now=_NOW,
        warmth=72,
        reciprocity=68,
        summary="交流稳定",
    )

    assert snapshot.evidence_message_ids == (_MESSAGE_ID,)
    assert snapshot.warmth == 72
    with pytest.raises(FrozenInstanceError):
        snapshot.summary = "不允许修改"  # type: ignore[misc]  # 验证冻结实体拒绝修改


# 验证缺少证据时不能创建关系快照。
def test_relationship_snapshot_requires_evidence() -> None:
    with pytest.raises(ValidationError):
        RelationshipSnapshot.create(
            public_id=_SNAPSHOT_ID,
            contact_id=_CONTACT_ID,
            stage=RelationshipStage.UNKNOWN,
            evidence_message_ids=[],
            now=_NOW,
        )


# 验证关系指标必须位于零到一百之间。
def test_relationship_snapshot_rejects_invalid_metric() -> None:
    with pytest.raises(ValidationError):
        RelationshipSnapshot.create(
            public_id=_SNAPSHOT_ID,
            contact_id=_CONTACT_ID,
            stage=RelationshipStage.FAMILIAR,
            evidence_message_ids=[_MESSAGE_ID],
            now=_NOW,
            warmth=101,
        )
