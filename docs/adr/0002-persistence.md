# ADR-0002: SQLite + SQLAlchemy + Alembic

Status: Accepted

## Context

桌面应用需要零配置持久化，同时希望具备正规 migration 与未来数据库替换能力。

## Decision

SQLite 作为 V1 production store；SQLAlchemy 作为 adapter；Alembic 管理 schema revision。

## Consequences

无需安装数据库服务；未来 PostgreSQL 替换成本可控。需要处理 SQLite writer concurrency 和发布升级 migration。
