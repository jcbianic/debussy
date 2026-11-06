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
        "BUILD_HARD_USD": "30", "CARD_RUN_BUDGET_USD": "20", "CARD_BUDGET_USD": "60"}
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
    def test_the_template_lists_the_14_model_policy_keys_in_file_order(self):
        real = json.loads((ROOT / "operating" / "model-policy.json").read_text())
        roles = rs.template(real, CONF).roles
        self.assertEqual([r.key for r in roles],
                         ["grill", "grill-judge", "shaper", "release-review", "postmortem", "improve", "card",
                          "committee", "governor-ops", "build", "review", "straighten", "compact", "demo"])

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


if __name__ == "__main__":
    unittest.main()
