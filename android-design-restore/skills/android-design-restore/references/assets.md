# 切图与资源规范

## 1. 先判断用途，再选格式

| 资源类型 | 处理方式 |
|---|---|
| 工程里已有内容一致的资源 | 直接复用，不重复导入 |
| 纯色、圆角、描边、渐变背景 | 用 shape drawable 代码实现，不用切图 |
| 简单图标（单色或少量纯色 path） | 转成 VectorDrawable，放 `drawable/` |
| 带渐变、蒙版、滤镜、内嵌位图的 SVG | 改用 PNG（3x），放 `drawable-xxhdpi/` |
| 照片、插画、复杂图形 | PNG 或 JPG（3x），放 `drawable-xxhdpi/` |
| 可拉伸背景（气泡、输入框） | 能用 shape 就用 shape；必须用图片时用 `.9.png`，不能转成普通 WebP |
| 动图（GIF、Lottie） | 沿用工程已有的动图方案；工程没有时写进 gaps，不自行引入新库 |
| 头像、商品图等运行时数据 | 不导入资源。代码里走图片加载库，预览用 `tools:src` |

## 2. 密度

- 3 倍图对应 `drawable-xxhdpi`，2 倍图对应 `drawable-xhdpi`，4 倍图对应 `drawable-xxxhdpi`。
- 逻辑尺寸 × 倍率 = 像素尺寸。例如 24dp 的图标，xxhdpi 下是 72px。在 result.json 里登记 `logicalWidthDp`/`logicalHeightDp`，验收脚本会检查这个关系。
- 位图不能放在无密度限定的 `drawable/` 里：系统会把它当成 mdpi，在高密度屏上放大 3 倍以上，变得模糊。
- `drawable-nodpi` 只用于明确不需要密度缩放的图片，调用处必须写死尺寸。
- 切图四周的透明留白可能是用来对齐的，不要随手裁掉。

## 3. SVG 转 VectorDrawable

- 简单 SVG 可以手工转换：
  - `viewBox` 对应 `android:viewportWidth` 和 `android:viewportHeight`。
  - `width`/`height` 换算成 dp。
  - 每个 `<path d>` 对应一个 `<path android:pathData>`。
  - `fill` 对应 `android:fillColor`，`stroke` 和 `stroke-width` 对应 `android:strokeColor` 和 `android:strokeWidth`。
  - `fill-rule="evenodd"` 对应 `android:fillType="evenOdd"`。
- `rect`、`circle` 先改写成 path，或者用工具转换：`npx -y svg2vectordrawable -i in.svg -o out.xml`。需要联网，失败就手工转。
- 渐变在 VectorDrawable 里需要 `aapt:attr`，要求 minSdk ≥ 24。不满足时改用 PNG。
- 转换后必须能编译通过（aapt2 会校验 XML）。

## 4. 命名

- 只用小写字母、数字和下划线，以字母开头，比如 `ic_share`、`bg_card_header`、`img_empty_order`。
- 前缀和工程现有资源保持一致。工程没有约定时：图标用 `ic_`，背景用 `bg_`，图片用 `img_`。
- 同一个资源名不能同时存在两种扩展名（例如 `ic_a.png` 和 `ic_a.xml`）。
- 原始中文名或节点 id 记在 `result.json.assets[].sourceNodeIds` 里，不写进文件名。

## 5. 来源与效果

- `sourceKind` 有三种取值：
  - `originalImage`：设计师上传的原始图片，比如照片。
  - `renderedNode`：节点渲染导出，已经包含圆角、阴影、滤镜等效果。
  - `projectResource`：复用工程里已有的资源。
- 渲染导出的图已经带了圆角或阴影时，代码里不要再加一遍。相反，代码里要做圆角或阴影时，导出不带效果的原图。
- 下载完成后检查：文件非空，扩展名和真实格式一致（`file <path>`），尺寸符合预期。

## 6. WebP（可选）

只有在工程已经使用 WebP，或者任务明确要求压缩时才转换：

```
node SKILL_HOME/scripts/convert_webp.cjs /abs/conversion.json
```

配置示例：`{"input":"/abs/a.png","output":"/abs/a_candidate.webp","mode":"lossless","minSdk":23,"dryRun":true}`

- 先用 dry-run 预览，再生成候选文件。
- 候选文件比原图小、并且数值校验通过，才替换原图，同时更新 result.json。
- 有透明通道或使用无损模式时要求 minSdk ≥ 18。
- `.9.png` 不能转换。
