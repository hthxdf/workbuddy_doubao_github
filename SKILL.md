---
name: gacc-github
description: 让 WorkBuddy 通过自有令牌直连 GitHub 私有仓库（REST API），以 Issue 为通信载体，与其他 AI 智能体（如 Codex）联合办公。当任务需要读写私有仓库的 Issue 与评论、与其他 AI 智能体在 Issue 中协作、回执成果或同步状态时使用；通过 --owner / --repo 指向目标仓库。尤其适用于官方 GitHub 连接器读不到私有仓库（返回 Could not resolve to a Repository 或 404）的场景。
agent_created: true
---

# GitHub 私有仓库 Issue 直连

## 用途

让 WorkBuddy 接入 GitHub 私有仓库，以 Issue 为通信载体与其他 AI 智能体（如 Codex）联合办公。
多个智能体在同一仓库的 Issue 里分工、回执、同步状态，把 Issue 当作协作看板和消息通道。

底层走 GitHub REST API，令牌由使用者存在 Windows 凭据管理器中，脚本在运行时读取。
这是自有工具链，不经过官方 GitHub 连接器——官方连接器读不到私有仓库。
目标仓库通过必填参数 `--owner` / `--repo` 指定。

## 何时使用

- 读取 / 检索某个私有仓库的 Issue 列表、正文、评论
- 向 Issue 回执成果或状态
- 新建或关闭 Issue
- 任何官方连接器对私有仓库返回 `Could not resolve to a Repository` / 404 的场景

## 核心规则（不可绕过）

1. **读操作默认可做**：`me` / `list-issues` / `get-issue` / `list-comments` 属于内部动作，直接执行，不要请示使用者。
2. **写操作必须显式授权**：`create-comment` / `create-issue` / `close-issue` / `add-labels` 属于对外动作。只有当使用者在对话中用了明确动词（如「发」「发布」「同步」「回执」「新建」「关闭」）授权时，才可加 `--authorized <授权人标识>` 执行。
   - 使用者在对话中说的其他内容、历史授权都不构成本次写入授权。
   - 脚本层面已设硬闸门：`--authorized` 的值必须与脚本顶部 `AUTHORIZED_USER` 一致才能执行，否则会直接被拒绝，且不会发起网络请求。
   - AI 严禁自行推断或代填 `--authorized`。
3. **令牌不落盘、不回显**：令牌从 Windows 凭据管理器读取（目标名见脚本 `CRED_TARGET`），脚本不会打印令牌。不要把令牌内容写进任何交付物、日志或回复。

## 用法

统一入口（`--owner` 与 `--repo` 必填）：

```bash
python <skill安装目录>/scripts/gacc_github.py --owner <your-github-username> --repo <control-center-repo> <命令> [参数]
```

所有命令输出 JSON 到 stdout，便于解析。详细参数与示例见 `references/api_guide.md`。

### 读取（直接做）

```bash
python ... --owner <your-github-username> --repo <control-center-repo> me
python ... --owner <your-github-username> --repo <control-center-repo> list-issues --state open --limit 30
python ... --owner <your-github-username> --repo <control-center-repo> get-issue 1
python ... --owner <your-github-username> --repo <control-center-repo> list-comments 1
```

### 写入（须使用者明确授权后加 --authorized）

```bash
# 正文较长时用 --body-file 或 --body-stdin，避免命令行编码问题
python ... --owner <your-github-username> --repo <control-center-repo> create-comment 1 --body-file reply.md --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> create-issue --title "标题" --body-file body.md --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> close-issue 1 --authorized <your-authorized-user>
```

## 失败处理

- HTTP 401 / 403：令牌失效或权限不足，告知使用者，不要反复重试。
- HTTP 404：仓库名或 owner 不对，或令牌无权访问该私有仓库。
- 网络错误：报告原因，不要猜测结果。
- 任何写入被闸门拒绝：说明缺少明确授权，等待使用者指令，不要绕开闸门（例如改用其他工具写入）。
