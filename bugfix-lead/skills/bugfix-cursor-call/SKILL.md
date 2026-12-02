---
name: bugfix-cursor-call
description: Bug修复团成员调用编码 CLI 的统一方法。默认 Cursor CLI；本机没有 Cursor CLI 时，可指定 Codex CLI 或 Kiro CLI。包含会话复用、后台执行与轮询、结果提取、返回给团长的格式。仅在 Bug修复团流程中使用。
user-invocable: false
allowed-tools: Bash, Read, Write
---
# 编码 CLI 调用规范

默认使用 Cursor CLI。只有配置里的 `cli.provider` 写成 `codex` 或 `kiro` 时才改用 Codex CLI、Kiro CLI。不要手写 `agent`、`codex`、`kiro-cli` 的参数，三种 CLI 的标志不一样，一律走本技能自带的 `bin/call.sh`。

Codex、Kiro 不会继承 Cursor 里已配置的 MCP。改用它们做禅道或 GitLab 操作前，MCP 要配在该 CLI 自己的配置里。缺 MCP 时返回 needs_input，不要编造查询结果。

## 1. 每条命令开头先加载变量并定位脚本
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
CALL=$(find "$HOME/.workbuddy" -path '*/skills/bugfix-cursor-call/bin/call.sh' -type f -exec stat -f '%m %N' {} \; 2>/dev/null | sort -nr | head -1 | cut -d' ' -f2-)
[ -n "$CALL" ] || { echo "找不到 skills/bugfix-cursor-call/bin/call.sh"; exit 1; }
```
runId 由团长在派活消息里给出。加载后可以用这些变量：CFG（配置文件）、FIX（修复目录）、RUNS、RUN（本次运行目录）。用哪个 CLI 由 call.sh 读配置决定，不要用 AGENT。

## 2. 确认 CLI
```zsh
OUT=$("$CALL" resolve 2>"$RUN/logs/cli-resolve.err")
```
- 输出 `cursor`、`codex` 或 `kiro`：继续。
- 输出 `NEEDS_CLI`：本机没有可用的 Cursor CLI。不要改用别的命令碰运气。按第 11 节的格式返回 needs_input，问题为选哪个编码 CLI，选项：A 安装 Cursor CLI 后继续；B Codex CLI；C Kiro CLI。单独使用本专家、没有团长时，直接用这句话问用户；用户选定 B 或 C 后执行第 3 节，再重试原步骤。

## 3. 把用户的选择写进配置
只改 `cli` 字段。选 Codex 时：
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
TMP=$(mktemp)
jq --arg p codex --arg c codex '.cli.provider = $p | .cli[$p].command = (.cli[$p].command // $c) | .cli[$p].model = (.cli[$p].model // "")' "$CFG" > "$TMP" && mv "$TMP" "$CFG"
```
选 Kiro 时把两处 `codex` 换成 `kiro`，默认命令名用 `kiro-cli`。用户说已经装好 Cursor CLI 时，把 `cli.provider` 设为 `auto`，不要留着 codex 或 kiro。

配置示例（不写则 provider 视为 auto，只找 Cursor）：
```json
"cursor": { "command": "/Users/<你>/.local/bin/agent", "model": "" },
"cli": {
  "provider": "auto",
  "codex": { "command": "codex", "model": "" },
  "kiro": { "command": "kiro-cli", "model": "" }
}
```
`provider` 也可写成 `cursor`、`codex`、`kiro`。命令填可执行文件名或绝对路径。模型留空就用该 CLI 的默认模型，不要把 Cursor 的模型 id 填给 Codex 或 Kiro。

## 4. 各步骤的调用方式
| 步骤 | 模式 | 会话 | 执行方式 |
|---|---|---|---|
| intake | ask | 新会话 | 前台 |
| plan | ask | 组会话 | 前台 |
| checklist | ask | 测试会话 | 前台 |
| implement、deliver-sync、deliver-push | force | 组会话 | 后台加轮询 |
| verify | force | 测试会话 | 后台加轮询 |
| resolve | force | 新会话 | 前台 |

ask 在 Cursor 里是只读模式，在 Codex 里是只读沙箱，在 Kiro 里只放行读取、搜索和 MCP。force 才允许改文件、提交、编译、推送。

## 5. 写任务说明
把任务说明写到 `$RUN/prompts/<步骤>-<组>.md`。模板在各自的技能里，所有尖括号占位符都要替换成真实值。发给 CLI 的正文要求不变：最后输出约定的 json 代码块。

## 6. 会话
派活消息里给了会话 ID 就用它（字段仍是 run-state.json 的 cursorSession、testSession）。没有给、但这一步需要会话时，先新建，并把输出的 ID 原样返回给团长：
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
"$CALL" create-chat
```
输出是 `NEEDS_CLI` 时按第 2 节处理，不要把这行字当成会话 ID。

## 7. 前台调用
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
PROMPT="$RUN/prompts/<步骤>-<组>.md"; LOG="$RUN/logs/<步骤>-<组>-$(date +%H%M%S)"; SESSION="<会话ID或留空>"
"$CALL" run --mode ask --session "$SESSION" --prompt "$PROMPT" --log "$LOG"
echo "$LOG"
```
写操作把 `--mode ask` 换成 `--mode force`。

## 8. 后台调用与轮询
耗时的步骤用这种方式，避免 WorkBuddy 单条命令超时。先按第 2 节 resolve，通过后再后台执行：
```zsh
nohup "$CALL" run --mode force --session "$SESSION" --prompt "$PROMPT" --log "$LOG" > "$LOG.driver" 2> "$LOG.driver.err" < /dev/null &
echo $! > "$LOG.pid"; echo "$LOG"
```
轮询。每条命令最多等 pollRounds × pollSeconds 秒；输出 RUNNING 就再执行一次。累计超过 30 分钟时，告诉团长当前进度：
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
LOG="<后台调用输出的路径>"
ROUNDS=$(jq -r .pollRounds "$CFG"); SECS=$(jq -r .pollSeconds "$CFG")
for i in $(seq "$ROUNDS"); do kill -0 "$(cat "$LOG.pid")" 2>/dev/null || break; sleep "$SECS"; done
kill -0 "$(cat "$LOG.pid")" 2>/dev/null && echo RUNNING || echo DONE
```

## 9. 提取结果
call.sh 已把 Codex、Kiro 的输出收成和 Cursor 一样的 json。
```zsh
LOG="<路径>"
python3 - "$LOG.json" > "$LOG.out.json" <<'PY'
import json, re, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:
    print(json.dumps({"status": "failed", "summary": f"无法解析编码 CLI 输出: {e}"}, ensure_ascii=False)); sys.exit(0)
blocks = re.findall(r"`{3}json\s*(\{.*?\})\s*`{3}", d.get("result", ""), re.S)
try:
    out = json.loads(blocks[-1]) if blocks and not d.get("is_error") else None
except Exception:
    out = None
if out is None:
    out = {"status": "failed", "summary": "FORMAT_ERROR：编码 CLI 出错或缺少结尾的 json 代码块"}
out["session_id"] = d.get("session_id")
print(json.dumps(out, ensure_ascii=False))
PY
cat "$LOG.out.json"
```
结果是 FORMAT_ERROR 时，用同一个会话再跑一次，任务说明只写这一句：
“上一条回复缺少结尾的 json 代码块。不要重复执行任何操作，只按约定输出 json 代码块。”
重发后还是不对，就返回 failed。

## 10. 编码 CLI 输出约定
任务说明要求 CLI 在回复末尾给出：
```json
{"status": "ok", "summary": "一句话", "questions": [], "data": {}}
```
status 只能是 ok、needs_input、failed。data 的字段由各步骤的任务说明规定。

## 11. 返回给团长的格式
```text
【步骤】<步骤> / <组>
【状态】ok | needs_input | failed | check_failed
【产物】<文件路径>
【摘要】<两三句>
【问题】<needs_input 时逐条列出 id、问题、选项>
【会话】<session_id>
【日志】<$LOG>
```
没有 Cursor CLI 时：
```text
【步骤】<步骤> / <组>
【状态】needs_input
【产物】无
【摘要】本机没有可用的 Cursor CLI，需要指定编码 CLI
【问题】id=cli；问题=使用哪个编码 CLI；选项=A 安装 Cursor CLI 后继续 / B Codex CLI / C Kiro CLI
【会话】无
【日志】无
```
