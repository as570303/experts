# Bug修复团

从禅道拉取名下 bug，确认方案后自动修复、编译验证、推送建 MR 并回写禅道，关键节点均先征求确认。

## 类型

Team 型（多角色协作专家团）

## 功能

- 主理人统筹 G1~G5 确认点与成员调度
- 产品经理拉单分组与禅道回写
- 修复工程师根因方案、切分支修复、推送建 MR
- 测试工程师编译单测、回归清单与报告

## 使用示例

- 帮我修复名下bug
- 继续上次的修复
- 停止当前修复

## 头像

头像由调用方后续生成到 `avatars/` 目录。如需替换为自定义头像，要求：
- 格式：PNG（推荐）或 JPG
- 尺寸：512×512 px
- 大小：单张不超过 500KB

## 安装

将专家包目录放到专家目录下：

```
/Users/cfp/.workbuddy/plugins/marketplaces/my-experts/plugins/bugfix-team/
```

然后运行注册命令使其可见：

```bash
python3 scripts/register_expert.py <expert-dir>
```

## 打包分享

```bash
zip -r bugfix-team.zip bugfix-team/
```
