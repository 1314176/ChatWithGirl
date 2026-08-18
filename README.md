# ChatMate

ChatMate 是一个面向 Windows 桌面端、Android 客户端和 Backend API 的聊天回复辅助项目。仓库采用多端单仓结构，客户端围绕统一 API 契约演进，核心业务集中在 Backend。

## 当前状态

项目处于持续开发阶段。Backend 已迁入现有领域模型、应用端口、配置和基础设施基线；桌面端保留客户端边界，Android 当前仅预留工程目录。

## 架构

- `apps/desktop`：PySide6 Windows 客户端，只通过 API 使用 Backend 能力。
- `apps/android`：Kotlin + Jetpack Compose 客户端的预留边界。
- `services/api`：FastAPI Backend，承载领域模型、应用端口、配置、基础设施和迁移。
- `contracts`：OpenAPI 与跨端 Schema 契约。
- `prompts`：版本化 Prompt 资产。

核心依赖方向遵循 Clean Architecture：客户端不直接依赖 Backend 内部实现，Backend 的 Domain 不依赖 UI、数据库或模型服务 SDK。

## 项目目录

```text
ChatMate/
├─ apps/
│  ├─ desktop/
│  │  ├─ src/chatmate_desktop/
│  │  └─ tests/
│  └─ android/
├─ services/
│  └─ api/
│     ├─ config/
│     ├─ migrations/
│     ├─ src/chatmate_api/
│     └─ tests/
├─ contracts/
│  ├─ openapi/
│  └─ schemas/
├─ prompts/
├─ docs/
├─ scripts/
├─ packaging/
├─ .github/workflows/
├─ AGENTS.md
├─ pyproject.toml
├─ README.md
└─ .gitignore
```

## 本地验证

```powershell
python -m ruff check apps services
python -m ruff format --check apps services
python -m mypy services/api/src apps/desktop/src
python -m pytest
```
