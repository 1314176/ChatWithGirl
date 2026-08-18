# ADR-0004: 云端 LLM 采用最小上下文与默认脱敏

Status: Accepted

## Context

聊天记录包含第三方个人信息，云端 LLM 调用不应默认发送全部历史。

## Decision

Context Builder 最小化数据；Privacy Gateway 在 Provider 前执行脱敏；用户可查看 Privacy Preview。

## Consequences

降低泄露面并提高可解释性；需要额外维护实体替换映射与上下文质量评估。
