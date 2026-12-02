#!/usr/bin/env python3
"""Check that everything a restore run needs is in place before dispatching Cursor CLI.

Usage: python3 preflight.py --project /abs/android/project --source figma|lanhu [--no-probe]
Exit 0 when no blocker; 1 when a blocker exists. Output is JSON; each failed check carries a `fix`.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import SKILL_HOME, emit, run, tool_env, which  # noqa: E402

FIGMA_FIX = ("Cursor CLI 中名为 figma 的 MCP 当前不可用。该 MCP 由 Cursor 管理，请在 Cursor 中处理，"
             "直到 cursor-agent mcp list 显示 figma: ready 后重新预检")
LANHU_FIX = ("Cursor CLI 中名为 lanhu 的 MCP 当前不可用。该 MCP 由 Cursor 管理，请在 Cursor 中处理，"
             "直到 cursor-agent mcp list 显示 lanhu: ready 后重新预检")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--source", required=True, choices=["figma", "lanhu"])
    ap.add_argument("--no-probe", action="store_true", help="skip the model-backed MCP probe")
    a = ap.parse_args()
    env = tool_env()
    checks = []

    def add(cid, ok, level, detail, fix=None):
        checks.append({"id": cid, "ok": ok, "level": level, "detail": detail, **({"fix": fix} if fix and not ok else {})})

    proj = Path(a.project).expanduser().resolve()
    gradle_root = any((proj / f).is_file() for f in ("settings.gradle", "settings.gradle.kts", "build.gradle", "build.gradle.kts"))
    add("project", proj.is_dir() and gradle_root, "blocker", str(proj),
        "PROJECT 必须是 Android 工程根目录（包含 settings.gradle 或 settings.gradle.kts）")
    gradlew = proj / "gradlew"
    add("gradlew", gradlew.is_file(), "warn", str(gradlew), "工程没有 gradlew，构建验证会跳过")

    code, out, _ = run(["git", "-C", str(proj), "status", "--porcelain"], timeout=30, env=env)
    if code == 0:
        dirty = [l for l in out.splitlines() if l.strip()]
        add("git_clean", not dirty, "warn", "%d 个未提交改动" % len(dirty) + ("：" + ", ".join(l[3:] for l in dirty[:8]) if dirty else ""),
            "工作区有未提交改动。建议先提交或 stash；继续执行时验收会区分已有改动和本次改动")
    else:
        add("git_repo", False, "warn", "不是 git 仓库", "无法区分本次改动，验收只能依赖 Cursor 的自述清单")

    cursor = which("cursor-agent", env) or which("agent", env)
    if cursor:
        _, ver, _ = run([cursor, "--version"], timeout=30, env=env)
        add("cursor_agent", True, "blocker", "%s (%s)" % (cursor, ver.strip()))
    else:
        add("cursor_agent", False, "blocker", "未找到", "未检测到 Cursor CLI（cursor-agent）。本专家依赖它读取设计稿和编写代码，请先安装 Cursor CLI 后重新预检")

    lanhu_toolset = "n/a"
    if cursor:
        code, out, err = run([cursor, "mcp", "list"], timeout=90, env=env)
        servers = dict(re.findall(r"^\s*([\w.\-]+):\s*(.+?)\s*$", out, re.M))
        if a.source == "lanhu":
            st = servers.get("lanhu")
            ok = st == "ready"
            if ok:
                _, tools, _ = run([cursor, "mcp", "list-tools", "lanhu"], timeout=90, env=env)
                lanhu_toolset = "v2" if "lanhu_get_design_overview" in tools else "legacy"
                ok = "lanhu_get_designs" in tools
            add("mcp_lanhu", ok, "blocker", "lanhu: %s, toolset=%s" % (st or "未配置", lanhu_toolset),
                LANHU_FIX)
        else:
            st = servers.get("figma")
            ok = st == "ready"
            detail = "figma: %s" % (st or "未在 cursor-agent mcp list 中列出")
            if ok:
                _, tools, _ = run([cursor, "mcp", "list-tools", "figma"], timeout=90, env=env)
                ok = "get_design_context" in tools
                detail += ", get_design_context=%s" % ok
            elif not a.no_probe:
                ok, probe = probe_figma(cursor, env)
                detail += "；探测结果：" + probe
            add("mcp_figma", ok, "blocker", detail, FIGMA_FIX)

    node = which("node", env)
    sharp_ok, sharp_detail = False, "node 未找到"
    if node:
        code, out, err = run([node, "-e", "console.log(require('sharp').versions.sharp)"], cwd=str(SKILL_HOME), timeout=30, env=env)
        sharp_ok = code == 0
        sharp_detail = "%s, sharp %s" % (node, out.strip() if sharp_ok else "不可用: " + err.strip()[:160])
    add("node_sharp", sharp_ok, "warn", sharp_detail, "切图审计和截图比对需要 sharp：cd \"%s\" && npm ci" % SKILL_HOME)

    adb = which("adb", env)
    devices = []
    if adb:
        _, out, _ = run([adb, "devices"], timeout=30, env=env)
        devices = [l.split()[0] for l in out.splitlines()[1:] if l.strip().endswith("\tdevice") or re.search(r"\sdevice$", l)]
    add("adb_device", bool(devices), "info", "%s; devices=%s" % (adb or "adb 未找到", devices),
        "截图比对需要连接一台设备或启动模拟器（adb devices 显示 device）")

    code, _, err = run(["java", "-version"], timeout=30, env=env)
    add("java", code == 0, "warn", (err.splitlines() or [""])[0] + (" JAVA_HOME=" + env.get("JAVA_HOME", "") if env.get("JAVA_HOME") else ""),
        "未找到 JDK，Gradle 构建会失败。安装 JDK 17+ 或设置 JAVA_HOME（可用 Android Studio 自带的 jbr）")

    blockers = [c for c in checks if c["level"] == "blocker" and not c["ok"]]
    emit({"ok": not blockers, "source": a.source, "project": str(proj), "lanhuToolset": lanhu_toolset,
          "skillHome": str(SKILL_HOME), "cursorAgent": cursor, "devices": devices,
          "blockers": [c["id"] for c in blockers], "checks": checks}, 0 if not blockers else 1)


def probe_figma(cursor, env):
    """The Figma server shipped by the Cursor plugin is not visible to `mcp list`; ask the agent which tools it has."""
    tmp = Path.home() / ".design-restore" / "probe"
    tmp.mkdir(parents=True, exist_ok=True)
    prompt = ("Do not call any tool. List the exact names of the MCP tools you can use from the figma server, one per line. "
              "If there is no figma server, reply FIGMA_NOT_AVAILABLE.")
    code, out, err = run([cursor, "-p", "--mode", "ask", "--trust", "--approve-mcps", "--workspace", str(tmp),
                          "--output-format", "text", prompt], timeout=180, env=env)
    if code != 0:
        return False, "探测失败: " + (err or out).strip()[:200]
    names = set(re.findall(r"[A-Za-z_]+", out))
    if "get_design_context" in names:
        return True, "可用（get_design_context）"
    return False, "未返回 get_design_context 等设计读取工具"


if __name__ == "__main__":
    main()
