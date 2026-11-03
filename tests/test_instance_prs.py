"""bin/instance-prs (proposal 2026-10-07-d6): the mother reads the PRs an
instance opens on ENGINE_REPO. A new one is one message to AIOps, once; a card
whose improve-<id> landed closes its PR with the commits; a card the Director
closed closes it with a fixed text, never his note; an instance does nothing.
A throwaway home (the script and guildery.conf in a git repository) runs it
behind a gh shim that logs every call and answers `pr list` from a file: no PR
is ever read, commented or closed on GitHub."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT, ice

GH = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["GH_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
if " ".join(sys.argv[1:3]) in os.environ.get("GH_FAIL", "").split(","):
    sys.exit(1)
if sys.argv[1:3] == ["pr", "list"]:
    print(open(os.environ["GH_PRS"]).read())
"""

PR = {"number": 25, "title": "fix: wake without systemctl", "headRefName": "demo/macos-fixes",
      "url": "https://github.com/owner/engine/pull/25", "createdAt": "2026-10-07T09:28:00Z"}
CARD = "2026-10-07-pr25"


def shape(call: list) -> list:
    """A gh call as `pr <verb> [<number>]`, its flags aside."""
    return call[:2] + [a for a in call[2:3] if a.isdigit()]


@ice
class InstancePrs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        stubs = self.tmp / "stubs"
        stubs.mkdir()
        (stubs / "gh").write_text(GH)
        (stubs / "gh").chmod(0o755)
        self.log, self.prs = self.tmp / "gh.log", self.tmp / "prs.json"
        self.set_prs([PR])
        drop = ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF", "INSTANCE_NAME", "ENGINE_REPO", "GH_FAIL")
        self.env = {k: v for k, v in os.environ.items() if k not in drop}
        self.env.update(PATH=f"{stubs}:{os.environ['PATH']}", GH_LOG=str(self.log), GH_PRS=str(self.prs),
                        PYTHONPATH=str(ROOT / "src"), GUILDERY_CACHE=str(self.tmp / "absent/cache"), SECRETS_FILE=str(self.tmp / "absent.env"),
                        GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid")
        self.home = self.tmp / "home"
        for rel in (*("bin/instance-prs", "guildery.conf"), "bin/lib/pyrun", "bin/lib/python312"): # the launcher and what it runs through
            (self.home / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, self.home / rel)
        self.git("init", "-q", "-b", "main")
        self.repo = subprocess.run(["bash", "-c", f'. "{self.home}/guildery.conf"; printf %s "$ENGINE_REPO"'],
                                   capture_output=True, text=True, env=self.env, check=True).stdout
        self.assertRegex(self.repo, r"^[\w.-]+/[\w.-]+$")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.home), *args], capture_output=True, env=self.env, check=True)

    def set_prs(self, prs: list):
        self.prs.write_text(json.dumps(prs))

    def run_script(self, **env) -> subprocess.CompletedProcess:
        r = subprocess.run([str(self.home / "bin/instance-prs")], capture_output=True, text=True,
                           env={**self.env, **env}, cwd=self.home, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def gh_calls(self) -> list:
        calls = [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        return calls

    def messages(self) -> list:
        return sorted((self.home / "bridge/inbox").glob("*.md")) if (self.home / "bridge/inbox").is_dir() else []

    def events(self) -> list:
        return [json.loads(l) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for l in f.read_text().splitlines()]

    def frame(self, landed: list | None = None, answer: str = ""):
        """The card of PR 25; its improve-<id>'s land.ok with `landed` commits; his `answer` on it with a note."""
        props = self.home / "memory/log/proposals"
        props.mkdir(parents=True, exist_ok=True)
        (props / f"{CARD}.json").write_text(json.dumps(
            {"framed_at": "2026-10-07", "source": "instance", "proposals": [{"id": CARD, "pr": 25, "title": "t"}]}))
        ev = self.home / "memory/log/events"
        ev.mkdir(parents=True, exist_ok=True)
        lines = [{"ts": "2026-10-07T08:00:00+02:00", "kind": "land.ok", "slug": "improve-2026-10-06-d1", "commits": ["0000000"]}]
        if landed:
            lines.append({"ts": "2026-10-07T12:00:00+02:00", "kind": "land.ok", "slug": f"improve-{CARD}", "commits": landed})
        (ev / "2026-10-07.jsonl").write_text("".join(json.dumps(e) + "\n" for e in lines))
        if answer:
            box = self.home / "bridge/inbox/processed"
            box.mkdir(parents=True, exist_ok=True)
            (box / "20261007T130000-director.md").write_text(
                f"---\nfrom: director\nvia: console\nto: governor\nproposal: {CARD}\nanswer: {answer}\n---\n"
                f"**Fermer.** Ne la repropose pas.\n\nNote : la note privée du Director\n")

    def assert_list_only(self, calls: list):
        self.assertEqual([c[:2] for c in calls], [["pr", "list"]])
        c = calls[0]
        self.assertEqual((c[c.index("-R") + 1], c[c.index("--state") + 1], c[c.index("--base") + 1]),
                         (self.repo, "open", "main"))

    def test_a_new_pr_is_one_message_to_ops_once(self):
        self.run_script()
        self.assert_list_only(self.gh_calls())
        [msg] = self.messages()
        head, body = msg.read_text().split("\n---\n", 1)
        meta = dict(l.split(": ", 1) for l in head.splitlines()[1:])
        self.assertEqual({k: meta[k] for k in ("from", "to", "pr", "channel")},
                         {"from": "instance-prs", "to": "ops", "pr": "25", "channel": "console"})
        self.assertRegex(meta["thread"], r"^proposal-\d{4}-\d\d-\d\d-pr25$")
        for part in ("Première revue", PR["url"], PR["headRefName"], PR["title"]):
            self.assertIn(part, body)
        self.assertEqual((self.home / "runtime/instance-prs/25").read_text(), "demo/macos-fixes\n")   # bin/console's instance
        self.assertEqual([{k: e[k] for k in ("kind", "repo", "pr", "branch", "thread")} for e in self.events()],
                         [{"kind": "instance.pr.seen", "repo": self.repo, "pr": 25, "branch": "demo/macos-fixes",
                           "thread": meta["thread"]}])
        # The second pass: the mark holds, no second message nor event.
        self.run_script()
        self.assert_list_only(self.gh_calls())
        self.assertEqual(len(self.messages()), 1)
        self.assertEqual(len(self.events()), 1)

    def test_gh_down_writes_nothing_and_the_next_pass_takes_it(self):
        r = self.run_script(GH_FAIL="pr list")
        self.assertIn("gh pr list", r.stderr)
        self.assertEqual(self.messages(), [])
        self.assertFalse((self.home / "runtime/instance-prs").exists())
        self.gh_calls()
        self.run_script()
        self.assertEqual(len(self.messages()), 1)

    def test_nothing_in_an_instance_or_without_engine_repo(self):
        self.git("remote", "add", "upstream", str(self.tmp / "engine.git"))
        self.run_script()
        self.git("remote", "remove", "upstream")
        (self.home / "instance").mkdir()
        (self.home / "instance/instance.conf").write_text('ENGINE_REPO=""\n')
        self.run_script()
        self.assertEqual(self.gh_calls(), [])
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), [".git", "bin", "guildery.conf", "instance"])

    def test_a_card_waiting_for_its_go_leaves_the_pr_open(self):
        self.frame(answer="later")
        self.run_script()
        self.assert_list_only(self.gh_calls())
        self.assertEqual(self.messages(), [])
        self.assertEqual([e["kind"] for e in self.events()], ["land.ok"])

    def test_an_empty_mark_of_an_open_pr_gets_its_branch(self):
        """A mark written before 2026-10-07-d7 (touch) is filled at the next pass, the card in any state;
        no second message: the mark still means AIOps has it."""
        marks = self.home / "runtime/instance-prs"
        marks.mkdir(parents=True)
        (marks / "25").touch()
        self.run_script()
        self.assertEqual((marks / "25").read_text(), "demo/macos-fixes\n")
        self.assertEqual(self.messages(), [])
        self.assertEqual(self.events(), [])
        self.frame(answer="later")
        (marks / "25").write_text("")
        self.run_script()
        self.assertEqual((marks / "25").read_text(), "demo/macos-fixes\n")

    def test_a_landed_card_closes_its_pr_with_the_commits(self):
        self.frame(landed=["1a2b3c4", "5d6e7f8"], answer="go")
        self.run_script(GH_FAIL="pr close")   # commented, the close fails: the next pass closes it
        calls = self.gh_calls()
        self.assertEqual([shape(c) for c in calls], [["pr", "list"], ["pr", "comment", "25"], ["pr", "close", "25"]])
        comment = calls[1][calls[1].index("--body") + 1]
        self.assertIn("1a2b3c4, 5d6e7f8", comment)
        self.assertIn("prochaine mise à jour depuis l'amont", comment)
        self.assertEqual([e["kind"] for e in self.events()], ["land.ok", "land.ok"])
        self.run_script()
        calls = self.gh_calls()
        self.assertEqual([shape(c) for c in calls], [["pr", "list"], ["pr", "close", "25"]])   # not commented twice
        for c in calls:
            self.assertEqual(c[c.index("-R") + 1], self.repo)
        closed = self.events()[-1]
        self.assertEqual({k: closed[k] for k in ("kind", "repo", "pr", "card", "reason", "commits")},
                         {"kind": "instance.pr.closed", "repo": self.repo, "pr": 25, "card": CARD,
                          "reason": "landed", "commits": ["1a2b3c4", "5d6e7f8"]})
        self.assertEqual(self.messages(), [])

    def test_a_closed_card_closes_its_pr_with_a_fixed_text_never_his_note(self):
        self.frame(answer="close")
        self.run_script()
        calls = self.gh_calls()
        self.assertEqual([shape(c) for c in calls], [["pr", "list"], ["pr", "close", "25"]])
        text = calls[1][calls[1].index("--comment") + 1]
        self.assertIn(CARD, text)
        self.assertNotIn("note privée", text)
        closed = self.events()[-1]
        self.assertEqual({k: closed[k] for k in ("kind", "pr", "card", "reason", "commits")},
                         {"kind": "instance.pr.closed", "pr": 25, "card": CARD, "reason": "closed", "commits": []})

    def test_his_latest_answer_counts(self):
        self.frame(answer="close")
        later = self.home / "bridge/inbox/processed/20261007T140000-director.md"
        later.write_text(f"---\nfrom: director\nproposal: {CARD}\nanswer: go\n---\n**Go.**\n")
        os.utime(later, (2e9, 2e9))
        self.run_script()
        self.assert_list_only(self.gh_calls())


if __name__ == "__main__":
    unittest.main()
