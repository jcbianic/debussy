"""Step 3'' cards: the orchestrated cards' session started in the home, the Director's journal answers delivered to it by
tell with a cursor, a lost run resumed twice at most, blocked and budget said once. The Beat fixture of test_heartbeat
(FakeAgent, a throwaway home); the journals are written by hand."""
import difflib
import json
import subprocess
import re
import shlex
import sys
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service._tick_cards import _relay  # noqa: E402
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.service._tick_pass import Pass  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.custody import Custody  # noqa: E402
from guildery.service.supervise_verbs import Call, SupervisorVerbs  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from guildery.service.sessions import SessionError  # noqa: E402
from tests.guildery import test_heartbeat as hb  # noqa: E402
from tests.guildery.test_sessions import NOW  # noqa: E402

PROMPT = "You run card {{CARD_ID}}.\nUse {{GUILDERY_HOME}}/bin/guildery card {{CARD_ID}} thread.\n"


class Cards(hb.Beat):
    def setUp(self):
        super().setUp()
        self.put("core/prompts/orchestrator.md", PROMPT)
        self.n = 0

    def beat(self, **kw):
        h = super().beat(**kw)
        h._ports.cards = CardJournal(self.home, self.store, self.svc._settings, self.git_, clock=lambda: self.now)
        return h

    def line(self, cid, kind, sender="orchestrator", **f):
        self.n += 1
        at = (self.now + timedelta(seconds=self.n)).isoformat(timespec="seconds")
        p = self.home / f"memory/log/cards/{cid}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"at": at, "from": sender, "kind": kind, **f}) + "\n")

    def armed(self, cid="d1", mode="orchestrated", idea="Make the thing\nbetter", context=""):
        self.line(cid, "armed", "engine", mode=mode, idea=idea, context=context)

    def answer(self, cid="d1", **f):
        self.line(cid, "answer", "director", **({"verdict": "go"} | f))

    def put_run(self, cid="d1", id="r1", status="done", age=600, **kw):
        self.session(id, f"card-{cid}", "", self.now - timedelta(seconds=age), status=status, **kw)

    def step(self, **kw):
        h = self.beat(**kw)
        h.step("cards")
        return h

    def state(self, cid="d1"):
        return json.loads((self.home / f"runtime/cards/{cid}.engine.json").read_text())

    def opens(self):
        return [(l, r) for l, r in self.agent.launches]

    def tells(self, key="r1"):
        return sorted((self.home / "runtime/tell" / key).glob("*.md"))

    def cards_log(self):
        return [l for l in self.log() if l.startswith("cards:")]

    def runs_said(self, cid="d1"):
        """The `run` lines of the card's journal (what the engine wrote), oldest first."""
        return [e for e in self.beat()._ports.cards.thread(cid) if e["kind"] == "run"]

    def hold(self, h, code=3, reason="pool plein"):
        h._ports.sessions.open = lambda *a, **k: (_ for _ in ()).throw(SessionError(reason, code, "POOL"))


class Spawn(Cards):
    def test_an_armed_orchestrated_card_without_a_run_starts_card_id_in_the_home(self):
        self.armed()
        self.step()
        [(launch, resumes)] = self.opens()
        self.assertIsNone(resumes)
        rec = self.record(launch.id)
        self.assertEqual((rec["role"], rec["scope"], rec["cwd"], launch.budget_usd), ("card-d1", {"items": ["proposal-d1"]}, str(self.home), 20))
        prompt = launch.prompt_file.read_text()
        self.assertNotIn("{{", prompt)
        self.assertTrue(prompt.startswith("card-d1 · orchestrateur de la carte d1 : Make the thing\n"))
        self.assertIn(f"{self.home}/bin/guildery card d1 thread", prompt)

    def test_answers_older_than_the_session_are_in_the_thread_not_told_again(self):
        self.armed()
        self.answer()
        self.step()
        self.assertEqual(self.state()["told"], 1)
        self.step()
        self.assertEqual(len(self.opens()), 1)

    def test_a_classic_or_closed_card_starts_nothing(self):
        self.armed("c1", mode="classic")
        self.armed("c2")
        self.answer("c2", verdict="close")
        self.step()
        self.assertEqual(self.opens(), [])

    def test_no_improve_starts_nothing_of_the_guildery_and_says_so(self):
        self.armed()
        self.put("operating/NO_IMPROVE", "pause\n")
        with mock.patch.object(Pass, "step") as said:
            self.step()
        self.assertEqual(self.opens(), [])
        said.assert_called_with("3'' cards: skipped (operating/NO_IMPROVE)")
        h = self.beat(dry=True)
        h.step("cards")
        self.assertEqual(self.opens(), [])

    def test_a_pause_is_a_held_not_a_try_and_the_next_pass_starts_it(self):
        self.armed()
        h = self.beat()
        h._ports.sessions.open = lambda *a, **k: (_ for _ in ()).throw(SessionError("refusing to spawn: PAUSE", 3, "PAUSE"))
        h.step("cards")
        self.assertEqual(self.opens(), [])
        self.assertTrue(any("held" in l for l in self.cards_log()))
        self.assertFalse((self.home / "runtime/cards/d1.engine.json").exists() and self.state()["respawns"])
        self.step()
        self.assertEqual(len(self.opens()), 1)

    def test_a_missing_orchestrator_prompt_is_one_step_line_and_launches_nothing(self):
        self.armed()
        (self.home / "core/prompts/orchestrator.md").unlink()
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertEqual([l for l in self.log() if "orchestrator.md missing" in l], ["cards: orchestrator.md missing"])

    def test_dry_run_and_followup_write_nothing(self):
        self.armed()
        h = self.beat(dry=True)
        h.step("cards")
        self.assertEqual(self.dry_lines(), ["3'' cards: orchestrated cards' sessions started, resumed and told (not run under --dry-run)"])
        self.assertEqual(self.opens(), [])
        h = self.beat(followup=True)
        h.step("cards")
        self.assertEqual(self.opens(), [])
        self.assertFalse((self.home / "runtime/cards/d1.engine.json").exists())

    def test_ports_without_a_journal_do_not_raise(self):
        h = self.beat()
        h._ports.cards = None
        h.step("cards")


class Wired(Cards):
    def beat(self, conf="", **kw):   # main's gate: INKLYNE_DIR a folder (the context wired by its file)
        (self.home / "inklyne").mkdir(exist_ok=True)
        return super().beat(conf=f'INKLYNE_DIR="{self.home / "inklyne"}"\n{conf}', **kw)


class ContextPrompt(Wired):
    """The prompt of a card of a production context: Self's, byte for byte, without a context; with one, Self's sections
    overlaid by the sibling core/prompts/orchestrator-context.md and the context's own file; unusable, nothing starts."""
    BASE = "intro\n\n## 1. One\nshared one\n\n## 2. Two\nself two\n\n## 3. Three\nshared three\n"
    SIBLING = "tempo intro\n\n## 2. Two\ntempo two\n\n"
    TEMPO = {"id": "tempo", "label": "Tempo", "status": "wired", "test": ["uv", "run", "pytest"],
             "branches": {"from": "staging", "pr_target": "staging"}}

    def context(self, doc=None, sibling=SIBLING, base=BASE):
        self.put("core/prompts/orchestrator.md", base)
        if sibling is not None:
            self.put("core/prompts/orchestrator-context.md", sibling)
        if doc is not None:
            self.put("contexts/tempo.json", doc)
        self.armed(context="tempo")

    def assert_not_started(self, why):
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertEqual(len(self.cards_log()), 1, self.cards_log())
        self.assertRegex(self.cards_log()[0], rf"^cards: d1 (context tempo not usable \(.*{why}.*\)|not started: .*{why}.*)$")
        self.assertFalse((self.home / "runtime/cards/d1.engine.json").exists() and self.state()["respawns"])

    def test_without_a_context_the_prompt_is_the_real_orchestrator_prompt_with_the_two_tokens_replaced(self):
        real = (ROOT / "core/prompts/orchestrator.md").read_text()
        self.put("core/prompts/orchestrator.md", real)
        self.armed()
        self.step()
        [(launch, _)] = self.opens()
        header = "card-d1 · orchestrateur de la carte d1 : Make the thing\n\n"
        self.assertEqual(launch.prompt_file.read_text(), header + real.replace("{{GUILDERY_HOME}}", str(self.home)).replace("{{CARD_ID}}", "d1"))

    def test_a_context_overlays_the_sibling_preamble_and_sections_on_the_shared_ones(self):
        self.context(self.TEMPO)
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(launch.prompt_file.read_text(), "card-d1 · orchestrateur de la carte d1 : Make the thing\n\n"
                         "tempo intro\n\n## 1. One\nshared one\n\n## 2. Two\ntempo two\n\n## 3. Three\nshared three\n")

    def test_the_context_file_is_read_under_the_instance_dir(self):
        self.context()
        inst = self.home / "elsewhere"
        (inst / "contexts").mkdir(parents=True)
        (inst / "contexts/tempo.json").write_text(json.dumps(self.TEMPO))
        h = self.beat(conf=f"\nINSTANCE_DIR={inst}\n")
        h.step("cards")
        self.assertEqual(len(self.opens()), 1)

    def test_an_unknown_context_starts_nothing_and_says_why_once(self):
        self.context()
        self.assert_not_started("tempo")

    def test_a_missing_sibling_file_starts_nothing(self):
        self.context(self.TEMPO, sibling=None)
        self.assert_not_started("orchestrator-context.md")

    def test_a_sibling_section_the_base_does_not_have_starts_nothing(self):
        self.context(self.TEMPO, sibling="tempo intro\n\n## 7. Seven\nnew\n")
        self.assert_not_started("section")

    def test_a_test_that_is_not_a_non_empty_list_of_strings_starts_nothing(self):
        for bad in (None, "pytest", [], ["uv", 3], [""]):
            with self.subTest(test=bad):
                self.setUp()
                self.context(self.TEMPO | {"test": bad})
                self.assert_not_started("test")

    def test_a_base_branch_that_is_not_a_non_empty_string_starts_nothing(self):
        for bad in (None, "", 3, ["staging"], {}):
            with self.subTest(base=bad):
                self.setUp()
                self.context(self.TEMPO | {"branches": {"from": bad, "pr_target": "staging"}})
                self.assert_not_started("branches.from")
        self.setUp()
        self.context({k: v for k, v in self.TEMPO.items() if k != "branches"})
        self.assert_not_started("branches.(from|pr_target)")

    def test_a_context_file_that_is_not_json_starts_nothing(self):
        self.context()
        (self.home / "contexts").mkdir(exist_ok=True)
        (self.home / "contexts/tempo.json").write_text("{nope")
        self.assert_not_started("tempo")


class TempoPrompt(Wired):
    """The prompt of a Tempo card, rendered from the REAL orchestrator.md and the REAL sibling with a fixture contexts/tempo.json
    (the shape of the Mauricio instance's): no Self instruction left, the product's own in place, the end at `ready`."""
    TEMPO = {
        "id": "tempo", "label": "Tempo", "status": "wired", "repo": {"github": "libon/Libon-Tempo", "clone": "a dedicated clone, never edited"},
        "branches": {"from": "staging", "pr_target": "staging", "production": "main", "pr_style": "rebase the branch onto staging, squash-merge"},
        "prepare": ["bash", "-c", "(cd backend && uv sync) && (cd frontend && npm ci)"],
        "test": ["bash", "-c", "set -e; (cd backend && uv run ruff check && uv run pytest); (cd frontend && npm run lint && npm test)"],
        "never": ["git push", "gh pr merge", "gh pr merge --admin", "render", "gcloud", "bq"],
        "protected_paths": [".github/", "render.yaml", "backend/alembic/", "payment (Stripe)", "authentication and admin accounts"],
    }
    REAL = (ROOT / "core/prompts/orchestrator.md").read_text()

    def render(self, doc=None):
        self.put("core/prompts/orchestrator.md", self.REAL)
        self.put("core/prompts/orchestrator-context.md", (ROOT / "core/prompts/orchestrator-context.md").read_text())
        self.put("contexts/tempo.json", self.TEMPO if doc is None else doc)
        self.armed(context="tempo")
        self.step()
        [(launch, _)] = self.opens()
        return launch.prompt_file.read_text()

    def test_no_self_instruction_is_left(self):
        prompt = self.render()
        for needle in ("bin/land", "AGENTS.md", ".worktrees/improve-", "improve-d", "bin/test", "tests-guildery", "la lande",
                       "Auto-amélioration", "docs/operating/architecture.md", "docs/GLOSSARY.md", "capture-console", "§ 9", "{{"):
            with self.subTest(absent=needle):
                self.assertNotIn(needle, prompt)

    def test_the_landing_section_says_the_director_merges_and_the_run_ends(self):
        prompt = self.render()
        for needle in ("not delivered by its agent", "squash-merge", "say update", "never run any landing, merge or push"):
            with self.subTest(present=needle):
                self.assertIn(needle, prompt)
        self.assertNotIn("No engine lands", prompt)

    def test_the_product_instructions_are_in(self):
        prompt = self.render()
        for needle in ("uv sync", "npm ci", "uv run pytest", "npm test", ".github/", "backend/alembic/", "render.yaml", "gh pr merge",
                       "gcloud", "origin/staging", "for: inklyne", "tests-verts", "CLAUDE.md", "card d1 ready", "Tempo"):
            with self.subTest(present=needle):
                self.assertIn(needle, prompt)

    def test_the_card_ends_at_ready_squash_merged_into_the_pr_target_by_the_director_alone(self):
        prompt = self.render()
        self.assertIn("squash-merged into staging by the Director alone on GitHub", prompt)
        self.assertIn("never by you or the engine", prompt)

    def test_gh_pr_merge_only_shows_in_the_never_list(self):
        lines = [l for l in self.render().splitlines() if "gh pr merge" in l]
        self.assertEqual(lines, ["- gh pr merge", "- gh pr merge --admin"])

    def test_every_section_heading_of_the_self_prompt_is_in_the_tempo_prompt(self):
        prompt = self.render()
        for heading in re.findall(r"(?m)^## \d+\..*$", self.REAL):
            with self.subTest(heading=heading):
                self.assertIn(heading + "\n", prompt)

    def test_the_duel_worktree_comes_from_the_base_in_the_worktree_that_build_prints(self):
        prompt = self.render()
        self.assertIn("git -C <worktree> worktree add -b d1-min <worktree>-min origin/staging", prompt)
        self.assertIn("git -C <worktree> branch -D d1-min", prompt)

    def test_every_card_command_is_the_absolute_home_and_the_card_id(self):
        prompt = self.render()
        found = re.findall(r"(\S*)bin/guildery card (\S+)", prompt)
        self.assertTrue(found)
        for before, cid in found:
            self.assertEqual((before.endswith(f"{self.home}/"), cid), (True, "d1"), (before, cid))

    def test_the_context_commands_and_lists_are_rendered_as_shell_lines_and_bullets(self):
        prompt = self.render()
        self.assertIn(shlex.join(self.TEMPO["prepare"]), prompt)
        self.assertIn(shlex.join(self.TEMPO["test"]), prompt)
        for item in self.TEMPO["never"] + self.TEMPO["protected_paths"]:
            self.assertIn(f"\n- {item}\n", prompt)

    def test_a_clone_that_is_not_an_absolute_path_reads_clone_non_configure(self):
        self.assertIn("clone non configuré", self.render())
        self.setUp()
        prompt = self.render(self.TEMPO | {"repo": {"github": "libon/Libon-Tempo", "clone": "/srv/clones/tempo"}})
        self.assertIn("/srv/clones/tempo", prompt)
        self.assertNotIn("clone non configuré", prompt)

    def test_section_3_differs_from_the_self_one_on_the_relay_sentence_only(self):
        section = lambda text: re.search(r"(?ms)^## 3\..*?(?=^## 4\.)", text).group(0).splitlines()
        self_3 = section(self.REAL.replace("{{GUILDERY_HOME}}", str(self.home)).replace("{{CARD_ID}}", "d1"))
        changed = [d for d in difflib.ndiff(self_3, section(self.render())) if d[0] in "+-"]
        self.assertEqual(len(changed), 2, changed)
        self.assertTrue(all("Engine relay" in d for d in changed), changed)
        self.assertIn("Ta carte est prête", changed[0])
        self.assertNotIn("Ta carte est prête", changed[1])


class RunLines(Cards):
    """The engine says what it does to the card in the card's journal (`run` lines, from engine), and a failed write stops nothing."""

    def test_a_start_writes_one_run_start_line_with_the_session_id(self):
        self.armed()
        self.step()
        [(launch, _)] = self.opens()
        [e] = self.runs_said()
        self.assertEqual((e["from"], e["event"], e["run"]), ("engine", "start", launch.id))

    def test_a_held_start_writes_one_held_line_over_two_passes_and_the_start_clears_it(self):
        self.armed()
        for _ in range(2):
            h = self.beat()
            self.hold(h)
            h.step("cards")
        [e] = self.runs_said()
        self.assertEqual((e["event"], e["why"], e["from"]), ("held", "pool plein", "engine"))
        self.assertTrue(self.state()["held_said"])
        self.step()
        self.assertEqual([e["event"] for e in self.runs_said()], ["held", "start"])
        self.assertFalse(self.state()["held_said"])
        self.assertEqual(len(self.opens()), 1)

    def test_a_held_card_that_starts_then_is_held_again_says_it_again(self):
        self.armed()
        h = self.beat()
        self.hold(h)
        h.step("cards")
        self.step()
        [(started, _)] = self.opens()
        self.put(f"runtime/sessions/{started.id}.json", {**self.record(started.id), "status": "lost"})
        h = self.beat()
        self.hold(h)
        h.step("cards")
        self.assertEqual([e["event"] for e in self.runs_said()], ["held", "start", "held"])

    def test_a_resume_writes_a_resume_line_with_the_try_and_the_run(self):
        self.armed()
        self.put_run(status="lost")
        self.step()
        [(launch, _)] = self.opens()
        [e] = self.runs_said()
        self.assertEqual((e["event"], e["run"], e["why"]), ("resume", launch.id, "reprise 1/2"))

    def test_a_held_resume_writes_held_once_and_the_later_resume_clears_it(self):
        self.armed()
        self.put_run(status="lost")
        for _ in range(2):
            h = self.beat()
            self.hold(h)
            h.step("cards")
        self.assertEqual([e["event"] for e in self.runs_said()], ["held"])
        self.assertEqual(self.state()["respawns"], 0)
        self.step()
        self.assertEqual([e["event"] for e in self.runs_said()], ["held", "resume"])
        self.assertFalse(self.state()["held_said"])

    def test_a_relay_writes_a_told_line_with_what_was_relayed(self):
        self.armed()
        self.put_run(status="running")
        self.answer(verdict="go", text="vas-y")
        self.step()
        [e] = self.runs_said()
        self.assertEqual((e["event"], e["from"], e["run"]), ("told", "engine", "r1"))
        self.assertIn("go", e["why"])
        self.step()
        self.assertEqual(len(self.runs_said()), 1)

    def test_a_relay_that_resumes_the_run_writes_told_and_the_resume(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.answer()
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual([(e["event"], e.get("run")) for e in self.runs_said()], [("told", "r1"), ("resume", launch.id)])

    def test_a_classic_card_journal_is_never_written(self):
        self.armed("c1", mode="classic")
        self.put_run("c1", status="lost")
        before = (self.home / "memory/log/cards/c1.jsonl").read_text()
        self.step()
        self.assertEqual((self.home / "memory/log/cards/c1.jsonl").read_text(), before)

    def test_a_refused_write_is_logged_and_neither_the_drive_nor_the_other_cards_stop(self):
        from guildery.service.card_journal import CardRefused
        self.armed("d1")
        self.armed("d2")
        h = self.beat()
        real = h._ports.cards.record

        def record(cid, *a, **k):
            if cid == "d1":
                raise CardRefused(4, "unavailable: disk")
            return real(cid, *a, **k)
        h._ports.cards.record = record
        h.step("cards")
        self.assertEqual(sorted(self.record(l.id)["role"] for l, _ in self.opens()), ["card-d1", "card-d2"])
        self.assertEqual([e["event"] for e in self.runs_said("d2")], ["start"])
        self.assertTrue(any("d1" in l and "unavailable: disk" in l for l in self.cards_log()))


class Told(Cards):
    def test_an_answer_goes_to_the_running_session_once(self):
        self.armed()
        self.put_run(status="running")
        self.answer(verdict="go", text="vas-y")
        self.step()
        [m] = self.tells()
        body = m.read_text()
        self.assertIn("verdict go", body)
        self.assertIn("vas-y", body)
        self.assertEqual(self.state()["told"], 1)
        self.step()
        self.assertEqual(len(self.tells()), 1)

    def test_a_relayed_answer_is_the_engines_and_a_supervisor_note_is_never_relayed(self):
        self.armed()
        self.put_run(status="running")
        self.answer(verdict="go")
        self.step()
        [m] = self.tells()
        self.assertTrue(m.read_text().startswith("---\nfrom: engine\n"), m.read_text())
        self.assertNotIn("whatever the header", m.read_text())
        self.line("d1", "note", "taskmaster", text="il tourne en rond", topic="flag", by="boardmaster")
        self.step()
        self.assertEqual((len(self.tells()), self.state()["told"]), (1, 1))

    def test_an_answer_after_a_finished_run_resumes_it(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.answer()
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["resumed_from"], "r1")
        self.assertIn("verdict go", launch.prompt_file.read_text())
        self.assertEqual(self.state()["told"], 1)

    def test_the_relay_says_it_comes_from_the_journal_and_tolerates_a_text_only_answer(self):
        out = _relay("d1", [{"at": "t1", "verdict": "later", "text": "plus tard"}, {"at": "t2", "question": "q1", "option": "b"},
                            {"at": "t3", "text": "juste un mot"}, {}], "/h")
        self.assertIn("journal of card d1", out)
        self.assertIn("verdict later · text: plus tard", out)
        self.assertIn("question q1, option b", out)
        self.assertIn("text: juste un mot", out)
        self.assertIn("/h/bin/guildery card d1 thread", out)

    def test_a_queue_stuck_with_no_run_going_is_served_by_deliver(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.answer()
        self.put("runtime/tell/r1/20261103T120000000000000.md", "---\nfrom: director\nat: 2026-11-03 12:00:00\nto: r1\n---\nstuck\n")
        self.step()   # the answer is told first (it resumes the run and takes the queue with it)
        self.assertEqual(len(self.opens()), 1)
        self.assertEqual(self.tells(), [])
        self.assertIn("stuck", self.opens()[0][0].prompt_file.read_text())

    def test_deliver_alone(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.put("runtime/tell/r1/20261103T120000000000000.md", "---\nfrom: director\nat: 2026-11-03 12:00:00\nto: r1\n---\nstuck\n")
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertEqual(self.tells(), [])
        self.assertTrue((self.home / "runtime/tell/r1/sent/20261103T120000000000000.md").exists())

    def test_a_running_rebase_session_holds_the_card(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.answer()
        self.put("runtime/tell/r1/20261103T120000000000000.md", "---\nfrom: director\nat: 2026-11-03 12:00:00\nto: r1\n---\nstuck\n")
        self.session("r2", "card-rebase-d1", "", self.now - timedelta(seconds=60), status="running")
        self.step()
        self.assertEqual((self.opens(), len(self.tells())), ([], 1))


class Focus(Cards):
    """Mode présence (operating/workers.json card_focus): a Go not yet told is held, nothing else is."""

    def focus(self, on=True):
        self.put("operating/workers.json", {"card_focus": True} if on else {"max_workers": 4})

    def told(self):
        f = self.home / "runtime/cards/d1.engine.json"
        return json.loads(f.read_text())["told"] if f.exists() else 0

    def test_a_go_is_held_and_goes_out_when_the_mode_is_off(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.answer()
        self.focus()
        with mock.patch.object(Pass, "step") as said:
            self.step()
        self.assertEqual(self.opens(), [])
        self.assertEqual(self.tells(), [])
        self.assertEqual(self.told(), 0)
        said.assert_called_with("3'' cards: 1 orchestrated card(s), 1 held")
        self.focus(False)
        self.step()
        [(launch, _)] = self.opens()
        self.assertIn("verdict go", launch.prompt_file.read_text())
        self.assertEqual(self.state()["told"], 1)

    def test_a_question_answer_is_told_and_the_go_behind_it_is_not(self):
        self.armed()
        self.put_run(status="running")
        self.answer(verdict=None, question="q1", option="a")
        self.answer()
        self.focus()
        self.step()
        [m] = self.tells()
        self.assertIn("question q1, option a", m.read_text())
        self.assertNotIn("verdict go", m.read_text())
        self.assertEqual(self.state()["told"], 1)

    def test_a_refuse_after_a_ready_is_told_and_resumes_the_run(self):
        self.armed()
        self.line("d1", "ready", branch="b", summary="s")
        self.put_run(status="done")
        self.answer(verdict="refuse", text="non, ajuste")
        self.focus()
        self.step()
        [(launch, _)] = self.opens()
        self.assertIn("verdict refuse", launch.prompt_file.read_text())
        self.assertEqual(self.state()["told"], 1)

    def test_a_pending_go_keeps_a_dead_run_unresumed(self):
        self.armed()
        self.put_run(status="lost")
        self.answer()
        self.focus()
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertEqual(self.told(), 0)

    def test_a_go_told_before_the_switch_does_not_hold_the_resume_of_a_lost_run(self):
        self.armed()
        self.put_run(status="lost")
        self.answer()
        self.put("runtime/cards/d1.engine.json", {"told": 1})
        self.focus()
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["resumed_from"], "r1")
        self.assertEqual(self.state()["respawns"], 1)

    def test_a_card_without_a_run_still_starts(self):
        self.armed()
        self.focus()
        self.step()
        self.assertEqual(len(self.opens()), 1)


class Supervise(Cards):
    def test_a_lost_run_is_resumed_with_a_nudge_twice_then_one_mail(self):
        self.armed()
        self.put_run(status="lost", lost_cause="process gone")
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["resumed_from"], "r1")
        self.assertIn("Relance du moteur", launch.prompt_file.read_text())
        self.assertIn("process gone", launch.prompt_file.read_text())
        self.assertEqual(self.state()["respawns"], 1)
        # the resume itself is lost, twice more
        self.session("r2", "card-d1", "", self.now + timedelta(seconds=5), status="lost")
        self.session("r1", "card-d1", "", self.now - timedelta(seconds=600), status="lost")
        for rid in [s.id for s in self.svc.list(settle=False) if s.status == "running"]:
            self.put(f"runtime/sessions/{rid}.json", {**self.record(rid), "status": "lost"})
        self.step()
        self.assertEqual(self.state()["respawns"], 2)
        for rid in [s.id for s in self.svc.list(settle=False) if s.status == "running"]:
            self.put(f"runtime/sessions/{rid}.json", {**self.record(rid), "status": "lost"})
        self.step()
        self.step()
        self.assertEqual(len(self.opens()), 2)
        self.assertEqual(len(self.mails()), 1)
        [(name, text)] = self.mails().items()
        self.assertIn("from: cards", text)
        self.assertIn("card-capped", self.cards_log()[-1])

    def test_a_done_run_the_journal_waits_on_is_left(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.step()
        self.assertEqual(self.opens(), [])

    def test_a_done_mother_with_children_is_left_and_a_refusal_still_reaches_it(self):
        self.armed()
        self.line("d1", "child", "engine", id="d2")
        self.put_run(status="done")
        self.step()
        self.assertEqual(self.opens(), [])
        self.answer(verdict="refuse", text="non")
        self.step()
        [(launch, _)] = self.opens()
        self.assertIn("verdict refuse", launch.prompt_file.read_text())

    def test_a_delivered_mother_is_neither_driven_nor_told_the_validation(self):
        self.armed()
        self.line("d1", "child", "engine", id="d2")
        self.put_run(status="done")
        self.answer(verdict="validate")
        self.step()
        self.assertEqual((self.opens(), self.tells()), ([], []))

    def test_a_done_run_waiting_on_nothing_is_resumed(self):
        self.armed()
        self.put_run(status="done")
        self.step()
        self.assertEqual(len(self.opens()), 1)

    def test_a_stopped_run_is_not_restarted_without_a_retry_naming_it(self):
        self.armed()
        self.put_run(status="stopped")
        self.step()
        self.put("runtime/cards/d1.retry", "2026-01-01T00:00:00+00:00\n")   # a legacy retry names no run
        self.step()
        self.assertEqual(self.opens(), [])

    def test_a_retry_naming_the_stopped_last_run_resumes_it_once(self):
        self.armed()
        self.put_run(status="stopped")
        self.put("runtime/cards/d1.retry", {"at": "2026-01-01T00:00:00+00:00", "by": "director", "run": "r1"})
        self.step()
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertTrue(any("resumed after r1 (stopped)" in l for l in self.cards_log()))
        self.assertFalse((self.home / "runtime/cards/d1.retry").exists())

    def test_a_retry_written_while_the_tick_reads_the_last_one_waits_for_the_next_pass(self):
        self.armed()
        self.put_run(status="stopped")
        retry = self.home / "runtime/cards/d1.retry"
        self.put("runtime/cards/d1.retry", {"at": "2026-01-01T00:00:00+00:00", "by": "director", "run": "r0"})
        new = {"at": "2026-01-01T00:01:00+00:00", "by": "tm-self-1", "run": "r1"}
        h = self.beat()
        store = self.pass_.store
        read = store.read

        def racing(path, *a, **kw):        # a supervisor's `retry` lands between the tick's read and its removal
            got = read(path, *a, **kw)
            if ".retry" in str(path):
                store.read = read
                store.write(retry, new)
                self.ledger(verb="retry", run="r1")    # its ok line: what backs a supervisor's retry (review 3 S1.4)
            return got
        store.read = racing
        h.step("cards")
        self.assertEqual(self.opens(), [])                                  # the director's named r0, not the last run
        self.assertEqual(json.loads(retry.read_text()), new)                # the supervisor's survives the tick's pass
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertFalse(retry.exists())

    def test_a_retry_naming_an_older_run_leaves_the_stopped_run_stopped(self):
        self.armed()
        self.put_run(id="r0", status="failed", age=900)
        self.put_run(id="r1", status="stopped", age=600)
        self.put("runtime/cards/d1.retry", {"at": "2026-01-01T00:00:00+00:00", "by": "director", "run": "r0"})
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertFalse((self.home / "runtime/cards/d1.retry").exists())

    def test_a_run_over_its_budget_is_one_mail_and_no_start(self):
        self.armed()
        self.put_run(status="failed", budget_exceeded=20.4, cost_usd=20.4)
        self.step()
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertEqual(len(self.mails()), 1)

    def test_a_cumulated_cost_over_the_card_budget_is_one_mail_and_no_start(self):
        self.armed()
        self.put_run(id="r1", status="done", cost_usd=35, age=900)
        self.put_run(id="r2", status="lost", cost_usd=26, age=600)
        self.step()
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertEqual(len(self.mails()), 1)
        self.assertIn("61.00", list(self.mails().values())[0])

    def test_blocked_is_one_mail_naming_the_run_and_a_new_blocked_is_a_new_mail(self):
        self.armed()
        self.put_run(status="running")
        self.line("d1", "blocked", why="no network")
        self.step()
        self.step()
        self.assertEqual(len(self.mails()), 1)
        self.assertIn("r1", list(self.mails().values())[0])
        self.assertIn("no network", list(self.mails().values())[0])
        self.now += timedelta(minutes=1)
        self.line("d1", "blocked", why="still no network")
        self.step()
        self.assertEqual(len(list((self.home / "runtime/mailboxes/governor").glob("*.md"))), 2)

    def test_the_retry_flag_zeroes_the_tries_and_is_removed(self):
        self.armed()
        self.put_run(status="lost")
        self.put("runtime/cards/d1.engine.json", {"told": 0, "respawns": 2, "capped_said": True})
        self.put("runtime/cards/d1.retry", "")
        self.step()
        self.assertFalse((self.home / "runtime/cards/d1.retry").exists())
        self.assertEqual(len(self.opens()), 1)
        self.assertEqual(self.state()["respawns"], 1)

    def ledger(self, by="tm-self-1", verb="stop", run="r1", result="ok", minutes=0):
        at = (self.now + timedelta(minutes=minutes)).isoformat(timespec="seconds")
        p = self.home / "runtime/supervision/actions.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"at": at, "by": by, "verb": verb, "card": "d1", "run": run, "episode": "e", "result": result}) + "\n")

    def test_a_supervisor_retry_counts_only_with_its_ok_line_in_the_ledger_once(self):
        # review 3 S1.4: a .retry written by hand with a supervisor's `by` zeroed the tries on every pass
        self.armed()
        self.put_run(status="stopped")
        retry = {"at": self.now.isoformat(timespec="seconds"), "by": "tm-self-1", "run": "r1"}
        self.put("runtime/cards/d1.retry", retry)
        self.ledger(result="refused: not in custody")
        self.ledger(by="tm-self-2")
        self.ledger(run="r0")
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertFalse((self.home / "runtime/cards/d1.retry").exists())
        self.assertTrue(any("retry by tm-self-1 ignored" in l for l in self.cards_log()), self.cards_log())
        self.ledger(minutes=1)                       # SupervisorVerbs' `stop`: Sessions.stop, the .retry, then its ok line
        self.put("runtime/cards/d1.retry", retry)
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertTrue(any("resumed after r1 (stopped)" in l for l in self.cards_log()))
        # the same ok line never backs a second retry
        self.put("runtime/cards/d1.engine.json", {**self.state(), "respawns": 2})
        self.put("runtime/cards/d1.retry", retry)
        self.step()
        self.assertEqual(self.state()["respawns"], 2)

    def test_a_supervise_retry_then_one_pass_resumes_the_card(self):
        self.armed()
        self.put_run(status="lost")
        self.put("runtime/cards/d1.engine.json", {"told": 0, "respawns": 2, "capped_said": True})
        self.put("runtime/sessions/S-tm.json", {"id": "S-tm", "role": "tm-self-1", "agent": "claude", "status": "done", "session": "S-tm",
                                                "started_at": "2026-11-03T09:00:00+01:00", "scope": {}, "cwd": "/x"})
        self.put("runtime/supervision/tm/tm-self-1.json", {"id": "tm-self-1", "board": "self", "created_at": "2026-11-01T09:00:00+01:00",
                                                           "slots": [{"card": "d1", "assigned_at": "2026-11-01T09:00:00+01:00"}], "failures": 0})
        env = {"GUILDERY_SESSION_ID": "S-tm"}
        settings = Settings.load(self.home, {}, now=NOW.timestamp())
        cards = CardJournal(self.home, self.store, settings, self.git_, clock=lambda: self.now, signer=lambda cid: None)
        sup = Supervision(self.home, self.store, settings, cards, self.svc, clock=lambda: self.now, environ=env)
        verbs = SupervisorVerbs(self.home, self.store, settings, sup, cards, self.svc, Custody(self.home, self.store),
                                clock=lambda: self.now, environ=env)
        self.assertEqual(verbs.call(Call("retry", card="d1")).code, 0)
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertEqual(self.state()["respawns"], 1)

    def test_the_director_s_retries_count_ten_a_paris_day(self):
        self.armed()
        self.put_run(id="r1", status="stopped")
        self.put("runtime/cards/d1.engine.json", {"told": 0, "respawns": 2, "capped_said": True})
        for i in range(11):
            self.put("runtime/cards/d1.engine.json", {**json.loads((self.home / "runtime/cards/d1.engine.json").read_text()), "respawns": 2})
            self.put("runtime/cards/d1.retry", {"at": "2026-01-01T00:00:00+00:00", "by": "director", "run": "r0"} if i % 2
                     else "2026-01-01T00:00:00+00:00\n")
            self.step()
            self.assertEqual(self.state()["respawns"], 0 if i < 10 else 2, i)
        self.assertFalse((self.home / "runtime/cards/d1.retry").exists())
        self.now += timedelta(days=1)
        self.put("runtime/cards/d1.retry", {"at": "2026-01-01T00:00:00+00:00", "by": "director", "run": "r0"})
        self.step()
        self.assertEqual(self.state()["respawns"], 0)

    def test_a_hand_written_retry_by_tick_counts_ten_a_paris_day_too(self):
        """Review 3 (S1.4 follow-up): `by: tick` was honoured with no limit and a supervisor can write that file by hand."""
        self.armed()
        self.put_run(id="r1", status="stopped")
        for i in range(11):
            self.put("runtime/cards/d1.engine.json", {**json.loads((self.home / "runtime/cards/d1.engine.json").read_text()), "respawns": 2}
                     if (self.home / "runtime/cards/d1.engine.json").exists() else {"told": 0, "respawns": 2, "capped_said": True})
            self.put("runtime/cards/d1.retry", {"at": "2026-01-01T00:00:00+00:00", "by": "tick", "run": "r0"})
            self.step()
            self.assertEqual(self.state()["respawns"], 0 if i < 10 else 2, i)

    def test_a_json_retry_zeroes_the_tries_like_the_legacy_one(self):
        self.armed()
        self.put_run(status="lost")
        self.put("runtime/cards/d1.engine.json", {"told": 0, "respawns": 2, "capped_said": True})
        self.put("runtime/cards/d1.retry", {"at": "2026-01-01T00:00:00+00:00", "by": "director", "run": "r1"})
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertEqual(self.state()["respawns"], 1)


class Held(Cards):
    """SUP-2: a refusal of the limits is `held_since` / `held_why` in the engine state (the supervision's `held` class), and every
    resume is a line of the action ledger (an incident's remedy)."""

    def refuse(self, h, cause="PAUSE"):
        h._ports.sessions.open = lambda *a, **k: (_ for _ in ()).throw(SessionError(f"refusing to spawn: {cause}", 3, cause))

    def test_a_refused_start_is_held_since_its_first_refusal_and_a_start_clears_it(self):
        self.armed()
        first = self.now.isoformat(timespec="seconds")
        h = self.beat()
        self.refuse(h)
        h.step("cards")
        self.assertEqual((self.state()["held_since"], self.state()["held_why"]), (first, "PAUSE"))
        self.now += timedelta(minutes=5)
        h = self.beat()
        self.refuse(h, "five-hour")
        h.step("cards")
        self.assertEqual((self.state()["held_since"], self.state()["held_why"]), (first, "PAUSE"))   # the first instant kept
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertEqual((self.state()["held_since"], self.state()["held_why"]), ("", ""))

    def test_a_resume_whose_ledger_line_fails_is_still_counted(self):
        # review 2 P6: the action ledger's append raising (a full disk) must not leave the resume uncounted
        self.armed()
        self.put_run(status="lost")
        h = self.beat()                  # it builds the store: the append is replaced after
        real = self.pass_.store.append

        def full(path, *a, **kw):
            if str(path).endswith("runtime/supervision/actions.jsonl"):
                raise OSError(28, "No space left on device")
            return real(path, *a, **kw)
        self.pass_.store.append = full
        h.step("cards")
        self.assertEqual(len(self.opens()), 1)
        f = self.home / "runtime/cards/d1.engine.json"
        self.assertEqual(json.loads(f.read_text()).get("respawns") if f.exists() else None, 1)

    def test_a_refused_resume_is_held_and_a_resume_clears_it_and_is_an_action(self):
        self.armed()
        self.put_run(status="lost")
        h = self.beat()
        self.refuse(h, "POOL")
        h.step("cards")
        self.assertEqual((self.state()["held_why"], self.state()["respawns"]), ("POOL", 0))
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.state()["held_since"], "")
        [line] = (self.home / "runtime/supervision/actions.jsonl").read_text().splitlines()
        self.assertEqual({k: v for k, v in json.loads(line).items() if k != "at"},
                         {"by": "tick", "verb": "resume", "card": "d1", "run": launch.id})


class Grants(Cards):
    """runtime/cards/<id>.grant.json {"grants": [{usd, by, at, why}]} (a bare grant object also read): the card's cap is
    CARD_BUDGET_USD plus every grant; a grant dated after the last run's start lifts that run's budget_exceeded."""

    def grant(self, usd=20, at=None, cid="d1", bare=False):
        g = {"usd": usd, "by": "tm-self-1", "at": (at or self.now).isoformat(timespec="seconds"), "why": "presque fini"}
        self.put(f"runtime/cards/{cid}.grant.json", g if bare else {"grants": [g]})

    def over_the_card(self):
        self.armed()
        self.put_run(id="r1", status="done", cost_usd=35, age=900)
        self.put_run(id="r2", status="lost", cost_usd=26, age=600)

    def test_a_grant_raises_the_card_s_cap_and_resets_budget_said(self):
        self.over_the_card()
        self.step()
        self.assertTrue(self.state()["budget_said"])
        self.assertEqual(self.opens(), [])
        self.grant(20)
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertFalse(self.state()["budget_said"])

    def test_a_bare_grant_object_counts_too(self):
        self.over_the_card()
        self.grant(20, bare=True)
        self.step()
        self.assertEqual(len(self.opens()), 1)

    def test_a_grant_after_the_run_s_start_lifts_its_budget_exceeded(self):
        self.armed()
        self.put_run(status="failed", budget_exceeded=20.4, cost_usd=20.4)
        self.grant(20)
        self.step()
        self.assertEqual(len(self.opens()), 1)

    def test_a_grant_older_than_the_run_leaves_it_over_its_budget(self):
        self.armed()
        self.put_run(status="failed", budget_exceeded=20.4, cost_usd=20.4)
        self.grant(20, at=self.now - timedelta(hours=2))
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertTrue(self.state()["budget_said"])

    def test_a_supervise_grant_then_one_pass_moves_the_card_off_class_budget(self):
        self.over_the_card()
        self.step()
        self.put("runtime/sessions/S-tm.json", {"id": "S-tm", "role": "tm-self-1", "agent": "claude", "status": "done", "session": "S-tm",
                                                "started_at": "2026-11-03T09:00:00+01:00", "scope": {}, "cwd": "/x"})
        self.put("runtime/supervision/tm/tm-self-1.json", {"id": "tm-self-1", "board": "self", "created_at": "2026-11-01T09:00:00+01:00",
                                                           "slots": [{"card": "d1", "assigned_at": "2026-11-01T09:00:00+01:00"}], "failures": 0})
        env = {"GUILDERY_SESSION_ID": "S-tm"}
        settings = Settings.load(self.home, {}, now=NOW.timestamp())
        cards = CardJournal(self.home, self.store, settings, self.git_, clock=lambda: self.now, signer=lambda cid: None)
        sup = Supervision(self.home, self.store, settings, cards, self.svc, clock=lambda: self.now, environ=env)
        verbs = SupervisorVerbs(self.home, self.store, settings, sup, cards, self.svc, Custody(self.home, self.store),
                                clock=lambda: self.now, environ=env)
        self.assertEqual([s.card_class.cls for s in sup.scan()], ["budget"])
        self.assertEqual(verbs.call(Call("grant", card="d1", text="la preuve reste à faire")).code, 0)
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertNotEqual([s.card_class.cls for s in Supervision(self.home, self.store, settings, cards, self.svc,
                                                                    clock=lambda: self.now).scan()], ["budget"])

    def test_a_grant_counts_one_run_s_budget_at_most(self):
        # review 3 S1.3: a hand-written {"usd": 1e9} lifted the cap for good; it counts CARD_RUN_BUDGET_USD (20): cap 80 < 86
        self.over_the_card()
        self.put_run(id="r0", status="done", cost_usd=25, age=1200)
        self.grant(1e9)
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertTrue(self.state()["budget_said"])
        g = {"usd": 20, "by": "tm-self-1", "at": self.now.isoformat(timespec="seconds"), "why": "x"}
        self.put("runtime/cards/d1.grant.json", {"grants": [g, g]})
        self.step()
        self.assertEqual(len(self.opens()), 1)   # two grants: 100 > 86

    def test_three_grants_count_at_most(self):
        self.armed()
        for i, cost in enumerate((40, 40, 41)):
            self.put_run(id=f"r{i}", status="done", cost_usd=cost, age=1200 - 100 * i)
        g = {"usd": 20, "by": "director", "at": self.now.isoformat(timespec="seconds"), "why": "x"}
        self.put("runtime/cards/d1.grant.json", {"grants": [g] * 10})
        self.step()   # 60 + 3 × 20 = 120 < 121
        self.assertEqual(self.opens(), [])
        self.assertTrue(self.state()["budget_said"])

    def test_an_unreadable_grant_file_is_ignored(self):
        self.over_the_card()
        for bad in ("not json", '{"grants": [{"usd": "lots"}]}', '[1, 2]', '{"grants": [{"usd": -5, "at": "x"}]}'):
            with self.subTest(bad=bad):
                self.put("runtime/cards/d1.grant.json", bad)
                self.step()
                self.assertEqual(self.opens(), [])


class Identity(Cards):
    """Slice 1 of docs/operating/session-module.md (§ 11.3, C1-C4, C6-C8, C11-C13): the card's session card-<id> goes through
    Identities, and a delivered or closed card closes it for good."""

    def ident(self, cid="d1", closed=False):
        p = self.home / "memory/log/identities" / ("closed" if closed else "") / f"card-{cid}.json"
        return json.loads(p.read_text()) if p.exists() else None

    def landed(self, cid="d1"):
        p = self.home / f"memory/log/events/{self.now.date().isoformat()}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"ts": self.now.isoformat(timespec="seconds"), "kind": "land.ok", "slug": f"improve-{cid}"}) + "\n")

    def built(self, cid="d1"):
        self.answer(cid)
        self.line(cid, "build", worktree=f".worktrees/improve-{cid}", branch=f"improve-{cid}")
        self.line(cid, "ready")

    def all_tells(self):
        return sorted(p.name for p in (self.home / "runtime/tell").rglob("*.md")) if (self.home / "runtime/tell").is_dir() else []

    def test_c1_the_start_is_a_send_of_the_identity(self):
        self.armed()
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["identity"], "card-d1")
        doc = self.ident()
        self.assertEqual((doc["state"], doc["keys"], doc["charter"]["items"]), ("open", ["start"], ["proposal-d1"]))
        self.assertEqual([e["event"] for e in self.runs_said()], ["start"])

    def test_c2_an_answer_resumes_with_its_key_and_the_cursor_moves(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.answer()
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["resumed_from"], "r1")
        self.assertEqual(self.state()["told"], 1)
        self.assertIn("answers-1", self.ident()["keys"])
        self.assertTrue(self.ident()["adopted"])
        self.assertEqual([e["event"] for e in self.runs_said()], ["told", "resume"])

    def test_c3_an_answer_replayed_after_a_crash_is_not_relayed_twice(self):
        self.armed()
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="done")
        self.answer()
        self.step()
        self.put("runtime/cards/d1.engine.json", {**self.state(), "told": 0})   # the cursor was never written
        self.step()
        self.assertEqual(len(self.opens()), 1)
        self.assertEqual(len(self.all_tells()), 1)
        self.assertEqual(self.state()["told"], 1)

    def test_c4_a_nudge_held_by_a_pause_counts_once_when_it_is_delivered(self):
        self.armed()
        self.put_run(status="failed")
        self.put("operating/PAUSE", "maintenance\n")
        self.step()
        self.step()
        self.assertEqual((self.opens(), self.state()["respawns"], self.state()["held_why"]), ([], 0, "PAUSE"))
        self.assertEqual(len(self.all_tells()), 1)                    # one nudge waits, not one a pass
        (self.home / "operating/PAUSE").unlink()
        self.step()
        [(launch, _)] = self.opens()
        self.assertIn("Relance du moteur", launch.prompt_file.read_text())
        self.assertEqual((self.state()["respawns"], self.state()["held_since"]), (1, ""))
        self.assertEqual([(e["event"], e.get("why")) for e in self.runs_said()][-1], ("resume", "reprise 1/2"))

    def test_c6_a_card_landed_before_the_slice_is_closed_at_the_cards_step(self):
        self.armed()
        self.built()
        self.put_run(status="done")
        self.landed()
        self.step()
        self.assertEqual(self.ident(closed=True)["closed"]["reason"], "delivered")
        self.assertIsNone(self.ident())
        self.assertIn("cards: d1 closed (delivered)", self.cards_log())
        self.step()
        self.assertEqual(len([l for l in self.cards_log() if "closed (" in l]), 1)
        self.assertEqual(self.opens(), [])

    def test_c7_a_close_verdict_during_a_run_stops_it(self):
        self.armed()
        self.step()
        [(launch, _)] = self.opens()
        self.answer(verdict="close")
        self.step()
        self.assertEqual([r.id for r in self.agent.stopped], [launch.id])
        self.assertEqual(self.ident(closed=True)["closed"]["reason"], "abandoned")
        self.assertEqual(self.record(launch.id)["status"], "stopped")

    def test_c8_an_answer_to_a_closed_card_is_one_escalation_and_no_resume(self):
        self.armed()
        self.built()
        self.put_run(status="done")
        self.landed()
        self.step()
        self.answer(verdict="refuse", text="encore un détail")
        self.step()
        self.step()
        self.assertEqual(self.opens(), [])
        [(name, text)] = self.mails().items()
        self.assertEqual(name, "card-closed-d1.md")
        self.assertIn("carte d1 fermée (delivered)", text)
        self.assertIn("encore un détail", text)
        self.assertEqual(self.state()["told"], 2)

    def rebasing(self, cid="d1", status="running"):
        self.session("rb1", f"card-rebase-{cid}", "", self.now - timedelta(seconds=60), status=status)

    def test_c13_a_card_whose_rebase_session_runs_is_neither_started_nor_resumed(self):
        """main's rule (card-<id> left alone while card-rebase-<id> runs in its worktree) holds through Identities."""
        self.armed()
        self.rebasing()
        self.step()                                   # no run of card-d1: no start
        self.assertEqual((self.opens(), self.ident(), self.runs_said()), ([], None, []))
        self.line("d1", "frame", file="f", title="t", questions=[])
        self.put_run(status="failed")
        self.answer()
        self.step()                                   # an answer and a failed run: neither relayed nor nudged
        self.assertEqual((self.opens(), self.all_tells(), self.state()["told"] if (self.home / "runtime/cards/d1.engine.json").exists() else 0),
                         ([], [], 0))
        self.put("runtime/sessions/rb1.json", {**self.record("rb1"), "status": "done"})
        self.step()                                   # the rebase over: the answer resumes card-d1, never card-rebase-d1
        [(launch, _)] = self.opens()
        self.assertEqual((self.record(launch.id)["role"], self.record(launch.id)["resumed_from"]), ("card-d1", "r1"))
        self.assertEqual(self.record("rb1")["status"], "done")

    def test_c13_a_landed_card_is_not_drained_while_its_rebase_session_runs(self):
        """A landing closes card-<id> as a drain; while card-rebase-<id> runs, the drain is not served (it would resume card-<id>
        beside it in the same worktree); it is once the rebase ends, then the session closes. card-rebase-<id> is never closed."""
        self.armed()
        self.built()
        self.put_run(status="done")
        self.put("runtime/tell/r1/20261103T120000000000000.md", "---\nfrom: director\nat: 2026-11-03 12:00:00\nto: r1\n---\nle dernier mot\n")
        self.rebasing()
        self.landed()
        self.step()
        self.step()
        self.assertEqual((self.opens(), self.ident()["state"], self.ident()["closing"]["reason"]), ([], "closing", "delivered"))
        self.assertEqual((self.agent.stopped, self.record("rb1")["status"]), ([], "running"))
        self.assertFalse((self.home / "memory/log/identities/card-rebase-d1.json").exists())
        self.put("runtime/sessions/rb1.json", {**self.record("rb1"), "status": "done"})
        self.step()                                   # the drain: the message waited is delivered to card-d1
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["role"], "card-d1")
        self.assertIn("le dernier mot", launch.prompt_file.read_text())
        self.agent.finish(launch.id, result="ok")
        self.svc.wait(launch.id)
        self.step()
        self.assertEqual(self.ident(closed=True)["closed"]["reason"], "delivered")
        self.assertFalse((self.home / "memory/log/identities/closed/card-rebase-d1.json").exists())

    def test_c11_a_validated_mother_closes_its_session(self):
        self.armed()
        self.line("d1", "child", "engine", id="d2")
        self.put_run(status="done")
        self.answer(verdict="validate")
        self.step()
        self.assertEqual(self.ident(closed=True)["closed"]["reason"], "delivered")

    def test_c12_messages_given_back_by_a_closure_are_escalated(self):
        self.armed()
        self.put_run(status="running")
        self.put("runtime/tell/r1/20261103T120000000000000.md", "---\nfrom: director\nat: 2026-11-03 12:00:00\nto: r1\n---\nle bouton\n")
        self.answer(verdict="close")
        self.step()
        mails = self.mails()
        self.assertIn("card-unsent-d1.md", mails)
        self.assertIn("le bouton", mails["card-unsent-d1.md"])
        self.assertEqual(self.all_tells(), [])
        self.assertEqual(len(list((self.home / "memory/log/identities/closed/card-d1.unsent").glob("*.md"))), 1)


class ContextIdentity(Wired):
    """Slice 1 beside main's context cards (Tempo): the first message of card-<id> is Identities.send with the overlaid prompt and
    a charter carrying the context and the product permissions; an unusable context writes no identity at all; a context card is
    never landed, so its session is closed `delivered` by nobody (no land.ok): only the Director's close closes it, `abandoned`."""
    BASE, SIBLING, TEMPO, context, ident = ContextPrompt.BASE, ContextPrompt.SIBLING, ContextPrompt.TEMPO, ContextPrompt.context, Identity.ident

    def test_c15_the_start_of_a_context_card_is_a_send_with_the_overlay_and_the_context_charter(self):
        self.context(self.TEMPO)
        self.step()
        [(launch, _)] = self.opens()
        self.assertIn("tempo two", launch.prompt_file.read_text())        # the sibling's section, laid over Self's
        self.assertNotIn("self two", launch.prompt_file.read_text())
        self.assertEqual(self.record(launch.id)["identity"], "card-d1")
        doc = self.ident()
        self.assertEqual((doc["state"], doc["keys"], doc["charter"]["context"]), ("open", ["start"], "tempo"))
        self.assertEqual(doc["charter"]["permissions"]["deny"], ["Bash(git push:*)", "Bash(gh pr merge:*)", "Bash(gh pr merge --admin:*)"])
        self.assertEqual(doc["charter"]["permissions"]["additionalDirectories"], [str(self.home / "inklyne")])

    def test_c15_an_unusable_context_sends_nothing_and_writes_no_identity(self):
        self.context(self.TEMPO, sibling=None)
        self.step()
        self.assertEqual((self.opens(), self.ident()), ([], None))
        self.assertFalse((self.home / "runtime/identities").exists() and list((self.home / "runtime/identities").rglob("*.md")))

    def test_c16_a_ready_context_card_whose_pr_is_open_stays_open_until_the_director_closes_it(self):
        self.context(self.TEMPO)
        self.step()
        [(launch, _)] = self.opens()
        self.agent.finish(launch.id, result="ok")
        self.svc.wait(launch.id)
        self.answer()
        self.line("d1", "build", worktree=str(self.home / "inklyne/.worktrees/d1-g2-x"), branch="d1-g2-x")
        self.line("d1", "ready")
        self.put("runtime/pr/d1", "open d1 https://github.com/libon/Libon-Tempo/pull/12\n")
        cursor = self.home / "runtime/cards/d1.engine.json"
        self.put("runtime/cards/d1.engine.json", {**(json.loads(cursor.read_text()) if cursor.exists() else {}), "told": 1})   # the Go relayed
        self.step()
        self.step()
        self.assertEqual(len(self.opens()), 1)                        # ready: neither resumed nor nudged
        self.assertEqual(self.ident()["state"], "open")               # no land.ok for a context card: no `delivered` closure
        self.assertFalse((self.home / "memory/log/identities/closed/card-d1.json").exists())
        self.answer(verdict="close")
        self.step()
        self.assertEqual(Identity.ident(self, closed=True)["closed"]["reason"], "abandoned")
        self.assertIn("cards: d1 closed (abandoned)", self.cards_log())


ROUTED = 'SUP_BM="on" SUP_BM_ACTS="{}"\n'


class RoutedCase(Cards):
    """SUP_BM on, SUP_BM_ACTS `acts`, a supervision port: the Board Master's inbox and three escalating cards."""

    acts = "talk"

    def beat(self, **kw):
        h = super().beat(**{"conf": ROUTED.format(self.acts), **kw})
        h._ports.supervision = Supervision(self.home, self.store, self.svc._settings, h._ports.cards, self.svc, clock=lambda: self.now)
        return h

    def bm_inbox(self):
        d = self.home / "runtime/supervision/inbox/boardmaster"
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def blocked(self):
        self.armed()
        self.put_run(status="running")
        self.line("d1", "blocked", why="no network")

    def capped(self):
        self.armed()
        self.put_run(status="lost")
        self.put("runtime/cards/d1.engine.json", {"told": 0, "respawns": 2})

    def budget(self):
        self.armed()
        self.put_run(status="failed", budget_exceeded=20.4, cost_usd=20.4)

class Routed(RoutedCase):
    """SUP-14: with SUP_BM on and its acts talk or on, a blocked, capped or budget card is one message in the Board Master's
    inbox, not a governor mail; down, PAUSE or acts off: the governor's mail as before. Said once whatever the route."""

    def test_blocked_capped_and_budget_go_to_the_board_master_once_and_never_to_the_governor(self):
        for name, kind in (("blocked", "card-blocked"), ("capped", "card-capped"), ("budget", "card-budget")):
            with self.subTest(name=name):
                self.setUp()
                getattr(self, name)()
                self.step()
                self.step()
                self.assertEqual(self.mails(), {})
                [f] = self.bm_inbox()
                text = f.read_text()
                self.assertTrue(text.startswith("---\nfrom: cards\n"), text)
                self.assertIn(f"[escalation {kind}] card d1 · key {kind}-d1", text)
                self.assertIn("[@cards] carte d1", text)
                self.assertIn(f"cards: d1 {kind}, told to the boardmaster", self.cards_log())

    def test_acts_on_routes_too(self):
        self.acts = "on"
        self.blocked()
        self.step()
        self.assertEqual((len(self.bm_inbox()), self.mails()), (1, {}))

    def test_down_pause_or_acts_off_keep_the_governor_mail_as_today(self):
        for case in ("down", "pause", "off"):
            with self.subTest(case=case):
                self.setUp()
                self.acts = "off" if case == "off" else "talk"
                if case == "down":
                    self.put("runtime/supervision/boardmaster-down.json", {"since": "x", "failures": 2})
                if case == "pause":
                    self.put("operating/PAUSE", "maintenance\n")
                self.blocked()
                self.step()
                self.step()
                self.assertEqual(self.bm_inbox(), [])
                [(name, text)] = self.mails().items()
                self.assertEqual(name, "card-blocked-d1.md")
                self.assertTrue(text.startswith("---\nfrom: cards\ncard: d1\n"), text)
                self.assertNotIn("forwarded", text)
                self.assertIn("cards: d1 card-blocked, told to the governor", self.cards_log())


class RoutedInklyne(RoutedCase):
    """SUP-14 per board: an escalation follows its card's board (journal context): inklyne to boardmaster-inklyne's inbox, self to
    boardmaster's; a board with no Board Master, or whose own is down, to the governor."""

    def inbox(self, bm):
        d = self.home / f"runtime/supervision/inbox/{bm}"
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def blocked_card(self, cid, context=""):
        self.armed(cid, context=context)
        self.put_run(cid, id=f"r{cid}", status="running")
        self.line(cid, "blocked", why="no network")

    def test_a_blocked_inklyne_card_is_one_message_to_the_inklyne_board_master_only(self):
        self.blocked_card("i1", "inklyne")
        self.step()
        self.step()
        self.assertEqual((len(self.inbox("boardmaster-inklyne")), self.inbox("boardmaster"), self.mails()), (1, [], {}))
        self.assertIn("cards: i1 card-blocked, told to the boardmaster-inklyne", self.cards_log())

    def test_a_card_of_a_board_with_no_board_master_goes_to_the_governor(self):
        self.blocked_card("t1", "tempo")
        self.step()
        self.assertEqual((self.inbox("boardmaster"), self.inbox("boardmaster-inklyne"), list(self.mails())), ([], [], ["card-blocked-t1.md"]))

    def test_the_inklyne_board_master_down_sends_only_its_cards_to_the_governor(self):
        self.put("runtime/supervision/boardmaster-inklyne-down.json", {"since": "x", "failures": 2})
        self.blocked_card("d1")
        self.blocked_card("i1", "inklyne")
        self.step()
        self.assertEqual((len(self.inbox("boardmaster")), self.inbox("boardmaster-inklyne"), list(self.mails())),
                         (1, [], ["card-blocked-i1.md"]))

    def test_an_inklyne_escalation_unread_past_the_delay_is_forwarded_from_its_own_inbox(self):
        self.blocked_card("i1", "inklyne")
        self.step()
        [f] = self.inbox("boardmaster-inklyne")
        self.now += timedelta(minutes=31)
        self.step()
        [(name, text)] = self.mails().items()
        self.assertEqual(name, "card-blocked-i1.md")
        self.assertIn("forwarded: boardmaster", text)
        self.assertEqual(self.inbox("boardmaster-inklyne"), [])
        self.assertTrue((f.parent / "forwarded" / f.name).is_file())


class Forwarded(RoutedCase):
    """SUP-14: an escalation pending in the Board Master's inbox goes back to the governor, its mail as it was plus a
    `forwarded: boardmaster` line, and the file to inbox/boardmaster/forwarded/, when the route flips back to the governor or
    it stays unread SUP_BM_ESCALATE_MIN minutes; never one a wake of the Board Master saw, never a task-master's message.
    Never in both places, never in neither."""

    def escalated(self):
        self.blocked()
        self.step()
        [f] = self.bm_inbox()
        return f

    def forwarded(self):
        d = self.home / "runtime/supervision/inbox/boardmaster/forwarded"
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def assert_forwarded_once(self, f):
        [(name, text)] = self.mails().items()
        self.assertEqual(name, "card-blocked-d1.md")
        self.assertTrue(text.startswith("---\nfrom: cards\nforwarded: boardmaster\ncard: d1\n"), text)
        self.assertIn("[@cards] carte d1 bloquée", text)
        self.assertEqual((self.bm_inbox(), [g.name for g in self.forwarded()]), ([], [f.name]))

    def test_a_flip_to_acts_off_forwards_the_pending_one_once(self):
        f = self.escalated()
        self.acts = "off"
        self.step()
        self.step()
        self.assert_forwarded_once(f)
        self.assertTrue(any("forwarded from the boardmaster to the governor" in l for l in self.cards_log()))

    def test_the_board_master_down_forwards_it_even_with_no_orchestrated_card_left(self):
        f = self.escalated()
        (self.home / "memory/log/cards/d1.jsonl").unlink()
        self.put("runtime/supervision/boardmaster-down.json", {"since": "x", "failures": 2})
        self.step()
        self.assert_forwarded_once(f)

    def test_one_left_unread_past_the_delay_is_forwarded_once(self):
        f = self.escalated()
        self.now += timedelta(minutes=29)
        self.step()
        self.assertEqual(self.mails(), {})
        self.now += timedelta(minutes=1)
        self.step()
        self.step()
        self.assert_forwarded_once(f)

    def test_the_delay_is_sup_bm_escalate_min(self):
        f = self.escalated()
        self.now += timedelta(minutes=5)
        self.step(conf=ROUTED.format("talk") + 'SUP_BM_ESCALATE_MIN="5"\n')
        self.assert_forwarded_once(f)

    def test_one_a_running_or_done_wake_saw_is_not_forwarded(self):
        for status in ("running", "done"):
            with self.subTest(status=status):
                self.setUp()
                self.acts = "talk"
                f = self.escalated()
                self.session("bm1", "boardmaster", "", self.now, status=status)
                self.put("runtime/supervision/wakes/boardmaster.json", {"run": "bm1", "at": "x", "reason": "inbox", "inbox": [f.name]})
                self.now += timedelta(hours=2)
                self.acts = "off"
                self.step()
                self.assertEqual((self.mails(), self.bm_inbox()), ({}, [f]))

    def test_one_a_failed_wake_saw_is_forwarded(self):
        f = self.escalated()
        self.session("bm1", "boardmaster", "", self.now, status="failed")
        self.put("runtime/supervision/wakes/boardmaster.json", {"run": "bm1", "at": "x", "reason": "inbox", "inbox": [f.name]})
        self.now += timedelta(hours=1)
        self.step()
        self.assert_forwarded_once(f)

    def test_two_pending_ones_of_the_same_key_forwarded_in_one_second_are_two_mails(self):
        # the governor's mail is <UTC second>-<key>.md: the second must not overwrite the first (review X8)
        f = self.escalated()
        twin = f.with_name(f.name.replace(".md", "1.md"))
        twin.write_text(f.read_text())
        self.acts = "off"
        self.step()
        mails = sorted((self.home / "runtime/mailboxes/governor").glob("*.md"))
        self.assertEqual(len(mails), 2, [m.name for m in mails])
        self.assertEqual(len(self.forwarded()), 2)

    def test_a_task_master_message_is_never_touched(self):
        h = self.beat()
        f = h._ports.supervision.post("boardmaster", "card d1 needs you", sender="tm-self-1")
        self.armed()
        self.now += timedelta(hours=2)
        self.acts = "off"
        self.step()
        self.assertEqual((self.mails(), self.bm_inbox(), self.forwarded()), ({}, [f], []))

    def test_a_flip_to_talk_leaves_the_governor_mails_and_copies_nothing(self):
        self.acts = "off"
        self.blocked()
        self.step()
        before = self.mails()
        self.acts = "talk"
        self.step()
        self.assertEqual((self.mails(), self.bm_inbox()), (before, []))
        self.assertEqual(list(before), ["card-blocked-d1.md"])


DELTA = "PRODUCT card of {{CONTEXT}}, PR to {{PR_TARGET}}.\n"


class ProductCards(Cards):
    """A card of a wired context: the orchestrator prompt overlaid by the context's sibling, deny rules and the product dir; nothing else starts."""

    def setUp(self):
        super().setUp()
        self.product = self.home / "inklyne"
        self.product.mkdir()
        self.put("core/prompts/orchestrator-context.md", DELTA)
        self.wire("wired")

    def wire(self, status):
        self.put("contexts/inklyne.json", {"id": "inklyne", "status": status, "test": ["true"], "branches": {"tag": "g2", "from": "release/x", "pr_target": "release/x"}})

    def step(self, product=None, **kw):
        h = self.beat(conf=f'INSTANCE_DIR="{self.home}" INKLYNE_DIR="{self.product if product is None else product}"\n', **kw)
        h.step("cards")
        return h

    def test_a_context_card_gets_the_sibling_prompt_and_the_product_permissions(self):
        self.armed(context="inklyne")
        self.step()
        [(launch, _)] = self.opens()
        prompt = launch.prompt_file.read_text()
        self.assertTrue(prompt.rstrip().endswith("PRODUCT card of inklyne, PR to release/x."))   # the sibling, rendered, laid over Self's
        self.assertNotIn("{{", prompt)
        perms = launch.permissions
        self.assertLessEqual({"Bash(git push:*)", "Bash(gh pr merge:*)"}, set(perms["deny"]))
        self.assertEqual(perms["additionalDirectories"], [str(self.product)])

    def test_no_improve_drives_only_the_cards_of_another_board(self):
        self.armed()
        self.armed("d2", context="inklyne")
        self.put("operating/NO_IMPROVE", "pause\n")
        journal = (self.home / "memory/log/cards/d1.jsonl").read_bytes()
        with mock.patch.object(Pass, "step") as said, mock.patch("guildery.service._tick_escalate.sweep") as sweep:
            self.step()
        [(launch, _)] = self.opens()
        rec = self.record(launch.id)
        self.assertEqual((rec["role"], rec["board"]), ("card-d2", "inklyne"))
        said.assert_called_with("3'' cards: 1 orchestrated card(s), 1 started")
        sweep.assert_not_called()
        self.assertEqual((self.home / "memory/log/cards/d1.jsonl").read_bytes(), journal)
        self.assertFalse(any("cards: d1" in l for l in self.cards_log()))
        self.assertFalse((self.home / "runtime/cards/d1.engine.json").exists())

    def test_a_self_card_keeps_its_prompt_and_gets_no_permissions(self):
        self.armed()
        self.step()
        [(launch, _)] = self.opens()
        self.assertIsNone(launch.permissions)
        self.assertEqual(launch.prompt_file.read_text().split("\n\n", 1)[1], PROMPT.replace("{{CARD_ID}}", "d1").replace("{{GUILDERY_HOME}}", str(self.home)))

    def test_an_unwired_context_starts_nothing_and_is_held_said_once(self):
        self.armed(context="inklyne")
        self.wire("declared-not-wired")
        self.step()
        self.step()
        self.assertEqual(self.opens(), [])
        self.assertEqual(len([l for l in self.cards_log() if "d1 not started" in l and "wired" in l]), 1)
        [held] = [e for e in self.runs_said() if e["event"] == "held"]
        self.assertIn("not wired", held["why"])

    def test_an_empty_or_missing_product_dir_starts_nothing_until_the_folder_is_there(self):
        for product in ("", self.home / "nowhere"):
            with self.subTest(product=str(product)):
                self.armed(cid="d2" if product == "" else "d3", context="inklyne")
                self.step(product=product)
                self.assertEqual(self.opens(), [])
                self.assertTrue(any("not started" in l and "INKLYNE_DIR" in l for l in self.cards_log()))
        missing = self.home / "nowhere"
        missing.mkdir()
        self.step(product=missing)
        self.assertEqual(len(self.opens()), 2)

    def test_a_context_card_is_a_session_of_its_context(self):
        self.armed(context="inklyne")
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["context"], "inklyne")

    def test_a_missing_delta_is_not_started_and_the_other_cards_still_run(self):
        (self.home / "core/prompts/orchestrator-context.md").unlink()
        self.armed(context="inklyne")
        self.armed("d2")
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(self.record(launch.id)["role"], "card-d2")
        self.assertTrue(any("d1 " in l and "not usable" in l and "orchestrator-context.md" in l for l in self.cards_log()))

    def test_a_resume_of_a_context_card_keeps_the_permissions(self):
        perms = {"deny": ["Bash(git push:*)"], "additionalDirectories": [str(self.product)]}
        self.armed(context="inklyne")
        self.put_run(status="lost", permissions=perms)
        self.step()
        [(launch, _)] = self.opens()
        self.assertEqual(launch.permissions, perms)


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True, capture_output=True, text=True).stdout


class Deliver(ProductCards):
    """A ready and validated product card: the engine pushes its branch once to origin and opens a draft PR; never merges."""
    BRANCH = "d1-g2-thing"

    def setUp(self):
        super().setUp()
        self.origin = self.home / "origin.git"
        _git(self.home, "init", "-q", "--bare", str(self.origin))
        self.product.rmdir()
        _git(self.home, "clone", "-q", str(self.origin), str(self.product))
        _git(self.product, "checkout", "-q", "-b", self.BRANCH)
        _git(self.product, "commit", "-q", "--allow-empty", "-m", "work")
        self.run_answer = (0, "https://github.com/o/r/pull/7\n")
        self.pr_file = self.home / "runtime/cards/d1.pr.json"

    def step(self, product=None, **kw):
        product = str(self.product) if product is None else product
        h = self.beat(conf=f'INSTANCE_DIR="{self.home}" INKLYNE_DIR="{product}" INKLYNE_REPO="o/r"\n', **kw)
        h._ports.inklyne = Git(product or self.home)   # as Heartbeat.open: the code dir when INKLYNE_DIR is empty
        h.step("cards")
        return h

    def card(self, validated=True, ready=True, context="inklyne", branch=None):
        self.armed(context=context)
        self.line("d1", "frame", file="x.json", title="Thing", questions=[])
        self.answer()
        self.line("d1", "build", worktree=str(self.product), branch=branch or self.BRANCH)
        if validated:
            self.answer(verdict="validate")
        if ready:
            self.line("d1", "ready")
        self.put_run()

    def remote(self):
        return _git(self.origin, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()

    def creates(self):
        return [a for a, _ in self.runs if a[:3] == ["gh", "pr", "create"]]

    def test_ready_and_validated_pushes_the_branch_once_and_opens_one_draft_pr(self):
        self.card()
        self.step()
        self.assertEqual(self.remote(), [self.BRANCH])
        [argv] = self.creates()
        self.assertEqual(argv[:11], ["gh", "pr", "create", "-R", "o/r", "--draft", "--base", "release/x", "--head", self.BRANCH, "--title"])
        self.assertEqual((argv[11], argv[12]), ("Thing", "--body"))
        doc = json.loads(self.pr_file.read_text())
        self.assertEqual((doc["branch"], doc["pushed"], doc["pr"]), (self.BRANCH, True, "https://github.com/o/r/pull/7"))
        self.step()
        self.assertEqual(len(self.creates()), 1)

    def test_ready_but_not_validated_delivers_nothing(self):
        self.card(validated=False)
        self.step()
        self.assertEqual((self.remote(), self.creates(), self.pr_file.exists()), ([], [], False))

    def test_a_branch_already_on_origin_without_our_record_is_refused_once(self):
        _git(self.product, "push", "-q", "origin", self.BRANCH)
        self.card()
        self.step()
        self.step()
        self.assertEqual(self.creates(), [])
        self.assertEqual(len([l for l in self.cards_log() if "d1 not pushed" in l]), 1)
        self.assertEqual(len([m for m in self.mails() if "card-delivery" in m]), 1)

    def test_a_failed_pr_call_is_retried_alone(self):
        self.card()
        self.run_answer = (1, "boom")
        self.step()
        doc = json.loads(self.pr_file.read_text())
        self.assertEqual((doc["pushed"], "pr" in doc), (True, False))
        _git(self.product, "push", "-q", "origin", "--delete", self.BRANCH)   # a second push would be seen: none must happen
        self.run_answer = (0, "https://github.com/o/r/pull/8\n")
        self.step()
        self.assertEqual(self.remote(), [])
        self.assertEqual(len(self.creates()), 2)
        self.assertEqual(json.loads(self.pr_file.read_text())["pr"], "https://github.com/o/r/pull/8")

    def test_a_long_title_branch_is_pushed_and_its_draft_pr_opened(self):
        long = "d1-g2-" + "a-very-long-title-for-the-card-" * 2   # 68 characters: past the 40 of a card id
        _git(self.product, "checkout", "-q", "-b", long)
        _git(self.product, "commit", "-q", "--allow-empty", "-m", "more")
        self.card(branch=long)
        self.step()
        self.assertIn(long, self.remote())
        [argv] = self.creates()
        self.assertEqual(argv[argv.index("--head") + 1], long)

    def test_a_branch_outside_the_cards_namespace_is_refused_and_said(self):
        for bad in ("other-g2-thing", "d1-g2-Thing", "d1-g2-a..b", "d1-g2-" + "a" * 95):
            with self.subTest(bad=bad):
                self.runs.clear()
                (self.home / "memory/log/cards/d1.jsonl").unlink(missing_ok=True)
                self.card(branch=bad)
                self.step()
                self.assertEqual((self.remote(), self.creates(), self.pr_file.exists()), ([], [], False))
                self.assertTrue(any("d1" in l and bad in l and "refused" in l and "shape" in l for l in self.cards_log()), self.cards_log())

    def test_a_self_card_or_an_empty_product_dir_delivers_nothing(self):
        self.card(context="")
        self.step()
        self.assertEqual((self.remote(), self.creates(), self.pr_file.exists()), ([], [], False))
        (self.home / "memory/log/cards/d1.jsonl").unlink()
        self.card()
        self.step(product="")
        self.assertEqual((self.remote(), self.creates(), self.pr_file.exists()), ([], [], False))


if __name__ == "__main__":
    unittest.main()
