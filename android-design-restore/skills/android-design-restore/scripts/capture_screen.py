#!/usr/bin/env python3
"""Capture the restored page on a device and compare it with RUN_DIR/design.png.

Usage:
  python3 capture_screen.py --run-dir R [--serial S] [--install]
      [--launch-component pkg/.Activity | --deeplink URI | --no-launch]
      [--wait 3] [--design-crop-top PX] [--design-crop-bottom PX] [--actual-crop-top PX] [--actual-crop-bottom PX]
      [--no-capture]      install/launch only (e.g. let the user navigate manually, then rerun with --no-launch)
      [--compare-only]    reuse the last actual-1.png / actual-2.png, only rerun the comparisons

Outputs under RUN_DIR: actual-1.png, actual-2.png, qa/stability-<ts>/, qa/design-<ts>/ (side-by-side.png, heatmap.png,
overlay.png, report.json). Look at side-by-side.png before drawing any conclusion.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import SKILL_HOME, die, emit, read_json, run, run_dir_arg, safe_module, tool_env, which, write_json  # noqa: E402

DESIGN_THRESHOLDS = {"pixelTolerance": 32, "maxChangedFraction": 0.15, "maxMeanError": 12}
STABILITY_THRESHOLDS = {"pixelTolerance": 8, "maxChangedFraction": 0.01, "maxMeanError": 2}


def adb_cmd(adb, serial, *args):
    return [adb] + (["-s", serial] if serial else []) + list(args)


def pick_device(adb, serial, env):
    _, out, _ = run([adb, "devices"], timeout=30, env=env)
    devices = [l.split()[0] for l in out.splitlines()[1:] if re.search(r"\sdevice$", l.strip()) or l.strip().endswith("\tdevice")]
    if serial:
        if serial not in devices:
            die("device %s not connected; connected: %s" % (serial, devices))
        return serial
    if len(devices) != 1:
        die("need exactly one connected device, found %s; pass --serial" % devices, devices=devices)
    return devices[0]


def device_env(adb, serial, env):
    def sh(*a):
        return run(adb_cmd(adb, serial, "shell", *a), timeout=30, env=env)[1].strip()
    return {"serial": serial, "model": sh("getprop", "ro.product.model"), "android": sh("getprop", "ro.build.version.release"),
            "api": sh("getprop", "ro.build.version.sdk"), "wmSize": sh("wm", "size"), "wmDensity": sh("wm", "density"),
            "fontScale": sh("settings", "get", "system", "font_scale"), "locale": sh("getprop", "persist.sys.locale"),
            "nightMode": sh("cmd", "uimode", "night")}


def screencap(adb, serial, dest, env):
    with open(dest, "wb") as f:
        p = subprocess.run(adb_cmd(adb, serial, "exec-out", "screencap", "-p"), stdout=f, stderr=subprocess.PIPE, timeout=60, env=env)
    if p.returncode != 0 or dest.stat().st_size < 100:
        die("screencap failed: %s" % p.stderr.decode(errors="replace")[:300])


def compare(node, env, run_dir, base, actual, kind, thresholds, alignment):
    ts = time.strftime("%Y%m%d-%H%M%S")
    qa = run_dir / "qa"
    qa.mkdir(exist_ok=True)
    out = qa / ("%s-%s" % (kind, ts))
    n = 1
    while out.exists():
        n += 1
        out = qa / ("%s-%s-%d" % (kind, ts, n))
    cfg = qa / (out.name + ".config.json")
    write_json(cfg, {"schemaVersion": "1.0", "snapshotId": run_dir.name, "comparisonType": kind,
                     "environmentConfirmed": True, "colorSpace": "srgb", "allowIcc": True, "alignment": alignment,
                     "rois": [], "defaultThresholds": thresholds, "masks": [], "maxMaskFraction": 0})
    code, stdout, err = run([node, str(SKILL_HOME / "scripts" / "compare_screenshots.cjs"), str(base), str(actual), str(cfg), str(out)],
                            timeout=300, env=env)
    try:
        rep = json.loads(stdout)
    except ValueError:
        return {"status": "BLOCKED", "error": (err or stdout).strip()[:400]}
    rep_short = {"status": rep.get("status"), "dir": str(out), "error": rep.get("error")}
    if rep.get("regions"):
        r = rep["regions"][0]
        rep_short.update({"changedFraction": r["changedFraction"], "meanError": r["meanMaxCompositeError"],
                          "baselineScale": rep["alignment"]["baselineScale"], "comparedSize": rep["alignment"]["comparedSize"],
                          "worstBands": sorted(rep.get("bands", []), key=lambda b: -b["changedFraction"])[:3]})
        rep_short["sideBySide"] = str(out / "side-by-side.png")
        rep_short["heatmap"] = str(out / "heatmap.png")
    return rep_short


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--serial")
    ap.add_argument("--install", action="store_true")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--launch-component")
    g.add_argument("--deeplink")
    g.add_argument("--no-launch", action="store_true")
    ap.add_argument("--wait", type=float, default=3.0)
    ap.add_argument("--no-capture", action="store_true")
    ap.add_argument("--compare-only", action="store_true")
    for k in ("design-crop-top", "design-crop-bottom", "actual-crop-top", "actual-crop-bottom"):
        ap.add_argument("--" + k, type=int, default=0)
    a = ap.parse_args()
    run_dir = run_dir_arg(a.run_dir)
    meta = read_json(run_dir / "meta.json")
    result = read_json(run_dir / "result.json", {}) or {}
    project = Path(meta["project"])
    env = tool_env()
    node = which("node", env)
    out = {"runDir": str(run_dir)}

    if not a.compare_only:
        adb = which("adb", env)
        if not adb:
            die("adb not found (Android SDK platform-tools)")
        serial = pick_device(adb, a.serial, env)
        out["device"] = device_env(adb, serial, env)
        if a.install:
            module = str(result.get("module") or "app")
            task = ":%s:installDebug" % module if safe_module(module) else "installDebug"
            log = run_dir / "install.log"
            with open(log, "w") as f:
                env2 = dict(env, ANDROID_SERIAL=serial)
                code = subprocess.run(["bash", str(project / "gradlew"), task, "--console=plain"], cwd=str(project),
                                      stdout=f, stderr=subprocess.STDOUT, timeout=1800, env=env2).returncode
            out["install"] = {"task": task, "exitCode": code, "log": str(log)}
            if code != 0:
                emit(dict(out, status="FAIL", error="install failed, see install.log"), 1)
        if a.launch_component or a.deeplink:
            cmd = (["shell", "am", "start", "-W", "-n", a.launch_component] if a.launch_component
                   else ["shell", "am", "start", "-W", "-a", "android.intent.action.VIEW", "-d", a.deeplink])
            code, so, se = run(adb_cmd(adb, serial, *cmd), timeout=60, env=env)
            text = so + se
            out["launch"] = {"exitCode": code, "output": text.strip()[-400:]}
            if code != 0 or "Error" in text or "Exception" in text:
                emit(dict(out, status="BLOCKED", error="launch failed (non-exported Activity? use manual navigation + --no-launch)"), 2)
        if a.no_capture:
            emit(dict(out, status="READY", next="用户进入目标页面后，执行 capture_screen.py --no-launch"))
        time.sleep(max(0.0, a.wait))
        screencap(adb, serial, run_dir / "actual-1.png", env)
        time.sleep(1.0)
        screencap(adb, serial, run_dir / "actual-2.png", env)
        write_json(run_dir / "device.json", out["device"])

    for f in ("actual-1.png", "actual-2.png"):
        if not (run_dir / f).is_file():
            die("%s missing; capture first" % f)
    if not node:
        die("node not found; comparisons need node + sharp")
    out["actual"] = [str(run_dir / "actual-1.png"), str(run_dir / "actual-2.png")]
    out["stability"] = compare(node, env, run_dir, run_dir / "actual-1.png", run_dir / "actual-2.png", "stability",
                               STABILITY_THRESHOLDS, {"mode": "exact"})
    design = run_dir / "design.png"
    if design.is_file():
        out["design"] = compare(node, env, run_dir, design, run_dir / "actual-1.png", "design", DESIGN_THRESHOLDS,
                                {"mode": "fitWidth", "baselineCropTop": a.design_crop_top, "baselineCropBottom": a.design_crop_bottom,
                                 "actualCropTop": a.actual_crop_top, "actualCropBottom": a.actual_crop_bottom})
    else:
        out["design"] = {"status": "NOT_RUN", "reason": "RUN_DIR/design.png missing"}
    out["note"] = "数值只用于定位差异；必须查看 sideBySide 图片后再下结论"
    emit(out)


if __name__ == "__main__":
    main()
