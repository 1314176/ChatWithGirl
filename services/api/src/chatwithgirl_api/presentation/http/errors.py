# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:40
# @Author: MrWu
# @File: errors.py
# @Software: Codex


import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from chatwithgirl_api.presentation.http.middleware import REQUEST_ID_HEADER, get_request_id
from chatwithgirl_api.shared.errors import (
    ChatWithGirlError,
    ConfigurationError,
    ConflictError,
    DomainError,
    NotFoundError,
    PersistenceError,
    PrivacyPolicyError,
    ProviderError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ValidationError,
)

_LOGGER = logging.getLogger(__name__)


class ErrorResponse(BaseModel):
    """所有 Backend HTTP 错误共享的安全响应模型。"""

    error_code: str
    message: str
    retryable: bool
    request_id: str


_ERROR_STATUS_BY_TYPE: tuple[tuple[type[ChatWithGirlError], HTTPStatus], ...] = (
    (ProviderRateLimitError, HTTPStatus.SERVICE_UNAVAILABLE),
    (ProviderTimeoutError, HTTPStatus.GATEWAY_TIMEOUT),
    (NotFoundError, HTTPStatus.NOT_FOUND),
    (ConflictError, HTTPStatus.CONFLICT),
    (ValidationError, HTTPStatus.UNPROCESSABLE_ENTITY),
    (PrivacyPolicyError, HTTPStatus.FORBIDDEN),
    (DomainError, HTTPStatus.UNPROCESSABLE_ENTITY),
    (PersistenceError, HTTPStatus.INTERNAL_SERVER_ERROR),
    (ConfigurationError, HTTPStatus.INTERNAL_SERVER_ERROR),
    (ProviderError, HTTPStatus.SERVICE_UNAVAILABLE),
)
_HTTP_ERROR_MESSAGES = {
    HTTPStatus.NOT_FOUND: "未找到请求的接口。",
    HTTPStatus.METHOD_NOT_ALLOWED: "当前接口不支持该请求方法。",
}


# 将应用异常映射为稳定的 HTTP 状态码。
def _status_for_error(error: ChatWithGirlError) -> HTTPStatus:
    for error_type, status in _ERROR_STATUS_BY_TYPE:
        if isinstance(error, error_type):
            return status
    return HTTPStatus.INTERNAL_SERVER_ERROR


# 构造不包含内部诊断文本和敏感数据的统一错误响应。
def _build_error_response(
    request: Request,
    *,
    status: HTTPStatus,
    error_code: str,
    message: str,
    retryable: bool,
) -> JSONResponse:
    request_id = get_request_id(request)
    payload = ErrorResponse(
        error_code=error_code,
        message=message,
        retryable=retryable,
        request_id=request_id,
    )
    return JSONResponse(
        status_code=status,
        content=payload.model_dump(),
        headers={REQUEST_ID_HEADER: request_id},
    )


# 将 ChatWithGirl 应用异常转换为安全且稳定的 HTTP 错误模型。
async def handle_chatwithgirl_error(request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, ChatWithGirlError):
        raise TypeError("异常处理器收到非 ChatWithGirlError。")
    details = error.to_safe_details()
    return _build_error_response(
        request,
        status=_status_for_error(error),
        error_code=details.error_code,
        message=details.user_message,
        retryable=details.retryable,
    )


# 将 FastAPI 参数校验错误转换为统一错误模型。
async def handle_request_validation_error(
    request: Request,
    error: Exception,
) -> JSONResponse:
    if not isinstance(error, RequestValidationError):
        raise TypeError("异常处理器收到非 RequestValidationError。")
    del error
    return _build_error_response(
        request,
        status=HTTPStatus.UNPROCESSABLE_ENTITY,
        error_code="request.validation_error",
        message="请求参数不符合要求。",
        retryable=False,
    )


# 将路由层 HTTP 异常转换为统一错误模型。
async def handle_http_error(request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, StarletteHTTPException):
        raise TypeError("异常处理器收到非 HTTPException。")
    try:
        status = HTTPStatus(error.status_code)
    except ValueError:
        status = HTTPStatus.INTERNAL_SERVER_ERROR
    return _build_error_response(
        request,
        status=status,
        error_code="http.not_found" if status is HTTPStatus.NOT_FOUND else "http.error",
        message=_HTTP_ERROR_MESSAGES.get(status, "请求无法处理。"),
        retryable=False,
    )


# 隐藏未处理异常的内部文本并仅记录安全诊断字段。
async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    request_id = get_request_id(request)
    _LOGGER.error(
        "Backend 发生未处理异常 request_id=%s exception_type=%s",
        request_id,
        type(error).__name__,
    )
    return _build_error_response(
        request,
        status=HTTPStatus.INTERNAL_SERVER_ERROR,
        error_code="internal.error",
        message="服务暂时无法处理请求。",
        retryable=False,
    )


# 为 FastAPI 应用注册统一异常响应处理器。
def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ChatWithGirlError, handle_chatwithgirl_error)
    app.add_exception_handler(RequestValidationError, handle_request_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
