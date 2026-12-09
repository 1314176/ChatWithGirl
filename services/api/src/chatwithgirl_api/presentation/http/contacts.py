# -*- coding: utf-8 -*-
# @Time: 2026/12/09 10:37
# @Author: MrWu
# @File: contacts.py
# @Software: Codex


from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from chatwithgirl_api.application.contacts.use_cases import (
    ContactProfile,
    ContactService,
    ContactView,
    RelationshipStage,
)
from chatwithgirl_api.presentation.http.errors import ErrorResponse

router = APIRouter(
    prefix="/contacts",
    tags=["联系人"],
    responses={
        HTTPStatus.NOT_FOUND: {"model": ErrorResponse, "description": "未找到联系人"},
        HTTPStatus.CONFLICT: {"model": ErrorResponse, "description": "联系人状态冲突"},
    },
)


class ContactProfileRequest(BaseModel):
    """联系人的可编辑档案字段。"""

    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=200)
    alias: str | None = Field(default=None, max_length=200)
    notes: str = Field(default="", max_length=10000)
    relationship_stage: RelationshipStage

    # 生成应用层接受的档案数据，避免业务层依赖 HTTP 请求模型。
    def to_profile(self) -> ContactProfile:
        return ContactProfile(self.display_name, self.alias, self.notes, self.relationship_stage)


class ContactUpdateRequest(ContactProfileRequest):
    """更新档案时也可显式归档或恢复。"""

    is_archived: bool | None = None


# 从应用状态取得由装配层注入的联系人服务。
def _get_contact_service(request: Request) -> ContactService:
    service = request.app.state.contact_service
    assert isinstance(service, ContactService)
    return service


ContactDependency = Annotated[ContactService, Depends(_get_contact_service)]


# 创建联系人并返回分配的公开标识与档案。
@router.post("", status_code=HTTPStatus.CREATED, summary="创建联系人")
def create_contact(payload: ContactProfileRequest, service: ContactDependency) -> ContactView:
    return service.create(payload.to_profile())


# 读取联系人列表，默认排除已归档和待删除记录。
@router.get("", summary="列出联系人")
def list_contacts(
    service: ContactDependency, include_archived: bool = False, include_deleted: bool = False
) -> list[ContactView]:
    return service.list(include_archived=include_archived, include_deleted=include_deleted)


# 按公开标识查询联系人。
@router.get("/{contact_id}", summary="获取联系人")
def get_contact(
    contact_id: UUID, service: ContactDependency, include_deleted: bool = False
) -> ContactView:
    return service.get(contact_id, include_deleted=include_deleted)


# 替换联系人的可编辑档案，并按需调整归档状态。
@router.put("/{contact_id}", summary="更新联系人")
def update_contact(
    contact_id: UUID, payload: ContactUpdateRequest, service: ContactDependency
) -> ContactView:
    return service.update(contact_id, payload.to_profile(), is_archived=payload.is_archived)


# 将联系人标记为待永久删除。
@router.delete("/{contact_id}", status_code=HTTPStatus.NO_CONTENT, summary="标记待删除")
def mark_contact_for_deletion(contact_id: UUID, service: ContactDependency) -> None:
    service.mark_for_deletion(contact_id)


# 仅在请求显式确认后触发待删除联系人的永久删除用例。
@router.delete(
    "/{contact_id}/permanent", status_code=HTTPStatus.NO_CONTENT, summary="永久删除联系人"
)
def delete_contact_permanently(contact_id: UUID, confirm: bool, service: ContactDependency) -> None:
    service.delete_permanently(contact_id, confirmed=confirm)
