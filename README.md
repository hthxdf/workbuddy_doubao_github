# github-private-issue-bridge

让 WorkBuddy 通过自有令牌直连 GitHub 私有仓库，以 Issue 为通信载体，与其他 AI 智能体（如 Codex）联合办公的 Skill。

## 这是什么

WorkBuddy 官方的 GitHub 连接器读不到私有仓库（常见报错 `Could not resolve to a Repository` 或 404）。本 Skill 绕开官方连接器，用使用者自己的 GitHub 令牌直接调用 REST API，让 WorkBuddy 能读写私有仓库的 Issue 与评论。多个 AI 智能体可以在同一个私有仓库里把 Issue 当作共享的任务看板和消息通道，实现分工、回执与进度同步。

令牌不写入脚本、不落盘、不打印。脚本从 Windows 凭据管理器读取令牌。

## 给谁用

- 需要在 GitHub 私有仓库里用 Issue 与其他 AI 智能体协作的人
- 官方 GitHub 连接器无法覆盖私有仓库、需要自有令牌直连的场景
- 希望把「对外写入必须经过明确授权」固化到工具代码里的人

## 能力

- 列出、读取私有仓库的 Issue 与评论
- 向 Issue 发评论、新建 Issue、关闭 Issue、追加标签
- 通过 `--owner` / `--repo` 参数指向任意令牌有权限的仓库（两者均为必填）

## 安装与最小权限配置

### 1. 生成细粒度令牌

在 GitHub → Settings → Developer settings → Fine-grained personal access tokens 新建令牌，按最小权限原则配置：

- **Repository access**：只勾选目标仓库，不要选「All repositories」
- **Repository permissions**：
  - Contents：按需要选 Read-only 或 Read and write（要推送文件才需要写）
  - Issues：按需要选 Read-only 或 Read and write（要发评论/建 Issue 才需要写）
  - Metadata：Read-only（GitHub 强制）
- **Expiration**：设置一个明确的过期日，不要用永不过期

### 2. 把令牌存入 Windows 凭据管理器

打开「凭据管理器」→「Windows 凭据」→「添加通用凭据」，按如下填写：

- 目标名：`gacc-github-pat`（与脚本顶部 `CRED_TARGET` 一致；改了凭据目标名就要同步改脚本）
- 用户名：任意标识，例如 `github`
- 密码：粘贴上一步生成的令牌

令牌只存在系统凭据管理器里，不写进任何文件。非 Windows 环境可用环境变量 `GITHUB_TOKEN` 临时提供。

### 3. 配置脚本顶部常量

编辑 `scripts/gacc_github.py` 顶部：

- `AUTHORIZED_USER`：改成你自己的授权人标识。写命令的 `--authorized` 值必须与之一致。

## 安全设计

把「对外写入必须经使用者明确授权」固化进代码，而非只写在文档里：

- 读命令（`me` / `list-issues` / `get-issue` / `list-comments`）默认可执行
- 写命令（`create-comment` / `create-issue` / `close-issue` / `add-labels`）必须显式带 `--authorized <你的授权人标识>`，否则在发起任何网络请求前就直接拒绝

## 用法

```bash
python <skill安装目录>/scripts/gacc_github.py --owner <your-github-username> --repo <control-center-repo> <命令> [参数]
```

示例：

```bash
# 读
python ... --owner <your-github-username> --repo <control-center-repo> me
python ... --owner <your-github-username> --repo <control-center-repo> list-issues --state open --limit 30
python ... --owner <your-github-username> --repo <control-center-repo> get-issue 1
python ... --owner <your-github-username> --repo <control-center-repo> list-comments 1

# 写（须明确授权）
python ... --owner <your-github-username> --repo <control-center-repo> create-comment 1 --body-file reply.md --authorized <your-authorized-user>
python ... --owner <your-github-username> --repo <control-center-repo> create-issue --title "标题" --body-file body.md --authorized <your-authorized-user>
```

## 装完怎么验证

用读命令回读一个已知的 Issue，并把它返回的标题逐字与 GitHub 网页端比对，一致即为安装成功。

1. 在 GitHub 网页打开目标仓库的某个已知 Issue，记下它的标题原文。
2. 运行：

```bash
python <skill安装目录>/scripts/gacc_github.py --owner <your-github-username> --repo <control-center-repo> get-issue <已知Issue编号>
```

3. 返回 JSON 里的 `title` 字段应与网页端标题逐字一致。若一致，说明令牌、权限、`--owner` / `--repo` 均配置正确。
4. 意外情况返回的是 JSON，含 `"ok": false` 与 `error` 字段，按错误信息排查即可。

完整参数见 `references/api_guide.md`，触发规则见 `SKILL.md`。

## 目录结构

```
gacc-github/
├── SKILL.md                    # 技能定义与触发规则
├── README.md                   # 本文件
├── scripts/gacc_github.py      # 直连 REST API 的命令行工具
└── references/api_guide.md     # 参数与机制参考
```
