# -*- coding: utf-8 -*-
# @Time: 2026/12/09 11:21
# @Author: MrWu
# @File: deepseek.py
# @Software: Codex


import asyncio
import http.client
import json
from urllib.parse import urlsplit

from chatwithgirl_api.application.llm.ports import (
    ChatCompletionRequest,
    ChatCompletionResult,
    LlmProvider,
)
from chatwithgirl_api.shared.errors import (
    ConfigurationError,
    ProviderError,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderTimeoutError,
)

_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
_MAX_RESPONSE_BYTES = 4 * 1024 * 1024


class DeepSeekProvider(LlmProvider):
    """通过标准库 HTTP 客户端调用 DeepSeek Chat Completions。"""

    # 初始化 DeepSeek 地址、密钥、超时、重试和并发策略。
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        connect_timeout_seconds: int,
        read_timeout_seconds: int,
        max_retries: int,
        max_concurrency: int,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._connect_timeout_seconds = connect_timeout_seconds
        self._read_timeout_seconds = read_timeout_seconds
        self._max_retries = max_retries
        self._semaphore = asyncio.Semaphore(max_concurrency)

    # 发送补全请求，并将可恢复的超时、网络与服务错误限次重试。
    async def complete(self, request: ChatCompletionRequest) -> ChatCompletionResult:
        if not self._api_key:
            raise ConfigurationError(internal_message="环境变量 CHATWITHGIRL_LLM_API_KEY 未配置。")
        if not request.messages or not request.model.strip():
            raise ProviderSchemaError(internal_message="补全请求缺少模型或消息。")
        payload = self._build_payload(request)
        async with self._semaphore:
            for attempt in range(self._max_retries + 1):
                try:
                    status, headers, body = await asyncio.to_thread(self._send_once, payload)
                except TimeoutError as error:
                    if attempt < self._max_retries:
                        await asyncio.sleep(min(0.25 * (2**attempt), 2.0))
                        continue
                    raise ProviderTimeoutError(
                        internal_message="DeepSeek 请求超过配置的超时限制。"
                    ) from error
                except (OSError, http.client.HTTPException) as error:
                    if attempt < self._max_retries:
                        await asyncio.sleep(min(0.25 * (2**attempt), 2.0))
                        continue
                    raise ProviderError(internal_message="DeepSeek 网络请求失败。") from error

                if status in _RETRYABLE_STATUS_CODES and attempt < self._max_retries:
                    await asyncio.sleep(min(0.25 * (2**attempt), 2.0))
                    continue
                if status == 429:
                    raise ProviderRateLimitError(internal_message="DeepSeek 返回 HTTP 429。")
                if not 200 <= status < 300:
                    raise ProviderError(
                        internal_message=f"DeepSeek 返回 HTTP {status}。",
                        retryable=status >= 500,
                    )
                normalized_headers = {name.lower(): value for name, value in headers.items()}
                request_id = normalized_headers.get("x-request-id")
                return self._parse_result(body, request_id, request.model)

        raise ProviderError(internal_message="DeepSeek 请求未获得结果。")

    # 将统一补全请求转换为 DeepSeek Chat Completions JSON。
    def _build_payload(self, request: ChatCompletionRequest) -> bytes:
        payload: dict[str, object] = {
            "model": request.model,
            "messages": [
                {"role": message.role, "content": message.content} for message in request.messages
            ],
            "stream": False,
        }
        if request.response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        return json.dumps(payload, ensure_ascii=False).encode("utf-8")

    # 使用独立连接发送一次请求并返回状态、响应头和有界响应正文。
    def _send_once(self, payload: bytes) -> tuple[int, dict[str, str], bytes]:
        parsed_url = urlsplit(self._base_url)
        hostname = parsed_url.hostname
        if hostname is None:
            raise ConfigurationError(internal_message="DeepSeek 地址缺少主机名。")
        connection_type = (
            http.client.HTTPSConnection
            if parsed_url.scheme == "https"
            else http.client.HTTPConnection
        )
        connection = connection_type(
            hostname,
            parsed_url.port,
            timeout=self._connect_timeout_seconds,
        )
        request_path = f"{parsed_url.path.rstrip('/')}/chat/completions"
        try:
            connection.connect()
            if connection.sock is not None:
                connection.sock.settimeout(self._read_timeout_seconds)
            connection.request(
                "POST",
                request_path,
                body=payload,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            response = connection.getresponse()
            body = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(body) > _MAX_RESPONSE_BYTES:
                raise ProviderSchemaError(internal_message="DeepSeek 响应超过允许大小。")
            return response.status, dict(response.getheaders()), body
        finally:
            connection.close()

    # 验证 DeepSeek 响应结构并提取文本、用量和请求标识。
    def _parse_result(
        self,
        body: bytes,
        request_id: str | None,
        requested_model: str,
    ) -> ChatCompletionResult:
        try:
            payload = json.loads(body.decode("utf-8"))
            choice = payload["choices"][0]
            content = choice["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise TypeError("completion content is empty")
            model = payload.get("model", requested_model)
            usage = payload.get("usage", {})
            if not isinstance(model, str) or not isinstance(usage, dict):
                raise TypeError("model or usage has invalid type")
            prompt_tokens = self._optional_nonnegative_int(usage.get("prompt_tokens"))
            completion_tokens = self._optional_nonnegative_int(usage.get("completion_tokens"))
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
            raise ProviderSchemaError(internal_message="DeepSeek 响应结构无效。") from error
        return ChatCompletionResult(
            content=content,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            provider_request_id=request_id,
        )

    # 忽略 DeepSeek 未提供或格式错误的 Token 计数。
    @staticmethod
    def _optional_nonnegative_int(value: object) -> int | None:
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        return None
