# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:05
# @Author: MrWu
# @File: errors.py
# @Software: Codex


from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class ErrorDetails:
    """可安全展示或记录的错误信息。"""

    error_code: str
    user_message: str
    retryable: bool


class ChatWithGirlError(Exception):
    """ChatWithGirl 可诊断异常的统一基类。"""

    error_code: ClassVar[str] = "chatwithgirl.error"
    default_user_message: ClassVar[str] = "操作未完成，请稍后重试。"
    default_retryable: ClassVar[bool] = False

    # 初始化包含展示信息和内部诊断信息的应用异常。
    def __init__(
        self,
        *,
        user_message: str | None = None,
        internal_message: str | None = None,
        retryable: bool | None = None,
    ) -> None:
        self.user_message = user_message or self.default_user_message
        self.internal_message = internal_message or self.user_message
        self.retryable = self.default_retryable if retryable is None else retryable
        super().__init__(self.internal_message)

    # 返回不包含内部诊断文本和敏感数据的错误详情。
    def to_safe_details(self) -> ErrorDetails:
        """构造可供 UI 和结构化日志使用的安全错误详情。"""
        return ErrorDetails(
            error_code=self.error_code,
            user_message=self.user_message,
            retryable=self.retryable,
        )


class DomainError(ChatWithGirlError):
    """领域规则被违反。"""

    error_code = "domain.error"
    default_user_message = "当前操作不符合业务规则。"


class ValidationError(DomainError):
    """输入未通过业务校验。"""

    error_code = "validation.error"
    default_user_message = "输入内容不符合要求。"


class NotFoundError(ChatWithGirlError):
    """请求的业务对象不存在。"""

    error_code = "resource.not_found"
    default_user_message = "未找到请求的数据。"


class ConflictError(ChatWithGirlError):
    """操作与当前数据状态冲突。"""

    error_code = "resource.conflict"
    default_user_message = "数据状态已发生变化，请刷新后重试。"


class PersistenceError(ChatWithGirlError):
    """持久化操作失败。"""

    error_code = "persistence.error"
    default_user_message = "本地数据操作失败。"
    default_retryable = True


class ProviderError(ChatWithGirlError):
    """LLM Provider 调用失败。"""

    error_code = "provider.error"
    default_user_message = "模型服务暂时不可用。"
    default_retryable = True


class ProviderRateLimitError(ProviderError):
    """LLM Provider 触发限流。"""

    error_code = "provider.rate_limit"
    default_user_message = "请求过于频繁，请稍后重试。"


class ProviderTimeoutError(ProviderError):
    """LLM Provider 请求超时。"""

    error_code = "provider.timeout"
    default_user_message = "模型服务响应超时，请重试。"


class ProviderSchemaError(ProviderError):
    """LLM Provider 响应未通过结构校验。"""

    error_code = "provider.schema_invalid"
    default_user_message = "模型返回了无效结果，请重试。"


class PrivacyPolicyError(ChatWithGirlError):
    """数据未通过隐私策略检查。"""

    error_code = "privacy.policy_rejected"
    default_user_message = "当前内容未通过隐私检查。"


class ConfigurationError(ChatWithGirlError):
    """应用配置缺失或无效。"""

    error_code = "configuration.invalid"
    default_user_message = "应用配置无效，请检查设置。"
