#!/usr/bin/env python3
"""Run Cursor CLI (cursor-agent) headless for one restore task and track it.

  new-run --project P [--label L]        create RUN_DIR, snapshot git state, pre-fill task.md
  start   --run-dir R [--model M]        launch Cursor in the background (round 1)
  resume  --run-dir R --message-file F   continue the same Cursor chat with a follow-up (fix round)
  status  --run-dir R                    state of the latest round + recent activity
  wait    --run-dir R [--seconds N]      poll until the round ends or N seconds pass (default 300, max 590)
  stop    --run-dir R                    terminate the running round

All output is JSON. Runs live in ~/.design-restore/runs/<run-id>/ (override with DESIGN_RESTORE_RUNS).
"""
import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import RUNS_ROOT, SKILL_HOME, die, emit, now, read_json, run, run_dir_arg, tool_env, which, write_json  # noqa: E402

PLACEHOLDER = "【待填】"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_snapshot(project):
    code, head, _ = run(["git", "-C", str(project), "rev-parse", "HEAD"], timeout=30)
    if code != 0:
        return {"isRepo": False}
    _, out, _ = run(["git", "-C", str(project), "status", "--porcelain=v1", "-uall"], timeout=60)
    pre = {}
    for line in out.splitlines():
        if len(line) < 4:
            continue
        rel = line[3:].split(" -> ")[-1].strip('"')
        p = project / rel
        pre[rel] = sha256(p) if p.is_file() else None
    return {"isRepo": True, "head": head.strip(), "preExisting": pre}


def cmd_new_run(a):
    project = Path(a.project).expanduser().resolve()
    if not project.is_dir():
        die("project not found: %s" % project)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", (project.name + ("-" + a.label if a.label else ""))).strip("-")[:60]
    run_dir = RUNS_ROOT / ("%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), slug))
    run_dir.mkdir(parents=True, exist_ok=False)
    write_json(run_dir / "meta.json", {"runId": run_dir.name, "project": str(project), "skillHome": str(SKILL_HOME),
                                       "createdAt": now(), "git": git_snapshot(project)})
    tpl = (SKILL_HOME / "assets" / "cursor-task.template.md").read_text(encoding="utf-8")
    task = tpl.replace("{{PROJECT}}", str(project)).replace("{{RUN_DIR}}", str(run_dir)).replace("{{SKILL_HOME}}", str(SKILL_HOME))
    (run_dir / "task.md").write_text(task, encoding="utf-8")
    write_json(run_dir / "state.json", {"rounds": []})
    emit({"runDir": str(run_dir), "taskFile": str(run_dir / "task.md"), "skillHome": str(SKILL_HOME),
          "next": "填写 task.md 中所有【待填】项，然后执行 start"})


def alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    code, out, _ = run(["ps", "-o", "stat=", "-p", str(pid)], timeout=10)
    return code == 0 and out.strip() != "" and not out.strip().startswith("Z")


def latest_round(run_dir):
    st = read_json(run_dir / "state.json", {"rounds": []})
    return st, (st["rounds"][-1] if st.get("rounds") else None)


def launch(run_dir, prompt, kind, model=None, resume_session=None):
    meta = read_json(run_dir / "meta.json")
    st, last = latest_round(run_dir)
    if last and alive(last["pid"]) and parse_log(run_dir / last["log"])["result"] is None:
        die("a Cursor round is still running (pid %s); wait or stop it first" % last["pid"])
    env = tool_env()
    cursor = which("cursor-agent", env) or which("agent", env)
    if not cursor:
        die("cursor-agent not found; install Cursor CLI first")
    n = len(st["rounds"]) + 1
    log, errlog = "cursor.r%d.jsonl" % n, "cursor.r%d.stderr.log" % n
    cmd = [cursor, "-p", "--force", "--trust", "--approve-mcps", "--output-format", "stream-json",
           "--workspace", meta["project"], "--add-dir", meta["skillHome"], "--add-dir", str(run_dir)]
    if model:
        cmd += ["--model", model]
    if resume_session:
        cmd += ["--resume", resume_session]
    cmd.append(prompt)
    (run_dir / ("prompt.r%d.txt" % n)).write_text(prompt, encoding="utf-8")
    with open(run_dir / log, "w") as out, open(run_dir / errlog, "w") as err:
        p = subprocess.Popen(cmd, cwd=meta["project"], stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                             env=env, start_new_session=True)
    st["rounds"].append({"round": n, "kind": kind, "pid": p.pid, "log": log, "stderr": errlog,
                         "startedAt": now(), "startedEpoch": time.time(), "model": model, "resumed": resume_session})
    write_json(run_dir / "state.json", st)
    time.sleep(3)
    return status(run_dir)


def cmd_start(a):
    run_dir = run_dir_arg(a.run_dir)
    task = (run_dir / "task.md").read_text(encoding="utf-8")
    if PLACEHOLDER in task:
        die("task.md still contains %s placeholders" % PLACEHOLDER, lines=[l for l in task.splitlines() if PLACEHOLDER in l])
    st, last = latest_round(run_dir)
    if last:
        die("round 1 already started; use resume for follow-ups or create a new run")
    prompt = ("你在无人值守模式下执行一个 Android 设计稿还原任务，没有人会回答你的提问。\n"
              "1. 先完整阅读 {skill}/SKILL.md，并按其中指引读取需要的 references。\n"
              "2. 任务参数在 {run}/task.md，以它为准。\n"
              "3. 结束前把结果写到 {run}/result.json（格式见 {skill}/assets/result.template.json），设计基准图保存为 {run}/design.png。"
              ).format(skill=SKILL_HOME, run=run_dir)
    emit(launch(run_dir, prompt, "start", a.model))


def cmd_resume(a):
    run_dir = run_dir_arg(a.run_dir)
    msg = Path(a.message_file).read_text(encoding="utf-8").strip()
    if not msg:
        die("message file is empty")
    st, last = latest_round(run_dir)
    if not last:
        die("no previous round; use start")
    session = None
    for r in reversed(st["rounds"]):
        session = parse_log(run_dir / r["log"])["sessionId"]
        if session:
            break
    if not session:
        die("previous rounds have no Cursor session id; start a new run instead")
    prompt = msg + "\n\n完成后更新 %s/result.json（filesChanged、assets、build、gaps 要反映最新状态）。" % run_dir
    emit(launch(run_dir, prompt, "resume", a.model, session))


def describe_tool(tc):
    for k, v in (tc or {}).items():
        if not k.endswith("ToolCall") or not isinstance(v, dict):
            continue
        args = v.get("args") or {}
        hint = args.get("path") or args.get("command") or args.get("toolName") or args.get("name") or args.get("pattern") or ""
        if isinstance(hint, (dict, list)):
            hint = json.dumps(hint, ensure_ascii=False)
        name = k[:-8]
        if name == "mcp":
            name = "mcp:" + str(args.get("toolName") or args.get("name") or "")
        return "%s %s" % (name, str(hint)[:120])
    return "tool"


def parse_log(path):
    info = {"sessionId": None, "result": None, "toolCalls": 0, "recent": [], "lastEventAt": None}
    if not path.is_file():
        return info
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                continue
            t = o.get("type")
            info["sessionId"] = info["sessionId"] or o.get("session_id")
            if o.get("timestamp_ms"):
                info["lastEventAt"] = int(o["timestamp_ms"]) / 1000
            if t == "tool_call" and o.get("subtype") == "started":
                info["toolCalls"] += 1
                info["recent"].append("▶ " + describe_tool(o.get("tool_call")))
            elif t == "assistant":
                txt = "".join(c.get("text", "") for c in (o.get("message") or {}).get("content", []) if isinstance(c, dict))
                if txt.strip():
                    info["recent"].append("💬 " + txt.strip().replace("\n", " ")[:160])
            elif t == "result":
                info["result"] = {"subtype": o.get("subtype"), "isError": bool(o.get("is_error")),
                                  "durationMs": o.get("duration_ms"), "text": o.get("result") or ""}
            info["recent"] = info["recent"][-10:]
    return info


def status(run_dir):
    st, last = latest_round(run_dir)
    if not last:
        return {"runDir": str(run_dir), "state": "not_started"}
    info = parse_log(run_dir / last["log"])
    running = alive(last["pid"])
    if info["result"] is not None:
        state = "failed" if info["result"]["isError"] else "done"
        final = run_dir / ("final.r%d.md" % last["round"])
        if not final.exists():
            final.write_text(info["result"]["text"], encoding="utf-8")
    elif running:
        state = "running"
    else:
        state = "failed"
    stderr_tail = ""
    errp = run_dir / last["stderr"]
    if state == "failed" and errp.is_file():
        stderr_tail = errp.read_text(encoding="utf-8", errors="replace")[-1500:]
    res = read_json(run_dir / "result.json")
    return {"runDir": str(run_dir), "round": last["round"], "kind": last["kind"], "state": state, "pid": last["pid"],
            "elapsedSec": int(time.time() - last.get("startedEpoch", time.time())), "sessionId": info["sessionId"],
            "toolCalls": info["toolCalls"], "recent": info["recent"],
            "resultJson": ("ok status=%s" % res.get("status")) if isinstance(res, dict) else ("invalid" if (run_dir / "result.json").exists() else "missing"),
            "designPng": (run_dir / "design.png").is_file(),
            "finalMessage": (info["result"] or {}).get("text", "")[-2000:] if info["result"] else None,
            "stderrTail": stderr_tail or None}


def cmd_status(a):
    emit(status(run_dir_arg(a.run_dir)))


def cmd_wait(a):
    run_dir = run_dir_arg(a.run_dir)
    deadline = time.time() + max(10, min(a.seconds, 590))
    s = status(run_dir)
    while s.get("state") == "running" and time.time() < deadline:
        time.sleep(10)
        s = status(run_dir)
    emit(s)


def cmd_stop(a):
    run_dir = run_dir_arg(a.run_dir)
    _, last = latest_round(run_dir)
    if not last or not alive(last["pid"]):
        emit({"runDir": str(run_dir), "stopped": False, "reason": "no running round"})
    try:
        os.killpg(last["pid"], signal.SIGTERM)
        time.sleep(5)
        if alive(last["pid"]):
            os.killpg(last["pid"], signal.SIGKILL)
    except OSError as e:
        die("stop failed: %s" % e)
    emit({"runDir": str(run_dir), "stopped": True, "round": last["round"]})


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new-run"); p.add_argument("--project", required=True); p.add_argument("--label"); p.set_defaults(f=cmd_new_run)
    p = sub.add_parser("start"); p.add_argument("--run-dir", required=True); p.add_argument("--model"); p.set_defaults(f=cmd_start)
    p = sub.add_parser("resume"); p.add_argument("--run-dir", required=True); p.add_argument("--message-file", required=True); p.add_argument("--model"); p.set_defaults(f=cmd_resume)
    p = sub.add_parser("status"); p.add_argument("--run-dir", required=True); p.set_defaults(f=cmd_status)
    p = sub.add_parser("wait"); p.add_argument("--run-dir", required=True); p.add_argument("--seconds", type=int, default=300); p.set_defaults(f=cmd_wait)
    p = sub.add_parser("stop"); p.add_argument("--run-dir", required=True); p.set_defaults(f=cmd_stop)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
