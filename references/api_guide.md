# GitHub 私有仓库直连工具参考

## 凭证机制

- 来源：Windows 凭据管理器中的通用凭据，目标名由脚本顶部 `CRED_TARGET` 指定（默认 `gacc-github-pat`）。
- 脚本通过 `CredReadW` 读取令牌，仅在内存中使用，不落盘、不打印、不写入任何配置文件。
- 非 Windows 环境回退读取环境变量 `GITHUB_TOKEN`（不写入文件）。
- 更换令牌只需更新凭据管理器里的那一条记录，Skill 无需改动。

## 命令参数

所有命令通用必填参数：
- `--owner`：仓库所有者，例如 `<your-github-username>`
- `--repo`：仓库名，例如 `<control-center-repo>`
- `--authorized WHO`：写命令专用，值必须与脚本顶部 `AUTHORIZED_USER` 一致

### 读命令（无需授权）

| 命令 | 参数 | 说明 |
|------|------|------|
| `me` | 无 | 返回当前令牌的 login / name |
| `list-issues` | `--state open\|closed\|all`（默认 open）、`--limit N`（默认 30）、`--since ISO8601` | 按更新时间倒序列出 Issue，返回 number/title/state/updated_at/comments |
| `get-issue N` | Issue 编号 | 返回正文、标签、评论数 |
| `list-comments N` | Issue 编号、`--limit N`（默认 100） | 返回评论 id/用户/时间/正文 |

### 写命令（必须 `--authorized <授权人标识>`）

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
其值不等于脚本顶部 `AUTHORIZED_USER` 时直接输出拒绝信息并退出。此闸门的意义在于把「对外写入需使用者明确授权」这条规则固化到代码里，而不是依赖 AI 自觉遵守说明文档。
使用者安装后应把 `AUTHORIZED_USER` 改为自己的标识，并确保写命令传入的值与之完全一致。

## 最小权限建议

- 令牌类型：细粒度个人访问令牌（Fine-grained PAT）
- Repository access：只勾选目标仓库，不选 All repositories
- Repository permissions：Contents / Issues 按需给只读或读写，Metadata 只读
- 过期日：设置明确日期，避免永不过期
