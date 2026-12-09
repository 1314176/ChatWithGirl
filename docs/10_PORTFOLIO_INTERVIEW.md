# ChatWithGirl 跳槽作品集 / 面试讲解指南

## 1. 项目一句话

“我独立设计并实现了一款 Windows AI 聊天副驾，重点不是简单调用大模型，而是解决长期上下文、个性化风格、Prompt 版本治理、LLM 输出可靠性、第三方隐私和桌面应用工程化问题。”

## 2. 面试时重点讲什么

不要把重点讲成：

> 我调了 DeepSeek API，然后给出三条回复。

要讲成：

> 我把 LLM 当作不稳定外部依赖，通过 Clean Architecture 把业务规则、数据层和 Provider 解耦，并用结构化输出、Schema 校验、Golden Dataset、Prompt Release、反馈闭环和可观测性保证质量。

## 3. 架构亮点

### 亮点 A：模块化单体而不是盲目微服务

能说明：

- 当前单用户桌面场景为什么微服务是过度设计。
- 如何通过 Port/Adapter 保留未来服务化能力。

### 亮点 B：LLM Provider abstraction

展示：

- DeepSeek 只是 Adapter。
- Fake Provider 让核心逻辑可测试。
- Model 名、参数、Provider 配置化。

### 亮点 C：Prompt as Code

展示：

- Prompt 版本。
- Prompt Release。
- Golden Dataset。
- A/B 指标。
- Schema contract。

### 亮点 D：Privacy by Design

展示：

- 最小上下文。
- PII redaction。
- SecretStore。
- Privacy Preview。
- Sanitized diagnostics。

### 亮点 E：数据闭环

展示：

```text
AI candidate
 -> user edit
 -> feedback event
 -> style example
 -> future retrieval
```

不是纯 Prompt demo。

## 4. 可量化结果

最终 README 应展示真实测试数据，例如：

```text
Golden cases: 300
Top-3 usable rate: 84.7%
Avg edit chars: 4.8
Hallucination rate: 0.6%
P95 app overhead: 180ms
Unit tests: 320
Coverage: 82%
```

只能写真实测得的数据，不造数字。

## 5. 面试可能追问

### 为什么 SQLite？

回答重点：本地单用户、零服务依赖、WAL/FTS/事务足够；Repository 隔离未来 PostgreSQL。

### 为什么不直接把所有聊天发给大模型？

回答重点：隐私、成本、噪声、上下文质量、缓存命中、可解释性。

### LLM 输出 JSON 还是会错怎么办？

回答重点：Provider JSON mode + Pydantic + Domain validation + 有限重试 + fallback error，不 regex 硬救。

### 怎么防串联系人？

回答重点：contact-scoped repository queries、ContextEnvelope invariant、integration tests、trace。

### 为什么 Analyze/Generate 两段？

回答重点：职责分离、可测试、可观测、便于独立优化和评测。

### AI 味怎么衡量？

回答重点：不是一个“神秘 Prompt”，而是 Humanizer rule + 用户真实样本 + 人工 Golden label + 编辑距离。

## 6. GitHub 仓库最终应该展示

- 清楚 README。
- 架构图。
- ADR。
- Screenshot/GIF。
- CI badge。
- Test/coverage。
- Release installer。
- Changelog。
- Sample sanitized dataset。
- 不上传真实聊天和 API Key。
