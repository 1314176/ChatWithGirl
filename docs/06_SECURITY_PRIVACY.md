# ChatWithGirl 安全与隐私设计 v2.0

## 1. 数据分类

### S0 Public

应用版本、非敏感配置。

### S1 Internal

Prompt 版本、质量指标、错误码。

### S2 Personal

联系人别名、聊天内容、记忆、关系状态。

### S3 Secret / Highly Sensitive

API Key、身份证号、银行卡、精确住址、认证 Token。

## 2. Secret Management

生产：

- API Key 使用 Windows Credential Manager/SecretStore Adapter。
- SQLite 只保存 secret reference，例如 `deepseek.default`。
- 日志对 `Authorization`、API Key 自动 redact。

开发：

- 可支持环境变量。
- `.env` 必须 `.gitignore`。
- CI 通过 secret store 注入。

## 3. Data Minimization

发送 LLM 前：

```text
Context Selection
 -> PII Detection/Redaction
 -> Policy Check
 -> Token Budget
 -> Provider Request
```

默认替换：

- 手机号。
- 真实姓名。
- 精确地址。
- 身份证。
- 银行卡。
- 账号密码/token。

联系人真实显示名默认转稳定内部代号。

## 4. Privacy Preview

生产版提供“本次将发送的数据”预览。

这是重要的隐私控制：用户能知道哪些聊天被发送到第三方 API。

## 5. Logging Policy

默认日志禁止：

- 完整 Prompt。
- 完整聊天正文。
- API Key。
- Authorization header。
- 高敏感字段。

允许：

- request_id。
- provider/model。
- token usage。
- latency。
- error_code。
- context item counts。
- fingerprint/hash。

开发环境若需正文 Debug，必须显式开启并显示风险警告。

## 6. Local Data Protection

上线门禁：

- 数据目录使用当前 Windows 用户可写目录/用户指定目录。
- 安装程序不要求管理员权限，除非确有必要。
- API Key 始终由系统 SecretStore 保护。
- 聊天数据库上线前必须完成 at-rest encryption 方案评估。

推荐两种方案择一：

1. SQLCipher：全库加密，FTS 仍在加密库内部。
2. 字段级 AES-GCM：更灵活，但搜索与迁移复杂度高。

正式商用版倾向 SQLCipher；作品集 Beta 可以明确记录“已实现 Secret 安全存储，数据库加密列为 production hardening gate”。

## 7. Audit

审计事件：

- contact.create/update/delete。
- data.export。
- backup.restore。
- settings.provider_change。
- prompt.release_change。
- privacy.redaction_disabled。

审计不保存聊天正文。

## 8. Data Subject Operations

尽管产品是本地单用户，也应提供：

- 查看。
- 导出。
- 删除。
- 清除全部本地数据。

后续若上线云端，再单独做服务端隐私合规评估。

## 9. Threat Model 摘要

### T1 API Key 泄露

控制：SecretStore、日志过滤、Git secret scan。

### T2 联系人数据发错上下文

控制：contact_id invariant、Repository scope、集成测试。

### T3 Prompt Injection

控制：系统规则、数据边界、结构化输出、聊天正文视为不可信数据。

### T4 日志泄露聊天

控制：structured logging whitelist，而不是 blacklist。

### T5 数据库损坏

控制：WAL、transaction、backup、migration test。

### T6 恶意/错误升级包

控制：HTTPS release、checksum、代码签名（正式发布）。
