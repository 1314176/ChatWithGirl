# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:05
# @Author: MrWu
# @File: config.py
# @Software: Codex


import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from chatwithgirl_api.shared.errors import ConfigurationError

ConfigSource = Mapping[str, object]

_ALLOWED_ENVIRONMENTS = frozenset({"development", "test", "production"})
_ALLOWED_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
_ENVIRONMENT_BINDINGS = {
    "CHATWITHGIRL_APP_ENVIRONMENT": ("app", "environment"),
    "CHATWITHGIRL_APP_DATA_DIR": ("app", "data_dir"),
    "CHATWITHGIRL_APP_LOG_LEVEL": ("app", "log_level"),
    "CHATWITHGIRL_LLM_PROVIDER": ("llm", "provider"),
    "CHATWITHGIRL_LLM_BASE_URL": ("llm", "base_url"),
    "CHATWITHGIRL_LLM_REALTIME_MODEL": ("llm", "realtime_model"),
    "CHATWITHGIRL_LLM_DEEP_MODEL": ("llm", "deep_model"),
    "CHATWITHGIRL_LLM_CONNECT_TIMEOUT_SECONDS": ("llm", "connect_timeout_seconds"),
    "CHATWITHGIRL_LLM_READ_TIMEOUT_SECONDS": ("llm", "read_timeout_seconds"),
    "CHATWITHGIRL_LLM_MAX_RETRIES": ("llm", "max_retries"),
    "CHATWITHGIRL_LLM_MAX_CONCURRENCY": ("llm", "max_concurrency"),
    "CHATWITHGIRL_CONTEXT_MAX_INPUT_TOKENS": ("context", "max_input_tokens"),
    "CHATWITHGIRL_CONTEXT_RECENT_MESSAGES_MIN": ("context", "recent_messages_min"),
    "CHATWITHGIRL_CONTEXT_RECENT_MESSAGES_MAX": ("context", "recent_messages_max"),
    "CHATWITHGIRL_CONTEXT_MEMORY_LIMIT": ("context", "memory_limit"),
    "CHATWITHGIRL_CONTEXT_STYLE_EXAMPLE_LIMIT": ("context", "style_example_limit"),
    "CHATWITHGIRL_PRIVACY_REDACT_BEFORE_API": ("privacy", "redact_before_api"),
    "CHATWITHGIRL_PRIVACY_PREVIEW_ENABLED": ("privacy", "privacy_preview_enabled"),
    "CHATWITHGIRL_PRIVACY_LOG_MESSAGE_CONTENT": ("privacy", "log_message_content"),
    "CHATWITHGIRL_GENERATION_CANDIDATE_COUNT": ("generation", "candidate_count"),
    "CHATWITHGIRL_GENERATION_PROMPT_RELEASE": ("generation", "prompt_release"),
    "CHATWITHGIRL_GENERATION_HUMANIZER_REWRITE_THRESHOLD": (
        "generation",
        "humanizer_rewrite_threshold",
    ),
}


@dataclass(frozen=True, slots=True)
class AppSettings:
    """应用运行环境与本地目录配置。"""

    environment: str
    data_dir: Path
    log_level: str


@dataclass(frozen=True, slots=True)
class LlmSettings:
    """LLM Provider 配置，API Key 只从环境读取且不参与对象展示。"""

    provider: str
    base_url: str
    realtime_model: str
    deep_model: str
    connect_timeout_seconds: int
    read_timeout_seconds: int
    max_retries: int
    max_concurrency: int
    api_key: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ContextSettings:
    """上下文选择和预算配置。"""

    max_input_tokens: int
    recent_messages_min: int
    recent_messages_max: int
    memory_limit: int
    style_example_limit: int


@dataclass(frozen=True, slots=True)
class PrivacySettings:
    """隐私脱敏和日志内容策略。"""

    redact_before_api: bool
    privacy_preview_enabled: bool
    log_message_content: bool


@dataclass(frozen=True, slots=True)
class GenerationSettings:
    """候选生成、提示词和本地改写阈值配置。"""

    candidate_count: int
    humanizer_rewrite_threshold: int
    prompt_release: str = "chatwithgirl-prompt-2.2.0"


@dataclass(frozen=True, slots=True)
class Settings:
    """ChatWithGirl 已校验的完整非敏感配置。"""

    app: AppSettings
    llm: LlmSettings
    context: ContextSettings
    privacy: PrivacySettings
    generation: GenerationSettings


# 将环境变量转换为可参与统一优先级合并的配置源。
def _build_environment_source(environ: Mapping[str, str]) -> dict[str, object]:
    source: dict[str, object] = {}
    for environment_name, (section_name, key_name) in _ENVIRONMENT_BINDINGS.items():
        if environment_name not in environ:
            continue
        section = source.setdefault(section_name, {})
        if isinstance(section, dict):
            section[key_name] = environ[environment_name]
    return source


# 按从低到高的优先级获取指定配置项。
def _get_value(
    sources: tuple[ConfigSource, ...],
    section_name: str,
    key_name: str,
    default: object,
) -> object:
    value = default
    for source in sources:
        section = source.get(section_name)
        if isinstance(section, Mapping) and key_name in section:
            value = section[key_name]
    return value


# 将配置值转换为非空字符串。
def _as_string(value: object, key: str) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    raise ConfigurationError(internal_message=f"配置项 {key} 必须是非空字符串。")


# 将配置值转换为整数并拒绝布尔值。
def _as_integer(value: object, key: str) -> int:
    if isinstance(value, bool):
        raise ConfigurationError(internal_message=f"配置项 {key} 必须是整数。")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError as error:
            raise ConfigurationError(internal_message=f"配置项 {key} 必须是整数。") from error
    raise ConfigurationError(internal_message=f"配置项 {key} 必须是整数。")


# 将配置值转换为明确的布尔值。
def _as_boolean(value: object, key: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized_value = value.strip().lower()
        if normalized_value in {"1", "true", "yes", "on"}:
            return True
        if normalized_value in {"0", "false", "no", "off"}:
            return False
    raise ConfigurationError(internal_message=f"配置项 {key} 必须是布尔值。")


# 校验整数配置位于允许范围内。
def _in_range(value: int, key: str, minimum: int, maximum: int) -> int:
    if minimum <= value <= maximum:
        return value
    raise ConfigurationError(
        internal_message=f"配置项 {key} 必须位于 {minimum} 到 {maximum} 之间。"
    )


# 校验 Provider 地址是包含主机名的 HTTP(S) URL。
def _as_http_url(value: object, key: str) -> str:
    url = _as_string(value, key)
    parsed_url = urlparse(url)
    if (
        parsed_url.scheme in {"http", "https"}
        and parsed_url.hostname
        and parsed_url.username is None
        and parsed_url.password is None
        and not parsed_url.query
        and not parsed_url.fragment
    ):
        return url.rstrip("/")
    raise ConfigurationError(internal_message=f"配置项 {key} 必须是有效的 HTTP(S) 地址。")


# 构造应用基础配置并验证运行环境和日志级别。
def _load_app_settings(sources: tuple[ConfigSource, ...]) -> AppSettings:
    environment = _as_string(
        _get_value(sources, "app", "environment", "development"),
        "app.environment",
    ).lower()
    if environment not in _ALLOWED_ENVIRONMENTS:
        raise ConfigurationError(
            internal_message="配置项 app.environment 仅支持 development、test 或 production。"
        )
    data_dir_value = _as_string(
        _get_value(sources, "app", "data_dir", "data"),
        "app.data_dir",
    )
    log_level = _as_string(
        _get_value(sources, "app", "log_level", "INFO"),
        "app.log_level",
    ).upper()
    if log_level not in _ALLOWED_LOG_LEVELS:
        raise ConfigurationError(internal_message="配置项 app.log_level 不是有效日志级别。")
    return AppSettings(environment=environment, data_dir=Path(data_dir_value), log_level=log_level)


# 构造并校验 LLM Provider 的非敏感配置。
def _load_llm_settings(sources: tuple[ConfigSource, ...], *, api_key: str | None) -> LlmSettings:
    provider = _as_string(_get_value(sources, "llm", "provider", "deepseek"), "llm.provider")
    if provider not in {"deepseek", "fake"}:
        raise ConfigurationError(internal_message="配置项 llm.provider 仅支持 deepseek 或 fake。")
    return LlmSettings(
        provider=provider,
        base_url=_as_http_url(
            _get_value(sources, "llm", "base_url", "https://api.deepseek.com"),
            "llm.base_url",
        ),
        realtime_model=_as_string(
            _get_value(sources, "llm", "realtime_model", "deepseek-flash"),
            "llm.realtime_model",
        ),
        deep_model=_as_string(
            _get_value(sources, "llm", "deep_model", "deepseek-v4-pro"),
            "llm.deep_model",
        ),
        connect_timeout_seconds=_in_range(
            _as_integer(
                _get_value(sources, "llm", "connect_timeout_seconds", 10),
                "llm.connect_timeout_seconds",
            ),
            "llm.connect_timeout_seconds",
            1,
            120,
        ),
        read_timeout_seconds=_in_range(
            _as_integer(
                _get_value(sources, "llm", "read_timeout_seconds", 60),
                "llm.read_timeout_seconds",
            ),
            "llm.read_timeout_seconds",
            1,
            600,
        ),
        max_retries=_in_range(
            _as_integer(_get_value(sources, "llm", "max_retries", 2), "llm.max_retries"),
            "llm.max_retries",
            0,
            10,
        ),
        max_concurrency=_in_range(
            _as_integer(
                _get_value(sources, "llm", "max_concurrency", 2),
                "llm.max_concurrency",
            ),
            "llm.max_concurrency",
            1,
            16,
        ),
        api_key=api_key,
    )


# 构造上下文预算配置并校验消息数量关系。
def _load_context_settings(sources: tuple[ConfigSource, ...]) -> ContextSettings:
    settings = ContextSettings(
        max_input_tokens=_in_range(
            _as_integer(
                _get_value(sources, "context", "max_input_tokens", 12000),
                "context.max_input_tokens",
            ),
            "context.max_input_tokens",
            512,
            200000,
        ),
        recent_messages_min=_in_range(
            _as_integer(
                _get_value(sources, "context", "recent_messages_min", 8),
                "context.recent_messages_min",
            ),
            "context.recent_messages_min",
            4,
            100,
        ),
        recent_messages_max=_in_range(
            _as_integer(
                _get_value(sources, "context", "recent_messages_max", 30),
                "context.recent_messages_max",
            ),
            "context.recent_messages_max",
            4,
            200,
        ),
        memory_limit=_in_range(
            _as_integer(
                _get_value(sources, "context", "memory_limit", 12),
                "context.memory_limit",
            ),
            "context.memory_limit",
            0,
            100,
        ),
        style_example_limit=_in_range(
            _as_integer(
                _get_value(sources, "context", "style_example_limit", 8),
                "context.style_example_limit",
            ),
            "context.style_example_limit",
            0,
            100,
        ),
    )
    if settings.recent_messages_min > settings.recent_messages_max:
        raise ConfigurationError(
            internal_message="context.recent_messages_min 不能大于 recent_messages_max。"
        )
    return settings


# 构造隐私配置并默认禁止记录聊天正文。
def _load_privacy_settings(sources: tuple[ConfigSource, ...]) -> PrivacySettings:
    return PrivacySettings(
        redact_before_api=_as_boolean(
            _get_value(sources, "privacy", "redact_before_api", True),
            "privacy.redact_before_api",
        ),
        privacy_preview_enabled=_as_boolean(
            _get_value(sources, "privacy", "privacy_preview_enabled", True),
            "privacy.privacy_preview_enabled",
        ),
        log_message_content=_as_boolean(
            _get_value(sources, "privacy", "log_message_content", False),
            "privacy.log_message_content",
        ),
    )


# 读取候选数量、提示词版本和本地改写阈值。
def _load_generation_settings(sources: tuple[ConfigSource, ...]) -> GenerationSettings:
    return GenerationSettings(
        prompt_release=_as_string(
            _get_value(sources, "generation", "prompt_release", "chatwithgirl-prompt-2.2.0"),
            "generation.prompt_release",
        ),
        candidate_count=_in_range(
            _as_integer(
                _get_value(sources, "generation", "candidate_count", 3),
                "generation.candidate_count",
            ),
            "generation.candidate_count",
            1,
            5,
        ),
        humanizer_rewrite_threshold=_in_range(
            _as_integer(
                _get_value(sources, "generation", "humanizer_rewrite_threshold", 65),
                "generation.humanizer_rewrite_threshold",
            ),
            "generation.humanizer_rewrite_threshold",
            0,
            100,
        ),
    )


# 按默认值、应用配置、用户配置、环境变量和显式覆盖的顺序加载配置。
def load_settings(
    *,
    application_values: ConfigSource | None = None,
    user_values: ConfigSource | None = None,
    environ: Mapping[str, str] | None = None,
    overrides: ConfigSource | None = None,
) -> Settings:
    """合并所有非敏感配置源并返回不可变的已校验配置。"""
    environment_values = os.environ if environ is None else environ
    environment_source = _build_environment_source(environment_values)
    api_key_value = environment_values.get("CHATWITHGIRL_LLM_API_KEY")
    api_key = api_key_value.strip() or None if api_key_value is not None else None
    sources = (
        application_values or {},
        user_values or {},
        environment_source,
        overrides or {},
    )
    return Settings(
        app=_load_app_settings(sources),
        llm=_load_llm_settings(sources, api_key=api_key),
        context=_load_context_settings(sources),
        privacy=_load_privacy_settings(sources),
        generation=_load_generation_settings(sources),
    )
