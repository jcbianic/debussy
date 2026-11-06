"""guildery.domain.limits: the "may it start now?" rules, as tables of cases. Pure, no file, no clock."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain.limits import (FLAG_FILES, GUILDERY, MODULES, WEEK_S, Action, Allowed, Budget, Level, Limits, Quota,  # noqa: E402
                                    Refused, Snapshot, allow, board_of, budget_alert, hardstop, improve_held, is_worker, pace)

RESET = 1_800_000_000.0
START = RESET - WEEK_S
H = 3600


def snap(used=10.0, five=0.0, at_h=48.0, fetched_ago=60, flags=None, quota=True, **kw) -> Snapshot:
    """A snapshot `at_h` hours into the week; the reading `fetched_ago` seconds old."""
    now = START + at_h * H
    q = Quota(used, RESET, now - fetched_ago, five) if quota else None
    return Snapshot(now=now, flags=flags or {}, quota=q, **kw)


def spawn(role="build-12", **kw) -> Action:
    return Action("spawn", role=role, **kw)


def cause(verdict):
    return verdict.cause if isinstance(verdict, Refused) else None


class Pace(unittest.TestCase):
    def test_allowance_leads_by_a_day(self):
        # at 48 h: (48 + 24) / 168 = 42.9 %
        p = pace(snap(used=10, at_h=48))
        self.assertEqual((p.verdict, p.allowance, p.elapsed_h, p.hours_left), ("ok", 42.9, 48.0, 120.0))
        self.assertEqual(p.rc, 0)

    def test_allowance_at_the_start_and_capped_at_100(self):
        self.assertEqual(pace(snap(used=0, at_h=0)).allowance, 14.3)
        self.assertEqual(pace(snap(used=0, at_h=160)).allowance, 100.0)

    def test_thresholds_of_the_quota(self):
        # (week_used, five_hour_used, verdict, rc) at 48 h (allowance 42.9)
        for used, five, verdict, rc in [
            (42.9, 0, "ok", 0),            # on the allowance: not ahead
            (43.0, 0, "ahead", 1),         # past it
            (94.9, 0, "ahead", 1),         # just under the hard stop
            (95.0, 0, "hard", 3),          # the hard threshold is inclusive
            (10, 89.9, "ok", 0),
            (10, 90.0, "hold", 2),         # 5-hour hold, inclusive
            (95.0, 95.0, "hard", 3),       # hard before hold
            (10, None, "ok", 0),           # no 5-hour reading yet
        ]:
            with self.subTest(used=used, five=five):
                p = pace(snap(used=used, five=five))
                self.assertEqual((p.verdict, p.rc), (verdict, rc))

    def test_unknown_without_a_reading_or_with_a_stale_one(self):
        self.assertEqual(pace(snap(quota=False)).rc, 4)
        self.assertEqual(pace(snap(fetched_ago=3599)).rc, 0)
        self.assertEqual(pace(snap(fetched_ago=3600)).rc, 4)
        self.assertEqual(pace(snap(used=99, fetched_ago=7200)).verdict, "unknown")   # no limit holds without a reading

    def test_pace_until_inside_the_week_shortens_it(self):
        lim = Limits(pace_until=START + 84 * H)   # the week ends at 84 h: (48 + 24) / 84 = 85.7 %
        p = pace(snap(used=10, at_h=48, limits=lim))
        self.assertEqual((p.allowance, p.pace_h), (85.7, 84.0))

    def test_pace_until_outside_the_week_is_ignored(self):
        for pu in (START - H, RESET + H):
            self.assertEqual(pace(snap(at_h=48, limits=Limits(pace_until=pu))).pace_h, 168.0)

    def test_hardstop(self):
        self.assertFalse(hardstop(snap(used=94.9)))
        self.assertTrue(hardstop(snap(used=95.0)))
        self.assertFalse(hardstop(snap(used=99, quota=False)))


class BudgetInstruction(unittest.TestCase):
    def lv(self, mode, cap=None, h=10.0, at=48.0):
        return Level(mode, START + (at + h) * H, cap)

    def test_burn_week_drops_the_pace_and_moves_the_hard_stop_to_99(self):
        b = Budget(week=self.lv("burn"))
        self.assertEqual(pace(snap(used=90, budget=b)).verdict, "ok")      # ahead of pace, burning
        self.assertEqual(pace(snap(used=95, budget=b)).verdict, "ok")      # 95 is no longer the hard stop
        self.assertEqual(pace(snap(used=99, budget=b)).verdict, "hard")

    def test_frugal_week_caps_the_hard_stop(self):
        b = Budget(week=self.lv("frugal", cap=60))
        self.assertEqual(pace(snap(used=59, budget=b)).verdict, "ahead")
        self.assertEqual(pace(snap(used=60, budget=b)).verdict, "hard")

    def test_frugal_week_without_a_cap_keeps_the_base_hard_stop(self):
        self.assertEqual(pace(snap(used=94, budget=Budget(week=self.lv("frugal")))).verdict, "ahead")

    def test_frugal_window_holds_at_its_cap_never_looser_than_the_base(self):
        self.assertEqual(pace(snap(five=40, budget=Budget(five_hour=self.lv("frugal")))).verdict, "hold")   # default 40
        self.assertEqual(pace(snap(five=39, budget=Budget(five_hour=self.lv("frugal")))).verdict, "ok")
        self.assertEqual(pace(snap(five=70, budget=Budget(five_hour=self.lv("frugal", cap=80)))).verdict, "ok")
        self.assertEqual(pace(snap(five=90, budget=Budget(five_hour=self.lv("frugal", cap=95)))).verdict, "hold")

    def test_burn_window_changes_nothing_on_its_own(self):
        self.assertEqual(pace(snap(used=50, five=89, budget=Budget(five_hour=self.lv("burn")))).verdict, "ahead")

    def test_an_expired_level_is_ignored(self):
        b = Budget(week=self.lv("burn", h=-1))
        self.assertEqual(pace(snap(used=50, budget=b)).verdict, "ahead")
        self.assertEqual(pace(snap(used=50, budget=Budget(week=Level("burn", START + 48 * H)))).verdict, "ahead")   # until == now


class Spawn(unittest.TestCase):
    def test_nothing_in_the_way(self):
        self.assertEqual(allow(spawn(), snap()), Allowed())

    def test_no_build_stops_a_chantier_force_included_and_leaves_the_upkeep(self):
        s = snap(flags={"NO_BUILD": ""})
        for role, kw, stopped in [
            ("build-12", {}, True), ("build-12", {"force": True}, True), ("review-3", {}, True),
            ("release-review-1.3.10", {}, True), ("grill-1.3.10", {}, True),
            ("governor", {}, False), ("committee", {}, False), ("brief-x", {}, False), ("compact-x", {}, False),
            ("improve-x", {}, False), ("build-12", {"thread": "t1"}, False),   # a conversation turn is no chantier
        ]:
            with self.subTest(role=role, kw=kw):
                self.assertEqual(cause(allow(spawn(role, **kw), s)), "NO_BUILD" if stopped else None)

    def test_dept_heads_are_upkeep_only_when_in_the_roster(self):
        s = snap(flags={"NO_BUILD": ""}, departments=frozenset({"tech"}))
        self.assertEqual(allow(spawn("dept-tech"), s), Allowed())
        self.assertEqual(cause(allow(spawn("dept-ghost"), s)), "NO_BUILD")

    def test_no_improve_refuses_every_improve_with_the_first_line_as_motif(self):
        s = snap(flags={"NO_IMPROVE": "  réécriture en cours  "})
        r = allow(spawn("improve-x", force=True, force_unknown=True), s)
        self.assertEqual(r, Refused("auto-amélioration en pause (operating/NO_IMPROVE) : réécriture en cours", "NO_IMPROVE"))
        self.assertEqual(allow(spawn("build-1"), s), Allowed())

    def test_no_improve_without_a_motif(self):
        r = allow(spawn("improve-x"), snap(flags={"NO_IMPROVE": ""}))
        self.assertEqual(r.reason, "auto-amélioration en pause (operating/NO_IMPROVE)")

    def test_pause_lets_only_pause_allow_through_and_force_does_not_lift_it(self):
        s = snap(flags={"PAUSE": "vacances"}, pause_allow=("dept-", "thread"))
        for role, thread, ok in [("build-1", "", False), ("dept-tech", "", True), ("governor", "", False),
                                 ("governor", "t1", True), ("improve-x", "", False)]:
            with self.subTest(role=role, thread=thread):
                self.assertEqual(cause(allow(spawn(role, thread=thread, force=True), s)), None if ok else "PAUSE")

    def test_pause_with_an_empty_allow_list_stops_everything(self):
        self.assertEqual(cause(allow(spawn("dept-tech", thread="t"), snap(flags={"PAUSE": ""}))), "PAUSE")

    def test_the_hardstop_file_stops_everything_pause_allow_and_force_included(self):
        s = snap(flags={"HARDSTOP": "quota"}, pause_allow=("thread", "dept-"))
        self.assertEqual(cause(allow(spawn("dept-tech", thread="t", force=True), s)), "HARDSTOP")

    def test_ahead_of_pace_refuses_unless_forced(self):
        s = snap(used=60)
        self.assertEqual(cause(allow(spawn(), s)), "ahead-of-pace")
        self.assertEqual(allow(spawn(force=True), s), Allowed())

    def test_five_hour_hold_refuses_unless_forced(self):
        s = snap(five=95)
        self.assertEqual(cause(allow(spawn(), s)), "five-hour")
        self.assertEqual(allow(spawn(force=True), s), Allowed())

    def test_the_weekly_hard_cap_is_never_forced(self):
        self.assertEqual(cause(allow(spawn(force=True, force_unknown=True), snap(used=96))), "quota-hard")

    def test_unknown_quota_refuses_force_included(self):
        for s in (snap(quota=False), snap(fetched_ago=7200)):
            self.assertEqual(cause(allow(spawn(force=True), s)), "quota-unknown")

    def test_unknown_quota_lets_force_unknown_and_the_allow_list_through(self):
        s = snap(quota=False, quota_unknown_allow=("dept-", "thread"))
        self.assertEqual(allow(spawn("build-1", force_unknown=True), s), Allowed())
        self.assertEqual(allow(spawn("dept-tech"), s), Allowed())
        self.assertEqual(allow(spawn("governor", thread="t"), s), Allowed())
        self.assertEqual(cause(allow(spawn("build-1"), s)), "quota-unknown")

    def test_gate_order_no_build_before_pause_before_hardstop_before_quota(self):
        s = snap(used=99, flags={"NO_BUILD": "", "PAUSE": "", "HARDSTOP": ""})
        self.assertEqual(cause(allow(spawn(), s)), "NO_BUILD")
        s = snap(used=99, flags={"PAUSE": "", "HARDSTOP": ""})
        self.assertEqual(cause(allow(spawn(), s)), "PAUSE")
        s = snap(used=99, flags={"HARDSTOP": ""})
        self.assertEqual(cause(allow(spawn(), s)), "HARDSTOP")
        self.assertEqual(cause(allow(spawn(), snap(used=99))), "quota-hard")

    def test_a_queued_start_takes_no_allow_list_and_no_force(self):
        # bin/spawn-drain holds on PAUSE, on any non-zero usage check, whatever the lists say
        p = snap(flags={"PAUSE": ""}, pause_allow=("build-",))
        self.assertEqual(allow(spawn(), p), Allowed())
        self.assertEqual(cause(allow(spawn(queued=True), p)), "PAUSE")
        self.assertEqual(cause(allow(spawn(queued=True, force=True), snap(used=60))), "ahead-of-pace")
        u = snap(quota=False, quota_unknown_allow=("build-",))
        self.assertEqual(cause(allow(spawn(queued=True), u)), "quota-unknown")
        self.assertEqual(cause(allow(spawn(queued=True), snap(flags={"NO_BUILD": ""}))), "NO_BUILD")
        self.assertEqual(cause(allow(spawn(queued=True), snap(flags={"HARDSTOP": ""}))), "HARDSTOP")


class Tick(unittest.TestCase):
    def tick(self, s):
        return cause(allow(Action("tick"), s))

    def test_tick_steps_3_and_4(self):
        for s, expected in [
            (snap(), None), (snap(used=60), None),                  # ahead of pace: the tick goes on, scout model
            (snap(flags={"PAUSE": "x"}), "PAUSE"), (snap(flags={"HARDSTOP": "x"}), "HARDSTOP"),
            (snap(used=95), "quota-hard"), (snap(five=90), "five-hour"), (snap(quota=False), "quota-unknown"),
            (snap(quota=False, quota_unknown_allow=("thread",)), None),   # conversation turns only: the caller sorts at 4b
            (snap(flags={"NO_BUILD": ""}), None), (snap(flags={"NO_IMPROVE": ""}), None),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(self.tick(s), expected)


class Drive(unittest.TestCase):
    def drive(self, s):
        return cause(allow(Action("drive"), s))

    def test_drive_wake(self):
        self.assertIsNone(self.drive(snap()))
        self.assertEqual(self.drive(snap(used=60)), "ahead-of-pace")
        self.assertEqual(self.drive(snap(flags={"NO_BUILD": ""})), "NO_BUILD")

    def test_frugal_week_suspends_the_drive(self):
        b = Budget(week=Level("frugal", START + 100 * H))
        self.assertEqual(self.drive(snap(budget=b)), "budget-frugal")

    def test_burn_week_wakes_it_even_ahead_of_pace(self):
        b = Budget(week=Level("burn", START + 100 * H))
        self.assertIsNone(self.drive(snap(used=60, budget=b)))


class Improve(unittest.TestCase):
    def test_improve_queue_and_compaction_wait_for_no_improve(self):
        for name in ("improve-queue", "compact-weekly"):
            with self.subTest(name=name):
                self.assertIsNone(cause(allow(Action("improve", name=name), snap())))
                r = allow(Action("improve", name=name), snap(flags={"NO_IMPROVE": "motif"}))
                self.assertEqual(r.cause, "NO_IMPROVE")
                self.assertIn("motif", r.reason)

    def test_other_flags_do_not_touch_it(self):
        self.assertIsNone(cause(allow(Action("improve"), snap(flags={"NO_BUILD": "", "PAUSE": ""}))))


class Modules(unittest.TestCase):
    def test_empty_list_switches_nothing_off(self):
        for m in MODULES:
            self.assertEqual(allow(Action("module", name=m), snap()), Allowed())

    def test_listed_names_are_off_whole_names_only(self):
        s = snap(modules_off=frozenset({"verify", "publish"}))
        self.assertEqual(cause(allow(Action("module", name="publish"), s)), "module-off")
        self.assertEqual(cause(allow(Action("module", name="verify"), s)), "module-off")
        self.assertEqual(allow(Action("module", name="stacks"), s), Allowed())
        self.assertEqual(allow(Action("module", name="release"), s), Allowed())
        self.assertEqual(allow(Action("module", name="release-watch"), s), Allowed())

    def test_unknown_name_switches_nothing_off(self):
        self.assertEqual(allow(Action("module", name="nope"), snap(modules_off=frozenset({"verify"}))), Allowed())
        self.assertEqual(allow(Action("module", name=""), snap(modules_off=frozenset({"verify"}))), Allowed())


class Outside(unittest.TestCase):
    def test_discord_off_by_flag_or_by_module(self):
        a = Action("discord")
        self.assertEqual(allow(a, snap()), Allowed())
        self.assertEqual(cause(allow(a, snap(flags={"DISCORD_OFF": ""}))), "DISCORD_OFF")
        self.assertEqual(cause(allow(a, snap(modules_off=frozenset({"discord"})))), "module-off")

    def test_remote_hold(self):
        a = Action("remote")
        self.assertEqual(allow(a, snap()), Allowed())
        self.assertEqual(cause(allow(a, snap(flags={"REMOTE_HOLD": "x"}))), "REMOTE_HOLD")

    def test_pause_does_not_touch_discord_nor_remote(self):
        s = snap(flags={"PAUSE": ""})
        self.assertEqual(allow(Action("discord"), s), Allowed())
        self.assertEqual(allow(Action("remote"), s), Allowed())

    def test_unknown_kind_is_refused(self):
        self.assertEqual(cause(allow(Action("teleport"), snap())), "unknown-action")


class Alerts(unittest.TestCase):
    def test_budget_alert_is_told_once_past_the_amount(self):
        for cost, alert, told, due in [(4.99, 5, False, False), (5, 5, False, False), (5.01, 5, False, True),
                                       (9, 5, True, False), (9, None, False, False)]:
            with self.subTest(cost=cost, alert=alert, told=told):
                self.assertEqual(budget_alert(cost, alert, told), due)


class Names(unittest.TestCase):
    def test_flag_files_are_the_ones_of_guildery_conf(self):
        self.assertEqual(FLAG_FILES["PAUSE"], "operating/PAUSE")
        self.assertEqual(FLAG_FILES["HARDSTOP"], "runtime/quota.hardstop")
        self.assertEqual(set(FLAG_FILES), {"PAUSE", "HARDSTOP", "NO_BUILD", "NO_IMPROVE", "DISCORD_OFF", "REMOTE_HOLD"})


class CardIsUpkeep(unittest.TestCase):
    """card-<id>: an orchestrated card's session, upkeep like improve-*: no chantier, held by NO_IMPROVE, not by NO_BUILD."""
    ID = "card-2026-11-04-d3"

    def test_it_is_not_a_chantier(self):
        self.assertFalse(is_worker(self.ID, "", ()))

    def test_no_improve_refuses_it_even_forced(self):
        r = allow(spawn(self.ID, force=True, force_unknown=True), snap(flags={"NO_IMPROVE": "motif"}))
        self.assertEqual(cause(r), "NO_IMPROVE")

    def test_no_build_alone_does_not_stop_it(self):
        self.assertEqual(allow(spawn(self.ID), snap(flags={"NO_BUILD": ""})), Allowed())

    def test_pause_stops_it_unless_pause_allow_lists_it(self):
        self.assertEqual(cause(allow(spawn(self.ID), snap(flags={"PAUSE": ""}, pause_allow=()))), "PAUSE")


class NoImproveHoldsOnlyTheGuilderyBoard(unittest.TestCase):
    """NO_IMPROVE stops the Guildery's cards, not a product's (Inklyne); an unreadable context is the Guildery; PAUSE stops all."""
    HELD = {"NO_IMPROVE": "m"}

    def test_board_of_a_context_is_the_guildery_unless_it_is_a_plain_slug(self):
        for ctx in ("", "self", "foo-bar", "Inklyne", "../x", None):
            self.assertEqual(board_of(ctx), GUILDERY, ctx)
        self.assertEqual(GUILDERY, "self")
        self.assertEqual(board_of("inklyne"), "inklyne")

    def test_improve_held_by_board(self):
        self.assertEqual(improve_held(self.HELD, ""), Refused("auto-amélioration en pause (operating/NO_IMPROVE) : m", "NO_IMPROVE"))
        self.assertIsNone(improve_held(self.HELD, "inklyne"))
        self.assertIsNone(improve_held({}, ""))

    def test_a_product_card_passes_the_hold_but_not_the_pause(self):
        self.assertEqual(allow(spawn("card-d1", board="inklyne"), snap(flags=self.HELD)), Allowed())
        self.assertEqual(cause(allow(spawn("card-d1"), snap(flags=self.HELD))), "NO_IMPROVE")
        self.assertEqual(cause(allow(spawn("card-d1", board="inklyne"), snap(flags={"PAUSE": ""}))), "PAUSE")

    def test_improve_is_held_whatever_the_board(self):
        self.assertEqual(cause(allow(spawn("improve-d1", board="inklyne"), snap(flags=self.HELD))), "NO_IMPROVE")


class SupervisorIsUpkeepPausedFirst(unittest.TestCase):
    """tm-<board>-<n>, boardmaster, dispatch-<board>: supervisors. Upkeep (NO_BUILD does not hold them), held by
    NO_IMPROVE and PAUSE (PAUSE_ALLOW never lifts them), and paused before any card-* run under quota pressure:
    ahead of pace even forced, five-hour window at FIVE_HOUR_FRUGAL_PCT, quota unknown whatever the allow lists say."""
    ROLES = ("tm-self-1", "boardmaster", "dispatch-self")

    def test_ahead_of_pace_refuses_it_even_forced(self):
        for role in self.ROLES:
            with self.subTest(role=role):
                self.assertEqual(cause(allow(spawn(role, force=True), snap(used=60))), "ahead-of-pace")

    def test_no_build_does_not_hold_it_and_it_is_no_chantier(self):
        for role in self.ROLES:
            with self.subTest(role=role):
                self.assertEqual(allow(spawn(role), snap(flags={"NO_BUILD": ""})), Allowed())
                self.assertFalse(is_worker(role, "", ()))

    def test_no_improve_refuses_it_even_forced(self):
        r = allow(spawn("tm-self-1", force=True, force_unknown=True), snap(flags={"NO_IMPROVE": "motif"}))
        self.assertEqual(r, Refused("auto-amélioration en pause (operating/NO_IMPROVE) : motif", "NO_IMPROVE"))

    def test_pause_allow_never_lifts_it(self):
        s = snap(flags={"PAUSE": ""}, pause_allow=("tm-", "boardmaster", "dispatch-", "thread"))
        for role in self.ROLES:
            with self.subTest(role=role):
                self.assertEqual(cause(allow(spawn(role, force=True), s)), "PAUSE")

    def test_five_hour_window_at_the_frugal_threshold_refuses_it_with_an_ok_pace(self):
        s = snap(five=40)
        self.assertEqual(pace(s).verdict, "ok")
        self.assertEqual(cause(allow(spawn("tm-self-1", force=True), s)), "five-hour-frugal")
        self.assertEqual(allow(spawn("tm-self-1"), snap(five=39.9)), Allowed())
        self.assertEqual(allow(spawn(CardIsUpkeep.ID), s), Allowed())   # a card run still starts

    def test_unknown_quota_refuses_it_whatever_lets_others_through(self):
        s = snap(quota=False, quota_unknown_allow=("tm-", "boardmaster", "dispatch-"))
        for role in self.ROLES:
            with self.subTest(role=role):
                self.assertEqual(cause(allow(spawn(role, force=True, force_unknown=True), s)), "quota-unknown")

    def test_the_hard_stops_hold_it(self):
        self.assertEqual(cause(allow(spawn("boardmaster"), snap(flags={"HARDSTOP": ""}))), "HARDSTOP")
        self.assertEqual(cause(allow(spawn("boardmaster", force=True), snap(used=96))), "quota-hard")
        self.assertEqual(cause(allow(spawn("boardmaster", force=True), snap(five=95))), "five-hour")

    def test_nothing_in_the_way(self):
        for role in self.ROLES:
            self.assertEqual(allow(spawn(role), snap()), Allowed())

    def test_is_supervisor_names_the_three_families_only(self):
        from guildery.domain.limits import is_supervisor
        for role, yes in [("tm-self-1", True), ("boardmaster", True), ("dispatch-self", True),
                          ("card-x", False), ("improve-x", False), ("governor", False), ("tmux", False)]:
            with self.subTest(role=role):
                self.assertEqual(is_supervisor(role), yes)

    def test_a_card_run_keeps_its_rules(self):
        self.assertEqual(allow(spawn(CardIsUpkeep.ID, force=True), snap(used=60)), Allowed())
        self.assertEqual(allow(spawn(CardIsUpkeep.ID), snap(flags={"PAUSE": ""}, pause_allow=("card-",))), Allowed())
        self.assertEqual(allow(spawn(CardIsUpkeep.ID, force_unknown=True), snap(quota=False)), Allowed())


class SummaryIsUpkeep(unittest.TestCase):
    def test_a_release_summary_session_is_not_a_chantier(self):
        from guildery.domain import limits
        self.assertFalse(limits.is_worker("summary-1.7.0", "", ()))
        self.assertTrue(limits.is_worker("build-12", "", ()))


if __name__ == "__main__":
    unittest.main()
