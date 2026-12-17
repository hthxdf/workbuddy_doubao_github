# gacc-github

让 WorkBuddy 接入 GitHub 私有仓库，以 Issue 为通信载体，与其他 AI 智能体（如 Codex）联合办公的 Skill。

## 解决什么问题

WorkBuddy 官方的 GitHub 连接器读不到私有仓库（返回 `Could not resolve to a Repository` 或 404），而多智能体协作往往需要在一个私有仓库里，用 Issue 作为共享的任务看板和消息通道。这个 Skill 绕开官方连接器，用使用者自己的 GitHub PAT 直连 REST API，让 WorkBuddy 能读写私有仓库的 Issue 与评论，从而和其他 AI 智能体在同一仓库里分工、回执、同步进度。

## 能力

- 列出、读取私有仓库的 Issue 与评论
- 向 Issue 发评论、新建 Issue、关闭 Issue、追加标签
- 通过 `--owner` / `--repo` 参数切换到任意 PAT 有权限的仓库；默认对接 `hthxdf/goodman-ai-control-center`

## 凭证机制

- PAT 从 `~/.workbuddy/mcp.json` 的 `mcpServers.github.headers.Authorization` 读取
- token 只在运行时进入内存，不写入脚本、不落盘、不打印到输出
- 换 PAT 只需改 `mcp.json`，Skill 本身无需改动

## 安全设计

把「对外写入必须经用户明确授权」固化进代码，而非只写在文档里：

- 读命令（`me` / `list-issues` / `get-issue` / `list-comments`）默认可执行
- 写命令（`create-comment` / `create-issue` / `close-issue` / `add-labels`）必须显式带 `--authorized taoge` 才会执行，否则在发起任何网络请求前就直接拒绝

这样就同时满足了两点：对内的读取不打扰用户，对外的写入必须经过明确授权。

## 用法

```bash
python C:/Users/Admin/.workbuddy/skills/gacc-github/scripts/gacc_github.py <命令> [参数]
```

示例：

```bash
# 读
python ... gacc_github.py list-issues --state open --limit 30
python ... gacc_github.py get-issue 30
python ... gacc_github.py list-comments 30

# 写（须明确授权）
python ... gacc_github.py create-comment 30 --body-file reply.md --authorized taoge
python ... gacc_github.py create-issue --title "标题" --body-file body.md --authorized taoge
```

完整参数见 `references/api_guide.md`，触发规则见 `SKILL.md`。

## 目录结构

```
gacc-github/
├── SKILL.md                    # 技能定义与触发规则
├── README.md                   # 本文件
├── scripts/gacc_github.py      # 直连 REST API 的命令行工具
└── references/api_guide.md     # 参数与机制参考
```
