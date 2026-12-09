# ChatWithGirl

ChatWithGirl 是一个面向 Windows 桌面端、Android 客户端和 Backend API 的聊天回复辅助项目。仓库采用多端单仓结构，客户端围绕统一 API 契约演进，核心业务集中在 Backend。

## 当前状态

项目处于持续开发阶段。Backend 已具备领域模型、应用端口、FastAPI 入口以及 SQLite + SQLAlchemy + Alembic 持久化基线；桌面端保留客户端边界，Android 当前仅预留工程目录。

## 架构

- `apps/desktop`：PySide6 Windows 客户端，只通过 API 使用 Backend 能力。
- `apps/android`：Kotlin + Jetpack Compose 客户端的预留边界。
- `services/api`：FastAPI Backend，承载领域模型、应用端口、配置、基础设施和迁移。
- `contracts`：OpenAPI 与跨端 Schema 契约。
- `prompts`：版本化 Prompt 资产。

核心依赖方向遵循 Clean Architecture：客户端不直接依赖 Backend 内部实现，Backend 的 Domain 不依赖 UI、数据库或模型服务 SDK。

## 项目目录

```text
ChatWithGirl/
├─ apps/
│  ├─ desktop/
│  │  ├─ src/chatwithgirl_desktop/
│  │  └─ tests/
│  └─ android/
├─ services/
│  └─ api/
│     ├─ config/
│     ├─ migrations/
│     ├─ src/chatwithgirl_api/
│     │  └─ presentation/http/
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

## 启动 Backend

首次启动或数据库版本变化后，先执行迁移：

```powershell
.\.venv\Scripts\python.exe -m alembic -c services/api/migrations/alembic.ini upgrade head
```

再启动 Backend：

```powershell
.\.venv\Scripts\python.exe -m chatwithgirl_api
```

启动后可访问：

- 健康检查：`http://127.0.0.1:8000/health`
- OpenAPI：`http://127.0.0.1:8000/openapi.json`
- Swagger UI：`http://127.0.0.1:8000/docs`

## 启动 Desktop UI

```powershell
.\.venv\Scripts\python.exe -m chatwithgirl_desktop.main
```

当前 Desktop UI 为静态交互原型，后续里程碑将逐步接入 Backend 业务接口。

## 本地验证

```powershell
python -m ruff check apps services
python -m ruff format --check apps services
python -m mypy services/api/src apps/desktop/src
python -m pytest
```
