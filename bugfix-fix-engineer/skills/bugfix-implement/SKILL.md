---
name: bugfix-implement
description: Bug修复团修复工程师专用。收到 implement 任务时，通过编码 CLI（见 bugfix-cursor-call，默认 Cursor） 基于主分支切出修复分支、按已确认的方案修复并逐个提交；也处理验证或回归失败后的修正。其他场景不要使用。
allowed-tools: Bash, Read, Write
---
# 切分支、修复、提交

启动、会话和结果提取只按 bugfix-cursor-call，不要手写 Cursor、Codex 或 Kiro 的参数。下文的 ask / force 是传给 call.sh 的模式。

## 分支名
`<fixBranchPrefix><组id>-<ID1>-<ID2>…`，最多拼 4 个 ID；超过 4 个时用 `<fixBranchPrefix><组id>-<yyyyMMdd>`。
示例：fix/cfp/chat-1234-1240

## 准备
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
git -C "$FIX" status --porcelain                                         # 必须为空
git -C "$FIX" ls-remote origin "refs/heads/<主分支>" | cut -f1          # 第一次修复时，交给团长记为 baseShaBefore
```

## 任务说明模板（force 模式，组会话，后台执行）

首次修复：
```text
任务：在当前仓库修复以下已确认的 bug。
1. 执行 git fetch origin，然后执行 git checkout -b <分支名> origin/<主分支>。如果分支已经存在，停止并返回 needs_input。
2. 逐个 bug 按已确认的方案修改，只改方案列出的文件；补上方案里约定的单元测试。
3. 每个 bug 单独提交一次（代码和对应的单测放在同一个 commit），提交信息：<按 commitMessage 模板替换后的内容>。
4. 不要推送。不要跑完整编译，完整编译和单测由测试工程师负责；可以对改动涉及的模块做快速编译检查。
已确认的方案（含用户的补充意见）：
<逐个粘贴 confirmed 状态 bug 的方案>
最后按约定输出 json 代码块，data 的格式：
{"branch":"","base":"","commits":[{"bugId":0,"sha":"","message":""}],"changedFiles":[],"deviations":[{"file":"","reason":""}]}
```

修正模式（验证或回归失败后）：
```text
任务：在分支 <分支名> 上修正下面的问题，保持每个 bug 只有一个 commit。
1. 执行 git checkout <分支名>。
2. 问题：<编译错误摘录 / 失败的单测 / 回归失败项和用户描述>
3. 改完后执行 git commit --fixup=<对应 bug 的 commit>，然后执行 GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash origin/<主分支>。
4. 不要推送。
最后按约定输出 json 代码块，格式同首次修复。
```

## 收尾
1. 把 data 写入 `$RUN/verify/<组>-implement.json`。
2. 按 bugfix-guardrails 做“implement 之后”的检查。
3. 返回给团长，包括分支名、commit 列表和 deviations。
