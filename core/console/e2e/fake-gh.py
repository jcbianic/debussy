#!/usr/bin/env python3
"""A stand-in for the two commands Debussy asks of `gh`: `gh issue list --repo <owner/name> … --json …` (two open issues of the
repository, each on a project's status, it is asked about, whatever the group's criteria, in the JSON `gh` writes) and `gh pr view <url> --json state,title`
(the pull request is OPEN, or what `<runtime>/pr-state` says, and is titled "Le tableau des cartes"; one that `<runtime>/pulls.json` names, an
address to `{state, title, head, base}`, is as that file says it, with its `headRefName` and `baseRefName`)."""
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
if args[:2] == ["pr", "view"]:
    runtime = Path(os.environ["DEBUSSY_RUNTIME"])
    named = json.loads((runtime / "pulls.json").read_text()) if (runtime / "pulls.json").exists() else {}
    if args[2] in named:
        p = named[args[2]]
        print(json.dumps({"state": p["state"], "title": p["title"], "headRefName": p["head"], "baseRefName": p["base"]}))
        sys.exit(0)
    state = runtime / "pr-state"
    print(json.dumps({"state": state.read_text().strip() if state.exists() else "OPEN", "title": "Le tableau des cartes"}))
    sys.exit(0)
if args[:2] != ["issue", "list"]:
    sys.exit(f"fake gh: only `gh issue list` and `gh pr view`, not {' '.join(args)}")
repo = args[args.index("--repo") + 1]
url = f"https://github.com/{repo}/issues"
print(json.dumps([
    {"number": 12, "title": "Le tableau des issues", "body": "Une page qui liste les issues.", "url": f"{url}/12", "state": "OPEN",
     "assignees": [{"login": "octocat"}], "milestone": {"title": "v5"}, "labels": [{"name": "ui"}], "updatedAt": "2026-11-01T10:00:00Z",
     "projectItems": [{"status": {"name": "In progress"}, "title": "Roadmap"}]},
    {"number": 7, "title": "Une autre issue", "body": "", "url": f"{url}/7", "state": "OPEN", "assignees": [], "milestone": None,
     "labels": [], "updatedAt": "2026-10-01T10:00:00Z", "projectItems": [{"status": {"name": "Todo"}, "title": "Roadmap"}]},
]))
