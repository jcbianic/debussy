"""_tick_land — step 2c of the heartbeat: the improvements that are done go into main (private to `heartbeat`).

Every finished improve-<id> branch goes into main through bin/land (AGENTS.md § Procedure), no governor wake: Guildery
upkeep, not a chantier and no tokens, before the kill-switch, whatever PAUSE, NO_BUILD or the quota say; regular ticks only
(a followup stays quick for the Director). One branch per pass, the longest-waiting first, LAND_LOCK_WAIT_S=0 (a busy
lock: next pass). A branch is left alone

  - while a session of its role runs, or if its latest run is not `done` (failed, lost, stopped: the governor's);
  - if it has no commit ahead of main;
  - if runtime/land.hold/<slug> exists: the governor reads it first and lands it by hand, one `from: land` mail to him per
    head, which is then written in the hold file, so the branch moving re-arms it;
  - if it was refused at its current head: runtime/land/<slug> keeps "<code> <head>" of its last refusal. Exit 1 is
    retried next pass, and so is 3 (a check or the tests failed: under load a red run is often not the branch's) up to
    LAND_RETRIES more times on the same head; 4 (the home's changes) is one notice to the Director; any other code (2
    conflict, 5 reverted, 3 once its retries are spent) one `from: land` mail to the governor, who owns the branch from
    there (governor.md § Landing queue: he rebases or fixes it and lands it in that wake, it never waits for the Director).
    Once per slug, code and head: the branch moving (a fix, a rebase) re-arms it.

Skipped while operating/NO_IMPROVE exists (Director's directive 2026-10-08): nothing lands, no held or proof mail.

Two gates stand before a landing. Proof (proposal 2026-10-06-d2): a card framed with a `proof` (types), or of kind ux, lands
once bridge/review/<slug>.md, its delivered proof, is in the home; until then one `from: land` mail per head
(runtime/land.proof/<slug>); no valid operating/proofs.json, no card or no proof: no gate. Validation (proposal
2026-11-02-d1): a card of kind ux lands only once the Director validated its before/after pair in the console (« À
valider »): runtime/land.valid/<slug> exists then (it holds the patch id at validation, a record only: a rebase or a fix
after it never asks him again, Director 2026-11-05); until it exists, no landing and no mail (the board shows it to him),
one log line per head.

An orchestrated card (memory/log/cards/<id>.jsonl armed orchestrated, guildery.service.card_journal) builds in the same worktree and
branch, improve-<id>, but its readiness is its journal's, not a session's end: its branch is taken once the journal says `ready`
and no run of its session card-<id> goes, whether or not an improve-<id> session ever ran. The gates are the same; what the land
mails say goes to its session by Sessions.tell (the last run of card-<id>), to the governor only if no such run exists
(or, SUP-14, to the Board Master's inbox while it holds the escalations: guildery.service._tick_escalate). A landing
(exit 0) is told to the session too, for its last `say update`. The hold and the code 4 keep their path. A refusal by exit 2
(the rebase conflicts) does not wake the session first: the tick opens a short session `card-rebase-<id>` in the card's worktree
(operating/prompts/card-rebase.md: git rebase main, resolve, bin/test --fast, commit; no journal, never bin/land), budget
CARD_REBASE_BUDGET_USD, its state in runtime/land.rebase/<slug>.json (tries, head, run, err). Each pass reads its outcome: a
run still going is left alone; a held spawn (run "") is retried, no tell; a moved head is landed again by the usual re-arm
(the state goes with the landing, exit 0); an unmoved head, a run that did not end `done`, or a rebase left in progress (aborted
first, `git rebase --abort`) is told to the session once, as the old exit-2 tell with the short session's failure. REBASE_TRIES
(2) short sessions per card, then the old tell with « 2 tries spent ». It is told as before when the card has no worktree,
no session or no prompt.

Next to it, the improve queue (proposal 2026-10-06-d24): a Go that bin/guildery spawn refused for a full pool waits in
runtime/improve-queue/<id>; once a place frees (m < IMPROVE_MAX and w + m < POOL_MAX) the oldest becomes one `from:
improve-queue` mail to the governor, « relance improve-<id> », and its file is removed. One per regular tick.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from guildery.domain import supervision
from guildery.repository.git import GitError
from guildery.service import _tick_escalate
from guildery.service._tick_pass import Pass, Ports
from guildery.service.sessions import SessionError


REBASE_PROMPT = "operating/prompts/card-rebase.md"
REBASE_TRIES = 2   # short sessions card-rebase-<id> per card, the Director's choice (2026-11-06), then the orchestrator is told
LAND_RETRIES = supervision.LAND_RETRIES   # extra runs of a branch whose tests failed (exit 3) at the same head, before the governor is woken


def land(p: Pass, x: Ports) -> None:
    if not (p.dry or p.followup):
        x.run([str(p.bin / "land"), "--due"], {})   # idempotent: a whole suite for the landings waiting 5 or 20 min (service.land)
    if p.followup:
        return p.step("2c land: skipped (--followup)")
    if p.switches.on("NO_IMPROVE"):
        return p.step("2c land: skipped (operating/NO_IMPROVE)")
    p.step("2c land: the longest-waiting ready improve-* branch")
    _land_improvements(p, x)


def _git(x: Ports, *args: str) -> str:
    try:
        return x.git.read(*args)
    except GitError:
        return ""


def _card(p: Pass, slug: str) -> tuple[bool, str]:
    """The card of an improvement (memory/log/proposals): whether it asks for a proof, and its kind; none: (False, "")."""
    pid = slug.removeprefix("improve-")
    last = None
    for f in sorted((p.home / "memory/log/proposals").glob("*.json")):
        try:
            text = f.read_text(errors="replace")
        except OSError:
            continue
        if f'"{pid}"' not in text:
            continue
        try:
            doc = json.loads(text)
        except ValueError:
            continue
        items = doc.get("proposals") if isinstance(doc, dict) else None
        for item in items if isinstance(items, list) else ():
            if isinstance(item, dict) and item.get("id") == pid:
                last = item
    if last is None:
        return False, ""
    proof = last.get("proof")
    types = (proof.get("types") if isinstance(proof, dict) else None) or []
    kind = last.get("kind")
    return (len(types) > 0 if isinstance(types, (list, dict, str)) else False), kind if isinstance(kind, str) else ""


def _proofs_valid(p: Pass) -> bool:
    try:
        doc = json.loads((p.home / "operating/proofs.json").read_text())
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and doc.get("version") == 1 and isinstance(doc.get("types"), list)


def _refusal(state: str) -> tuple[str, str, int]:
    """runtime/land/<slug> = "<code> <head> <tries>" (tries: consecutive exit-3 runs at that head; absent: 0)."""
    code, at, tries = (state.split() + ["", "", ""])[:3]
    return code, at, int(tries) if tries.isdigit() else 0


def _read(path: Path) -> str:
    try:
        return path.read_text().rstrip("\n")
    except OSError:
        return ""


def _orchestrated(x: Ports) -> dict[str, tuple[object, str | None, bool]]:
    """improve-<id> -> (the journal, the id of the latest run of card-<id> or None, whether a run of it or of its card-rebase-<id> goes), for each orchestrated card."""
    journals = x.cards.journals() if x.cards is not None else {}
    rows = sorted((str(r.raw.get("started_at") or ""), r.role, r.id, str(r.raw.get("status") or ""))
                  for r in x.sessions.list(settle=False) if str(r.raw.get("role") or "").startswith("card-"))
    last: dict[str, tuple[str, str]] = {}
    for _, role, rid, status in rows:
        last[role] = (rid, status)
    return {f"improve-{k}": (j, last.get(f"card-{k}", (None, ""))[0],
                             "running" in (last.get(f"card-{k}", (None, ""))[1], last.get(f"card-rebase-{k}", (None, ""))[1]))
            for k, j in journals.items() if j.mode == "orchestrated"}


def _say(p: Pass, x: Ports, slug: str, key: str, text: str, owner: str | None, orchestrated: bool = False) -> None:
    """What bin/land or the gates have to say about `slug`: told to its orchestrator's last run (`owner`, Sessions.tell with sender
    `engine`, whose header says it is a relay: queued on disk even when no resume is possible) or, with no such run, a `from: land`
    mail to the governor; for an orchestrated card with no run, an escalation (_tick_escalate: the Board Master's inbox while it
    holds them, SUP-14)."""
    if owner is None:
        mail = f"from: land\n\n{text}\n"
        if not orchestrated:
            return p.post("governor", key, mail)
        if _tick_escalate.escalate(p, x, "land", key, slug.removeprefix("improve-"), mail) == "boardmaster":
            p.log(f"land: {slug} {key.split('-', 1)[0]}, told to the boardmaster")
        return
    try:
        x.sessions.tell(owner, f"From bin/land, through the tick: {text}", sender="engine")
        p.log(f"land: {slug} told to {owner}")
    except SessionError as e:   # the message is already queued unless it was invalid (2)
        p.log(f"land: tell {slug} to {owner} {'held' if e.code == 3 else 'failed'} ({e.code}): {e.reason}")


def _journal(p: Pass, x: Ports, cid: str, why: str, run: str) -> None:
    """One `run` line, event rebase, from the engine in the card's journal (why: lancé, résolu, rendu à l'orchestrateur; run: the
    short session's id). A refusal or any failure of the write is one line of tick.log: the landing goes on."""
    if x.cards is None:
        return
    try:
        x.cards.record(cid, "run", "engine", event="rebase", why=why, **({"run": run} if run else {}))
    except Exception as e:
        p.log(f"land: {cid} run line rebase not written ({type(e).__name__}: {e})")


def _rebase_state(p: Pass, slug: str) -> dict:
    try:
        doc = json.loads((p.runtime / "land.rebase" / f"{slug}.json").read_text())
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def _rebase_write(p: Pass, slug: str, state: dict) -> None:
    p.mkdir(p.runtime / "land.rebase")
    p.write(p.runtime / "land.rebase" / f"{slug}.json", json.dumps(state) + "\n")


def _rebase_session(p: Pass, x: Ports, slug: str, err: str):
    """Start `card-rebase-<id>` in the card's worktree on its prompt (operating/prompts/card-rebase.md: the worktree, the branch and
    bin/land's refusal filled in). Raises SessionError (3: held, the caller retries) or OSError (no prompt)."""
    worktree = p.home / ".worktrees" / slug
    template = (p.home / REBASE_PROMPT).read_text()
    prompt = template.replace("{{WORKTREE}}", str(worktree)).replace("{{BRANCH}}", slug).replace("{{REFUSAL}}", err)
    return x.sessions.open(f"card-rebase-{slug.removeprefix('improve-')}", prompt, cwd=str(worktree),
                           budget_usd=p.settings.number("CARD_REBASE_BUDGET_USD", 3))


def _rebase_open(p: Pass, x: Ports, slug: str, head: str, err: str) -> str | None:
    """A branch bin/land refused on a conflict (exit 2): a short session `card-rebase-<id>` instead of waking the orchestrator,
    its state in runtime/land.rebase/<slug>.json. None: handled, nothing to tell (opened, or held for the next pass: state with
    run ""). A text, "" or not: the orchestrator is told as before, with the text after the refusal (no worktree or prompt, a
    spawn refused for another reason than a hold, the tries spent)."""
    if not (p.home / ".worktrees" / slug).is_dir() or not (p.home / REBASE_PROMPT).is_file():
        return ""
    tries = int(_rebase_state(p, slug).get("tries") or 0)
    cid = slug.removeprefix("improve-")
    if tries >= REBASE_TRIES:
        return f"The short session card-rebase-{cid} already had its {REBASE_TRIES} tries on this card ({REBASE_TRIES} tries spent): it is yours."
    state = {"tries": tries + 1, "head": head, "run": "", "err": err}
    try:
        state["run"] = _rebase_session(p, x, slug, err).id
    except OSError:
        return ""
    except SessionError as e:
        if e.code != 3:
            p.log(f"land: card-rebase-{cid} not opened ({e.code}): {e.reason}")
            return f"The short session card-rebase-{cid} could not be opened ({e.reason}): it is yours."
        p.log(f"land: card-rebase-{cid} held ({e.reason}), next pass")
    else:
        p.log(f"land: {slug} refused at {head[:12]} (exit 2), card-rebase-{cid} opened ({state['run']})")
        _journal(p, x, cid, "lancé", state["run"])
    _rebase_write(p, slug, state)
    return None


def _rebase_pending(worktree: Path) -> bool:
    """Whether the worktree's git directory holds a rebase in progress (a `.git` file `gitdir: <path>`)."""
    marker = _read(worktree / ".git")
    gitdir = Path(marker.removeprefix("gitdir:").strip()) if marker.startswith("gitdir:") else worktree / ".git"
    return (gitdir / "rebase-merge").is_dir() or (gitdir / "rebase-apply").is_dir()


def _rebases(p: Pass, x: Ports, orch: dict, heads: dict[str, str]) -> None:
    """Read each short session's outcome (runtime/land.rebase/*.json), before the landings. A held spawn (run "") is retried; a
    run that goes is left alone; once it ended, a moved head is left to the usual re-arm, and an unmoved head, a run that is
    not `done` or a rebase left in progress (aborted first) is told once to the card's orchestrator, who owns the branch from there."""
    files = sorted((p.runtime / "land.rebase").glob("*.json"))   # glob on a missing folder: empty
    if not files:
        return
    runs = {r.id: str(r.raw.get("status") or "") for r in x.sessions.list(settle=False)}
    for f in files:
        slug = f.stem
        state = _rebase_state(p, slug)
        if slug not in heads or slug not in orch or not state:   # landed or dropped elsewhere: nothing to follow
            p.remove(f)
            continue
        journal, owner, _ = orch[slug]
        cid, head, run, err = slug.removeprefix("improve-"), heads[slug], str(state.get("run") or ""), str(state.get("err") or "")
        if state.get("said"):
            continue
        if not run:   # a spawn that was held: the same try again (the tries count it once)
            if state.get("head") != head:
                continue
            try:
                state["run"] = _rebase_session(p, x, slug, err).id
            except (OSError, SessionError) as e:
                p.log(f"land: card-rebase-{cid} still held: {getattr(e, 'reason', e)}")
                continue
            _rebase_write(p, slug, state)
            p.log(f"land: {slug} card-rebase-{cid} opened ({state['run']}), was held")
            _journal(p, x, cid, "lancé", state["run"])
            continue
        status = runs.get(run, "")
        if status == "running":
            continue
        worktree = p.home / ".worktrees" / slug
        aborted = _rebase_pending(worktree)
        if aborted:
            x.run(["git", "-C", str(worktree), "rebase", "--abort"], {})
            p.log(f"land: {slug} left mid-rebase by card-rebase-{cid}, aborted")
        if not aborted and state.get("head") != head:   # the branch moved: the re-arm lands it
            if status == "done":
                _journal(p, x, cid, "résolu", run)
                _rebase_write(p, slug, {**state, "said": True})
            continue
        why = "its run did not end done" if status != "done" else "the branch is where it was"
        _say(p, x, slug, f"land-{slug}",
             f"`bin/land {slug}` refused, exit 2, at {str(state.get('head'))[:12]}: {err}\n\n"
             f"The short session card-rebase-{cid} (run {run}) did not resolve it ({why}"
             f"{', its rebase was left in progress and aborted' if aborted else ''}). Rebase or fix the branch in its worktree and commit: "
             "the tick leaves this head alone until the branch moves, then lands the new one.", owner, journal is not None)
        _journal(p, x, cid, "rendu à l'orchestrateur", run)
        _rebase_write(p, slug, {**state, "said": True})


def _land_improvements(p: Pass, x: Ports) -> None:
    land_dir = p.runtime / "land"
    p.mkdir(land_dir)
    # Each improve role's latest run (started_at order) and whether one still runs.
    rows = sorted((str(r.raw.get("role") or ""), str(r.raw.get("started_at") or ""), str(r.raw.get("status") or ""))
                  for r in x.sessions.list(settle=False) if str(r.raw.get("role") or "").startswith("improve-"))
    last: dict[str, str] = {}
    running: set[str] = set()
    for role, _, status in rows:
        last[role] = status
        if status == "running":
            running.add(role)
    orch = _orchestrated(x)
    ready: list[tuple[int, str]] = []
    refs = _git(x, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads/improve-*")
    if not p.dry:
        _rebases(p, x, orch, {line.partition(" ")[0]: line.partition(" ")[2] for line in refs.splitlines()})
    for line in refs.splitlines():
        slug, _, head = line.partition(" ")
        if not slug or "/" in slug:
            continue
        journal, owner, goes = orch.get(slug, (None, None, False))
        if journal is not None:   # an orchestrated card: its journal says ready and its session is not at work (a last commit may come)
            if goes or not journal.ready or slug in running:
                continue
        elif slug in running or last.get(slug) != "done":
            continue
        ahead = _git(x, "rev-list", "--count", f"main..{head}")
        if not ahead.isdigit() or int(ahead) <= 0:
            continue
        hold = p.runtime / "land.hold" / slug
        if hold.exists():
            if _read(hold) == head:
                continue
            p.post("governor", f"held-{slug}",
                   f"from: land\n\n{slug} is done, held for your review at {head[:12]}: `git diff main...{slug}`, then "
                   f"`bin/land {slug}` and `rm runtime/land.hold/{slug}`.\n\n"
                   "The tick does not land it; this mail comes once per head (governor.md § Improvements, land.hold).\n")
            p.write(hold, head + "\n")
            p.log(f"land: held {slug} notified")
            continue
        code, at, tries = _refusal(_read(land_dir / slug))
        if code and code != "1" and at == head and not (code == "3" and tries < LAND_RETRIES):
            continue
        proof, kind = _card(p, slug)
        # Proof gate: a card framed with a `proof` (types), or of kind ux, lands once its delivered proof is in the home.
        if not (p.home / "bridge/review" / f"{slug}.md").exists() and _proofs_valid(p) and (proof or kind == "ux"):
            if _read(p.runtime / "land.proof" / slug) == head:
                continue
            p.mkdir(p.runtime / "land.proof")
            _say(p, x, slug, f"proof-{slug}",
                 f"{slug} is done, preuve manquante at {head[:12]}: its card asks for a proof and bridge/review/{slug}.md is not in the home. "
                 + (f"Deposit the note with `bin/guildery card {slug.removeprefix('improve-')} proof <file> --note`: the journal says ready, the tick lands it then."
                    if journal is not None else "Resume its improve session to deliver it, or write the note yourself with the reason (governor.md § Improvements).")
                 + f"\n\nThe tick does not land it until the note is there; this {'comes' if journal is not None else 'mail comes'} once per head.", owner, journal is not None)
            p.write(p.runtime / "land.proof" / slug, head + "\n")
            p.log(f"land: {slug} waits for its proof, notified")
            continue
        # Validation gate: a ux card waits for the Director's Valider.
        if kind == "ux":
            if not _read(p.runtime / "land.valid" / slug):
                if _read(p.runtime / "land.wait" / slug) != head:
                    p.mkdir(p.runtime / "land.wait")
                    p.write(p.runtime / "land.wait" / slug, head + "\n")
                    p.log(f"land: {slug} waits for the Director's validation (À valider)")
                continue
        ready.append((p.mtime(land_dir / slug) or 0, slug))
    if not ready:
        return
    slug = min(ready)[1]
    more = len(ready) - 1
    if p.dry:
        p.act(p.bin / "land", slug)
        return p.log(f"land: {slug} next, {more} more ready")
    code, out = x.run([str(p.bin / "land"), slug], {"LAND_LOCK_WAIT_S": "0"})
    out = out.rstrip("\n")
    p.append_log("\n".join("    " + line for line in out.split("\n")))
    head = _git(x, "rev-parse", "-q", "--verify", f"refs/heads/{slug}")
    lines = out.split("\n")
    err = next((line for line in lines if ": refused (" in line), lines[-1])
    # The state first: whatever happens next, this head is not tried again.
    journal, owner, _ = orch.get(slug, (None, None, False))
    if code == 0:
        p.remove(land_dir / slug, p.runtime / "land.valid" / slug, p.runtime / "land.wait" / slug, p.runtime / "land.rebase" / f"{slug}.json")
        if journal is not None:
            _say(p, x, slug, f"landed-{slug}", f"bin/land {slug} landed (exit 0): post your last `say update`.", owner, True)
    else:
        _, at, tries = _refusal(_read(land_dir / slug))
        tries = tries + 1 if code == 3 and at == head else 0
        p.write(land_dir / slug, f"{code} {head} {tries}\n")
    if code == 3 and tries < LAND_RETRIES:
        p.log(f"land: {slug} refused at {head[:12]} (exit 3), retry {tries}/{LAND_RETRIES} before the governor: {err}")
    elif code == 4:
        text = (f"bin/land {slug} (amélioration) refusé, code 4 : {err} — rien de fusionné (ou le stash est resté dans la home). "
                f"Nettoie la home, puis bin/land {slug} : le tick ne le retente pas tant que la branche n'a pas bougé.")
        if not x.notify(text):
            p.log(f"land: notify failed for {slug}")
    elif code not in (0, 1):
        note = _rebase_open(p, x, slug, head, err) if code == 2 and journal is not None and owner is not None else ""
        if note is not None:
            _say(p, x, slug, f"land-{slug}",
                 f"`bin/land {slug}` refused, exit {code}, at {head[:12]}: {err}\n\n"
                 + (f"{note}\n\n" if note else "")
                 + ("Rebase or fix the branch in its worktree and commit: the tick leaves this head alone until the branch moves, then lands the new one."
                    if journal is not None else "The tick leaves this head alone until the branch moves (governor.md § Improvements)."), owner, journal is not None)
    p.log(f"land: {1 if code == 0 else 0} landed ({slug} exit {code}), {more} more ready")


def improve_queue(p: Pass, x: Ports) -> None:
    if p.followup:
        return
    if p.switches.on("NO_IMPROVE"):
        return p.step("2c improve-queue: skipped (operating/NO_IMPROVE)")
    pool = x.sessions.pool()
    if pool.queued <= 0:
        return p.step("2c improve-queue: empty")
    workers = len(x.sessions.list(settle=False, status="running", workers=True))
    total = workers + pool.running
    improve_max, pool_max = int(p.settings.number("IMPROVE_MAX")), int(p.settings.number("POOL_MAX"))
    if pool.running >= improve_max or total >= pool_max:
        return p.step(f"2c improve-queue: {pool.queued} waiting, pool full (improve {pool.running}/{improve_max}, total {total}/{pool_max})")
    qdir = Path(p.settings.get("IMPROVE_QUEUE_DIR") or p.runtime / "improve-queue")
    oldest = min(((f.stat().st_mtime, f.name) for f in qdir.iterdir() if f.is_file()), default=(0, ""))[1]
    p.step(f"2c improve-queue: relaunch improve-{oldest} (improve {pool.running}/{improve_max}, total {total}/{pool_max}, {pool.queued} waiting)")
    try:
        since = (qdir / oldest).read_bytes()[:40].decode(errors="replace")
    except OSError:
        since = ""
    since = re.sub(r"\n+$", "", since) if since else ""
    p.post("governor", f"improve-queue-{oldest}",
           f"from: improve-queue\n\nrelance improve-{oldest} : une place est libre (auto-amélioration {pool.running}/{improve_max}, "
           f"total {total}/{pool_max}). Son Go attendait depuis {since or '?'}, refusé pour pool plein ; lance-le maintenant "
           "(governor.md § Improvements).\n")
    p.remove(qdir / oldest)
    p.log(f"improve-queue: improve-{oldest} relaunched, {pool.queued - 1} more waiting")
