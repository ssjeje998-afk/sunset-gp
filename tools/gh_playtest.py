#!/usr/bin/env python3
"""gh_playtest.py — publish the playable game into the shared test repo
ssjeje998-afk/starforge-playtest under a subfolder (e.g. racing/), via the
git data API with the custom.github credential. Never touches the
submission repo.

Usage: python3 tools/gh_playtest.py <subfolder> <message>
"""
import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gh_push import request

OWNER = "ssjeje998-afk"
REPO = "starforge-playtest"
ROOT = Path(__file__).resolve().parent.parent / "game"


def main():
    subfolder, message = sys.argv[1].strip("/"), sys.argv[2]
    head = request("GET", f"repos/{OWNER}/{REPO}/git/ref/heads/main")
    base_sha = head["object"]["sha"]
    blobs = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = f"{subfolder}/{p.relative_to(ROOT)}"
        blob = request("POST", f"repos/{OWNER}/{REPO}/git/blobs", {
            "content": base64.b64encode(p.read_bytes()).decode(), "encoding": "base64",
        })
        blobs.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    tree = request("POST", f"repos/{OWNER}/{REPO}/git/trees", {"base_tree": base_sha, "tree": blobs})
    commit = request("POST", f"repos/{OWNER}/{REPO}/git/commits", {
        "message": message, "tree": tree["sha"], "parents": [base_sha],
    })
    request("PATCH", f"repos/{OWNER}/{REPO}/git/refs/heads/main", {"sha": commit["sha"]})
    print(f"playtest commit: {commit['sha']}")
    print(f"playtest URL (after Pages rebuild, ~1-2 min): https://{OWNER}.github.io/{REPO}/{subfolder}/")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    main()
