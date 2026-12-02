---
name: bugfix-plan
description: Bug修复团修复工程师专用。收到 branches 任务时列出候选主分支；收到 plan 任务时，通过编码 CLI（见 bugfix-cursor-call，默认 Cursor） 只读分析根因，给出修复方案。其他场景不要使用。
allowed-tools: Bash, Read, Write
---
# 候选主分支与修复方案

启动、会话和结果提取只按 bugfix-cursor-call，不要手写 Cursor、Codex 或 Kiro 的参数。下文的 ask / force 是传给 call.sh 的模式。

## 一、候选主分支（branches 任务，只读，不调用编码 CLI）
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
git -C "$FIX" fetch origin --prune
git -C "$FIX" for-each-ref --sort=-committerdate --count=5 \
  --format='%(refname:short)  %(committerdate:relative)' $(jq -r '.baseBranchPatterns[]' "$CFG")
```
把结果按 bugfix-cursor-call 的格式返回给团长。

## 二、修复方案（plan 任务）

### 准备：对齐分析基准（guardrails 允许的唯一例外）
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
[ -z "$(git -C "$FIX" status --porcelain)" ] && git -C "$FIX" fetch origin && git -C "$FIX" checkout --detach "origin/<主分支>" && git -C "$FIX" rev-parse HEAD
```
工作区不干净时不要执行，直接返回 check_failed。
多个组同时出方案时，只需要做一次准备。没有组会话时，先新建一个，并把 ID 返回给团长。

### 任务说明模板（ask 模式，组会话，前台执行）
```text
任务：只读分析，不修改任何文件，不执行任何 git 写操作。当前工作区就是 origin/<主分支> 的代码。
待分析的 bug（来自禅道）：
<逐个粘贴 bugs.json 里本组 bug 的全部字段>

对每个 bug：
1. 找到根因，给出证据：文件路径:行号，必要时附上关键代码片段。
2. 给出修复方案：怎么改、改哪些文件、预计改动多少行。只做修复这个 bug 所需的最小改动，不顺手重构。
3. 判断能不能补一个复现这个 bug 的单元测试（纯逻辑类问题优先补），写出测试类名和要点；不能补就说明原因。
4. 评估风险（低/中/高）、置信度（高/中/低），以及技术影响面（调用链、受影响的页面和模块）。
5. 根因如果在 submodule/ 下，设置 rootCauseInSubmodule=true，只写分析，不出方案。
6. 信息不足以定位时，status=needs_input，在 questions 里写清需要用户补充什么。
<重新出方案时加上这一段：用户对 #<ID> 的修改意见：<原话>。只重做这个 bug 的方案。>
最后按约定输出 json 代码块，data 的格式：
{"plans":[{"bugId":0,"rootCause":"","evidence":[],"fix":"","files":[],"estimatedLines":0,"unitTest":"","risk":"低","confidence":"高","impactTech":"","rootCauseInSubmodule":false}]}
```

### 收尾
1. 把 data.plans 写入 `$RUN/plans/<组>.json`。重新出方案时，只替换对应的那个 bug。
2. 只读检查：`git -C "$FIX" status --porcelain` 必须为空，HEAD 必须和准备阶段输出的一致。
3. 置信度为“低”的 bug，在【问题】里列出来，状态返回 needs_input。
