# ChatWithGirl 系统架构设计 v2.0

## 1. 架构风格

采用 **模块化单体 + Clean Architecture + DDD-inspired**。

选择模块化单体的原因：

- 当前是单用户 Windows 桌面应用，微服务不能带来独立扩缩容收益。
- 本地 SQLite 与 UI 生命周期天然适合单进程。
- 通过模块边界和接口抽象，同样可以展示企业级架构能力。
- 后期真正需要云同步/多用户时，再把 Application Service 抽成 HTTP 服务即可。

## 2. 分层

```text
┌─────────────────────────────────────────────────┐
│ Presentation                                    │
│ PySide6 View / ViewModel / Controller           │
└──────────────────────┬──────────────────────────┘
                       │ commands / queries
┌──────────────────────▼──────────────────────────┐
│ Application                                     │
│ Use Cases / DTO / Ports / Transaction Boundary │
└──────────────────────┬──────────────────────────┘
                       │ domain operations
┌──────────────────────▼──────────────────────────┐
│ Domain                                          │
│ Entities / Value Objects / Policies / Events    │
└──────────────────────▲──────────────────────────┘
                       │ implemented by
┌──────────────────────┴──────────────────────────┐
│ Infrastructure                                  │
│ SQLite / SQLAlchemy / DeepSeek / Keyring / FS   │
└─────────────────────────────────────────────────┘
```

规则：

- Presentation 不直接 import SQLAlchemy model。
- Domain 不 import PySide6、httpx、SQLAlchemy。
- Application 只依赖 Port/Interface。
- Infrastructure 负责实现 Port。
- `shared/` 只能放真正跨模块稳定能力，禁止成为杂物目录。

## 3. Bounded Modules

### 3.1 Contact

职责：联系人、备注、关系阶段、长期记忆。

### 3.2 Conversation

职责：会话、消息、导入、去重、检索。

### 3.3 Personalization

职责：用户风格画像、样本、反馈学习、Humanizer。

### 3.4 Generation

职责：Context Builder、Analyze、Generate、Rewrite、候选排序。

### 3.5 LLM Gateway

职责：Provider 抽象、DeepSeek Adapter、超时、重试、usage。

### 3.6 Prompt Registry

职责：Prompt Component、Release、校验、版本与实验。

### 3.7 Privacy

职责：脱敏、字段分类、发送策略、日志过滤、数据删除。

### 3.8 Operations

职责：设置、日志、审计、备份、升级、诊断。

## 4. 推荐源码目录

```text
ChatWithGirl/
├─ apps/
│  ├─ desktop/
│  │  ├─ src/chatwithgirl_desktop/
│  │  │  └─ presentation/
│  │  └─ tests/
│  └─ android/
├─ services/
│  └─ api/
│     ├─ config/
│     ├─ migrations/
│     ├─ src/chatwithgirl_api/
│     │  ├─ application/
│     │  ├─ bootstrap/
│     │  ├─ domain/
│     │  ├─ infrastructure/
│     │  ├─ presentation/
│     │  └─ shared/
│     └─ tests/
├─ contracts/
│  ├─ openapi/
│  └─ schemas/
├─ prompts/
├─ docs/
├─ scripts/
└─ packaging/
```

Windows 与 Android 客户端只通过 OpenAPI 契约调用 Backend，不直接导入 `chatwithgirl_api` 内部实现；核心业务、Prompt 编排、Provider 和持久化能力统一放在 `services/api`。

## 5. 核心 Port 接口

```text
ContactRepository
ConversationRepository
MemoryRepository
StyleRepository
FeedbackRepository
GenerationRepository
UnitOfWork
LLMProvider
PromptRepository
SecretStore
AuditSink
Clock
IdGenerator
```

### LLMProvider

```python
class LLMProvider(Protocol):
    async def analyze(self, request: AnalyzeRequest) -> AnalyzeResult: ...
    async def generate(self, request: GenerateRequest) -> ReplySet: ...
    async def rewrite(self, request: RewriteRequest) -> RewriteResult: ...
    async def health_check(self) -> ProviderHealth: ...
```

Provider 返回 Domain/Application DTO，不把 SDK response 泄露到上层。

## 6. 关键调用链

### 6.1 GenerateReplyUseCase

```text
UI
 ↓
GenerateReplyUseCase
 ↓
Load Contact
 ↓
Load Recent Messages
 ↓
Load Memories / Relationship / Style Examples
 ↓
Privacy Policy + Context Budget
 ↓
ContextEnvelope
 ↓
LLMProvider.analyze
 ↓
AnalysisResult validate
 ↓
LLMProvider.generate
 ↓
Humanizer.score
 ↓
[optional] LLMProvider.rewrite
 ↓
Persist Generation Session + Candidates + Usage
 ↓
Return ReplyViewModel
```

所有写入在清晰事务边界内执行；网络调用期间不保持 SQLite 写事务。

## 7. UI 异步模型

禁止：

- 在 Qt main thread 直接 `requests.post()`。
- 在按钮 slot 中执行数据库大查询。

推荐：

- Qt 主线程只处理 UI。
- 使用 asyncio + Qt event loop bridge，或统一 Worker Executor。
- Application Use Case 提供 async 接口。
- 每次生成拥有 `request_id` 和 Cancel Token。
- UI state machine：Idle -> Preparing -> Analyzing -> Generating -> Rewriting -> Completed/Failed/Cancelled。

## 8. 错误体系

错误分层：

```text
DomainError
ValidationError
NotFoundError
ConflictError
PersistenceError
ProviderError
ProviderRateLimitError
ProviderTimeoutError
ProviderSchemaError
PrivacyPolicyError
ConfigurationError
```

每个错误：

- 有稳定 `error_code`。
- 有用户可读消息。
- 有内部诊断消息。
- 可标记 retryable。
- 日志不包含 Secret。

## 9. Resilience

DeepSeek 调用策略：

- connect timeout / read timeout 分离。
- 429、部分 5xx：指数退避 + jitter。
- JSON/schema 失败：只允许一次结构修复重试。
- 用户取消后不再写入“成功候选”。
- Provider 不可用时返回可恢复错误，保留本地草稿。
- 后续可加入 Circuit Breaker，但 V1 不为单用户场景过度设计。

## 10. 配置架构

配置优先级：

```text
built-in defaults
< application.yaml
< user settings
< environment variables
< command line / test override
```

Secret 与普通配置完全分离。

开发/测试/生产：

```text
APP_ENV=development|test|production
```

生产环境：

- 禁止 debug stack trace 直接弹给用户。
- 禁止完整 Prompt/聊天正文进入普通日志。
- 禁止从 `.env` 读取生产 Secret。

## 11. Dependency Injection

不要求引入大型 DI Framework。

`bootstrap/container.py` 显式构建：

```text
Config
 -> Logger
 -> DB Engine
 -> UnitOfWork
 -> Repositories
 -> SecretStore
 -> DeepSeekProvider
 -> PromptRegistry
 -> UseCases
 -> ViewModels
```

优点：依赖一目了然，测试时容易替换 Fake。

## 12. 演进路线

### 当前

```text
PySide6 -> Application -> SQLite + DeepSeek
```

### 后期 Web/API

Application 层不变：

```text
PySide6 ─┐
         ├-> Application -> Domain
FastAPI ─┘                   ↓
                         Infrastructure
```

### 后期服务化

仅当出现以下真实需求才拆服务：

- 多用户账号体系。
- 云同步。
- 独立 Prompt/LLM 网关扩缩容。
- 多终端实时同步。

否则保持模块化单体。
