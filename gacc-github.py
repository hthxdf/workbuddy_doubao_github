#!/usr/bin/env python3
"""
gacc-github —— 单文件版：脚本 + 配置方法合在一起，拿到这一个文件即可使用。

【这是什么】
让 WorkBuddy 通过自有令牌直连 GitHub 私有仓库，以 Issue 为通信载体，与其他 AI
智能体（如 Codex）联合办公。官方 GitHub 连接器读不到私有仓库（常见报错
Could not resolve to a Repository 或 404），本工具绕开它，用使用者自己的令牌
直接调用 REST API，读写私有仓库的 Issue 与评论。多个智能体可在同一仓库把 Issue
当作共享任务看板和消息通道，实现分工、回执与进度同步。

令牌不写入本文件、不落盘、不打印。仅用 Python 标准库，无需 pip 安装依赖。

【给谁用】
- 需要在 GitHub 私有仓库里用 Issue 与其他 AI 智能体协作的人
- 官方连接器无法覆盖私有仓库、需自有令牌直连的场景
- 希望把「对外写入必须经过明确授权」固化进工具代码的人

【安装与最小权限配置】
1. 生成细粒度令牌
   GitHub → Settings → Developer settings → Fine-grained personal access tokens 新建。
   - Repository access：只勾选目标仓库，不要选 All repositories
   - Repository permissions：
       Contents：Read-only 或 Read and write（要推送文件才需要写）
       Issues：Read-only 或 Read and write（要发评论/建 Issue 才需要写）
       Metadata：Read-only（GitHub 强制）
   - Expiration：设置明确过期日，不要永不过期

2. 把令牌存入 Windows 凭据管理器
   打开「凭据管理器」→「Windows 凭据」→「添加通用凭据」：
   - 目标名：<credential-target>（与下方 CRED_TARGET 一致；改了要同步改这里）
   - 用户名：任意标识，例如 github
   - 密码：粘贴上一步生成的令牌
   令牌只存在系统凭据管理器里，不写进任何文件。非 Windows 环境可用环境变量
   GITHUB_TOKEN 临时提供（同样不要写入文件）。

3. 改本文件顶部常量
   - AUTHORIZED_USER：改成你自己的授权人标识。写命令的 --authorized 值必须与之一致。
   - CRED_TARGET：若第 2 步改了凭据目标名，这里同步改。

【用法】
统一入口（--owner 与 --repo 均必填）：
    python gacc-github.py --owner <your-github-username> --repo <control-center-repo> <命令> [参数]

读（直接做）：
    python ... me
    python ... list-issues --state open --limit 30
    python ... get-issue 1
    python ... list-comments 1

写（须使用者明确授权后加 --authorized）：
    python ... create-comment 1 --body-file reply.md --authorized <your-authorized-user>
    python ... create-issue --title "标题" --body-file body.md --authorized <your-authorized-user>
    python ... close-issue 1 --authorized <your-authorized-user>
    python ... add-labels 1 bug --authorized <your-authorized-user>
  正文含中文、换行或特殊字符时，优先用 --body-file（UTF-8 文本文件），避免命令行转义问题。

【命令参数速查】
通用必填：--owner（仓库所有者）、--repo（仓库名）
写命令专用：--authorized WHO（值必须与 AUTHORIZED_USER 一致）
  读命令：
    me                          当前令牌的 login / name
    list-issues                 --state open|closed|all（默认 open）、--limit N（默认 30）、--since ISO8601
    get-issue N                 单个 Issue 的正文、标签、评论数
    list-comments N             --limit N（默认 100），评论 id/用户/时间/正文
  写命令（均需 --authorized）：
    create-comment N            正文三选一：--body / --body-stdin / --body-file
    create-issue                --title 必填 + 正文 + 可选 --labels a b
    close-issue N               关闭 Issue
    add-labels N L...           追加标签

【输出格式】
成功：JSON 对象，含 "ok": true 及命令相关字段。
失败：JSON 对象，含 "ok": false 与 "error" 描述，进程退出码非 0。
HTTP 错误码 3，参数/闸门错误码 2。

【装完怎么验证】
1. 在 GitHub 网页打开目标仓库某个已知 Issue，记下标题原文。
2. 运行：python ... get-issue <已知Issue编号>
3. 返回 JSON 的 title 字段应与网页端标题逐字一致。一致即令牌、权限、--owner/--repo 均正确。
4. 若返回 "ok": false，按 error 字段排查。

【安全设计】
- 读命令（me/list-issues/get-issue/list-comments）默认可执行。
- 写命令（create-comment/create-issue/close-issue/add-labels）必须显式带 --authorized
  <授权人标识>，否则在发起任何网络请求前直接拒绝。AI 不得自行推断或代填该参数。
- 令牌从 Windows 凭据管理器读取，只在内存中使用，不落盘、不打印、不写日志。
- 闸门在代码里硬实现，不依赖 AI 自觉遵守文档。

安全模型小结：读默认可做，写必须显式授权，令牌不落盘不回显。
"""

import argparse
import ctypes
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from ctypes import wintypes

API_BASE = "https://api.github.com"

# ---- 安装后需要按实际情况修改的配置 ----
# 令牌在 Windows 凭据管理器中的目标名（通用凭据）
CRED_TARGET = "gacc-github-pat"
# 写操作授权人标识。改成你自己的标识；--authorized 的值必须与之完全一致。
AUTHORIZED_USER = "<your-authorized-user>"
# ----------------------------------------

WRITE_COMMANDS = {"create-comment", "create-issue", "close-issue", "add-labels"}


def fail(msg, code=2):
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False), file=sys.stdout)
    sys.exit(code)


class _CREDENTIALW(ctypes.Structure):
    """Windows CREDENTIALW 结构（用于 CredReadW）。"""
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def load_token():
    """从 Windows 凭据管理器读取令牌；令牌只在内存中使用，不打印。

    优先读凭据管理器；若不可用，回退读取环境变量 GITHUB_TOKEN
    （该回退无需写入任何配置文件）。令牌值绝不写入仓库或日志。
    """
    if os.name != "nt":
        token = os.environ.get("GITHUB_TOKEN", "")
        if not token:
            fail("非 Windows 环境：请通过环境变量 GITHUB_TOKEN 提供令牌（不要写入文件）。")
        return token

    try:
        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
        advapi32.CredReadW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(_CREDENTIALW)),
        ]
        advapi32.CredReadW.restype = wintypes.BOOL
        advapi32.CredFree.argtypes = [ctypes.c_void_p]
        advapi32.CredFree.restype = None

        pcred = ctypes.POINTER(_CREDENTIALW)()
        # CRED_TYPE_GENERIC = 1
        ok = advapi32.CredReadW(CRED_TARGET, 1, 0, ctypes.byref(pcred))
        if ok and pcred:
            try:
                size = pcred.contents.CredentialBlobSize
                blob = pcred.contents.CredentialBlob
                token = ctypes.string_at(blob, size).decode("utf-8") if blob and size else ""
            finally:
                advapi32.CredFree(pcred)
            if token:
                return token
    except Exception:
        pass

    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        fail(
            "无法读取令牌：请在 Windows 凭据管理器中添加通用凭据（目标名 %s），"
            "或临时通过环境变量 GITHUB_TOKEN 提供（不要写入文件）。" % CRED_TARGET
        )
    return token


def api(method, path, token, payload=None, params=None):
    """发起一次 GitHub REST API 请求，返回解析后的 JSON。"""
    url = API_BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = None
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "gacc-github-skill/1.0",
    }
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        try:
            detail = json.loads(body).get("message", body)
        except (ValueError, AttributeError):
            detail = body
        fail("GitHub API HTTP %d: %s" % (exc.code, detail), code=3)
    except urllib.error.URLError as exc:
        fail("网络请求失败: %s" % exc.reason, code=3)


def read_body(args):
    """从 --body / --body-stdin / --body-file 取正文。"""
    if getattr(args, "body_stdin", False):
        return sys.stdin.read()
    if getattr(args, "body_file", None):
        try:
            with open(args.body_file, "r", encoding="utf-8") as fh:
                return fh.read()
        except OSError as exc:
            fail("读取正文文件失败: %s" % exc)
    return getattr(args, "body", None)


def build_parser():
    p = argparse.ArgumentParser(description="GitHub 私有仓库直连工具（自有令牌）")
    p.add_argument("--owner", required=True, help="仓库所有者，例如 <your-github-username>")
    p.add_argument("--repo", required=True, help="仓库名，例如 <control-center-repo>")
    p.add_argument(
        "--authorized",
        default=None,
        metavar="WHO",
        help="写命令专用：声明授权人，值必须与脚本中 AUTHORIZED_USER 一致。",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("me", help="查看当前令牌对应的 GitHub 身份")

    li = sub.add_parser("list-issues", help="列出 Issue")
    li.add_argument("--state", default="open", choices=["open", "closed", "all"])
    li.add_argument("--limit", type=int, default=30)
    li.add_argument("--since", default=None, help="ISO8601 时间，取此时间后更新的 Issue")

    gi = sub.add_parser("get-issue", help="读取单个 Issue（含正文）")
    gi.add_argument("number", type=int)

    lc = sub.add_parser("list-comments", help="列出某 Issue 的评论")
    lc.add_argument("number", type=int)
    lc.add_argument("--limit", type=int, default=100)

    cc = sub.add_parser("create-comment", help="向 Issue 发评论（需 --authorized）")
    cc.add_argument("number", type=int)
    cc.add_argument("--body", default=None)
    cc.add_argument("--body-stdin", action="store_true")
    cc.add_argument("--body-file", default=None)

    ci = sub.add_parser("create-issue", help="新建 Issue（需 --authorized）")
    ci.add_argument("--title", required=True)
    ci.add_argument("--body", default=None)
    ci.add_argument("--body-stdin", action="store_true")
    ci.add_argument("--body-file", default=None)
    ci.add_argument("--labels", nargs="*", default=None)

    cl = sub.add_parser("close-issue", help="关闭 Issue（需 --authorized）")
    cl.add_argument("number", type=int)

    al = sub.add_parser("add-labels", help="给 Issue 加标签（需 --authorized）")
    al.add_argument("number", type=int)
    al.add_argument("labels", nargs="+")

    return p


def main():
    args = build_parser().parse_args()

    # 写操作硬闸门：没有显式授权声明，直接拒绝，不发起任何网络请求。
    if args.cmd in WRITE_COMMANDS:
        if args.authorized != AUTHORIZED_USER:
            fail(
                "拒绝执行写操作：写命令必须显式传入 --authorized %s，"
                "表示使用者已明确授权本次操作。AI 不得自行推断或代填该参数。" % AUTHORIZED_USER
            )

    token = load_token()
    owner, repo = args.owner, args.repo
    repo_path = "/repos/%s/%s" % (owner, repo)
    cmd = args.cmd

    if cmd == "me":
        result = api("GET", "/user", token)
        print(json.dumps({"ok": True, "login": result.get("login"),
                          "name": result.get("name")}, ensure_ascii=False))
        return

    if cmd == "list-issues":
        params = {"state": args.state, "per_page": args.limit, "sort": "updated"}
        if args.since:
            params["since"] = args.since
        issues = api("GET", repo_path + "/issues", token, params=params)
        brief = [{"number": i["number"], "title": i["title"], "state": i["state"],
                  "updated_at": i["updated_at"], "comments": i["comments"]} for i in issues]
        print(json.dumps({"ok": True, "count": len(brief), "issues": brief}, ensure_ascii=False, indent=2))
        return

    if cmd == "get-issue":
        result = api("GET", repo_path + "/issues/%d" % args.number, token)
        print(json.dumps({"ok": True, "number": result.get("number"),
                          "title": result.get("title"), "state": result.get("state"),
                          "body": result.get("body"), "labels": [l["name"] for l in result.get("labels", [])],
                          "comments": result.get("comments")}, ensure_ascii=False, indent=2))
        return

    if cmd == "list-comments":
        comments = api("GET", repo_path + "/issues/%d/comments" % args.number, token,
                       params={"per_page": args.limit})
        brief = [{"id": c["id"], "user": c["user"]["login"],
                  "created_at": c["created_at"], "body": c["body"]} for c in comments]
        print(json.dumps({"ok": True, "count": len(brief), "comments": brief}, ensure_ascii=False, indent=2))
        return

    if cmd == "create-comment":
        body = read_body(args)
        if not body or not body.strip():
            fail("评论正文为空")
        result = api("POST", repo_path + "/issues/%d/comments" % args.number, token,
                     payload={"body": body})
        print(json.dumps({"ok": True, "created_id": result.get("id"),
                          "html_url": result.get("html_url")}, ensure_ascii=False))
        return

    if cmd == "create-issue":
        body = read_body(args) or ""
        payload = {"title": args.title, "body": body}
        if args.labels:
            payload["labels"] = args.labels
        result = api("POST", repo_path + "/issues", token, payload=payload)
        print(json.dumps({"ok": True, "number": result.get("number"),
                          "html_url": result.get("html_url")}, ensure_ascii=False))
        return

    if cmd == "close-issue":
        result = api("PATCH", repo_path + "/issues/%d" % args.number, token,
                     payload={"state": "closed"})
        print(json.dumps({"ok": True, "number": result.get("number"),
                          "state": result.get("state")}, ensure_ascii=False))
        return

    if cmd == "add-labels":
        result = api("POST", repo_path + "/issues/%d/labels" % args.number, token,
                     payload={"labels": args.labels})
        print(json.dumps({"ok": True, "number": args.number,
                          "labels": [l["name"] for l in result]}, ensure_ascii=False))
        return

    fail("未知命令: %s" % cmd)


if __name__ == "__main__":
    main()
