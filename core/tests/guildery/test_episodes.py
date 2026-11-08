"""domain/episodes.py: a card's episodes, opened when its class enters an incident cause and closed when it leaves it, one
incident v2 per closed episode, never one per tick (SUP-2, design § 6). Pure: the classes come from supervision.classify on
literal signals, the clock is a parameter."""
import json
import sys
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import card_log, episodes, supervision  # noqa: E402
from guildery.domain.supervision import Signals, Thresholds  # noqa: E402

T = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)
TH = Thresholds(silent_s=30)


def at(s: float) -> datetime:
    return T + timedelta(seconds=s)


def journal(*lines: dict) -> card_log.Journal:
    entries = [{"at": (T - timedelta(hours=3)).isoformat(), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": ""},
               {"at": (T - timedelta(hours=2)).isoformat(), "from": "director", "kind": "answer", "verdict": "go"}]
    entries += [{"from": "orchestrator", **line} for line in lines]
    return card_log.fold(entries)


def running(activity: datetime = T, run: str = "R1", **kw) -> Signals:
    return Signals(card="d1", journal=kw.pop("journal", journal()), run_id=run, run_status="running", run_started_at=T - timedelta(hours=1),
                   activity_at=activity, **kw)


class Walk:
    """A card walked tick by tick: its open episodes kept, the ended ones gathered."""

    def __init__(self, th: Thresholds = TH):
        self.th, self.open, self.ended = th, {}, []

    def tick(self, sig: Signals | None, now: datetime):
        c = supervision.classify(sig, self.th, now) if sig is not None else None
        self.open, ended = episodes.step(self.open, c, sig, self.th, now)
        self.ended += ended
        return c


class Step(unittest.TestCase):
    def test_thirty_silent_ticks_then_moving_are_one_episode_of_1800_s(self):
        w = Walk()
        ids = set()
        for k in range(30):   # silent since T, seen at T+30 s, then every 60 s
            self.assertEqual(w.tick(running(), at(30 + 60 * k)).cls, "run-silent")
            ids |= {e.id for e in w.open.values()}
            self.assertEqual(w.ended, [])
        w.tick(running(activity=at(1800)), at(1800))   # its files moved: moving
        self.assertEqual(ids, {"d1:run-silent:20261105T140000"})
        [e] = w.ended
        self.assertEqual((e.episode.cause, e.until, e.next_cls), ("run-silent", at(1800), "moving"))
        doc = episodes.incident(e, [])
        self.assertEqual((doc["v"], doc["episode"], doc["duration_s"], doc["outcome"], doc["detected_by"], doc["board"], doc["step"]),
                         (2, "d1:run-silent:20261105T140000", 1800, "cleared", "tick", "self", "building"))
        self.assertEqual((doc["since"], doc["until"]), ("2026-11-05T15:00:00+01:00", "2026-11-05T15:30:00+01:00"))
        self.assertEqual(w.open, {})

    def test_a_tick_resume_in_the_window_is_its_remedy_and_the_outcome_moved(self):
        w = Walk(Thresholds())
        self.assertEqual(w.tick(running(), at(1200)).cls, "run-silent")
        self.assertEqual(w.tick(running(activity=at(1500), run="R2"), at(1500)).cls, "moving")
        [e] = w.ended
        actions = [json.loads(episodes.action(at(600), "tick", "resume", "d1", run="R2")),
                   json.loads(episodes.action(at(-600), "tick", "resume", "d1", run="R0")),   # before the episode
                   json.loads(episodes.action(at(600), "tick", "resume", "d9", run="R9"))]    # another card
        doc = episodes.incident(e, actions)
        self.assertEqual(doc["outcome"], "moved")
        self.assertEqual(doc["remedies"], [{"at": "2026-11-05T15:10:00+01:00", "by": "tick", "act": "resume", "run": "R2"}])

    def test_a_look_a_refusal_or_a_pending_line_is_no_remedy_and_an_aside_counts_once(self):
        # review 2 P2: only acts that happened count; a look reads, a refused call did nothing, an aside is one act
        w = Walk(Thresholds())
        self.assertEqual(w.tick(running(), at(1200)).cls, "run-silent")
        self.assertEqual(w.tick(running(activity=at(1500)), at(1500)).cls, "moving")
        line = lambda s, by, verb, **f: json.loads(episodes.action(at(s), by, verb, "d1", **f))
        noise = [line(300, "tm-self-1", "look", result="ok"),
                 line(310, "tm-self-1", "stop", result="refused: stop: 1 per episode"),
                 line(320, "not-a-supervisor", "stop", result="refused: not a supervisor"),
                 line(330, "tm-self-1", "aside", result="pending", hold="h1")]
        doc = episodes.incident(w.ended[0], noise)
        self.assertEqual((doc["remedies"], doc["outcome"]), ([], "cleared"))
        doc = episodes.incident(w.ended[0], noise + [line(340, "tm-self-1", "aside", result="ok", hold="h1"),
                                                     line(350, "tm-self-1", "nudge", result="failed: no run")])
        self.assertEqual(doc["remedies"], [{"at": "2026-11-05T15:05:40+01:00", "by": "tm-self-1", "act": "aside", "run": None}])
        self.assertEqual(doc["outcome"], "moved")

    def test_a_line_without_an_episode_id_counts_after_since_up_to_until_and_after_the_last_incident(self):
        # review 3 S3.1: the window's start is exclusive and starts no earlier than the card's last incident's until, so a line
        # at the instant one episode closes and the next one starts belongs to the first only
        e = episodes.Ended(episodes.Episode("d1:run-silent:x", "d1", "run-silent", "R2", at(0), at(1200)), at(1800), "moving")
        line = lambda s: json.loads(episodes.action(at(s), "tick", "resume", "d1", run="R2"))
        acts = lambda doc: [r["at"][11:19] for r in doc["remedies"]]
        lines = [line(0), line(60), line(600), line(1800), line(1860)]
        self.assertEqual(acts(episodes.incident(e, lines)), ["15:01:00", "15:10:00", "15:30:00"])
        self.assertEqual(acts(episodes.incident(e, lines, after=at(60))), ["15:10:00", "15:30:00"])
        self.assertEqual(acts(episodes.incident(e, lines, after=at(-600))), ["15:01:00", "15:10:00", "15:30:00"])

    def test_a_line_with_an_episode_id_belongs_only_to_the_episode_of_its_key(self):
        e = episodes.Ended(episodes.Episode("d1:run-silent:x", "d1", "run-silent", "R1", at(0), at(1200)), at(1800), "moving")
        line = lambda verb, ep: json.loads(episodes.action(at(600), "tm-self-1", verb, "d1", run="R", episode=ep, result="ok"))
        doc = episodes.incident(e, [line("stop", "d1:run-silent:R1"), line("nudge", "d1:stopped:R1"),
                                    line("aside", "d1:moving:R2"), line("note", "d9:run-silent:R1")])
        self.assertEqual([r["act"] for r in doc["remedies"]], ["stop", "nudge"])
        w = episodes.Ended(episodes.Episode("d1:director-wait:x", "d1", "director-wait", "q1@2026-11-05T14:00:00Z", at(0), at(1200)),
                           at(1800), "moving")
        self.assertEqual([r["act"] for r in episodes.incident(w, [line("note", "d1:director-overdue:q1")])["remedies"]], ["note"])

    def test_a_director_retry_in_the_window_is_director_acted(self):
        w = Walk(Thresholds())
        self.assertEqual(w.tick(running(), at(1200)).cls, "run-silent")
        self.assertEqual(w.tick(running(activity=at(1500), run="R2"), at(1500)).cls, "moving")
        doc = episodes.incident(w.ended[0], [json.loads(episodes.action(at(300), "director", "retry", "d1", run="R1"))])
        self.assertEqual(doc["outcome"], "director-acted")

    def test_silent_then_restarts_spent_supersedes_and_opens_a_new_episode(self):
        w = Walk()
        w.tick(running(), at(60))
        c = w.tick(replace(running(), run_status="failed", respawns=2), at(600))
        self.assertEqual(c.cls, "restarts-spent")
        [e] = w.ended
        self.assertEqual(episodes.incident(e, [])["outcome"], "superseded")
        self.assertEqual([x.cause for x in w.open.values()], ["restarts-spent"])

    def test_a_new_key_for_the_same_cause_closes_and_reopens(self):
        w = Walk()
        w.tick(running(), at(60))
        w.tick(running(run="R2", activity=at(300)), at(360))
        [e] = w.ended
        self.assertEqual(e.episode.key, "R1")
        [o] = w.open.values()
        self.assertEqual((o.cause, o.key, o.id), ("run-silent", "R2", "d1:run-silent:20261105T140500"))

    def test_held_opens_only_after_the_held_threshold(self):
        th = Thresholds(silent_s=0, held_s=3600)
        w = Walk(th)
        held = Signals(card="d1", journal=journal(), run_id="R1", run_status="failed", held_since=T)
        self.assertEqual(w.tick(held, at(1800)).cls, "held")
        self.assertEqual(w.open, {})
        w.tick(held, at(3600))
        [o] = w.open.values()
        self.assertEqual((o.cause, o.since, o.id), ("held", T, "d1:held:20261105T140000"))

    def test_director_wait_opens_on_overdue_and_stays_open_while_he_is_away(self):
        th = Thresholds(wait_s=1800)
        w = Walk(th)
        j = journal({"at": T.isoformat(), "kind": "ask", "id": "q1", "text": "a or b?", "options": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                     "recommendation": {"option": "a", "why": "w"}, "validate": False})
        self.assertEqual(j.awaiting, "director")
        sig = Signals(card="d1", journal=j, run_id="R1", run_status="done", wait_since=T, wait_item="q1", director_active=True)
        self.assertEqual(w.tick(sig, at(1800)).cls, "director-overdue")
        [o] = w.open.values()
        self.assertEqual((o.cause, o.since, o.key), ("director-wait", T, "q1@2026-11-05T14:00:00Z"))
        self.assertEqual(w.tick(replace(sig, director_active=False), at(2400)).cls, "awaiting-director")
        self.assertEqual([x.id for x in w.open.values()], [o.id])
        self.assertEqual(w.ended, [])

    def test_an_open_wait_persisted_with_the_bare_item_key_stays_the_same_episode(self):
        # review 2 P5: before review 1's X2 the director classes' key was the bare item (q1); the first tick after the
        # upgrade must not supersede the wait it already holds (one spurious incident.card per waiting card)
        w = Walk(Thresholds(wait_s=1800))
        j = journal({"at": T.isoformat(), "kind": "ask", "id": "q1", "text": "a or b?", "options": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                     "recommendation": {"option": "a", "why": "w"}, "validate": False})
        sig = Signals(card="d1", journal=j, run_id="R1", run_status="done", wait_since=T, wait_item="q1", director_active=True)
        w.tick(sig, at(1800))
        [o] = w.open.values()
        w.open = episodes.load(json.loads(json.dumps(episodes.dump({o.cause: replace(o, key="q1")}))))   # the old state file
        for s in (at(2400), at(3000)):
            w.tick(sig, s)
            w.tick(replace(sig, director_active=False), s)
        self.assertEqual(w.ended, [])
        self.assertEqual([(x.id, x.key) for x in w.open.values()], [(o.id, "q1@2026-11-05T14:00:00Z")])
        w.tick(replace(sig, wait_item="q2", wait_since=at(3000)), at(5000))   # another ask: a new episode, the old one ends
        self.assertEqual([e.episode.key for e in w.ended], ["q1@2026-11-05T14:00:00Z"])

    def test_a_card_gone_closes_its_episode(self):
        w = Walk()
        w.tick(running(), at(60))
        w.tick(None, at(600))
        [e] = w.ended
        self.assertEqual((e.next_cls, episodes.incident(e, [])["outcome"]), ("gone", "closed"))

    def test_a_deliberate_stop_opens_no_episode(self):
        w = Walk()
        self.assertEqual(w.tick(replace(running(), run_status="stopped"), at(0)).cls, "stopped")
        self.assertEqual((w.open, w.ended), ({}, []))

    def test_the_open_episodes_survive_a_dump_and_load(self):
        w = Walk()
        w.tick(running(), at(60))
        doc = json.loads(json.dumps(episodes.dump(w.open)))
        self.assertEqual(episodes.load(doc), w.open)
        self.assertEqual(episodes.load({"run-silent": {"id": 3}}), {})


if __name__ == "__main__":
    unittest.main()
