# generate_replies v2.0

任务：根据已验证 ANALYSIS_JSON 生成 3 条真正不同的即时通讯候选回复。

要求：
- Natural：最像用户本人。
- Playful：更轻松；不合适时退化为 casual。
- Warm：稍暖但不越级。
- 默认 4-30 个中文字符；上下文确有需要才更长。
- 不复述对方整句。
- 不为了维持聊天强行提问。
- 不虚构事实、昵称、邀请或承诺。
- 表情使用服从 OWNER_STYLE。
- 三条不能只是同义改写。

输出 JSON：
{
  "candidates": [
    {"rank": 1, "tone": "natural", "text": "", "risk_flags": [], "style_match": 0},
    {"rank": 2, "tone": "playful", "text": "", "risk_flags": [], "style_match": 0},
    {"rank": 3, "tone": "warm", "text": "", "risk_flags": [], "style_match": 0}
  ]
}
