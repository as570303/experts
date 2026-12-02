---
name: bugfix-verify
description: Bug修复团测试工程师专用。收到 verify、checklist、regression-result、report 任务时使用：编译和单测、生成回归清单、记录回归结果、写回归报告。其他场景不要使用。
allowed-tools: Bash, Read, Write
---
# 验证与回归

启动、会话和结果提取只按 bugfix-cursor-call，不要手写 Cursor、Codex 或 Kiro 的参数。下文的 ask / force 是传给 call.sh 的模式。

## A. 自动验证（verify 任务；force 模式，测试会话，后台执行）
```text
任务：验证修复分支，不修改任何源码文件。
1. 执行 git checkout <分支名>；工作区不干净时停止，返回 needs_input。
2. 执行编译：<build.compile>
3. 执行单元测试：<build.unitTest>；再对本次改动涉及的 library 模块执行 sh ./gradlew :<模块>:testDebugUnitTest，模块没有测试的跳过并说明。
4. 编译失败时，摘录第一个错误及其前后 20 行；单测失败时，列出失败的测试名和断言信息。
5. 找到生成的 APK（<build.apkGlob>），返回它的绝对路径。
最后按约定输出 json 代码块，data 的格式：
{"branch":"","head":"","compile":{"ok":true,"command":"","durationSec":0,"errorExcerpt":""},"unitTest":{"ok":true,"total":0,"failed":0,"failedTests":[]},"apk":""}
```

编码 CLI 跑完后，测试工程师自己再做三件事：
```zsh
source ~/workbuddy-bugfix/bin/env.sh <runId>
LOG="<verify 步骤的日志路径>"
# 1）独立核对单测结果：只统计本次任务开始之后生成的 JUnit XML
python3 - "$FIX" "$LOG.pid" <<'PY'
import sys, pathlib, xml.etree.ElementTree as ET
root, since = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).stat().st_mtime
t = f = e = s = 0
for pattern in ("*/build/test-results/**/*.xml", "submodule/*/*/build/test-results/**/*.xml"):
    for p in root.glob(pattern):
        if p.stat().st_mtime < since:
            continue
        r = ET.parse(p).getroot()
        for ts in ([r] if r.tag == "testsuite" else r.iter("testsuite")):
            t += int(ts.get("tests", 0)); f += int(ts.get("failures", 0)); e += int(ts.get("errors", 0)); s += int(ts.get("skipped", 0))
print(f"tests={t} failures={f} errors={e} skipped={s}")
PY
# 2）保存 APK
SHORT=$(git -C "$FIX" rev-parse --short HEAD); cp "<apk路径>" "$RUN/apk/<组>-$SHORT.apk" && shasum -a 256 "$RUN/apk/<组>-$SHORT.apk"
# 3）检查改动范围
git -C "$FIX" diff --name-only "origin/<主分支>...HEAD"
```

判定规则：
- 编译通过、单测通过，并且独立核对的结果与 编码 CLI 报告一致，才算 ok。
- 改动范围超出方案、又没有出现在 deviations 里的，返回 check_failed。
- 结果写入 `$RUN/verify/<组>.json`。

## B. 回归清单（checklist 任务；ask 模式，测试会话，前台执行）
```text
任务：只读。为分支 <分支名> 生成手工回归清单，回归范围：<单一场景 | 整体回归>。
bug 和已确认的方案：<粘贴本组 bugs 和 plans>
可以查看改动：git diff origin/<主分支>...HEAD
规则：
- 单一场景：每个 bug 写一条，内容是原始复现步骤和期望结果；再补 1~2 条紧邻场景，比如同一页面的相邻操作、边界输入。
- 整体回归：包含单一场景的全部条目；再加上该模块的核心流程，以及 impactTech 里列出的关联页面和功能；改动涉及 UI 时，抽查简体、繁体、日文和夜间模式。
- 每一条都要写明：编号（<组序号>.<序号>）、对应的 bug、前置条件、操作步骤、期望结果。
最后按约定输出 json 代码块，data 的格式：
{"items":[{"id":"1.1","bugId":0,"title":"","precondition":"","steps":[],"expected":""}]}
```
把清单写成 Markdown，保存到 `$RUN/checklists/<组>.md`，开头注明 APK 路径和分支名。

## C. 记录回归结果（regression-result 任务，不调用编码 CLI）
- 输入是团长转来的用户原话。
- 支持这几种说法：“全部通过”；“<编号> 失败：<描述>”；“<编号> 跳过”；“其余通过”。
- 用户没有提到的条目：如果用户说了“其余通过”，按通过处理；否则返回 needs_input，列出这些条目让用户确认。
- 结果写入 `$RUN/regression/<组>.json`，格式是 `{"items":[{"id":"1.1","result":"pass|fail|skip","note":""}]}`。
- 有 fail 时返回 failed，并附上失败项，团长会据此派修正任务。

## D. 回归报告（report 任务，写到 $RUN/reports/<组>.md）
```text
# 回归报告：<组>（<分支>）
- 修复的 bug：#…（逐个列出标题）
- 提交：<短 SHA 和提交信息>
- 编译：通过（<命令>，耗时 <n> 秒）
- 单测：<总数> 个，失败 0（独立核对：一致）
- 改动范围：与方案一致 / 超出：<文件>（原因）
- APK：<路径>（SHA-256 前 12 位）
- 手工回归：<范围>；通过 <a>，失败 0，跳过 <b>
- 遗留风险：<没有覆盖到的场景、跳过的条目>
```

## E. rebase 之后重新验证
重复 A 部分。冲突发生在本次修复改过的代码行时，在【摘要】里写：“建议重新手工回归：<条目编号>”。
