# 安卓设计稿还原师（android-design-restore）

WorkBuddy 专家（Agent 型）。它把 Figma 或蓝湖设计稿还原成 Android 原生界面：设计读取和写代码交给 Cursor CLI 完成，专家负责路由、派发、跟踪、独立验收和汇报。

## 默认规则

| 项目 | 规则 |
|---|---|
| 设计来源 | 默认 Figma；链接含 `lanhuapp.com` 时自动切到蓝湖 |
| 技术栈 | 默认 XML Views + ViewBinding；用户提到 Compose 时用 Jetpack Compose；修改已有页面时沿用该页面现有实现 |
| 单位 | 逻辑宽度 360–430 的设计稿按 1 px = 1 dp；2 倍、3 倍稿先除以倍率；工程有 AndroidAutoSize 等适配方案时按工程方案 |
| 切图 | 位图放 `drawable-xxhdpi`，简单图标转 VectorDrawable，不放 mipmap |

## 一次任务的流程

1. **预检**：检查 Cursor CLI、Figma/蓝湖 MCP 是否可用，git 工作区状态，node/sharp，adb，JDK。
2. **派发**：生成 `task.md`，后台运行 `cursor-agent -p --force`，以工程为 workspace，并通过 `--add-dir` 加入 skill 目录和运行目录。
3. **跟踪**：每 5 分钟汇报一次进度，超过 45 分钟自动停止。
4. **验收**（`verify_run.py`）：
   - 用 git 核对实际改动和 Cursor 申报的是否一致
   - 检查是否残留设计稿 URL
   - 执行 Gradle 构建
   - 审计切图：真实格式、密度目录、dp × 倍率 = px、命名、是否被引用
5. **可选截图比对**（`capture_screen.py`）：安装、启动、截图两次，再和设计图等比对齐，输出"设计 | 实机 | 热图"三联图。
6. **修复**：构建失败或审计失败时自动修 1 轮；视觉问题需要用户确认后再修。最多 2 轮。

每次任务的文件都保存在 `~/.design-restore/runs/<时间>-<工程>/`：task.md、Cursor 日志、result.json、verify.json、build.log、design.png、截图和比对结果。

## 依赖

| 依赖 | 用途 | 检查方式 |
|---|---|---|
| Cursor CLI（`cursor-agent`） | 读设计、写代码 | `cursor-agent --version` |
| Cursor 中的 Figma MCP | 读取 Figma 设计 | `cursor-agent mcp list` 显示 `figma: ready` |
| Cursor 中的蓝湖 MCP | 读取蓝湖设计 | `cursor-agent mcp list` 显示 `lanhu: ready` |
| Python 3.8+ | 运行各脚本 | macOS 自带的 `/usr/bin/python3` 即可 |
| Node 20.9+ 和 sharp 0.35.5 | 切图审计、截图比对 | 已安装在 `skills/android-design-restore/node_modules` |
| JDK 17+ 和 Android SDK | Gradle 构建 | `java -version` |
| adb 和一台设备 | 截图比对（可选） | `adb devices` |

**关于 MCP 依赖**：本专家自身不调用任何 MCP 工具，因此 `plugin.json` 中没有声明 `dependencies`。读取 Figma 和蓝湖设计稿的 MCP 由 Cursor CLI 使用和管理，专家只在预检时检查它们在 Cursor 中是否可用（`cursor-agent mcp list`），不可用时会停止任务并提示。

**sharp**：从市场安装的包不带 `node_modules`。专家第一次运行时，会在征得同意后执行 `npm ci` 安装。

## 目录

```
android-design-restore/
  .codebuddy-plugin/plugin.json     专家元数据
  agents/android-design-restore.md  专家 SOP（WorkBuddy 侧）
  avatars/expert.png
  skills/android-design-restore/
    SKILL.md                        Cursor 侧执行规范
    references/                     source-figma / source-lanhu / render-xml / render-compose / assets / visual-qa
    assets/                         cursor-task.template.md、result.template.json
    scripts/                        preflight / run_cursor / verify_run / capture_screen（Python）
                                    audit_assets / image_info / compare_screenshots / convert_webp（Node + sharp）
    package.json、package-lock.json、node_modules/
```

## 头像

`avatars/expert.png` 是用脚本生成的占位图。可以替换成 512×512、不超过 500KB 的 PNG 或 JPG。

## 打包上架

上架用的 zip 与 WorkBuddy 自己打包的格式一致：
- 根目录是 `android-design-restore/`。
- 包含 `.codebuddy-plugin/plugin.json` 和 `manifest.yaml`（`type: expert`）。
- 不包含 `node_modules`、会话标记和日志。

从市场安装后，skill 位于 `~/.workbuddy/plugins/cache/<市场>/android-design-restore/<版本>/`。专家每次启动时会自动定位这个目录；发现没有 `node_modules` 时，会征得用户同意后执行 `npm ci` 安装 sharp。

发新版本时，先改 `plugin.json` 里的 `version`，再重新打包。
