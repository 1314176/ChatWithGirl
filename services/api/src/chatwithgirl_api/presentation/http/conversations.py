# -*- coding: utf-8 -*-
# @Time: 2026/12/09 10:47
# @Author: MrWu
# @File: conversations.py
# @Software: Codex


from http import HTTPStatus
from typing import Annotated
from uuid import UUID, uuid5

from fastapi import APIRouter, Depends, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from chatwithgirl_api.application.conversations.use_cases import (
    ConversationService,
    ConversationSource,
    ConversationView,
    MessageDraft,
    MessageImportResult,
    MessageView,
    SenderType,
    parse_chat_text,
)
from chatwithgirl_api.presentation.http.errors import ErrorResponse
from chatwithgirl_api.shared.errors import ValidationError

router = APIRouter(
    prefix="/contacts/{contact_id}/conversations",
    tags=["会话和消息"],
    responses={
        HTTPStatus.NOT_FOUND: {"model": ErrorResponse, "description": "未找到联系人或会话"},
        HTTPStatus.CONFLICT: {"model": ErrorResponse, "description": "导入标识冲突"},
    },
)


class ConversationTitleRequest(BaseModel):
    """可编辑的会话标题。"""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=500)


class ConversationCreateRequest(ConversationTitleRequest):
    """创建会话时可额外指定来源。"""

    source: ConversationSource = ConversationSource.MANUAL


class MessageDraftRequest(BaseModel):
    """待导入文本消息的角色、正文与选填时间和去重标识。"""

    model_config = ConfigDict(extra="forbid")

    sender_type: SenderType
    content: str = Field(min_length=1, max_length=10000)
    sent_at: AwareDatetime | None = None
    source: ConversationSource = ConversationSource.MANUAL
    import_key: UUID | None = Field(default=None, description="同一会话内可重复使用的导入标识")

    # 将校验后的请求数据转换为应用层草稿。
    def to_draft(self) -> MessageDraft:
        return MessageDraft(
            sender_type=self.sender_type,
            content=self.content,
            sent_at=self.sent_at,
            source=self.source,
            import_key=self.import_key,
        )


class MessageImportRequest(BaseModel):
    """一次确认后提交的结构化文本消息批次。"""

    model_config = ConfigDict(extra="forbid")

    messages: list[MessageDraftRequest] = Field(min_length=1, max_length=100)


class ChatTextImportRequest(BaseModel):
    """待解析的聊天文本与可选角色校正结果。"""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=100000)
    sender_types: list[SenderType] | None = Field(
        default=None, description="按解析顺序校正每条消息的说话人"
    )


class ChatTextPreviewMessage(BaseModel):
    """一条预览消息及其说话人标签和角色。"""

    sender_label: str
    sender_type: SenderType
    content: str


class ChatTextPreview(BaseModel):
    """聊天文本解析结果，可在确认导入前检查与校正角色。"""

    messages: list[ChatTextPreviewMessage]


# 解析文本并应用可选角色校正，校验数量后生成安全预览。
def _prepare_chat_text(
    payload: ChatTextImportRequest,
) -> list[ChatTextPreviewMessage]:
    parsed = parse_chat_text(payload.text)
    sender_types = payload.sender_types
    if sender_types is not None and len(sender_types) != len(parsed):
        raise ValidationError(user_message="角色校正数量必须与解析出的消息数量一致。")
    return [
        ChatTextPreviewMessage(
            sender_label=message.sender_label,
            sender_type=(sender_types[index] if sender_types is not None else message.sender_type),
            content=message.content,
        )
        for index, message in enumerate(parsed)
    ]


# 获取应用装配层注入的会话服务。
def _get_conversation_service(request: Request) -> ConversationService:
    service = request.app.state.conversation_service
    assert isinstance(service, ConversationService)
    return service


ConversationDependency = Annotated[ConversationService, Depends(_get_conversation_service)]


# 为路径指定的联系人创建一条会话。
@router.post("", status_code=HTTPStatus.CREATED, summary="创建会话")
def create_conversation(
    contact_id: UUID, payload: ConversationCreateRequest, service: ConversationDependency
) -> ConversationView:
    return service.create(contact_id, title=payload.title, source=payload.source)


# 查询路径指定的联系人名下的会话。
@router.get("", summary="列出会话")
def list_conversations(contact_id: UUID, service: ConversationDependency) -> list[ConversationView]:
    return service.list_conversations(contact_id)


# 按联系人与会话的公开标识读取详情。
@router.get("/{conversation_id}", summary="获取会话")
def get_conversation(
    contact_id: UUID, conversation_id: UUID, service: ConversationDependency
) -> ConversationView:
    return service.get(contact_id, conversation_id)


# 更新会话标题，保留其现有来源和消息。
@router.patch("/{conversation_id}", summary="修改会话标题")
def rename_conversation(
    contact_id: UUID,
    conversation_id: UUID,
    payload: ConversationTitleRequest,
    service: ConversationDependency,
) -> ConversationView:
    return service.rename(contact_id, conversation_id, title=payload.title)


# 按发送时间或录入时间读取会话最近一段历史消息。
@router.get("/{conversation_id}/messages", summary="读取最近消息")
def list_messages(
    contact_id: UUID,
    conversation_id: UUID,
    service: ConversationDependency,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    since: Annotated[AwareDatetime | None, Query(description="起始时间，包含")] = None,
    before: Annotated[AwareDatetime | None, Query(description="结束时间，不包含")] = None,
) -> list[MessageView]:
    return service.list_messages(
        contact_id, conversation_id, limit=limit, since=since, before=before
    )


# 提交一批文本消息，并返回新写入的消息与跳过的重复条数。
@router.post("/{conversation_id}/messages", summary="批量导入文本消息")
def import_messages(
    contact_id: UUID,
    conversation_id: UUID,
    payload: MessageImportRequest,
    service: ConversationDependency,
) -> MessageImportResult:
    return service.import_messages(
        contact_id, conversation_id, [item.to_draft() for item in payload.messages]
    )


# 预览文本解析结果，允许用户在提交前校正消息角色。
@router.post("/{conversation_id}/messages/preview", summary="预览聊天文本解析")
def preview_chat_text(payload: ChatTextImportRequest) -> ChatTextPreview:
    return ChatTextPreview(messages=_prepare_chat_text(payload))


# 解析文本并为每行生成稳定导入标识，支持安全重试且不合并相同原文行。
@router.post("/{conversation_id}/messages/import-text", summary="导入聊天文本")
def import_chat_text(
    contact_id: UUID,
    conversation_id: UUID,
    payload: ChatTextImportRequest,
    service: ConversationDependency,
) -> MessageImportResult:
    preview = _prepare_chat_text(payload)
    drafts = [
        MessageDraft(
            sender_type=message.sender_type,
            content=message.content,
            sent_at=None,
            source=ConversationSource.IMPORT,
            import_key=uuid5(
                conversation_id,
                f"{index}:{message.sender_type.value}:{message.content}",
            ),
        )
        for index, message in enumerate(preview)
    ]
    return service.import_messages(contact_id, conversation_id, drafts)
