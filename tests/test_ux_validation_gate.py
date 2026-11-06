"""« À valider » (proposal 2026-11-02-d1): a kind ux card whose improve session ended
done waits for the Director's look at its before/after pair before bin/tick lands it.
The board's side (the « À valider » stage, Valider writing runtime/land.valid/improve-<id>
with the branch's patch id, Refuser sending his note to the governor) is
guildery.domain.stage and service.proposal_flow (tests/guildery/test_stage.py,
test_proposal_flow.py's Ux) and the gateway's test_validate_*.py; here, bin/tick's
step 2c, which lands it only once validated. A process card is untouched."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

from tests.support import ROOT, tmp_home

TICK = ROOT / "bin/tick"
PID = "2026-11-02-d99"
SLUG = f"improve-{PID}"
GIT_ENV = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")


def git(home: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(home), *args], check=True, env=GIT_ENV,
                          capture_output=True, text=True).stdout


class Home:
    """A home whose main has bin/foo and whose improve-<PID> branch changes it, its card
    (kind ux by default), its done session, its note and its pair as asked."""

    def __init__(self, case, kind="ux"):
        self.home = h = tmp_home(case)
        (h / "bin").mkdir(exist_ok=True)
        (h / "bin/foo").write_text("before\n")
        git(h, "init", "-q", "-b", "main")
        git(h, "add", "bin/foo")
        git(h, "commit", "-qm", "main")
        git(h, "checkout", "-qb", SLUG)
        self.commit("after\n")
        git(h, "checkout", "-q", "main")
        (h / "memory/log/proposals").mkdir(parents=True, exist_ok=True)
        (h / "memory/log/events").mkdir(parents=True, exist_ok=True)
        (h / f"memory/log/proposals/{PID}.json").write_text(json.dumps(
            {"framed_at": date.today().isoformat(), "source": "director",
             "proposals": [{"id": PID, "kind": kind, "title": "Une carte", "files": ["bin/foo"],
                            "proof": {"types": ["tests-guildery", "capture-console"], "screens": ["drawer"]}}]}))
        self.session("r1", "2026-11-01T10:00:00+01:00", "2026-11-01T10:30:00+01:00")

    def commit(self, text: str):
        (self.home / "bin/foo").write_text(text)
        git(self.home, "commit", "-qam", "change")

    def session(self, rid: str, start: str, end: str):
        (self.home / f"runtime/sessions/{rid}.json").write_text(json.dumps(
            {"id": rid, "role": SLUG, "status": "done", "started_at": start, "ended_at": end}))

    def proof(self, pair=True):
        r = self.home / "bridge/review"
        r.mkdir(parents=True, exist_ok=True)
        (r / f"{SLUG}.md").write_text("# preuve\n")
        if pair:
            for side in ("avant", "apres"):
                (r / f"{SLUG}-drawer-{side}.png").write_bytes(b"\x89PNG")
            (r / f"{SLUG}-drawer.txt").write_text("Le tiroir montre la paire.\n")

    def patch(self) -> str:
        diff = subprocess.run(["git", "-C", str(self.home), "diff", f"main...{SLUG}"], capture_output=True, env=GIT_ENV)
        out = subprocess.run(["git", "-C", str(self.home), "patch-id", "--stable"], input=diff.stdout,
                             capture_output=True, env=GIT_ENV)
        return out.stdout.decode().split(" ")[0]


class TickGate(unittest.TestCase):
    """bin/tick --dry-run's step 2c on the same home: what it would land."""

    def setUp(self):
        stubs = Path(tempfile.mkdtemp(prefix="guildery-tick-stubs-"))
        self.addCleanup(shutil.rmtree, stubs, True)
        for name in ("gh", "curl", "systemctl", "flock", "security"):
            (stubs / name).write_text("#!/bin/sh\nexit 1\n")
            (stubs / name).chmod(0o755)
        self.stubs = stubs

    def land_lines(self, h: Home) -> list[str]:
        home = h.home
        env = {k: v for k, v in os.environ.items() if k not in ("TICK_DRY_RUN", "MODULES_OFF")}
        env.update(GIT_ENV, GUILDERY_HOME=str(home), PATH=f"{self.stubs}:{os.environ['PATH']}",
                   GUILDERY_CACHE=str(home / "absent/cache"), SECRETS_FILE=str(home / "absent.env"),
                   INKLYNE_DIR=str(home / "absent/inklyne"), CLAUDE_CREDENTIALS=str(home / "absent/credentials.json"))
        (home / "operating/proofs.json").write_text((ROOT / "operating/proofs.json").read_text())
        (home / "memory/log/cards").mkdir(parents=True, exist_ok=True)   # the card's journal says ready: only that lands a branch
        (home / f"memory/log/cards/{PID}.jsonl").write_text("".join(json.dumps({"at": f"2026-11-02T10:0{i}:00+01:00", "from": who, "kind": kind, **f}) + "\n" for i, (kind, who, f) in enumerate((
            ("armed", "engine", {"mode": "orchestrated", "idea": "x", "context": ""}), ("frame", "orchestrator", {"file": "f", "title": "t", "questions": []}),
            ("answer", "director", {"verdict": "go"}), ("build", "orchestrator", {"worktree": f".worktrees/{SLUG}", "branch": SLUG}), ("ready", "orchestrator", {})))))
        (home / "departments/roster.json").write_text('{"departments": [{"id": "product", "name": "Produit"}]}\n')
        r = subprocess.run([str(TICK), "--dry-run"], env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout[-2000:])
        lines, out, on = r.stdout.splitlines(), [], False
        for l in lines:
            if l and not l.startswith(" "):
                on = l.startswith("2c land")
            elif on:
                out.append(l.strip())
        return out

    def test_a_ux_card_lands_only_once_validated(self):
        h = Home(self)
        h.proof()
        lines = self.land_lines(h)
        self.assertIn(f"log: land: {SLUG} waits for the Director's validation (À valider)", lines)
        self.assertNotIn(f"act: bin/land {SLUG}", lines)
        valid = h.home / f"runtime/land.valid/{SLUG}"
        valid.parent.mkdir(parents=True)
        valid.write_text("0" * 40 + "\n")   # stamped at an older patch (a rebase since): still validated
        lines = self.land_lines(h)
        self.assertIn(f"act: bin/land {SLUG}", lines)
        self.assertNotIn(f"log: land: {SLUG} waits for the Director's validation (À valider)", lines)

    def test_a_ux_card_owes_its_proof_even_framed_without_one(self):
        h = Home(self)
        f = h.home / f"memory/log/proposals/{PID}.json"
        doc = json.loads(f.read_text())
        del doc["proposals"][0]["proof"]
        f.write_text(json.dumps(doc))
        lines = self.land_lines(h)
        self.assertIn(f"log: land: {SLUG} waits for its proof, notified", lines)

    def test_a_process_card_lands_without_validation(self):
        h = Home(self, kind="process")
        h.proof()
        self.assertIn(f"act: bin/land {SLUG}", self.land_lines(h))


if __name__ == "__main__":
    unittest.main()
