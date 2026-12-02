# Bug主理人

统筹禅道 bug 修复全流程，主持方案与回归确认点，调度团员修复验证，推送建 MR 并回写禅道。

## 类型

Agent 型（单个 AI 专家）

## 功能

- 推进 Android 缺陷修复流程（禅道拉单 → 方案确认 → 修复验证 → 推送 MR → 禅道回写）
- 主持 G1~G5 确认点，不替用户做决定
- 调度成员并维护 run-state.json
- 汇报进度、风险，支持中断后续跑

## 使用示例

- 帮我修复名下bug
- 继续上次的修复
- 看看修复进度

## 头像

头像由调用方后续生成到 `avatars/` 目录。如需替换为自定义头像，要求：
- 格式：PNG（推荐）或 JPG
- 尺寸：512×512 px
- 大小：单张不超过 500KB

## 安装

将专家包目录放到专家目录下：

```
/Users/cfp/.workbuddy/plugins/marketplaces/my-experts/plugins/bugfix-lead/
```

然后运行注册命令使其可见：

```bash
python3 scripts/register_expert.py <expert-dir>
```

## 打包分享

```bash
zip -r bugfix-lead.zip bugfix-lead/
```
