# -*- coding: utf-8 -*-
# @Time: 2026/12/09 11:54
# @Author: MrWu
# @File: replies.py
# @Software: Codex


from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from chatwithgirl_api.application.llm.reply_pipeline import ReplyPipeline, ReplyPreview, ReplyResult
from chatwithgirl_api.presentation.http.errors import ErrorResponse

router = APIRouter(
    prefix="/contacts/{contact_id}/conversations/{conversation_id}/replies",
    tags=["候选回复"],
    responses={
        HTTPStatus.NOT_FOUND: {"model": ErrorResponse, "description": "未找到联系人或会话"},
    },
)


class GenerateRepliesRequest(BaseModel):
    """用户确认要发送的上下文标识。"""

    model_config = ConfigDict(extra="forbid")

    preview_id: str = Field(pattern=r"^[a-f0-9]{64}$")


# 获取应用装配层注入的回复生成用例。
def _get_pipeline(request: Request) -> ReplyPipeline:
    pipeline = request.app.state.reply_pipeline
    assert isinstance(pipeline, ReplyPipeline)
    return pipeline


ReplyDependency = Annotated[ReplyPipeline, Depends(_get_pipeline)]


# 返回待确认的脱敏会话上下文，此时不调用模型。
@router.post("/preview", summary="预览回复生成的上下文")
def preview_replies(
    contact_id: UUID, conversation_id: UUID, pipeline: ReplyDependency
) -> ReplyPreview:
    return pipeline.preview(contact_id, conversation_id)


# 校验用户确认的预览后，分析目标消息并生成候选回复。
@router.post(
    "",
    summary="生成候选回复",
    responses={
        HTTPStatus.CONFLICT: {"model": ErrorResponse, "description": "上下文已变化"},
        HTTPStatus.SERVICE_UNAVAILABLE: {"model": ErrorResponse, "description": "模型服务不可用"},
        HTTPStatus.GATEWAY_TIMEOUT: {"model": ErrorResponse, "description": "模型请求超时"},
    },
)
async def generate_replies(
    contact_id: UUID,
    conversation_id: UUID,
    payload: GenerateRepliesRequest,
    pipeline: ReplyDependency,
) -> ReplyResult:
    preview = await run_in_threadpool(pipeline.preview, contact_id, conversation_id)
    return await pipeline.generate(preview, payload.preview_id)
