# Bug分诊产品经理

拉取整理禅道名下激活 bug，含复现步骤与严重程度，按模块分组、标出信息不足，写解决备注回写禅道。

## 类型

Agent 型（单个 AI 专家）

## 功能

- 拉取并整理指派给用户的激活 bug
- 按模块分组，标出信息不足的 bug
- 写解决备注并在禅道标记已解决

## 使用示例

- 拉取指派给我的激活bug并按模块分组
- 筛选聊天模块严重程度1、2级的bug
- 为已建MR的bug写解决备注并标记已解决

## 头像

头像由调用方后续生成到 `avatars/` 目录。如需替换为自定义头像，要求：
- 格式：PNG（推荐）或 JPG
- 尺寸：512×512 px
- 大小：单张不超过 500KB

## 安装

将专家包目录放到专家目录下：

```
/Users/cfp/.workbuddy/plugins/marketplaces/my-experts/plugins/bugfix-product-manager/
```

然后运行注册命令使其可见：

```bash
python3 scripts/register_expert.py <expert-dir>
```

## 打包分享

```bash
zip -r bugfix-product-manager.zip bugfix-product-manager/
```
