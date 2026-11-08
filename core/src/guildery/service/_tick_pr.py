"""_tick_pr — step 2c pr of the heartbeat: the ready cards of a product context become a PR the Director merges (private to `heartbeat`).

A card with a context (journal armed context != "", Tempo), once its journal says `ready` and no run of card-<id> goes, is delivered as a
PR the Director merges (never the tick). In the worktree card_journal.build made, <PRODUCT_DIR>/.worktrees/<branch>, on the branch of its last `build`
line, <id>-<tag>-<slug> (<tag> the context's branches.tag; a line naming another shape waits, said once), through the context file
(<INSTANCE_DIR>/contexts/<context>.json): `git fetch origin <pr_target>`, `git rebase origin/<pr_target>`, the context's `test`
(a delay at most for each command), `git push origin refs/heads/<branch>:refs/heads/<branch>` (that branch alone, never forced), `gh pr
create --repo <repo.github> --base <pr_target> --head <branch>`. runtime/pr/<id> then says `open <id> <url>`, the card's session is told
the URL and a later pass does nothing. It does nothing, and says why in one tick.log line (once per reason, runtime/pr.said/<id>),
while PRODUCT_DIR is empty (never the home's git), the context is missing, `declared-not-wired`, without pr_target (or on its
production branch), repo or test; it is skipped under --followup, NO_BUILD and NO_IMPROVE; a dry run prints the `act:` of each command a
wired context would take (`cd <worktree> && …`) and runs and writes nothing. Every command goes through `_allowed`, a
white list: any argv it does not name, or that an entry of the context's `never` opens, is one log line and no call. A command that
fails stops the delivery there, no push after it. A failure after the fetch (a conflicted rebase, aborted by `git rebase --abort`,
a red test, the push, `gh pr create`) is told once to card-<id> (or, with no run of it or its session closed, escalated) and
runtime/pr/<id> says `<conflict|test|push|gh> <head>` (the branch's commit): a later pass on that head does nothing, a new head tries again.

A card of the Guildery's own is not delivered here: its agent merges its branch itself and says `card <id> delivered`.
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


GIT_S, TEST_S = 300, 1800   # the longest a git or gh command, and the context's test, may take in step pr (seconds)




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
        return x.product.read("rev-parse", f"refs/heads/{branch}")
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
    base, product, tag = c["base"], p.settings.get("PRODUCT_DIR") or "", _str(ctx, "branches", "tag")
    why = ("PRODUCT_DIR is empty (the product checkout is not set)" if not product else
           "no such context file" if not ctx else
           f"the context {name} is declared-not-wired" if ctx.get("status") == "declared-not-wired" else
           f"the context {name} names no pr_target" if not base else
           f"the context {name} has no branches.tag" if not tag else
           f"its pr_target {base} is its production branch" if base == c["production"] else
           f"the context {name} has no repo.github" if not c["repo"] else
           f"the context {name} has no test" if not c["test"] else "")
    if why:
        return _note(p, cid, f"waits, nothing is done: {why}")
    try:   # the branch card_journal.build cut for this card: its last `build` line (<id>-<tag>-<slug>), in <PRODUCT_DIR>/.worktrees
        builds = [e for e in x.cards.thread(cid) if e.get("kind") == "build"]
    except CardRefused:
        builds = []
    branch = builds[-1].get("branch") if builds else None
    if not (isinstance(branch, str) and branch.startswith(f"{cid}-{tag}-") and len(branch) <= MAX_BRANCH
            and BRANCH_SLUG.fullmatch(branch[len(cid) + len(tag) + 2:])):
        return _note(p, cid, f"waits, nothing is done: its branch {str(branch)[:120]!r} is not of shape {cid}-{tag}-<slug>")
    state = _read(p.runtime / "pr" / cid).split()
    worktree = Path(product) / ".worktrees" / branch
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
            return _say(p, x, slug, f"pr-{cid}-{head[:12]}", f"{said} ({code})\n{out[-600:]}", owner, lead="From the PR step, through the tick")
        if kind == "conflict":   # the rebase moved the branch
            head = _head(x, branch) or head
    url = urls[-1]
    p.write(p.runtime / "pr" / cid, f"open {cid} {url}\n")
    _note(p, cid, f"opened its PR to {base}: {url}")
    if owner:
        _say(p, x, slug, f"pr-{cid}", f"the PR of your card is open: {url} (to {base}). The Director merges it: do not push, rebase or merge.",
             owner, lead="From the PR step, through the tick")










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






def _say(p: Pass, x: Ports, slug: str, key: str, text: str, owner: str | None,
         lead: str = "From bin/land, through the tick") -> None:
    """What bin/land or the gates have to say about `slug`: told to its orchestrator, the identity card-<id> when a run of it exists
    (`owner`; Identities.send with sender `engine`, whose header says it is a relay: queued even when no resume is possible) or,
    with no such run or a closed session, an escalation (_tick_escalate: the Board Master's inbox while it holds them, SUP-14,
    else a `from: land` mail to the governor)."""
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
    if _tick_escalate.escalate(p, x, "land", key, slug.removeprefix("improve-"), mail) == "boardmaster":
        p.log(f"land: {slug} {key.split('-', 1)[0]}, told to the boardmaster")




