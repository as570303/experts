# Figma 读取流程（Figma 官方 MCP）

## 1. 解析链接

| 链接形式 | 取值 |
|---|---|
| `figma.com/design/<fileKey>/<name>?node-id=12-34` | fileKey；nodeId 为 `12-34`（也可写成 `12:34`） |
| `figma.com/file/<fileKey>/...` | 旧版链接，取值方式同上 |
| `figma.com/design/<fileKey>/branch/<branchKey>/...` | 用 branchKey 作为 fileKey |
| `figma.com/proto/...` | 原型链接，从 `node-id` 取节点，取不到时按"没有 node-id"处理 |
| 没有 `node-id` | 先调 `get_metadata(fileKey)` 列出页面和顶层 frame，选名字最接近 TARGET 的那个；判断不了就选第一个，并写进 decisions |

## 2. 调用顺序

1. **`get_design_context(fileKey, nodeId, clientLanguages="kotlin", clientFrameworks="android")`**，参数名以工具实际 schema 为准。
   - 返回的 React + Tailwind 代码只当"设计标注"看：从中读取尺寸、间距、颜色、字号、圆角、层级和图片资源。不要按 Web 写法翻译，`position: absolute` 和像素坐标不能照搬。
   - 返回内容过大、被截断，或提示 nothing selected：先 `get_metadata(fileKey, nodeId)` 拿到节点树，再对每个子 frame 分别调用 `get_design_context`。
   - 如果 node-id 指向的是 page 而不是 frame，用 `get_metadata` 找到 frame 后重试。
2. **`get_screenshot(fileKey, nodeId)`**：看整体视觉，用于和标注互相印证。设计数值以标注为准，截图只用来发现漏掉的元素。
3. **`get_variable_defs(fileKey, nodeId)`**：拿到颜色、间距、字体变量。先找工程里同值的资源复用，找不到再新建，命名跟随工程现有风格。
4. **切图**：
   - 工具列表里有 `download_assets` 时用它，每次最多 20 个节点。
     - 图标和简单矢量：`defaultFormat="svg"`，再转成 VectorDrawable。
     - 位图、插画、复杂图形：`defaultFormat="png"`、`defaultScale=3`，放进 `drawable-xxhdpi`。
     - 照片类填充：优先取它返回的原始图片（raw source images），不要用重新渲染的版本。
   - 没有 `download_assets` 时，用 `get_design_context` 返回的图片地址下载。
   - 返回的都是临时 URL：立刻用 `curl -L -o <文件> "<url>"` 下载到本地。代码里不能出现任何 figma 域名的 URL。
5. **基准图**：对目标 frame 导出 PNG（`download_assets` 用 scale=3；没有该工具就用 `get_screenshot` 返回的图），保存为 `RUN_DIR/design.png`。在 result.json 的 `design.baselineScale` 写明倍率。
6. **`get_code_connect_map`**：只有返回了 Android（Kotlin/XML/Compose）映射才复用对应组件。React、Web、SwiftUI 的映射全部忽略。

## 3. Figma 语义到 Android 的对应

| Figma | XML | Compose |
|---|---|---|
| Auto Layout 水平/垂直 | LinearLayout；关系复杂时用 ConstraintLayout 链 | Row / Column |
| Hug contents | `wrap_content` | 不设尺寸 / `wrapContentSize` |
| Fill container | ConstraintLayout 两端约束 + `0dp`；LinearLayout 用 `0dp` + `layout_weight` | `fillMaxWidth()` / `weight(1f)` |
| Fixed | 具体 dp | `size()` / `width()` / `height()` |
| padding | `padding*` | `Modifier.padding` |
| item spacing | 子项 margin；ConstraintLayout 链加 margin | `Arrangement.spacedBy` |
| space between | ConstraintLayout `spread_inside` 链；或 weight 占位 | `Arrangement.SpaceBetween` |
| Auto Layout 内的绝对定位子项 | FrameLayout 叠层，或 ConstraintLayout 约束 | Box + `align` |
| Clip content | 容器 `clipChildren`/`clipToOutline`，配合圆角背景 | `Modifier.clip(shape)` |
| 组件 / variant | 工程已有组件，或 `include` / 自定义 View；variant 对应 style 或状态 | 已有 composable 的参数 |
| min/max width | `minWidth`/`maxWidth`，ConstraintLayout 用 `layout_constraintWidth_min/max` | `widthIn(min, max)` |

## 4. 文字

- 字号 px 按 SKILL.md 第 3 节换算成 sp。
- 字距：Figma 用 px 时，Android `letterSpacing` = px ÷ 字号；Figma 用 % 时，除以 100。
- 行高：Figma 行高 px 换算成 sp。
  - XML：minSdk ≥ 28 用 `android:lineHeight`；更低时沿用工程已有写法（AppCompat/MaterialTextView 的 lineHeight，或 `TextViewCompat.setLineHeight`）。
  - 行高 `AUTO` 表示不设置，不能当成 0。
- 字重：400 用 regular，500 用 `sans-serif-medium`（Compose 用 `FontWeight.Medium`），600 及以上用 bold。工程有自定义字体时用工程字体。
- 同一个文本节点里有多段样式：XML 用 SpannableString，Compose 用 AnnotatedString。不能把第一段的样式套到整段文字上。

## 5. 效果

- 投影：XML 用 `elevation` 加 `outlineAmbientShadowColor`/`outlineSpotShadowColor`（API 28+）近似，或用工程已有的阴影 drawable。差异写进 gaps。
- 线性渐变：XML 用 `<gradient>` shape，Compose 用 `Brush.linearGradient`。角度和色标位置要对上。
- 背景模糊、混合模式：没有简单的等价实现，选择近似方案并写进 gaps。
