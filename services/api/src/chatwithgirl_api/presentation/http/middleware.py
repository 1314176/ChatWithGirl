# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:40
# @Author: MrWu
# @File: middleware.py
# @Software: Codex


import re
from uuid import uuid4

from fastapi import Request
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-ID"

_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,64}\Z")


# 复用安全的调用方请求标识，否则生成新的本地标识。
def _resolve_request_id(header_value: str | None) -> str:
    if header_value is not None and _REQUEST_ID_PATTERN.fullmatch(header_value):
        return header_value
    return uuid4().hex


# 为每个 HTTP 请求绑定可追踪且不会造成响应头注入的请求标识。
async def request_id_middleware(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    request_id = _resolve_request_id(request.headers.get(REQUEST_ID_HEADER))
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    return response


# 获取当前请求标识并为异常的中间件前置场景提供安全回退值。
def get_request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    return request_id if isinstance(request_id, str) else uuid4().hex
