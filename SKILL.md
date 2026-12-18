---
name: gacc-github
description: 让 WorkBuddy / 豆包通过自有令牌直连 GitHub 私有仓库（REST API），以 Issue 为通信载体，与其他 AI 智能体联合办公。当任务需要读写私有仓库的 Issue 与评论、与其他 AI 智能体在 Issue 中协作、回执成果或同步状态时使用；通过 --owner / --repo 指向目标仓库。尤其适用于官方 GitHub 连接器读不到私有仓库（返回 404）的场景。
agent_created: true
---

# GitHub 私有仓库 Issue 直连（gacc-github）

仓库名 workbuddy_doubao_github，Skill name 为 gacc-github，安装文件夹建议同名 gacc-github（文件夹名与 name 是否必须一致未经逐客户端实测，不识别时先查此项）。

## 安装目录
- WorkBuddy：`~/.workbuddy/skills/gacc-github/`
- 豆包：本地客户端 skills 目录（建议 `~/.doubao/skills/gacc-github/`，未经实测，以客户端设置为准；云电脑无凭据管理器不可用，关机不跑）
- 完整安装/PAT/凭据步骤见 README.md。凭据目标名 `gacc-github-pat`（字面量，与脚本 CRED_TARGET 一致，改名两处同步）。
- Contents 权限不必开：脚本只调 issues 端点。Issues Read and write + Metadata Read-only 即可。

## 核心规则（不可绕过）
1. 读操作默认可做：`me` / `list-issues` / `get-issue` / `list-comments` 直接执行。
2. 写操作必须显式授权：`create-comment` / `create-issue` / `close-issue` / `add-labels` 只有使用者明确动词授权时才加 `--authorized <授权人标识>`（放在子命令之后）；AI 严禁代填。脚本顶部 `AUTHORIZED_USER` 未改占位符时写命令直接拒绝。
3. 令牌不落盘、不回显、不进聊天；从 Windows 凭据管理器读取。

## 用法
```bash
python <skill安装目录>/scripts/gacc_github.py --owner <your-github-username> --repo <control-center-repo> me
python ... --owner <your-github-username> --repo <control-center-repo> list-issues --state open --limit 30
python ... --owner <your-github-username> --repo <control-center-repo> create-comment 1 --body-file reply.md --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> create-issue --title "标题" --body-file body.md --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> close-issue 1 --authorized <your-authorized-user>
```
验证：先跑 `me` 返回 ok 与 login 即通；空仓 list-issues count 0 也算通。
回执署名头：`【<员工名>｜<任务ID>｜<状态>】`，一事一帖。

## 失败处理
- 401 令牌失效/编码问题；403 权限不足/待批准/限流；404 仓名错或令牌未勾该仓；422 参数不合法（如标签不存在）。不要反复重试，不要绕闸门。
