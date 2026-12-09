# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:45
# @Author: MrWu
# @File: configuration.py
# @Software: Codex


import json
import logging
import re
import sys
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SAFE_EXTRA_FIELDS = (
    "trace_id",
    "request_id",
    "operation",
    "duration_ms",
    "error_code",
    "provider",
    "model",
)
_SAFE_EVENT_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*$")
_SENSITIVE_PATTERNS = (
    (
        re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,;]+"),
        r"\1<redacted>",
    ),
    (
        re.compile(r"(?i)\b(api[_-]?key|token|password)\b(\s*[:=]\s*)[^\s,;]+"),
        r"\1\2<redacted>",
    ),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"), "<redacted>"),
)


# 对可能包含凭据的日志文本执行兜底脱敏。
def _redact_text(value: str) -> str:
    redacted_value = value
    for pattern, replacement in _SENSITIVE_PATTERNS:
        redacted_value = pattern.sub(replacement, redacted_value)
    return redacted_value


# 仅允许稳定事件名进入日志，拒绝可能包含聊天正文的自由文本。
def _safe_event(value: str) -> str:
    if _SAFE_EVENT_PATTERN.fullmatch(value):
        return value
    return "log.unstructured_message"


# 将日志扩展字段限制为 JSON 可序列化的基础类型。
def _safe_value(value: object) -> str | int | float | bool | None:
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return _redact_text(str(value))


class SafeJsonFormatter(logging.Formatter):
    """仅输出白名单字段并执行凭据脱敏的 JSON 日志格式器。"""

    # 保存每条日志都需要携带的非敏感应用元数据。
    def __init__(self, *, app_version: str, schema_revision: str) -> None:
        super().__init__()
        self._app_version = app_version
        self._schema_revision = schema_revision

    # 将日志记录转换为不含完整异常堆栈的单行 JSON。
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, str | int | float | bool | None] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "event": _safe_event(record.getMessage()),
            "module": record.name,
            "app_version": self._app_version,
            "schema_revision": self._schema_revision,
        }
        for field_name in _SAFE_EXTRA_FIELDS:
            if hasattr(record, field_name):
                payload[field_name] = _safe_value(getattr(record, field_name))
        if record.exc_info is not None and record.exc_info[0] is not None:
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


# 配置控制台与滚动文件日志，并返回 ChatWithGirl 根 Logger。
def configure_logging(
    *,
    log_dir: Path,
    level: str,
    app_version: str,
    schema_revision: str,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 5,
) -> logging.Logger:
    """创建默认不记录聊天正文和密钥的结构化日志管道。"""
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = SafeJsonFormatter(app_version=app_version, schema_revision=schema_revision)

    logger = logging.getLogger("chatwithgirl")
    logger.setLevel(level.upper())
    logger.propagate = False
    for existing_handler in tuple(logger.handlers):
        logger.removeHandler(existing_handler)
        existing_handler.close()

    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    file_handler = RotatingFileHandler(
        log_dir / "chatwithgirl.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger
