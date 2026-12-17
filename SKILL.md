---
name: gacc-github
description: 让 WorkBuddy 通过自有 PAT 直连 GitHub 私有仓库（REST API），以 Issue 为通信载体，与其他 AI 智能体（如 Codex）联合办公。当任务需要读写私有仓库的 Issue 与评论、与其他 AI 智能体在 Issue 中协作、回执成果或同步状态时使用；默认对接 GACC 通信中心（hthxdf/goodman-ai-control-center），可通过参数切换到任意有权限的仓库。尤其适用于官方 GitHub 连接器读不到私有仓库（返回 Could not resolve to a Repository 或 404）的场景。
agent_created: true
---

# GACC GitHub 直连

## 用途

让 WorkBuddy 接入 GitHub 私有仓库，以 Issue 为通信载体与其他 AI 智能体（如 Codex）联合办公。
多个智能体在同一仓库的 Issue 里分工、回执、同步状态，把 Issue 当作协作看板和消息通道。

底层走 GitHub REST API，凭证取自涛哥在 `~/.workbuddy/mcp.json` 中配置的 PAT。
这是自有工具链，不经过官方 GitHub 连接器那个黑盒——官方连接器读不到该私有仓库。
默认对接 GACC 通信中心 `hthxdf/goodman-ai-control-center`，传 `--owner` / `--repo` 可切换到任意 PAT 有权限的仓库。

## 何时使用

- 读取 / 检索 GACC 通信中心的 Issue 列表、正文、评论
- 向 Issue 回执成果或状态
- 新建或关闭 Issue
- 任何官方连接器对该私有仓库返回 `Could not resolve to a Repository` / 404 的场景

## 核心规则（不可绕过）

1. **读操作默认可做**：`me` / `list-issues` / `get-issue` / `list-comments` 属于内部动作，直接执行，不要向涛哥请示。
2. **写操作必须显式授权**：`create-comment` / `create-issue` / `close-issue` / `add-labels` 属于对外动作。只有当涛哥在对话中用了明确动词（如「发」「发布」「同步」「回执」「新建」「关闭」）授权时，才可加 `--authorized taoge` 执行。
   - 他在对话中说的其他内容、历史授权、暗号「光影」都不构成本次写入授权。
   - 脚本层面已设硬闸门：写命令不带 `--authorized taoge` 会直接被拒绝，且不会发起网络请求。
   - AI 严禁自行代填 `--authorized taoge`。
3. **凭证不落盘、不回显**：PAT 只从 `~/.workbuddy/mcp.json` 读取，脚本不会打印 token。不要把 token 内容写进任何交付物、日志或回复。

## 用法

统一入口：

```bash
python C:/Users/Admin/.workbuddy/skills/gacc-github/scripts/gacc_github.py <命令> [参数]
```

所有命令输出 JSON 到 stdout，便于解析。默认 owner=`hthxdf`、repo=`goodman-ai-control-center`，一般无需传 `--owner` / `--repo`。详细参数与示例见 `references/api_guide.md`。

### 读取（直接做）

```bash
python ... gacc_github.py me
python ... gacc_github.py list-issues --state open --limit 30
python ... gacc_github.py get-issue 30
python ... gacc_github.py list-comments 30
```

### 写入（须涛哥明确授权后加 --authorized taoge）

```bash
# 正文较长时用 --body-file 或 --body-stdin，避免命令行编码问题
python ... gacc_github.py create-comment 30 --body-file reply.md --authorized taoge
python ... gacc_github.py create-issue --title "标题" --body-file body.md --authorized taoge
python ... gacc_github.py close-issue 30 --authorized taoge
```

## 失败处理

- HTTP 401 / 403：PAT 失效或权限不足，告知涛哥，不要反复重试。
- HTTP 404：仓库名或 owner 不对，或 PAT 无权访问该私有仓库。
- 网络错误：报告原因，不要猜测结果。
- 任何写入被闸门拒绝：说明缺少明确授权，等待涛哥指令，不要绕开闸门（例如改用其他工具写入）。
