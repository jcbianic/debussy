"""domain/supervise_caps.py: who may call a supervisor verb, on which class, how often (SUP-9, design § 8.2), through refusal().

The caps count the ledger's lines (runtime/supervision/actions.jsonl) of the same verb whose result starts with « ok »; a day is
the Paris day of `now`; an episode is the card's (class, key); a wake is the caller's session, the ledger's `run` of a verb that
targets no run."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import incidents, supervise_caps  # noqa: E402
from guildery.domain.card_log import Journal  # noqa: E402
from guildery.domain.supervision import CardClass  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=PARIS)


def line(verb, at="2026-11-05T09:00:00+01:00", by="tm-self-1", card="", run="", episode="", result="ok"):
    d = {"at": at, "by": by, "verb": verb, "result": result}
    d.update({k: v for k, v in (("card", card), ("run", run), ("episode", episode)) if v})
    return d


def refusal(verb, lines=(), kind="tm", cls="moving", by="tm-self-1", card="c1", episode="c1:moving:R1", wake="S1", now=NOW, card_board=""):
    return supervise_caps.refusal(verb, kind=kind, card_class=cls, lines=lines, by=by, card=card, episode=episode, wake=wake,
                                  now=now, tz=PARIS, card_board=card_board)


class Boards(unittest.TestCase):
    def test_board_of_a_role(self):
        self.assertEqual([supervise_caps.board_of(r) for r in ("tm-self-1", "tm-inklyne-12", "boardmaster", "boardmaster-inklyne", "dispatch-self", "")],
                         ["self", "inklyne", "self", "inklyne", "", ""])
        self.assertEqual(supervise_caps.BM_BOARDS, ("self", "inklyne"))
        self.assertEqual([supervise_caps.bm_of(b) for b in ("self", "inklyne")], ["boardmaster", "boardmaster-inklyne"])

    def test_rebase_and_reland_are_refused_on_a_product_card_naming_the_draft_pr(self):
        for verb, cls in (("rebase", supervise_caps.REBASE[0]), ("reland", "land-stuck")):
            with self.subTest(verb=verb):
                why = refusal(verb, cls=cls, by="tm-inklyne-1", card_board="inklyne")
                self.assertIn("draft PR", why)
                self.assertIn("bin/land", why)
                self.assertEqual(refusal(verb, cls=cls, card_board="self"), "")
                self.assertEqual(refusal(verb, cls=cls), "")

    def test_a_product_card_keeps_the_other_verbs(self):
        for verb in ("look", "nudge", "note"):
            self.assertEqual(refusal(verb, by="tm-inklyne-1", card_board="inklyne"), "")

    def test_escalate_by_a_board_without_a_board_master_is_refused_saying_so(self):
        self.assertIn("no Board Master for board tempo", refusal("escalate", cls="", by="tm-tempo-1"))
        self.assertEqual(refusal("escalate", cls="", by="tm-self-1"), "")
        self.assertEqual(refusal("escalate", cls="", by="tm-inklyne-1"), "")


class Roles(unittest.TestCase):
    def test_a_task_master_and_the_board_master_have_their_own_verbs(self):
        for verb in ("look", "note", "retry", "memo"):
            with self.subTest(verb=verb):
                self.assertEqual(refusal(verb, kind="tm", cls="restarts-spent"), "")
                self.assertEqual(refusal(verb, kind="boardmaster", by="boardmaster", cls="restarts-spent"), "")
        for verb, cls in (("nudge", "moving"), ("rebase", "land-stuck"), ("stop", "run-silent"), ("grant", "budget"), ("escalate", "")):
            with self.subTest(verb=verb):
                self.assertEqual(refusal(verb, cls=cls), "")
                self.assertIn("task-master", refusal(verb, kind="boardmaster", by="boardmaster", cls=cls))
        for verb in ("reassign", "report"):
            with self.subTest(verb=verb):
                self.assertEqual(refusal(verb, kind="boardmaster", by="boardmaster"), "")
                self.assertIn("Board Master", refusal(verb))

    def test_an_unknown_verb_or_caller_is_refused(self):
        self.assertIn("unknown verb", refusal("merge"))
        self.assertNotEqual(refusal("look", kind=""), "")
        self.assertNotEqual(refusal("look", kind="dispatch"), "")

    def test_kind_of_a_role(self):
        self.assertEqual([supervise_caps.kind_of(r) for r in ("tm-self-1", "boardmaster", "boardmaster-inklyne", "boardmaster-tempo", "dispatch-self", "", "card-c1")],
                         ["tm", "boardmaster", "boardmaster", "", "", "", ""])

    def test_the_default_episode_is_the_card_its_class_and_key(self):
        c = CardClass("c1", "run-silent", "R7", None, True)
        self.assertEqual(supervise_caps.default_episode(c), "c1:run-silent:R7")


class Classes(unittest.TestCase):
    def test_a_nudge_wants_a_card_a_task_master_can_move(self):
        for cls in ("blocked", "restarts-spent", "run-silent", "land-stuck", "stopped", "restarting", "moving"):
            with self.subTest(cls=cls):
                self.assertEqual(refusal("nudge", cls=cls), "")
        for cls in ("awaiting-director", "director-overdue", "landing", "held", "later", "budget"):
            with self.subTest(cls=cls):
                self.assertIn(cls, refusal("nudge", cls=cls))
                self.assertIn(cls, refusal("rebase", cls=cls))

    def test_reland_wants_a_land_stuck_card_and_a_task_master(self):
        self.assertEqual(refusal("reland", cls="land-stuck"), "")
        self.assertIn("task-master", refusal("reland", kind="boardmaster", by="boardmaster", cls="land-stuck"))
        self.assertIn("moving", refusal("reland", cls="moving"))

    def test_a_rebase_wants_a_card_with_no_run_to_wait_for(self):
        for cls in ("blocked", "restarts-spent", "land-stuck", "stopped"):
            with self.subTest(cls=cls):
                self.assertEqual(refusal("rebase", cls=cls), "")
        for cls in ("run-silent", "restarting", "moving"):   # a run goes or the tick starts one: two sessions would write the branch
            with self.subTest(cls=cls):
                self.assertIn(cls, refusal("rebase", cls=cls))

    def test_stop_retry_and_grant_want_their_one_class(self):
        self.assertIn("moving", refusal("stop", cls="moving"))
        self.assertIn("moving", refusal("retry", cls="moving"))
        self.assertIn("moving", refusal("grant", cls="moving"))

    def test_look_and_note_take_any_live_class(self):
        for cls in ("awaiting-director", "director-overdue", "held", "later", "budget", "moving"):
            self.assertEqual(refusal("look", cls=cls), "")
            self.assertEqual(refusal("note", cls=cls), "")


class Caps(unittest.TestCase):
    def test_six_notes_per_card_per_paris_day(self):
        six = [line("note", card="c1", at=f"2026-11-05T0{h}:00:00+01:00") for h in range(1, 7)]
        self.assertIn("6 per card per day", refusal("note", six))
        self.assertEqual(refusal("note", six, card="c2"), "")
        self.assertEqual(refusal("note", six[1:]), "")

    def test_the_paris_day_is_counted_not_utc(self):
        # 23:30 UTC on the 4th is 00:30 in Paris on the 5th: it counts; 23:59 Paris on the 4th does not.
        today = [line("note", card="c1", at="2026-11-04T23:30:00+00:00")] * 6
        yesterday = [line("note", card="c1", at="2026-11-04T23:59:00+01:00")] * 6
        self.assertNotEqual(refusal("note", today), "")
        self.assertEqual(refusal("note", yesterday), "")

    def test_only_ok_lines_of_the_same_verb_count(self):
        refused = [line("note", card="c1", result="refused: cap")] * 6
        others = [line("look", card="c1")] * 6
        self.assertEqual(refusal("note", refused + others), "")

    def test_one_nudge_per_episode(self):
        done = [line("nudge", card="c1", episode="c1:moving:R1")]
        self.assertIn("1 per episode", refusal("nudge", done))
        self.assertEqual(refusal("nudge", done, episode="c1:moving:R2"), "")     # a new run: a new episode

    def test_stop_once_per_episode_and_twice_per_card_per_day(self):
        one = [line("stop", card="c1", episode="c1:run-silent:R1")]
        self.assertIn("1 per episode", refusal("stop", one, cls="run-silent", episode="c1:run-silent:R1"))
        two = one + [line("stop", card="c1", episode="c1:run-silent:R2")]
        self.assertIn("2 per card per day", refusal("stop", two, cls="run-silent", episode="c1:run-silent:R3"))
        old = [line("stop", card="c1", episode=f"c1:run-silent:R{n}", at="2026-11-04T12:00:00+01:00") for n in (1, 2)]
        self.assertEqual(refusal("stop", old, cls="run-silent", episode="c1:run-silent:R3"), "")

    def test_reland_once_per_episode_and_twice_per_card_per_day(self):
        one = [line("reland", card="c1", episode="c1:land-stuck:L1")]
        self.assertIn("1 per episode", refusal("reland", one, cls="land-stuck", episode="c1:land-stuck:L1"))
        two = one + [line("reland", card="c1", episode="c1:land-stuck:L2")]
        self.assertIn("2 per card per day", refusal("reland", two, cls="land-stuck", episode="c1:land-stuck:L3"))

    def test_one_grant_per_card_for_its_lifetime(self):
        long_ago = [line("grant", card="c1", episode="c1:budget:R1", at="2026-10-01T12:00:00+02:00")]
        self.assertIn("1 per card", refusal("grant", long_ago, cls="budget", episode="c1:budget:R9"))
        self.assertEqual(refusal("grant", long_ago, cls="budget", card="c2"), "")

    def test_three_escalations_per_instance_per_day(self):
        three = [line("escalate", run=f"S{n}") for n in range(3)]
        self.assertIn("3 per day", refusal("escalate", three, card="", cls=""))
        self.assertEqual(refusal("escalate", three, by="tm-self-2", card="", cls=""), "")

    def test_one_memo_per_wake(self):
        done = [line("memo", run="S1")]
        self.assertIn("1 per wake", refusal("memo", done, card="", cls="", wake="S1"))
        self.assertEqual(refusal("memo", done, card="", cls="", wake="S2"), "")
        self.assertEqual(refusal("memo", done, by="boardmaster", kind="boardmaster", card="", cls="", wake="S1"), "")

    def test_look_is_free(self):
        self.assertEqual(refusal("look", [line("look", card="c1")] * 50), "")

    def test_the_board_master_s_daily_caps(self):
        for verb in ("reassign", "tell-director"):
            with self.subTest(verb=verb):
                three = [line(verb, by="boardmaster", card="c1")] * 3
                self.assertIn("3 per day", refusal(verb, three, kind="boardmaster", by="boardmaster"))
        report = [line("report", by="boardmaster", run="S1")]
        self.assertIn("1 per wake", refusal("report", report, kind="boardmaster", by="boardmaster", card="", cls=""))

    def test_a_line_with_no_readable_instant_counts_for_no_day(self):
        bad = [line("note", card="c1", at="yesterday")] * 6
        self.assertEqual(refusal("note", bad), "")


class AsideCaps(unittest.TestCase):
    """aside: a task-master 3 per card per Paris day (the Board Master's asides on that card count), the Board Master 6 per day."""

    def test_a_task_master_s_fourth_aside_on_a_card_is_refused(self):
        three = [line("aside", card="c1")] * 3
        self.assertIn("3 per card per day", refusal("aside", three))
        self.assertEqual(refusal("aside", three, card="c2"), "")
        self.assertEqual(refusal("aside", three[1:]), "")

    def test_the_board_master_s_asides_on_the_card_count_for_the_task_master(self):
        theirs = [line("aside", by="boardmaster", card="c1")] * 3
        self.assertIn("3 per card per day", refusal("aside", theirs))

    def test_the_board_master_has_six_a_day_on_any_cards(self):
        bm = dict(kind="boardmaster", by="boardmaster")
        self.assertEqual(refusal("aside", [line("aside", by="boardmaster", card="c1")] * 3 + [line("aside", card="c1")] * 3, **bm), "")
        six = [line("aside", by="boardmaster", card=f"c{n}") for n in range(6)]
        self.assertIn("6 per day", refusal("aside", six, card="c9", **bm))

    def test_a_pending_aside_counts_until_its_final_line_supersedes_it(self):
        def held(n, result="pending", **kw):
            return dict(line("aside", card="c1", result=result, **kw), hold=f"h{n}", cost_usd=0.5)
        pending = [held(n) for n in range(3)]                     # three asides in their turn, or killed in it
        self.assertIn("3 per card per day", refusal("aside", pending))
        final = [held(0), held(0, "ok digest"), held(1), held(1, "failed: aside: timeout"), held(2)]
        self.assertEqual(refusal("aside", final), "")              # 1 ok + 1 still pending; the failed one is no aside done
        self.assertIn("3 per card per day", refusal("aside", final + [held(3, "ok digest")]))

    def test_the_rule_of_a_kind(self):
        r = supervise_caps.RULES["aside"]
        self.assertEqual([(r.of(k).card_day, r.of(k).day) for k in ("tm", "boardmaster")], [(3, 0), (0, 6)])
        self.assertIs(supervise_caps.RULES["note"].of("tm"), supervise_caps.RULES["note"])


class AsideTier(unittest.TestCase):
    """aside_tier: the fork of the run's session (tier 3) only when SUP_ASIDE_FORK allows it and the fork can be done and paid."""
    OK = dict(agent="claude", session="s1", transcript=True, cwd=True, running=False, context_tokens=50_000, price_in=3.0,
              budget_usd=0.5)

    def tier(self, flag="idle", **kw):
        return supervise_caps.aside_tier(flag, **{**self.OK, **kw})

    def test_off_or_an_unknown_flag_is_always_the_digest(self):
        self.assertEqual([self.tier(f) for f in ("off", "", "yes", "idle", "live")], ["digest"] * 3 + ["fork"] * 2)

    def test_a_running_run_forks_only_when_live(self):
        self.assertEqual((self.tier("idle", running=True), self.tier("live", running=True)), ("digest", "fork"))

    def test_only_a_claude_run_whose_session_transcript_and_folder_are_there(self):
        for kw in ({"agent": "omp"}, {"agent": "claude-cloud"}, {"session": ""}, {"transcript": False}, {"cwd": False}):
            with self.subTest(**kw):
                self.assertEqual(self.tier(**kw), "digest")

    def test_the_context_must_be_known_and_its_reading_within_the_budget(self):
        self.assertEqual(self.tier(context_tokens=166_000), "fork")       # 0.498 $
        self.assertEqual(self.tier(context_tokens=170_000), "digest")     # 0.51 $
        self.assertEqual(self.tier(context_tokens=None), "digest")
        self.assertEqual(self.tier(price_in=None), "digest")


class Spend(unittest.TestCase):
    """family_of and spent: whose daily cap a role spends, and what that family spent in a Paris day (pure)."""

    def test_the_family_of_a_role(self):
        self.assertEqual([supervise_caps.family_of(r) for r in ("tm-self-1", "dispatch-self", "boardmaster", "boardmaster-inklyne", "card-c1", "tm-")],
                         ["tm-self", "tm-self", "boardmaster", "boardmaster-inklyne", "", ""])

    def test_the_day_cap_of_a_family(self):
        def cap(family, **conf):
            return supervise_caps.day_cap(family, lambda key, default: conf.get(key, default))
        conf = {"SUP_TM_DAY_USD": 5, "SUP_BM_DAY_USD": 6, "SUP_BM_INKLYNE_DAY_USD": 3}
        self.assertEqual([cap(f, **conf) for f in ("tm-self", "tm-inklyne", "boardmaster", "boardmaster-inklyne")], [5, 5, 6, 3])
        self.assertEqual(cap("boardmaster-inklyne", SUP_BM_DAY_USD=4), 4)   # no key of its own: the Board Master's

    def test_the_spend_of_a_paris_day_is_the_runs_and_the_ledger_s_costs(self):
        runs = [("tm-self-1", "2026-11-05T09:00:00+01:00", 1.0), ("dispatch-self", "2026-11-05T00:30:00+01:00", 0.25),
                ("tm-self-1", "2026-11-04T23:59:00+01:00", 9.0), ("tm-other-1", "2026-11-05T09:00:00+01:00", 9.0),
                ("boardmaster", "2026-11-05T09:00:00+01:00", 9.0)]
        lines = [dict(line("aside", card="c1"), cost_usd=0.5), dict(line("aside", by="tm-self-2", card="c2"), cost_usd=0.04),
                 dict(line("aside", by="boardmaster", card="c1"), cost_usd=0.5), dict(line("look", card="c1"), cost_usd=True),
                 dict(line("aside", card="c1", at="2026-11-04T10:00:00+01:00"), cost_usd=0.5)]
        self.assertEqual(supervise_caps.spent("tm-self", runs, lines, now=NOW, tz=PARIS), 1.79)

    def test_a_pending_aside_s_reserved_cost_counts_until_its_final_line_replaces_it(self):
        def held(n, result, cost):
            return dict(line("aside", card="c1", result=result), hold=f"h{n}", cost_usd=cost)
        lines = [held(0, "pending", 0.5), held(1, "pending", 0.5), held(0, "ok digest", 0.03), held(2, "pending", 0.5),
                 held(2, "failed: aside: exit 1", 0.2)]
        self.assertEqual(supervise_caps.spent("tm-self", [], lines, now=NOW, tz=PARIS), 0.73)   # 0.03 + 0.5 (h1 killed) + 0.2


class Limits(unittest.TestCase):
    def test_the_text_limits_and_the_arguments_each_verb_needs(self):
        R = supervise_caps.RULES
        self.assertEqual((R["memo"].chars, R["report"].chars, R["note"].chars), (2000, 1500, 600))
        # the words that reach another session's prompt or the Director (review 1, Y3)
        self.assertEqual([R[v].chars for v in ("escalate", "nudge", "tell-director", "message")], [1500] * 4)
        self.assertEqual(set(R["note"].needs), {"card", "text", "topic"})
        self.assertEqual(set(R["stop"].needs), {"card", "run"})
        self.assertEqual(set(R["reassign"].needs), {"card", "to"})
        self.assertEqual(set(R["grant"].needs), {"card", "text"})
        self.assertEqual(set(R["memo"].needs), {"text"})
        self.assertEqual(set(R["look"].needs), {"card"})


class Reply(unittest.TestCase):
    def test_reply_is_the_task_master_s_six_a_day_of_1500_characters_on_no_card(self):
        R = supervise_caps.RULES["reply"]
        self.assertEqual((R.who, R.needs, R.classes, R.day, R.chars), (("tm",), ("text",), (), 6, 1500))
        self.assertEqual(refusal("reply", card="", cls=""), "")
        self.assertIn("task-master", refusal("reply", kind="boardmaster", by="boardmaster", card="", cls=""))
        done = [line("reply", run="S1")] * 6
        self.assertIn("6 per day", refusal("reply", done, card="", cls="", wake="S2"))


class Acts(unittest.TestCase):
    """SUP_BM_ACTS (SUP-13): what the Board Master may do before SUP-14 reroutes the governor's escalations to it."""

    def test_off_allows_looking_and_writing_its_own_files_only(self):
        for verb in ("look", "aside", "memo", "report"):
            self.assertEqual(supervise_caps.acts_refusal(verb, "boardmaster", "off"), "", verb)
        for verb in ("note", "tell-director", "message", "retry", "reassign"):
            self.assertIn("SUP_BM_ACTS=off", supervise_caps.acts_refusal(verb, "boardmaster", "off"), verb)

    def test_talk_adds_note_tell_director_and_message_on_adds_the_rest(self):
        for verb in ("note", "tell-director", "message"):
            self.assertEqual(supervise_caps.acts_refusal(verb, "boardmaster", "talk"), "", verb)
        for verb in ("retry", "reassign"):
            self.assertIn("SUP_BM_ACTS=talk", supervise_caps.acts_refusal(verb, "boardmaster", "talk"), verb)
            self.assertEqual(supervise_caps.acts_refusal(verb, "boardmaster", "on"), "", verb)

    def test_an_unknown_flag_is_off_and_a_task_master_is_never_held(self):
        self.assertIn("SUP_BM_ACTS=off", supervise_caps.acts_refusal("note", "boardmaster", "yes"))
        self.assertEqual(supervise_caps.acts_refusal("note", "tm", "off"), "")

    def test_on_is_every_verb_of_the_board_master(self):
        bm = {v for v, r in supervise_caps.RULES.items() if supervise_caps.BM in r.who}
        self.assertEqual(set(supervise_caps.ACTS["on"]), bm)

    def test_postmortem_is_one_per_wake_for_both_and_passes_with_the_acts_off(self):
        # SUP-17: it writes only the caller's own report
        r = supervise_caps.RULES["postmortem"]
        self.assertEqual((r.who, r.needs, r.wake, r.chars), (("tm", "boardmaster"), ("text",), 1, 6000))
        self.assertEqual(supervise_caps.acts_refusal("postmortem", "boardmaster", "off"), "")
        done = [line("postmortem", run="S1")]
        self.assertIn("1 per wake", refusal("postmortem", done, card="", cls="", wake="S1"))
        self.assertEqual(refusal("postmortem", done, card="", cls="", wake="S2"), "")

    def test_message_is_the_board_master_s_four_a_day_to_a_task_master(self):
        r = supervise_caps.RULES["message"]
        self.assertEqual((r.who, set(r.needs), r.day), (("boardmaster",), {"to", "text"}, 4))
        lines = [line("message", by="boardmaster")] * 4
        self.assertIn("4 per day", refusal("message", lines, kind="boardmaster", by="boardmaster", card=""))
        self.assertIn("Board Master", refusal("message"))


def inc(episode, cause="run-silent", at="2026-11-04T10:00:00+01:00"):
    return incidents.Incident("incident.card", cause, datetime.fromisoformat(at), episode=episode)


GOOD = {"idea": "Borner bin/test", "cause": "run-silent", "evidence": ["e1", "e2"], "expected_effect": "Moins de runs figés."}


class Proposals(unittest.TestCase):
    """SUP-13 slice 6: the Board Master's `propose`: its document, its evidence, the open cards per cause."""

    def test_the_document_s_faults(self):
        self.assertEqual(supervise_caps.proposal_faults(GOOD), [])
        self.assertEqual(supervise_caps.proposal_faults("x"), ["proposal: a JSON object {idea, cause, evidence, expected_effect}"])
        bad = {"idea": "", "cause": "nope", "evidence": ["e1", 3], "expected_effect": " "}
        self.assertEqual(supervise_caps.proposal_faults(bad), ["idea: empty", "cause: not an incident cause",
                                                              "evidence: a list of episode ids", "expected_effect: empty"])
        self.assertEqual(supervise_caps.proposal_faults(GOOD | {"evidence": []}), ["evidence: a list of episode ids"])

    def test_two_distinct_episodes_of_the_cause_in_7_days_and_no_open_card(self):
        now = NOW
        two = [inc("e1"), inc("e2"), inc("e3", "blocked")]
        self.assertEqual(supervise_caps.evidence_refusal(GOOD, two, {}, now), "")
        self.assertIn("1 of", supervise_caps.evidence_refusal(GOOD | {"evidence": ["e1", "e1"]}, two, {}, now))
        self.assertIn("2 at least", supervise_caps.evidence_refusal(GOOD | {"evidence": ["e1", "e3"]}, two, {}, now))
        old = [inc("e1"), inc("e2", at="2026-10-28T09:00:00+01:00")]
        self.assertIn("2 at least", supervise_caps.evidence_refusal(GOOD, old, {}, now))
        self.assertIn("d7", supervise_caps.evidence_refusal(GOOD, two, {"run-silent": ["d7"]}, now))

    def test_open_cards_per_cause(self):
        lines = [{"card": "d1", "cause": "run-silent"}, {"card": "d2", "cause": "blocked"}, {"card": "d3", "cause": "held"},
                 {"card": "d4", "cause": "land-stuck"}]
        journals = {"d1": Journal(mode="orchestrated", verdict="go"), "d2": Journal(mode="orchestrated", verdict="close"),
                    "d3": Journal(mode="orchestrated")}
        self.assertEqual(supervise_caps.open_cards(lines, journals, landed={"d3"}), {"run-silent": ["d1"]})


if __name__ == "__main__":
    unittest.main()
