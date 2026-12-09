# ChatWithGirl

ChatWithGirl 是一个面向 Windows 桌面端、Android 客户端和 Backend API 的聊天回复辅助项目。仓库采用多端单仓结构，客户端围绕统一 API 契约演进，核心业务集中在 Backend。

当前开发版本为 `0.0.6`。开发版本从 `0.0.1` 开始，每次交付将第三段数字加一，并添加对应的变更记录。最新版本与历次更新见 [开发版本记录](CHANGELOG.md)。

## 当前状态

按 v2.1 规划编号，M00–M01 已建立多端目录、Python 包及质量检查，M02 已交付 FastAPI 健康检查、OpenAPI、配置与统一错误模型，M03 已交付 SQLite 仓储和 Alembic 迁移。

M04 已实现联系人档案、会话和消息导入查询。M05 已建立 DeepSeek 与离线 Fake Provider。M06 已接入回复上下文预览、消息分析与候选生成接口。M07 加入提示词版本管理、自然度检查和有限改写。桌面端仍是静态原型，Android 已预留工程目录。

## 架构

- `apps/desktop`：PySide6 Windows 客户端，只通过 API 使用 Backend 能力。
- `apps/android`：Kotlin + Jetpack Compose 客户端的预留边界。
- `services/api`：FastAPI Backend，承载领域模型、应用端口、配置、基础设施和迁移。
- `contracts`：OpenAPI 与跨端 Schema 契约。
- `prompts`：版本化 Prompt 资产。
- `shared`：应用的统一开发版本。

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
├─ shared/src/chatwithgirl_version/
├─ docs/
├─ scripts/
├─ packaging/
├─ .github/workflows/
├─ AGENTS.md
├─ CHANGELOG.md
├─ pyproject.toml
├─ README.md
└─ .gitignore
```

## 启动 Backend

首次安装或更新本地可编辑安装时，在项目根目录执行 `.\.venv\Scripts\python.exe -m pip install --no-deps --editable .`。

首次启动或数据库版本变化后，先执行迁移：

```powershell
.\.venv\Scripts\python.exe -m alembic -c services/api/migrations/alembic.ini upgrade head
```

迁移与 Backend 默认使用项目根目录下的 `data/chatwithgirl.db`。如果需要指定其他数据目录，请在运行迁移和启动 Backend 时设置同一个 `CHATWITHGIRL_APP_DATA_DIR`。

再启动 Backend：

```powershell
.\.venv\Scripts\python.exe -m chatwithgirl_api
```

启动后可访问：

- 健康检查：`http://127.0.0.1:8000/health`
- OpenAPI：`http://127.0.0.1:8000/openapi.json`
- Swagger UI：`http://127.0.0.1:8000/docs`

### 验证联系人 API

在 Swagger UI 中执行 `POST /contacts`，使用如下请求体：

```json
{
  "display_name": "测试联系人",
  "alias": "联系人 A",
  "notes": "用于验证接口",
  "relationship_stage": "new_contact"
}
```

使用返回的 `public_id` 调用 `GET /contacts/{contact_id}`。使用 `PUT /contacts/{contact_id}` 提交完整档案，可附带 `is_archived` 为 `true` 或 `false` 执行归档或恢复。

`DELETE /contacts/{contact_id}` 将联系人标记为待永久删除。通过 `GET /contacts?include_archived=true&include_deleted=true` 可查看包含待删除记录的列表。仅对测试数据验证 `DELETE /contacts/{contact_id}/permanent?confirm=true`，该操作会永久删除待删除联系人及当前数据库中与其关联的数据。

### 验证会话与消息 API

1. 在 Swagger UI 中用联系人 UUID 调用 `POST /contacts/{contact_id}/conversations`，例如提交 `{"title": "周末聊天"}`。
2. 用返回的会话 UUID 调用 `POST /contacts/{contact_id}/conversations/{conversation_id}/messages`，提交 `{"messages": [{"sender_type": "contact", "content": "周末有空吗？"}]}`。
3. 对同一消息路径发出 GET 即可查询历史。可使用 `since`（含）和 `before`（不含）指定带时区的时间范围，使用 `limit` 限制条数。

批量导入默认保留所有正文，包括重复文本。需要重试去重时，为消息附带客户端生成的 `import_key` UUID。同一会话中，同标识、同内容的再次提交计入 `skipped`，同标识、不同内容返回冲突且整批不写入。

粘贴聊天记录时，先调用 `POST /contacts/{contact_id}/conversations/{conversation_id}/messages/preview`，请求体为 `{"text": "我：你好\\n她：你好呀"}`。预览结果支持按顺序提交 `sender_types`（值为 `owner`、`contact` 或 `system`）校正角色。确认后把相同文本和角色列表提交至 `POST /contacts/{contact_id}/conversations/{conversation_id}/messages/import-text`。解析支持全角或半角冒号，续行和空行会并入当前消息。重复提交按稳定导入标识跳过。

### 验证候选回复

离线演示时，在启动 Backend 前设置 `$env:CHATWITHGIRL_LLM_PROVIDER = "fake"`。使用真实模型时选用 `deepseek`，并仅在 Backend 环境中配置 `CHATWITHGIRL_LLM_API_KEY`。

1. 导入至少一条 `sender_type=contact` 的文本消息，然后在 Swagger UI 调用 `POST /contacts/{contact_id}/conversations/{conversation_id}/replies/preview`。
2. 查看将送入模型的消息和记忆，检查并确认敏感信息已妥善处理。默认会遮盖已知联系人名称、常见手机号、邮箱、证件或卡号及带标签的凭据。自由文本中的姓名和地址仍可能需要人工判断。
3. 将返回的标识填入 `{"preview_id": "..."}`，提交到同路径下的 `POST /replies`。默认返回一份分析和三条候选。收到 `409` 时重新预览并确认。Fake 模式使用固定演示文案，不评估真实聊天质量。

预览和生成结果通过 `prompt_release` 标明实际使用的提示词版本。默认是
`chatwithgirl-prompt-2.2.0`。如需回滚，在启动前设置
`$env:CHATWITHGIRL_GENERATION_PROMPT_RELEASE = "chatwithgirl-prompt-2.1.0"`，然后重新预览。
回滚版本仍提供本地评分，并停用自动改写。

候选结果包含 `naturalness_score`、`naturalness_issues` 和 `rewritten`。新版每次最多尝试
改写一条低于默认阈值 65 的候选。只有通过格式和本地规则检查、且评分提高的改写才会替换原文。
自然度分数衡量约定的文风特征，事实准确性和表达是否适合当前对话仍需人工判断。
运行中的提示词定义见 [发布清单](services/api/src/chatwithgirl_api/infrastructure/llm/prompt_releases.toml)，
离线评测样例见 [自然度样例集](services/api/tests/golden/reply_naturalness_v1.json)。

## 启动 Desktop UI

```powershell
.\.venv\Scripts\python.exe -m chatwithgirl_desktop.main
```

当前 Desktop UI 为静态交互原型，后续里程碑将逐步接入 Backend 业务接口。

## 本地验证

```powershell
python -m ruff check apps services shared
python -m ruff format --check apps services shared
python -m mypy services/api/src apps/desktop/src shared/src
python -m pytest
```
