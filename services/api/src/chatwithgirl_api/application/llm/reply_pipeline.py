# -*- coding: utf-8 -*-
# @Time: 2026/12/09 11:53
# @Author: MrWu
# @File: reply_pipeline.py
# @Software: Codex


import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError as SchemaValidationError

from chatwithgirl_api.application.llm.humanizer import Naturalness, assess_reply, comparable_text
from chatwithgirl_api.application.llm.ports import (
    ChatCompletionRequest,
    ChatMessage,
    CompletionPurpose,
    LlmProvider,
)
from chatwithgirl_api.application.llm.prompt_release import PromptRelease
from chatwithgirl_api.application.unit_of_work import UnitOfWork
from chatwithgirl_api.domain.contacts.entities import RelationshipStage
from chatwithgirl_api.domain.conversations.entities import ContentType, SenderType
from chatwithgirl_api.shared.errors import (
    ConflictError,
    NotFoundError,
    ProviderError,
    ProviderSchemaError,
    ValidationError,
)

_PII_PATTERNS = (
    (re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"), "[邮箱]"),
    (re.compile(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d(?:[ -]?\d){8}(?!\d)"), "[手机号]"),
    (re.compile(r"(?<!\d)(?:\d[ -]?){15,18}[\dXx](?!\w)", re.ASCII), "[证件或卡号]"),
    (
        re.compile(r"(?i)(?:api[_ -]?key|token|password|密码|口令)\s*[:：=]\s*[^\s,，;；]+"),
        "[凭据]",
    ),
)
_MESSAGE_FRAMING_BYTES = 64
# 生成请求只转发固定枚举及布尔值，预留空间覆盖这些字段和 JSON 包装。
_ANALYSIS_OVERHEAD_BYTES = 256
ReplyTone = Literal["natural", "playful", "warm", "calm", "direct"]


class ContextMessage(BaseModel):
    """脱敏后的单条消息，编号只在本次上下文中使用。"""

    id: str
    sender: SenderType
    content: str


class ReplyContext(BaseModel):
    """预览与分析、生成阶段共用的上下文。"""

    relationship_stage: RelationshipStage
    target_message_id: str
    messages: tuple[ContextMessage, ...]
    memories: tuple[str, ...]


class ReplyPreview(BaseModel):
    """进模型前可供用户确认的聊天数据和预览标识。"""

    preview_id: str
    prompt_release: str
    provider: str
    model: str
    candidate_count: int
    redaction_enabled: bool
    context: ReplyContext


class ReplyAnalysis(BaseModel):
    """从目标消息提取的意图、情绪和回复方向。"""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    primary_intent: Literal[
        "share",
        "complain",
        "question",
        "tease",
        "invite",
        "decline",
        "smalltalk",
        "care",
        "flirt",
        "other",
    ]
    emotion: Literal[
        "neutral",
        "happy",
        "tired",
        "annoyed",
        "sad",
        "excited",
        "embarrassed",
        "playful",
        "uncertain",
        "other",
    ]
    relationship_signal: Literal["warmer", "stable", "cooler", "unclear"]
    evidence_message_ids: list[str] = Field(max_length=30)
    reply_tone: ReplyTone
    should_ask_question: bool


class ReplyCandidate(BaseModel):
    """经校验的候选文本、语气、风险标记和风格评分。"""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    tone: ReplyTone
    text: str = Field(min_length=1, max_length=300)
    risk_flags: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(max_length=8)
    style_match: int = Field(ge=0, le=100)


class CandidateSet(BaseModel):
    """模型返回的候选列表。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    candidates: list[ReplyCandidate] = Field(min_length=1, max_length=5)


class ReviewedReply(ReplyCandidate):
    """包含本地文风检查结果的候选回复。"""

    naturalness_score: int = Field(ge=0, le=100)
    naturalness_issues: tuple[str, ...]
    rewritten: bool


class RewriteResult(BaseModel):
    """校验改写返回的单条文本。"""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=300)


class ReplyResult(BaseModel):
    """回复生成结果，包含分析、提示词版本和文风评分。"""

    preview_id: str
    prompt_release: str
    analysis: ReplyAnalysis
    candidates: list[ReviewedReply]
    rewrite_status: Literal["skipped", "applied", "kept_original"]


@dataclass(frozen=True, slots=True)
class ReplyOptions:
    """后端装配时传入的上下文、模型与候选数量配置。"""

    provider: str
    model: str
    base_url: str
    max_input_tokens: int
    message_limit: int
    memory_limit: int
    candidate_count: int
    redact: bool
    rewrite_threshold: int


# 遮盖已知联系人名称和常见可识别的敏感格式。
def _redact(content: str, names: tuple[str, ...]) -> str:
    for pattern, replacement in _PII_PATTERNS:
        content = pattern.sub(replacement, content)
    if names:
        name_pattern = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
        content = re.sub(name_pattern, "[联系人]", content, flags=re.IGNORECASE)
    return content


class ReplyPipeline:
    """按会话构建上下文，再经 Provider 完成分析与候选生成。"""

    # 注入数据库工作单元、模型端口和生成配置。
    def __init__(
        self,
        unit_of_work: Callable[[], UnitOfWork],
        provider: LlmProvider,
        options: ReplyOptions,
        prompts: PromptRelease,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._provider = provider
        self._options = options
        self._prompts = prompts

    # 读取当前会话、选取必要消息和记忆，并生成待确认的预览。
    def preview(self, contact_id: UUID, conversation_id: UUID) -> ReplyPreview:
        options = self._options
        with self._unit_of_work() as work:
            contact = work.contacts.get(contact_id)
            if contact is None or work.conversations.get(contact_id, conversation_id) is None:
                raise NotFoundError(user_message="未找到联系人或会话。")
            recent = work.messages.list_recent(
                contact_id, conversation_id, limit=options.message_limit
            )
            memories = (
                work.memories.list_active(
                    contact_id, at=datetime.now(UTC), limit=options.memory_limit
                )
                if options.memory_limit
                else ()
            )

        names = tuple(name for name in (contact.display_name, contact.alias) if name)
        messages = [
            ContextMessage(
                id=f"m{index}",
                sender=message.sender_type,
                content=_redact(message.content, names) if options.redact else message.content,
            )
            for index, message in enumerate(recent, start=1)
            if message.content_type in {ContentType.TEXT, ContentType.VOICE_TRANSCRIPT}
            and message.sender_type in {SenderType.OWNER, SenderType.CONTACT}
        ]
        target = next(
            (message for message in reversed(messages) if message.sender is SenderType.CONTACT),
            None,
        )
        if target is None:
            raise ValidationError(user_message="最近的会话记录中没有可分析的对方消息。")

        memory_texts = [f"{memory.memory_key}：{memory.memory_value}" for memory in memories]
        if options.redact:
            memory_texts = [_redact(item, names) for item in memory_texts]
        context = self._fit_context(contact.relationship_stage, target, messages, memory_texts)
        fingerprint_data = json.dumps(
            [
                str(contact_id),
                str(conversation_id),
                options.provider,
                options.model,
                options.base_url,
                options.candidate_count,
                options.redact,
                options.rewrite_threshold,
                self._prompts.version,
                self._prompts.analyze,
                self._prompts.generate,
                self._prompts.rewrite,
                context.model_dump_json(),
            ],
            ensure_ascii=False,
        )
        return ReplyPreview(
            preview_id=sha256(fingerprint_data.encode("utf-8")).hexdigest(),
            prompt_release=self._prompts.version,
            provider=options.provider,
            model=options.model,
            candidate_count=options.candidate_count,
            redaction_enabled=options.redact,
            context=context,
        )

    # 丢弃低优先级记忆和旧消息，确保保留的上下文可用于两次模型调用。
    def _fit_context(
        self,
        stage: RelationshipStage,
        target: ContextMessage,
        messages: list[ContextMessage],
        memories: list[str],
    ) -> ReplyContext:
        prompt_bytes = max(
            len(prompt.encode("utf-8"))
            for prompt in (self._prompts.analyze, self._prompts.generate)
        )
        context_budget = (
            self._options.max_input_tokens
            - prompt_bytes
            - _MESSAGE_FRAMING_BYTES
            - _ANALYSIS_OVERHEAD_BYTES
        )
        while True:
            context = ReplyContext(
                relationship_stage=stage,
                target_message_id=target.id,
                messages=tuple(messages),
                memories=tuple(memories),
            )
            # 使用 UTF-8 字节数保守估算输入用量，无需依赖特定模型的分词器。
            if len(context.model_dump_json().encode("utf-8")) <= context_budget:
                return context
            if memories:
                memories.pop()
                continue
            for index, message in enumerate(messages):
                if message is not target:
                    messages.pop(index)
                    break
            else:
                raise ValidationError(user_message="目标消息超过上下文预算，请缩短后再生成。")

    # 校验用户确认的预览，再串联结构化分析和候选生成。
    async def generate(self, preview: ReplyPreview, confirmed_preview_id: str) -> ReplyResult:
        if confirmed_preview_id != preview.preview_id:
            raise ConflictError(user_message="生成上下文已变化，请重新预览并确认。")
        context_json = preview.context.model_dump_json()
        analysis_json = await self._complete(
            self._prompts.analyze, context_json, purpose="reply_analysis"
        )
        try:
            analysis = ReplyAnalysis.model_validate_json(analysis_json)
        except SchemaValidationError:
            raise ProviderSchemaError(internal_message="消息分析输出未通过结构校验。") from None
        message_ids = {message.id for message in preview.context.messages}
        evidence = set(analysis.evidence_message_ids)
        if not evidence <= message_ids or (
            not evidence and analysis.relationship_signal != "unclear"
        ):
            raise ProviderSchemaError(internal_message="消息分析引用了缺失的关系证据。")

        generation_data = {
            "context": preview.context.model_dump(mode="json"),
            "analysis": {
                "primary_intent": analysis.primary_intent,
                "emotion": analysis.emotion,
                "relationship_signal": analysis.relationship_signal,
                "reply_tone": analysis.reply_tone,
                "should_ask_question": analysis.should_ask_question,
            },
            "candidate_count": preview.candidate_count,
        }
        candidates_json = await self._complete(
            self._prompts.generate,
            json.dumps(generation_data, ensure_ascii=False, separators=(",", ":")),
            purpose="reply_generation",
        )
        try:
            result = CandidateSet.model_validate_json(candidates_json)
        except SchemaValidationError:
            raise ProviderSchemaError(internal_message="候选回复输出未通过结构校验。") from None
        distinct_texts = {
            "".join(candidate.text.split()).casefold() for candidate in result.candidates
        }
        if (
            len(result.candidates) != preview.candidate_count
            or len(distinct_texts) != preview.candidate_count
        ):
            raise ProviderSchemaError(internal_message="候选回复的数量错误或文本重复。")
        return await self._review_candidates(preview, analysis, result.candidates)

    # 为所有候选评分，最多尝试改写一条低分回复，并保留原有顺序。
    async def _review_candidates(
        self, preview: ReplyPreview, analysis: ReplyAnalysis, candidates: list[ReplyCandidate]
    ) -> ReplyResult:
        texts = [candidate.text for candidate in candidates]
        stage = preview.context.relationship_stage

        # 只将其他候选作为相似度参照。
        def score(text: str, index: int) -> Naturalness:
            return assess_reply(
                text,
                texts[:index] + texts[index + 1 :],
                stage=stage,
                should_ask_question=analysis.should_ask_question,
            )

        ratings = [score(text, index) for index, text in enumerate(texts)]
        eligible = [
            index
            for index, rating in enumerate(ratings)
            if rating.score < self._options.rewrite_threshold
            and not candidates[index].risk_flags
            and _redact(texts[index], ()) == texts[index]
        ]
        rewrite_status: Literal["skipped", "applied", "kept_original"] = "skipped"
        rewritten_index: int | None = None
        if self._prompts.rewrite is not None and eligible:
            index = min(eligible, key=lambda item: ratings[item].score)
            rewritten = await self._try_rewrite(
                self._prompts.rewrite, candidates[index], stage, ratings[index].issues
            )
            rewrite_status = "kept_original"
            if rewritten is not None:
                updated = score(rewritten, index)
                normalized = comparable_text(rewritten)
                if (
                    normalized
                    and normalized not in {comparable_text(text) for text in texts}
                    and _redact(rewritten, ()) == rewritten
                    and updated.score > ratings[index].score
                    and set(updated.issues) <= set(ratings[index].issues)
                    and re.findall(r"\d+", rewritten) == re.findall(r"\d+", texts[index])
                ):
                    texts[index] = rewritten
                    rewritten_index = index
                    rewrite_status = "applied"
                    ratings = [score(text, i) for i, text in enumerate(texts)]

        return ReplyResult(
            preview_id=preview.preview_id,
            prompt_release=self._prompts.version,
            analysis=analysis,
            candidates=[
                ReviewedReply(
                    tone=candidate.tone,
                    text=texts[index],
                    risk_flags=candidate.risk_flags,
                    style_match=candidate.style_match,
                    naturalness_score=ratings[index].score,
                    naturalness_issues=ratings[index].issues,
                    rewritten=index == rewritten_index,
                )
                for index, candidate in enumerate(candidates)
            ],
            rewrite_status=rewrite_status,
        )

    # 只发送待改写文本、语气、关系阶段和问题标记，失败时保留候选原文。
    async def _try_rewrite(
        self,
        prompt: str,
        candidate: ReplyCandidate,
        stage: RelationshipStage,
        issues: tuple[str, ...],
    ) -> str | None:
        payload = json.dumps(
            {"text": candidate.text, "tone": candidate.tone, "stage": stage, "issues": issues},
            ensure_ascii=False,
        )
        size = len(prompt.encode("utf-8")) + len(payload.encode("utf-8")) + _MESSAGE_FRAMING_BYTES
        if size > self._options.max_input_tokens:
            return None
        try:
            result = await self._complete(prompt, payload, purpose="reply_rewrite")
            return RewriteResult.model_validate_json(result).text
        except (SchemaValidationError, ProviderError):
            return None

    # 请求 JSON 对象，保持系统提示与用户聊天数据分离。
    async def _complete(
        self,
        prompt: str,
        payload: str,
        *,
        purpose: CompletionPurpose,
    ) -> str:
        result = await self._provider.complete(
            ChatCompletionRequest(
                model=self._options.model,
                messages=(ChatMessage("system", prompt), ChatMessage("user", payload)),
                response_format="json_object",
                max_tokens=2048,
                purpose=purpose,
            )
        )
        return result.content
