---
name: zentao-bug-resolve
description: Bug修复团产品经理专用。收到 resolve 任务时，为已经创建 MR 的 bug 写解决备注，并通过编码 CLI（见 bugfix-cursor-call，默认 Cursor） 在禅道标记已解决。其他场景不要使用。
allowed-tools: Bash, Read, Write
---
# 禅道回写

启动、会话和结果提取只按 bugfix-cursor-call，不要手写 Cursor、Codex 或 Kiro 的参数。下文的 ask / force 是传给 call.sh 的模式。

## 输入
- `$RUN/bugs.json`
- `$RUN/plans/<组>.json`
- `$RUN/reports/<组>.md`
- `$RUN/regression/<组>.json`
- 团长给出的 MR 链接和分支名

## 写解决备注（每个 bug 一份，写到 $RUN/resolve/<组>.md）
```text
【原因】<rootCause，一两句，开发和测试都能看懂>
【解决方案】<fix 的摘要>
【影响面】用户可感知：<从用户角度写，例如“会话列表中含图片的消息”>；技术：<impactTech>
【验证】编译通过；单测 <n> 个通过；手工回归（<单一场景/整体回归>）通过 <a> 项，跳过 <b> 项
【代码】MR <链接>（分支 <分支>，提交 <短 SHA>）
```

## 任务说明模板（force 模式，新会话，前台执行）
```text
任务：只使用 MCP 服务 <mcp.zentao> 回写禅道。不要执行任何 shell 命令，不要修改任何文件。
对下面每个 bug：
1. 先查询当前状态；已经是“已解决”或“已关闭”的跳过，记为 skipped。
2. 执行“解决”：解决方案=<zentao.resolution>，解决版本=<zentao.resolvedBuild>，备注=该 bug 的备注全文（保留换行）。
3. 记录是否成功，以及失败时的错误信息。
<逐个列出：Bug #ID，然后是备注全文>
最后按约定输出 json 代码块，data 的格式：
{"results":[{"bugId":0,"result":"resolved|skipped|failed","error":""}]}
```

## 返回给团长
按 bugfix-cursor-call 的格式返回，并在【摘要】里列出每个 bug 的结果。有 failed 时，状态填 failed。
