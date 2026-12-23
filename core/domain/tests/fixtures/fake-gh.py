"""A `gh` that plays GitHub for a bare remote (card 331, T3): `fake-gh.py <state> <remote> <args…>`. It knows the three questions a draft's
publication asks (`pr list`, `pr create`, `pr merge --squash`) and keeps its pull requests in `<state>/prs.json`. A merge is a squash of the
branch onto the base, made in the remote as GitHub makes it (no push, so no `pre-receive` hook); a branch that does not apply is refused
as GitHub refuses it: `is not mergeable`."""

import json
import os
import subprocess
import sys

state, remote, args = sys.argv[1], sys.argv[2], sys.argv[3:]
file = os.path.join(state, "prs.json")
prs = []
if os.path.exists(file):
    with open(file) as f:
        prs = json.load(f)


def option(*names):
    return next((args[args.index(n) + 1] for n in names if n in args), "")


def git(*a, check=True):
    return subprocess.run(["git", "-C", remote, *a], capture_output=True, text=True, check=check)


def save():
    os.makedirs(state, exist_ok=True)
    with open(file, "w") as f:
        json.dump(prs, f)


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
    merged = git("merge-tree", "--write-tree", pr["base"], pr["head"], check=False)  # since git 2.38
    if merged.returncode == 1:
        print(f"Pull request #{pr['number']} is not mergeable: the merge commit cannot be cleanly created.", file=sys.stderr)
        sys.exit(1)
    merged.check_returncode()  # any other code is no conflict: a git that does not know it
    squashed = git("commit-tree", merged.stdout.split()[0], "-p", pr["base"], "-m", pr["title"]).stdout.strip()
    git("update-ref", f"refs/heads/{pr['base']}", squashed)
    pr["state"] = "merged"
    save()
else:
    print(f"fake gh: {args}", file=sys.stderr)
    sys.exit(2)
