# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:05
# @Author: MrWu
# @File: test_errors.py
# @Software: Codex


from chatwithgirl_api.shared.errors import ProviderTimeoutError


# 验证安全错误详情不会暴露内部诊断文本。
def test_safe_error_details_exclude_internal_message() -> None:
    error = ProviderTimeoutError(internal_message="Authorization: Bearer private-token")

    details = error.to_safe_details()

    assert details.error_code == "provider.timeout"
    assert details.user_message == "模型服务响应超时，请重试。"
    assert details.retryable is True
    assert "private-token" not in repr(details)
