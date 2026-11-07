"""Talk: routing, stamping, sending and reading the messages between the Director and the agents, on a throwaway home.

The compatibility cases use files shaped as bin/tick, bin/console and bin/converse write them (and read back what Talk writes
the way they do: `key: value` frontmatter, one JSON per conversation) so the bash scripts and this service can share the folders.
"""
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
sys.path.insert(0, str(ROOT / "bin/lib"))

from guildery.domain.policy import Policy  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.channel_fake import FakeChannel  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import PARIS, StateStore  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402
from guildery.service.talk import Talk, TalkError  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
ROSTER = {"departments": [{"id": "governor", "name": "Maestro"}, {"id": "product", "name": "Produit"},
                          {"id": "tech", "name": "Tech"}, {"id": "ops", "name": "AIOps"}]}


def mtime(p: Path, dt: datetime) -> None:
    os.utime(p, (dt.timestamp(), dt.timestamp()))


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.now = NOW.astimezone(PARIS)
        self.put("guildery.conf", 'MODEL_default="claude-sonnet-5-5"\n')
        self.put("departments/roster.json", ROSTER)
        for d in ("bridge/inbox/processed", "bridge/outbox/sent", "bridge/conversations", "runtime/sessions", "runtime/mailboxes/governor"):
            (self.home / d).mkdir(parents=True, exist_ok=True)
        settings = Settings.load(self.home, {}, now=NOW.timestamp())
        store = StateStore(self.home, clock=lambda: self.now)
        self.sessions = Sessions(store, settings, FakeAgent(), Ledger(store, settings, home=self.home, clock=lambda: self.now),
                                 home=self.home, policy=Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}, {}),
                                 clock=lambda: self.now)
        self.channel, self.push = FakeChannel(), FakeChannel()
        self.talk = Talk(store, settings, self.sessions, self.channel, home=self.home, push=self.push, clock=lambda: self.now)

    def put(self, rel, doc, at: datetime | None = None):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(doc if isinstance(doc, str) else json.dumps(doc))
        if at:
            mtime(p, at)
        return p

    def msg(self, rel, meta: dict, body="hello", at=None):
        head = "".join(f"{k}: {v}\n" for k, v in meta.items())
        return self.put(rel, f"---\n{head}---\n{body}\n", at or NOW)

    def text(self, rel):
        return (self.home / rel).read_text()

    def session(self, id, role, thread, started: datetime, **kw):
        rec = {"id": id, "role": role, "agent": "claude", "model": "claude-sonnet-5-5", "status": "done", "started_at": started.astimezone(PARIS).isoformat(timespec="seconds"),
               "session": id, "cwd": "/x", "title": "t", "scope": {}, "worker": False, "pid": 1, "transcript": None, **kw}
        if thread:
            rec["thread"] = thread
        self.put(f"runtime/sessions/{id}.json", rec)


class Post(Case):
    def test_the_director_writes_a_message_as_the_console_does(self):
        mid = self.talk.post("  Salut\r\ntout le monde ", to="product", thread="dept-product-20261103-120000", release="1.2.0")
        files = list((self.home / "bridge/inbox").glob("*.md"))
        self.assertEqual([f.name for f in files], ["20261103T120000-director.md"])
        meta, body = StateStore.frontmatter(files[0].read_text())
        self.assertEqual(body, "Salut\ntout le monde\n")
        self.assertEqual(meta, {"from": "director", "via": "console", "to": "product", "message_id": mid, "at": "2026-11-03T12:00:00Z",
                                "thread": "dept-product-20261103-120000", "channel": "console", "release": "1.2.0"})
        self.assertRegex(mid, r"^console-20261103T120000-[0-9a-f]{4}$")
        self.assertTrue(files[0].read_text().startswith("---\nfrom: director\nvia: console\nto: product\nmessage_id:"))   # the key order bin/console writes

    def test_two_messages_in_one_second_keep_both(self):
        self.talk.post("a")
        self.talk.post("b")
        self.assertEqual(sorted(f.name for f in (self.home / "bridge/inbox").glob("*.md")), ["20261103T120000-1-director.md", "20261103T120000-director.md"])

    def test_the_main_chat_is_not_private_and_a_cadrage_goes_to_the_governor(self):
        self.talk.post("x", thread="dept-governor")
        self.talk.post("y", thread="scope-1.2.0")
        metas = [StateStore.frontmatter(f.read_text())[0] for f in sorted((self.home / "bridge/inbox").glob("*.md"), key=lambda f: f.name[::-1])]
        self.assertNotIn("channel", metas[0])
        self.assertEqual((metas[1]["to"], metas[1]["channel"]), ("governor", "console"))

    def test_what_is_refused(self):
        for kw, why in ((dict(text=" "), "vide"), (dict(text="x", to="nobody"), "destinataire"), (dict(text="x", thread="Bad thread"), "fil")):
            with self.subTest(why), self.assertRaisesRegex(TalkError, why):
                self.talk.post(**kw)
        self.assertEqual(list((self.home / "bridge/inbox").glob("*.md")), [])

    def test_extra_frontmatter_goes_after_the_standard_keys(self):
        self.talk.post("réponse", thread="ask-abc", meta={"ask": "abc", "answer": "A"})
        meta, _ = StateStore.frontmatter(next((self.home / "bridge/inbox").glob("*.md")).read_text())
        self.assertEqual((meta["ask"], meta["answer"], list(meta)[-2:]), ("abc", "A", ["ask", "answer"]))


class Route(Case):
    def test_a_message_goes_to_the_box_of_its_agent(self):
        self.msg("bridge/inbox/a.md", {"from": "director", "to": '"@tech"', "message_id": "m1"})
        self.msg("bridge/inbox/b.md", {"from": "director", "to": "nobody"})
        self.msg("bridge/inbox/c.md", {"from": "director", "to": "committee"})
        routed = self.talk.route()
        self.assertEqual([(r.file, r.to) for r in routed], [("a.md", "tech"), ("b.md", "governor"), ("c.md", "committee")])
        for box, name in (("tech", "a"), ("governor", "b"), ("committee", "c")):
            self.assertTrue((self.home / f"bridge/inbox/to-{box}/{name}.md").is_file())
        self.assertEqual(list((self.home / "bridge/inbox").glob("*.md")), [])

    def test_a_message_without_a_thread_joins_the_current_conversation_of_its_agent(self):
        self.msg("bridge/inbox/processed/old.md", {"from": "director", "thread": "dept-tech-20261101-090000", "to": "tech"}, at=NOW - timedelta(hours=2))
        self.msg("bridge/inbox/a.md", {"from": "director", "to": "tech"})
        self.assertEqual(self.talk.route()[0].thread, "dept-tech-20261101-090000")
        self.assertIn("thread: dept-tech-20261101-090000\n", self.text("bridge/inbox/to-tech/a.md"))

    def test_an_archived_conversation_is_not_current(self):
        self.msg("bridge/inbox/processed/old.md", {"from": "director", "thread": "dept-tech", "to": "tech"}, at=NOW - timedelta(hours=2))
        self.put("bridge/conversations/dept-tech.json", {"archived": "2026-11-02T10:00:00+01:00"})
        self.msg("bridge/inbox/a.md", {"from": "director", "to": "tech"})
        self.assertEqual(self.talk.route()[0].thread, "dept-tech-20261103-130000")

    def test_a_message_with_a_thread_keeps_it_and_its_mtime_is_not_touched_by_a_stamp(self):
        p = self.msg("bridge/inbox/a.md", {"from": "director", "to": "tech", "thread": "pr-12"}, at=NOW - timedelta(days=1))
        self.talk.route()
        self.assertEqual(int((self.home / "bridge/inbox/to-tech/a.md").stat().st_mtime), int((NOW - timedelta(days=1)).timestamp()))
        self.assertFalse(p.exists())

    def test_new_alone_opens_a_conversation_and_answers_in_the_outbox(self):
        self.msg("bridge/inbox/a.md", {"from": "director", "to": "tech", "message_id": "99"}, body="@Tech /new")
        [r] = self.talk.route()
        self.assertEqual((r.thread, r.new), ("dept-tech-20261103-130000", True))
        self.assertTrue((self.home / "bridge/inbox/processed/a.md").is_file())
        [note] = (self.home / "bridge/outbox").glob("*.md")
        self.assertEqual(note.name, "20261103T120000-new-tech.md")
        meta, body = StateStore.frontmatter(note.read_text())
        self.assertEqual(meta, {"from": "guildery", "thread": "dept-tech-20261103-130000", "reply_to": "99", "ping": "false"})
        self.assertEqual(body, "Nouvelle conversation avec Tech (modèle claude-sonnet-5-5) : elle repart de zéro.\n")

    def test_new_with_a_text_opens_it_and_the_message_goes_on(self):
        self.msg("bridge/inbox/a.md", {"from": "director", "to": "tech"}, body="/new on repart\nsuite")
        [r] = self.talk.route()
        self.assertEqual((r.thread, r.new), ("dept-tech-20261103-130000", False))
        self.assertIn("thread: dept-tech-20261103-130000", self.text("bridge/inbox/to-tech/a.md"))
        self.assertEqual(list((self.home / "bridge/outbox").glob("*.md")), [])

    def test_a_message_written_on_discord_turns_it_back_on(self):
        off = self.put("operating/DISCORD_OFF", "pause")
        self.msg("bridge/inbox/a.md", {"from": "director", "via": "console"})
        self.talk.route()
        self.assertTrue(off.exists())
        self.msg("bridge/inbox/b.md", {"from": "director", "via": "discord"})
        self.talk.route()
        self.assertFalse(off.exists())

    def test_a_department_asking_another_is_routed_with_its_thread(self):
        self.msg("bridge/inbox/a.md", {"from": "qa", "to": "tech", "thread": "scope-1.2.0"})
        self.assertEqual([(r.to, r.thread) for r in self.talk.route()], [("tech", "scope-1.2.0")])


class Flush(Case):
    def reply(self, name, meta, body="réponse", at=None):
        return self.msg(f"bridge/outbox/{name}", meta, body, at)

    def test_a_reply_is_stamped_with_the_turn_that_wrote_it_then_sent_and_filed(self):
        self.session("s-old", "dept-tech", "dept-tech", NOW - timedelta(hours=3), model_id="m-old")
        self.session("s-new", "dept-tech", "dept-tech", NOW - timedelta(hours=1), model_id="claude-opus-5-5", effort="high", context_tokens=250_000, context_window=1_000_000)
        self.session("s-after", "dept-tech", "dept-tech", NOW + timedelta(hours=1), model_id="later")
        self.session("s-other", "dept-product", "dept-tech", NOW - timedelta(minutes=30), model_id="other")
        self.reply("r.md", {"from": "tech", "thread": "dept-tech"})
        out = self.talk.flush()
        self.assertEqual([(d.file, d.how) for d in out.deliveries], [("r.md", "discord")])
        sent = (self.home / "bridge/outbox/sent/r.md").read_text()
        meta, _ = StateStore.frontmatter(sent)
        self.assertEqual((meta["session"], meta["model"], meta["effort"], meta["context"]), ("s-new", "claude-opus-5-5", "high", "25"))
        self.assertEqual(self.channel.sent, [sent])
        self.assertEqual(self.push.sent, [sent])
        self.assertFalse((self.home / "bridge/outbox/r.md").exists())

    def test_an_ops_post_without_a_thread_joins_the_governors_current_chat(self):
        self.session("g1", "governor", None, NOW - timedelta(hours=1), model_id="gm")
        self.reply("r.md", {"from": "guildery"}, at=NOW)
        self.talk.flush()
        meta, _ = StateStore.frontmatter(self.text("bridge/outbox/sent/r.md"))
        self.assertEqual((meta["thread"], meta["session"], meta["model"]), ("dept-governor", "g1", "gm"))

    def test_oldest_first_by_mtime_not_by_name(self):
        self.reply("a.md", {"from": "tech", "thread": "pr-1", "model": "m"}, at=NOW)
        self.reply("b.md", {"from": "tech", "thread": "pr-1", "model": "m"}, at=NOW - timedelta(hours=1))
        self.talk.flush()
        self.assertEqual([re.search(r"^from", s, re.M) and s.count("\n") for s in self.channel.sent], [6, 6])
        self.assertIn("thread: pr-1", self.channel.sent[0])
        self.assertEqual([d.file for d in self.talk.flush().deliveries], [])

    def test_a_console_thread_stays_in_the_console(self):
        self.reply("r.md", {"from": "tech", "thread": "pr-1", "channel": "console", "model": "m"})
        out = self.talk.flush()
        self.assertEqual([d.how for d in out.deliveries], ["console"])
        self.assertEqual((self.channel.sent, self.push.sent), ([], []))
        self.assertTrue((self.home / "bridge/outbox/sent/r.md").is_file())

    def test_discord_off_files_the_reply_after_the_push(self):
        self.put("operating/DISCORD_OFF", "x")
        self.reply("r.md", {"from": "tech", "thread": "pr-1", "model": "m"})
        self.assertEqual([d.how for d in self.talk.flush().deliveries], ["off"])
        self.assertEqual((len(self.push.sent), self.channel.sent), (1, []))

    def test_the_discord_module_off_is_the_same(self):
        self.put("guildery.conf", 'MODULES_OFF="verify discord"\n')
        talk = Talk(StateStore(self.home), Settings.load(self.home, {}), self.sessions, self.channel, home=self.home)
        self.reply("r.md", {"from": "tech", "thread": "pr-1", "model": "m"})
        self.assertEqual([d.how for d in talk.flush().deliveries], ["off"])

    def test_a_refusing_channel_keeps_the_reply_for_the_next_flush(self):
        self.channel.fail = True
        self.reply("r.md", {"from": "tech", "thread": "pr-1", "model": "m"})
        self.assertEqual([d.how for d in self.talk.flush().deliveries], ["kept"])
        self.assertTrue((self.home / "bridge/outbox/r.md").exists())
        self.channel.fail = False
        self.assertEqual([d.how for d in self.talk.flush().deliveries], ["discord"])

    def test_a_departments_answer_to_the_governor_is_copied_to_its_mailbox_once(self):
        self.reply("r.md", {"from": "tech", "thread": "gov-tech", "model": "m"}, body="fait")
        out = self.talk.flush()
        self.assertEqual(out.relayed, (("tech", "gov-tech"),))
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*.md")
        self.assertEqual(mail.name, "20261103T120000-answer-r.md")
        meta, body = StateStore.frontmatter(mail.read_text())
        self.assertEqual(meta, {"from": "tech", "thread": "gov-tech", "reply": "bridge/outbox/sent/r.md", "at": "2026-11-03T13:00:00+01:00"})
        self.assertEqual(body, "[@tech] réponse dans `gov-tech` :\n\nfait\n")
        self.assertEqual(StateStore.frontmatter(self.text("bridge/outbox/sent/r.md"))[0]["relayed"], "governor")
        self.channel.fail = True   # a reply that is tried again is not copied twice
        self.reply("r2.md", {"from": "tech", "thread": "gov-tech", "model": "m", "relayed": "governor"})
        self.assertEqual(self.talk.flush().relayed, ())

    def test_only_a_reply_for_the_governor_is_relayed(self):
        self.reply("a.md", {"from": "tech", "thread": "pr-1", "model": "m"})
        self.reply("b.md", {"from": "tech", "thread": "pr-1", "to": "governor", "model": "m"})
        self.reply("c.md", {"from": "governor", "thread": "gov-tech", "model": "m"})
        self.reply("d.md", {"from": "tech", "thread": "pr-1", "reply_to": "20261103T100000-governor-123", "model": "m"})
        self.assertEqual(self.talk.flush().relayed, (("tech", "pr-1"),) * 2)

    def test_a_voice_contesting_product_is_reported_for_the_caller_to_wake_product(self):
        self.session("s1", "dept-tech", "scope-1.2.0", NOW - timedelta(hours=1))
        self.reply("a.md", {"from": "tech", "thread": "scope-1.2.0", "objection": "yes"})
        self.assertEqual(self.talk.flush().objections, (("tech", "scope-1.2.0"),))
        self.session("s2", "dept-product", "scope-1.2.0", NOW - timedelta(hours=1))
        self.reply("b.md", {"from": "product", "thread": "scope-1.2.0", "objection": "yes"})
        self.assertEqual(self.talk.flush().objections, ())

    def test_a_summary_goes_to_the_journal_and_archives_the_conversation(self):
        self.put("memory/log/conversations/dept-tech.md", "# résumé")
        self.put("bridge/conversations/dept-tech.json", {"model": "slow", "archive_after_summary": True})
        self.reply("a.md", {"from": "tech", "thread": "dept-tech", "model": "m", "summary": "memory/log/conversations/dept-tech.md"})
        self.talk.flush()
        journal = self.text("memory/journal/2026-11-03.md")
        self.assertEqual(journal, "\n## 13:00 (Paris 11-03) — résumé de conversation\ntech · `dept-tech` : memory/log/conversations/dept-tech.md\n")
        st = json.loads(self.text("bridge/conversations/dept-tech.json"))
        self.assertEqual((st["model"], st["archived"], "archive_after_summary" in st), ("slow", "2026-11-03T13:00:00+01:00", False))


class Read(Case):
    def test_messages_are_those_of_bin_console(self):
        self.msg("bridge/inbox/processed/a.md", {"from": "director", "message_id": "m1", "to": "tech", "thread": "pr-1", "at": "2026-11-03T10:00:00Z", "attachments": "x.png, y.png"}, "q", at=NOW - timedelta(hours=2))
        self.msg("bridge/outbox/sent/b.md", {"from": "tech", "thread": "pr-1", "model": "m"}, "a", at=NOW - timedelta(hours=1))
        self.msg("bridge/inbox/to-tech/c.md", {"from": "ops", "to": "tech"}, "d'un dept", at=NOW)
        self.msg("bridge/inbox/d.md", {"idea": "i1", "thread": "proposal-i1"}, "idée", at=NOW + timedelta(seconds=1))
        m = self.talk.messages()
        self.assertEqual([(x.file, x.who, x.handled, x.inbound, x.thread) for x in m],
                         [("a.md", "director", True, True, "pr-1"), ("b.md", "guildery", True, False, "pr-1"),
                          ("c.md", "guildery", False, True, "dept-governor"), ("d.md", "director", False, True, "proposal-i1")])
        d = m[0].as_dict()
        self.assertEqual((d["at"], d["via"], d["message_id"], d["attachments"], d["body"], d["from"], d["to"]),
                         ("2026-11-03T11:00:00+01:00", "discord", "m1", ["x.png", "y.png"], "q", "director", "tech"))
        self.assertEqual(m[1].as_dict()["via"], "")
        self.assertEqual(set(d), {"file", "who", "handled", "mtime", "inbound", "at", "via", "message_id", "reply_to", "ask", "pr", "verdict", "proof", "grill",
                                  "topic", "question", "review", "finding", "scope", "covers", "proposal", "answer", "idea", "screen_context", "screen_context_drawer",
                                  "card_context", "release", "channel", "model", "context", "effort", "summary", "summarize", "departments", "thread", "to", "from",
                                  "work", "deliverable", "attachments", "body"})

    def test_a_conversation(self):
        self.msg("bridge/inbox/processed/a.md", {"from": "director", "to": "tech", "thread": "dept-tech-20261101-090000"}, "q", at=NOW - timedelta(hours=2))
        self.msg("bridge/outbox/sent/b.md", {"from": "tech", "thread": "dept-tech-20261101-090000"}, "a", at=NOW - timedelta(hours=1))
        self.msg("bridge/outbox/sent/z.md", {"from": "tech", "thread": "pr-1"}, "autre", at=NOW)
        t = self.talk.thread("dept-tech-20261101-090000")
        self.assertEqual((t.subject, t.agent, t.archived, [m.body for m in t.messages]), ("dept-tech", "tech", False, ["q", "a"]))
        self.assertIsNone(self.talk.thread("pr-404"))
        self.assertIsNone(self.talk.thread("../etc"))

    def test_a_conversation_belongs_to_whoever_its_first_message_was_for(self):
        self.msg("bridge/inbox/processed/a.md", {"from": "director", "to": "tech", "thread": "scope-1.2.0"}, "q")
        self.assertEqual(self.talk.thread("scope-1.2.0").agent, "tech")

    def test_the_conversations_most_recent_first_with_their_turns(self):
        self.msg("bridge/inbox/processed/a.md", {"from": "director", "to": "tech", "thread": "dept-tech"}, "**Salut** toi\nsuite", at=NOW - timedelta(hours=3))
        self.msg("bridge/outbox/sent/b.md", {"from": "tech", "thread": "dept-tech"}, "ok", at=NOW - timedelta(hours=2))
        self.msg("bridge/inbox/processed/c.md", {"from": "director", "thread": "pr-7"}, "pr?", at=NOW - timedelta(hours=1))
        self.session("t1", "dept-tech", "dept-tech", NOW - timedelta(hours=3), model_id="m1", effort="high", cost_usd=0.5, context_tokens=100, context_window=1000)
        self.session("p1", "review-7", "pr-7", NOW - timedelta(minutes=30), status="running")
        self.put("bridge/conversations/pr-7.json", {"archived": "2026-11-03T10:00:00+01:00"})
        rows = {r.id: r for r in self.talk.overview().threads}
        self.assertEqual(list(rows), ["pr-7", "dept-tech"])
        r = rows["dept-tech"]
        self.assertEqual((r.title, r.agent, r.count, r.answered, r.running, r.turns, r.cost, r.model, r.effort, r.context_pct), ("Salut toi", "tech", 2, True, False, 1, 0.5, "m1", "high", 10))
        p = rows["pr-7"]
        self.assertEqual((p.agent, p.answered, p.running, p.archived), ("governor", False, True, "2026-11-03T10:00:00+01:00"))

    def test_asks_with_the_reader_card_and_the_reply(self):
        self.put("bridge/asks.md", "- [ ] 2026-11-01 Faut-il livrer ? — options: A) oui / B) non — context: c1\n  suite\n- [x] 2026-10-01 Vieille (answered A)\n")
        ask = self.talk.overview().asks[0]
        self.assertEqual((ask.date, ask.question, ask.options, ask.context, ask.reply, ask.redo, ask.brief), ("2026-11-01", "Faut-il livrer ?", (("A", "oui"), ("B", "non")), "c1 suite", None, False, None))
        self.put(f"bridge/briefs/{ask.key}.json", {"key": ask.key, "title": "T"})
        self.put(f"bridge/briefs/{ask.key}.redo", "pas clair")
        self.msg("bridge/inbox/to-governor/r.md", {"from": "director", "ask": ask.key, "thread": f"ask-{ask.key}"}, "A", at=NOW)
        ov = self.talk.overview()
        a = ov.asks[0]
        self.assertEqual((a.brief, a.redo, a.reply.text, a.reply.handled), ({"key": ask.key, "title": "T"}, True, "A", False))
        self.assertEqual([(c.date, c.raw) for c in ov.closed], [("2026-10-01", "2026-10-01 Vieille (answered A)")])
        self.assertEqual([(r.id, r.name) for r in ov.recipients], [("governor", "Maestro"), ("product", "Produit"), ("tech", "Tech"), ("ops", "AIOps")])

    def test_a_card_for_another_key_is_not_believed(self):
        self.put("bridge/asks.md", "- [ ] 2026-11-01 Q ?\n")
        key = self.talk.overview().asks[0].key
        self.put(f"bridge/briefs/{key}.json", {"key": "other"})
        self.assertIsNone(self.talk.overview().asks[0].brief)


class Compatibility(Case):
    def test_asks_are_parsed_as_bin_lib_asks_parses_them(self):
        import asks   # bin/lib/asks.py, which bin/brief and bin/console use
        text = ("- [ ] 2026-11-01 Faut-il livrer ? — options: A) oui / B) non, plutôt — context: c1\n  suite\n\n"
                "- [ ] sans date ni options\n- [x] 2026-10-01 Vieille (answered A)\n- [x] 2026-09-01 Autre\nbruit\n- [ ] 2026-11-02 Dernière ?\n")
        self.put("bridge/asks.md", text)
        old = asks.ASKS
        asks.ASKS = self.home / "bridge/asks.md"
        try:
            want = asks.parse_asks()
        finally:
            asks.ASKS = old
        got = self.talk._tf.parse_asks()
        self.assertEqual(got, want)
        self.assertEqual(len(got["open"]), 3)

    """What bin/tick and bin/console wrote, as they wrote it, is read and re-written without a change of format."""

    def test_a_message_as_bin_tick_leaves_it_after_the_stamp(self):
        # fm_add puts each key on the line after the opening `---`; the body follows as it was.
        text = "---\nsession: s1\nthread: dept-governor\nfrom: governor\n---\nBonjour <3\n"
        self.put("bridge/outbox/sent/x.md", text)
        [m] = self.talk.messages()
        self.assertEqual((m.sender, m.thread, m.meta["session"], m.body), ("governor", "dept-governor", "s1", "Bonjour <3"))

    def test_a_message_without_a_frontmatter_gets_one_as_fm_add_does(self):
        p = self.put("bridge/outbox/r.md", "juste du texte\n", at=NOW)
        self.talk._fm_add(p, "thread", "dept-governor")
        self.assertEqual(p.read_text(), "---\nthread: dept-governor\n---\njuste du texte\n")

    def test_fm_add_inserts_after_the_opening_line_like_sed_1a(self):
        p = self.msg("bridge/outbox/r.md", {"from": "tech"})
        self.talk._fm_add(p, "model", "m1")
        self.assertEqual(p.read_text(), "---\nmodel: m1\nfrom: tech\n---\nhello\n")

    def test_a_conversation_settings_file_written_by_the_console_is_read_and_rewritten_as_json(self):
        self.put("bridge/conversations/dept-tech.json", '{"model":"slow","effort":"high","archive_after_summary":true}')
        self.put("memory/log/conversations/dept-tech.md", "r")
        self.msg("bridge/outbox/r.md", {"from": "tech", "thread": "dept-tech", "model": "m", "summary": "memory/log/conversations/dept-tech.md"})
        self.talk.flush()
        st = json.loads(self.text("bridge/conversations/dept-tech.json"))
        self.assertEqual(st, {"model": "slow", "effort": "high", "archived": "2026-11-03T13:00:00+01:00"})

    def test_the_mailbox_copy_reads_as_a_mail_of_the_tick(self):
        self.msg("bridge/outbox/r.md", {"from": "tech", "thread": "gov-tech", "model": "m"})
        self.talk.flush()
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*.md")
        self.assertRegex(mail.read_text(), r"^---\nfrom: tech\nthread: gov-tech\nreply: bridge/outbox/sent/r\.md\nat: \S+\n---\n\[@tech\] réponse dans `gov-tech` :\n\n")


if __name__ == "__main__":
    unittest.main()
