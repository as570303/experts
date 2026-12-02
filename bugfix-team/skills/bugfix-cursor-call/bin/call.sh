#!/usr/bin/env bash
# 统一启动编码 CLI。默认 Cursor；bugfix.config.json 的 cli.provider 可改为 codex 或 kiro。
# run 写出的 *.json 与 Cursor --output-format json 同形，后面的提取脚本不用分叉。

export PATH="/usr/local/bin:${HOME}/.local/bin:${PATH}"

if [ -z "${JAVA_HOME:-}" ] && [ -f "${HOME}/workbuddy-bugfix/bin/env.sh" ]; then
  # 后台 nohup 时补齐 Android/Java 环境；失败不阻断，后面缺配置会单独报错
  # shellcheck disable=SC1091
  source "${HOME}/workbuddy-bugfix/bin/env.sh" >/dev/null || true
fi

CFG="${CFG:-${HOME}/workbuddy-bugfix/bugfix.config.json}"

die() {
  printf '%s\n' "$1" >&2
  exit 1
}

needs_cli() {
  printf '%s\n' "NEEDS_CLI"
  cat >&2 << 'MSG'
未找到可用的 Cursor CLI。默认使用 Cursor CLI。
请安装 Cursor CLI 后重试，或让用户指定其他 CLI，写入 ~/workbuddy-bugfix/bugfix.config.json：
  "cli": { "provider": "codex", "codex": { "command": "codex", "model": "" } }
或
  "cli": { "provider": "kiro", "kiro": { "command": "kiro-cli", "model": "" } }
MSG
  exit 2
}

is_exec() {
  local c="$1"
  [ -n "$c" ] && [ "$c" != "null" ] || return 1
  case "$c" in
    */*) [ -x "$c" ] ;;
    *) command -v "$c" >/dev/null 2>&1 ;;
  esac
}

abs_path() {
  case "$1" in
    /*) printf '%s\n' "$1" ;;
    *) printf '%s\n' "$PWD/$1" ;;
  esac
}

[ -f "$CFG" ] || die "找不到配置文件：$CFG"
command -v jq >/dev/null 2>&1 || die "找不到 jq"
command -v python3 >/dev/null 2>&1 || die "找不到 python3"

provider=$(jq -r '.cli.provider // "auto"' "$CFG" | tr '[:upper:]' '[:lower:]')
case "$provider" in
  ""|auto) provider=auto ;;
  cursor|cursor-cli) provider=cursor ;;
  codex|codex-cli) provider=codex ;;
  kiro|kiro-cli) provider=kiro ;;
  *) die "cli.provider 只能是 auto、cursor、codex、kiro，当前是：$provider" ;;
esac

cursor_cmd=$(jq -r '.cursor.command // "agent"' "$CFG")
codex_cmd=$(jq -r '.cli.codex.command // "codex"' "$CFG")
kiro_cmd=$(jq -r '.cli.kiro.command // "kiro-cli"' "$CFG")
[ -z "$cursor_cmd" ] || [ "$cursor_cmd" = "null" ] && cursor_cmd=agent
[ -z "$codex_cmd" ] || [ "$codex_cmd" = "null" ] && codex_cmd=codex
[ -z "$kiro_cmd" ] || [ "$kiro_cmd" = "null" ] && kiro_cmd=kiro-cli

FIX=$(jq -r '.fixDir // ""' "$CFG")
[ -n "$FIX" ] && [ "$FIX" != "null" ] || die "配置缺少 fixDir"

# auto / cursor：有 Cursor 就用 Cursor，没有就要求用户指定，不悄悄换 CLI
if [ "$provider" = "codex" ]; then
  KIND=codex
  BIN=$codex_cmd
  MODEL=$(jq -r '.cli.codex.model // ""' "$CFG")
elif [ "$provider" = "kiro" ]; then
  if ! is_exec "$kiro_cmd" && [ "$kiro_cmd" = "kiro-cli" ] && is_exec kiro; then
    kiro_cmd=kiro
  fi
  KIND=kiro
  BIN=$kiro_cmd
  MODEL=$(jq -r '.cli.kiro.model // ""' "$CFG")
else
  if is_exec "$cursor_cmd"; then
    KIND=cursor
    BIN=$cursor_cmd
    MODEL=$(jq -r '.cursor.model // ""' "$CFG")
  else
    needs_cli
  fi
fi
[ "$MODEL" = "null" ] && MODEL=""
is_exec "$BIN" || die "已指定 ${KIND}，但找不到可执行文件：$BIN"

normalize_stream() {
  local raw="$1" dest="$2" code="$3"
  python3 - "$raw" "$dest" "$code" << 'PY'
import json, sys
raw, dest, code = sys.argv[1], sys.argv[2], int(sys.argv[3])
session, chunks, final = "", [], None
failed, err, saw_done = False, "", False

def as_dict(o):
    return o if isinstance(o, dict) else {}

def overlay(o):
    d = dict(as_dict(o.get("data")) if isinstance(o, dict) else {})
    d.update({k: v for k, v in as_dict(o).items() if k != "data"})
    return d

def grab_session(d):
    for k in ("session_id", "sessionId", "thread_id", "threadId"):
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""

try:
    lines = open(raw, encoding="utf-8", errors="replace").read().splitlines()
except FileNotFoundError:
    lines = []

for line in lines:
    line = line.strip()
    if not line:
        continue
    try:
        o = json.loads(line)
    except Exception:
        continue
    if not isinstance(o, dict):
        continue
    d = overlay(o)
    sid = grab_session(d)
    if sid:
        session = sid
    typ = d.get("type") or ""
    if typ == "item.completed":
        item = d.get("item") if isinstance(d.get("item"), dict) else {}
        if item.get("type") == "agent_message" and isinstance(item.get("text"), str):
            final = item["text"]
    elif typ == "turn.completed":
        saw_done = True
    elif typ == "turn.failed":
        failed = True
        e = d.get("error")
        if isinstance(e, dict) and isinstance(e.get("message"), str):
            err = e["message"]
    elif typ == "runFinished":
        saw_done = True
        if isinstance(d.get("finalText"), str) and d["finalText"].strip():
            final = d["finalText"]
    elif typ == "runError":
        failed = True
        if isinstance(d.get("message"), str):
            err = d["message"]
    # Kiro 把正文拆成 chunk；有 finalText / agent_message 时以那份为准
    upd = d.get("update") if isinstance(d.get("update"), dict) else d
    if isinstance(upd, dict) and upd.get("sessionUpdate") == "agent_message_chunk":
        content = upd.get("content")
        if isinstance(content, dict) and isinstance(content.get("text"), str):
            chunks.append(content["text"])

if code != 0 and not saw_done:
    failed = True
text = final if isinstance(final, str) and final.strip() else "".join(chunks)
if failed:
    summary = err or ("编码 CLI 退出码 %s" % code)
    text = "```json\n" + json.dumps({"status": "failed", "summary": summary}, ensure_ascii=False) + "\n```"
out = {"result": text, "session_id": session, "is_error": False}
with open(dest, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
PY
}

create_chat() {
  if [ "$KIND" = "cursor" ]; then
    "$BIN" create-chat
    return
  fi
  # Codex / Kiro 没有空会话命令，用一条只读空转拿到 session id
  local dir prompt log
  dir=$(mktemp -d)
  prompt="$dir/prompt.md"
  log="$dir/empty"
  printf '%s\n' "只回复一个字：好。不要修改任何文件，不要执行命令。" > "$prompt"
  run_cli --mode ask --prompt "$prompt" --log "$log" >/dev/null
  python3 - "$log.json" << 'PY'
import json, sys
sid = json.load(open(sys.argv[1], encoding="utf-8")).get("session_id") or ""
if not sid:
    sys.stderr.write("创建会话失败，没有拿到 session id\n")
    sys.exit(1)
print(sid)
PY
  local st=$?
  rm -rf "$dir"
  return "$st"
}

run_cli() {
  local mode="" session="" prompt="" log=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --mode) mode="$2"; shift 2 ;;
      --session) session="$2"; shift 2 ;;
      --prompt) prompt="$2"; shift 2 ;;
      --log) log="$2"; shift 2 ;;
      *) die "未知参数：$1" ;;
    esac
  done
  case "$session" in
    ""|无|none|null|NULL) session="" ;;
  esac
  [ "$mode" = "ask" ] || [ "$mode" = "force" ] || die "--mode 只能是 ask 或 force"
  [ -n "$prompt" ] && [ -f "$prompt" ] || die "找不到任务说明：$prompt"
  [ -n "$log" ] || die "缺少 --log"
  prompt=$(abs_path "$prompt")
  log=$(abs_path "$log")
  mkdir -p "$(dirname "$log")"
  printf '%s\n' "$KIND $BIN" > "$log.cli"

  if [ "$KIND" = "cursor" ]; then
    local args=(-p --output-format json --trust --approve-mcps --workspace "$FIX")
    if [ "$mode" = "ask" ]; then
      args+=(--mode ask)
    else
      # 对齐原来的无人值守写操作
      args+=(--force)
    fi
    [ -n "$session" ] && args+=(--resume "$session")
    [ -n "$MODEL" ] && args+=(--model "$MODEL")
    "$BIN" "${args[@]}" "$(cat "$prompt")" > "$log.json" 2> "$log.err"
    return 0
  fi

  if [ "$KIND" = "codex" ]; then
    local sandbox=read-only
    # force 要能改仓库、跑 gradle、访问网络，不能用默认的只读沙箱
    [ "$mode" = "force" ] && sandbox=danger-full-access
    local args=(exec --json --color never --skip-git-repo-check --trust -C "$FIX" --sandbox "$sandbox")
    [ -n "$MODEL" ] && args+=(-m "$MODEL")
    if [ -n "$session" ]; then
      args+=(resume "$session" -)
    else
      args+=(-)
    fi
    "$BIN" "${args[@]}" < "$prompt" > "$log.raw.jsonl" 2> "$log.err"
    normalize_stream "$log.raw.jsonl" "$log.json" "$?"
    return 0
  fi

  # Kiro 的会话按当前目录保存，必须在修复目录里启动，并用 --resume-id 区分组会话和测试会话
  local args=(chat --v3 --no-interactive --output-format stream-json)
  if [ "$mode" = "ask" ]; then
    args+=(--trust-tools=read,grep,glob,@*)
  else
    args+=(--trust-all-tools)
  fi
  [ -n "$MODEL" ] && args+=(--model "$MODEL")
  [ -n "$session" ] && args+=(--resume-id "$session")
  (
    cd "$FIX" || exit 97
    "$BIN" "${args[@]}" < "$prompt" > "$log.raw.jsonl" 2> "$log.err"
  )
  normalize_stream "$log.raw.jsonl" "$log.json" "$?"
  return 0
}

cmd="${1:-}"
shift || true
case "$cmd" in
  resolve) printf '%s\n' "$KIND" ;;
  create-chat) create_chat ;;
  run) run_cli "$@" ;;
  *) die "用法: call.sh resolve | create-chat | run --mode ask|force --prompt 文件 --log 前缀 [--session ID]" ;;
esac
