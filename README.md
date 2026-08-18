# ChatMate

ChatMate 是一个面向 Windows 桌面端、Android 客户端和可选 API 服务的聊天回复副驾项目。仓库采用多端单仓结构，共享领域规则、应用端口、契约、提示词和数据库迁移资产。

## 当前状态

项目处于持续开发阶段。Python 核心包和桌面端基础设施已有初始实现；Android 客户端与 API 服务目前仅建立工程边界，尚未引入运行时依赖。

## 架构

- `packages/python/chatmate_core`：跨端复用的领域模型、应用端口和共享错误体系。
- `apps/desktop`：PySide6 桌面端、启动配置及桌面基础设施适配器。
- `apps/android`：Android 客户端工程。
- `services/api`：后续可选的服务端 API 边界。
- `contracts`：OpenAPI 与跨端 Schema 契约。
- `prompts`：版本化 Prompt 资产。
- `migrations`：数据库迁移及设计快照。

核心依赖方向遵循 Clean Architecture：应用端依赖核心包，核心包不依赖 UI、数据库或模型服务 SDK。

## 项目目录

```text
ChatMate/
├─ apps/
│  ├─ desktop/
│  │  ├─ config/
│  │  ├─ src/chatmate_desktop/
│  │  └─ tests/
│  └─ android/
│     ├─ app/
│     ├─ gradle/
│     └─ build.gradle.kts
├─ services/
│  └─ api/
│     ├─ src/
│     └─ tests/
├─ packages/
│  └─ python/
│     └─ chatmate_core/
│        ├─ src/chatmate_core/
│        └─ tests/
├─ contracts/
│  ├─ openapi/
│  └─ schemas/
├─ prompts/
├─ migrations/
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
python -m ruff check apps packages
python -m ruff format --check apps packages
python -m mypy packages/python/chatmate_core/src apps/desktop/src
python -m pytest
```
