---
name: bugfix-deliver
description: Bug修复团修复工程师专用。收到 deliver-sync、deliver-push 任务时，通过编码 CLI（见 bugfix-cursor-call，默认 Cursor） 同步主分支、在需要时 rebase 并处理冲突、推送、创建或更新 MR。其他场景不要使用。
allowed-tools: Bash, Read, Write
---
# 同步、推送、创建 MR

启动、会话和结果提取只按 bugfix-cursor-call，不要手写 Cursor、Codex 或 Kiro 的参数。下文的 ask / force 是传给 call.sh 的模式。

## 准备：写 MR 描述（$RUN/mr/<组>.md）
```text
## 修复内容
| 禅道 | 标题 | 根因 | 修复方式 |
|---|---|---|---|
| #1234 | … | … | … |

## 影响面
<各 bug 的 impactTech 合并去重>

## 验证
编译：通过；单测：<n> 个通过；手工回归：<范围>，通过 <a> 项，跳过 <b> 项
回归报告摘要：<粘贴 $RUN/reports/<组>.md 的要点>

## 说明
本 MR 由 WorkBuddy「Bug修复团」通过编码 CLI 生成，提交前每个方案都经过人工确认。
```

## deliver-sync（force 模式，组会话，后台执行）
```text
任务：把分支 <分支名> 同步到最新的 origin/<主分支>。不要推送。
1. 执行 git checkout <分支名>，然后执行 git fetch origin。
2. origin/<主分支> 没有新提交时，直接返回 rebased=false。
3. 有新提交时，执行 git rebase origin/<主分支>：
   - 冲突只涉及格式、import、相邻行这类机械性改动的，自己解决，然后执行 git rebase --continue。
   - 冲突两边改了同一段逻辑，或者你无法确定保留哪一边的：执行 git rebase --abort，返回 status=needs_input。在 questions 里写清：冲突的文件、两边各改了什么、你建议怎么解决。
<用户已对冲突做出决定时加上这一段：按用户的决定解决冲突：<原话>>
最后按约定输出 json 代码块，data 的格式：
{"branch":"","head":"","rebased":false,"newCommitsFromBase":0,"conflicts":[{"file":"","resolution":""}]}
```

## deliver-push（force 模式，组会话，后台执行）
```text
任务：推送分支 <分支名>，并创建或更新 MR。
1. 执行 git checkout <分支名>。
2. 推送：远端还没有这个分支时，执行 git push -u origin <分支名>；远端已有、并且本次做过 rebase 时，执行 git push --force-with-lease origin <分支名>。不允许用其他方式推送。
3. 使用 MCP 服务 <mcp.gitlab>，查找源分支为 <分支名> 的已打开 MR：没有就创建（源分支 <分支名>，目标分支 <主分支>，标题 <按 mrTitle 模板替换后的内容>，描述用下面的内容）；已有就只更新描述。
4. 查询这个 MR 是否有冲突（has_conflicts / merge_status）。
MR 描述：
<粘贴 $RUN/mr/<组>.md 的全文>
最后按约定输出 json 代码块，data 的格式：
{"branch":"","head":"","pushed":true,"pushMode":"normal|force-with-lease","mr":{"iid":0,"url":"","hasConflicts":false}}
```

## 收尾
1. 结果写入 `$RUN/mr/<组>.json`。
2. deliver-push 之后，按 bugfix-guardrails 做“deliver-push 之后”的检查。
3. 返回给团长时写明：
   - deliver-sync：rebased 是 true 还是 false。为 true 时，团长要先派测试重新验证，再派 deliver-push。
   - deliver-push：mr.url 和 hasConflicts。hasConflicts 为 true 时，团长会再派一次 deliver-sync。
