# ADR-0001: 采用模块化单体而不是微服务

Status: Accepted

## Context

ChatWithGirl 当前是单用户 Windows 桌面应用，数据在本地 SQLite，主要外部依赖是 LLM API。

## Decision

采用 Modular Monolith + Clean Architecture。

## Consequences

正面：部署简单、调试容易、事务边界清晰、仍可通过 Ports 保持模块解耦。

负面：如果未来多用户云端规模明显扩大，需要进一步拆分服务。
