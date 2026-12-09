# -*- coding: utf-8 -*-
# @Time: 2026/12/09 12:11
# @Author: MrWu
# @File: test_reply_naturalness.py
# @Software: Codex


import json
from pathlib import Path
from typing import TypedDict, cast

import pytest

from chatwithgirl_api.application.llm.humanizer import assess_reply
from chatwithgirl_api.domain.contacts.entities import RelationshipStage


class GoldenCase(TypedDict):
    """单个合成场景的上下文、候选和标注。"""

    case_id: str
    stage: str
    recent_message: str
    text: str
    alternatives: list[str]
    should_ask_question: bool
    issues: list[str]


_DATASET = Path(__file__).with_name("reply_naturalness_v1.json")
_CASES = cast(list[GoldenCase], json.loads(_DATASET.read_text(encoding="utf-8"))["cases"])


# 用人工标注的合成场景校验自然度标记与分数。
@pytest.mark.parametrize("case", _CASES, ids=[case["case_id"] for case in _CASES])
def test_golden_reply_naturalness(case: GoldenCase) -> None:
    result = assess_reply(
        case["text"],
        case["alternatives"],
        stage=RelationshipStage(case["stage"]),
        should_ask_question=case["should_ask_question"],
    )
    assert set(result.issues) == set(case["issues"])
    if case["issues"]:
        assert 0 <= result.score < 100
    else:
        assert result.score == 100
