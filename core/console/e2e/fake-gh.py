#!/usr/bin/env python3
"""A stand-in for the two commands Debussy asks of `gh`: `gh issue list --repo <owner/name> … --json …` (two open issues of the
repository, each on a project's status, it is asked about, whatever the group's criteria, in the JSON `gh` writes) and `gh pr view <url> --json state,title`
(the pull request is OPEN, or what `<runtime>/pr-state` says, and is titled "Le tableau des cartes"; one that `<runtime>/pulls.json` names, an
address to `{state, title, head, base}`, is as that file says it, with its `headRefName` and `baseRefName`). Both say the fields the product reads of a
pull request (number, url, body, author, isDraft, isCrossRepository); `gh pr list --state open` serves PULLS: #21 (the one the demo arms a card
from), #22 a draft, #23 from a fork. Merged pull requests and those of a head are none."""
import json
import os
import re
import sys
from pathlib import Path

PULLS = [
    {"number": 21, "title": "Le tableau des cartes", "body": "Ajoute le tableau des cartes.", "author": "octocat", "head": "tableau-des-cartes",
     "isDraft": False, "isCrossRepository": False},
    {"number": 22, "title": "Brouillon : les filtres", "body": "", "author": "hubot", "head": "filtres", "isDraft": True, "isCrossRepository": False},
    {"number": 23, "title": "Corrige une faute de frappe", "body": "Une faute dans le README.", "author": "contributor", "head": "contributor:typo",
     "isDraft": False, "isCrossRepository": True},
]


def pull(repo, p, state="OPEN", title=None, head=None, base="next"):
    return {"number": p["number"], "url": f"https://github.com/{repo}/pull/{p['number']}", "state": state, "title": title or p["title"], "body": p["body"],
            "author": {"login": p["author"]}, "isDraft": p["isDraft"], "isCrossRepository": p["isCrossRepository"],
            "headRefName": head or p["head"], "baseRefName": base}


args = sys.argv[1:]
if args[:2] == ["pr", "list"]:
    if "--repo" not in args or "merged" in args or "-H" in args:
        print("[]")
    else:
        repo = args[args.index("--repo") + 1]
        print(json.dumps([pull(repo, p) for p in PULLS]))
    sys.exit(0)
if args[:2] == ["pr", "view"]:
    runtime = Path(os.environ["DEBUSSY_RUNTIME"])
    named = json.loads((runtime / "pulls.json").read_text()) if (runtime / "pulls.json").exists() else {}
    m = re.fullmatch(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)", args[2])
    repo, number = (m[1], int(m[2])) if m else ("acme/app", 0)
    known = next((p for p in PULLS if p["number"] == number), None)
    p = known or {"number": number, "title": "Le tableau des cartes", "body": "", "author": "octocat", "head": "", "isDraft": False, "isCrossRepository": False}
    if args[2] in named:
        n = named[args[2]]
        print(json.dumps(pull(repo, p, n["state"], n["title"], n["head"], n["base"])))
        sys.exit(0)
    state = runtime / "pr-state"
    print(json.dumps(pull(repo, p, state.read_text().strip() if state.exists() else "OPEN")))
    sys.exit(0)
if args[:2] != ["issue", "list"]:
    sys.exit(f"fake gh: only `gh issue list`, `gh pr list` and `gh pr view`, not {' '.join(args)}")
repo = args[args.index("--repo") + 1]
url = f"https://github.com/{repo}/issues"
print(json.dumps([
    {"number": 12, "title": "Le tableau des issues", "body": "Une page qui liste les issues.", "url": f"{url}/12", "state": "OPEN",
     "assignees": [{"login": "octocat"}], "milestone": {"title": "v5"}, "labels": [{"name": "ui"}], "updatedAt": "2026-11-01T10:00:00Z",
     "projectItems": [{"status": {"name": "In progress"}, "title": "Roadmap"}]},
    {"number": 7, "title": "Une autre issue", "body": "", "url": f"{url}/7", "state": "OPEN", "assignees": [], "milestone": None,
     "labels": [], "updatedAt": "2026-10-01T10:00:00Z", "projectItems": [{"status": {"name": "Todo"}, "title": "Roadmap"}]},
]))
