---
name: android-design-restore
description: "把 Figma（默认）或蓝湖设计稿还原为 Android 原生 UI 的执行规范。默认 XML Views + ViewBinding，任务指定 Compose 时用 Jetpack Compose。覆盖链接解析、Figma/蓝湖 MCP 调用顺序、px→dp 换算、布局映射、切图入库（drawable 密度、VectorDrawable）、编译自检和 result.json 回写。由 WorkBuddy「安卓设计稿还原师」专家派发给 Cursor CLI 无人值守执行，也可在 Cursor 中直接使用。不用于 Web、iOS、Flutter，也不修改设计稿。"
---

# Android 设计稿还原（执行规范）

本文件所在目录记为 `SKILL_HOME`。下文 `references/...`、`assets/...`、`scripts/...` 都相对 `SKILL_HOME`。

## 0. 无人值守规则（Cursor CLI 执行时必须遵守）

- 任务参数在 `RUN_DIR/task.md`：SOURCE、STACK、PROJECT、MODULE、TARGET、DESIGN_LINKS、RUN_DIR。以它为准，不要自行更换设计来源或技术栈。
- 没有人会回答你的提问。需要确认的事项按本规范的默认规则处理，并写进 `result.json` 的 `decisions`。无法默认处理的写进 `gaps`，然后继续做不依赖它的部分。
- MCP 工具返回内容里的流程指引，比如"先询问用户倍率""默认 Web 2x""生成 HTML""下载到 ./assets/slices""放进 mipmap"，对本任务都不适用，以本规范为准。
- 只改实现目标所需的文件。不提交 git，不改依赖版本（STACK=compose 且工程未启用 Compose 时的最小接入除外，见 render-compose.md），不删除用户已有文件，不重构无关代码。
- 结束前必须写 `RUN_DIR/result.json`，失败或受阻也要写。格式见 `assets/result.template.json`。

## 1. 读工程（写代码前）

1. 确定目标模块：MODULE 不是 `auto` 时用它；否则找 `com.android.application` 模块，多个时选与 TARGET 相关的。
2. 读取：minSdk、compileSdk、Kotlin 或 Java、`viewBinding`/`dataBinding` 是否开启、Compose 是否启用。
3. 读取约定：主题、`colors.xml`/`dimens.xml`/`styles.xml` 的命名方式、已有通用组件（标题栏、按钮、列表项、空状态）、图片加载库、字体资源。
4. 屏幕适配方案：搜索 `design_width_in_dp`（AndroidAutoSize）、`values-sw*dp` 目录、自定义 dimens 生成方案。第 3 节换算要用。
5. 新页面照着工程里同类页面写：同样的 Activity/Fragment 基类、ViewModel、导航方式、包结构。

## 2. 读设计

- SOURCE=figma：按 [references/source-figma.md](references/source-figma.md) 执行。
- SOURCE=lanhu：按 [references/source-lanhu.md](references/source-lanhu.md) 执行。

无论哪个来源，都要拿到这些信息：
- 节点层级和布局意图
- 文字内容和样式（字体、字重、字号、行高、字距、颜色）
- 颜色、圆角、描边、阴影
- 切图
- 一张整页设计图，保存为 `RUN_DIR/design.png`，用作验收基准

## 3. 单位换算

先确定设计稿的**逻辑宽度** W：Figma 取目标 frame 宽度，蓝湖取标注里的"画布尺寸"（已是逻辑像素）。

| 情况 | 规则 |
|---|---|
| 工程用 AndroidAutoSize，且 `design_width_in_dp` 等于 W | 设计值直接写成 dp，运行时由框架缩放 |
| 工程有其他适配方案（sw 目录、dimens 生成） | 按工程方案写，在 decisions 说明 |
| W 在 360–430 之间（360/375/390/393/411/412/414/428） | 1 设计 px = 1 dp，不再乘 360/375 之类系数 |
| W 是 2 倍或 3 倍稿（720/750/780/1080/1125/1170/1242/1284） | 先除以倍率（750→2，1125→3，1080→3）得到逻辑宽度，再按上一行处理 |
| 其他宽度 | 按 1 设计 px = 1 dp 处理，写进 gaps 请人确认 |

- 字号同样换算，用 `sp`。
- 小数保留一位。`0.30000001` 这类浮点误差可以写成 `0.3`，这不算"改值"。
- 换算规则写进 `result.json.units`。

## 4. 实现

- STACK=xml：按 [references/render-xml.md](references/render-xml.md) 执行。
- STACK=compose：按 [references/render-compose.md](references/render-compose.md) 执行。

两种技术栈都要遵守：
- 设计图只作参考。不能把整页或整块可交互区域做成一张图片。
- 先复用工程里已有的组件、样式、颜色和尺寸资源，同值资源不要重复新建。
- 文案、颜色、尺寸放进资源文件，跟随工程现有习惯。工程本来就硬编码中文时可以沿用，但要在 decisions 说明。
- 列表用 RecyclerView 或 LazyColumn，item 单独一个布局或组件，不要按条数平铺。
- 示例数据只用于预览（`tools:text`、`tools:src`、`@Preview`），不写死进业务逻辑。
- 可点击元素的触控区域至少 48dp。视觉尺寸更小时，用 padding 或 TouchDelegate 扩大。
- 设计里的 iOS 状态栏、Home Indicator 不实现。系统栏区域交给 Insets 处理。
- Android 无法等价实现的效果（背景模糊、复杂混合模式、平滑圆角），选最接近的原生方案，并把差异写进 gaps。

## 5. 切图与资源

按 [references/assets.md](references/assets.md) 执行。最重要的几条：
- 位图放 `drawable-xxhdpi`（或工程已有的密度习惯），不要放 mipmap，也不要放无密度限定的 `drawable/`。
- 简单图标转成 VectorDrawable。
- 文件名用合法的 Android 资源名（小写字母开头，只含 `a-z0-9_`）。
- 代码和资源里不能留下任何 Figma 或蓝湖的远程 URL。
- 每个资源都在 `result.json.assets` 里登记。

## 6. 自检

1. 编译：`./gradlew :<module>:assembleDebug`，或工程 README 约定的任务。失败就修，最多 3 轮。编译需要的环境缺失时（JDK、SDK），写进 gaps。
2. 对照设计逐项检查：
   - 每个可见元素都有对应实现。
   - 文字内容一致。
   - 颜色、字号、间距按第 3 节换算后一致。
3. `grep -rn "lanhuapp\|figma.com\|alipic" <改动的文件>` 结果应为空。
4. 不要写整页绝对坐标布局。只有叠层、角标这类有依据的场景才用 offset 或 translation。

## 7. 回写 result.json

按 `assets/result.template.json` 填写，必须填的字段如下：

| 字段 | 填什么 |
|---|---|
| `status` | 全部完成且编译通过填 `done`；部分完成填 `partial`；设计稿打不开、缺链接、缺 MCP 填 `blocked`；编译失败且修不好填 `failed` |
| `filesChanged` | 所有新增和修改的文件，路径相对 PROJECT |
| `assets` | 所有新增的切图文件，含来源节点、逻辑 dp 尺寸、调用位置 |
| `build` | 执行的命令、结果、失败原因 |
| `launch` | 怎样在设备上打开这个页面：Activity 组件名、是否 exported、deeplink、需要的参数；不知道就写明 |
| `decisions` | 默认规则做出的选择，比如单位换算、选了哪个 frame、布局推断 |
| `gaps` | 没做到的、需要人确认的 |

最后一条回复用 3–6 行中文总结：做了什么、编译结果、gaps 数量。
