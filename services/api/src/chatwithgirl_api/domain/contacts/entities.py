# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:14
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


class RelationshipStage(StrEnum):
    """联系人关系阶段的稳定领域枚举。"""

    UNKNOWN = "unknown"
    STRANGER = "stranger"
    NEW_CONTACT = "new_contact"
    FAMILIAR = "familiar"
    MUTUAL_INTEREST = "mutual_interest"
    DATING = "dating"
    STABLE = "stable"


# 规范化必填文本并拒绝空白内容。
def _normalize_required_text(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            user_message="联系人名称不能为空。",
            internal_message=f"字段 {field_name} 必须是非空字符串。",
        )
    return value.strip()


# 规范化可选文本，空白内容统一视为未设置。
def _normalize_optional_text(value: str | None, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(internal_message=f"字段 {field_name} 必须是字符串或 None。")
    normalized_value = value.strip()
    return normalized_value or None


@dataclass(slots=True)
class Contact:
    """维护联系人档案、关系阶段和删除生命周期的领域实体。"""

    public_id: UUID
    display_name: str
    alias: str | None
    notes: str
    relationship_stage: RelationshipStage
    is_archived: bool
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime

    # 校验并规范化从创建流程或持久化适配器进入的实体状态。
    def __post_init__(self) -> None:
        require_uuid(self.public_id, "public_id")
        self.display_name = _normalize_required_text(self.display_name, "display_name")
        self.alias = _normalize_optional_text(self.alias, "alias")
        if not isinstance(self.notes, str):
            raise ValidationError(internal_message="字段 notes 必须是字符串。")
        if not isinstance(self.relationship_stage, RelationshipStage):
            raise ValidationError(internal_message="字段 relationship_stage 无效。")
        self.created_at = normalize_utc(self.created_at, "created_at")
        self.updated_at = normalize_utc(self.updated_at, "updated_at")
        if self.updated_at < self.created_at:
            raise ValidationError(internal_message="updated_at 不能早于 created_at。")
        if self.deleted_at is not None:
            self.deleted_at = normalize_utc(self.deleted_at, "deleted_at")
            if self.deleted_at < self.created_at:
                raise ValidationError(internal_message="deleted_at 不能早于 created_at。")

    # 创建一个处于活动状态的新联系人。
    @classmethod
    def create(
        cls,
        *,
        public_id: UUID,
        display_name: str,
        now: datetime,
        alias: str | None = None,
        notes: str = "",
        relationship_stage: RelationshipStage = RelationshipStage.UNKNOWN,
    ) -> "Contact":
        """使用应用层提供的 UUID 和时间创建联系人。"""
        normalized_now = normalize_utc(now, "now")
        return cls(
            public_id=public_id,
            display_name=display_name,
            alias=alias,
            notes=notes,
            relationship_stage=relationship_stage,
            is_archived=False,
            deleted_at=None,
            created_at=normalized_now,
            updated_at=normalized_now,
        )

    # 判断联系人是否正在等待永久删除。
    @property
    def is_pending_deletion(self) -> bool:
        """返回联系人是否已执行软删除。"""
        return self.deleted_at is not None

    # 更新联系人名称、别名和备注，无变化时跳过时间写入。
    def update_profile(
        self,
        *,
        display_name: str,
        alias: str | None,
        notes: str,
        now: datetime,
    ) -> bool:
        """更新用户可编辑的联系人基础资料。"""
        self._ensure_mutable()
        normalized_name = _normalize_required_text(display_name, "display_name")
        normalized_alias = _normalize_optional_text(alias, "alias")
        if not isinstance(notes, str):
            raise ValidationError(internal_message="字段 notes 必须是字符串。")
        if (normalized_name, normalized_alias, notes) == (
            self.display_name,
            self.alias,
            self.notes,
        ):
            return False
        self.display_name = normalized_name
        self.alias = normalized_alias
        self.notes = notes
        self._touch(now)
        return True

    # 修改关系阶段，无变化时不更新实体时间。
    def change_relationship_stage(self, stage: RelationshipStage, *, now: datetime) -> bool:
        """应用经过人工确认的关系阶段变更。"""
        self._ensure_mutable()
        if not isinstance(stage, RelationshipStage):
            raise ValidationError(internal_message="字段 relationship_stage 无效。")
        if stage is self.relationship_stage:
            return False
        self.relationship_stage = stage
        self._touch(now)
        return True

    # 归档联系人，无变化时跳过时间写入。
    def archive(self, *, now: datetime) -> bool:
        """将联系人从默认活动列表中隐藏。"""
        self._ensure_mutable()
        if self.is_archived:
            return False
        self.is_archived = True
        self._touch(now)
        return True

    # 恢复已归档联系人，无变化时跳过时间写入。
    def restore(self, *, now: datetime) -> bool:
        """将已归档联系人恢复到活动列表。"""
        self._ensure_mutable()
        if not self.is_archived:
            return False
        self.is_archived = False
        self._touch(now)
        return True

    # 将联系人标记为待永久删除并从活动列表隐藏。
    def mark_for_deletion(self, *, now: datetime) -> bool:
        """执行联系人软删除，实际级联删除由显式用例完成。"""
        if self.is_pending_deletion:
            return False
        normalized_now = self._validated_change_time(now)
        self.deleted_at = normalized_now
        self.is_archived = True
        self.updated_at = normalized_now
        return True

    # 阻止对待永久删除联系人的普通资料修改。
    def _ensure_mutable(self) -> None:
        if self.is_pending_deletion:
            raise ConflictError(user_message="待永久删除的联系人不能继续修改。")

    # 校验变更时间并刷新更新时间。
    def _touch(self, now: datetime) -> None:
        self.updated_at = self._validated_change_time(now)

    # 确保实体时间轴不会因错误时钟发生倒退。
    def _validated_change_time(self, now: datetime) -> datetime:
        normalized_now = normalize_utc(now, "now")
        if normalized_now < self.updated_at:
            raise ValidationError(internal_message="变更时间不能早于当前 updated_at。")
        return normalized_now
