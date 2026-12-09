# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:14
# @Author: MrWu
# @File: test_contact.py
# @Software: Codex


from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from chatwithgirl_api.domain.contacts.entities import Contact, RelationshipStage
from chatwithgirl_api.shared.errors import ConflictError, ValidationError

_CONTACT_ID = UUID("12345678-1234-5678-1234-567812345678")
_CREATED_AT = datetime(2026, 8, 17, 12, 0, tzinfo=UTC)


# 创建供各领域行为测试复用的联系人实体。
def _create_contact() -> Contact:
    return Contact.create(
        public_id=_CONTACT_ID,
        display_name="  小A  ",
        alias="  同事  ",
        now=_CREATED_AT,
    )


# 验证新联系人会规范化文本并保持活动状态。
def test_create_contact_normalizes_profile() -> None:
    contact = _create_contact()

    assert contact.display_name == "小A"
    assert contact.alias == "同事"
    assert contact.relationship_stage is RelationshipStage.UNKNOWN
    assert contact.is_archived is False
    assert contact.is_pending_deletion is False
    assert contact.created_at == _CREATED_AT


# 验证联系人名称不能为空白文本。
def test_create_contact_rejects_blank_display_name() -> None:
    with pytest.raises(ValidationError):
        Contact.create(public_id=_CONTACT_ID, display_name="  ", now=_CREATED_AT)


# 验证领域时间必须包含时区。
def test_create_contact_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError):
        Contact.create(
            public_id=_CONTACT_ID,
            display_name="小A",
            now=datetime(2026, 8, 17, 12, 0),
        )


# 验证资料未变化时不会产生无意义更新时间写入。
def test_update_profile_skips_unchanged_values() -> None:
    contact = _create_contact()

    changed = contact.update_profile(
        display_name="小A",
        alias="同事",
        notes="",
        now=_CREATED_AT + timedelta(minutes=1),
    )

    assert changed is False
    assert contact.updated_at == _CREATED_AT


# 验证资料与关系阶段实际变化时会同步更新领域状态。
def test_update_profile_and_relationship_stage_apply_changes() -> None:
    contact = _create_contact()
    profile_updated_at = _CREATED_AT + timedelta(minutes=1)
    stage_updated_at = _CREATED_AT + timedelta(minutes=2)

    assert (
        contact.update_profile(
            display_name="小B",
            alias="朋友",
            notes="大学同学",
            now=profile_updated_at,
        )
        is True
    )
    assert contact.display_name == "小B"
    assert contact.alias == "朋友"
    assert contact.notes == "大学同学"
    assert contact.updated_at == profile_updated_at

    assert (
        contact.change_relationship_stage(
            RelationshipStage.FAMILIAR,
            now=stage_updated_at,
        )
        is True
    )
    assert (
        contact.change_relationship_stage(
            RelationshipStage.FAMILIAR,
            now=stage_updated_at,
        )
        is False
    )
    assert contact.relationship_stage is RelationshipStage.FAMILIAR
    assert contact.updated_at == stage_updated_at


# 验证归档与恢复只在状态实际改变时更新时间。
def test_archive_and_restore_are_idempotent() -> None:
    contact = _create_contact()
    archived_at = _CREATED_AT + timedelta(minutes=1)
    restored_at = _CREATED_AT + timedelta(minutes=2)

    assert contact.archive(now=archived_at) is True
    assert contact.archive(now=restored_at) is False
    assert contact.updated_at == archived_at
    assert contact.restore(now=restored_at) is True
    assert contact.is_archived is False
    assert contact.updated_at == restored_at


# 验证活动联系人执行恢复操作时不会产生状态变更。
def test_restore_skips_active_contact() -> None:
    contact = _create_contact()

    assert contact.restore(now=_CREATED_AT + timedelta(minutes=1)) is False
    assert contact.updated_at == _CREATED_AT


# 验证软删除后普通资料和关系阶段均不可继续修改。
def test_pending_deletion_blocks_regular_changes() -> None:
    contact = _create_contact()
    deleted_at = _CREATED_AT + timedelta(minutes=1)

    assert contact.mark_for_deletion(now=deleted_at) is True
    assert contact.mark_for_deletion(now=deleted_at) is False
    assert contact.is_pending_deletion is True
    assert contact.is_archived is True
    assert contact.deleted_at == deleted_at

    with pytest.raises(ConflictError):
        contact.change_relationship_stage(RelationshipStage.FAMILIAR, now=deleted_at)


# 验证实体更新时间不能发生倒退。
def test_contact_rejects_time_regression() -> None:
    contact = _create_contact()

    with pytest.raises(ValidationError):
        contact.archive(now=_CREATED_AT - timedelta(seconds=1))
