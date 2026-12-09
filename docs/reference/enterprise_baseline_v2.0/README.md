# ChatWithGirl Enterprise Baseline v2.0

ChatWithGirl 是一款 Windows 桌面端“聊天回复副驾”。它基于用户自己的真实聊天风格、联系人独立上下文、关系阶段和历史反馈，通过可替换 LLM Provider 生成自然、可直接发送的候选回复。

本基准将原型级项目升级为可上线、可测试、可发布、可审计、可持续演进的企业级模块化单体工程，并兼顾软件开发岗位作品集展示价值。

## 设计目标

- 可上线：具备异常处理、配置隔离、数据迁移、日志、打包、升级、隐私与发布流程。
- 可维护：业务规则与 UI、数据库、LLM SDK 解耦。
- 可测试：Domain/Application 层可脱离 PySide6、SQLite、DeepSeek 进行单元测试。
- 可演进：SQLite 可平滑迁移到 PostgreSQL；DeepSeek 可替换为其他 Provider；桌面端未来可增加 Web/API 层。
- 可面试：架构决策、边界、权衡、质量门禁和关键指标均有文档和 ADR 可追溯。

## 核心架构

采用 **Modular Monolith + Clean Architecture + DDD-inspired bounded modules**。

依赖方向：

```text
Presentation -> Application -> Domain
      |              ^
      v              |
Infrastructure ------+
```

Domain 不依赖 PySide6、SQLAlchemy、DeepSeek SDK、SQLite、HTTP 客户端。

## 文档索引

1. `docs/01_PRD.md`：产品需求与验收标准
2. `docs/02_SYSTEM_ARCHITECTURE.md`：系统架构、模块边界、调用链
3. `docs/03_DATABASE_DESIGN.md`：数据模型、迁移、事务、索引
4. `docs/04_UI_UX_SPEC.md`：桌面 UI 信息架构与交互状态
5. `docs/05_PROMPT_ARCHITECTURE.md`：Prompt 分层、版本化、评测与 DeepSeek 接入
6. `docs/06_SECURITY_PRIVACY.md`：密钥、脱敏、数据最小化、审计
7. `docs/07_TEST_QUALITY.md`：测试金字塔、质量门禁、基准集
8. `docs/08_CICD_RELEASE.md`：CI/CD、安装包、版本、发布与回滚
9. `docs/09_OBSERVABILITY.md`：日志、Tracing、性能与故障诊断
10. `docs/10_PORTFOLIO_INTERVIEW.md`：跳槽项目讲解框架

## 推荐工程目录

```text
ChatWithGirl/
├─ pyproject.toml
├─ README.md
├─ src/chatwithgirl/
│  ├─ bootstrap/
│  ├─ presentation/
│  ├─ application/
│  ├─ domain/
│  ├─ infrastructure/
│  └─ shared/
├─ migrations/
├─ prompts/
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  ├─ contract/
│  ├─ e2e/
│  └─ golden/
├─ scripts/
├─ docs/
├─ packaging/
└─ .github/workflows/
```

## V2 开发阶段

- M00：工程基建、CI、配置、日志、异常体系
- M01：Domain Model + Repository Interface
- M02：SQLAlchemy + Alembic + SQLite Repository
- M03：联系人/会话/消息 Use Cases
- M04：LLM Provider + DeepSeek Adapter + Contract Test
- M05：Context Builder + Prompt Registry
- M06：Analyze / Generate / Humanizer Pipeline
- M07：PySide6 主界面 + 异步任务状态机
- M08：Feedback Learning + Style Profile
- M09：Privacy Redaction + Audit + Data Export/Delete
- M10：Golden Dataset + Prompt Evaluation
- M11：Windows 打包、升级、崩溃日志、发布门禁
- M12：Beta 验收与作品集整理
