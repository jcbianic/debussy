"""A `gh` that plays GitHub for a bare remote (card 331, T3): `fake-gh.py <state> <remote> <args…>`. It knows the four questions a draft's
publication asks (`pr list`, `pr create`, `pr merge --squash`, `pr view --json mergeable`) and keeps its pull requests in `<state>/prs.json`.
A merge is a squash of the branch onto the base, made in the remote as GitHub makes it (no push, so no `pre-receive` hook); a branch that does
not apply is refused in the words `gh` was seen to say (card 662): the API's line at first, then `gh`'s own, on four lines."""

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


def merge_tree(pr):
    """The tree of `pr`'s squash on its base, None when its branch does not apply."""
    merged = git("merge-tree", "--write-tree", pr["base"], pr["head"], check=False)  # since git 2.38
    if merged.returncode == 1:
        return None
    merged.check_returncode()  # any other code is no conflict: a git that does not know it
    return merged.stdout.split()[0]


def asked_pull():
    return next(p for p in prs if args[2] in (str(p["number"]), p["url"]))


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
elif args[:2] == ["pr", "view"]:
    print(json.dumps({"mergeable": "CONFLICTING" if merge_tree(asked_pull()) is None else "MERGEABLE"}))
elif args[:2] == ["pr", "merge"]:
    pr = asked_pull()
    tree = merge_tree(pr)
    if tree is None:
        if not pr.get("refused"):
            print("GraphQL: Pull Request has merge conflicts (mergePullRequest)", file=sys.stderr)
        else:
            n = pr["number"]
            print(
                f"X Pull request acme/produit#{n} is not mergeable: the merge commit cannot be cleanly created.\n"
                "To have the pull request merged after all the requirements have been met, add the `--auto` flag.\n"
                "Run the following to resolve the merge conflicts locally:\n"
                f"  gh pr checkout {n} && git fetch origin {pr['base']} && git merge origin/{pr['base']}",
                file=sys.stderr,
            )
        pr["refused"] = True
        save()
        sys.exit(1)
    commit = git("commit-tree", tree, "-p", pr["base"], "-m", pr["title"], "-m", option("--body")).stdout.strip()
    git("update-ref", f"refs/heads/{pr['base']}", commit)
    pr["state"] = "merged"
    save()
else:
    print(f"fake gh: {args}", file=sys.stderr)
    sys.exit(2)
