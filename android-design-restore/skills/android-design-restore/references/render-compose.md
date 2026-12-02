# Jetpack Compose 实现规范（仅当 STACK=compose）

## 1. 工程未启用 Compose 时的最小接入

只有 task.md 的 STACK=compose 时才允许做这一步，并把每一项改动写进 decisions：

1. 目标模块 `build.gradle(.kts)`：`buildFeatures { compose = true }`。
2. Kotlin 2.0 及以上：添加插件 `org.jetbrains.kotlin.plugin.compose`，版本与工程 Kotlin 版本一致。Kotlin 2.0 以下：设置 `composeOptions.kotlinCompilerExtensionVersion`，版本与 Kotlin 版本对应。
3. 依赖：引入 Compose BOM，再加 `ui`、`material3`（工程用 Material 2 就用 `material`）、`ui-tooling-preview`，debug 依赖加 `ui-tooling`。工程有 version catalog（`libs.versions.toml`）就写进 catalog。
4. 编译通过后再写 UI。接入后仍编译不过且无法修复时，回退这些改动，status=failed，原因写进 gaps。

## 2. 页面结构

- 新页面：工程是 Fragment 架构就用 Fragment + `ComposeView`，是 Activity 架构就在 Activity 里 `setContent`。导航方式和同类页面一致。
- 在 XML 页面里嵌入 Compose 组件：用 `ComposeView`，Fragment 中设置 `ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed`，RecyclerView item 中单独处理复用。
- 状态来自 ViewModel 的 `StateFlow`，在 Composable 里用 `collectAsStateWithLifecycle()`（工程已有依赖时）或 `collectAsState()` 收集。Composable 本身保持无状态：只接收数据，通过回调把事件交出去。
- 为页面和主要组件写 `@Preview`，用设计稿里的示例数据。

## 3. 布局映射

| 设计意图 | Compose |
|---|---|
| 横向/纵向排列 | Row / Column，配合 `horizontalArrangement`/`verticalArrangement` 和 alignment |
| 固定间距 | `Arrangement.spacedBy(x.dp)` |
| 叠层、角标 | Box + `Modifier.align`，必要时 `offset` |
| 列表、网格 | LazyColumn / LazyRow / LazyVerticalGrid，`items(key = { 稳定业务 ID })` |
| 流式标签 | FlowRow（按工程 Compose 版本确认可用） |
| 底部固定按钮 | Scaffold 的 `bottomBar`，或 Column 中滚动区 `weight(1f)` 加底部按钮 |

## 4. Modifier 顺序

Modifier 顺序会改变结果，按这个顺序写：尺寸 → 外边距（padding）→ `clip(shape)` → `background` / `border` → `clickable` → 内边距（padding）。

- `clickable` 写在 `clip` 之后，水波纹才会被裁成圆角。
- 写在 `clickable` 之前的 padding 不属于点击区域。
- 小图标的点击区域用 `minimumInteractiveComponentSize()`，或给 `IconButton` 明确尺寸。

## 5. 文字

- 字号用 `sp`。行高用 `lineHeight`，需要和设计稿严格对齐时配合 `LineHeightStyle(alignment = Center, trim = None)`。
- 不需要字体内边距时设置 `PlatformTextStyle(includeFontPadding = false)`（视 Compose 版本，新版本默认已是 false）。
- 多段样式用 `buildAnnotatedString`。
- 颜色、字体、形状优先走工程 Theme（MaterialTheme 或自定义主题）。工程没有 Compose 主题时，在 `ui/theme` 下建最小主题，值和 XML 的 `colors.xml` 保持一致。

## 6. 系统栏

- 用 `WindowInsets` / `Modifier.windowInsetsPadding` 处理状态栏和导航栏。同一个 inset 只能由一层消费，Scaffold 和子组件不要重复加。
- 有输入框的页面加 `imePadding()`。
