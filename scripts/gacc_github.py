#!/usr/bin/env python3
"""GACC 通信中心 GitHub 直连工具。

绕过官方 MCP 连接器，使用涛哥自己的 PAT 直连 GitHub REST API。
凭证从 ~/.workbuddy/mcp.json 读取，绝不写入本脚本、绝不打印到输出。

安全模型：
  - 读命令（me/list-issues/get-issue/list-comments）默认可执行。
  - 写命令（create-comment/create-issue/close-issue/add-labels）必须显式
    传入 --authorized taoge，表示涛哥在对话中已用明确动词授权。
    AI 不得自行推断或代填该参数。

仅使用 Python 标准库，无需 pip 安装依赖。
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://api.github.com"
DEFAULT_OWNER = "hthxdf"
DEFAULT_REPO = "goodman-ai-control-center"
MCP_CONFIG = os.path.expanduser("~/.workbuddy/mcp.json")

WRITE_COMMANDS = {"create-comment", "create-issue", "close-issue", "add-labels"}


def fail(msg, code=2):
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False), file=sys.stdout)
    sys.exit(code)


def load_token():
    """从 mcp.json 读取 GitHub PAT。token 只在内存中使用，不打印。"""
    try:
        with open(MCP_CONFIG, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
    except FileNotFoundError:
        fail("找不到凭证配置文件: %s" % MCP_CONFIG)
    except json.JSONDecodeError as exc:
        fail("凭证配置文件不是合法 JSON: %s" % exc)

    try:
        auth = cfg["mcpServers"]["github"]["headers"]["Authorization"]
    except (KeyError, TypeError):
        fail("凭证配置中缺少 mcpServers.github.headers.Authorization")

    token = auth.split(" ", 1)[-1].strip() if auth else ""
    if not token:
        fail("PAT 为空，请检查 mcp.json")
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
    p = argparse.ArgumentParser(description="GACC 通信中心 GitHub 直连工具（自有 PAT）")
    p.add_argument("--owner", default=DEFAULT_OWNER, help="仓库所有者，默认 hthxdf")
    p.add_argument("--repo", default=DEFAULT_REPO, help="仓库名，默认 goodman-ai-control-center")
    p.add_argument(
        "--authorized",
        default=None,
        metavar="WHO",
        help="写命令专用：声明授权人。仅接受 taoge，表示涛哥已明确授权本次写入。",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("me", help="查看当前 PAT 对应的 GitHub 身份")

    li = sub.add_parser("list-issues", help="列出 Issue")
    li.add_argument("--state", default="open", choices=["open", "closed", "all"])
    li.add_argument("--limit", type=int, default=30)
    li.add_argument("--since", default=None, help="ISO8601 时间，取此时间后更新的 Issue")

    gi = sub.add_parser("get-issue", help="读取单个 Issue（含正文）")
    gi.add_argument("number", type=int)

    lc = sub.add_parser("list-comments", help="列出某 Issue 的评论")
    lc.add_argument("number", type=int)
    lc.add_argument("--limit", type=int, default=100)

    cc = sub.add_parser("create-comment", help="向 Issue 发评论（需 --authorized taoge）")
    cc.add_argument("number", type=int)
    cc.add_argument("--body", default=None)
    cc.add_argument("--body-stdin", action="store_true")
    cc.add_argument("--body-file", default=None)

    ci = sub.add_parser("create-issue", help="新建 Issue（需 --authorized taoge）")
    ci.add_argument("--title", required=True)
    ci.add_argument("--body", default=None)
    ci.add_argument("--body-stdin", action="store_true")
    ci.add_argument("--body-file", default=None)
    ci.add_argument("--labels", nargs="*", default=None)

    cl = sub.add_parser("close-issue", help="关闭 Issue（需 --authorized taoge）")
    cl.add_argument("number", type=int)

    al = sub.add_parser("add-labels", help="给 Issue 加标签（需 --authorized taoge）")
    al.add_argument("number", type=int)
    al.add_argument("labels", nargs="+")

    return p


def main():
    args = build_parser().parse_args()

    # 写操作硬闸门：没有显式授权声明，直接拒绝，不发起任何网络请求。
    if args.cmd in WRITE_COMMANDS:
        if args.authorized != "taoge":
            fail(
                "拒绝执行写操作：写命令必须显式传入 --authorized taoge，"
                "表示涛哥已用明确动词授权本次操作。AI 不得自行推断或代填该参数。"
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
