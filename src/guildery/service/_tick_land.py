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
    Once per slug, code and head: the branch moving (a fix, a rebase) re-arms it. Exception: a code 2 of an orchestrated card
    with a worktree first opens a short session card-rebase-<id> (REBASE_TRIES=2 a card, REBASE_USD=3, state
    runtime/land.rebase/<slug>), nobody told, the card neither landed nor driven while it runs; if it ends with the head
    unchanged (its half-done rebase aborted) or the tries are spent, the card's session hears of it as for any other code.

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
mails say goes to its session, the identity card-<id> (Identities.send, awaited: guildery.service.identities), to the governor
only if no run of it exists or its session is closed (or, SUP-14, to the Board Master's inbox while it holds the escalations:
guildery.service._tick_escalate). A landing (exit 0) is told to the session too, for its last `say update`, then its session is
closed as a drain (`delivered`: that last turn runs, then the cards step finds it idle and closed). The hold and the code 4 keep
their path. A card with a context (journal armed context != "", Tempo) is never landed: no land, no proof mail, no tell (its
PR is `pr`'s), and its session is not closed here (see _tick_cards).

Step 2c pr, next to land: that card, once its journal says `ready` and no run of card-<id> goes, is delivered as a PR the Director
merges (never the tick). In the worktree card_journal.build made, <INKLYNE_DIR>/.worktrees/<branch>, on the branch of its last `build`
line, <id>-<tag>-<slug> (<tag> the context's branches.tag; a line naming another shape waits, said once), through the context file
(<INSTANCE_DIR>/contexts/<context>.json): `git fetch origin <pr_target>`, `git rebase origin/<pr_target>`, the context's `test`
(a delay at most for each command), `git push origin refs/heads/<branch>:refs/heads/<branch>` (that branch alone, never forced), `gh pr
create --repo <repo.github> --base <pr_target> --head <branch>`. runtime/pr/<id> then says `open <id> <url>`, the card's session is told
the URL and a later pass does nothing. It does nothing, and says why in one tick.log line (once per reason, runtime/pr.said/<id>),
while INKLYNE_DIR is empty (never the home's git), the context is missing, `declared-not-wired`, without pr_target (or on its
production branch), repo or test; it is skipped under --followup, NO_BUILD and NO_IMPROVE; a dry run prints the `act:` of each command a
wired context would take (`cd <worktree> && …`) and runs and writes nothing. Every command goes through `_allowed`, a
white list: any argv it does not name, or that an entry of the context's `never` opens, is one log line and no call. A command that
fails stops the delivery there, no push after it. A failure after the fetch (a conflicted rebase, aborted by `git rebase --abort`,
a red test, the push, `gh pr create`) is told once to card-<id> (or, with no run of it or its session closed, escalated as land's are) and
runtime/pr/<id> says `<conflict|test|push|gh> <head>` (the branch's commit): a later pass on that head does nothing, a new head tries again.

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
from guildery.service._tick_cards import BRANCH_SLUG, MAX_BRANCH
from guildery.service._tick_pass import Pass, Ports
from guildery.service.card_journal import CardRefused
from guildery.service.sessions import SessionError


LAND_RETRIES = supervision.LAND_RETRIES   # extra runs of a branch whose tests failed (exit 3) at the same head, before the governor is woken
REBASE_TRIES, REBASE_USD = 2, 3   # short sessions card-rebase-<id> per card for a code-2 refusal, then the old tell; their budget
REBASE = ("bin/land refused your card's branch: the rebase on main conflicts. Work in this worktree only. Run `git rebase main`; "
          "resolve each conflict with main wins unless the card's point lives in that file; run `bin/test --fast`; commit the "
          "result in one line. Write nothing in the card's journal, never run bin/land: the tick lands the branch itself.")
GIT_S, TEST_S = 300, 1800   # the longest a git or gh command, and the context's test, may take in step pr (seconds)


def land(p: Pass, x: Ports) -> None:
    if not (p.dry or p.followup):
        x.run([str(p.bin / "land"), "--due"], {})   # idempotent: a whole suite for the landings waiting 5 or 20 min (service.land)
    if p.followup:
        return p.step("2c land: skipped (--followup)")
    if p.switches.on("NO_IMPROVE"):
        return p.step("2c land: skipped (operating/NO_IMPROVE)")
    p.step("2c land: the longest-waiting ready improve-* branch")
    _land_improvements(p, x)


def pr(p: Pass, x: Ports) -> None:
    if p.followup:
        return p.step("2c pr: skipped (--followup)")
    for flag in ("NO_BUILD", "NO_IMPROVE"):
        if p.switches.on(flag):
            return p.step(f"2c pr: skipped (operating/{flag})")
    p.step("2c pr: the ready cards that have a context (a PR to its pr_target)")
    for slug, (journal, owner, goes) in sorted(_orchestrated(x).items()):
        if journal.context and journal.ready and not goes:
            _deliver(p, x, slug, owner, journal.context)


def _str(doc, *keys: str) -> str:
    """doc[keys[0]][keys[1]]...: "" unless it is a string."""
    for k in keys:
        doc = doc.get(k) if isinstance(doc, dict) else None
    return doc if isinstance(doc, str) else ""


def _note(p: Pass, cid: str, text: str) -> None:
    """One tick.log line about the card's PR, once per text (a dry run prints it every time and keeps nothing)."""
    said = p.runtime / "pr.said" / cid
    if not p.dry:
        if _read(said) == text:
            return
        p.write(said, text + "\n")
    p.log(f"pr: {cid} {text}")


def _head(x: Ports, branch: str) -> str:
    """The commit of the card's branch in the product checkout ('' when it cannot be read)."""
    try:
        return x.inklyne.read("rev-parse", f"refs/heads/{branch}")
    except GitError:
        return ""


def _allowed(argv: list, branch: str, c: dict) -> bool:
    """Whether step pr may run `argv` for the card's `branch` on the context `c` (base, production, repo, test, never): only the fetch and
    the rebase on the base and its abort, the context's test, the push of refs/heads/<branch> to the same ref, `gh pr create` for the
    repo, the base and head <branch>; none that an entry of `never` opens (its words are the argv's first ones); never with the card's
    branch or the base on the production branch."""
    base = c["base"]
    if branch in (base, c["production"]) or base == c["production"]:
        return False
    if argv[:3] == ["gh", "pr", "create"]:
        rest = argv[3:]
        opts = dict(zip(rest[::2], rest[1::2]))
        ok = (len(rest) == 2 * len(opts) and set(opts) <= {"--repo", "--base", "--head", "--title", "--body"}
              and (opts.get("--repo"), opts.get("--base"), opts.get("--head")) == (c["repo"], base, branch))
    else:
        ok = argv in (["git", "fetch", "origin", base], ["git", "rebase", f"origin/{base}"], ["git", "rebase", "--abort"], c["test"],
                      ["git", "push", "origin", f"refs/heads/{branch}:refs/heads/{branch}"])
    return ok and not any(argv[:len(words)] == words for words in (n.split() for n in c["never"]))


def _deliver(p: Pass, x: Ports, slug: str, owner: str | None, name: str) -> None:
    cid = slug.removeprefix("improve-")
    try:
        ctx = json.loads((Path(p.settings.get("INSTANCE_DIR") or p.home) / "contexts" / f"{name}.json").read_text())
    except (OSError, ValueError):
        ctx = None
    ctx = ctx if isinstance(ctx, dict) and re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) else {}
    test, never = ctx.get("test"), ctx.get("never")
    c = {"base": _str(ctx, "branches", "pr_target"), "production": _str(ctx, "branches", "production"), "repo": _str(ctx, "repo", "github"),
         "test": test if isinstance(test, list) and all(isinstance(w, str) for w in test) else [],
         "never": [n for n in never if isinstance(n, str)] if isinstance(never, list) else []}
    base, inklyne, tag = c["base"], p.settings.get("INKLYNE_DIR") or "", _str(ctx, "branches", "tag")
    why = ("INKLYNE_DIR is empty (the product checkout is not set)" if not inklyne else
           "no such context file" if not ctx else
           f"the context {name} is declared-not-wired" if ctx.get("status") == "declared-not-wired" else
           f"the context {name} names no pr_target" if not base else
           f"the context {name} has no branches.tag" if not tag else
           f"its pr_target {base} is its production branch" if base == c["production"] else
           f"the context {name} has no repo.github" if not c["repo"] else
           f"the context {name} has no test" if not c["test"] else "")
    if why:
        return _note(p, cid, f"waits, nothing is done: {why}")
    try:   # the branch card_journal.build cut for this card: its last `build` line (<id>-<tag>-<slug>), in <INKLYNE_DIR>/.worktrees
        builds = [e for e in x.cards.thread(cid) if e.get("kind") == "build"]
    except CardRefused:
        builds = []
    branch = builds[-1].get("branch") if builds else None
    if not (isinstance(branch, str) and branch.startswith(f"{cid}-{tag}-") and len(branch) <= MAX_BRANCH
            and BRANCH_SLUG.fullmatch(branch[len(cid) + len(tag) + 2:])):
        return _note(p, cid, f"waits, nothing is done: its branch {str(branch)[:120]!r} is not of shape {cid}-{tag}-<slug>")
    state = _read(p.runtime / "pr" / cid).split()
    worktree = Path(inklyne) / ".worktrees" / branch
    push = ["git", "push", "origin", f"refs/heads/{branch}:refs/heads/{branch}"]
    if state[:1] == ["open"]:
        return
    if p.dry:   # what a wired context would do: nothing is run
        for argv in (["git", "fetch", "origin", base], ["git", "rebase", f"origin/{base}"], c["test"], push,
                     ["gh", "pr", "create", "--repo", c["repo"], "--base", base, "--head", branch]):
            p.act("cd", worktree, "&&", *argv)
        return
    head = _head(x, branch)
    if not head:
        return _note(p, cid, "waits, the head of its branch cannot be read")
    if state[1:] == [head]:   # failed already on this head
        return
    title = f"{cid}: {_str(ctx, 'label') or name} card"
    body = f"The branch {branch}, rebased on {base}, passed the context's test. Opened by the Guildery's tick; the Director merges."
    create = ["gh", "pr", "create", "--repo", c["repo"], "--base", base, "--head", branch, "--title", title, "--body", body]

    def go(argv: list, delay: int = GIT_S):
        """(code, output) of `argv` run in the worktree through the guard; None, with its one log line, when it is refused."""
        if _allowed(argv, branch, c):
            return x.run(argv, {}, cwd=worktree, timeout=delay)
        _note(p, cid, f"refused, nothing is run: {' '.join(argv[:4])}")

    for kind, argv, delay, said in (
            ("fetch", ["git", "fetch", "origin", base], GIT_S, ""),
            ("conflict", ["git", "rebase", f"origin/{base}"], GIT_S,
             f"your branch {branch} does not rebase on {base} (conflict): rebase it on origin/{base} in your worktree, resolve it and commit."),
            ("test", c["test"], TEST_S, f"the tests of the context are red on your branch {branch} rebased on {base}: fix them and commit."),
            ("push", push, GIT_S, f"the push of {branch} failed."),
            ("gh", create, GIT_S, f"`gh pr create` for {branch} failed or printed no URL.")):
        got = go(argv, delay)
        if got is None:
            return
        code, out = got
        urls = [w for w in out.split() if w.startswith("https://")]   # the PR's URL is the last word that starts so
        if code or (kind == "gh" and not urls):
            if kind == "fetch":   # a failed fetch is not the card's: no state, tried again next pass
                return _note(p, cid, f"stopped, `git fetch` failed ({code})")
            if kind == "conflict":
                go(["git", "rebase", "--abort"])
            else:
                head = _head(x, branch) or head
            p.write(p.runtime / "pr" / cid, f"{kind} {head}\n")
            _note(p, cid, f"stopped on {head[:12]}: {kind} failed ({code})")
            return _say(p, x, slug, f"pr-{cid}-{head[:12]}", f"{said} ({code})\n{out[-600:]}", owner, True, lead="From the PR step, through the tick")
        if kind == "conflict":   # the rebase moved the branch
            head = _head(x, branch) or head
    url = urls[-1]
    p.write(p.runtime / "pr" / cid, f"open {cid} {url}\n")
    _note(p, cid, f"opened its PR to {base}: {url}")
    if owner:
        _say(p, x, slug, f"pr-{cid}", f"the PR of your card is open: {url} (to {base}). The Director merges it: do not push, rebase or merge.",
             owner, True, lead="From the PR step, through the tick")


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
    """improve-<id> -> (the journal, the id of the latest run of card-<id> or None, whether a run of it goes), for each orchestrated card."""
    journals = x.cards.journals() if x.cards is not None else {}
    rows = sorted((str(r.raw.get("started_at") or ""), r.role, r.id, str(r.raw.get("status") or ""))
                  for r in x.sessions.list(settle=False) if str(r.raw.get("role") or "").startswith("card-"))
    last: dict[str, tuple[str, str]] = {}
    for _, role, rid, status in rows:
        last[role] = (rid, status)
    return {f"improve-{k}": (j, last.get(f"card-{k}", (None, ""))[0],
                             "running" in (last.get(f"card-{k}", (None, ""))[1], last.get(f"card-rebase-{k}", (None, ""))[1]))
            for k, j in journals.items() if j.mode == "orchestrated"}


def _rebase_tries(p: Pass, slug: str) -> tuple[int, str]:
    """runtime/land.rebase/<slug> = "<tries> <head of the last try>" (head "-": its failure is told): the card's short sessions so far."""
    n, _, at = _read(p.runtime / "land.rebase" / slug).partition(" ")
    return (int(n) if n.isdigit() else 0), at


def _rebase(p: Pass, x: Ports, slug: str, head: str) -> bool:
    """A code-2 refusal of an orchestrated card: a short session card-rebase-<id> in its worktree resolves it (True: nobody is told,
    a held spawn included: runtime/land/<slug> goes, the next pass runs bin/land again); False: no worktree, tries spent or spawn failed."""
    wt, state, cid, n = p.home / ".worktrees" / slug, p.runtime / "land.rebase" / slug, slug.removeprefix("improve-"), _rebase_tries(p, slug)[0]
    if not wt.is_dir() or n >= REBASE_TRIES:
        return False
    try:
        x.sessions.open(f"card-rebase-{cid}", REBASE, cwd=str(wt), dept="ops", budget_usd=REBASE_USD)
    except SessionError as e:
        if e.code != 3:
            p.log(f"land: rebase {slug} not started ({e.code}): {e.reason}")
            return False
        p.remove(p.runtime / "land" / slug)
        p.log(f"land: rebase {slug} held ({e.code}): {e.reason}")
        return True
    p.mkdir(state.parent)
    p.write(state, f"{n + 1} {head}\n")
    p.log(f"land: {slug} conflicts, card-rebase-{cid} opened ({n + 1}/{REBASE_TRIES})")
    return True


def _say(p: Pass, x: Ports, slug: str, key: str, text: str, owner: str | None, orchestrated: bool = False,
         lead: str = "From bin/land, through the tick") -> None:
    """What bin/land or the gates have to say about `slug`: told to its orchestrator, the identity card-<id> when a run of it exists
    (`owner`; Identities.send with sender `engine`, whose header says it is a relay: queued even when no resume is possible) or,
    with no such run, a `from: land` mail to the governor; for an orchestrated card with no run or a closed session, an escalation
    (_tick_escalate: the Board Master's inbox while it holds them, SUP-14)."""
    if owner is not None:
        name = f"card-{slug.removeprefix('improve-')}"
        try:
            sent = x.identities.send(name, f"{lead}: {text}", sender="engine", awaited=True)
            return p.log(f"land: {slug} told to {name} ({sent.outcome}{': ' + sent.reason if sent.reason else ''})")
        except SessionError as e:   # the message is already queued unless it was invalid (2) or the session is closed (3 CLOSED)
            p.log(f"land: tell {slug} to {name} {'held' if e.code == 3 else 'failed'} ({e.code}): {e.reason}")
            if e.cause != "CLOSED":
                return
    mail = f"from: land\n\n{text}\n"
    if not orchestrated:
        return p.post("governor", key, mail)
    if _tick_escalate.escalate(p, x, "land", key, slug.removeprefix("improve-"), mail) == "boardmaster":
        p.log(f"land: {slug} {key.split('-', 1)[0]}, told to the boardmaster")


def _close(p: Pass, x: Ports, slug: str) -> None:
    """A landed orchestrated card: its session card-<id> is closed `delivered` as a drain (the « landed » turn runs first)."""
    name = f"card-{slug.removeprefix('improve-')}"
    try:
        done = x.identities.close(name, "delivered", by="tick", note=f"bin/land {slug} ok", drain=True)
        p.log(f"land: {name} {done.state} (delivered)")
    except SessionError as e:   # no run of it (1): nothing to close
        if e.code != 1:
            p.log(f"land: close of {name} failed ({e.code}): {e.reason}")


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
    for line in refs.splitlines():
        slug, _, head = line.partition(" ")
        if not slug or "/" in slug:
            continue
        journal, owner, goes = orch.get(slug, (None, None, False))
        if journal is not None:   # an orchestrated card: its journal says ready and its session is not at work (a last commit may come)
            if goes or not journal.ready or slug in running or journal.context:   # a context card (Tempo) is never landed: its delivery is a PR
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
        n, at = _rebase_tries(p, slug)
        if journal is not None and n and at == head and not p.dry:   # its short rebase session ended and the head did not move
            x.run(["git", "-C", str(p.home / ".worktrees" / slug), "rebase", "--abort"], {})   # harmless with no rebase going
            p.write(p.runtime / "land.rebase" / slug, f"{n} -\n")
            _say(p, x, slug, f"land-{slug}",
                 f"the short session card-rebase-{slug.removeprefix('improve-')} ended without moving the head of {slug} ({head[:12]}): "
                 f"`bin/land {slug}` refused, exit 2, a conflict it could not solve; its half-done rebase is aborted.\n\n"
                 "Rebase or fix the branch in its worktree and commit: the tick leaves this head alone until the branch moves, then lands the new one.", owner, True)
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
        p.remove(land_dir / slug, p.runtime / "land.valid" / slug, p.runtime / "land.wait" / slug, p.runtime / "land.rebase" / slug)
        if journal is not None:
            _say(p, x, slug, f"landed-{slug}", f"bin/land {slug} landed (exit 0): post your last `say update`.", owner, True)
            _close(p, x, slug)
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
    elif code not in (0, 1) and not (code == 2 and journal is not None and _rebase(p, x, slug, head)):
        _say(p, x, slug, f"land-{slug}",
             f"`bin/land {slug}` refused, exit {code}, at {head[:12]}: {err}\n\n"
             + (f"The short rebase sessions card-rebase-{slug.removeprefix('improve-')} are spent ({REBASE_TRIES} tries): the conflict is yours.\n\n"
                if code == 2 and journal is not None and _rebase_tries(p, slug)[0] >= REBASE_TRIES else "")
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
