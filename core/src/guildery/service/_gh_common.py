"""_gh_common: what the GitHub reading modules share: the constants of the cache and the archives, the patterns and the small readers of a time and a name."""
from __future__ import annotations

import re
from zoneinfo import ZoneInfo


PARIS = ZoneInfo("Europe/Paris")
CACHE_FILE = "runtime/console-gh.json"   # the last good read: the board's source, reloaded at start
ARCHIVES = "bridge/archives"
DONE_FIELDS = ("number,title,baseRefName,headRefName,headRefOid,mergeCommit,url,additions,deletions,mergedAt,"
               "closingIssuesReferences,body,milestone,labels")


def _names(p: dict) -> list[str]:
    return [x["name"] for x in p.get("labels") or [] if x.get("name")]


def _linked_issues(p: dict) -> list[int]:
    """Issues a PR works on: closingIssuesReferences (only filled onto the default branch), `Closes #N` in the body, the number at the head of the branch."""
    nums = {i["number"] for i in p.get("closingIssuesReferences") or []}
    nums |= {int(n) for n in re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|part of)\s+#(\d+)", p.get("body") or "")}
    if m := re.match(r"(\d{3,5})-", p.get("headRefName") or ""):
        nums.add(int(m.group(1)))
    return sorted(nums - {p.get("number")})


def _guildery_review(comments: list) -> dict | None:
    revs = [c for c in comments or [] if re.match(r"^\s*#*\s*Guildery review", c.get("body") or "", re.I)]
    if not revs:
        return None
    c = revs[-1]
    body = c.get("body") or ""
    m = re.search(r"^.*verdict.*$", body, re.I | re.M)
    needs_fixes = bool(re.search(r"verdict.*needs fixes", body, re.I))
    base = None if needs_fixes else re.search(r"^.*verdict.*blocked by base.*$", body, re.I | re.M)   # « blocked by base — release/x @ <head>, attend #N »
    wait = re.findall(r"#\d+", base.group(0)) if base else []
    return {"at": c.get("createdAt"), "needs_fixes": needs_fixes, "base_blocked": bool(base), "base_wait": wait[-1] if wait else "",
            "verdict": re.sub(r"[*_`#>]+", "", m.group(0)).strip()[:200] if m else "", "url": c.get("url")}


def _tldr(body: str) -> str:
    m = re.search(r"(?:^|\n)[ \t>*_#]*TL;?DR[*_:\s]*(.+?)(?:\n\s*\n|\n#|$)", body or "", re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip(" —-:*_")[:400] if m else ""
