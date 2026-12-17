# GACC GitHub 直连工具参考

## 凭证机制

- 来源：`~/.workbuddy/mcp.json` → `mcpServers.github.headers.Authorization`（形如 `Bearer github_pat_...`）
- 脚本读取后剥离 `Bearer ` 前缀，仅在内存中使用，不落盘、不打印。
- 若需更换 PAT，只改 mcp.json 即可，skill 无需改动。

## 命令参数

所有命令通用可选参数：
- `--owner`：仓库所有者，默认 `hthxdf`
- `--repo`：仓库名，默认 `goodman-ai-control-center`
- `--authorized WHO`：写命令专用，仅接受 `taoge`

### 读命令（无需授权）

| 命令 | 参数 | 说明 |
|------|------|------|
| `me` | 无 | 返回当前 PAT 的 login / name |
| `list-issues` | `--state open\|closed\|all`（默认 open）、`--limit N`（默认 30）、`--since ISO8601` | 按更新时间倒序列出 Issue，返回 number/title/state/updated_at/comments |
| `get-issue N` | Issue 编号 | 返回正文、标签、评论数 |
| `list-comments N` | Issue 编号、`--limit N`（默认 100） | 返回评论 id/用户/时间/正文 |

### 写命令（必须 `--authorized taoge`）

| 命令 | 参数 | 说明 |
|------|------|------|
| `create-comment N` | Issue 编号 + 正文（三选一：`--body` / `--body-stdin` / `--body-file`） | 发评论，返回 created_id / html_url |
| `create-issue` | `--title` 必填 + 正文 + 可选 `--labels a b` | 新建 Issue |
| `close-issue N` | Issue 编号 | 关闭 Issue |
| `add-labels N L...` | Issue 编号 + 标签列表 | 追加标签 |

正文含中文、换行或特殊字符时，优先用 `--body-file <文件>`：先把正文写入 UTF-8 文本文件再传路径，避免命令行转义问题。

## 输出格式

成功：JSON 对象，含 `"ok": true` 及命令相关字段。
失败：JSON 对象，含 `"ok": false` 与 `"error"` 描述，进程退出码非 0。
HTTP 错误码 3，参数/闸门错误码 2。

## 安全闸门说明

`WRITE_COMMANDS` 集合内的命令在发起任何网络请求之前检查 `--authorized` 参数：
不等于 `taoge` 时直接输出拒绝信息并退出。此闸门的意义在于把「对外写入需涛哥明确授权」这条规则固化到代码里，而不是依赖 AI 自觉遵守说明文档。

## 已验证事实（2026-12-17）

- 该 PAT 直连 `https://api.github.com` 读取私有仓库 `hthxdf/goodman-ai-control-center` 返回 HTTP 200，可正常列出 Issue。
- 官方内置 GitHub 连接器（mcp__github__*）读同一仓库返回 `Could not resolve to a Repository`。
- 官方 GitHub 仓库助手连接器（mcp__github-repo-copilot__*）可读该仓库，但其底层凭证机制对 AI 不可见。
