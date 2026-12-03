#!/usr/bin/env python3
"""gh_push.py — publish the sunset-gp repo to GitHub with the git data API.

Uses the registered custom.github connection (same credential helper as the
connector's github_api.py); the token value is never printed or stored.
Creates the repo if missing, uploads every file as one commit, sets the
About (description/homepage/topics), and prints the repo URL + commit SHA.

Usage:
  python3 tools/gh_push.py <owner> <repo> <message>
"""
import base64
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

BASE = "https://api.github.com"
CONNECTION = "custom.github"
ALLOWED = ["api.github.com"]
ROOT = Path(__file__).resolve().parent.parent

EXCLUDE_DIRS = {"node_modules", ".venv", ".git", "out", "__pycache__"}
EXCLUDE_FILES = {"track-points.json", ".DS_Store"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def request(method, path, body=None):
    url = BASE + "/" + path.lstrip("/")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    add_surrogate_to_request(req, CONNECTION, allowed_hosts=ALLOWED)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=60) as resp:
            return read_json_response(resp)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {detail[:400]}")


def collect_files():
    files = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if rel.name in EXCLUDE_FILES:
            continue
        files.append((str(rel), p))
    return files


def main():
    owner, repo, message = sys.argv[1], sys.argv[2], sys.argv[3]
    # Create the repo if it does not exist yet.
    try:
        info = request("GET", f"repos/{owner}/{repo}")
        print(f"repo exists: {info['html_url']} (private={info['private']})")
    except RuntimeError as e:
        if "404" not in str(e):
            raise
        info = request("POST", "user/repos", {
            "name": repo,
            "description": "SUNSET GP: a top-down arcade racer on a coastal sunset circuit — chase the leader, mind the gap.",
            "homepage": "https://make.fun/bounty/best-racing-game-20261202-2000",
            "private": False,
            "has_issues": True,
            "has_projects": False,
            "has_wiki": False,
            "auto_init": False,
        })
        print(f"repo created: {info['html_url']}")

    files = collect_files()
    print(f"uploading {len(files)} files...")
    blobs = []
    for rel, p in files:
        data = p.read_bytes()
        blob = request("POST", f"repos/{owner}/{repo}/git/blobs", {
            "content": base64.b64encode(data).decode(), "encoding": "base64",
        })
        blobs.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    try:
        head = request("GET", f"repos/{owner}/{repo}/git/ref/heads/main")
        parents = [head["object"]["sha"]]
        base_tree = head["object"]["sha"]
    except RuntimeError as e:
        if "404" not in str(e):
            raise
        parents, base_tree = [], None
    tree_body = {"tree": blobs}
    if base_tree:
        tree_body["base_tree"] = base_tree
    tree = request("POST", f"repos/{owner}/{repo}/git/trees", tree_body)
    commit = request("POST", f"repos/{owner}/{repo}/git/commits", {
        "message": message, "tree": tree["sha"], "parents": parents,
    })
    if parents:
        request("PATCH", f"repos/{owner}/{repo}/git/refs/heads/main", {"sha": commit["sha"]})
    else:
        request("POST", f"repos/{owner}/{repo}/git/refs", {"ref": "refs/heads/main", "sha": commit["sha"]})
    print(f"commit: {commit['sha']}")
    print(f"repo: https://github.com/{owner}/{repo}")
    print(f"url: https://github.com/{owner}/{repo}/commit/{commit['sha']}")
    return commit["sha"]


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    main()
