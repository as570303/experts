"""Shared helpers for the android-design-restore scripts. Python 3.8+ (macOS /usr/bin/python3 is 3.9)."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKILL_HOME = Path(__file__).resolve().parent.parent
RUNS_ROOT = Path(os.environ.get("DESIGN_RESTORE_RUNS", str(Path.home() / ".design-restore" / "runs")))
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def emit(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    sys.exit(code)


def die(msg, code=2, **extra):
    emit(dict({"status": "BLOCKED", "error": msg}, **extra), code)


def _java_home():
    try:
        out = subprocess.run(["/usr/libexec/java_home"], capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    jbr = Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home")
    return str(jbr) if jbr.is_dir() else None


def tool_env():
    """PATH/ANDROID_HOME/JAVA_HOME as an interactive shell would have them; apps often start with a minimal PATH."""
    env = dict(os.environ)
    sdk = env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT") or str(Path.home() / "Library/Android/sdk")
    extra = [str(Path.home() / ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin", str(Path(sdk) / "platform-tools")]
    parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    for p in extra:
        if p not in parts and os.path.isdir(p):
            parts.append(p)
    env["PATH"] = os.pathsep.join(parts)
    if Path(sdk).is_dir():
        env.setdefault("ANDROID_HOME", sdk)
    if not env.get("JAVA_HOME"):
        jh = _java_home()
        if jh:
            env["JAVA_HOME"] = jh
    return env


def which(name, env=None):
    env = env or tool_env()
    return shutil.which(name, path=env["PATH"])


def run(cmd, cwd=None, timeout=120, env=None):
    """Run a command; never raises. Returns (code, stdout, stderr)."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env or tool_env())
        return p.returncode, ANSI.sub("", p.stdout), ANSI.sub("", p.stderr)
    except subprocess.TimeoutExpired:
        return 124, "", "timeout after %ss" % timeout
    except OSError as e:
        return 127, "", str(e)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def run_dir_arg(value):
    p = Path(value).expanduser().resolve()
    if not (p / "meta.json").is_file():
        die("not a run directory (meta.json missing): %s" % p)
    return p


def safe_module(name):
    return bool(name) and re.fullmatch(r"[A-Za-z0-9_\-]+(:[A-Za-z0-9_\-]+)*", name) is not None
