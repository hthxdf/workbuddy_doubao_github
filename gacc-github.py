# 单文件版：与 scripts/gacc_github.py 功能完全一致，二选一使用，不要两份混用。
#!/usr/bin/env python3
"""GitHub 私有仓库直连工具（自有令牌版）。

绕过官方 MCP 连接器，直接使用使用者自己的 GitHub 令牌调用 REST API，
让 WorkBuddy / 豆包能以 Issue 为通信载体与其他 AI 智能体联合办公。

令牌不写入本脚本、不落盘、不打印到输出。脚本从 Windows 凭据管理器读取令牌，
凭据目标名见下方 CRED_TARGET。仅使用 Python 标准库，无需 pip 安装依赖。

安全模型：
  - 读命令（me/list-issues/get-issue/list-comments）默认可执行。
  - 写命令（create-comment/create-issue/close-issue/add-labels）必须显式
    传入 --authorized <授权人标识>，且该值必须与脚本顶部 AUTHORIZED_USER
    一致。使用者安装后应把 AUTHORIZED_USER 改成自己的授权人标识。
    AI 不得自行推断或代填该参数。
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
                raw = ctypes.string_at(blob, size) if blob and size else b""
                # 凭据管理器图形界面存入通常为 UTF-16LE，cmdkey/脚本存入多为 UTF-8，自动探测
                if b"\x00" in raw:
                    token = raw.decode("utf-16-le", "replace").strip("\x00").strip()
                else:
                    token = raw.decode("utf-8", "replace").strip()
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
        hint = {401: "（令牌失效或凭据编码问题，重新存一次令牌）",
                403: "（权限不足/细粒度令牌待批准/触发限流）",
                404: "（仓库名或 owner 不对，或令牌未勾选该仓库）",
                422: "（参数不合法，如标签不存在）"}.get(exc.code, "")
        fail("GitHub API HTTP %d: %s%s" % (exc.code, detail, hint), code=3)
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

    for _wp in (cc, ci, cl, al):
        _wp.add_argument("--authorized", default=None, metavar="WHO",
                         help="写命令专用：声明授权人，值必须与脚本中 AUTHORIZED_USER 一致。")
    return p


def main():
    args = build_parser().parse_args()

    # 写操作硬闸门：没有显式授权声明，直接拒绝，不发起任何网络请求。
    if args.cmd in WRITE_COMMANDS:
        if not AUTHORIZED_USER or AUTHORIZED_USER.startswith("<"):
            fail("拒绝执行写操作：脚本顶部 AUTHORIZED_USER 仍为占位符，请先改成你自己的授权人标识。")
        if getattr(args, "authorized", None) != AUTHORIZED_USER:
            fail("拒绝执行写操作：写命令必须显式传入 --authorized <你的授权人标识>，"
                 "表示使用者已明确授权本次操作。AI 不得自行推断或代填该参数。")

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
        params = {"state": args.state, "per_page": min(max(args.limit,1),100), "sort": "updated"}
        if args.since:
            params["since"] = args.since
        issues = api("GET", repo_path + "/issues", token, params=params)
        issues = [i for i in issues if "pull_request" not in i]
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
                       params={"per_page": min(max(args.limit,1),100)})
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
