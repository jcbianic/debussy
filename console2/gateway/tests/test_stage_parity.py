"""Parité v1 / passerelle : chaque `stage` que la v1 peut donner à une carte a une étape du board.

Un stage ajouté dans bin/console sans entrée dans `STEP_OF_STAGE` faisait répondre 500 à /api/state et /api/card/<id> dès qu'une
carte l'atteignait (`validate`, 2026-11-02-d1) ; le recalcul échoue alors en silence et la console garde un snapshot de plus en
plus vieux. Les stages sont des littéraux dans `improvements()` (`stage, why, … = "x", …`) et dans ses aides `ux_gate`
(`return "x", why, who`) : on les lit dans l'AST, sans état."""
import ast

from guildery_gateway import v1
from guildery_gateway.steps import STEP_OF_STAGE

CONSOLE = ast.parse((v1.CODE_ROOT / "bin/console").read_text())


def fn(name: str) -> ast.FunctionDef:
    return next(n for n in CONSOLE.body if isinstance(n, ast.FunctionDef) and n.name == name)


def v1_stages() -> set[str]:
    out = set()
    for n in ast.walk(fn("improvements")):
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Tuple) and isinstance(n.targets[0].elts[0], ast.Name) \
                and n.targets[0].elts[0].id == "stage" and isinstance(n.value, ast.Tuple):
            out.add(n.value.elts[0].value)
    for n in ast.walk(fn("ux_gate")):
        if isinstance(n, ast.Return) and isinstance(n.value, ast.Tuple):
            out.add(n.value.elts[0].value)
    return out


def test_the_scan_sees_the_stages_the_v1_documents():
    assert {"dropped", "framed", "building", "landed", "closed", "validate"} <= v1_stages()


def test_every_v1_stage_has_a_board_step():
    assert v1_stages() - set(STEP_OF_STAGE) == set(), "stage de la v1 sans étape : l'ajouter à steps.STEP_OF_STAGE (MAPPING.md § 2)"
