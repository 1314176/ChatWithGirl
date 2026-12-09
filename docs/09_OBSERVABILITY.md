# ChatWithGirl 可观测性设计 v2.0

## 1. 目标

出现“生成失败”“卡住”“回复为空”“数据库慢”时，能够从日志和 trace id 快速定位，而不是要求用户截图整个控制台。

## 2. Structured Logging

字段：

```text
timestamp
level
event
trace_id
request_id
module
operation
duration_ms
error_code
app_version
schema_revision
provider
model
```

禁止默认记录：

- 聊天全文。
- Prompt 全文。
- API Key。

## 3. Trace

一次“生成”拥有统一 trace_id：

```text
GenerateReplyUseCase
  context.build
  privacy.redact
  llm.analyze
  schema.validate
  llm.generate
  humanizer.score
  llm.rewrite(optional)
  persistence.save
```

UI 错误弹窗可显示短诊断 ID。

## 4. Metrics

本地聚合：

- generation_count。
- success_rate。
- cancelled_rate。
- p50/p95 latency。
- input/output/cache tokens。
- provider_error_rate。
- schema_error_rate。
- humanizer_rewrite_rate。
- candidate_copy_rate。
- edit_then_copy_rate。

不需要一开始部署 Prometheus；本地 SQLite/JSON aggregate 即可。以后服务化再接 OpenTelemetry/Prometheus。

## 5. Log Rotation

- 按大小/天滚动。
- 设置最大保留天数和总大小。
- Crash log 单独目录。

## 6. Diagnostics Bundle

用户可导出诊断包：

```text
app_version
os_version
schema_revision
sanitized settings
recent error logs
crash dump metadata
```

默认不包含聊天正文和密钥。
