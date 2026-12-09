# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:40
# @Author: MrWu
# @File: health.py
# @Software: Codex


from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

_SERVICE_NAME: Literal["chatwithgirl-api"] = "chatwithgirl-api"

router = APIRouter(tags=["系统"])


class HealthResponse(BaseModel):
    """Backend 健康检查响应。"""

    status: Literal["ok"]
    service: Literal["chatwithgirl-api"]


# 返回不依赖外部服务的进程级健康状态。
@router.get("/health", response_model=HealthResponse, summary="检查 Backend 健康状态")
async def get_health() -> HealthResponse:
    """确认 API 进程已经完成最小初始化并可处理请求。"""
    return HealthResponse(status="ok", service=_SERVICE_NAME)
