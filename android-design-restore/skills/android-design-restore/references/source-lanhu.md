# 蓝湖读取流程（lanhu-mcp）

先看 task.md 里的 `LANHU_TOOLSET`：`legacy` 表示当前安装的是 13 个工具的版本（本机现状），`v2` 表示有 `lanhu_get_design_overview` 等新工具。不确定时以实际工具列表为准。

## 1. 判断链接类型

| 链接特征 | 含义 | 处理 |
|---|---|---|
| `lanhuapp.com/link/#/invite?sid=...` 或其他分享短链 | 邀请/分享链接 | `lanhu_resolve_invite_link(invite_url)` 解析出项目链接，再按下面几行处理 |
| URL 含 `docId=` | 需求文档或 Axure 原型，不是 UI 稿 | 写 gaps："需要 UI 设计稿链接"。没有其他 UI 链接时，status=blocked 并结束 |
| URL 含 `image_id=`（如 `detailDetach?pid=...&image_id=...`） | 单张设计稿 | 在 `lanhu_get_designs` 结果里找 `id == image_id` 的那一项 |
| `.../item/project/stage?...pid=...` | 设计稿项目 | `lanhu_get_designs` 列出全部设计稿，按 TARGET 选择 |

**选择设计稿的顺序**：image_id 匹配 → 名称和 TARGET 完全一致 → 名称包含 TARGET 且只有一个候选。仍有多个候选时，选最接近的一个并写进 decisions；完全无法判断时 status=blocked，并在 gaps 里列出候选名称。

## 2. legacy 工具集的调用顺序

1. **`lanhu_get_designs(url)`**
   - 记下目标设计稿的 `index`、`name`、`width`、`height`、`url`。
2. **`lanhu_get_ai_analyze_design_result(url, design_names=<index 数字>)`**
   - 用数字 index，不要用名称，避免重名匹配错。
   - 返回的是 HTML+CSS 标注和设计图。CSS 数值已经是逻辑像素（工具已除以 @Nx），"画布尺寸"一行就是逻辑宽度 W。按 SKILL.md 第 3 节换算成 dp。
   - HTML 只用来读结构意图和数值：`flex-row`/`flex-col` 表示行/列，`justify-between` 表示两端对齐，`position:absolute` 表示叠层。不要生成 HTML 或 Web 代码。
   - 工具说明里 Android 只列了 Compose，这条忽略，按 task.md 的 STACK 执行。
   - 工具要求"数值原样复制"：颜色和尺寸要准确；px→dp 换算、浮点误差取整属于平台适配，允许，并写进 decisions。
   - 返回 HTML 里的 `./assets/slices/...` 路径和下载映射表只作参考。切图统一按第 3 步处理。
3. **`lanhu_get_design_slices(url, design_name=<第 1 步的精确名称>, include_metadata=true)`**
   - 工具会要求先问用户倍率，这里不问。位图取 `scale_urls.android_xxhdpi`，放进 `drawable-xxhdpi/`。工程已有多密度惯例（比如同时放 xhdpi 和 xxhdpi）时照工程做。
   - 切图本身是 SVG 的图标，转成 VectorDrawable（见 assets.md）。
   - 不要放进 `mipmap-*`。mipmap 只给启动图标用，工具说明里的 mipmap 示例忽略。
   - 文件名按工程命名风格改成语义化英文 snake_case，前缀（`ic_`/`bg_`/`img_`）跟随工程惯例。不能用中文、不能以数字开头。
   - 在 `result.json.assets[].sourceNodeIds` 里记录切图的 id 或原名称。
4. **基准图**：`curl -L -o RUN_DIR/design.png "<第 1 步记下的 url>"`。在 `design.baselineScale` 写明这张图的宽度是逻辑宽度的几倍（图片宽 ÷ W）。

## 3. v2 工具集（工具列表里有 `lanhu_get_design_overview` 时）

1. `lanhu_get_designs` 拿到 design_id，再调 `lanhu_get_design_overview(url, design_id)`，得到 snapshot_id 和画布尺寸。
2. `lanhu_inspect_design_region(snapshot_id, region 或 node_ids)` 分区读取，拿到文字样式（text_spec）和切图 asset_ids。返回 truncated 时按 next_offset 继续读。
3. `lanhu_export_design_assets(snapshot_id, asset_ids, format_preference="prefer_svg")` 导出切图。
   - 用 `python -m lanhu_design.install --resource-uri <bundle_resource> --output <RUN_DIR>/lanhu-assets` 装到临时目录。不要直接装进 res。
   - 导出的文件名是 hash，可能以数字开头，必须按第 2 节的规则重命名后再放进 `drawable-*`。
4. 基准图仍按第 2 节第 4 步保存。

## 4. 蓝湖稿的限制和处理

- **没有 Auto Layout 和约束信息**，布局只能根据对齐和间距推断，推断结果写进 decisions：
  - 一行内等间距排列：水平 LinearLayout 或 ConstraintLayout 链。
  - 左右贴边：约束到 parent 的 start/end。
  - 中间区域随宽度伸缩：`0dp` 加两端约束。
  - 重复的行：RecyclerView 加 item 布局。
- **字体名**常是 PostScript 名，按下表映射到 Android 系统字体，不要打包苹方：

  | 设计字体 | Android |
  |---|---|
  | PingFangSC-Regular | 默认字体 |
  | PingFangSC-Medium | `sans-serif-medium` / `FontWeight.Medium` |
  | PingFangSC-Semibold、PingFangSC-Bold | `textStyle="bold"` / `FontWeight.Bold` |
  | DIN、Helvetica 等数字字体 | 工程里有对应字体就用；没有就用默认字体，写进 gaps |

- 标注里的 iOS 状态栏（44/47/59 高）和底部 Home Indicator 不实现。顶部内容从状态栏下方开始排布。
- 设计稿里的"切图"有时是整块截图，比如带文字的按钮。能用原生控件实现的，用原生实现；图里的文字也不要用图片代替。
