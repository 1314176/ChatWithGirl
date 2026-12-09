# ChatWithGirl 测试与质量工程 v2.0

## 1. 测试金字塔

```text
        E2E
      Contract
    Integration
      Unit
```

比例不机械规定，但 Domain/Application 应以 Unit 为主。

## 2. Unit Test

重点：

- Context Budget。
- Relationship Policy。
- Humanizer Rules。
- Redaction。
- Candidate Ranking。
- Feedback Weight。
- Import Parser。
- Domain invariants。

全部使用 Fake Repository / Fake LLM，不访问网络。

## 3. Integration Test

- SQLite Repository。
- SQLAlchemy mapping。
- Alembic migration。
- FTS trigger。
- transaction rollback。
- backup/restore。

使用临时数据库。

## 4. Contract Test

### LLM Provider

验证：

- request 构造。
- schema validation。
- 429 mapping。
- timeout mapping。
- usage mapping。
- cache token mapping。

正式 CI 不应每次真实消耗 DeepSeek API；通过 recorded fixture/mock server 做主要契约测试，夜间或手工 pipeline 做真实 smoke test。

## 5. Golden Test

100 -> 300 -> 1000 个真实脱敏场景逐步扩充。

Prompt 修改必须跑 Golden Suite。

质量阈值退化超过设定范围时阻止发布。

## 6. UI Test

- ViewModel 状态转换。
- 生成中按钮禁用。
- cancel。
- error mapping。
- copy/edit feedback。

核心业务不依赖 UI 自动化才能覆盖。

## 7. E2E

最少覆盖：

1. 新建联系人。
2. 导入聊天。
3. Fake Provider 返回三候选。
4. 编辑并复制。
5. 重启应用。
6. 数据仍存在。
7. 反馈可查询。

## 8. Static Quality Gate

CI：

```text
ruff check
ruff format --check
mypy
pytest
coverage
build
```

建议：

- Domain/Application 对新代码类型检查严格。
- Release 分支不允许 warning-as-ignore 无理由堆积。
- TODO 必须关联 issue 或 ADR。

## 9. Import 与代码风格

导入顺序固定：

1. Python 标准库。
2. 第三方库。
3. 项目内部模块。
4. 常量。
5. 变量初始化。

函数需要解释性注释时，将说明写在函数定义上一行；公共 API 同时使用简洁 docstring 描述契约。

## 10. Coverage

建议门禁：

```text
Domain/Application >= 85%
Total >= 75%
Critical privacy/parser/humanizer >= 90%
```

覆盖率只是下限，不用无意义测试刷数字。

## 11. Release Quality Gate

必须全部通过：

- tests green。
- migration upgrade test green。
- no critical secret scan finding。
- Golden quality 无显著回退。
- installer smoke test。
- fresh install + upgrade install test。
- version/changelog ready。
