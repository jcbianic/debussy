"""guildery.domain.role_settings: the template of the 14 session roles, each value with its source.

Expected values are written by hand from the files they come from (operating/model-policy.json,
guildery.conf, the launchers); nothing is recomputed the way the module does.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from guildery.domain import role_settings as rs  # noqa: E402

CONF = {"MODEL_scout": "claude-haiku-4-5", "MODEL_default": "claude-sonnet-5-5", "MODEL_slow": "claude-opus-5-5",
        "SESSION_BUDGET_USD": "5", "BUILD_MODEL": "default", "BUILD_EFFORT": "high", "BUILD_ALERT_USD": "10",
        "BUILD_HARD_USD": "30", "CARD_RUN_BUDGET_USD": "20", "CARD_BUDGET_USD": "60", "CARD_REBASE_BUDGET_USD": "3"}
POLICY = {"_doc": "x",
          "grill": {"model": "slow", "effort": "high"},
          "committee": {"model": "slow"},
          "governor-ops": {"model": "default"},
          "card": {"model": "default", "effort": "high"},
          "build": {"model": "default"},
          "review": {"model": "default", "effort": "high"},
          "straighten": {"model": "default"},
          "compact": {"effort": "high"}}
WORKFLOWS = json.loads((ROOT / "operating" / "workflows.json").read_text())


def by_key(policy=POLICY, conf=CONF, workers=None):
    return {r.key: r for r in rs.template(policy, conf, workflows=WORKFLOWS, workers=workers).roles}


class Listing(unittest.TestCase):
    def test_the_template_lists_the_18_model_policy_keys_in_file_order(self):
        real = json.loads((ROOT / "operating" / "model-policy.json").read_text())
        roles = rs.template(real, CONF).roles
        self.assertEqual([r.key for r in roles],
                         ["grill", "grill-judge", "shaper", "release-review", "postmortem", "improve", "card", "card-rebase",
                          "committee", "governor-ops", "build", "review", "straighten", "compact", "demo", "tm", "boardmaster", "dispatch"])

    def test_a_role_carries_its_department_and_the_id_of_its_model(self):
        r = by_key()
        self.assertEqual((r["grill"].dept, r["grill"].model.value, r["grill"].model_id), ("product", "slow", "claude-opus-5-5"))
        self.assertEqual((r["build"].dept, r["build"].model_id), ("tech", "claude-sonnet-5-5"))
        self.assertEqual((r["review"].dept, r["straighten"].dept, r["compact"].dept), ("qa", "devops", "ops"))
        self.assertEqual(r["committee"].dept, "")   # no row of workflows.json `roles` names one

    def test_for_role_takes_the_longest_key_and_a_role_without_key_runs_on_the_engines_defaults(self):
        t = rs.template(POLICY, CONF, workflows=WORKFLOWS)
        self.assertEqual(t.for_role("build-2026").key, "build")
        self.assertEqual(t.for_role("review-34").effort.value, "high")
        other = t.for_role("governor")
        self.assertEqual((other.model.value, other.effort.value, other.budget.value), ("default", None, 5))


class Model(unittest.TestCase):
    def test_build_takes_workers_json_then_build_conf_over_model_policy(self):
        r = by_key(workers={"build": {"model": "slow", "alert_usd": 12, "hard_usd": 40}})["build"]
        self.assertEqual((r.model.value, r.model.source), ("slow", "operating/workers.json build.model"))
        self.assertEqual((r.alert.value, r.alert.source), (12, "operating/workers.json build.alert_usd"))
        self.assertEqual((r.budget.value, r.budget.source), (40, "operating/workers.json build.hard_usd"))
        r = by_key()["build"]   # no workers.json: guildery.conf
        self.assertEqual((r.model.value, r.model.source), ("default", "guildery.conf BUILD_MODEL"))
        self.assertEqual((r.effort.value, r.effort.source), ("high", "guildery.conf BUILD_EFFORT"))
        self.assertEqual((r.alert.value, r.alert.source), (10, "guildery.conf BUILD_ALERT_USD"))
        self.assertEqual((r.budget.value, r.budget.source), (30, "guildery.conf BUILD_HARD_USD"))

    def test_build_without_any_conf_falls_back_to_model_policy(self):
        r = by_key(conf={"MODEL_default": "claude-sonnet-5-5"})["build"]
        self.assertEqual((r.model.value, r.model.source), ("default", "operating/model-policy.json"))
        self.assertIsNone(r.effort.value)

    def test_workers_hard_never_is_no_cap(self):
        r = by_key(workers={"build": {"hard_usd": "never"}})["build"]
        self.assertIsNone(r.budget.value)
        self.assertEqual(r.budget.source, "operating/workers.json build.hard_usd (never)")

    def test_a_set_but_non_numeric_conf_cap_is_0_as_settings_number_read_it_an_unset_one_no_cap(self):
        # Sessions read `Settings.number(key, 0)` when the key is set: « abc » is 0, an empty value is no cap.
        r = by_key(conf=dict(CONF, BUILD_HARD_USD="abc", BUILD_ALERT_USD="-3", SESSION_BUDGET_USD="x"))
        self.assertEqual((r["build"].budget.value, r["build"].alert.value, r["review"].budget.value), (0, 0, 0))
        r = by_key(conf=dict(CONF, BUILD_HARD_USD="", BUILD_ALERT_USD=" ", SESSION_BUDGET_USD=""))
        self.assertEqual((r["build"].budget.value, r["build"].alert.value, r["review"].budget.value), (None, None, None))

    def test_a_role_without_model_runs_on_default_said_as_the_engines_default(self):
        m = by_key()["compact"].model
        self.assertEqual((m.value, m.source), ("default", "défaut du moteur (sessions.py)"))
        self.assertEqual(by_key()["compact"].model_id, "claude-sonnet-5-5")

    def test_a_model_policy_model_names_its_file(self):
        m = by_key()["grill"].model
        self.assertEqual((m.value, m.source, m.applied), ("slow", "operating/model-policy.json", True))


class Effort(unittest.TestCase):
    def test_effort_absent_is_the_models_default_not_a_value(self):
        e = by_key()["committee"].effort
        self.assertIsNone(e.value)
        self.assertEqual(e.source, "défaut du modèle (aucune clé effort)")

    def test_effort_of_the_policy_names_its_file(self):
        e = by_key()["grill"].effort
        self.assertEqual((e.value, e.source), ("high", "operating/model-policy.json"))


class Budget(unittest.TestCase):
    def test_budget_is_session_budget_usd_unless_a_launcher_imposes_it(self):
        pol = dict(POLICY, improve={"model": "default"})
        r = by_key(pol)
        self.assertEqual((r["improve"].budget.value, r["improve"].budget.source), (5, "guildery.conf SESSION_BUDGET_USD"))
        for key, usd, script in [("committee", 8, "bin/committee.bash"), ("grill", 6, "bin/grill"),
                                 ("straighten", 2, "bin/straighten")]:
            with self.subTest(role=key):
                self.assertEqual((r[key].budget.value, r[key].budget.source, r[key].budget.applied),
                                 (usd, f"lanceur {script} (--budget {usd})", True))

    def test_the_card_run_budget_and_the_card_total_come_from_the_conf(self):
        c = by_key()["card"]
        self.assertEqual((c.budget.value, c.budget.source), (20, "guildery.conf CARD_RUN_BUDGET_USD"))
        self.assertEqual((c.total.value, c.total.source), (60, "guildery.conf CARD_BUDGET_USD"))
        self.assertIsNone(by_key()["grill"].total)

    def test_card_rebase_takes_its_own_key_budget_and_no_card_total(self):
        real = json.loads((ROOT / "operating" / "model-policy.json").read_text())
        t = rs.template(real, CONF)
        r = t.for_role("card-rebase-2026-11-06-d2")
        self.assertEqual((r.key, r.effort.value, r.model.value), ("card-rebase", "medium", "default"))
        self.assertEqual((r.budget.value, r.budget.source), (3, "guildery.conf CARD_REBASE_BUDGET_USD"))
        self.assertIsNone(r.total)
        self.assertEqual(t.for_role("card-2026-11-06-d2").key, "card")   # the orchestrator keeps its own
        self.assertEqual(t.for_role("card-2026-11-06-d2").budget.source, "guildery.conf CARD_RUN_BUDGET_USD")

    def test_card_rebase_budget_follows_the_conf_and_has_a_default(self):
        real = json.loads((ROOT / "operating" / "model-policy.json").read_text())
        r = rs.template(real, {**CONF, "CARD_REBASE_BUDGET_USD": "1.5"}).for_role("card-rebase-x")
        self.assertEqual(r.budget.value, 1.5)
        r = rs.template(real, {k: v for k, v in CONF.items() if k != "CARD_REBASE_BUDGET_USD"}).for_role("card-rebase-x")
        self.assertEqual((r.budget.value, r.budget.source), (3, "défaut du tick (CARD_REBASE_BUDGET_USD absent)"))

    def test_a_supervisor_wake_is_capped_at_sup_wake_usd(self):
        policy = {**POLICY, "tm": {"model": "default", "effort": "low"}, "boardmaster": {"model": "default"}}
        r = by_key(policy, {**CONF, "SUP_WAKE_USD": "2"})
        for key in ("tm", "boardmaster"):
            self.assertEqual((r[key].budget.value, r[key].budget.source), (2, "guildery.conf SUP_WAKE_USD (un réveil)"))
        r = by_key(policy, CONF)
        self.assertEqual((r["tm"].budget.value, r["tm"].budget.source), (1, "défaut de Supervision.wake (SUP_WAKE_USD absent)"))

    def test_governor_ops_is_no_session_and_has_no_budget(self):
        r = by_key()["governor-ops"]
        self.assertFalse(r.session)
        self.assertIsNone(r.budget.value)
        self.assertEqual((r.budget.source, r.budget.applied), ("pas une session (lu par bin/tick)", False))
        self.assertTrue(by_key()["grill"].session)

    def test_compact_is_capped_by_its_launcher_according_to_the_mode(self):
        b = by_key()["compact"].budget
        self.assertIsNone(b.value)
        self.assertEqual(b.source, "lanceur bin/compact.bash (selon le mode : daily 2, weekly 5, production 3)")

    def test_an_empty_session_budget_is_no_cap(self):
        r = by_key(conf=dict(CONF, SESSION_BUDGET_USD=""))["review"]
        self.assertEqual((r.budget.value, r.budget.source), (None, "aucun plafond (SESSION_BUDGET_USD vide)"))

    def test_a_non_build_role_has_no_alert(self):
        self.assertIsNone(by_key()["review"].alert)


class SkillAndEnabled(unittest.TestCase):
    def test_skill_is_none_and_not_applied_enabled_is_yes_by_default(self):
        r = by_key()["review"]
        self.assertEqual((r.skill.value, r.skill.source, r.skill.applied), (None, "aucun skill", False))
        self.assertEqual((r.enabled.value, r.enabled.source, r.enabled.applied),
                         (True, "défaut : aucune clé enabled", True))

    def test_a_skill_of_the_policy_is_shown_not_applied_and_enabled_false_is_applied(self):
        pol = {"review": {"model": "default", "skill": "tdd"}, "shaper": {"model": "slow", "enabled": False}}
        r = by_key(pol)
        self.assertEqual((r["review"].skill.value, r["review"].skill.source, r["review"].skill.applied),
                         ("tdd", "operating/model-policy.json", False))
        self.assertEqual((r["shaper"].enabled.value, r["shaper"].enabled.source, r["shaper"].enabled.applied),
                         (False, "operating/model-policy.json", True))


class Launchers(unittest.TestCase):
    def test_launcher_literals_still_hold(self):
        flag = re.compile(r"--budget[\"']?,?\s*[\"']?(\d+)")
        for key, (script, usd) in rs.LAUNCHERS.items():
            with self.subTest(role=key):
                found = {int(n) for n in flag.findall((ROOT / script).read_text())}
                self.assertIn(usd, found)
        modes = (ROOT / "bin/compact.bash").read_text()
        for mode, usd in [("daily", 2), ("weekly", 5), ("production", 3)]:
            with self.subTest(compact=mode):
                self.assertRegex(modes, rf"budget={usd}\b")
        self.assertEqual(rs.LAUNCHERS["committee"], ("bin/committee.bash", 8))


SKILLS = {"tdd", "code-review", "analyse-guidee"}
OFF_POLICY = dict(POLICY, shaper={"model": "slow", "enabled": False})


def on_board(doc, policy=POLICY, board="data", skills=SKILLS):
    """(the BoardRoles, its roles by key) of a parsed contexts/<board>.json against the template of `policy`."""
    tpl = rs.template(policy, CONF, workflows=WORKFLOWS)
    boards = rs.board_roles(board, doc, tpl, skills)
    return boards, {r.key: r for r in tpl.on_board(boards)}


class BoardLayer(unittest.TestCase):
    def test_a_board_without_roles_block_inherits_every_field(self):
        boards, roles = on_board({"id": "tempo", "label": "Tempo", "status": "declared-not-wired"})
        self.assertEqual(boards.faults, ())
        self.assertEqual(boards.file, "contexts/data.json")
        self.assertEqual([r.key for r in roles.values()], [r.key for r in rs.template(POLICY, CONF).roles])
        for role in roles.values():
            self.assertEqual(role.state, "inherit")
            for f in (role.model, role.effort, role.budget, role.skill, role.enabled):
                self.assertEqual(f.state, "inherit")
        g = roles["grill"]
        self.assertEqual((g.model.value, g.model.source), ("slow", "operating/model-policy.json"))
        self.assertEqual((g.effort.value, g.budget.value), ("high", 6))

    def test_a_field_override_wins_and_names_its_file(self):
        _, roles = on_board({"roles": {"review": {"model": "scout", "effort": "low", "budget_usd": 3.5}}})
        r = roles["review"]
        self.assertEqual(r.state, "over")
        self.assertEqual((r.model.value, r.model.state, r.model.source), ("scout", "over", "surchargé · contexts/data.json"))
        self.assertEqual((r.effort.value, r.effort.state), ("low", "over"))
        self.assertEqual((r.budget.value, r.budget.state, r.budget.applied), (3.5, "over", True))
        self.assertEqual((r.skill.value, r.skill.state), (None, "inherit"))   # what the board does not say is inherited
        self.assertEqual((roles["grill"].state, roles["grill"].model.value), ("inherit", "slow"))

    def test_an_override_the_launch_does_not_apply_says_so(self):
        _, roles = on_board({"roles": {"committee": {"budget_usd": 3}, "review": {"skill": "tdd"},
                                       "governor-ops": {"model": "scout"}}})
        self.assertEqual((roles["committee"].budget.value, roles["committee"].budget.applied), (3, False))   # --budget 8 wins
        self.assertEqual((roles["review"].skill.value, roles["review"].skill.state, roles["review"].skill.applied),
                         ("tdd", "over", False))
        self.assertFalse(roles["governor-ops"].model.applied)   # no session of that role

    def test_enabled_false_makes_the_other_fields_sans_objet(self):
        _, roles = on_board({"roles": {"review": {"enabled": False, "model": "scout"}}})
        r = roles["review"]
        self.assertEqual(r.state, "off")
        self.assertEqual((r.enabled.value, r.enabled.state, r.enabled.source), (False, "over", "surchargé · contexts/data.json"))
        for f in (r.model, r.effort, r.budget, r.skill):
            self.assertEqual((f.value, f.state, f.source, f.applied), (None, "na", "sans objet", False))

    def test_a_role_the_template_disables_stays_off_and_its_fields_sans_objet(self):
        _, roles = on_board({"roles": {}}, policy=OFF_POLICY)
        r = roles["shaper"]
        self.assertEqual(r.state, "offInh")
        self.assertEqual((r.enabled.value, r.enabled.state, r.enabled.source), (False, "inherit", "operating/model-policy.json"))
        self.assertEqual((r.model.state, r.model.source), ("na", "sans objet"))

    def test_a_board_reenables_a_role_the_template_disables(self):
        _, roles = on_board({"roles": {"shaper": {"enabled": True, "effort": "low"}}}, policy=OFF_POLICY)
        r = roles["shaper"]
        self.assertEqual(r.state, "re")
        self.assertEqual((r.enabled.value, r.enabled.state), (True, "over"))
        self.assertEqual((r.model.value, r.model.state), ("slow", "inherit"))   # the fields count again
        self.assertEqual((r.effort.value, r.effort.state), ("low", "over"))

    def test_a_board_that_disables_what_the_template_disables_stays_inherited_off(self):
        _, roles = on_board({"roles": {"shaper": {"enabled": False}}}, policy=OFF_POLICY)
        self.assertEqual(roles["shaper"].state, "offInh")

    def test_an_invalid_block_is_refused_whole_with_its_faults(self):
        doc = {"roles": {"review": {"model": "scout"},                 # valid, yet not applied: the block is refused whole
                         "nobody": {"model": "scout"},                  # not a key of model-policy
                         "grill": {"model": "opus", "budget_usd": -1},
                         "card": {"skill": "../x", "enabled": "no"}}}
        boards, roles = on_board(doc)
        self.assertEqual(boards.faults, (
            "contexts/data.json roles.nobody: not a role of model-policy.json",
            "contexts/data.json roles.grill.model: scout, default or slow expected, got 'opus'",
            "contexts/data.json roles.grill.budget_usd: a number above 0 expected, got -1",
            "contexts/data.json roles.card.skill: a folder name of .claude/skills/ expected, got '../x'",
            "contexts/data.json roles.card.enabled: true or false expected, got 'no'"))
        self.assertEqual(boards.overrides, {})
        self.assertEqual({r.state for r in roles.values()}, {"inherit"})
        self.assertEqual(roles["review"].model.value, "default")

    def test_an_unknown_skill_name_is_a_fault(self):
        boards, _ = on_board({"roles": {"review": {"skill": "nope"}}})
        self.assertEqual(boards.faults, ("contexts/data.json roles.review.skill: no such folder in .claude/skills/, got 'nope'",))
        self.assertEqual(on_board({"roles": {"review": {"skill": "tdd"}}})[0].faults, ())

    def test_other_malformed_blocks_are_faults_not_crashes(self):
        for doc, fault in [({"roles": []}, "contexts/data.json roles: an object expected"),
                           ({"roles": {"review": "scout"}}, "contexts/data.json roles.review: an object expected"),
                           ({"roles": {"review": {"tours": 3}}}, "contexts/data.json roles.review.tours: unknown field"),
                           ({"roles": {"review": {"effort": "huge"}}},
                            "contexts/data.json roles.review.effort: low, medium, high, xhigh or max expected, got 'huge'"),
                           ({"roles": {"review": {"budget_usd": True}}},
                            "contexts/data.json roles.review.budget_usd: a number above 0 expected, got True"),
                           ("not a document", "contexts/data.json: an object expected")]:
            with self.subTest(doc=doc):
                self.assertEqual(on_board(doc)[0].faults, (fault,))


if __name__ == "__main__":
    unittest.main()
