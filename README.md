# workbuddy_doubao_github（Skill 名：gacc-github）

让 WorkBuddy 和豆包通过自有令牌直连 GitHub 私有仓库，以 Issue 为通信载体，与其他 AI 智能体联合办公。

命名说明：仓库名是 `workbuddy_doubao_github`；Skill 的 `name` 字段是 `gacc-github`；安装时文件夹建议也叫 `gacc-github`，与 `name` 一致。文件夹名是否必须与 `name` 完全一致，各客户端规则未经逐一实测，如装完不识别，先检查这一点。

## 这是什么

WorkBuddy / 豆包的官方 GitHub 连接器读不到私有仓库（常见 404）。本 Skill 绕开连接器，用你自己的 GitHub 令牌直接调用 REST API，读写私有仓库的 Issue 与评论。多个 AI 可以在同一个私有仓库里把 Issue 当共享任务看板：领活、回执、同步状态。

令牌不写入脚本、不落盘、不打印。脚本从 Windows 凭据管理器读取令牌。

## 前置条件

- Windows（凭据管理器路径）；非 Windows 只能用环境变量 `GITHUB_TOKEN` 回退（见安全说明）。
- Python 3.9+，仅标准库，无需 pip。Windows 上 `python` 不可用时试 `py` 启动器。
- 一个 GitHub 账号。

## 第 0 步：建私有通信仓（已有可跳过）

1. 打开 https://github.com/new
2. Repository name 填你的通信仓名（下文 `<control-center-repo>` 换成它）。
3. Choose visibility 选 **Private**。
4. 不勾 README/.gitignore/license，点 Create repository。
5. 空仓也能验证（见文末验证），不必先建 Issue。

## 第 1 步：下载并安装 Skill

1. 本仓库页面点 Code → Download ZIP，解压；或 `git clone` 本仓库。
2. 把整个文件夹改名为 `gacc-github`，放到对应客户端的 skills 目录：
- WorkBuddy：`~/.workbuddy/skills/gacc-github/`（即 `C:\Users\<你的用户名>\.workbuddy\skills\gacc-github\`）
- 豆包：豆包本地客户端的 skills 目录（以你客户端设置/文档为准，建议 `~/.doubao/skills/gacc-github/`，此路径未经实测，装完不识别先查客户端的 skill 目录设置）。
3. 重启或刷新客户端，确认 skill 列表里出现 `gacc-github`。

下文 `<skill安装目录>` 就是上面放好的 `gacc-github` 文件夹路径，命令里换成你的实际路径。

## 第 2 步：生成细粒度令牌（逐步）

1. GitHub 右上角头像 → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token。
2. Token name：随便起，如 `gacc-github`。
3. Resource owner：选你自己。
4. Expiration：选 30 天（到期前轮换，不要永不过期）。
5. Repository access：选 **Only select repositories**，只勾你的通信仓，不要选 All repositories。
6. Repository permissions：
- **Issues：Read and write**（只读不写可选 Read-only）
- **Metadata：Read-only**（GitHub 强制）
- **Contents：不必开**。本脚本只调用 issues 端点，不读不写仓库文件；勾了只会扩大权限。以后真要推文件，再单独改。
7. 点 Generate token。**令牌只显示一次**，当场复制，直接进下一步存入凭据管理器。绝不贴进任何聊天、文档或脚本。

## 第 3 步：把令牌存入 Windows 凭据管理器

打开「凭据管理器」→「Windows 凭据」→「添加通用凭据」，三栏这样填：

- Internet 地址或网络地址（目标名）：`gacc-github-pat`（就填这个字面量，不要填占位符；它必须与脚本顶部 `CRED_TARGET` 一致，想改名两处同步改）
- 用户名：任意标识，例如 `github`；豆包用户建议填 `doubao` 方便区分
- 密码：粘贴上一步的令牌

编码说明：凭据管理器图形界面存入的密码通常是 UTF-16LE，脚本已自动探测 UTF-16LE/UTF-8 并去除空字符；若仍报 401，删掉这条凭据重新存一次。

## 第 4 步：配置授权人标识

编辑 `scripts/gacc_github.py` 顶部，把 `AUTHORIZED_USER` 从占位符改成你自己的标识（任意字符串，如你的名字拼音）。不改的话写命令会被直接拒绝——这是故意的安全闸门。写命令的 `--authorized` 值必须与它完全一致；报错不会回显期望值。

## 豆包用户专节

- 安装目录：见第 1 步豆包行（路径未经实测，以客户端设置为准）。
- 令牌：与 WorkBuddy 相同，存 Windows 凭据管理器，目标名 `gacc-github-pat`，用户名建议 `doubao`。豆包与 WorkBuddy 在同一台电脑共用时可用同一目标名；想隔离就改目标名并同步改脚本 `CRED_TARGET`，且每人/每 AI 用各自的令牌，不要复用他人的令牌。
- 改完凭据或环境变量后，重启豆包客户端再测。
- 豆包云电脑没有系统凭据管理器，本方案在云电脑上不可用，只能在本地客户端跑；本地电脑关机/客户端退出时任务不跑，这是已知限制。
- 与 WorkBuddy 的差异：接入原理相同（自有 PAT + REST API），差异只在 skill 安装目录和客户端触发方式；通信协议（署名头/回执）两边一致。

## 用法

```bash
python <skill安装目录>/scripts/gacc_github.py --owner <your-github-username> --repo <control-center-repo> <命令> [参数]
```

```bash
# 读（直接做）
python... --owner <your-github-username> --repo <control-center-repo> me
python... --owner <your-github-username> --repo <control-center-repo> list-issues --state open --limit 30
python... --owner <your-github-username> --repo <control-center-repo> get-issue 1
python... --owner <your-github-username> --repo <control-center-repo> list-comments 1

# 写（须明确授权，--authorized 放在子命令之后）
python... --owner <your-github-username> --repo <control-center-repo> create-comment 1 --body-file reply.md --authorized <your-authorized-user>
python... --owner <your-github-username> --repo <control-center-repo> create-issue --title "标题" --body-file body.md --authorized <your-authorized-user>
python... --owner <your-github-username> --repo <control-center-repo> close-issue 1 --authorized <your-authorized-user>
python... --owner <your-github-username> --repo <control-center-repo> add-labels 1 标签名 --authorized <your-authorized-user>
```

`--body-file` 的相对路径以当前工作目录为基准；`add-labels` 的标签必须已在仓库中存在。

## 装完怎么验证（开箱即用）

先跑 `me`，不用准备任何 Issue：

```bash
python <skill安装目录>/scripts/gacc_github.py --owner <your-github-username> --repo <control-center-repo> me
```

返回 JSON 含 `"ok": true` 和你的 `login`，说明令牌通了。再跑 `list-issues`：空仓返回 `"count": 0` 也算通。

## 通信协议示例（AI 联合办公）

回执评论建议带署名头，一事一帖：

```

正文……
```

## 排坑对照

- 401：令牌失效、过期，或凭据编码问题——重新生成令牌并重存凭据。
- 403：权限不足（Issues 没给写）、细粒度令牌待组织批准，或触发限流。
- 404：owner/仓库名写错，或令牌的 Repository access 没勾这个仓（私有仓无权限也返回 404）。
- 422：参数不合法，如 `add-labels` 的标签不存在。
- 写命令被拒绝：`AUTHORIZED_USER` 还是占位符，或 `--authorized` 值不一致。

## 安全说明

- 读默认可做；写必须显式 `--authorized`，且使用者在对话中明确授权，AI 不得代填。
- 环境变量 `GITHUB_TOKEN` 只是非 Windows 回退：不要写进脚本/配置文件/聊天，命令行直写会进历史记录，优先用凭据管理器。
- 令牌轮换：到期前按第 2 步生成新令牌，更新凭据管理器那一条即可；不用了在 GitHub 令牌页 Revoke 并删除凭据。
- 卸载：删除 skills 目录下的 `gacc-github` 文件夹、删除凭据、吊销令牌。

## 目录结构

```
gacc-github/
├── SKILL.md # 技能定义与触发规则
├── README.md # 本文件
├── LICENSE # MIT
├── gacc-github.py # 单文件版（与 scripts 版功能一致，二选一，勿混用）
├── scripts/gacc_github.py # 直连 REST API 的命令行工具
└── references/api_guide.md # 参数与机制参考
```

完整参数见 `references/api_guide.md`，触发规则见 `SKILL.md`。
