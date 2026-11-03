"""_gh_facts: what a release's ship carries that GitHub does not say: the checkout's heads, the make ci run in the ledger, the release notes and their copy lexicon, the names the next release of each nature would take."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING

from guildery.domain.release_model import NUMBER
from guildery.repository.git import GitError
from guildery.service._gh_common import ARCHIVES

if TYPE_CHECKING:
    from guildery.service._gh_sync import GhSync


NOTES_DIR = "frontend/content/release-notes"
METRICS_LEDGER = "docs/architecture/metrics-history.md"
NATURE_ORDER = ("patch", "minor", "major")
LETTER = r"[^\W\d_]"


def _number_of(name: str, exact: bool = True) -> tuple[int, int, int] | None:
    m = (NUMBER.fullmatch if exact else NUMBER.match)(str(name or "").strip())
    return tuple(map(int, m.groups())) if m else None   # type: ignore[return-value]


def _docs_only(paths: list[str]) -> bool:
    """Paths no build or test consumes: scripts/ci-run-status.sh's allowlist (frontend/content ships, so it is not docs)."""
    return bool(paths) and all(p.startswith(("docs/", ".scopes/", ".claude/")) or ("/" not in p and p.endswith(".md")) for p in paths)


def _scan(text: str, lex: dict) -> list[tuple[int, str]]:
    """Every hit of the strict lexicon in `text`: (1-based line, the word as written), between letter boundaries (a hyphen is one)."""
    alts = "|".join(f"(?:{t['pattern']})" for t in lex["terms"])
    rx = re.compile(f"(?<!{LETTER})(?:{alts})(?!{LETTER})", re.IGNORECASE)
    return [(n, m[0]) for n, line in enumerate(unicodedata.normalize("NFC", text).splitlines(), 1) for m in rx.finditer(line)]


def _in_scope(path: str, lex: dict) -> bool:
    glob = lambda prefix: re.compile(re.escape(prefix).replace(r"\*", "[^/]*"))   # noqa: E731
    hit = lambda key: any(glob(p).match(path) for p in lex["scope"].get(key) or [])   # noqa: E731
    return hit("paths") and not hit("exclude")


class Facts:
    """The facts of a ship; `o` is the GhSync that owns the state (git, settings, store)."""

    def __init__(self, o: "GhSync"):
        self._o = o

    def igit(self, *args: str) -> str:
        if self._o._git is None:
            raise GitError("INKLYNE_DIR n'est pas réglé : pas de dépôt local")
        return self._o._git.read(*args, strip=False)

    def _lexicon(self) -> dict:
        for doc in (self._o._store.read("operating/copy-lexicon.json"), self._o._settings.operating("copy-lexicon")):
            if isinstance(doc, dict):
                return doc
        raise ValueError("operating/copy-lexicon.json : illisible")

    def _ci_run(self, sha: str) -> dict | None:
        """The full `make ci` record of a commit, from whichever worktree of the checkout ran it; a green run on a clean tree wins."""
        found = []
        for line in self.igit("worktree", "list", "--porcelain").splitlines():
            if not line.startswith("worktree "):
                continue
            p = Path(line[9:]) / "logs/ci/runs" / f"{sha}.full"
            if p.is_file():
                rec = dict(x.partition("=")[::2] for x in p.read_text(errors="replace").splitlines() if "=" in x)
                found.append({"result": rec.get("result", ""), "dirty": rec.get("dirty") != "false", "date": rec.get("date", ""),
                              "failed": rec.get("failed", ""), "tree": Path(line[9:]).name})
        return max(found, key=lambda r: (r["result"] == "green" and not r["dirty"], r["date"])) if found else None

    def _ledger_facts(self, head: str) -> dict:
        """The ledger commit at `head`: {commit, only_ledger, row, parent, run}."""
        files = [f for f in self.igit("diff-tree", "--no-commit-id", "--name-only", "-r", head).splitlines() if f]
        patch = self.igit("show", "--format=", head, "--", METRICS_LEDGER)
        parent = self.igit("rev-parse", f"{head}^").strip()
        row = re.search(r"^\+\| (_in preparation_|v\d[\w.\-]*) \|", patch, re.M)
        return {"commit": head, "only_ledger": files == [METRICS_LEDGER], "row": row[1] if row else "", "parent": parent, "run": self._ci_run(parent)}

    def _notes_facts(self, head: str, ver: str) -> dict:
        """The release notes at the head, the commits since their last edit that change more than docs, and the lexicon's hits in the copy it ships."""
        paths = [f"{NOTES_DIR}/v{ver}.md", f"{NOTES_DIR}/v{ver}.en.md"]
        present = set(self.igit("ls-tree", "--name-only", head, "--", *paths).split())
        last = self.igit("log", "-1", "--format=%H", head, "--", *paths).strip()
        after = []
        if last:
            for chunk in self.igit("log", "--reverse", "--format=%x1e%H%x1f%s", "--name-only", f"{last}..{head}").split("\x1e")[1:]:
                line, _, names = chunk.partition("\n")
                sha, _, subj = line.partition("\x1f")
                files = [f for f in names.splitlines() if f.strip()]
                if not files or _docs_only(files):
                    continue
                nums = re.findall(r"\(#(\d+)\)", subj)
                after.append({"sha": sha, "pr": int(nums[-1]) if nums else None, "subject": subj[:140]})
        missing = [p.rsplit("/", 1)[1] for p in paths if p not in present]
        return {"missing": missing, "last": last, "after": after} | self._copy_hits(head, [p for p in paths if p.rsplit("/", 1)[1] not in missing])

    def _copy_hits(self, head: str, notes: list[str]) -> dict:
        """{lexicon: [{file, line, term}]}: the strict lexicon's words in the release's `notes` and in the landings of its scope changed between main and
        the head, read at the head; {lexicon_error} when the list cannot be read."""
        try:
            lex = self._lexicon()
            _scan("", lex)
        except (OSError, ValueError, KeyError, TypeError, re.error) as e:
            return {"lexicon": [], "lexicon_error": f"operating/copy-lexicon.json : {e}"[:200]}
        changed = [f for f in self.igit("diff", "--name-only", "--diff-filter=d", f"origin/main...{head}").splitlines()
                   if _in_scope(f, lex) and not f.startswith(NOTES_DIR + "/")]
        return {"lexicon": [{"file": f, "line": n, "term": w} for f in notes + changed for n, w in _scan(self.igit("show", f"{head}:{f}"), lex)]}

    def ship_facts(self, head: str, ver: str) -> dict:
        out = {}
        for key, fn in (("ledger", lambda h, v: self._ledger_facts(h)), ("notes", self._notes_facts)):
            try:
                out[key] = fn(head, ver)
            except (RuntimeError, OSError) as e:
                out[key] = {"error": str(e)[:200]}
        return out

    def new_release_proposals(self, versions: dict) -> dict:
        """The number each nature would take today, shown beside a provisional release, for information: it is given at the Livraison. A patch follows the
        line of the latest release shipped (the archives, the tags `v*`), after every number of that line taken; a minor and a major follow the highest known."""
        try:
            tags = self.igit("for-each-ref", "--format=%(refname:short)", "refs/tags/v*").split()
        except (GitError, RuntimeError):
            tags = []
        shipped = {t for p in (self._o._home / ARCHIVES).glob("*.release.json") if (t := _number_of(p.name.removesuffix(".release.json")))}
        shipped |= {t for x in tags if (t := _number_of(x))}
        known = shipped | {t for v in versions["taken"] if (t := _number_of(v, exact=False))}
        top = max(known, default=(0, 0, 0))
        line = max(shipped, default=top)[:2]
        nxt = {"patch": (*line, 1 + max((k[2] for k in known if k[:2] == line), default=0)),
               "minor": (top[0], top[1] + 1, 0), "major": (top[0] + 1, 0, 0)}
        return {"proposals": {n: ".".join(map(str, nxt[n])) for n in NATURE_ORDER}}
