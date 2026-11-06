"""guildery.domain.card_log: the journal's line rules, its fold, and the refusals."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import card_log as L  # noqa: E402
from guildery.domain.framing import ITEM_ID  # noqa: E402


class Lines:
    """Builds journal lines, one minute apart."""
    def __init__(self):
        self.n = 0
        self.rows = []

    def add(self, kind, sender="orchestrator", **f):
        self.n += 1
        self.rows.append({"at": f"2026-11-04T10:{self.n:02d}:00+01:00", "from": sender, "kind": kind, **f})
        return self

    def armed(self, mode="orchestrated", idea="une idée"):
        return self.add("armed", "engine", mode=mode, idea=idea, context="")

    def frame(self, *qs):
        return self.add("frame", file="memory/log/proposals/x.json", title="t", questions=list(qs))

    def ask(self, qid="q1", validate=False, **extra):
        return self.add("ask", id=qid, text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                        recommendation={"option": "a", "why": "w"}, validate=validate, **extra)

    def answer(self, **f):
        return self.add("answer", "director", **f)

    def go(self):
        return self.answer(verdict="go")

    def proof(self):
        return self.add("proof", file="bridge/review/improve-x.md", note=True)

    def build(self):
        return self.add("build", worktree=".worktrees/improve-x", branch="improve-x")

    def fold(self):
        return L.fold(self.rows)


class EntryFaults(unittest.TestCase):
    def test_valid_lines(self):
        for r in Lines().armed().frame().ask().go().proof().build().add("ready").add("blocked", why="w").add("phase", label="l").add(
                "say", type="plan", text="t").rows:
            self.assertEqual(L.entry_faults(r), [], r)

    def test_faults(self):
        base = {"at": "2026-11-04T10:00:00+01:00", "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "i", "context": ""}
        for over, word in (({"kind": "nope"}, "kind"), ({"from": "bot"}, "from"), ({"at": None}, "at"), ({"at": "yesterday"}, "at"),
                           ({"mode": "x"}, "mode")):
            self.assertTrue(any(f.startswith(word) for f in L.entry_faults(base | over)), over)
        self.assertEqual(L.entry_faults(base), [])
        self.assertEqual(L.entry_faults(base | {"screen": "/board/tasks/x?vue=tests"}), [])
        for screen in ("a b", "x" * 201, 3, ""):
            self.assertTrue(any(f.startswith("screen") for f in L.entry_faults(base | {"screen": screen})), screen)
        self.assertEqual(L.entry_faults("x"), ["entry: not an object"])
        say = {"at": base["at"], "from": "orchestrator", "kind": "say", "type": "chat", "text": "t"}
        self.assertEqual(len(L.entry_faults(say)), 1)
        self.assertEqual(L.entry_faults(say | {"type": "update", "text": ""}), ["text: empty"])
        one = Lines().ask().rows[0] | {"options": [{"id": "a", "label": "A"}]}
        self.assertIn("options: a list of 2 to 4 objects", L.entry_faults(one))
        ans = {"at": base["at"], "from": "director", "kind": "answer"}
        self.assertEqual(L.entry_faults(ans), ["answer: a verdict, a question or a text"])
        self.assertEqual(L.entry_faults(ans | {"verdict": "maybe"}), [f"verdict: one of {'|'.join(L.VERDICTS)}"])
        self.assertEqual(L.entry_faults(ans | {"question": "q1", "option": "a"}), [])
        self.assertEqual(L.entry_faults(ans | {"text": "fais plutôt ainsi"}), [])   # the Director's own message
        self.assertEqual(L.entry_faults(ans | {"text": "  "}), ["text: empty"])
        self.assertEqual(L.entry_faults(ans | {"text": "t" * 3001}), ["text: 3001 > 3000"])
        self.assertEqual(L.entry_faults(ans | {"verdict": "go", "text": ""}), [])   # a verdict may carry an empty note


class DesignAsk(unittest.TestCase):
    def test_a_design_question_has_no_faults_another_topic_or_a_validation_with_one_does(self):
        self.assertEqual(L.TOPICS, ("conception",))
        self.assertEqual(L.entry_faults(Lines().ask(topic="conception").rows[0]), [])
        self.assertEqual(L.entry_faults(Lines().ask(topic="autre").rows[0]), ["topic: one of conception"])
        self.assertEqual(len(L.entry_faults(Lines().ask(validate=True, topic="conception").rows[0])), 1)
        self.assertEqual(L.entry_faults(Lines().ask().rows[0]), [])

    def test_a_design_question_stays_open_and_awaits_the_director(self):
        j = Lines().armed().frame().ask("q1", topic="conception").fold()
        self.assertEqual((j.open_questions, j.awaiting), (("q1",), "director"))
        self.assertEqual(Lines().armed().frame().ask("q1", topic="conception").answer(question="q1", option="a").fold().open_questions, ())


class DesignFiles(unittest.TestCase):
    def test_is_design_file_is_the_basename_improve_star_proto_star(self):
        for p in ("bridge/review/improve-x-proto-a.png", "improve-x-proto-a.txt", "/h/bridge/review/improve-2026-11-05-d3-proto-liste.webp"):
            self.assertTrue(L.is_design_file(p), p)
        for p in ("bridge/review/improve-x.md", "bridge/review/improve-x-avant.png", "bridge/proto-a.png", "bridge/improve-x/proto-a.png", ""):
            self.assertFalse(L.is_design_file(p), p)

    def test_proto_screens_are_no_proof(self):
        for name in ("improve-x-proto-a.png", "improve-x-proto-a.txt"):
            r = Lines().armed().frame().go().add("proof", file=f"bridge/review/{name}", note=False)
            self.assertEqual(r.fold().proofs, 0, name)
            self.assertEqual(L.refusal(r.fold(), "validate"), "pas de preuve déposée depuis le Go", name)
        r = Lines().armed().frame().go().add("proof", file="bridge/review/improve-x-proto-a.png", note=False).add("proof", file="bridge/review/improve-x.md", note=True)
        self.assertEqual(r.fold().proofs, 1)
        self.assertEqual(Lines().armed().frame().go().add("proof", file="bridge/review/improve-x-avant.png", note=False).fold().proofs, 1)


class Fold(unittest.TestCase):
    def test_empty_and_unarmed(self):
        self.assertEqual(L.fold([]), L.Journal())
        self.assertEqual(L.fold(Lines().add("say", type="update", text="x").rows).mode, "")

    def test_armed_sets_mode_last_wins(self):
        j = Lines().armed("orchestrated", "a").fold()
        self.assertEqual((j.mode, j.idea), ("orchestrated", "a"))
        self.assertEqual(Lines().armed("classic").armed("orchestrated", "b").fold().idea, "b")
        self.assertEqual(Lines().armed("orchestrated").armed("classic").fold().mode, "classic")

    def test_frame_with_questions_awaits(self):
        j = Lines().armed().frame("q1", "q2").fold()
        self.assertEqual((j.awaiting, j.open_questions), ("director", ("q1", "q2")))
        self.assertEqual(Lines().armed().frame().fold().awaiting, "director")   # the verdict itself is awaited

    def test_answer_question_lifts_question_not_verdict(self):
        j = Lines().armed().frame("q1").answer(question="q1", option="a").fold()
        self.assertEqual(j.open_questions, ())
        self.assertEqual((j.awaiting, j.verdict), ("director", None))   # the verdict is still awaited

    def test_a_text_alone_raises_nothing(self):
        for r in (Lines().armed().frame("q1"), Lines().armed().frame().go().build(), Lines().armed().frame().go().proof().ask("v", validate=True)):
            before = r.fold()
            after = r.answer(text="fais plutôt ainsi").fold()
            self.assertEqual(after, replace(before, last_at=after.last_at))
        j = Lines().armed().answer(text="bonjour").fold()
        self.assertEqual((j.mode, j.awaiting, j.verdict, j.open_questions), ("orchestrated", "", None, ()))

    def test_go_lifts_everything(self):
        j = Lines().armed().frame("q1", "q2").go().fold()
        self.assertEqual((j.awaiting, j.open_questions, j.verdict), ("", (), "go"))
        self.assertIsNotNone(j.go_at)
        for v in ("reframe", "close"):
            self.assertEqual(Lines().armed().frame("q1").answer(verdict=v).fold().awaiting, "")
        self.assertEqual(Lines().armed().frame().answer(verdict="later").fold().awaiting, "director")

    def test_ask_stays_open_until_answered(self):
        r = Lines().armed().frame().go().ask("q2")
        self.assertEqual((r.fold().awaiting, r.fold().open_questions), ("director", ("q2",)))
        self.assertEqual(r.answer(question="q2", option="a").fold().awaiting, "")

    def test_validate_ask_after_proof(self):
        r = Lines().armed().frame().go().proof().ask("v1", validate=True)
        j = r.fold()
        self.assertEqual((j.validating, j.awaiting, j.proofs, j.open_questions), (True, "director", 1, ()))
        self.assertEqual(r.answer(verdict="validate").fold().validating, False)
        r2 = Lines().armed().frame().go().proof().ask("v1", validate=True).answer(verdict="refuse")
        self.assertEqual((r2.fold().validating, r2.fold().awaiting), (False, ""))

    def test_validated_until_refused_reframed_reasked_or_new_go(self):
        def validated():   # the builder appends in place: a fresh one per case
            return Lines().armed().frame().go().proof().ask("v1", validate=True).answer(verdict="validate")
        self.assertFalse(L.Journal().validated)
        self.assertFalse(Lines().armed().frame().go().proof().ask("v1", validate=True).fold().validated)
        self.assertTrue(validated().fold().validated)
        self.assertTrue(validated().build().add("ready").fold().validated)
        self.assertTrue(validated().ask("q3").fold().validated)
        self.assertTrue(validated().answer(text="un mot").fold().validated)
        self.assertFalse(validated().answer(verdict="refuse").fold().validated)
        self.assertFalse(validated().answer(verdict="reframe").fold().validated)
        self.assertFalse(validated().go().fold().validated)
        self.assertFalse(validated().ask("v2", validate=True).fold().validated)

    def test_ready_blocked_refused(self):
        r = Lines().armed().frame().go().build()
        self.assertEqual((r.fold().ready, r.fold().built_at is not None), (False, True))
        self.assertTrue(r.add("ready").fold().ready)
        self.assertEqual((r.add("blocked", why="coincée").fold().ready, r.fold().blocked), (False, "coincée"))
        r2 = Lines().armed().frame().go().build().add("ready").answer(verdict="refuse")
        self.assertEqual((r2.fold().ready, r2.fold().blocked), (False, ""))
        r3 = Lines().armed().frame().go().build().add("ready").answer(verdict="reframe")
        self.assertFalse(r3.fold().ready)

    def test_ready_before_go_does_not_count(self):
        self.assertFalse(Lines().armed().build().add("ready").go().fold().ready)
        self.assertEqual(Lines().armed().proof().go().fold().proofs, 0)
        self.assertIsNone(Lines().armed().build().go().fold().built_at)

    def test_phase_last_at_and_invalid_lines_ignored(self):
        r = Lines().armed().add("phase", label="un").add("phase", label="deux")
        rows = r.rows + [{"at": "x", "kind": "say"}, {"truncated": True}, "junk"]
        j = L.fold(rows)
        self.assertEqual((j.phase, j.last_at), ("deux", L.moment.parse(r.rows[-1]["at"])))


class Reframing(unittest.TestCase):
    """`reframing`: the orchestrator owes a new frame after the Director's answer to a framing question or Adjust."""
    @staticmethod
    def at(n):
        return L.moment.parse(f"2026-11-04T10:{n:02d}:00+01:00")   # Lines() writes its n-th line at this instant

    def test_what_the_last_line_leaves_in_reframing(self):
        # (name, journal before the last line, the last line's fields, expected (reframing, at line number or 0 for none))
        two = lambda: Lines().armed().frame("q1", "q2")   # armed = line 1, frame = line 2
        cases = [
            ("a frame alone", two(), None, ("", 0)),
            ("answer to a frame question", two(), {"question": "q1", "option": "a"}, ("answer", 3)),
            ("answer to the other frame question once the first is answered", two().answer(question="q1", option="a"),
             {"question": "q2", "option": "b"}, ("answer", 4)),
            ("the same frame question answered a second time", two().answer(question="q1", option="a"),
             {"question": "q1", "option": "b"}, ("answer", 4)),
            ("reframe", two(), {"verdict": "reframe"}, ("reframe", 3)),
            ("reframe with a note", two(), {"verdict": "reframe", "text": "autrement"}, ("reframe", 3)),
            ("reframe on a question line", two(), {"verdict": "reframe", "question": "q1", "option": "a"}, ("reframe", 3)),
            ("go", two().answer(question="q1", option="a"), {"verdict": "go"}, ("", 0)),
            ("go and a frame question on one line", two(), {"verdict": "go", "question": "q1", "option": "a"}, ("", 0)),
            ("later", two().answer(question="q1", option="a"), {"verdict": "later"}, ("", 0)),
            ("later and a frame question on one line", two(), {"verdict": "later", "question": "q1", "option": "a"}, ("", 0)),
            ("close", two().answer(verdict="reframe"), {"verdict": "close"}, ("", 0)),
            ("answer to a conception ask", two().ask("q3", topic="conception"), {"question": "q3", "option": "a"}, ("", 0)),
            ("answer to a plain ask outside the frame", two().ask("q3"), {"question": "q3", "option": "a"}, ("", 0)),
            ("a text alone", two(), {"text": "bonjour"}, ("", 0)),
            ("validate", two().go().proof().ask("v1", validate=True), {"verdict": "validate"}, ("", 0)),
            ("refuse", two().go().proof().ask("v1", validate=True), {"verdict": "refuse"}, ("", 0)),
            ("a frame without questions, then reframe", Lines().armed().frame(), {"verdict": "reframe"}, ("reframe", 3)),
        ]
        for name, r, fields, (want, n) in cases:
            with self.subTest(name):
                if fields is not None:
                    r.answer(**fields)
                j = r.fold()
                self.assertEqual((j.reframing, j.reframing_at), (want, self.at(n) if n else None))

    def test_a_text_alone_keeps_a_reframing_in_progress(self):
        j = Lines().armed().frame("q1").answer(question="q1", option="a").answer(text="et vite").fold()
        self.assertEqual((j.reframing, j.reframing_at), ("answer", self.at(3)))
        j = Lines().armed().frame("q1").answer(verdict="reframe").answer(text="et vite").fold()
        self.assertEqual((j.reframing, j.reframing_at), ("reframe", self.at(3)))

    def test_a_new_frame_clears_it_and_its_questions_count_afresh(self):
        r = Lines().armed().frame("q1", "q2").answer(question="q1", option="a")
        self.assertEqual(r.fold().reframing, "answer")
        r.frame("q3")   # line 4
        j = r.fold()
        self.assertEqual((j.reframing, j.reframing_at), ("", None))
        self.assertEqual((j.awaiting, j.open_questions), ("director", ("q3",)))
        r.answer(question="q2", option="a")   # q2 belonged to the old frame: no reframing, and no open question either
        self.assertEqual(r.fold().reframing, "")
        r.answer(question="q3", option="a")
        self.assertEqual((r.fold().reframing, r.fold().reframing_at), ("answer", self.at(6)))

    def test_a_journal_before_any_frame_or_unarmed_has_none(self):
        self.assertEqual(Lines().armed().fold().reframing, "")
        self.assertEqual(Lines().armed().answer(question="q1", option="a").fold().reframing, "")
        self.assertEqual(L.fold([]).reframing, "")

    def test_reframing_does_not_move_awaiting_nor_open_questions(self):
        j = Lines().armed().frame("q1", "q2").answer(question="q1", option="a").fold()
        self.assertEqual((j.reframing, j.awaiting, j.open_questions), ("answer", "director", ("q2",)))
        j = Lines().armed().frame("q1").answer(verdict="reframe").fold()
        self.assertEqual((j.reframing, j.awaiting, j.verdict), ("reframe", "", "reframe"))


class Refusal(unittest.TestCase):
    def test_unknown_and_classic(self):
        self.assertEqual(L.refusal(L.Journal(), "say"), "carte inconnue")
        self.assertIn("classic", L.refusal(Lines().armed("classic").fold(), "say"))

    def test_free_verbs(self):
        j = Lines().armed().fold()
        for v in ("say", "phase", "blocked", "thread", "frame", "ask"):
            self.assertIsNone(L.refusal(j, v), v)

    def test_needs_a_go(self):
        j = Lines().armed().frame().fold()
        for v in ("build", "ready", "proof", "validate"):
            self.assertEqual(L.refusal(j, v), "pas de Go dans le journal", v)

    def test_ready_needs_build_and_proof(self):
        r = Lines().armed().frame().go()
        self.assertEqual(L.refusal(r.fold(), "ready"), "pas de build depuis le Go")
        r.build()
        self.assertIsNone(L.refusal(r.fold(), "ready"))
        self.assertEqual(L.refusal(r.fold(), "ready", proof_needed=True), "preuve manquante")
        self.assertIsNone(L.refusal(r.fold(), "ready", proof_needed=True, proof_there=True))

    def test_frame_after_go_or_close(self):
        self.assertIn("Go", L.refusal(Lines().armed().frame().go().fold(), "frame"))
        self.assertEqual(L.refusal(Lines().armed().frame().answer(verdict="close").fold(), "frame"), "carte fermée")
        self.assertEqual(L.refusal(Lines().armed().frame().answer(verdict="close").fold(), "ask"), "carte fermée")

    def test_validate_needs_proof_since_go(self):
        r = Lines().armed().frame().go()
        self.assertEqual(L.refusal(r.fold(), "validate"), "pas de preuve déposée depuis le Go")
        self.assertIsNone(L.refusal(r.proof().fold(), "validate"))


class AnswerRefusal(unittest.TestCase):
    def test_an_open_question_is_answerable_an_answered_or_unknown_one_is_not(self):
        r = Lines().armed().frame("q1").ask("q2")
        for q in ("", "q1", "q2"):
            self.assertIsNone(L.refusal(r.fold(), "answer", question=q), q)
        r.answer(question="q1", option="a")
        self.assertEqual(L.refusal(r.fold(), "answer", question="q1"), "question déjà répondue ou inconnue")
        self.assertEqual(L.refusal(r.fold(), "answer", question="nope"), "question déjà répondue ou inconnue")
        self.assertIsNone(L.refusal(r.fold(), "answer", question="q2"))
        self.assertIsNone(L.refusal(r.fold(), "answer"))   # a verdict or a text: no question to check

    def test_a_closed_card_takes_no_answer_and_an_unknown_one_neither(self):
        self.assertEqual(L.refusal(Lines().armed().frame("q1").answer(verdict="close").fold(), "answer", question="q1"), "carte fermée")
        self.assertEqual(L.refusal(Lines().fold(), "answer"), "carte inconnue")
        self.assertIn("pas d'orchestrateur", L.refusal(Lines().armed("classic").fold(), "answer"))


class SupervisorNote(unittest.TestCase):
    """A `note` from `taskmaster`: advice from a supervisor, never a state change of the card."""

    def note(self, r, **f):
        return r.add("note", "taskmaster", **({"text": "le run tourne en rond", "topic": "flag", "by": "tm-self-1"} | f))

    def test_a_well_formed_note_has_no_faults(self):
        self.assertEqual(L.entry_faults(self.note(Lines()).rows[0]), [])
        self.assertEqual(L.entry_faults(self.note(Lines(), topic="act", episode="e-3").rows[0]), [])
        for topic in ("flag", "diagnosis", "act", "escalated"):
            self.assertEqual(L.entry_faults(self.note(Lines(), topic=topic).rows[0]), [], topic)

    def test_a_malformed_note_is_refused_field_by_field(self):
        row = self.note(Lines()).rows[0]
        self.assertEqual(L.entry_faults(row | {"text": ""}), ["text: empty"])
        self.assertEqual(L.entry_faults(row | {"text": "t" * 601}), ["text: 601 > 600"])
        self.assertEqual(L.entry_faults(row | {"topic": "chat"}), ["topic: one of flag|diagnosis|act|escalated"])
        self.assertEqual(L.entry_faults({k: v for k, v in row.items() if k != "topic"}), ["topic: one of flag|diagnosis|act|escalated"])
        self.assertEqual(L.entry_faults(row | {"by": ""}), ["by: empty"])
        self.assertEqual(L.entry_faults({k: v for k, v in row.items() if k != "by"}), ["by: not text"])
        self.assertEqual(L.entry_faults(row | {"episode": 3}), ["episode: not text"])
        self.assertEqual(L.entry_faults(row | {"from": "bot"}), ["from: one of orchestrator|director|engine|taskmaster"])

    def test_a_note_changes_nothing_of_the_journal_last_at_included(self):
        for r in (Lines().armed(), Lines().armed().frame("q1"), Lines().armed().frame().go().ask("q2"),
                  Lines().armed().frame().go().build().add("ready"), Lines().armed().frame().go().proof().ask("v", validate=True),
                  Lines().armed().frame().go().build().add("blocked", why="coincée")):
            before = r.fold()
            self.assertEqual(self.note(r).fold(), before, r.rows[-2]["kind"])

    def test_a_note_is_allowed_on_any_open_orchestrated_card(self):
        for r in (Lines().armed(), Lines().armed().frame("q1"), Lines().armed().frame().go().build().add("ready")):
            self.assertIsNone(L.refusal(r.fold(), "note"))
        self.assertEqual(L.refusal(Lines().armed().frame().answer(verdict="close").fold(), "note"), "carte fermée")
        self.assertIn("pas d'orchestrateur", L.refusal(Lines().armed("classic").fold(), "note"))
        self.assertEqual(L.refusal(L.Journal(), "note"), "carte inconnue")


class QuestionId(unittest.TestCase):
    def test_free_id_never_reused(self):
        self.assertEqual(L.question_id([]), "q1")
        r = Lines().armed().frame("q1", "q2").ask("q3")
        self.assertEqual(L.question_id(r.rows), "q4")
        self.assertTrue(ITEM_ID.fullmatch(L.question_id(r.rows)))
        self.assertEqual(L.question_id(Lines().ask("q2").rows), "q1")


class TimingKinds(unittest.TestCase):
    """`run`, `agent` and `check`: the lines that time the card (the engine's runs, the sub-agents, the checks); the fold ignores them."""
    def test_the_closed_lists(self):
        self.assertEqual(L.PHASES, ("cadrage", "conception", "plan", "implémentation", "revue", "preuves", "validation", "atterrissage"))
        self.assertEqual(L.RUN_EVENTS, ("start", "resume", "held", "told", "delivered"))
        self.assertEqual(L.AGENT_ROLES, ("po", "architect", "planner", "implementer", "reviewer", "prover", "designer", "other"))
        self.assertEqual((L.AGENT_STATES, L.CHECKS), (("start", "end"), ("tests", "review")))
        self.assertTrue({"run", "agent", "check"} <= set(L.KINDS))

    def test_valid_lines(self):
        r = Lines().armed().add("run", "engine", event="start").add("run", "engine", event="held", why="pool plein", run="r1").add(
            "agent", role="implementer", state="start").add("agent", role="other", state="end", cost_usd=0.42, note="slice 1").add(
            "agent", role="po", state="end", cost_usd=0).add("check", what="tests", ok=True, text="12 passed").add(
            "check", what="review", ok=False, text="deux remarques")
        for row in r.rows:
            self.assertEqual(L.entry_faults(row), [], row)

    def test_run_faults(self):
        base = Lines().add("run", "engine", event="resume").rows[0]
        self.assertEqual(L.entry_faults(base | {"event": "nope"}), [f"event: one of {'|'.join(L.RUN_EVENTS)}"])
        self.assertEqual(L.entry_faults({k: v for k, v in base.items() if k != "event"}), [f"event: one of {'|'.join(L.RUN_EVENTS)}"])
        self.assertEqual(L.entry_faults(base | {"run": ""}), ["run: empty"])
        self.assertEqual(L.entry_faults(base | {"run": 3}), ["run: not text"])
        self.assertEqual(L.entry_faults(base | {"why": ""}), ["why: empty"])
        self.assertEqual(L.entry_faults(base | {"why": "w" * 301}), ["why: 301 > 300"])
        self.assertEqual(L.entry_faults(base | {"from": "bot"}), [f"from: one of {'|'.join(L.SENDERS)}"])

    def test_agent_faults(self):
        base = Lines().add("agent", role="reviewer", state="end", cost_usd=1.5).rows[0]
        self.assertEqual(L.entry_faults(base | {"role": "boss"}), [f"role: one of {'|'.join(L.AGENT_ROLES)}"])
        self.assertEqual(L.entry_faults({k: v for k, v in base.items() if k != "role"}), [f"role: one of {'|'.join(L.AGENT_ROLES)}"])
        self.assertEqual(L.entry_faults(base | {"state": "mid"}), [f"state: one of {'|'.join(L.AGENT_STATES)}"])
        for bad in ("1", True, -0.1, None):
            self.assertEqual(L.entry_faults(base | {"cost_usd": bad}), ["cost_usd: not a number >= 0"], bad)
        self.assertEqual(L.entry_faults(base | {"note": "n" * 301}), ["note: 301 > 300"])
        self.assertEqual(L.entry_faults(base | {"note": " "}), ["note: empty"])

    def test_check_faults(self):
        base = Lines().add("check", what="tests", ok=True, text="ok").rows[0]
        self.assertEqual(L.entry_faults(base | {"what": "lint"}), [f"what: one of {'|'.join(L.CHECKS)}"])
        self.assertEqual(L.entry_faults(base | {"ok": "yes"}), ["ok: not a boolean"])
        self.assertEqual(L.entry_faults({k: v for k, v in base.items() if k != "ok"}), ["ok: not a boolean"])
        self.assertEqual(L.entry_faults(base | {"text": ""}), ["text: empty"])
        self.assertEqual(L.entry_faults(base | {"text": "t" * 301}), ["text: 301 > 300"])

    def test_an_old_free_label_phase_still_folds(self):
        self.assertEqual(L.entry_faults(Lines().add("phase", label="truc").rows[0]), [])   # the closed list is checked when writing, not here
        self.assertEqual(Lines().armed().add("phase", label="truc").fold().phase, "truc")

    def test_the_fold_is_the_same_with_them_in_the_journal(self):
        def journey(timing):
            r = Lines().armed().frame("q1")
            if timing:
                r.add("run", "engine", event="start")
            r.ask("q2").answer(question="q1", option="a")
            if timing:
                r.add("run", "engine", event="told").add("agent", role="planner", state="start")
            r.answer(verdict="go").add("phase", label="implémentation").build()
            if timing:
                r.add("agent", role="implementer", state="end", cost_usd=2).add("check", what="tests", ok=True, text="vert")
            r.proof().add("ask", id="q9", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                          recommendation={"option": "a", "why": "w"}, validate=True)
            r.answer(verdict="validate").add("ready")
            if timing:
                r.add("run", "engine", event="delivered")
            return r.fold()

        with_, without = journey(True), journey(False)
        for f in ("mode", "awaiting", "validating", "validated", "ready", "proofs", "blocked", "phase", "open_questions", "reframing",
                  "verdict"):
            self.assertEqual(getattr(with_, f), getattr(without, f), f)
        self.assertEqual((with_.phase, with_.awaiting, with_.validated, with_.open_questions), ("implémentation", "director", True, ("q2",)))
        self.assertGreater(with_.last_at, without.last_at)   # a timing line is a line: it moves last_at only


class BoardMode(unittest.TestCase):
    def test_board_mode_is_orchestrated_unless_classic_or_the_prompt_is_missing(self):
        self.assertEqual(L.ORCHESTRATOR, "operating/prompts/orchestrator.md")
        for raw, installed, want in [
            (None, True, "orchestrated"), ("", True, "orchestrated"), ("orchestrated", True, "orchestrated"),
            ("fancy", True, "orchestrated"), ("classic", True, "classic"),
            (None, False, "classic"), ("", False, "classic"), ("orchestrated", False, "classic"),
            ("fancy", False, "classic"), ("classic", False, "classic"),
        ]:
            with self.subTest(raw=raw, installed=installed):
                self.assertEqual(L.board_mode(raw, installed), want)


class Source(unittest.TestCase):
    """SUP-13: an armed line may say who proposed the card (`source`, one of SOURCES: the Board Master); fold keeps it."""

    def test_a_known_source_is_well_formed_an_unknown_one_is_a_fault(self):
        row = Lines().armed().rows[0]
        self.assertEqual(L.entry_faults(row | {"source": "boardmaster"}), [])
        self.assertEqual(L.entry_faults(row | {"source": "retro"}), [f"source: one of {'|'.join(L.SOURCES)}"])

    def test_fold_keeps_the_source_of_the_last_armed_line(self):
        lines = Lines().armed()
        lines.rows[0]["source"] = "boardmaster"
        self.assertEqual(lines.go().fold().source, "boardmaster")
        self.assertEqual(Lines().armed().fold().source, "")
        self.assertEqual(lines.armed().fold().source, "")


class Split(unittest.TestCase):
    """A too-large card is split into child cards: `child {id}` lines (engine) make the mother a "méta" card; `parent` on a child's armed line."""

    def mother(self, *kids):
        r = Lines().armed().frame()
        for k in kids:
            r.add("child", "engine", id=k)
        return r

    def test_armed_takes_an_optional_valid_parent_and_the_fold_keeps_it(self):
        row = Lines().armed().rows[0]
        self.assertEqual(L.entry_faults(row | {"parent": "2026-11-06-d5"}), [])
        for bad in ("", "a b", 3, "x" * 41, "-x"):
            self.assertTrue(any(f.startswith("parent") for f in L.entry_faults(row | {"parent": bad})), bad)
        r = Lines()
        r.rows.append(row | {"parent": "2026-11-06-d5"})
        self.assertEqual(r.fold().parent, "2026-11-06-d5")
        self.assertEqual(Lines().armed().fold().parent, "")

    def test_a_child_line_needs_a_valid_id_and_is_the_engines(self):
        self.assertIn("child", L.KINDS)
        row = Lines().add("child", "engine", id="2026-11-06-d6").rows[0]
        self.assertEqual(L.entry_faults(row), [])
        for bad in (None, "", "a b", 3):
            self.assertTrue(any(f.startswith("id") for f in L.entry_faults(row | {"id": bad})), bad)
        self.assertTrue(any(f.startswith("id") for f in L.entry_faults({k: v for k, v in row.items() if k != "id"})))

    def test_children_fold_in_order_invalid_lines_ignored(self):
        r = self.mother("c1", "c2")
        r.rows.append({"at": "2026-11-04T10:30:00+01:00", "from": "engine", "kind": "child", "id": "no good"})
        self.assertEqual(r.fold().children, ("c1", "c2"))
        self.assertEqual(Lines().armed().fold().children, ())

    def test_a_child_line_clears_the_framing_state_and_validation(self):
        r = Lines().armed().frame("q1").answer(verdict="reframe").add("child", "engine", id="c1")
        j = r.fold()
        self.assertEqual((j.awaiting, j.open_questions, j.reframing, j.reframing_at, j.children), ("", (), "", None, ("c1",)))
        v = Lines().armed().frame().go().proof().ask("v", validate=True).add("child", "engine", id="c1").fold()
        self.assertEqual((v.validating, v.validated, v.awaiting), (False, False, ""))
        w = Lines().armed().frame().go().proof().ask("v", validate=True).answer(verdict="validate").add("child", "engine", id="c1").fold()
        self.assertFalse(w.validated)

    def test_split_is_free_on_a_fresh_framed_card_up_to_five_children(self):
        self.assertIsNone(L.refusal(Lines().armed().fold(), "split"))
        self.assertIsNone(L.refusal(Lines().armed().frame("q1").fold(), "split"))
        self.assertIsNone(L.refusal(self.mother("a", "b", "c", "d").fold(), "split"))
        self.assertIn("5", L.refusal(self.mother("a", "b", "c", "d", "e").fold(), "split"))

    def test_split_is_refused_after_a_go_on_a_child_on_a_closed_card_and_an_unknown_one(self):
        self.assertIn("Go", L.refusal(Lines().armed().frame().go().fold(), "split"))
        child = Lines()
        child.rows.append(Lines().armed().rows[0] | {"parent": "mother-1"})
        self.assertIn("fille", L.refusal(child.fold(), "split"))
        self.assertEqual(L.refusal(Lines().armed().frame().answer(verdict="close").fold(), "split"), "carte fermée")
        self.assertEqual(L.refusal(L.Journal(), "split"), "carte inconnue")
        self.assertIn("pas d'orchestrateur", L.refusal(Lines().armed("classic").fold(), "split"))

    def test_a_mother_takes_no_frame_build_ready_nor_proof(self):
        j = self.mother("a").fold()
        for v in ("frame", "build", "ready", "proof"):
            self.assertIn("carte méta", L.refusal(j, v), v)
        for v in ("say", "phase", "blocked", "thread", "note", "ask"):
            self.assertIsNone(L.refusal(j, v), v)

    def test_a_mother_is_validated_once_no_child_is_open_even_with_no_go_nor_proof(self):
        j = self.mother("a", "b").fold()
        self.assertIn("2", L.refusal(j, "validate", open_children=2))
        self.assertIn("1", L.refusal(j, "validate", open_children=1))
        self.assertIsNone(L.refusal(j, "validate", open_children=0))
        # a card with no children keeps its rules, whatever the kwarg
        self.assertEqual(L.refusal(Lines().armed().frame().fold(), "validate"), "pas de Go dans le journal")
        self.assertEqual(L.refusal(Lines().armed().frame().go().fold(), "validate", open_children=0), "pas de preuve déposée depuis le Go")

    def test_delivered_is_children_and_validated(self):
        r = self.mother("a")
        self.assertFalse(r.fold().delivered)
        r.ask("v1", validate=True)
        self.assertFalse(r.fold().delivered)
        r.answer(verdict="validate")
        self.assertTrue(r.fold().delivered)
        self.assertFalse(Lines().armed().frame().go().proof().ask("v", validate=True).answer(verdict="validate").fold().delivered)
        self.assertFalse(L.Journal().delivered)

    def test_open_children_are_those_neither_closed_nor_landed_a_child_with_no_journal_is_ignored(self):
        mother = self.mother("a", "b", "c", "d").fold()
        journals = {
            "a": Lines().armed().frame().fold(),                       # open
            "b": Lines().armed().frame().answer(verdict="close").fold(),   # closed
            "c": Lines().armed().frame().go().fold(),                  # went, not landed: open
            # "d": no journal
        }
        self.assertEqual(L.open_children(mother, journals, set()), ("a", "c"))
        self.assertEqual(L.open_children(mother, journals, {"c"}), ("a",))
        self.assertEqual(L.open_children(mother, journals, {"a", "c", "d"}), ())
        self.assertEqual(L.open_children(Lines().armed().fold(), journals, set()), ())


if __name__ == "__main__":
    unittest.main()
