# ChatWithGirl 企业级开发总基准 v2.0

## Architecture

- Modular Monolith
- Clean Architecture
- DDD-inspired modules
- Repository + Unit of Work
- Provider Adapter
- Explicit DI composition root

## Stack

- Python 3.11
- PySide6
- SQLAlchemy 2.x
- Alembic
- SQLite
- httpx async
- Pydantic v2
- pydantic-settings
- keyring
- tenacity
- pytest / pytest-asyncio / pytest-cov
-  ChatWithGirl/|-- .github/|-- config/|-- docs/|-- migrations/|-- packaging/|-- prompts/|-- scripts/|-- src/|   `-- chatwithgirl/`-- tests/text

## Hard Rules

1. UI 不调用 SQL。
2. UI 不调用 DeepSeek SDK。
3. Domain 不依赖任何基础设施库。
4. 网络请求不持有 SQLite 写事务。
5. API Key 不入库明文、不进日志、不进 Git。
6. Prompt 不硬编码在业务代码。
7. 每次生成有 trace_id。
8. 每次 LLM 输出必须 Schema validate。
9. 每个 DB 变更必须 Alembic migration。
10. 每个新功能必须有测试与错误处理。
11. 联系人上下文必须 contact-scoped。
12. 生产日志默认不包含聊天正文。
13. 所有模型名与参数配置化。
14. 用户最终修改后的文本优先作为风格反馈。
15. 不为了企业感引入无业务收益的微服务、MQ、K8s。

## Project Root

推荐：`E:\Projects\ChatWithGirl`

运行数据与项目源码分离；应用支持用户自定义数据目录。
