"""_tick_deliver — step 2d of the heartbeat: a product card's branch, pushed and offered as a draft PR (private to `heartbeat`).

A card of a wired product context (memory/log/cards/<id>.jsonl armed with a `context`, contexts/<context>.json `status: wired`) works
in the product's checkout on the branch its `build` line names, `<card>-<tag>-<slug>`; its session may neither push nor merge (the
context's `never`). Once the journal says `ready` and the Director validated (`validated`), the ENGINE delivers it, one card per
call, once:

  1. the branch must not be on origin yet: if it is and runtime/cards/<id>.pr.json does not say we pushed it, nothing is pushed
     (one tick.log line and one `card.pr` event with refused true, once; the file then holds `"pushed": false, "refused"`: remove
     it, or the branch from origin, to try again);
  2. it is pushed to origin under its own name (Git.push, a plain push: never forced, never a `release/*`: a branch outside
     `<card>-<tag>-` is refused);
  3. runtime/cards/<id>.pr.json {"pushed": true, branch, base} is written BEFORE the POST, so a POST that fails (GitHub down) is
     retried alone on the next pass, the push never repeated;
  4. a DRAFT PR from the branch to the context's `branches.pr_target` is opened (Github.api POST repos/<repo>/pulls); its url and
     number complete the file, the url is told to the card's last session (Sessions.tell, sender `engine`) and one `card.pr` event
     is logged.

The engine never merges: the merge of the PR stays the Director's. Nothing is done for a self card, a context not wired or with no
tag, pr_target, repository or checkout, under --followup, --dry-run, while operating/NO_IMPROVE exists, nor with INKLYNE_DIR empty
(the heartbeat then points its product Git at the code tree).
"""
from __future__ import annotations

from guildery.repository.git import GitError
from guildery.repository.github import GithubError
from guildery.service._tick_pass import Pass, Ports
from guildery.service.card_journal import CardRefused, product
from guildery.service.sessions import SessionError

STEP = "2d deliver"
RECORD = "runtime/cards/{}.pr.json"


def deliver(p: Pass, x: Ports) -> None:
    if p.followup:
        return p.step(f"{STEP}: skipped (--followup)")
    if p.dry:
        return p.step(f"{STEP}: the validated product cards' branch pushed and a draft PR opened (not run under --dry-run)")
    if p.switches.on("NO_IMPROVE"):
        return p.step(f"{STEP}: skipped (operating/NO_IMPROVE)")
    if x.cards is None or x.github is None or x.inklyne is None:
        return p.step(f"{STEP}: no card journal, github or product checkout")
    if not (p.settings.get("INKLYNE_DIR") or "").strip():
        return p.step(f"{STEP}: skipped (no INKLYNE_DIR)")
    due = {cid: j for cid, j in x.cards.journals().items()
           if j.mode == "orchestrated" and j.context and j.verdict != "close" and j.ready and j.validated}
    p.step(f"{STEP}: {len(due)} validated product card(s)")
    for cid, j in due.items():
        try:
            _card(p, x, cid, j)
        except Exception as e:   # one card never stops the others
            p.log(f"deliver: {cid} failed ({type(e).__name__}: {e})")


def _card(p: Pass, x: Ports, cid: str, j) -> None:
    prod = product(p.settings, j.context)
    if prod is None or not (prod.wired and prod.dir and prod.repo and prod.pr_target and prod.tag):
        return
    path = p.home / RECORD.format(cid)
    rec = p.store.read(path)
    rec = rec if isinstance(rec, dict) else {}
    if rec.get("url") is not None or rec.get("refused"):   # delivered; or refused once, said once
        return
    try:
        thread = x.cards.thread(cid)
    except CardRefused:
        return
    branch = next((e.get("branch") for e in reversed(thread) if e["kind"] == "build"), None)
    title = next((e.get("title") for e in reversed(thread) if e["kind"] == "frame"), None) or j.idea.splitlines()[0]
    if not isinstance(branch, str) or not branch.startswith(f"{cid}-{prod.tag}-") or ".." in branch:
        return p.log(f"deliver: {cid} build branch {branch!r} is not {cid}-{prod.tag}-…, nothing pushed")
    if not rec.get("pushed"):
        if not _push(p, x, cid, j.context, branch, prod.pr_target, path):
            return
    p.store.write(path, {"pushed": True, "branch": branch, "base": prod.pr_target, "at": p.iso()})
    body = (f"Card {cid} of the {j.context} board, delivered by the Guildery after the Director's validation.\n\n{j.idea}\n\n"
            f"Draft: the merge into `{prod.pr_target}` is the Director's.")
    try:
        pr = x.github.api(f"repos/{prod.repo}/pulls", method="POST",
                          fields={"title": f"{title} ({cid})", "head": branch, "base": prod.pr_target, "draft": True, "body": body})
    except GithubError as e:
        return p.log(f"deliver: {cid} draft PR not opened, the POST is retried next pass ({e})")
    pr = pr if isinstance(pr, dict) else {}
    url, number = str(pr.get("html_url") or ""), pr.get("number")
    p.store.write(path, {"pushed": True, "branch": branch, "base": prod.pr_target, "at": p.iso(), "url": url, "number": number})
    p.store.log("card.pr", card=cid, context=j.context, branch=branch, base=prod.pr_target, url=url, number=number)
    p.log(f"deliver: {cid} {branch} pushed, draft PR {url or '(no url answered)'} to {prod.pr_target}")
    _tell(p, x, cid, f"From the engine, after the Director's validation: your branch {branch} is pushed and the draft PR to "
                     f"{prod.pr_target} is open: {url or '(GitHub answered no url)'}. The merge is the Director's; nothing more to do.")


def _push(p: Pass, x: Ports, cid: str, context: str, branch: str, base: str, path) -> bool:
    """Push `branch` to origin, False (said) when it is on origin already or the push failed."""
    try:
        if x.inklyne.read("ls-remote", "--heads", "origin", f"refs/heads/{branch}"):
            p.store.write(path, {"pushed": False, "refused": "branch already on origin", "branch": branch, "at": p.iso()})
            p.store.log("card.pr", card=cid, context=context, branch=branch, base=base, refused=True)
            p.log(f"deliver: {cid} {branch} is already on origin and we did not push it: not pushed, no PR (remove {RECORD.format(cid)} to retry)")
            return False
        refusal = x.inklyne.push(branch, branch, expect=None)
    except GitError as e:
        refusal = str(e)
    if refusal:
        p.log(f"deliver: {cid} push of {branch} failed, retried next pass ({refusal})")
        return False
    return True


def _tell(p: Pass, x: Ports, cid: str, text: str) -> None:
    runs = sorted(((str(r.raw.get("started_at") or ""), r.id) for r in x.sessions.list(settle=False) if r.role == f"card-{cid}"))
    if not runs:
        return p.log(f"deliver: {cid} has no session to tell")
    try:
        x.sessions.tell(runs[-1][1], text, sender="engine")
    except SessionError as e:   # the message is already queued unless it was invalid (2)
        p.log(f"deliver: tell {cid} to {runs[-1][1]} {'held' if e.code == 3 else 'failed'} ({e.code}): {e.reason}")
