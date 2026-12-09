# -*- coding: utf-8 -*-
# @Time: 2026/12/09 11:21
# @Author: MrWu
# @File: ports.py
# @Software: Codex


from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

ChatRole = Literal["system", "user", "assistant"]
ResponseFormat = Literal["text", "json_object"]
CompletionPurpose = Literal["reply_analysis", "reply_generation", "reply_rewrite"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """跨 Provider 共用的聊天消息。"""

    role: ChatRole
    content: str


@dataclass(frozen=True, slots=True)
class ChatCompletionRequest:
    """向语言模型发送的统一补全请求。"""

    model: str
    messages: Sequence[ChatMessage]
    response_format: ResponseFormat = "text"
    max_tokens: int | None = None
    temperature: float | None = None
    purpose: CompletionPurpose | None = None


@dataclass(frozen=True, slots=True)
class ChatCompletionResult:
    """Provider 返回的文本、模型和用量信息。"""

    content: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    provider_request_id: str | None = None


@runtime_checkable
class LlmProvider(Protocol):
    """供应用服务使用的可替换语言模型端口。"""

    # 以统一请求结构异步调用语言模型。
    async def complete(self, request: ChatCompletionRequest) -> ChatCompletionResult:
        """返回文本结果及 Provider 用量信息。"""
        ...
