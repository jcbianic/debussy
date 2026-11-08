import json
import os
import unittest
from datetime import datetime

from tests.support import tmp_home
import factory

SID = "0123abcd-0000-4000-8000-0123456789ab"


def jsonl(*rows) -> str:
    return "".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows)


class Events(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.tr = self.home / "t.jsonl"

    def test_claude_transcript(self):
        self.tr.write_text(jsonl(
            {"type": "user", "timestamp": "t1", "message": {"content": "Do the thing"}},
            {"type": "user", "isMeta": True, "message": {"content": "harness"}},
            {"type": "assistant", "timestamp": "t2", "message": {"content": [
                {"type": "text", "text": "On it"},
                {"type": "tool_use", "name": "Bash", "input": {"command": "ls", "description": "List files"}}]}},
            {"type": "user", "timestamp": "t3", "message": {"content": [
                {"type": "tool_result", "content": [{"type": "text", "text": "a\nb"}]}]}},
            {"type": "user", "timestamp": "t4", "message": {"content": [
                {"type": "tool_result", "content": "boom", "is_error": True}]}},
            "not json",
            {"type": "system", "message": {"content": "x"}},
        ))
        self.assertEqual(factory.events(self.tr), [
            {"at": "t1", "kind": "prompt", "text": "Do the thing"},
            {"at": "t2", "kind": "say", "text": "On it"},
            {"at": "t2", "kind": "tool", "text": "Bash: List files"},
            {"at": "t3", "kind": "result", "text": "a b"},
            {"at": "t4", "kind": "error", "text": "boom"},
        ])

    def test_omp_transcript(self):
        self.tr.write_text(jsonl(
            {"type": "session", "id": SID, "cwd": "/x"},
            {"type": "message", "timestamp": "t1", "message": {"role": "user", "content": "Hi"}},
            {"type": "message", "timestamp": "t2", "message": {"role": "assistant", "content": [
                {"type": "text", "text": "Reading"},
                {"type": "toolCall", "name": "read", "arguments": {"path": "x", "i": "Reading config"}}]}},
            {"type": "message", "timestamp": "t3", "message": {"role": "toolResult", "isError": True,
                                                                "content": [{"type": "text", "text": "no such file"}]}},
            {"type": "message", "timestamp": "t4", "message": {"role": "developer", "content": "reminder"}},
        ))
        self.assertEqual(factory.events(self.tr), [
            {"at": "t1", "kind": "prompt", "text": "Hi"},
            {"at": "t2", "kind": "say", "text": "Reading"},
            {"at": "t2", "kind": "tool", "text": "read: Reading config"},
            {"at": "t3", "kind": "error", "text": "no such file"},
        ])

    def test_tail_cut_drops_the_partial_line(self):
        last = json.dumps({"type": "user", "timestamp": "t3", "message": {"content": "third"}}) + "\n"
        self.tr.write_text(jsonl(*({"type": "user", "timestamp": t, "message": {"content": t}} for t in ("t1", "t2"))) + last)
        self.assertEqual(factory.events(self.tr, tail_bytes=len(last) + 5), [{"at": "t3", "kind": "prompt", "text": "third"}])
        self.assertEqual([e["at"] for e in factory.events(self.tr, limit=2)], ["t2", "t3"])
        self.assertEqual(factory.events(self.home / "missing.jsonl"), [])


class Mail(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.runtime, self.inbox = self.home / "runtime", self.home / "bridge/inbox"
        self.gov = self.runtime / "mailboxes/governor"
        factory._PARSED.clear()
        self.addCleanup(factory._PARSED.clear)

    def test_parse_frontmatter(self):
        p = self.gov / "m.md"
        p.write_text("---\nfrom: product\nto: governor\nat: 2026-10-04T10:00:00+02:00\n---\n\nFirst para\nline two\n\nSecond\n")
        m = factory._mail_parse(p)
        self.assertEqual(m["meta"], {"from": "product", "to": "governor", "at": "2026-10-04T10:00:00+02:00"})
        self.assertEqual(m["first"], "First para line two")
        self.assertEqual(m["at"], datetime.fromisoformat("2026-10-04T10:00:00+02:00").timestamp())

    def test_parse_bare_from_and_cache(self):
        p = self.gov / "m.md"
        p.write_text("from: drive (tick)\n\nWake up\n")
        os.utime(p, (1000, 1000))
        m = factory._mail_parse(p)
        self.assertEqual((m["meta"], m["first"], m["at"]), ({"from": "drive"}, "Wake up", 1000))
        self.assertIs(factory._mail_parse(p), m)
        p.write_text("from: sweep\n\nChanged\n")
        self.assertEqual(factory._mail_parse(p)["first"], "Changed")
        self.assertIsNone(factory._mail_parse(self.gov / "missing.md"))

    def test_senders(self):
        (self.runtime / f"sessions/{SID}.json").write_text(json.dumps({"role": "build-1948"}))
        mails = {"20261004T100000-drive.md": f"from: {SID}\n\nDrive due\n",
                 "20261004T110000-other.md": f"from: {SID}\n\n[@tech] hand-off\n",
                 "20261004T120000-other.md": f"from: {SID}\n\nplain\n",
                 "20261004T130000-x.md": "from: product\n\nhello\n"}
        for name, text in mails.items():
            (self.gov / name).write_text(text)
        got = {m["name"]: m["from"] for m in factory.mail_log("governor", self.runtime, self.inbox, self.runtime / "sessions")}
        self.assertEqual(got, {"20261004T100000-drive.md": "drive", "20261004T110000-other.md": "tech",
                               "20261004T120000-other.md": "build-1948", "20261004T130000-x.md": "product"})

    def test_mail_text_only_from_the_listing(self):
        (self.gov / "20261004T100000-drive.md").write_text("from: drive\n\nDrive due\n")
        (self.home / "bridge/asks.md").write_text("not a mail")
        got = factory.mail_text("governor", "20261004T100000-drive.md", self.runtime, self.inbox)
        self.assertEqual((got["box"], got["text"]), ("runtime/mailboxes/governor", "from: drive\n\nDrive due\n"))
        for name in ("../../../bridge/asks.md", "missing.md"):
            with self.subTest(name=name):
                self.assertIsNone(factory.mail_text("governor", name, self.runtime, self.inbox))
