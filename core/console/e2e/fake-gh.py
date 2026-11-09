#!/usr/bin/env python3
"""A stand-in for `gh issue list --repo <owner/name> … --json …`, the only command Debussy asks of `gh`: two open issues of the
repository it is asked about, whatever the group's criteria, in the JSON `gh` writes."""
import json
import sys

args = sys.argv[1:]
if args[:2] != ["issue", "list"]:
    sys.exit(f"fake gh: only `gh issue list`, not {' '.join(args)}")
repo = args[args.index("--repo") + 1]
url = f"https://github.com/{repo}/issues"
print(json.dumps([
    {"number": 12, "title": "Le tableau des issues", "body": "Une page qui liste les issues.", "url": f"{url}/12", "state": "OPEN",
     "assignees": [{"login": "octocat"}], "milestone": {"title": "v5"}, "labels": [{"name": "ui"}], "updatedAt": "2026-11-01T10:00:00Z"},
    {"number": 7, "title": "Une autre issue", "body": "", "url": f"{url}/7", "state": "OPEN", "assignees": [], "milestone": None,
     "labels": [], "updatedAt": "2026-10-01T10:00:00Z"},
]))
