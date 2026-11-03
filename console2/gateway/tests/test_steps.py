"""Chaque `stage` que la v1 peut donner à une carte a une étape du board : un stage inconnu faisait planter tout le recalcul du
snapshot (KeyError), donc « Cœur injoignable » dans la console (2026-11-02, stage `validate` de la proposition 2026-11-02-d1)."""
import re
from pathlib import Path

from guildery_gateway.steps import STEP_OF_STAGE, VALIDATION, step_of

V1 = Path(__file__).resolve().parents[3] / "bin/console"


def test_validate_awaits_the_director():
    assert step_of({"stage": "validate"}) == VALIDATION


def test_every_stage_the_v1_returns_has_a_step():
    src = V1.read_text()
    board = src[src.index("def improvements("):]
    stages = set(re.findall(r'"stage":\s*"(\w+)"', board)) | set(re.findall(r'\breturn "(\w+)", "', src[src.index("def ux_gate("):][:1500]))
    assert stages, "aucun stage trouvé : le test ne lit plus la v1"
    assert stages <= set(STEP_OF_STAGE), sorted(stages - set(STEP_OF_STAGE))


# Proposition 2026-11-03-d13 : une carte de self prête à atterrir (session finie, branche en avance sur main, en attente de bin/land)
# est « En atterrissage » (`landing`), plus « Go transmis » ; go-sent ne garde que le Go sans session ni branche prête.
import json
import os
import subprocess
from datetime import datetime, timezone

import pytest

from guildery_gateway import diffs, steps
from guildery_gateway.steps import GO_SENT, LANDING, STEPS

PID = "2026-11-03-z9"
SLUG = f"improve-{PID}"


def _card(**extra):
    return {"id": PID, "context": "", "stage": "building", "kind": "process",
            "run": {"id": "s-z9", "status": "done", "started_at": "2026-11-03T10:00:00+01:00", "ended_at": "2026-11-03T10:30:00+01:00"},
            "reply": {"answer": "go", "at": "2026-11-03T09:59:00+01:00"}, **extra}


class Home(type(Path())):
    def git(self, *args):
        return subprocess.run(["git", "-C", str(self), "-c", "user.name=t", "-c", "user.email=t@t", *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def home(tmp_path, monkeypatch):
    h = Home(tmp_path)
    h.git("init", "-q", "-b", "main")
    (h / "a.txt").write_text("un\n")
    h.git("add", "a.txt")
    h.git("commit", "-q", "-m", "base")
    monkeypatch.setattr(steps, "state_home", lambda: h)
    monkeypatch.setattr(diffs, "state_home", lambda: h)
    steps._AHEAD.clear()
    yield h
    steps._AHEAD.clear()


def _ahead(home):
    home.git("checkout", "-q", "-b", SLUG)
    (home / "a.txt").write_text("deux\n")
    home.git("commit", "-q", "-am", "la carte")
    home.git("checkout", "-q", "main")


def test_self_lands_after_validation_and_before_delivered():
    ids = [s.id for s in STEPS]
    assert ids.index("validation") < ids.index(LANDING) < ids.index("delivered")
    assert next(s for s in STEPS if s.id == LANDING).label == "En atterrissage"


def test_a_done_branch_ahead_of_main_is_landing_not_go_sent(home):
    _ahead(home)
    assert steps.step_of(_card()) == LANDING


@pytest.mark.parametrize("why", ["pas de branche", "branche au niveau de main"])
def test_without_a_ready_branch_it_stays_go_sent(home, why):
    if why == "branche au niveau de main":
        home.git("branch", SLUG)
    assert steps.step_of(_card()) == GO_SENT


def test_a_running_or_failed_session_is_never_landing(home):
    _ahead(home)
    assert steps.step_of(_card(run={"id": "s", "status": "running", "started_at": "2026-11-03T10:00:00+01:00"})) == "building"
    assert steps.step_of(_card(run={"id": "s", "status": "failed", "started_at": "2026-11-03T10:00:00+01:00"})) == GO_SENT


def test_the_tick_gates_keep_it_go_sent(home):
    _ahead(home)
    # refusée à la validation après la fin de sa session : le maestro la renvoie à sa session
    assert steps.step_of(_card(kind="ux", reply={"answer": "refuse", "at": "2026-11-03T11:00:00+01:00"},
                               proof_files=[{"name": f"{SLUG}.md"}])) == GO_SENT
    # une preuve demandée et pas encore déposée
    assert steps.step_of(_card(proof={"types": ["smoke"]}, proof_files=[])) == GO_SENT
    assert steps.step_of(_card(proof={"types": ["smoke"]}, proof_files=[{"name": f"{SLUG}.md"}])) == LANDING
    # un nouveau Go en file « pool plein »
    (home / "runtime/improve-queue").mkdir(parents=True)
    (home / "runtime/improve-queue" / PID).write_text("")
    assert steps.step_of(_card()) == GO_SENT


def test_a_validated_ux_card_lands(home):
    _ahead(home)
    assert steps.step_of(_card(kind="ux", proof_files=[{"name": f"{SLUG}.md"}])) == LANDING


def test_held_or_refused_by_bin_land_it_stays_landing(home):
    """La branche ne bouge pas tant qu'elle n'est pas fusionnée : land.hold, un refus (exit 3 relancé, 2 au governor) la laissent en
    avance sur main, donc « En atterrissage » ; seule land.ok (stage landed) l'en sort."""
    _ahead(home)
    (home / "runtime/land.hold").mkdir(parents=True)
    (home / "runtime/land.hold" / SLUG).write_text("abc\n")
    (home / "runtime/land").mkdir(parents=True)
    (home / "runtime/land" / SLUG).write_text("3 abc 1\n")
    assert steps.step_of(_card()) == LANDING
    assert steps.step_of(_card(stage="landed")) == "delivered"


def test_a_queued_landing_does_not_flip_back_to_go_sent_when_main_catches_up(home):
    """bin/land en file ou en cours (runtime/landing/<slug>) : entre la fusion (main au niveau de la branche) et land.ok, la carte
    reste « En atterrissage » ; sans le marqueur, la même branche fusionnée n'est plus en avance."""
    _ahead(home)
    home.git("merge", "-q", "--ff-only", SLUG)
    assert steps.step_of(_card()) == GO_SENT
    steps._AHEAD.clear()
    (home / "runtime/landing").mkdir(parents=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (home / "runtime/landing" / SLUG).write_text(json.dumps({"slug": SLUG, "pid": os.getpid(), "phase": "running", "since": now}))
    assert steps.step_of(_card()) == LANDING


def test_a_production_card_never_takes_the_self_landing(home):
    _ahead(home)
    assert steps.step_of(_card(context="tempo")) == GO_SENT
