"""_tick_release — step 5b of the heartbeat: the live stacks (private to `heartbeat`).

  stacks         5b   bin/stack refresh: redeploy the live stacks whose release branch moved, drop the merged ones. Module `stacks`
"""
from __future__ import annotations

from guildery.service._tick_pass import Pass, Ports


def stacks(p: Pass, x: Ports) -> None:
    if not p.module_on("stacks"):
        p.step("5b stacks: module off")
        return p.log("no stacks: module off (MODULES_OFF)")
    p.step("5b stacks: module on")
    if p.dry:
        return p.act(p.bin / "stack", "refresh")
    r = x.stacks()
    if r.out:
        p.out.write(r.out)
    if r.err:
        p.append_log(r.err)
    if r.code:
        p.log(f"stack refresh failed rc={r.code}")
