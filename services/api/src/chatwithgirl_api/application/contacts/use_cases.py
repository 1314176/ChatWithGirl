# -*- coding: utf-8 -*-
# @Time: 2026/12/09 10:37
# @Author: MrWu
# @File: use_cases.py
# @Software: Codex


from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from chatwithgirl_api.application.unit_of_work import UnitOfWork
from chatwithgirl_api.domain.contacts.entities import Contact
from chatwithgirl_api.domain.contacts.entities import RelationshipStage as RelationshipStage
from chatwithgirl_api.shared.errors import ConflictError, NotFoundError


@dataclass(frozen=True, slots=True)
class ContactProfile:
    """新增或更新联系人时提交的完整档案。"""

    display_name: str
    alias: str | None
    notes: str
    relationship_stage: RelationshipStage


@dataclass(frozen=True, slots=True)
class ContactView:
    """客户端可见的联系人数据，以公开 UUID 标识。"""

    public_id: UUID
    display_name: str
    alias: str | None
    notes: str
    relationship_stage: RelationshipStage
    is_archived: bool
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime

    # 将领域实体转换为独立于事务的联系人快照。
    @classmethod
    def from_contact(cls, contact: Contact) -> "ContactView":
        return cls(
            public_id=contact.public_id,
            display_name=contact.display_name,
            alias=contact.alias,
            notes=contact.notes,
            relationship_stage=contact.relationship_stage,
            is_archived=contact.is_archived,
            deleted_at=contact.deleted_at,
            created_at=contact.created_at,
            updated_at=contact.updated_at,
        )


# 查询联系人并将缺失和默认不可见的待删除联系人统一映射为未找到。
def _require_contact(
    uow: UnitOfWork, contact_id: UUID, *, include_deleted: bool = False
) -> Contact:
    contact = uow.contacts.get(contact_id, include_deleted=include_deleted)
    if contact is None:
        raise NotFoundError(user_message="未找到联系人。")
    return contact


class ContactService:
    """联系人档案及生命周期用例，每个操作使用独立工作单元。"""

    # 注入工作单元工厂，供每次联系人操作独立获取事务。
    def __init__(self, unit_of_work: Callable[[], UnitOfWork]) -> None:
        self._unit_of_work = unit_of_work

    # 创建新的活动联系人并提交事务。
    def create(self, profile: ContactProfile) -> ContactView:
        contact = Contact.create(
            public_id=uuid4(),
            display_name=profile.display_name,
            alias=profile.alias,
            notes=profile.notes,
            relationship_stage=profile.relationship_stage,
            now=datetime.now(UTC),
        )
        with self._unit_of_work() as uow:
            uow.contacts.add(contact)
            uow.commit()
        return ContactView.from_contact(contact)

    # 按公开标识读取联系人，可显式查询待删除记录。
    def get(self, contact_id: UUID, *, include_deleted: bool = False) -> ContactView:
        with self._unit_of_work() as uow:
            return ContactView.from_contact(
                _require_contact(uow, contact_id, include_deleted=include_deleted)
            )

    # 根据可见性选项列出联系人快照。
    def list(
        self, *, include_archived: bool = False, include_deleted: bool = False
    ) -> list[ContactView]:
        with self._unit_of_work() as uow:
            return [
                ContactView.from_contact(contact)
                for contact in uow.contacts.list(
                    include_archived=include_archived, include_deleted=include_deleted
                )
            ]

    # 原子更新联系人档案、关系阶段及归档状态，跳过无变化写入。
    def update(
        self, contact_id: UUID, profile: ContactProfile, *, is_archived: bool | None = None
    ) -> ContactView:
        with self._unit_of_work() as uow:
            contact = _require_contact(uow, contact_id, include_deleted=True)
            now = datetime.now(UTC)
            profile_changed = contact.update_profile(
                display_name=profile.display_name, alias=profile.alias, notes=profile.notes, now=now
            )
            stage_changed = contact.change_relationship_stage(profile.relationship_stage, now=now)
            archive_changed = False
            if is_archived is True:
                archive_changed = contact.archive(now=now)
            elif is_archived is False:
                archive_changed = contact.restore(now=now)
            if profile_changed or stage_changed or archive_changed:
                uow.contacts.save(contact)
                uow.commit()
            return ContactView.from_contact(contact)

    # 标记联系人待永久删除，重复请求不更新删除时间。
    def mark_for_deletion(self, contact_id: UUID) -> None:
        with self._unit_of_work() as uow:
            contact = _require_contact(uow, contact_id, include_deleted=True)
            if contact.mark_for_deletion(now=datetime.now(UTC)):
                uow.contacts.save(contact)
                uow.commit()

    # 仅在明确确认后永久删除已处于待删除状态的联系人。
    def delete_permanently(self, contact_id: UUID, *, confirmed: bool) -> None:
        if not confirmed:
            raise ConflictError(user_message="请明确确认永久删除。")
        with self._unit_of_work() as uow:
            contact = _require_contact(uow, contact_id, include_deleted=True)
            if not contact.is_pending_deletion:
                raise ConflictError(user_message="请先将联系人标记为待永久删除。")
            uow.contacts.delete_permanently(contact_id)
            uow.commit()
