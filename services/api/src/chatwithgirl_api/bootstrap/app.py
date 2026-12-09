# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:40
# @Author: MrWu
# @File: app.py
# @Software: Codex


from http import HTTPStatus

from fastapi import FastAPI

from chatwithgirl_api.bootstrap.config import Settings, load_settings
from chatwithgirl_api.presentation.http.errors import ErrorResponse, register_exception_handlers
from chatwithgirl_api.presentation.http.health import router as health_router
from chatwithgirl_api.presentation.http.middleware import request_id_middleware

_API_TITLE = "ChatWithGirl Backend API"
_API_VERSION = "0.1.0"


# 创建已装配配置、路由、中间件和异常处理器的 Backend 应用。
def create_app(*, settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or load_settings()
    app = FastAPI(
        title=_API_TITLE,
        version=_API_VERSION,
        responses={
            HTTPStatus.UNPROCESSABLE_ENTITY: {
                "model": ErrorResponse,
                "description": "请求校验失败",
            },
            HTTPStatus.INTERNAL_SERVER_ERROR: {
                "model": ErrorResponse,
                "description": "服务内部错误",
            },
        },
    )
    app.state.settings = resolved_settings
    app.middleware("http")(request_id_middleware)
    register_exception_handlers(app)
    app.include_router(health_router)
    return app


app = create_app()
