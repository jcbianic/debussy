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
