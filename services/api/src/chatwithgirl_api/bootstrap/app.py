# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:40
# @Author: MrWu
# @File: app.py
# @Software: Codex


from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import FastAPI

from chatwithgirl_api.application.contacts.use_cases import ContactService
from chatwithgirl_api.application.conversations.use_cases import ConversationService
from chatwithgirl_api.application.llm.reply_pipeline import ReplyOptions, ReplyPipeline
from chatwithgirl_api.application.unit_of_work import UnitOfWork
from chatwithgirl_api.bootstrap.config import Settings, load_settings
from chatwithgirl_api.infrastructure.llm.factory import create_llm_provider
from chatwithgirl_api.infrastructure.llm.prompt_registry import load_prompt_release
from chatwithgirl_api.infrastructure.persistence.database import (
    DATABASE_FILENAME,
    create_session_factory,
    create_sqlite_engine,
)
from chatwithgirl_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from chatwithgirl_api.presentation.http.contacts import router as contacts_router
from chatwithgirl_api.presentation.http.conversations import router as conversations_router
from chatwithgirl_api.presentation.http.errors import ErrorResponse, register_exception_handlers
from chatwithgirl_api.presentation.http.health import router as health_router
from chatwithgirl_api.presentation.http.middleware import request_id_middleware
from chatwithgirl_api.presentation.http.replies import router as replies_router
from chatwithgirl_version import __version__

_API_TITLE = "ChatWithGirl Backend API"


# 创建已装配配置、路由、中间件和异常处理器的 Backend 应用。
def create_app(*, settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or load_settings()
    llm_provider = create_llm_provider(resolved_settings.llm)
    prompts = load_prompt_release(resolved_settings.generation.prompt_release)

    # 启动时装配数据库与业务服务，关闭应用时释放连接。
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_sqlite_engine(resolved_settings.app.data_dir / DATABASE_FILENAME)
        session_factory = create_session_factory(engine)

        # 供每个请求创建独立的数据库工作单元。
        def unit_of_work() -> UnitOfWork:
            return SqlAlchemyUnitOfWork(session_factory)

        app.state.contact_service = ContactService(unit_of_work)
        app.state.conversation_service = ConversationService(unit_of_work)
        app.state.reply_pipeline = ReplyPipeline(
            unit_of_work,
            llm_provider,
            ReplyOptions(
                provider=resolved_settings.llm.provider,
                model=resolved_settings.llm.realtime_model,
                base_url=resolved_settings.llm.base_url,
                max_input_tokens=resolved_settings.context.max_input_tokens,
                message_limit=resolved_settings.context.recent_messages_max,
                memory_limit=resolved_settings.context.memory_limit,
                candidate_count=resolved_settings.generation.candidate_count,
                redact=resolved_settings.privacy.redact_before_api,
                rewrite_threshold=resolved_settings.generation.humanizer_rewrite_threshold,
            ),
            prompts,
        )
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title=_API_TITLE,
        version=__version__,
        lifespan=lifespan,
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
    app.state.llm_provider = llm_provider
    app.middleware("http")(request_id_middleware)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(contacts_router)
    app.include_router(conversations_router)
    app.include_router(replies_router)
    return app


app = create_app()
