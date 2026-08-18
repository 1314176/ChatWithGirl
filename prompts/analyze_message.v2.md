# analyze_message v2.0

任务：分析对方最新消息，只输出回复策略，不直接生成最终回复。

输出 JSON：
{
  "primary_intent": "share|complain|question|tease|invite|decline|smalltalk|care|flirt|other",
  "emotion": {"label": "neutral|happy|tired|annoyed|sad|excited|embarrassed|playful|uncertain|other", "intensity": 0, "confidence": 0.0},
  "relationship_signal": {"direction": "warmer|stable|cooler|unclear", "confidence": 0.0, "evidence_message_ids": []},
  "reply_strategy": {"goal": "", "tone": "natural|playful|warm|calm|direct", "target_length": "very_short|short|medium", "should_ask_question": false, "should_flirt": false, "avoid": []},
  "memory_candidates": [],
  "context_gaps": []
}

规则：
- intensity 0-3。
- evidence 只能引用输入中存在的 message id。
- 无明显证据时 relationship_signal.direction=unclear。
- 普通吐槽不自动解释成“需要安慰”。
