# -*- coding: utf-8 -*-
# @Time: 2026/12/09 12:09
# @Author: MrWu
# @File: humanizer.py
# @Software: Codex


import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from chatwithgirl_api.domain.contacts.entities import RelationshipStage

_TEMPLATE_PHRASES = (
    "作为一个",
    "我理解你的感受",
    "希望这能帮到你",
    "感谢你的分享",
    "听起来你",
    "请随时告诉我",
)
_INTIMATE_PHRASES = ("宝贝", "亲爱的", "宝宝", "老婆", "老公", "爱你")
_EARLY_STAGES = {
    RelationshipStage.UNKNOWN,
    RelationshipStage.STRANGER,
    RelationshipStage.NEW_CONTACT,
}
_PENALTIES = {
    "template_phrase": 45,
    "too_long": 25,
    "excess_punctuation": 20,
    "extra_questions": 20,
    "intimacy_overreach": 55,
    "similar_candidate": 40,
}


@dataclass(frozen=True, slots=True)
class Naturalness:
    """本地文风规则计算的分数和原因。"""

    score: int
    issues: tuple[str, ...]


# 忽略符号与空白，保留有实际内容的字符供相似度检查。
def comparable_text(text: str) -> str:
    return "".join(char for char in text.casefold() if char.isalnum())


# 检查模板腔、篇幅、标点、越级称呼及候选过度相似。
def assess_reply(
    text: str,
    alternatives: Sequence[str],
    *,
    stage: RelationshipStage,
    should_ask_question: bool,
) -> Naturalness:
    normalized = comparable_text(text)
    issues: list[str] = []
    if any(phrase in normalized for phrase in _TEMPLATE_PHRASES):
        issues.append("template_phrase")
    if len(normalized) > 60:
        issues.append("too_long")
    if re.search(r"[!！?？]{3,}", text):
        issues.append("excess_punctuation")
    questions = len(re.findall(r"[?？]", text))
    if questions > (1 if should_ask_question else 0):
        issues.append("extra_questions")
    if stage in _EARLY_STAGES and any(phrase in normalized for phrase in _INTIMATE_PHRASES):
        issues.append("intimacy_overreach")
    for other in alternatives:
        compared = comparable_text(other)
        if normalized and (
            normalized == compared
            or (
                min(len(normalized), len(compared)) >= 8
                and SequenceMatcher(None, normalized, compared, autojunk=False).ratio() >= 0.85
            )
        ):
            issues.append("similar_candidate")
            break
    return Naturalness(max(0, 100 - sum(_PENALTIES[issue] for issue in issues)), tuple(issues))
