"""`recipe_out`, the one rule that ties a job to a recipe (ADR 0099): the value of `{out}` read in the command a job ran, or None when the
job's command is not the recipe's with one value of `{out}`."""

import pytest

from debussy.card.model import recipe_out

PARCOURS = ["env", "E2E_SHOTS={out}", "pnpm", "e2e"]


@pytest.mark.parametrize(
    ("template", "command", "value"),
    [
        (["tool", "{out}"], "tool /tmp/x", "/tmp/x"),
        (PARCOURS, "env E2E_SHOTS=/r/412 pnpm e2e", "/r/412"),
        (["tool", "--to={out}/shots"], "tool --to=/r/1/shots", "/r/1"),
        (["tool", "{out}"], "tool '/a dir/x'", "/a dir/x"),
        (PARCOURS, "env E2E_SHOTS=/r/412 pnpm test", None),  # a word changed
        (PARCOURS, "env E2E_SHOTS=/r/412 pnpm e2e --all", None),  # a word added
        (PARCOURS, "env E2E_SHOTS= pnpm e2e", None),  # an empty value
        (["tool", "{out}", "{out}"], "tool /a /b", None),  # two values
        (["tool", "{out}", "{out}"], "tool /a /a", "/a"),
        (["tool"], "tool", None),  # a recipe with no {out} gives none
        (["tool", "{out}"], "tool 'unclosed", None),
    ],
)
def test_recipe_out_reads_the_value_of_out_in_a_job_s_command(template, command, value):
    assert recipe_out(template, command) == value
