"""_tick_messages — steps 1 to 2b of the heartbeat: the registry's truth, the event log, the verification queue, and the
Director's words in and out (private to `heartbeat`).

  reconcile   1   the sessions whose process died are `lost`
  observe     1b  bin/observe in the background, its PR pass every SWEEP_MIN_INTERVAL_MIN minutes
  verify      1c  the verification queue: a worker for what waits, the make ci ledgers read back, the auto lots' scan
  route       2   bridge/inbox/*.md to the box of the agent each is for (`Talk.route`)
  flush       2b  bridge/outbox/*.md stamped and sent (`Talk.flush`); an objection in a cadrage wakes Product
"""
from __future__ import annotations

from guildery.service._tick_pass import Pass, Ports


def reconcile(p: Pass, x: Ports) -> None:
    p.step("1 reconcile: always")
    if p.dry:
        return p.act(p.bin / "guildery", "reconcile")
    for sid in x.sessions.reconcile():
        p.log(f"lost {sid}")


def observe(p: Pass, x: Ports) -> None:
    """The event log: the files at every tick, the PRs (gh) at most once per SWEEP_MIN_INTERVAL_MIN like bin/sweep."""
    every = int(p.settings.number("SWEEP_MIN_INTERVAL_MIN", 0))
    stamp = p.runtime / "observe-gh.last"
    seen = p.mtime(stamp)
    opts = ["--no-gh"]
    if seen is None or p.tick_at - seen >= every * 60:
        p.step(f"1b observe: files and PRs (the PR pass is due, every {every} min)")
        p.touch(stamp, p.tick_at)
        opts = []
    else:
        p.step(f"1b observe: files only (the PR pass every {every} min)")
    argv = ["nohup", str(p.bin / "observe"), *opts]
    if p.dry:
        return p.act(*argv, "&")
    x.background(argv, p.logs / "observe.log")


def verify(p: Pass, x: Ports) -> None:
    if not p.module_on("verify"):
        p.step("1c verify: module off")
        return p.log("no verify: module off (MODULES_OFF)")
    p.step("1c verify: module on")
    for task in ("kick", "import-full", "auto-scan"):
        if p.dry:
            p.act(p.bin / "verify", task)
            continue
        try:
            rc = x.verify(task)
        except Exception as e:   # a failing queue never stops the tick
            rc = 1
            _verify_log(p, f"{task}: {e}")
        if rc:
            p.log(f"verify {task} failed (see verify.log)")


def _verify_log(p: Pass, text: str) -> None:
    p.logs.mkdir(parents=True, exist_ok=True)
    with open(p.logs / "verify.log", "a", encoding="utf-8") as f:
        f.write(f"{p.iso()} [verify] {text}\n")


def route(p: Pass, x: Ports) -> None:
    p.step("2 route: each bridge/inbox/*.md to its agent's box")
    x.talk.route(act=p.act if p.dry else None, log=p.log)


def flush(p: Pass, x: Ports) -> None:
    p.step("2b outbox: each bridge/outbox/*.md, oldest first, to Discord or filed")
    if not p.module_on("discord"):
        p.log("no discord: module off (MODULES_OFF)")

    def wake(department: str, thread: str, session: str) -> None:
        """A second voice contested Product's proposal: Product wakes in the thread for a synthesis turn, once (proposal
        2026-10-07-d11). A send from the voice's session, so `from:` is its department and THREAD_AGENT_MAX holds; a
        refusal is logged, never blocking."""
        text = f"{department} conteste ta proposition (sa réponse est dans le fil) : tour de synthèse."
        if p.dry:
            p.act("env", f"GUILDERY_SESSION_ID={session}", p.bin / "guildery", "send", "product", "--thread", thread, text)
            return p.log(f"objection: {department} in {thread}, product woken")
        try:
            x.wake("product", thread, session, text)
        except Exception as e:
            reason = getattr(e, "reason", None) or str(e)
            return p.log(f"objection: {department} in {thread}, product not woken: {reason.replace(chr(10), ' ')}")
        p.log(f"objection: {department} in {thread}, product woken")

    x.talk.flush(act=p.act if p.dry else None, log=p.log, wake=wake)
