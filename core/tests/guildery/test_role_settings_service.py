"""service/role_settings: the table of the session roles read from the files of a throwaway home (read-only)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
from guildery.service import role_settings as service  # noqa: E402
from guildery.service.role_settings import RoleSettings  # noqa: E402

CONF = """MODEL_scout="claude-haiku-4-5"
MODEL_default="claude-sonnet-5-5"
MODEL_slow="claude-opus-5-5"
SESSION_BUDGET_USD="5"
BUILD_MODEL="default" BUILD_EFFORT="high" BUILD_ALERT_USD="10" BUILD_HARD_USD="30"
CARD_RUN_BUDGET_USD="20"
CARD_BUDGET_USD="60"
"""


def context(label, status=None, roles=None, id=None):
    """A context file ProposalFlow accepts: an id, a label and a workflow with a step."""
    doc = {"id": id or label.lower().replace(" ", "-"), "label": label, "workflow": {"steps": [{"id": "scope", "label": "Cadrage"}]}}
    if status:
        doc["status"] = status
    if roles is not None:
        doc["roles"] = roles
    return json.dumps(doc)


class Table(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        (self.home / "core/etc").mkdir(parents=True)
        (self.home / "operating").mkdir()
        for name in ("model-policy.json", "workflows.json"):
            shutil.copy(ROOT / "core/etc" / name, self.home / "core/etc" / name)
        (self.home / "guildery.conf").write_text(CONF)
        (self.home / ".claude/skills/code-review").mkdir(parents=True)
        (self.home / ".claude/skills/tdd").mkdir(parents=True)
        (self.home / "contexts").mkdir()

    def table(self):
        return RoleSettings.for_tree(self.home, {"GUILDERY_HOME": str(self.home)}).table()

    def put(self, name, text):
        (self.home / "contexts" / name).write_text(text)

    def test_table_reads_the_real_files_of_a_throwaway_home(self):
        self.put("tempo.json", context("Tempo", "declared-not-wired"))
        self.put("data.json", context("Data", "declared-not-wired", {
            "review": {"model": "scout", "skill": "code-review"}, "build": {"enabled": False}}))
        t = self.table()
        self.assertEqual(len(t.roles), 13)
        self.assertEqual([b.id for b in t.boards], ["self", "data", "tempo"])
        self.assertEqual([b.wired for b in t.boards], [True, False, False])
        self.assertEqual(t.skills, ("code-review", "tdd"))
        self.assertEqual(t.models, {"scout": "claude-haiku-4-5", "default": "claude-sonnet-5-5", "slow": "claude-opus-5-5"})
        data = {r.key: r for r in t.boards[1].roles}
        self.assertEqual((data["review"].state, data["review"].model.value, data["review"].model.state), ("over", "scout", "over"))
        self.assertEqual(data["review"].effort.state, "inherit")
        self.assertEqual((data["build"].state, data["build"].model.source), ("off", "sans objet"))
        self.assertEqual({r.key: r.state for r in t.boards[0].roles}, {r.key: "inherit" for r in t.roles})
        self.assertEqual({r.state for r in t.boards[2].roles}, {"inherit"})

    def test_no_launch_passes_a_board_yet_so_no_board_override_is_applied(self):
        # Sessions.open(context=) is real, but no caller passes a context today: the table says so (LAUNCH_PASSES_BOARD False).
        self.assertIs(service.LAUNCH_PASSES_BOARD, False)
        self.put("open.json", context("Open", None, {"review": {"model": "scout", "budget_usd": 3, "enabled": True}}))
        t = self.table()
        self.assertEqual([(b.id, b.wired, b.why) for b in t.boards],
                         [("self", True, None), ("open", False, "aucun lancement ne passe encore ce board")])
        review = {r.key: r for r in t.boards[1].roles}["review"]
        self.assertEqual([(f.state, f.applied) for f in (review.model, review.budget, review.enabled)], [("over", False)] * 3)
        self.assertEqual((review.effort.state, review.effort.applied), ("inherit", True))   # what it inherits is the template's
        self.assertEqual((review.model.value, review.model.source), ("scout", "surchargé · contexts/open.json"))   # still read and shown

    def test_once_a_launch_passes_boards_only_a_declared_not_wired_one_stays_without_effect(self):
        self.put("open.json", context("Open", None, {"review": {"model": "scout", "skill": "tdd"}, "committee": {"budget_usd": 3}}))
        self.put("data.json", context("Data", "declared-not-wired", {"review": {"model": "scout"}}))
        with mock.patch.object(service, "LAUNCH_PASSES_BOARD", True):
            boards = {b.id: b for b in self.table().boards}
        self.assertEqual([(b.wired, b.why) for b in (boards["self"], boards["open"])], [(True, None)] * 2)
        self.assertEqual((boards["data"].wired, boards["data"].why), (False, "board déclaré non câblé (status declared-not-wired)"))
        on = {r.key: r for r in boards["open"].roles}
        self.assertEqual((on["review"].model.applied, on["review"].skill.applied, on["committee"].budget.applied), (True, False, False))
        self.assertEqual({r.key: r for r in boards["data"].roles}["review"].model.applied, False)

    def test_self_has_no_file_and_equals_the_template(self):
        t = self.table()
        self.assertEqual([(b.id, b.label, b.file, b.status) for b in t.boards], [("self", "Self", "", None)])
        for tpl, on_self in zip(t.roles, t.boards[0].roles):
            self.assertEqual((on_self.model.value, on_self.effort.value, on_self.budget.value), (tpl.model.value, tpl.effort.value, tpl.budget.value))

    def test_an_invalid_roles_block_is_a_board_fault_never_fatal(self):
        self.put("tempo.json", context("Tempo", "declared-not-wired"))
        self.put("shout.json", context("Shout", None, {"review": {"model": "opus"}}))
        t = self.table()
        boards = {b.id: b for b in t.boards}
        self.assertEqual(set(boards), {"self", "shout", "tempo"})
        self.assertEqual(len(boards["shout"].faults), 1)
        self.assertIn("opus", boards["shout"].faults[0])
        self.assertEqual({r.state for r in boards["shout"].roles}, {"inherit"})   # refused whole: no partial override
        self.assertEqual(boards["tempo"].faults, ())

    def test_a_file_proposal_flow_does_not_accept_is_not_a_board(self):
        # The boards are the contexts ProposalFlow.contexts() lists (the ones the console and a launch can name), by file name.
        self.put("broken.json", "{not json")
        self.put("nosteps.json", json.dumps({"id": "nosteps", "label": "No steps"}))
        self.put("nolabel.json", json.dumps({"id": "nolabel", "workflow": {"steps": [{"id": "a", "label": "A"}]}}))
        self.put("renamed.json", context("Other", id="other"))   # its context is `other`, no board named `renamed`
        self.put("tempo.json", context("Tempo"))
        self.assertEqual([b.id for b in self.table().boards], ["self", "tempo"])

    def test_a_file_whose_name_is_not_a_context_id_is_not_a_board(self):
        self.put("Notes.json", context("Notes"))
        self.put("self.json", context("Self"))
        self.put("readme.txt", "x")
        self.assertEqual([b.id for b in self.table().boards], ["self"])

    def test_the_label_is_the_files(self):
        self.put("tempo.json", context("  Tempo Shop ", id="tempo"))
        self.assertEqual({b.id: b.label for b in self.table().boards}, {"self": "Self", "tempo": "Tempo Shop"})

    def test_a_missing_contexts_folder_leaves_self_alone(self):
        shutil.rmtree(self.home / "contexts")
        self.assertEqual([b.id for b in self.table().boards], ["self"])

    def test_reading_writes_nothing(self):
        self.put("data.json", context("Data", None, {"review": {"model": "scout"}}))
        before = sorted((p.name, p.stat().st_mtime_ns) for p in self.home.rglob("*") if p.is_file())
        self.table()
        self.assertEqual(sorted((p.name, p.stat().st_mtime_ns) for p in self.home.rglob("*") if p.is_file()), before)

    def test_the_builders_values_are_those_the_spawn_reads_workers_json_through_guildery_conf(self):
        (self.home / "operating/workers.json").write_text(json.dumps({"build": {"model": "slow", "hard_usd": 40}}))
        (self.home / "guildery.conf").write_text(CONF + 'POOL_MAX="13" IMPROVE_MAX="3"\nWORKERS_FILE="$GUILDERY_HOME/operating/workers.json"\nW_HARD=""\n')
        build = {r.key: r for r in self.table().roles}["build"]
        # Sessions builds its template from the same Settings values: workers.json reaches BUILD_* through guildery.conf
        self.assertEqual((build.model.value, build.model.source), ("slow", "guildery.conf BUILD_MODEL"))
        self.assertEqual((build.budget.value, build.budget.source), (40, "guildery.conf BUILD_HARD_USD"))


if __name__ == "__main__":
    unittest.main()
