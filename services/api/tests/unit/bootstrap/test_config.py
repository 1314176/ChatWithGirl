# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:05
# @Author: MrWu
# @File: test_config.py
# @Software: Codex


import pytest

from chatwithgirl_api.bootstrap.config import load_settings
from chatwithgirl_api.shared.errors import ConfigurationError


# 验证配置源严格按照约定优先级覆盖。
def test_load_settings_uses_expected_source_precedence() -> None:
    settings = load_settings(
        application_values={
            "app": {"environment": "test"},
            "llm": {"max_concurrency": 3},
        },
        user_values={"llm": {"max_concurrency": 4}},
        environ={
            "CHATWITHGIRL_LLM_MAX_CONCURRENCY": "5",
            "CHATWITHGIRL_PRIVACY_REDACT_BEFORE_API": "false",
        },
        overrides={"llm": {"max_concurrency": 6}},
    )

    assert settings.app.environment == "test"
    assert settings.llm.max_concurrency == 6
    assert settings.privacy.redact_before_api is False


# 验证默认配置不包含 API Key 等敏感字段。
def test_default_settings_do_not_contain_secret() -> None:
    settings = load_settings(environ={})

    assert "api_key" not in repr(settings).lower()
    assert settings.privacy.log_message_content is False


# 验证不合法的整数配置会返回稳定配置错误。
def test_load_settings_rejects_invalid_integer() -> None:
    with pytest.raises(ConfigurationError) as error_info:
        load_settings(environ={"CHATWITHGIRL_LLM_MAX_RETRIES": "many"})

    assert error_info.value.error_code == "configuration.invalid"


# 验证最近消息下限不能超过上限。
def test_load_settings_rejects_invalid_recent_message_range() -> None:
    with pytest.raises(ConfigurationError):
        load_settings(
            environ={},
            overrides={
                "context": {
                    "recent_messages_min": 20,
                    "recent_messages_max": 10,
                }
            },
        )
