# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:05
# @Author: MrWu
# @File: test_logging.py
# @Software: Codex


import io
import json
import logging
from pathlib import Path

from chatwithgirl_api.infrastructure.logging import SafeJsonFormatter, configure_logging


# 验证结构化日志拒绝自由文本并仅输出白名单字段。
def test_safe_json_formatter_rejects_unstructured_message() -> None:
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    handler.setFormatter(SafeJsonFormatter(app_version="0.1.0", schema_revision="base"))
    logger = logging.getLogger("chatwithgirl.tests.safe_logging")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False

    logger.info(
        "provider.request Authorization: Bearer private-token",
        extra={
            "trace_id": "trace-1",
            "provider": "deepseek",
            "unsafe_chat_text": "不应输出的聊天正文",
        },
    )

    payload = json.loads(output.getvalue())
    assert payload["event"] == "log.unstructured_message"
    assert payload["trace_id"] == "trace-1"
    assert payload["provider"] == "deepseek"
    assert "unsafe_chat_text" not in payload
    assert "private-token" not in output.getvalue()


# 验证日志配置会同时写入安全的滚动文件日志。
def test_configure_logging_writes_json_log_file(tmp_path: Path) -> None:
    logger = configure_logging(
        log_dir=tmp_path,
        level="INFO",
        app_version="0.1.0",
        schema_revision="base",
    )
    try:
        logger.info("application.started", extra={"trace_id": "trace-2"})
        for handler in logger.handlers:
            handler.flush()

        payload = json.loads((tmp_path / "chatwithgirl.log").read_text(encoding="utf-8"))
        assert payload["event"] == "application.started"
        assert payload["trace_id"] == "trace-2"
    finally:
        for handler in tuple(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
