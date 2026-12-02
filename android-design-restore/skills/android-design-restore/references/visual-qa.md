# 截图比对验收（WorkBuddy 专家执行）

截图比对是可选步骤。只有满足下面三个条件才执行：
- 用户要求了截图比对，或者用户同意了你的提议；
- `adb devices` 里恰好有一台设备（多台时让用户指定 serial）；
- `RUN_DIR/design.png` 存在。

## 1. 打开页面

页面怎么打开，看 `result.json.launch`：

| 情况 | 做法 |
|---|---|
| 有 exported 的 Activity 组件名 | `capture_screen.py --install --launch-component <applicationId>/<Activity 全名>` |
| 有 deeplink | `capture_screen.py --install --deeplink "<uri>"` |
| 都没有（页面只能从别的页面跳转进入） | 先 `capture_screen.py --install --no-capture` 装包，请用户在手机上手动进入该页面，用户回复"好了"后再执行 `capture_screen.py --no-launch` |

非 exported 的 Activity 无法用 `am start` 从 shell 启动，会报 Permission Denial。遇到这种情况改用手动进入。

## 2. 截图和比较

```
python3 "$SKILL_HOME/scripts/capture_screen.py" --run-dir "$RUN_DIR" [--serial S] [--install] \
  [--launch-component C | --deeplink URI | --no-launch] \
  [--design-crop-top PX] [--actual-crop-top PX] [--wait 3]
```

这条命令会依次完成：
1. 截两张图，存为 `actual-1.png`、`actual-2.png`，并做稳定性比较。两张图差异大，说明页面还在加载或在播放动画。
2. 把 `design.png` 等比缩放到设备截图宽度，裁掉指定的顶部高度后逐像素比较。
3. 输出 `qa/design-*/` 目录，包含 `side-by-side.png`（设计 | 实机 | 热图）、`overlay.png`、`heatmap.png`、`report.json`。

只想重新比较、不重新截图时，加 `--compare-only`。

## 3. 判断

1. **必须打开 `side-by-side.png` 亲眼看。** 数值只用来定位差异，不能直接作为结论。
2. 先看顶部是否对齐。设备截图包含状态栏，设计稿可能有也可能没有。没对齐就调整 `--actual-crop-top` 或 `--design-crop-top`，用 `--compare-only` 重跑。
3. 按下面的顺序检查，遇到问题就记录：
   1. 缺失或多余的元素、错图
   2. 主要区块的位置和大小
   3. 文字内容、字号、字重、换行
   4. 颜色、圆角、描边
   5. 阴影和细节
4. 以下差异属于正常现象，不记为问题：设备与设计稿的宽度不同带来的整体比例差异、系统字体和设计字体的抗锯齿差异、示例数据和真实数据的差异。
5. 每个问题写清楚：位置、设计是什么样、实机是什么样、对应的代码文件。

## 4. 结论口径

- 截图比对只证明这一台设备、这一个状态下的样子，不代表交互、其他屏幕尺寸、深色模式都正确。
- 没做截图比对时，在报告里写"视觉比对：未执行（原因）"，不能写成通过。
