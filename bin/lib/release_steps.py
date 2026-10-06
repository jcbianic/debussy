"""release_steps — the steps of a release run as sessions (Director 2026-10-02).

At the beginning, the **grill** (bin/grill): the Guildery's plan put to the
Director as questions. Nothing is built on a release until its grill passes:
every high-stakes question has an answer that settles it (not « plus tard » or
« à creuser ») and Product has applied it (`grill_gate`, enforced by
bin/build), unless the Director waived it for that release: bridge/grills/
<x.y.z>.waived, his reason (a release already built before the gate existed).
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
bin/grill, bin/release-review, bin/straighten and bin/postmortem.

A **topic grill** (bin/grill topic, Director 2026-10-03) shares bridge/grills/
but is no release step: its name `topic-<slug>` (TOPIC) never matches
VERSION, so no step, gate, judge or auto mode ever reads it as a release.
"""
import json
import re
import subprocess
import tempfile
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent.parent
INBOX, OUTBOX = HOME / "bridge/inbox", HOME / "bridge/outbox"
SESSIONS = HOME / "runtime/sessions"
GRILLS = HOME / "bridge/grills"            # bin/grill
REVIEWS = HOME / "bridge/release-reviews"  # bin/release-review
STRAIGHTEN = HOME / "bridge/straighten"    # bin/straighten
ARCHIVES = HOME / "bridge/archives"        # bin/postmortem: <x.y.z>.release.json parks a release
# A release's name. `topic-…` is a topic grill's (TOPIC), never a release.
VERSION = re.compile(r"(?!topic-)[\w.\-]{1,40}")
TOPIC = re.compile(r"topic-[a-z0-9](?:[a-z0-9\-]{0,38}[a-z0-9])?")
# An auto lot's key (bin/console's version auto-<date>[-<n>]): its branch is
# auto/<date>[-<n>], it has no milestone (improve-2026-10-06-d32: bin/tick
# syncs it on main like a release).
AUTO_LOT = re.compile(r"auto-(\d{4}-\d{2}-\d{2}(?:-\d+)?)")
UNSETTLED = ("later", "dig")   # an answer that leaves the question open
TALK_MAX_CHARS = 60_000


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
    msgs: oldest first, flat dicts (box_messages, or bin/console's messages)."""
    out = {}
    for m in msgs:
        if m.get(step) == version and m.get(key):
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
    exists and each high-stakes question has a settling answer Product has
    handled."""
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
    return {"open": not parts, "reason": "questions à enjeu fort " + " ; ".join(parts) if parts else "",
            "unanswered": unanswered, "pending": pending}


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
        roster = {d["id"] for d in json.loads((HOME / "departments/roster.json").read_text())["departments"]}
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


def milestone(repo: str, version: str) -> str:
    """The milestone's title (`1.3.11` or `v1.3.11`), "" if none or GitHub fails."""
    out = subprocess.run(["gh", "api", f"repos/{repo}/milestones?state=all&per_page=100"],
                         capture_output=True, text=True, timeout=60)
    try:
        return next((m["title"] for m in json.loads(out.stdout) if m["title"].lstrip("v") == version), "")
    except (ValueError, TypeError, KeyError):
        return ""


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
