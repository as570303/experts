---
name: zentao-bug-intake
description: Bug修复团产品经理专用。收到 intake 任务时，通过编码 CLI（见 bugfix-cursor-call，默认 Cursor） 只读查询禅道里指派给我的激活 bug，整理、分组并标出信息不足的 bug。其他场景不要使用。
allowed-tools: Bash, Read, Write
---
# 拉取和整理禅道 bug

启动、会话和结果提取只按 bugfix-cursor-call，不要手写 Cursor、Codex 或 Kiro 的参数。下文的 ask / force 是传给 call.sh 的模式。

## 步骤
1. 用下面的模板写 `$RUN/prompts/intake-all.md`。
2. 按 bugfix-cursor-call 的说明调用：ask 模式，新会话，前台执行，然后提取结果。
3. 把 data.bugs 写入 `$RUN/bugs.json`。
4. 按下面的规则分组，写入 `$RUN/groups.json`，格式是 `[{"id":"chat","module":"聊天","bugIds":[1234,1240]}]`。
5. 标出信息不足的 bug，按格式返回给团长。

## 任务说明模板
```text
任务：只读查询禅道 bug，不修改禅道里的任何数据，不修改任何文件。
1. 使用 MCP 服务 <mcp.zentao>，查询“指派给我”且状态为“激活”的全部 bug，覆盖所有产品，分页取全。
2. 读取每个 bug 的详情：标题、所属产品、模块名称和模块 ID、严重程度、优先级、重现步骤、期望结果、实际结果、环境或版本、附件和截图链接、创建人、创建时间。
3. 筛选条件：<filter，没有就写“无”>。按条件过滤后再返回；条件含糊时全部返回，并在 summary 里说明。
4. 重现步骤里的 HTML 转成纯文本，保留步骤序号。
最后按约定输出 json 代码块，data 的格式：
{"total":0,"bugs":[{"id":0,"title":"","product":"","module":"","moduleId":0,"severity":0,"pri":0,"steps":"","expected":"","actual":"","env":"","attachments":[],"openedBy":"","openedDate":""}]}
```

## 分组规则
1. 优先按禅道的模块字段分组；没有模块的，按标题和复现步骤里的页面或功能归类。
2. 组 id 只能用 [a-z0-9-]，长度 2~20：
   聊天→chat，群聊→group，直播→live，电商或店铺→shop，钱包→wallet，会议→meeting，音视频通话→rtc，推送→push，社群或社区→community，翻译→translate，登录或注册→auth，设置→settings。
   其他模块用 m<模块ID>。
3. 同一组内按严重程度、再按优先级排序。

## 判定为信息不足的情况
- 只有标题，没有复现步骤，也没有截图或日志
- 复现步骤依赖特定账号或数据，但没写是哪个
- 期望结果不明确，无法判断什么才算修好

## 返回给团长
按 bugfix-cursor-call 的格式返回，并在【摘要】里附上：
- 每组的 bug 列表，格式是“#ID [严重/优先] 标题”
- 信息不足的 bug 及原因
