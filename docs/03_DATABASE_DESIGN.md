# ChatWithGirl 数据库设计 v2.0

## 1. 技术选型

Production V1：SQLite + SQLAlchemy 2.x + Alembic。

理由：

- 本地单用户桌面应用无需引入数据库服务进程。
- SQLite 部署成本最低，支持事务、WAL、FTS5。
- SQLAlchemy 负责 Persistence Adapter；Alembic 负责可追踪 schema migration。
- Repository Interface 使未来 PostgreSQL 替换不会侵入业务层。

## 2. Source of Truth

实现后，数据库结构的权威来源按顺序为：

1. Alembic migration history。
2. SQLAlchemy persistence models。
3. 本文档与 `services/api/migrations/schema_v2.sql` 仅作设计快照。

禁止生产环境使用“启动时 CREATE TABLE IF NOT EXISTS”代替 Migration。

当前首个迁移已实现 `contacts`、`conversations`、`messages`、`contact_memories` 和
`relationship_snapshots`。其余设计快照中的表随对应业务模块里程碑通过后续迁移加入，
不提前创建尚无领域模型和仓储契约的结构。

## 3. 数据域

### Conversation Domain

- contacts
- conversations
- messages
- message_attachments
- messages_fts

### Memory / Relationship

- contact_memories
- relationship_snapshots

### Personalization

- owner_profile
- style_examples
- feedback_events

### LLM / Prompt

- analysis_results
- generation_sessions
- reply_candidates
- prompt_releases
- llm_requests

### Operations

- app_settings
- audit_events
- backup_records

## 4. ID 策略

本地表使用 INTEGER PRIMARY KEY 作为内部高效主键。

同时对未来可能同步的数据增加 `public_id`，由应用层生成 UUID，避免以后云同步暴露自增 ID。

## 5. 时间策略

- 数据库存 UTC。
- Application 层生成 timezone-aware 时间。
- UI 转成本地时间显示。
- 不在业务代码中使用 naive datetime。

## 6. 删除策略

- 普通“删除联系人”：先 soft delete，写 `deleted_at`。
- “永久删除”：显式事务内级联清理。
- LLM 请求日志只保留最小诊断字段；不保留完整 Prompt 正文。
- 备份文件遵循独立保留策略。

## 7. 事务边界

使用 `UnitOfWork`：

```text
with uow:
    contact = repo.get(...)
    ...
    uow.commit()
```

原则：

- 网络请求期间不开写事务。
- 导入一批聊天是一个事务。
- 生成候选入库是一个事务。
- 反馈写入 + style sample 更新可以一个事务。

## 8. 索引策略

关键索引：

- messages(conversation_id, sent_at, id)
- conversations(contact_id, last_message_at)
- contact_memories(contact_id, status, memory_type)
- relationship_snapshots(contact_id, created_at desc)
- style_examples(contact_id, scene_tag, quality_score)
- generation_sessions(contact_id, created_at desc)
- feedback_events(contact_id, created_at desc)
- llm_requests(created_at desc, request_type)

索引必须由实际 query plan 验证，不为“看起来专业”无脑堆索引。

## 9. Migration 规范

Migration ID 示例：

```text
20260817_0001_initial_schema
20260820_0002_add_prompt_release
```

要求：

- 每次 schema 变更必须 migration。
- CI 从空库执行 upgrade head。
- CI 从上一正式版本数据库执行 upgrade head。
- destructive migration 必须先备份。
- 不直接修改已经发布的 migration 文件。

## 10. SQLite 运行参数

连接初始化：

```text
PRAGMA foreign_keys = ON
PRAGMA journal_mode = WAL
PRAGMA synchronous = NORMAL
PRAGMA busy_timeout = 5000
```

桌面端保持单 Writer 思维，避免多个后台任务同时争抢写锁。

## 11. FTS 与隐私

FTS5 会建立可搜索索引。如果生产版本启用数据库全库加密，FTS 可继续存在于同一加密数据库中。

若不能保证 at-rest encryption，则发布版本必须在隐私说明中明确本地聊天保存方式，并提供关闭全文索引选项。

## 12. Backup

使用 SQLite backup API/consistent snapshot，而不是简单复制正在写入的数据库文件。

备份元数据：

- app_version
- schema_revision
- created_at
- checksum
- encrypted flag

恢复前先校验 checksum 与 schema 兼容性。
