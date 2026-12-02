# Bug回归测试工程师

检查改动范围，编译跑单测存 APK，生成回归清单，记录回归结果出报告，rebase 后重验。

## 类型

Agent 型（单个 AI 专家）

## 功能

- 检查改动范围，编译并跑单测，保存 APK
- 生成单一场景或整体回归清单
- 记录回归结果并写回归报告；rebase 后重新验证

## 使用示例

- 编译修复分支并跑单测保存APK
- 生成单一场景回归清单
- 记录回归结果并写回归报告

## 头像

头像由调用方后续生成到 `avatars/` 目录。如需替换为自定义头像，要求：
- 格式：PNG（推荐）或 JPG
- 尺寸：512×512 px
- 大小：单张不超过 500KB

## 安装

将专家包目录放到专家目录下：

```
/Users/cfp/.workbuddy/plugins/marketplaces/my-experts/plugins/bugfix-qa-engineer/
```

然后运行注册命令使其可见：

```bash
python3 scripts/register_expert.py <expert-dir>
```

## 打包分享

```bash
zip -r bugfix-qa-engineer.zip bugfix-qa-engineer/
```
