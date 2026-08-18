# ADR-0003: LLM Provider 抽象

Status: Accepted

## Context

模型名称、API、成本、可用性会变化，业务不能绑定单个 SDK。

## Decision

Application 依赖 LLMProvider Port，DeepSeek 是 Infrastructure Adapter。

## Consequences

可以 Fake 测试和替换模型；需要维护 DTO 映射和 Provider contract。
