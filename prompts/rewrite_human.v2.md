# rewrite_human v2.0

仅当本地 Humanizer 低于阈值时调用。

保持原意，只修复 DETECTED_PROBLEMS。

禁止：
- 新增事实或承诺。
- 提高亲密等级。
- 把短句扩成长段。
- 机械增加“哈哈哈”或 emoji。

输出 JSON：
{"text": "", "changed": true, "fixed": []}
