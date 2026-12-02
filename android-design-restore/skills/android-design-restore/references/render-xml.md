# XML Views 实现规范（默认技术栈）

## 1. 页面结构

- 布局资源加 ViewBinding。工程用 DataBinding、MVP 或 MVVM 时沿用，不为还原 UI 改架构。
- 新页面放在工程现有的包结构里，用同类页面的基类、ViewModel 和导航方式。Activity 要在 `AndroidManifest.xml` 注册。
- Fragment 的 binding 在 `onDestroyView` 置空。异步更新 UI 时绑定 `viewLifecycleOwner`。
- 设计图层和 View 树不需要一一对应。纯分组层可以删掉；但承担裁剪、透明度、背景、点击、滚动或语义的容器必须保留。

## 2. 布局选择

| 设计意图 | 用法 |
|---|---|
| 简单单向排列 | LinearLayout |
| 多元素相互对齐、两端贴边、比例 | ConstraintLayout（chain、bias、ratio、Barrier、Guideline） |
| 叠层、角标、悬浮按钮 | FrameLayout，或 ConstraintLayout 约束到同一锚点 |
| 重复列表、网格 | RecyclerView 加对应 LayoutManager，item 单独布局 |
| 标签流式换行 | 工程已有的 Flow 组件、ChipGroup，或 ConstraintLayout `Flow` |
| 内容超出一屏 | NestedScrollView 包内容；底部固定按钮放在滚动区外 |

- ConstraintLayout 的 `0dp` 表示按约束测量，必须两端都有约束；LinearLayout 的 `0dp + layout_weight` 是另一种测量规则，不要混用。
- 不要用整页的 `layout_marginTop` 去堆设计稿里的 y 坐标。按元素之间的相对间距写。
- 隐藏元素：区分 `GONE`（不占位）和 `INVISIBLE`（占位）。ConstraintLayout 中按需设置 `layout_goneMargin*`。
- `include`/`merge`/`ViewStub` 谨慎使用：`merge` 必须放在正确的父容器下。

## 3. 文字（TextView）

- 字号用 `sp`，不要关闭系统字体缩放。
- 字体内边距：设计要求贴边对齐时设 `android:includeFontPadding="false"`；多行文字配合行高一起检查基线。
- 行高和字距按 source 文档的换算规则写。不要用负 margin 或插入空格、换行去凑排版。
- 单行和截断：标题类设 `maxLines` + `ellipsize="end"`；长文本场景要能完整换行。
- 同一个 TextView 里有多种样式时用 Spannable，链接要能点击，也要能被读屏识别。
- 文案放 `strings.xml`，数量相关的用 `plurals`。

## 4. 图片（ImageView）

- 按设计的填充方式选 `scaleType`：Fill 对应 `centerCrop`，Fit 对应 `fitCenter`。宽高固定时同时写死宽高；按比例时用 ConstraintLayout `dimensionRatio`。
- 圆角图片：用工程已有方案（ShapeableImageView、图片库的圆角变换、`clipToOutline` + 圆角背景）。
- 图标着色用 `app:tint`，并检查主题默认 tint 没有把图标染色。
- 网络图片沿用工程的图片加载库。设计稿里的示例图只放进 `tools:src`。

## 5. 背景、形状和状态

- 纯色加圆角加描边：`shape` drawable（`<corners>`、`<stroke>`、`<solid>`），放在 `drawable/`。
- 渐变：`<gradient>`，核对角度和起止颜色。
- 按压、选中、禁用状态：`selector` 或 ColorStateList。设计没给按压态时，用工程默认 ripple。
- 检查 Material 控件的默认值：MaterialButton 自带 `insetTop/insetBottom`、最小高度和圆角，TextInputLayout 自带下划线和内边距。需要贴合设计时显式覆盖。

## 6. 资源与命名

- 颜色进 `colors.xml`，尺寸进 `dimens.xml`，按工程命名风格来。已有同值资源时复用。
- 用 `start`/`end`，不要用 `left`/`right`。
- 新增资源限定目录（比如 `values-night`）时，默认目录也必须有对应资源。

## 7. 系统栏和适配

- 判断设计稿顶部是否包含状态栏。工程启用了 edge-to-edge 时，用 `ViewCompat.setOnApplyWindowInsetsListener` 处理 padding；没启用时沿用工程现状，不擅自开启。
- 软键盘：有输入框的页面检查 `windowSoftInputMode`，确保输入框不被键盘遮挡。
- 窄屏（320dp）和大字号（1.3 倍）下文字不能被截断或重叠。需要换行或省略的地方在布局里明确写出来。
