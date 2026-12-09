# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:40
# @Author: MrWu
# @File: test_http_api.py
# @Software: Codex


import re
from typing import Never

from starlette.testclient import TestClient

from chatwithgirl_api.bootstrap.app import create_app
from chatwithgirl_api.bootstrap.config import load_settings
from chatwithgirl_api.shared.errors import NotFoundError
from chatwithgirl_version import __version__

_SETTINGS = load_settings(environ={})
_APP = create_app(settings=_SETTINGS)


# 暴露仅用于验证统一业务异常响应的测试路由。
@_APP.get("/test/errors/not-found", include_in_schema=False, response_model=None)
async def _raise_not_found_error() -> Never:
    raise NotFoundError(internal_message="Authorization: Bearer private-token")


# 暴露仅用于验证未处理异常保护的测试路由。
@_APP.get("/test/errors/unexpected", include_in_schema=False, response_model=None)
async def _raise_unexpected_error() -> Never:
    raise RuntimeError("Authorization: Bearer private-token")


# 暴露仅用于触发 FastAPI 参数校验的测试路由。
@_APP.get("/test/values/{value}", include_in_schema=False)
async def _read_test_value(value: int) -> dict[str, int]:
    return {"value": value}


# 验证健康检查返回稳定的服务状态并附带请求标识。
def test_health_endpoint_returns_service_status() -> None:
    with TestClient(_APP) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "chatwithgirl-api"}
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


# 验证调用方提供的安全请求标识会在响应中原样返回。
def test_request_id_middleware_reuses_valid_header() -> None:
    with TestClient(_APP) as client:
        response = client.get("/health", headers={"X-Request-ID": "desktop.request-001"})

    assert response.headers["X-Request-ID"] == "desktop.request-001"


# 验证非法请求标识会被替换以避免响应头注入和无界长度。
def test_request_id_middleware_replaces_invalid_header() -> None:
    with TestClient(_APP) as client:
        response = client.get("/health", headers={"X-Request-ID": "invalid request id"})

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


# 验证应用工厂保留调用方提供的已校验配置。
def test_app_factory_uses_explicit_settings() -> None:
    assert _APP.state.settings is _SETTINGS


# 验证 OpenAPI 使用统一版本、公开健康检查并隐藏测试路由。
def test_openapi_contains_public_health_contract() -> None:
    with TestClient(_APP) as client:
        document = client.get("/openapi.json").json()

    assert document["info"]["title"] == "ChatWithGirl Backend API"
    assert document["info"]["version"] == __version__
    assert "/health" in document["paths"]
    assert "/test/errors/not-found" not in document["paths"]


# 验证业务异常映射为稳定状态码且不会泄露内部诊断文本。
def test_chatwithgirl_error_uses_safe_http_response() -> None:
    with TestClient(_APP) as client:
        response = client.get("/test/errors/not-found")

    assert response.status_code == 404
    assert response.json()["error_code"] == "resource.not_found"
    assert response.json()["message"] == "未找到请求的数据。"
    assert "private-token" not in response.text
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


# 验证请求参数错误使用统一的安全响应模型。
def test_request_validation_uses_safe_http_response() -> None:
    with TestClient(_APP) as client:
        response = client.get("/test/values/not-an-integer")

    assert response.status_code == 422
    assert response.json()["error_code"] == "request.validation_error"
    assert response.json()["retryable"] is False


# 验证未知路由不会返回 FastAPI 默认错误结构。
def test_unknown_route_uses_safe_http_response() -> None:
    with TestClient(_APP) as client:
        response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error_code"] == "http.not_found"
    assert response.json()["message"] == "未找到请求的接口。"


# 验证未处理异常不会把内部文本或敏感数据返回给调用方。
def test_unexpected_error_uses_safe_http_response() -> None:
    with TestClient(_APP, raise_server_exceptions=False) as client:
        response = client.get("/test/errors/unexpected")

    assert response.status_code == 500
    assert response.json()["error_code"] == "internal.error"
    assert "private-token" not in response.text
