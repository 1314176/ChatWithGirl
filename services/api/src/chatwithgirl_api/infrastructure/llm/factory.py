# -*- coding: utf-8 -*-
# @Time: 2026/12/09 11:21
# @Author: MrWu
# @File: factory.py
# @Software: Codex


from chatwithgirl_api.application.llm.ports import LlmProvider
from chatwithgirl_api.bootstrap.config import LlmSettings
from chatwithgirl_api.infrastructure.llm.deepseek import DeepSeekProvider
from chatwithgirl_api.infrastructure.llm.fake import FakeLlmProvider
from chatwithgirl_api.shared.errors import ConfigurationError


# 根据已校验配置创建可替换的语言模型适配器。
def create_llm_provider(settings: LlmSettings) -> LlmProvider:
    if settings.provider == "fake":
        return FakeLlmProvider(record_requests=False)
    if settings.provider == "deepseek":
        return DeepSeekProvider(
            base_url=settings.base_url,
            api_key=settings.api_key,
            connect_timeout_seconds=settings.connect_timeout_seconds,
            read_timeout_seconds=settings.read_timeout_seconds,
            max_retries=settings.max_retries,
            max_concurrency=settings.max_concurrency,
        )
    raise ConfigurationError(internal_message="llm.provider 仅支持 deepseek 或 fake。")
