# Bug修复工程师

分析 Android 缺陷根因给方案，切分支逐 bug 提交，rebase 解冲突，推送建 MR，只做最小改动。

## 类型

Agent 型（单个 AI 专家）

## 功能

- 列出候选主分支，做根因分析与修复方案
- 按确认方案切分支、修复、逐 bug 提交
- 同步主分支、rebase、推送并创建 MR

## 使用示例

- 分析bug根因并给出修复方案
- 按确认的方案切分支修复并逐个提交
- 同步主分支rebase后推送并创建MR

## 头像

头像由调用方后续生成到 `avatars/` 目录。如需替换为自定义头像，要求：
- 格式：PNG（推荐）或 JPG
- 尺寸：512×512 px
- 大小：单张不超过 500KB

## 安装

将专家包目录放到专家目录下：

```
/Users/cfp/.workbuddy/plugins/marketplaces/my-experts/plugins/bugfix-fix-engineer/
```

然后运行注册命令使其可见：

```bash
python3 scripts/register_expert.py <expert-dir>
```

## 打包分享

```bash
zip -r bugfix-fix-engineer.zip bugfix-fix-engineer/
```
