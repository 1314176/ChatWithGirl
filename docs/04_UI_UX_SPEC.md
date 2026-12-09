# ChatWithGirl UI/UX 规范 v2.0

## 1. 信息架构

```text
Main Shell
├─ Chat Workspace
├─ Contacts
├─ My Style
├─ History
├─ Quality & Usage
└─ Settings
```

主流程必须保持：

```text
选择联系人 -> 粘贴/输入 -> 生成 -> 复制
```

## 2. 主窗口原型

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ ChatWithGirl   v2.0                                  DeepSeek ●       ⚙ Settings │
├───────────────┬───────────────────────────────────────┬──────────────────────┤
│ Contacts      │ Conversation                          │ Context              │
│               │                                       │                      │
│ 🔎 Search     │ 14:21  她                            │ Stage: 熟悉          │
│ ● 小A         │ 今天上班好累                          │ Trend: Stable        │
│   今天上班... │                                       │                      │
│ ○ 小B         │ 14:23  我                            │ Memories             │
│               │ 又加班了？                            │ • 周一通常很忙       │
│ + New         │                                       │ • 喜欢甜品           │
│               │ 14:24  她                            │                      │
│               │ 对啊，完全不想动                      │ [Manage]             │
├───────────────┴───────────────────────────────────────┴──────────────────────┤
│ Paste latest conversation...                                  [Generate]     │
├──────────────────────────────────────────────────────────────────────────────┤
│ Strategy: 疲惫/吐槽 · 轻松接住 · 不强行追问                                 │
│                                                                              │
│ ★ Natural                                                                   │
│ 好家伙，今天这是被榨干了啊😂                         [Copy] [Edit] [Dislike] │
│                                                                              │
│ 😄 Playful                                                                  │
│ 今天公司这是逮着你一个人薅啊😂                       [Copy] [Edit] [Dislike] │
│                                                                              │
│ ♡ Warm                                                                      │
│ 那下班就别折腾了，回去赶紧躺会儿                      [Copy] [Edit] [Dislike] │
│                                                                              │
│ [Regenerate]                  3.2s · 1.8K input · cache 62%                 │
└──────────────────────────────────────────────────────────────────────────────┘
```

## 3. UI 状态机

### Idle

- Generate 可点击。
- 输入区可编辑。

### Preparing

- 本地组装上下文。
- 显示“正在准备上下文”。

### Analyzing

- 显示进度，不阻塞窗口。
- Cancel 可点击。

### Generating

- 候选区域 skeleton。

### Rewriting

- 只标注正在优化某个候选。

### Completed

- 显示候选与 usage。

### Failed

错误分三类展示：

- 网络/超时：可重试。
- API 配置：跳转设置。
- 数据/Schema：提供诊断 ID，不显示内部堆栈。

### Cancelled

- 保留用户输入。
- 不产生错误弹窗。

## 4. 关键交互

### 4.1 Copy

- 一次点击复制。
- 写 `copy` feedback。
- 非阻塞 toast。

### 4.2 Edit then Copy

- Candidate 进入 inline edit。
- 保存 original/final text。
- 写高价值 feedback。

### 4.3 Dislike

快速原因可选：

- 不像我。
- 太油。
- 太长。
- 太正式。
- 越界。
- 理解错了。

不强迫填写。

### 4.4 Privacy Preview

设置中提供“查看实际发送给模型的数据”入口。

用户可以看到：

- 哪些历史消息进入本次 Context。
- 哪些信息被脱敏。
- 预计 Token。

这是产品可信度和作品集价值都很高的功能。

## 5. 键盘体验

- `Ctrl+Enter`：Generate。
- `Esc`：取消生成/关闭浮层。
- `Ctrl+1/2/3`：复制候选 1/2/3。
- 搜索框支持 `Ctrl+F`。

## 6. Accessibility

- 不只依赖颜色表达状态。
- 所有 icon 有 tooltip。
- 支持 125%/150% Windows 缩放。
- 关键文字支持系统字体缩放。
- Tab 顺序合理。

## 7. UI 工程规范

- View 不包含业务规则。
- ViewModel 只调用 Application Use Case。
- 所有后台操作通过任务抽象。
- 不在 UI 层拼 Prompt。
- 不在 UI 层写 SQL。
- 不在 UI 层直接调用 DeepSeek SDK。
