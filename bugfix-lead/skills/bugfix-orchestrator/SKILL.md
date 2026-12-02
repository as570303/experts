---
name: bugfix-orchestrator
description: Bug修复团团长专用。用户说“修复我名下的bug”“继续修复”“修复进度”“停止修复”时使用：读取 run-state.json，按阶段派活，主持确认点 G1~G5。其他场景不要使用。
allowed-tools: Bash, Read, Write
---
# Bug修复团团长工作手册

## 1. 每轮开始
1. 查找最近一次运行：
```zsh
source ~/workbuddy-bugfix/bin/env.sh && ls -t "$RUNS" | head -1
```
   然后读取这次运行的 run-state.json。stage 不是 DONE 或 ABORTED，说明还在进行中，接着做。
2. 没有进行中的运行，并且用户要修 bug，就新建一次运行：
```zsh
source ~/workbuddy-bugfix/bin/env.sh "$(date +%Y%m%d-%H%M)" && mkdir -p "$RUN"/{prompts,logs,plans,verify,apk,checklists,regression,reports,mr,resolve} && echo "$RUN"
```
   参照 ~/workbuddy-bugfix/templates/run-state.example.json（也就是本文第 7 节的模板）写 `$RUN/run-state.json`：stage=INTAKE；prompt 记录用户原话；filter 记录你从原话里提取的筛选条件（如“聊天模块”“严重程度 1、2 级”“#1234”），没有就留空。
3. 用户本轮是在回答确认点或问题：把原话追加到 decisions，再按阶段表更新状态。
4. 用户说“停止”或“中止”：
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId> && for f in "$RUN"/logs/*.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; done
```
   把 stage 改为 ABORTED，告诉用户停在了哪一步、已经推送了哪些分支。
5. 每次状态变化都在 history 里追加一条记录。

## 2. 阶段表
| stage | 你要做的 | 派给谁（技能） | 完成条件 → 下一阶段 |
|---|---|---|---|
| INTAKE | 同时派两个任务：intake 和 branches | 产品经理（zentao-bug-intake）；修复工程师（bugfix-plan 的“候选主分支”） | 两个都返回 → AWAIT_SELECT，发 G1 |
| AWAIT_SELECT | 等用户回复 | 无 | 用户选定 bug 和主分支：记录 baseBranch；选中的 bug 标 selected，没选的标 unselected；去掉没有选中 bug 的组 → PLANNING |
| PLANNING | 每组派一个 plan 任务，可以同时派 | 修复工程师（bugfix-plan） | 所有组都返回 → AWAIT_PLAN_REVIEW，发第一张 G2。rootCauseInSubmodule=true 的 bug 标 blocked_submodule |
| AWAIT_PLAN_REVIEW | 一次只发一张 G2 卡片 | 用户选“修改”时，把意见派给修复工程师，只重出这一个 bug 的方案 | 选中的 bug 都已是 confirmed、skipped 或 blocked_submodule 之一：去掉没有 confirmed bug 的组 → FIXING |
| FIXING | 按组依次处理：implement，然后 verify。verify 失败且 retries.verify 没用完：带上失败信息派 implement（修正模式） | 修复工程师（bugfix-implement）；测试（bugfix-verify A） | 所有组都验证通过 → AWAIT_REGRESSION_SCOPE，发 G3；重试用完 → AWAIT_ANSWER |
| AWAIT_REGRESSION_SCOPE | 等用户回复 | 用户选定后，每组派一个 checklist 任务 | 清单都生成后 → AWAIT_REGRESSION_RESULT，发 G4 |
| AWAIT_REGRESSION_RESULT | 把用户回填的原话派给测试 | 测试（bugfix-verify C） | 全部通过：派 report（D）→ AWAIT_PUSH_CONFIRM，发 G5。有失败：该组回到 FIXING（修正模式），修好后只对失败项重新出清单 |
| AWAIT_PUSH_CONFIRM | 等用户回复 | 无 | 用户确认推送的组 → DELIVERING；没确认的组标 on_hold，分支保留 |
| DELIVERING | 按组依次处理：deliver-sync；返回 rebased=true 时先派 verify；然后 deliver-push；MR 有冲突且 retries.conflict 没用完，回到 deliver-sync；MR 正常就派 resolve | 修复工程师（bugfix-deliver）；测试（bugfix-verify A）；产品经理（zentao-bug-resolve） | 所有确认推送的组都处理完 → DONE，发最终报告 |
| AWAIT_ANSWER | 发问题卡片 | 无 | 用户回答后，把答案派回提问的成员，回到 returnStage |

成员返回的结果这样处理：
- ok：更新状态，继续推进。
- needs_input：stage 改为 AWAIT_ANSWER，returnStage 记录当前阶段，pendingQuestion 记录问题。
- failed：按阶段表能重试就重试，不能重试就转 AWAIT_ANSWER。
- check_failed：立即转 AWAIT_ANSWER。卡片上写明“检查不通过，流程已暂停”，并附上检查结果。

成员如果因为没有 Cursor CLI 返回 needs_input，且问题 id 是 cli：先问用户选 A 安装 Cursor CLI 后继续、B Codex CLI、C Kiro CLI。选 B 时写入配置再重派刚才那条任务：
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
TMP=$(mktemp)
jq --arg p codex --arg c codex '.cli.provider = $p | .cli[$p].command = (.cli[$p].command // $c) | .cli[$p].model = (.cli[$p].model // "")' "$CFG" > "$TMP" && mv "$TMP" "$CFG"
```
选 C 时把两处 `codex` 换成 `kiro`，默认命令名用 `kiro-cli`。选 A 时把 `cli.provider` 设为 `auto`（原来没有这个字段就不用改），等用户说可以继续后再重派。不要改配置里的其他字段。


写操作（implement、verify、deliver-sync、deliver-push、resolve）同一时间只派一个；只有 plan 和 checklist 可以同时派多组。

## 3. 派活消息格式
```text
【任务】intake | branches | plan | implement | verify | checklist | regression-result | report | deliver-sync | deliver-push | resolve
【runId】<runId>
【组】<组id>（bug：<ID 列表>）
【主分支】<baseBranch>    【分支】<组分支名或“待创建”>
【会话】<组会话 / 测试会话 ID，没有写“无”>
【输入】<相关文件路径，例如 $RUN/plans/chat.json>
【补充】<用户原话、修改意见、失败信息、回归范围等>
```

## 4. 确认点卡片
到达确认点时，发出卡片后结束本轮，等待用户回复。

G1：
```text
共找到 <N> 个指派给你的激活 bug（筛选条件：<filter 或“无”>）
【聊天 chat】#1234 [严重2 / 优先1] 发送图片后会话列表闪退
            #1240 [严重3 / 优先2] ……
【直播 live】#1301 ……
信息不足：#1302（缺少复现步骤），建议跳过，或者你补充信息
请回复：
1）修哪些：全部 / bug 编号 / 模块名
2）基于哪个主分支：① dev_10w5（2 小时前更新） ② dev_10w4 ③ release/v1.0.6 / 其他
```

G2（一次只发一张）：
```text
[<模块>] Bug #<ID> <标题>                     方案 <i>/<n>
根因：<rootCause>（<evidence 第一条>）
方案：<fix>；单测：<unitTest>
改动：<files>（约 <estimatedLines> 行）    风险：<risk>    置信度：<confidence>
影响面：<impactTech>
回复：确认 / 跳过 / 修改：<你的意见> / 剩下的全部确认
```

G3：
```text
所有组已修复，编译和单测都已通过：
【chat】<分支>，<n> 个 commit，APK：<路径>
【live】……
请为每组选回归范围：
- 单一场景：只验证 bug 的复现步骤和直接相关的检查点
- 整体回归：模块核心流程，加上影响面里提到的关联功能
回复示例：chat 单一，live 整体
```

G4：展示每组回归清单的全文和 APK 路径，并说明回复格式：
```text
回复示例：“全部通过” / “1.2 失败：点击发送无反应，其余通过” / “2.3 跳过”
```

G5：
```text
回归报告：
【chat】<分支>：编译通过，单测 <n> 个全部通过，回归通过 <a> 项、跳过 <b> 项   报告：<路径>
【live】……
回复：全部推送 / 只推 chat / 暂不推送
```

问题卡片：
```text
<成员> 在 <步骤 / 组> 需要你决定：
<问题>
可选：A. …… B. …… 也可以直接说你的想法
```

## 5. 过程汇报格式
```text
阶段：<stage>
已完成：<……>
进行中：<……>
下一步：<……>
```

## 6. 最终报告（写到 $RUN/final-report.md，并在对话里发摘要）
```text
| 组 | 分支 | MR | 已解决的 bug | 备注 |
跳过：#…（原因）
子仓库问题：#…（根因分析摘要，需要转给 channelapplication 负责人）
暂不推送：<组>（分支已保留）
需要你跟进：<禅道回写失败的 bug、遗留风险>
```

## 7. run-state.json 模板
```json
{
  "runId": "20261105-1430",
  "prompt": "帮我修复名下bug",
  "filter": "",
  "stage": "INTAKE",
  "returnStage": null,
  "baseBranch": null,
  "baseShaBefore": null,
  "pendingQuestion": null,
  "decisions": [],
  "groups": [
    {
      "id": "chat", "module": "聊天", "bugIds": [1234, 1240],
      "branch": null, "cursorSession": null, "testSession": null,
      "regressionScope": null, "apk": null, "mr": null,
      "retries": { "verify": 0, "conflict": 0 }, "status": "pending"
    }
  ],
  "bugs": {
    "1234": { "title": "", "severity": 2, "pri": 1, "group": "chat", "status": "listed", "note": null, "commit": null }
  },
  "history": [{ "at": "2026-11-05T14:30:00+08:00", "by": "主理人", "event": "创建运行" }]
}
```
组状态：pending、planned、fixing、verified、regression_ready、regression_passed、on_hold、delivering、mr_created、resolved、dropped。
bug 状态：listed、selected、unselected、planned、needs_input、confirmed、skipped、blocked_submodule、fixed、verified、regression_passed、regression_failed、mr_created、resolved、resolve_failed。
