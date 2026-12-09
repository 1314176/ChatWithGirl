# -*- coding: utf-8 -*-
# @Time: 2026/12/09 11:21
# @Author: MrWu
# @File: fake.py
# @Software: Codex


import json
from collections.abc import Sequence

from chatwithgirl_api.application.llm.ports import ChatCompletionRequest, ChatCompletionResult

_OFFLINE_CANDIDATES = (
    ("natural", "嗯，我听着呢。"),
    ("playful", "这下我有点好奇了。"),
    ("warm", "谢谢你愿意跟我说。"),
    ("calm", "不着急，慢慢说。"),
    ("direct", "你希望我怎么回应？"),
)


class FakeLlmProvider:
    """用于离线开发并遵循真实 Provider 契约的确定性适配器。"""

    # 初始化可按调用顺序返回的离线回复。
    def __init__(self, responses: Sequence[str] = (), *, record_requests: bool = True) -> None:
        self._responses = tuple(responses)
        self._record_requests = record_requests
        self._next_response = 0
        self._requests: list[ChatCompletionRequest] = []

    # 提供只读请求记录供开发诊断读取。
    @property
    def requests(self) -> tuple[ChatCompletionRequest, ...]:
        """返回只读形式的请求记录，便于开发诊断。"""
        return tuple(self._requests)

    # 以确定性文本实现统一语言模型端口。
    async def complete(self, request: ChatCompletionRequest) -> ChatCompletionResult:
        if self._record_requests:
            self._requests.append(request)
        if self._responses:
            response = self._responses[self._next_response]
            self._next_response = (self._next_response + 1) % len(self._responses)
        else:
            response = self._default_response(request)
        response = response if response.strip() else "这是来自 Fake Provider 的测试回复。"
        return ChatCompletionResult(content=response, model=request.model)

    # 为离线演示返回各阶段所需的结构化输出。
    @staticmethod
    def _default_response(request: ChatCompletionRequest) -> str:
        if request.purpose == "reply_analysis":
            return json.dumps(
                {
                    "primary_intent": "other",
                    "emotion": "neutral",
                    "relationship_signal": "unclear",
                    "evidence_message_ids": [],
                    "reply_tone": "natural",
                    "should_ask_question": False,
                },
                ensure_ascii=False,
            )
        if request.purpose == "reply_generation":
            payload = json.loads(request.messages[-1].content)
            candidates = [
                {"tone": tone, "text": text, "risk_flags": [], "style_match": 0}
                for tone, text in _OFFLINE_CANDIDATES[: payload["candidate_count"]]
            ]
            return json.dumps({"candidates": candidates}, ensure_ascii=False)
        if request.purpose == "reply_rewrite":
            payload = json.loads(request.messages[-1].content)
            return json.dumps({"text": payload["text"]}, ensure_ascii=False)
        return "这是来自 Fake Provider 的测试回复。"
