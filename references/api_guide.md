# GitHub 私有仓库直连工具参考

## 凭证机制
- Windows 凭据管理器通用凭据，目标名 `gacc-github-pat`（与脚本 `CRED_TARGET` 一致，改名两处同步；不要把占位符当字面量填）。
- 图形界面存入通常 UTF-16LE，脚本自动探测 UTF-16LE/UTF-8；401 时删凭据重存。
- 非 Windows 回退环境变量 `GITHUB_TOKEN`：勿写进脚本/配置/聊天，命令行直写进历史记录。
- 豆包与 WorkBuddy 原理相同，差异在 skill 安装目录与触发方式；豆包云电脑无凭据管理器不可用，本地关机不跑。

## 命令参数
通用必填：`--owner <your-github-username>`、`--repo <control-center-repo>`（子命令之前）。
写命令专用：`--authorized WHO`（子命令之后），值须与脚本 `AUTHORIZED_USER` 一致；占位符未改时写命令拒绝，报错不回显期望值。

### 读命令
| 命令 | 参数 | 说明 |
|------|------|------|
| `me` | 无 | 返回 login/name，装完先跑它验证 |
| `list-issues` | `--state open\|closed\|all`、`--limit N`（上限100）、`--since ISO8601` | 已过滤 PR |
| `get-issue N` | 编号 | 正文/标签/评论数 |
| `list-comments N` | 编号、`--limit N` | 评论列表 |

### 写命令（--authorized 在子命令之后）
```bash
python ... --owner <your-github-username> --repo <control-center-repo> create-comment 1 --body-file reply.md --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> create-issue --title "标题" --body-file body.md --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> close-issue 1 --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> add-labels 1 标签名 --authorized <your-authorized-user>
```
`--body-file` 相对路径以当前工作目录为基准；标签须已存在。

## 最小权限
细粒度 PAT，只勾通信仓；Issues Read and write，Metadata Read-only，**Contents 不必开**（脚本只调 issues 端点）；30 天过期轮换。

## 错误对照
401 令牌失效/编码；403 权限不足/待批准/限流；404 仓名错或令牌未勾该仓；422 参数不合法。
