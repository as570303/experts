#!/usr/bin/env python3
"""Independently verify what Cursor reported for a run. Never trusts result.json on its own.

Usage: python3 verify_run.py --run-dir R [--skip-build] [--gradle-task :app:assembleDebug] [--build-timeout 1800]

Checks:
  result      result.json exists and parses
  changes     files actually changed (git) vs files declared in result.json; pre-existing user changes are separated
  remote_urls no Figma/Lanhu URLs left in changed source/resource files
  build       ./gradlew <task> exit code (log in RUN_DIR/build.log)
  assets      declared drawables: real format, density folder, dp x density = px, legal names, referenced somewhere
Writes RUN_DIR/verify.json. Exit 0 = PASS/WARN, 1 = FAIL.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import SKILL_HOME, emit, now, read_json, run, run_dir_arg, safe_module, tool_env, which, write_json  # noqa: E402

TEXT_EXT = {".kt", ".java", ".xml", ".gradle", ".kts", ".json", ".properties", ".toml"}
REMOTE = re.compile(r"https?://[^\s\"'<>)]*(?:lanhuapp\.com|lanhu|alipic|figma\.com|figma-alpha|s3-figma)[^\s\"'<>)]*", re.I)
SKIP_DIRS = {"build", ".gradle", ".git", ".idea", "node_modules", ".cxx", ".externalNativeBuild"}
DENSITIES = ("ldpi", "mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi", "nodpi", "anydpi")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_changes(project, git, result):
    if not git.get("isRepo"):
        return {"status": "WARN", "detail": "not a git repo; changes cannot be verified"}, []
    _, root, _ = run(["git", "-C", str(project), "rev-parse", "--show-toplevel"], timeout=30)
    root = Path(root.strip())
    _, diff, _ = run(["git", "-C", str(root), "diff", "--name-only", git["head"]], timeout=60)
    _, untracked, _ = run(["git", "-C", str(root), "ls-files", "--others", "--exclude-standard"], timeout=60)
    _, head_now, _ = run(["git", "-C", str(root), "rev-parse", "HEAD"], timeout=30)
    pre = git.get("preExisting", {})
    changed, pre_touched = [], []
    for f in sorted(set(diff.splitlines()) | set(untracked.splitlines())):
        f = f.strip()
        if not f:
            continue
        absf = (root / f).resolve()
        if f in pre:
            cur = sha256(absf) if absf.is_file() else None
            if cur == pre[f]:
                continue
            pre_touched.append(f)
        try:
            changed.append(str(absf.relative_to(project)))
        except ValueError:
            changed.append(str(absf))
    declared = set()
    for item in (result or {}).get("filesChanged", []) + (result or {}).get("assets", []):
        if isinstance(item, dict) and item.get("path"):
            declared.add(os.path.normpath(item["path"]))
    changed_set = {os.path.normpath(c) for c in changed}
    undeclared = sorted(changed_set - declared)
    missing = sorted(d for d in declared - changed_set)
    out = {"status": "PASS", "changed": sorted(changed_set), "undeclared": undeclared, "declaredButUnchanged": missing,
           "preExistingTouched": pre_touched, "headMoved": head_now.strip() != git["head"]}
    if undeclared or missing or pre_touched or out["headMoved"]:
        out["status"] = "WARN"
    return out, sorted(changed_set)


def check_remote_urls(project, changed):
    hits = []
    for rel in changed:
        p = project / rel
        if p.suffix.lower() not in TEXT_EXT or not p.is_file():
            continue
        try:
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                for m in REMOTE.finditer(line):
                    hits.append("%s:%d %s" % (rel, i, m.group(0)[:120]))
        except OSError:
            pass
    return {"status": "FAIL" if hits else "PASS", "hits": hits[:30]}


def check_build(project, run_dir, module, task, skip, timeout):
    if skip:
        return {"status": "WARN", "detail": "skipped by --skip-build"}
    gradlew = project / "gradlew"
    if not gradlew.is_file():
        return {"status": "WARN", "detail": "gradlew not found; build not verified"}
    if not task:
        task = ":%s:assembleDebug" % module if safe_module(module) and (project / module.replace(":", "/")).is_dir() else "assembleDebug"
    if not re.fullmatch(r"[A-Za-z0-9_:\-]+", task):
        return {"status": "FAIL", "detail": "refusing unsafe gradle task: %s" % task}
    log = run_dir / "build.log"
    cmd = ["bash", str(gradlew), task, "--console=plain"]
    try:
        with open(log, "w") as f:
            code = subprocess.run(cmd, cwd=str(project), stdout=f, stderr=subprocess.STDOUT, timeout=timeout, env=tool_env()).returncode
    except subprocess.TimeoutExpired:
        return {"status": "FAIL", "command": "./gradlew %s" % task, "detail": "timeout after %ss" % timeout, "log": str(log)}
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    errors = [l for l in lines if re.search(r"^e: |error:|^\* What went wrong|FAILURE:|BUILD FAILED", l)]
    return {"status": "PASS" if code == 0 else "FAIL", "command": "./gradlew %s" % task, "exitCode": code,
            "log": str(log), "errors": errors[:40]}


def find_references(project, names):
    refs = {n: [] for n in names}
    if not names:
        return refs
    pats = {n: re.compile(r"(@drawable/%s\b|R\.drawable\.%s\b|painterResource\(\s*(?:id\s*=\s*)?R\.drawable\.%s\b)" % (n, n, n)) for n in names}
    for dirpath, dirnames, filenames in os.walk(project):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if not fn.endswith((".xml", ".kt", ".java")):
                continue
            p = Path(dirpath) / fn
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for n, pat in pats.items():
                if n in text and pat.search(text):
                    refs[n].append(str(p.relative_to(project)))
    return refs


def check_assets(project, run_dir, result):
    assets = [a for a in (result or {}).get("assets", []) if isinstance(a, dict) and a.get("path")]
    if not assets:
        return {"status": "PASS", "detail": "no assets declared", "count": 0}
    env = tool_env()
    node = which("node", env)
    if not node:
        return {"status": "WARN", "detail": "node not found; asset audit skipped"}
    rels = [a["path"] for a in assets]
    code, out, err = run([node, str(SKILL_HOME / "scripts" / "image_info.cjs"), str(project)] + rels, timeout=300, env=env)
    info = None
    try:
        info = json.loads(out)
    except ValueError:
        pass
    if not isinstance(info, dict) or info.get("status") == "BLOCKED":
        return {"status": "WARN", "detail": "image_info unavailable: " + (err or out).strip()[:300],
                "fix": 'cd "%s" && npm ci' % SKILL_HOME}
    names = sorted({re.sub(r"(\.9)?\.[^.]+$", "", Path(r).name) for r in rels})
    refs = find_references(project, names)
    manifest, notes = [], []
    for a in assets:
        rel, fi = a["path"], info.get(a["path"], {})
        if "error" in fi:
            notes.append("%s: %s" % (rel, fi["error"]))
            continue
        folder = Path(rel).parent.name
        density = next((q for q in folder.split("-")[1:] if q in DENSITIES), "none")
        name = re.sub(r"(\.9)?\.[^.]+$", "", Path(rel).name)
        kind = a.get("sourceKind") if a.get("sourceKind") in ("originalImage", "renderedNode", "projectResource") else "renderedNode"
        if kind != a.get("sourceKind"):
            notes.append("%s: sourceKind missing/invalid, assumed renderedNode" % rel)
        nodes = [str(x) for x in a.get("sourceNodeIds") or [] if str(x).strip()] or ["undeclared"]
        if nodes == ["undeclared"]:
            notes.append("%s: sourceNodeIds not declared" % rel)
        entry = {"assetId": rel, "sourceNodeIds": nodes, "sourceKind": kind, "path": rel, "sha256": fi.get("sha256"),
                 "format": fi.get("format"), "density": density, "bakedEffects": a.get("bakedEffects") or [],
                 "runtimeEffects": a.get("runtimeEffects") or [], "callsites": refs.get(name, [])}
        if fi.get("format") != "xml":
            entry.update({"widthPx": fi.get("widthPx"), "heightPx": fi.get("heightPx"), "hasAlpha": fi.get("hasAlpha"),
                          "logicalWidthDp": a.get("logicalWidthDp"), "logicalHeightDp": a.get("logicalHeightDp")})
        manifest.append(entry)
    if not manifest:
        return {"status": "FAIL", "detail": "no declared asset could be read", "notes": notes}
    mpath = run_dir / "assets-manifest.json"
    write_json(mpath, {"schemaVersion": "1.0", "snapshotId": run_dir.name, "assets": manifest})
    code, out, err = run([node, str(SKILL_HOME / "scripts" / "audit_assets.cjs"), str(mpath), str(project)], timeout=300, env=env)
    try:
        audit = json.loads(out)
    except ValueError:
        return {"status": "WARN", "detail": "audit output unreadable: " + (err or out)[:300]}
    failed = [r for r in audit.get("results", []) if r.get("status") == "FAIL"]
    return {"status": "FAIL" if failed or audit.get("status") == "FAIL" else ("WARN" if notes else "PASS"),
            "count": len(manifest), "failed": failed, "notes": notes, "manifest": str(mpath),
            "notChecked": [r["assetId"] for r in audit.get("results", []) if r.get("status") == "NOT_CHECKED"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--gradle-task")
    ap.add_argument("--build-timeout", type=int, default=1800)
    a = ap.parse_args()
    run_dir = run_dir_arg(a.run_dir)
    meta = read_json(run_dir / "meta.json")
    project = Path(meta["project"])
    result = read_json(run_dir / "result.json")
    checks = {}
    checks["result"] = ({"status": "PASS", "reportedStatus": result.get("status"), "gaps": result.get("gaps", []),
                         "decisions": result.get("decisions", [])} if isinstance(result, dict)
                        else {"status": "FAIL", "detail": "result.json missing or invalid"})
    result = result if isinstance(result, dict) else {}
    checks["changes"], changed = check_changes(project, meta.get("git", {}), result)
    checks["remote_urls"] = check_remote_urls(project, changed or [])
    module = str(result.get("module") or "app")
    checks["build"] = check_build(project, run_dir, module, a.gradle_task, a.skip_build, a.build_timeout)
    checks["assets"] = check_assets(project, run_dir, result)
    checks["design_baseline"] = {"status": "PASS" if (run_dir / "design.png").is_file() else "WARN",
                                 "path": str(run_dir / "design.png")}
    statuses = [c["status"] for c in checks.values()]
    overall = "FAIL" if "FAIL" in statuses else ("WARN" if "WARN" in statuses else "PASS")
    report = {"runDir": str(run_dir), "verifiedAt": now(), "overall": overall, "checks": checks}
    write_json(run_dir / "verify.json", report)
    emit(report, 1 if overall == "FAIL" else 0)


if __name__ == "__main__":
    main()
