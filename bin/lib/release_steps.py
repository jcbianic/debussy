"""release_steps — the steps of a release run as sessions (Director 2026-10-02).

At the beginning, the **grill** (bin/grill): the Guildery's plan put to the
Director as questions. Nothing is built on a release until its grill passes:
every high-stakes question has an answer that settles it (not « plus tard » or
« à creuser ») and Product has applied it (`grill_gate`, enforced by
bin/build), unless the Director waived it for that release: bridge/grills/
<x.y.z>.waived, his reason (a release already built before the gate existed).
For a release whose scope he validated after SHAPE_GATE_SINCE, every open
issue of its milestone also needs its shaper's verdict first (`shape_gate`).
Once every PR is integrated, the **review** (bin/release-review):
product direction, implementation, technical debt, refactoring; earlier, once
every issue has its PR and no builder runs, an automatic **pre-review** of the
release with its open PRs merged locally (`worktree_preview`). Before
shipping, the **mise au carré** (bin/straighten): the branch rebased on main,
issues and PRs tagged, the PR to main ready and up to date. Once merged into
main, the **post-mortem** (bin/postmortem): the console archives the release
on its own, which leaves the Releases board for its Archives view, and a
session writes how it went.

Each step is a session the Director asks for from the console: a request file
bridge/<step dir>/<x.y.z>.request (his note), the step's document
<x.y.z>.json, a <x.y.z>.failed when the spawn fails. Each one is a chantier
(bin/guildery's `worker`): it starts once one of the drive's DRIVE_MAX_WORKERS
slots is free. His answers are inbox messages in the step's conversation
(thread <step>-<x.y.z>), applied by Product for the grill, by the governor for
the other steps. Imported by bin/console,
bin/grill, bin/release-review, bin/straighten, bin/postmortem,
bin/release-watch and bin/publish (the metrics ledger, `ledger_facts`).

The **Livraison** moves on by script (improve-2026-10-08-d18): `close_next`
names the first of its conditions not held, and bin/release-watch makes the
gesture it calls for (the number asked of the governor, the notes asked of
him, the final make ci queued), once per head of the branch.

A release is launched under a **provisional name** `<nature>-<word>`
(PROVISIONAL, improve-2026-10-19-d10: `patch-banniere`, branch
release/patch-banniere, milestone and threads of the same name): its nature
is in the name, its number x.y.z is given at the Livraison, once no PR is
open onto it (`close_next` → `number`, bin/release-rename --number:
`next_number` of its nature at that instant). Every step reads it as a
release (VERSION); the notes, the final make ci, the tag and the packages
only ever see the number.

A **topic grill** (bin/grill topic, Director 2026-10-03) shares bridge/grills/
but is no release step: its name `topic-<slug>` (TOPIC) never matches
VERSION, so no step, gate, judge or auto mode ever reads it as a release.
"""
import json
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from roster import roster_path   # bin/lib/roster.py: the instance's departments, else the engine's

HOME = Path(__file__).resolve().parent.parent.parent
INBOX, OUTBOX = HOME / "bridge/inbox", HOME / "bridge/outbox"
SESSIONS = HOME / "runtime/sessions"
GRILLS = HOME / "bridge/grills"            # bin/grill
REVIEWS = HOME / "bridge/release-reviews"  # bin/release-review
STRAIGHTEN = HOME / "bridge/straighten"    # bin/straighten
ARCHIVES = HOME / "bridge/archives"        # bin/postmortem: <x.y.z>.release.json parks a release
# A release's name: a version x.y.z, a provisional name (PROVISIONAL's form)
# or an auto lot's key (AUTO_LOT's form). Never a topic grill's `topic-…`
# (TOPIC) nor an option (`--help`).
VERSION = re.compile(r"\d+\.\d+\.\d+|auto-\d{4}-\d{2}-\d{2}(?:-\d+)?"
                     r"|(?:patch|mineure|majeure)-[a-z0-9][a-z0-9-]{0,22}[a-z0-9]")
# A release not numbered yet: <nature>-<word>, the word 2 to 24 characters of
# [a-z0-9-], neither starting nor ending with a dash.
PROVISIONAL = re.compile(r"(patch|mineure|majeure)-([a-z0-9][a-z0-9-]{0,22}[a-z0-9])")
NATURES = {"patch": "patch", "mineure": "minor", "majeure": "major"}   # a provisional prefix → its nature
NUMBER = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
TOPIC = re.compile(r"topic-[a-z0-9](?:[a-z0-9\-]{0,38}[a-z0-9])?")
# An auto lot's key (bin/console's version auto-<date>[-<n>]): its branch is
# auto/<date>[-<n>], it has no milestone (improve-2026-10-06-d32: bin/tick
# syncs it on main like a release).
AUTO_LOT = re.compile(r"auto-(\d{4}-\d{2}-\d{2}(?:-\d+)?)")
UNSETTLED = ("later", "dig")   # an answer that leaves the question open
TALK_MAX_CHARS = 60_000
# Shape after the cadrage (improve-2026-10-06-d46): releases whose scope the
# Director first validated after this instant (the gate's commit, landed after
# improve-2026-10-06-d45's shapers) need a shaper's verdict on each open issue
# before anything is built; those validated before, already in flight, are not
# concerned.
SHAPE_GATE_SINCE = datetime(2026, 10, 6, 22, 50, tzinfo=timezone.utc)
# A shaper's verdict on one issue, alone on its line (operating/prompts/
# shaper.md, release mode): `GRID #<N>: PASS` or `GRID #<N>: BLOCKED (<raison>)`,
# a list dash, quote, bold or backticks around it tolerated.
GRID_LINE = re.compile(r"^[\s*`>-]*GRID #(\d+):\s*(PASS|BLOCKED)\b", re.M)
MEMO_S = 60   # the console asks for every release at each refresh
_MEMO: dict = {}


def conf(*names: str) -> dict:
    script = f'. "{HOME}/guildery.conf"; ' + "; ".join(f'printf "%s\\0" "${n}"' for n in names)
    vals = subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout.split("\0")
    return dict(zip(names, vals))


def frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    head, sep, body = text[3:].partition("\n---")
    if not sep:
        return {}, text
    meta = {}
    for line in head.splitlines():
        k, s, v = line.partition(":")
        if s and k.strip():
            meta[k.strip()] = v.split(" #")[0].strip().strip("\"'")
    return meta, body.strip()


def read_doc(d: Path, version: str, items: str):
    """A step's document, or None (not written yet, unreadable, or without its
    `items` list: questions for a grill, findings for a review)."""
    try:
        doc = json.loads((d / f"{version}.json").read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get(items), list) else None


def box_messages() -> list[dict]:
    """Every conversation message in bridge/, oldest first: its frontmatter
    plus `body`, `mtime`, `who` and `handled` (filed: processed/ or sent/)."""
    boxes = [(INBOX, False), (INBOX / "processed", True), (OUTBOX, False), (OUTBOX / "sent", True)]
    boxes += [(d, False) for d in INBOX.glob("to-*")]
    out = []
    for d, handled in boxes:
        for p in d.glob("*.md") if d.is_dir() else ():
            try:
                meta, body = frontmatter(p.read_text(errors="replace"))
                mtime = p.stat().st_mtime
            except OSError:
                continue
            # A department asking another in the thread writes to the inbox too.
            who = "director" if d.is_relative_to(INBOX) and meta.get("from", "director") == "director" else "guildery"
            out.append(meta | {"body": body, "mtime": mtime, "who": who, "handled": handled, "file": p.name})
    out.sort(key=lambda m: m["mtime"])
    return out


def answers(msgs: list[dict], step: str, version: str, key: str) -> dict:
    """{item id: {answer, at, handled}}: the Director's latest answer to each
    question (`step` grill, `key` question) or finding (review, finding).
    A message without `answer` (a « Montre-moi », `visual: request`) is none.
    msgs: oldest first, flat dicts (box_messages, or bin/console's messages)."""
    out = {}
    for m in msgs:
        if m.get(step) == version and m.get(key) and m.get("answer"):
            out[m[key]] = {"answer": m.get("answer", ""), "at": m.get("at", ""), "handled": bool(m.get("handled"))}
    return out


def grill_waiver(version: str) -> str:
    """The Director's waiver of a release's grill (his reason), or ""."""
    try:
        return (GRILLS / f"{version}.waived").read_text().strip() or "levé par le Directeur"
    except OSError:
        return ""


def grill_gate(doc, ans: dict, waived: str = "") -> dict:
    """Whether a release may be built: the Director waived its grill, or a grill
    exists, each high-stakes question has a settling answer Product has
    handled, and the shapes pass (`shape_gate`, for the grill's version)."""
    if waived:
        return {"open": True, "reason": "", "waived": waived, "unanswered": [], "pending": []}
    if not doc:
        return {"open": False, "reason": "pas encore de grill", "unanswered": [], "pending": []}
    unanswered, pending = [], []
    for q in doc["questions"]:
        if not isinstance(q, dict) or q.get("stakes") != "high" or not q.get("id"):
            continue
        a = ans.get(q["id"])
        if not a or a["answer"] in UNSETTLED:
            unanswered.append(q["id"])
        elif not a["handled"]:
            pending.append(q["id"])
    parts = ([f"sans réponse tranchée : {', '.join(unanswered)}"] if unanswered else []) \
        + ([f"réponse pas encore appliquée par Product : {', '.join(pending)}"] if pending else [])
    shape = shape_gate(str(doc.get("version") or ""), doc, ans)
    reason = " ; ".join((["questions à enjeu fort " + " ; ".join(parts)] if parts else [])
                        + ([shape["reason"]] if shape["reason"] else []))
    return {"open": not reason, "reason": reason, "unanswered": unanswered, "pending": pending,
            "unshaped": shape["unshaped"], "blocked": shape["blocked"]}


def _memo(key, fn):
    """fn(), kept MEMO_S seconds per key; a None result (a failed read) is not kept."""
    hit = _MEMO.get(key)
    if hit and time.monotonic() - hit[0] < MEMO_S:
        return hit[1]
    val = fn()
    if val is not None:
        _MEMO[key] = (time.monotonic(), val)
    return val


def _when(s: str):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def scope_validations() -> dict:
    """{version: datetime}: when the Director first validated each release's
    scope (his `scope: <x.y.z>` + `answer: agree` inbox message, bin/console
    /api/scope/agree); his later re-validations don't move it."""
    def scan():
        out = {}
        for d in (INBOX, INBOX / "processed"):
            for p in d.glob("*.md") if d.is_dir() else ():
                try:
                    with p.open(errors="replace") as f:
                        meta, _ = frontmatter(f.read(4096))
                    mtime = p.stat().st_mtime
                except OSError:
                    continue
                if meta.get("answer") != "agree" or not meta.get("scope") \
                        or meta.get("from", "director") != "director":
                    continue
                at = _when(meta.get("at", "")) or datetime.fromtimestamp(mtime, timezone.utc)
                v = meta["scope"]
                out[v] = min(out.get(v, at), at)
        return out
    return _memo(("validations", str(INBOX)), scan)


def shape_verdicts() -> dict:
    """{issue: "PASS" | "BLOCKED"}: the `GRID #N: …` lines of the shapes
    (bridge/meetings/<date>/shape-*.md), the latest shape's line winning. A
    shape that names #N without that line gives it no verdict."""
    files = sorted((HOME / "bridge/meetings").glob("*/shape-*.md"),
                   key=lambda p: (p.parent.name, p.stat().st_mtime, p.name))
    out = {}
    for p in files:
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        for m in GRID_LINE.finditer(text):
            out[int(m[1])] = m[2]
    return out


def open_issues(version: str):
    """The open issues of a release's milestone, None if GitHub can't say."""
    def read():
        repo = conf("INKLYNE_REPO")["INKLYNE_REPO"]
        title = milestone(repo, version) if repo else ""
        if not title:
            return None
        out = subprocess.run(["gh", "issue", "list", "-R", repo, "--milestone", title, "--state", "open",
                              "--json", "number", "--limit", "500"], capture_output=True, text=True, timeout=60)
        try:
            return sorted(i["number"] for i in json.loads(out.stdout)) if out.returncode == 0 else None
        except (ValueError, TypeError, KeyError):
            return None
    return _memo(("issues", version), read)


def cites(q: dict, n: int) -> bool:
    """Whether a grill question is about issue n: in its refs, or #n in its text."""
    refs = {int(r) for r in q.get("refs") or [] if str(r).isdigit()}
    text = f"{q.get('question') or ''} {q.get('context') or ''}"
    return n in refs or re.search(rf"#{n}(?!\d)", text) is not None


def shape_gate(version: str, doc=None, ans: dict | None = None, issues: list[int] | None = None) -> dict:
    """Whether each open issue of a release's milestone has been shaped: a
    `GRID #N: PASS`, or a `GRID #N: BLOCKED` that a grill question citing #N
    settled (an answer that settles it, handled by Product). Only for releases
    whose scope was first validated after SHAPE_GATE_SINCE (`applies`); open
    otherwise. doc, ans: the release's grill and its answers (read when None);
    issues: the milestone's open issues (read from GitHub when None)."""
    validated = scope_validations().get(version) if VERSION.fullmatch(version) else None
    out = {"applies": bool(validated and validated > SHAPE_GATE_SINCE),
           "validated": validated.isoformat() if validated else "", "open": True, "reason": "",
           "unshaped": [], "blocked": []}
    if not out["applies"]:
        return out
    if issues is None:
        issues = open_issues(version)
    if issues is None:
        return out | {"open": False, "reason": "issues ouvertes du milestone illisibles (GitHub)"}
    verdicts = shape_verdicts()
    unshaped = [n for n in issues if n not in verdicts]
    blocked = [n for n in issues if verdicts.get(n) == "BLOCKED"]
    if blocked:
        if doc is None:
            doc = read_doc(GRILLS, version, "questions")
        if ans is None:
            ans = answers(box_messages(), "grill", version, "question")
        qs = [q for q in (doc or {}).get("questions", []) if isinstance(q, dict) and q.get("id")]

        def settled(n):
            return any(cites(q, n) and (a := ans.get(q["id"])) and a["answer"] not in UNSETTLED and a["handled"]
                       for q in qs)
        blocked = [n for n in blocked if not settled(n)]
    parts = ([f"sans shape : {', '.join(f'#{n}' for n in unshaped)}"] if unshaped else []) \
        + ([f"bloquées hors grill : {', '.join(f'#{n}' for n in blocked)}"] if blocked else [])
    return out | {"open": not parts, "reason": " ; ".join(parts), "unshaped": unshaped, "blocked": blocked}


def grill_answer(version: str, q: dict, choice: str, note: str = "", signed: str = "Note") -> tuple[dict, str]:
    """One answer to a grill question as the inbox message Product applies:
    (frontmatter fields, body). `signed` heads the note: the Director's « Note »,
    or the judge's « Réponse autonome (juge Opus) » with its reason (bin/grill
    auto). ValueError on a choice the question doesn't take."""
    def line(s, n):
        return re.sub(r"\s+", " ", str(s or "")).strip()[:n]
    qid = line(q.get("id"), 20)
    opts = {o.get("key"): o for o in q.get("options") or [] if isinstance(o, dict) and o.get("key")}
    rec = q.get("recommendation") if isinstance(q.get("recommendation"), dict) else {}
    apply = "Applique-la au plan de la release, puis dis-moi dans ce fil ce que tu as changé."
    if choice in opts:
        head, tail = f"**{choice}** — {line(opts[choice].get('label'), 300)}", apply
    elif choice == "agree":
        head, tail = "**D'accord** avec la recommandation de la Guildery.", apply
    elif choice == "other":
        if not note:
            raise ValueError("une note est requise pour répondre autrement")
        head, tail = "**Autrement** : ma note remplace l'approche de la Guildery.", apply
    elif choice == "no":
        head, tail = "**Non** : on ne fait pas ce que la question propose, aucune option.", \
            "Retire-le du plan de la release, puis dis-moi dans ce fil ce que tu as changé."
    elif choice == "dig":
        head, tail = "**À creuser.**", "Explique-moi d'abord, depuis les sources, dans ce fil. Ne change rien au plan tant que je n'ai pas tranché."
    elif choice == "later":
        head, tail = "**Plus tard** : laisse ce point ouvert.", "Ne change rien au plan."
    else:
        raise ValueError("choix inconnu")
    body = f"Grill de la release {version} · question {qid} ({line(q.get('theme'), 20)}) : « {line(q.get('question'), 400)} »\n\n"
    if q.get("approach"):
        body += f"Approche de la Guildery : {line(q['approach'], 800)}\n"
    if rec.get("text"):
        body += f"Recommandation{' ' + str(rec['key']) if rec.get('key') else ''} : {line(rec['text'], 800)}\n"
    body += f"\n{head}" + (f"\n\n{signed} : {note}" if note else "") + f"\n\n{tail}"
    # « À creuser » goes straight to the department that owns the question;
    # every other answer to Product, which applies it (department.md *Grill*).
    try:
        roster = {d["id"] for d in json.loads(roster_path(HOME).read_text())["departments"]}
    except (OSError, ValueError, KeyError, TypeError):
        roster = set()
    owner = line(q.get("owner"), 20)
    owner = owner if owner in roster - {"governor"} else "product"
    if owner != "product":
        body += f"\n\nPorteur de la question : {owner}."
    return ({"to": owner if choice == "dig" else "product", "grill": version, "question": qid,
             "answer": choice, "release": version}, body)


def conversation(msgs: list[dict], subject: str) -> str:
    """A step's conversations (thread <subject>[-<stamp>]) for a prompt, oldest
    first, answers not yet handled included."""
    pat = re.compile(rf"{re.escape(subject)}(-\d{{8}}-\d{{6}})?")
    lines = [f"[{'Director' if m['who'] == 'director' else m.get('from') or 'Guildery'}"
             f"{' → ' + m['to'] if m.get('to') and m['to'] not in ('governor', 'product') else ''}, {m.get('at') or m['file']}]\n"
             f"{m['body'][:3000]}\n" for m in msgs if pat.fullmatch(m.get("thread", ""))]
    return "\n".join(lines)[-TALK_MAX_CHARS:]


def running_records() -> list[dict]:
    out = []
    for f in SESSIONS.glob("*.json"):
        try:
            s = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if s.get("status") == "running":
            out.append(s)
    return out


def git(*args, cwd) -> str:
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {out.stderr.strip()[:300]}")
    return out.stdout.strip()


def branch(version: str) -> str:
    """A step's branch: auto/<lot> for an auto lot's key auto-<lot>, else release/<version>."""
    m = AUTO_LOT.fullmatch(version)
    return f"auto/{m[1]}" if m else f"release/{version}"


def worktree(checkout: str, version: str, name: str) -> tuple[Path, str]:
    """A step's own worktree of the release branch, or of an auto lot's
    (`branch`), at <checkout>/.claude/worktrees/<name>, detached at the
    branch's head, moved there at each run."""
    br = branch(version)
    git("fetch", "-q", "origin", "main", br, cwd=checkout)
    head = git("rev-parse", f"origin/{br}", cwd=checkout)
    wt = Path(checkout) / ".claude/worktrees" / name
    if wt.is_dir():
        git("checkout", "-q", "--detach", head, cwd=wt)
    else:
        git("worktree", "add", "-q", "--detach", str(wt), head, cwd=checkout)
    return wt, head


def worktree_preview(checkout: str, version: str, name: str, prs: list[int]) -> tuple[Path, str, dict, dict]:
    """The release as if its open PRs were merged (the pre-review, Director
    2026-10-03): `worktree` at the branch's head, then each PR's head fetched
    (pull/<N>/head) and merged --no-ff on top, by increasing number, locally,
    never pushed. A PR that doesn't merge cleanly is aborted and left out.
    Returns (worktree, release head, {N: fetched head}, {N: why left out})."""
    wt, head = worktree(checkout, version, name)
    heads, left = {}, {}
    for n in sorted(prs):
        try:
            git("fetch", "-q", "origin", f"pull/{n}/head", cwd=wt)
            heads[n] = git("rev-parse", "FETCH_HEAD", cwd=wt)
        except RuntimeError as e:
            left[n] = f"fetch failed: {e}"
            continue
        try:   # no hooks, a fixed identity: a local commit nobody pushes
            git("-c", "user.name=Guildery pre-review", "-c", "user.email=guildery@localhost",
                "merge", "-q", "--no-ff", "--no-edit", "--no-verify", heads[n], cwd=wt)
        except RuntimeError as e:
            files = subprocess.run(["git", "-C", str(wt), "diff", "--name-only", "--diff-filter=U"],
                                   capture_output=True, text=True).stdout.split()
            subprocess.run(["git", "-C", str(wt), "merge", "--abort"], capture_output=True)
            left[n] = (f"conflicts with the PRs merged before it in {', '.join(files[:20])}" if files
                       else f"does not merge: {e}")
    return wt, head, heads, left


def linked_issues(p: dict) -> list[int]:
    """Issues a PR works on. closingIssuesReferences is only filled for PRs onto
    the default branch, so also read `Closes #N` in the body and the issue
    number bin/build puts at the head of the branch name (`2004-fix-…`)."""
    nums = {i["number"] for i in p.get("closingIssuesReferences") or []}
    nums |= {int(n) for n in re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|part of)\s+#(\d+)",
                                         p.get("body") or "")}
    if m := re.match(r"(\d{3,5})-", p.get("headRefName") or ""):
        nums.add(int(m.group(1)))
    return sorted(nums - {p.get("number")})


def stacked(br: str, open_prs: list[dict]) -> list[tuple[dict, int | None]]:
    """A branch's open PRs, then those stacked on them (base = the head of a PR
    already here, improve 2026-10-03-d34): their issues are being built and they
    keep the branch non-integrated. [(PR, the number of the PR it stacks on, None
    for one onto `br`)]; `open_prs` carry number, baseRefName and headRefName."""
    stack, members = {br: None}, {}   # head → its PR number; PR number → (PR, the PR it stacks on)
    while more := [p for p in open_prs if p["baseRefName"] in stack and p["number"] not in members]:
        for p in more:
            members[p["number"]] = (p, stack[p["baseRefName"]])
            stack.setdefault(p["headRefName"], p["number"])
    return list(members.values())


def release_prs(gh, repo: str, br: str, state: str, fields: str, moves: dict,
                kept: dict | None = None, keep_s: float = 0) -> list[dict]:
    """The PRs of a release branch `br`, newest first (improve-2026-10-25-d1):
    read by their base, never in a window of the latest created PRs (a PR
    created long before its merge stays in its release). operating/release-
    moves.json (`moves`: {number: branch}) files merged PRs whose recorded base
    is another branch: those it files elsewhere are dropped, those it files
    under `br` are read by number (merged only, once). `gh` is the caller's
    (raises on failure): the list's failure raises; a moved PR's does not, it
    keeps its last row in `kept` ({number: (monotonic, row)}, read again after
    keep_s) or is missing."""
    prs = [p for p in gh("pr", "list", "-R", repo, "--base", br, "--state", state, "--limit", "200", "--json", fields)
           if moves.get(str(p["number"]), br) == br]
    seen = {p["number"] for p in prs}
    kept = {} if kept is None else kept
    view = fields if "state" in fields.split(",") else f"{fields},state"
    for n in sorted({int(k) for k, b in moves.items() if b == br and str(k).isdigit()} - seen):
        hit = kept.get(n)
        if not hit or time.monotonic() - hit[0] >= keep_s:
            try:
                p = gh("pr", "view", str(n), "-R", repo, "--json", view)
                hit = kept[n] = (time.monotonic(), p if isinstance(p, dict) and p.get("state") == "MERGED" else None)
            except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired):
                pass
        if hit and hit[1]:
            prs.append(hit[1])
    return sorted(prs, key=lambda p: -p["number"])


def milestone(repo: str, version: str) -> str:
    """The milestone's title (`1.3.11` or `v1.3.11`), "" if none or GitHub fails."""
    out = subprocess.run(["gh", "api", f"repos/{repo}/milestones?state=all&per_page=100"],
                         capture_output=True, text=True, timeout=60)
    try:
        return next((m["title"] for m in json.loads(out.stdout) if m["title"].lstrip("v") == version), "")
    except (ValueError, TypeError, KeyError):
        return ""


def number_of(name: str, exact: bool = True) -> tuple[int, int, int] | None:
    """(x, y, z) of `x.y.z` (`v` allowed); not exact, a milestone title's head
    (`0.14.1 - Bugfix`). None for anything else, a provisional name included."""
    m = (NUMBER.fullmatch if exact else NUMBER.match)(str(name or "").strip())
    return tuple(map(int, m.groups())) if m else None


def nature_of(name: str) -> str:
    """patch, minor or major: a provisional name's prefix, else what its
    number says (x.y.0 a minor, x.0.0 a major); "" for anything else."""
    if m := PROVISIONAL.fullmatch(str(name or "")):
        return NATURES[m[1]]
    t = number_of(name)
    return "" if not t else "patch" if t[2] else "minor" if t[1] else "major"


def next_number(nature: str, taken, tags) -> str:
    """The number a release of `nature` (patch, minor, major) takes now. A
    patch follows the line of the latest release shipped (ARCHIVES, the `tags`
    v*), after every number of that line `taken` (GitHub's release branches and
    milestone titles); a minor and a major follow the highest number known.
    Provisional names count for nothing."""
    shipped = {t for p in ARCHIVES.glob("*.release.json") if (t := number_of(p.name.removesuffix(".release.json")))}
    shipped |= {t for x in tags if (t := number_of(x))}
    known = shipped | {t for v in taken if (t := number_of(v, exact=False))}
    top = max(known, default=(0, 0, 0))
    line = max(shipped, default=top)[:2]
    t = {"patch": (*line, 1 + max((k[2] for k in known if k[:2] == line), default=0)),
         "minor": (top[0], top[1] + 1, 0), "major": (top[0] + 1, 0, 0)}[nature]
    return ".".join(map(str, t))


def spawn(d: Path, version: str, role: str, prompt: str, opts: list[str]) -> str:
    """One step session for a release: consumes its request; a refused spawn
    leaves <x.y.z>.failed with the error. --force: the Director asked for it."""
    req, failed = d / f"{version}.request", d / f"{version}.failed"
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write(prompt)
    try:
        out = subprocess.run([str(HOME / "bin/guildery"), "spawn", role, *opts, "--force", "--prompt-file", f.name],
                             capture_output=True, text=True)
    finally:
        Path(f.name).unlink(missing_ok=True)
    req.unlink(missing_ok=True)
    if out.returncode != 0:
        err = out.stderr.strip() or f"spawn rc={out.returncode}"
        failed.write_text(err[:500] + "\n")
        raise RuntimeError(err)
    failed.unlink(missing_ok=True)
    return out.stdout.strip().splitlines()[-1]


def scan(d: Path, role_prefix: str, start, names: re.Pattern = VERSION) -> None:
    """Each tick: start the oldest requested step whose session isn't running,
    once a chantier slot is free (one per tick: a session each). start(name)
    spawns it. Only requests whose name `names` matches: a release's by default,
    never a topic grill's (bin/grill scans those with TOPIC)."""
    reqs = sorted((p for p in d.glob("*.request") if names.fullmatch(p.stem)), key=lambda p: p.stat().st_mtime)
    if not reqs:
        return
    running = running_records()
    busy = {s.get("role", "") for s in running}
    workers, cap = sum(1 for s in running if s.get("worker")), int(conf("DRIVE_MAX_WORKERS")["DRIVE_MAX_WORKERS"] or 0)
    for req in reqs:
        version = req.stem
        if f"{role_prefix}{version}" in busy:
            continue   # the running one ends first; the request waits
        if workers >= cap:
            print(f"{role_prefix}{version}: waits for a chantier ({workers}/{cap})")
            return
        try:
            print(f"{role_prefix}{version} → {start(version)}")
        except RuntimeError as e:
            print(f"{role_prefix}{version}: {e}")
        return


# The release notes (L5 § Release gates 4): FR and EN at the head of the branch.
NOTES_DIR = "frontend/content/release-notes"
# His statement that the notes cover the commits since their last edit (the
# Livraison's « Les notes couvrent… », bin/console writes it): {"releases":
# {<version>: {prs: [n], shas: [sha], at}}}, relative to the home.
NOTES_OK_FILE = "operating/release-notes-ok.json"
# An issue of notes on the milestone (governor.md: Marketing's, opened for the
# notes): its title names them, or Marketing's issue says « notes ».
NOTES_TITLE = re.compile(r"release[-\s]?notes|notes de (?:la )?release", re.I)


def notes_issue(i: dict) -> bool:
    """Whether an issue (gh's title, labels) is a work of the release's notes."""
    title = i.get("title") or ""
    return bool(NOTES_TITLE.search(title) or (
        any(lb.get("name") == "dept:marketing" for lb in i.get("labels") or [])
        and re.search(r"\bnotes\b", title, re.I)))


def _igit(checkout, *args, timeout=30) -> str:
    out = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, encoding="utf-8", errors="replace",
                         timeout=timeout)
    if out.returncode != 0:
        raise RuntimeError(f"git {args[0]}: {out.stderr.strip()[:200]}")
    return out.stdout


def docs_only(paths: list[str]) -> bool:
    """Paths no build or test consumes: scripts/ci-run-status.sh's allowlist
    (frontend/content ships, so it is not docs)."""
    return bool(paths) and all(p.startswith(("docs/", ".scopes/", ".claude/")) or ("/" not in p and p.endswith(".md"))
                               for p in paths)


def notes_paths(ver: str) -> list[str]:
    return [f"{NOTES_DIR}/v{ver}.md", f"{NOTES_DIR}/v{ver}.en.md"]


def notes_after(head: str, ver: str, checkout) -> dict:
    """The release notes at the head in the product's checkout: `missing` (the
    files absent), `last` (the notes' last edit, "" if never), `after` (the
    commits since that edit that change more than docs, {sha, pr, subject},
    oldest first). RuntimeError or TimeoutExpired when git can't say."""
    paths = notes_paths(ver)
    present = set(_igit(checkout, "ls-tree", "--name-only", head, "--", *paths).split())
    last = _igit(checkout, "log", "-1", "--format=%H", head, "--", *paths).strip()
    after = []
    if last:
        for chunk in _igit(checkout, "log", "--reverse", "--format=%x1e%H%x1f%s", "--name-only",
                           f"{last}..{head}").split("\x1e")[1:]:
            line, _, names = chunk.partition("\n")
            sha, _, subj = line.partition("\x1f")
            files = [f for f in names.splitlines() if f.strip()]
            if not files or docs_only(files):
                continue
            nums = re.findall(r"\(#(\d+)\)", subj)
            after.append({"sha": sha, "pr": int(nums[-1]) if nums else None, "subject": subj[:140]})
    return {"missing": [p.rsplit("/", 1)[1] for p in paths if p not in present], "last": last, "after": after}


# The metrics ledger (L5 § Release gates): a release's head adds a row to
# METRICS_LEDGER and touches nothing else, on a parent with a green full
# `make ci` on a clean tree, the record scripts/ci.sh writes in
# logs/ci/runs/<sha>.full of the worktree it ran in (any worktree of the
# product's checkout). The Livraison checks it (bin/console); bin/publish proves
# with it that main's squash of the release was tested.
METRICS_LEDGER = "docs/architecture/metrics-history.md"


def ci_run(checkout, sha: str) -> dict | None:
    """The full `make ci` record of a commit, from whichever worktree of
    `checkout` ran it: {result, dirty, date, failed, tree (the worktree's
    name)}; a green run on a clean tree wins over a red or dirty one."""
    found = []
    for line in _igit(checkout, "worktree", "list", "--porcelain").splitlines():
        if not line.startswith("worktree "):
            continue
        p = Path(line[9:]) / "logs/ci/runs" / f"{sha}.full"
        if p.is_file():
            rec = dict(l.partition("=")[::2] for l in p.read_text(errors="replace").splitlines() if "=" in l)
            found.append({"result": rec.get("result", ""), "dirty": rec.get("dirty") != "false", "date": rec.get("date", ""),
                          "failed": rec.get("failed", ""), "tree": Path(line[9:]).name})
    return max(found, key=lambda r: (r["result"] == "green" and not r["dirty"], r["date"])) if found else None


def ledger_facts(checkout, head: str) -> dict:
    """The ledger commit at `head`: {commit, only_ledger (it changes
    METRICS_LEDGER alone), row (the row it adds: `make ci`'s `_in preparation_`
    or a frozen `v<x.y.z>`, "" if none), parent, run (ci_run of the parent)}.
    RuntimeError or TimeoutExpired when git can't say."""
    files = [f for f in _igit(checkout, "diff-tree", "--no-commit-id", "--name-only", "-r", head).splitlines() if f]
    patch = _igit(checkout, "show", "--format=", head, "--", METRICS_LEDGER)
    parent = _igit(checkout, "rev-parse", f"{head}^").strip()
    row = re.search(r"^\+\| (_in preparation_|v\d[\w.\-]*) \|", patch, re.M)
    return {"commit": head, "only_ledger": files == [METRICS_LEDGER], "row": row[1] if row else "",
            "parent": parent, "run": ci_run(checkout, parent)}


def notes_ok_load() -> dict:
    """{version: {prs, shas, at}}: the commits he said the notes cover."""
    try:
        got = json.loads((HOME / NOTES_OK_FILE).read_text()).get("releases", {})
    except (OSError, ValueError, AttributeError):
        return {}
    return got if isinstance(got, dict) else {}


def notes_left(ver: str, after: list[dict]) -> list[dict]:
    """The commits of `after` he hasn't said the notes cover (by PR number, a rebase keeps it, or sha)."""
    ok = notes_ok_load().get(ver) or {}
    return [c for c in after if c["pr"] not in (ok.get("prs") or []) and c["sha"] not in (ok.get("shas") or [])]


def notes_what(missing: list[str], left: list[dict]) -> str:
    """What the notes miss, in the words of « Régénérer les notes » (bin/console)."""
    return (f"notes absentes ({', '.join(missing)})" if missing else
            "changements non couverts " + ", ".join(f"#{c['pr']}" if c["pr"] else c["sha"][:8] for c in left))


def standing_blockers(doc, ans: dict) -> list[str]:
    """The review's blockers not resolved by a later round nor accepted by him
    (`ans`: answers(…, "review", v, "finding"))."""
    return [f["id"] for f in (doc or {}).get("findings") or []
            if isinstance(f, dict) and f.get("severity") == "blocker" and f.get("status") != "resolved"
            and ((ans or {}).get(f.get("id")) or {}).get("answer") != "accept"]


def close_next(v: str, f: dict) -> dict:
    """The Livraison's next step for a release (improve-2026-10-08-d18): the
    first of its conditions not held, from `f` (bin/release-watch close_facts):
    a) a PR open onto release/<v> → wait for it;
    b) a provisional name (PROVISIONAL) → action `number`, once per release
       (`number_request`, bin/release-watch's state): nothing else moves it
       until the governor has numbered it (bin/release-rename --number);
       then the notes absent or older than a non-docs change he didn't say
       they cover, with no request of them on this head (<v>.notes.json) and
       no issue of notes open on the milestone → action `notes`;
    c) no review written, or a blocker of it he hasn't accepted → wait;
    d) the branch behind origin/main, the PR to main missing, a draft or in
       conflict → wait for the sync, the mise au carré;
    e) no final make ci waiting, running or answered on the head → action
       `ci`; an `error` as the head's only answer → action `ci` again, key
       `ci-retry` (one relaunch, one).
    The mise au carré's labels and milestones hold nothing: they don't move
    the head. Returns {step a-e or done, action number|notes|ci|None, key (the
    gesture, once per head), why}; for `notes`, `what` too."""
    head = f["head"]

    def wait(step, why):
        return {"step": step, "action": None, "key": None, "why": why}

    if f["prs_onto"] is None:
        return wait("a", f"PRs onto release/{v} unknown (gh failed)")
    if f["prs_onto"]:
        return wait("a", f"PR open onto release/{v}: " + ", ".join(f"#{n}" for n in f["prs_onto"]))
    if PROVISIONAL.fullmatch(v):
        if req := f.get("number_request"):
            return wait("b", f"{v} not numbered yet: asked of the governor {req.get('at')}")
        return {"step": "b", "action": "number", "key": "number", "why": f"{v} not numbered yet: numbered before its notes"}
    N = f["notes"]
    if N.get("error"):
        return wait("b", f"release notes unreadable at {head[:8]}: {N['error']}")
    left = f["notes_left"]
    if N["missing"] or left:
        what = notes_what(N["missing"], left)
        req = f.get("notes_request") or {}
        if req.get("head") == head and req.get("last") == N["last"]:
            return wait("b", f"{what}: requested {req.get('at')} on this head")
        if f["notes_work"] is None:
            return wait("b", f"{what}: open issues of the milestone unknown (gh failed)")
        if f["notes_work"]:
            return wait("b", f"{what}: notes work open " + ", ".join(f"#{n}" for n in f["notes_work"]))
        return {"step": "b", "action": "notes", "key": "notes", "why": what, "what": what}
    if not f["review"]:
        return wait("c", "no review written")
    if f["blockers"]:
        return wait("c", "review blocker(s) he hasn't accepted: " + ", ".join(f["blockers"]))
    tm = f.get("to_main")
    if f["behind_main"] is None:
        return wait("d", "gap with origin/main unknown")
    if f["behind_main"]:
        return wait("d", f"release/{v} behind origin/main: the sync rebases it")
    if not tm:
        return wait("d", "no PR to main: the mise au carré opens it")
    if tm.get("isDraft"):
        return wait("d", f"PR to main #{tm.get('number')} is a draft")
    if tm.get("mergeable") == "CONFLICTING":
        return wait("d", f"PR to main #{tm.get('number')} in conflict")
    if f["pending"]:
        return wait("e", "final make ci waiting or running: " + ", ".join(f"`{r.get('id')}`" for r in f["pending"]))
    on_head = [r for r in f["results"] if head and head in (r.get("sha"), r.get("ledger_commit"))]
    if not on_head:
        return {"step": "e", "action": "ci", "key": "ci", "why": f"no final make ci on {head[:8]}"}
    last = on_head[-1]
    st = last.get("status")
    # Not a test failure, and nothing moves the head to ask again: an error, a worker's refusal
    # (a PR opened then closed while it waited), a stale answer, a green whose ledger row
    # wasn't pushed. One relaunch on the head, as for an error; red is the governor's round.
    if (st in ("error", "refused", "stale") or st == "green" and not last.get("ledger_commit")) and len(on_head) == 1:
        return {"step": "e", "action": "ci", "key": "ci-retry",
                "why": f"final make ci `{last.get('id')}` {st} on {head[:8]}: one relaunch"}
    return {"step": "done" if st == "green" and last.get("ledger_commit") else "e", "action": None, "key": None,
            "why": f"final make ci `{last.get('id')}` {st} on {head[:8]}"
                   + ("" if len(on_head) == 1 else f" ({len(on_head)} runs)")}
