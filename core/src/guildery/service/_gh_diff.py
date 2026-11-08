"""_gh_diff: the diff of a PR the read listed, from the product's checkout: its patch cut in files and hunks with a number of context lines."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from guildery.repository.git import GitError
from guildery.service._gh_common import CACHE_FILE

if TYPE_CHECKING:
    from guildery.service._gh_sync import GhSync


DIFF_CTX = {"3": "-U3", "fn": "--function-context", "all": "-U100000"}
DIFF_KEEP = 40          # a sha's diff never changes: cached by (n, sha, ctx), the oldest dropped past this
DIFF_HUNK = re.compile(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _diff_hunks(section: list[str]) -> list[dict]:
    """One file's patch -> its hunks; the lines before the first @@ are its header."""
    hunks: list[dict] = []
    old = new = 0
    for ln in section:
        if ln.startswith("@@"):
            m = DIFF_HUNK.match(ln)
            old, new = (int(m[1]), int(m[2])) if m else (0, 0)
            hunks.append({"header": ln, "lines": []})
        elif hunks and ln[:1] in ("+", "-", " "):
            t = ln[0]
            hunks[-1]["lines"].append({"t": t, "old": old if t != "+" else None, "new": new if t != "-" else None, "text": ln[1:]})
            old += t != "+"
            new += t != "-"
    return hunks   # "\ No newline at end of file" dropped


class Diff:
    """The diff of a PR; `o` is the GhSync that owns the state (store, git, the diffs kept)."""

    def __init__(self, o: "GhSync"):
        self._o = o

    def _diff_target(self, n: int) -> dict | None:
        """PR #n in the last GitHub read: the sha and base shown, git's range, the objects it needs in the checkout."""
        doc = self._o._store.read(CACHE_FILE)
        for rel in (doc.get("gh") or []) if isinstance(doc, dict) else []:
            pr = next((p for p in rel["prs"] if p["number"] == n), None)
            if not pr:
                continue
            if pr["state"] == "MERGED":
                m = pr.get("merge_sha") or ""
                return m and {"sha": m, "base": f"{m}^1", "range": [f"{m}^1", m], "need": [m]} or {}
            on = pr.get("stacked_on")
            base = next((p["sha"] for p in rel["prs"] if p["number"] == on), "") if on \
                else "origin/main" if pr.get("head") == rel["branch"] else f"origin/{rel['branch']}"   # a deps lot's PR is its PR to main
            return base and {"sha": pr["sha"], "base": base, "range": [f"{base}...{pr['sha']}"], "need": [base, pr["sha"]]} or {}
        return None

    def _has(self, *objs: str) -> bool:
        try:
            for o in objs:
                self._o._facts.igit("cat-file", "-e", f"{o}^{{commit}}")
            return True
        except RuntimeError:
            return False

    def one(self, n: int, ctx: str) -> dict:
        """PR #n's files and hunks, or {error}: open, its base's tip...its head (stacked, the head of the PR under it); merged, its merge commit against its
        first parent. An object the checkout lacks (a PR pushed from elsewhere): one fetch of pull/<n>/head into FETCH_HEAD, then the same diff."""
        tg = self._diff_target(n)
        if tg is None:
            return {"error": f"PR #{n} absente de la dernière lecture GitHub"}
        if not tg:
            return {"error": f"PR #{n} : ni tête ni commit de merge connus (la prochaine lecture GitHub les apporte)"}
        if self._o._git is None:
            return {"error": "PRODUCT_DIR n'est pas réglé : pas de dépôt local où lire le diff"}
        key = (n, tg["sha"], ctx)
        if key in self._o._diffs:
            return self._o._diffs[key]
        if not self._has(*tg["need"]):
            try:
                self._o._git.fetch(f"pull/{n}/head")
            except GitError:
                pass
            if not self._has(*tg["need"]):
                return {"error": f"{' ou '.join(o[:12] for o in tg['need'])} absent du dépôt local, même après un fetch de pull/{n}/head"}
        opts = ["diff", "-M", "--no-color", "--no-ext-diff", "--no-textconv"]
        try:
            num = self._o._facts.igit(*opts, "--numstat", "-z", *tg["range"]).split("\0")
            names = self._o._facts.igit(*opts, "--name-status", "-z", *tg["range"]).split("\0")
            patch = self._o._facts.igit(*opts, DIFF_CTX[ctx], *tg["range"])
        except RuntimeError as e:
            return {"error": str(e)[:300]}
        files: list[dict] = []
        i = 0
        while i < len(num) and num[i]:   # "add\tdel\tpath", or "add\tdel\t" then old, new for a rename
            a, d, path = num[i].split("\t", 2)
            prev = None
            if not path:
                prev, path, i = num[i + 1], num[i + 2], i + 2
            files.append({"path": path, "previous": prev, "status": "M", "additions": 0 if a == "-" else int(a),
                          "deletions": 0 if d == "-" else int(d), "binary": a == "-", "hunks": []})
            i += 1
        i = k = 0
        while i < len(names) and names[i] and k < len(files):   # "R100", old, new; else "M", path: in numstat's order
            files[k]["status"] = names[i][:1]
            i += 3 if names[i][:1] in "RC" else 2
            k += 1
        sections: list[list[str]] = []
        cur: list[str] | None = None
        for ln in patch.split("\n"):
            if ln.startswith("diff --git "):
                cur = []
                sections.append(cur)
            elif cur is not None:
                cur.append(ln)
        for f, sec in zip(files, sections):
            f["hunks"] = _diff_hunks(sec)
        out = {"n": n, "sha": tg["sha"], "base": tg["base"], "ctx": ctx, "files": files}
        while len(self._o._diffs) >= DIFF_KEEP:
            self._o._diffs.pop(next(iter(self._o._diffs)))
        self._o._diffs[key] = out
        return out
