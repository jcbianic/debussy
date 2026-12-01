"""Tests du banc de mesure des personas (carte 299). Lancement : uv run --project core pytest docs/research/mesure-des-personas -q"""

from __future__ import annotations

import measure

NAMES = {"po": "Clara Schumann", "dev": "Vivaldi", "rev": "Lili Boulanger"}


def test_the_matrix_has_72_cells_balanced_and_seeded():
    cells = measure.matrix(299)
    assert len(cells) == 72
    assert len({c.id for c in cells}) == 72
    for cond in "ABCD":
        assert sum(c.cond == cond for c in cells) == 18
    assert [c.id for c in cells] == [c.id for c in measure.matrix(299)]
    assert [c.id for c in cells] != [c.id for c in measure.matrix(300)]


def test_the_first_three_cells_are_one_per_role_in_condition_A_task_1_repetition_1():
    smoke = measure.smoke()
    assert [c.id for c in smoke] == ["po-1-A-1", "dev-1-A-1", "rev-1-A-1"]


def test_the_persona_of_each_condition():
    frozen = "Tu t'appelles Vivaldi.\nVivaldi : prolifique et rapide."
    assert measure.persona("dev", "A", frozen) == frozen
    assert measure.persona("dev", "B", frozen) == ""
    assert measure.persona("dev", "C", frozen) == "Tu t'appelles Vivaldi."
    d = measure.persona("dev", "D", frozen)
    assert d.startswith("Tu t'appelles Vivaldi.\nVivaldi : brouillon, bavard et pressé")
