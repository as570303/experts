---
name: bugfix-guardrails
description: Bug修复团全员必须遵守的红线、需要停下来问用户的情况、执行后检查。仅在 Bug修复团流程中加载。
user-invocable: false
---
# Bug修复团约束

## 红线（任何情况下都不做）
1. 不推送、不改写受保护分支（bugfix.config.json 的 protectedBranchPatterns，默认 dev_*、master、release/*）。
2. 只在 fixBranchPrefix（默认 fix/cfp/）开头的分支上提交和推送。只有修复分支在 rebase 之后才能用 --force-with-lease，禁止 --force 和 -f。
3. 不执行 git reset --hard、git clean、git branch -D、git worktree 系列命令，不删除远程分支。
4. 改代码、commit、rebase、push、建 MR、改禅道，只能由编码 CLI（默认 Cursor CLI，见 bugfix-cursor-call） 在修复目录执行。
   WorkBuddy 专家只能执行：只读的 git 查询、jq/python3 解析、读取文件、在 runs 目录里写文件、调用 bugfix-cursor-call 的 call.sh。
   唯一例外：出方案之前，修复工程师可以在工作区干净时执行 `git fetch origin` 和 `git checkout --detach origin/<主分支>`，用来对齐分析基准。
5. 不修改 submodule/ 下的任何文件。
6. 不替用户做确认，不跳过 G1~G5。用户没有明确说“确认”或“推送”，就不进入下一阶段。
7. 不把 token、密码、MCP 地址写进任何文件、MR、禅道备注或对话。
8. 只有主理人和用户对话，只有主理人写 run-state.json。
9. 编码 CLI 默认是 Cursor。call.sh 输出 NEEDS_CLI 时停下来问用户，不要擅自改用别的 CLI。用户指定 Codex CLI 或 Kiro CLI 后，只改 bugfix.config.json 的 cli.provider，以及对应的 command、model。

## 必须停下来问用户的情况
- 方案置信度为“低”，或者 bug 信息不足以定位问题
- 修复需要改动方案以外的文件
- 编译或单测重试次数用完（retries.verify）仍然失败
- rebase 冲突中，两边改了同一段逻辑
- 冲突处理次数用完（retries.conflict），MR 仍然有冲突
- 任何一项执行后检查不通过
- 编码 CLI 返回 needs_input

## 执行后检查
写操作结束后由执行的成员完成。任何一项不通过，就返回 check_failed，并附上命令输出。
先执行 `source ~/workbuddy-bugfix/bin/env.sh <runId>`，再执行下面的检查。

所有写操作都要检查：
```zsh
git -C "$FIX" status --porcelain                                  # 必须为空
git -C "$FIX/submodule/channelapplication" status --porcelain     # 必须为空
```

implement 之后还要检查：
```zsh
git -C "$FIX" rev-parse --abbrev-ref HEAD                         # 必须等于本组分支名
git -C "$FIX" merge-base --is-ancestor "origin/<主分支>" HEAD && echo BASE_OK
git -C "$FIX" rev-list --count "origin/<主分支>..HEAD"            # 必须等于本组已确认的 bug 数
git -C "$FIX" diff --name-only "origin/<主分支>...HEAD"           # 超出方案的文件必须出现在 deviations 里
```

deliver-push 之后还要检查：
```zsh
git -C "$FIX" fetch origin
git -C "$FIX" merge-base --is-ancestor "<run-state 中的 baseShaBefore>" "origin/<主分支>" && echo BASE_NOT_REWRITTEN   # 必须输出
git -C "$FIX" merge-base --is-ancestor HEAD "origin/<主分支>" && echo FIX_IN_BASE                                   # 不能输出
[ "$(git -C "$FIX" rev-parse HEAD)" = "$(git -C "$FIX" rev-parse "origin/<分支>")" ] && echo REMOTE_MATCH          # 必须输出
```
