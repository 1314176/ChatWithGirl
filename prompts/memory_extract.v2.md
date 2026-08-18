# memory_extract v2.0

从新增聊天中提取未来可能影响回复的稳定信息。

只提取明确出现的信息，不做敏感属性推断或心理诊断。

输出 JSON：
{
  "memories": [
    {"memory_type": "fact|preference|event|topic|boundary|relationship_note", "key": "", "value": "", "confidence": 0.0, "source_message_ids": []}
  ]
}
