"""Step 2d deliver: a validated, ready card of a wired product context has its branch pushed ONCE to origin and a DRAFT PR opened to the
context's pr_target by the engine; runtime/cards/<id>.pr.json is written before the POST. The Beat fixture of test_heartbeat; the product's
origin is a temp bare repository, GitHub a fake (nothing leaves the machine)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github import GithubError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from tests.guildery import test_heartbeat as hb  # noqa: E402

CID = "2026-11-06-d1"
BRANCH = f"{CID}-g2-editeur"
TARGET = "release/1.3.10"
URL = "https://github.com/o/inklyne/pull/42"


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


class Github(FakeGithub):
    """The fake with an answer to the PR creation (and a switch to make it fail)."""
    down = False

    def api(self, path, *, paginate=False, method="GET", fields=None):
        if method == "POST" and self.down:
            self.calls.append(("api", path, method, fields))
            raise GithubError("gh api: HTTP 502")
        super().api(path, paginate=paginate, method=method, fields=fields)
        return {"html_url": URL, "number": 42} if method == "POST" else {}


class Deliver(hb.Beat):
    def setUp(self):
        super().setUp()
        base = Path(tempfile.mkdtemp(prefix="deliver-")).resolve()
        self.addCleanup(shutil.rmtree, base, True)
        self.origin, self.ink = base / "origin.git", base / "inklyne"
        git(base, "init", "-q", "--bare", str(self.origin))
        seed = base / "seed"
        git(base, "init", "-q", "-b", "main", str(seed))
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            git(seed, "config", k, v)
        (seed / "f").write_text("1")
        git(seed, "add", "f")
        git(seed, "commit", "-q", "-m", "one")
        git(seed, "remote", "add", "origin", str(self.origin))
        git(seed, "push", "-q", "origin", f"main:{TARGET}", "main:main")
        git(base, "clone", "-q", str(self.origin), str(self.ink))
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            git(self.ink, "config", k, v)
        git(self.ink, "checkout", "-q", "-b", BRANCH, f"origin/{TARGET}")
        (self.ink / "g").write_text("2")
        git(self.ink, "add", "g")
        git(self.ink, "commit", "-q", "-m", "the work")
        git(self.ink, "checkout", "-q", TARGET)
        self.tip = git(self.ink, "rev-parse", BRANCH)
        self.put("contexts/inklyne.json", {"id": "inklyne", "status": "wired", "repo": {"github": "o/inklyne"},
                                          "branches": {"pr_target": TARGET, "tag": "g2"}, "never": ["git push"]})
        self.gh = Github("o/inklyne")
        self.n = 0

    def beat(self, *, empty_dir=False, **kw):
        conf = f'INSTANCE_DIR="{self.home}"\nINKLYNE_DIR="{"" if empty_dir else self.ink}"\n'
        h = super().beat(conf=conf, **kw)
        h._ports.cards = CardJournal(self.home, self.store, self.svc._settings, self.git_, clock=lambda: self.now)
        h._ports.github = self.gh
        h._ports.inklyne = Git(self.ink)
        return h

    def line(self, kind, sender="orchestrator", **f):
        self.n += 1
        at = (self.now + timedelta(seconds=self.n)).isoformat(timespec="seconds")
        p = self.home / f"memory/log/cards/{CID}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"at": at, "from": sender, "kind": kind, **f}) + "\n")

    def card(self, *, context="inklyne", validated=True, ready=True, branch=BRANCH):
        self.line("armed", "engine", mode="orchestrated", idea="Le mode plein écran", context=context)
        self.line("frame", file="f", title="Éditeur plein écran", questions=[])
        self.line("answer", "director", verdict="go")
        self.line("build", worktree=f"{self.ink}/.worktrees/{branch}", branch=branch)
        if validated:
            self.line("ask", id="q1", text="ok ?", options=[{"id": "a", "label": "Oui"}, {"id": "b", "label": "Non"}],
                      recommendation={"option": "a", "why": "x"}, validate=True)
        if ready:
            self.line("ready")
        if validated:
            self.line("answer", "director", verdict="validate")

    def deliver(self, **kw):
        h = self.beat(**kw)
        h.step("deliver")
        return h

    def pr_json(self):
        return json.loads((self.home / f"runtime/cards/{CID}.pr.json").read_text())

    def on_origin(self):
        return git(self.origin, "for-each-ref", "--format=%(refname:short)", "refs/heads/")

    def posts(self):
        return [c for c in self.gh.calls if c[0] == "api" and c[2] == "POST"]

    def events(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
        return [e for e in out if e["kind"] == "card.pr"]


class Delivery(Deliver):
    def test_a_validated_ready_card_is_pushed_once_and_a_draft_pr_opened_to_the_target(self):
        self.card()
        self.session("r1", f"card-{CID}", "", self.now - timedelta(minutes=5), status="running")
        self.deliver()
        self.assertEqual(git(self.origin, "rev-parse", f"refs/heads/{BRANCH}"), self.tip)
        self.assertEqual(sorted(self.on_origin().split()), sorted(["main", TARGET, BRANCH]))   # never a release/* of ours
        [(_, path, method, fields)] = self.posts()
        self.assertEqual((path, method), ("repos/o/inklyne/pulls", "POST"))
        self.assertIs(fields["draft"], True)
        self.assertEqual((fields["head"], fields["base"]), (BRANCH, TARGET))
        self.assertIn("Éditeur plein écran", fields["title"])
        self.assertIn(CID, fields["body"])
        self.assertEqual(self.pr_json()["pushed"], True)
        self.assertEqual(self.pr_json()["url"], URL)
        [m] = sorted((self.home / "runtime/tell/r1").glob("*.md"))
        self.assertIn(URL, m.read_text())
        self.assertTrue(m.read_text().startswith("---\nfrom: engine\n"))
        [e] = self.events()
        self.assertEqual((e["card"], e["url"], e["branch"], e["base"]), (CID, URL, BRANCH, TARGET))

    def test_a_second_pass_does_nothing(self):
        self.card()
        self.deliver()
        self.deliver()
        self.assertEqual(len(self.posts()), 1)
        self.assertEqual(len(self.events()), 1)

    def test_nothing_is_ever_merged(self):
        self.card()
        self.deliver()
        self.assertEqual(self.gh.merged, [])
        self.assertEqual([c for c in self.gh.calls if c[0] == "merge"], [])


class Refusals(Deliver):
    def test_a_branch_already_on_origin_with_no_record_is_not_pushed_and_said_once(self):
        git(self.ink, "push", "-q", "origin", f"{BRANCH}:{BRANCH}")
        self.card()
        self.deliver()
        self.deliver()
        self.assertEqual(self.posts(), [])
        self.assertEqual(len([l for l in self.log() if l.startswith("deliver:") and "already on origin" in l]), 1)
        self.assertEqual(len(self.events()), 1)
        self.assertEqual(self.events()[0].get("refused"), True)

    def test_not_validated_unwired_self_no_improve_and_dry_do_nothing(self):
        cases = {
            "not validated": dict(card=dict(validated=False)),
            "self card": dict(card=dict(context="")),
            "dry": dict(card={}, beat=dict(dry=True)),
            "empty INKLYNE_DIR": dict(card={}, beat=dict(empty_dir=True)),
            "followup": dict(card={}, beat=dict(followup=True)),
            "NO_IMPROVE": dict(card={}, flag="operating/NO_IMPROVE"),
            "unwired": dict(card={}, ctx=dict(status="declared-not-wired")),
            "not ready": dict(card=dict(ready=False)),
        }
        for name, c in cases.items():
            with self.subTest(name):
                (self.home / f"memory/log/cards/{CID}.jsonl").unlink(missing_ok=True)
                self.put("contexts/inklyne.json", {"id": "inklyne", "status": "wired", "repo": {"github": "o/inklyne"},
                                                  "branches": {"pr_target": TARGET, "tag": "g2"}} | c.get("ctx", {}))
                if "flag" in c:
                    self.put(c["flag"], "pause\n")
                self.card(**c["card"])
                self.deliver(**c.get("beat", {}))
                self.assertEqual((self.posts(), self.on_origin().split()), ([], ["main", TARGET]))
                self.assertFalse((self.home / f"runtime/cards/{CID}.pr.json").exists())
                if "flag" in c:
                    (self.home / c["flag"]).unlink()

    def test_a_branch_outside_the_card_namespace_is_never_pushed(self):
        git(self.ink, "branch", f"release/x", BRANCH)
        self.card(branch="release/x")
        self.deliver()
        self.assertEqual((self.posts(), self.on_origin().split()), ([], ["main", TARGET]))


class Retry(Deliver):
    def test_a_failed_post_is_retried_alone_without_pushing_again(self):
        self.card()
        self.gh.down = True
        self.deliver()
        self.assertEqual(self.pr_json()["pushed"], True)
        self.assertNotIn("url", self.pr_json())
        self.assertEqual(len(self.posts()), 1)
        git(self.origin, "update-ref", "-d", f"refs/heads/{BRANCH}")   # a second push would bring it back: it must not be tried
        self.gh.down = False
        self.deliver()
        self.assertEqual(len(self.posts()), 2)
        self.assertEqual(self.pr_json()["url"], URL)
        self.assertNotIn(BRANCH, self.on_origin().split())
        self.assertEqual(len(self.events()), 1)


if __name__ == "__main__":
    unittest.main()
