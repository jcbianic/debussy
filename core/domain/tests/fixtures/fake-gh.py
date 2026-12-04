"""A `gh` that plays GitHub for a bare remote (card 331, T3): `fake-gh.py <state> <remote> <args…>`. It knows the three questions a draft's
publication asks (`pr list`, `pr create`, `pr merge --squash`) and keeps its pull requests in `<state>/prs.json`. A merge is a squash of the
branch onto the base, pushed as GitHub pushes (`FAKE_GH_MERGE` lets it through the remote's `pre-receive` hook); a branch that does not
apply is refused as GitHub refuses it: `is not mergeable`."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

state, remote, args = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
file = state / "prs.json"
prs = json.loads(file.read_text()) if file.exists() else []


def option(*names):
    return next((args[args.index(n) + 1] for n in names if n in args), "")


def git(*a, folder):
    return subprocess.run(["git", "-C", str(folder), *a], capture_output=True, text=True, env={**os.environ, "FAKE_GH_MERGE": "1"})


def save():
    state.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(prs))


if args[:2] == ["pr", "list"]:
    found = [{"number": p["number"], "url": p["url"]} for p in prs if p["head"] == option("--head", "-H") and p["state"] == "open"]
    print(json.dumps(found))
elif args[:2] == ["pr", "create"]:
    n = len(prs) + 1
    prs.append(
        {
            "number": n,
            "url": f"https://github.test/acme/produit/pull/{n}",
            "head": option("--head", "-H"),
            "base": option("--base", "-B"),
            "title": option("--title"),
            "state": "open",
        }
    )
    save()
    print(prs[-1]["url"])
elif args[:2] == ["pr", "merge"]:
    pr = next(p for p in prs if args[2] in (str(p["number"]), p["url"]))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "w"
        subprocess.run(["git", "clone", "-q", "--branch", pr["base"], remote, str(work)], check=True, capture_output=True)
        if git("merge", "--squash", f"origin/{pr['head']}", folder=work).returncode != 0:
            print(f"Pull request #{pr['number']} is not mergeable: the merge commit cannot be cleanly created.", file=sys.stderr)
            sys.exit(1)
        git("commit", "-q", "-m", pr["title"], folder=work)
        pushed = git("push", "-q", "origin", f"HEAD:{pr['base']}", folder=work)
        if pushed.returncode != 0:
            print(pushed.stderr, file=sys.stderr)
            sys.exit(1)
    pr["state"] = "merged"
    save()
else:
    print(f"fake gh: {args}", file=sys.stderr)
    sys.exit(2)
