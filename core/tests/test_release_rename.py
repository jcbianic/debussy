"""bin/release-rename (improve-2026-10-19-d4): a swap moves every store of
each release under the other's name, GitHub's included (a stub over a real
origin repository); a dry run changes nothing; a running session on either
release or an existing target refuses it; a failed step resumes on rerun.
--number (improve-2026-10-19-d10) gives a provisional release the next free
number of its nature at that instant."""
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from tests.gitfix_b import Template
from tests.support import ROOT, tmp_home

GH = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from urllib.parse import unquote
a = sys.argv[1:]
with open(os.environ["GH_LOG"], "a") as f:
    f.write(json.dumps(a) + "\n")
if os.environ.get("GH_FAIL") and os.environ["GH_FAIL"] in " ".join(a):
    sys.exit("HTTP 502")
sp, origin = os.environ["GH_STATE"], os.environ["GH_ORIGIN"]
st = json.load(open(sp))
def save():
    json.dump(st, open(sp, "w"))
def opt(k):
    return a[a.index(k) + 1] if k in a else None
if a[0] == "api":
    method = opt("-X") or "GET"
    path = next(x for i, x in enumerate(a) if i and not x.startswith("-") and a[i - 1] not in ("-X", "-f"))
    fields = dict(a[i + 1].split("=", 1) for i, x in enumerate(a) if x == "-f")
    if "/milestones?" in path:
        page = re.search(r"[?&]page=(\d+)", path)
        print(json.dumps(st["milestones"] if not page or page[1] == "1" else []))
    elif method == "PATCH" and "/milestones/" in path:
        n = int(path.rsplit("/", 1)[1])
        next(m for m in st["milestones"] if m["number"] == n)["title"] = fields["title"]
        save(); print("{}")
    elif path.endswith("/git/matching-refs/heads/release/"):
        refs = subprocess.run(["git", "-C", origin, "for-each-ref", "--format=%(refname)", "refs/heads/release/"],
                              capture_output=True, text=True, check=True).stdout.split()
        print(json.dumps([{"ref": r} for r in refs]))
    elif method == "POST" and path.endswith("/rename"):
        old, new = unquote(path.split("/branches/")[1].rsplit("/rename", 1)[0]), fields["new_name"]
        subprocess.run(["git", "-C", origin, "branch", "-m", old, new], check=True)
        for p in st["prs"]:
            if p["state"] == "open" and p["base"] == old:
                p["base"] = new
        save(); print("{}")
    else:
        sys.exit(f"unexpected gh {a}")
elif a[:2] == ["pr", "list"]:
    print(json.dumps([{"number": p["number"]} for p in st["prs"]
                      if p["base"] == opt("--base") and p["state"] == opt("--state")]))
elif a[:2] == ["issue", "list"]:
    print("[]")
else:
    sys.exit(f"unexpected gh {a}")
'''
STACK = '#!/bin/sh\necho "$*" >> "$STACK_LOG"\nrm -rf "$GUILDERY_HOME/runtime/stacks/$(echo "$2" | tr . -)"\n'
OLD = 1_700_000_000   # the messages' mtime, which readers sort by


def build(root: Path) -> dict:
    """The tree every test starts from, built once (tests/gitfix_b.py): h/ the home's bin and conf, t/ the
    GitHub side (origin.git, its seed and the product's checkout, gh.json). Returns the branches' commit ids."""
    h, t = root / "h", root / "t"
    shutil.copytree(ROOT / "bin", h / "bin", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "core/src", h / "src", ignore=shutil.ignore_patterns("__pycache__"))   # the guildery package the scripts import
    shutil.copy2(ROOT / "guildery.conf", h / "guildery.conf")
    seed = t / "seed"
    env = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t",
           "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
           "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "gc.auto", "GIT_CONFIG_VALUE_0": "0",   # no detached gc while the template is copied
           "GIT_CONFIG_KEY_1": "maintenance.auto", "GIT_CONFIG_VALUE_1": "false"}

    def git(*args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd, env={**os.environ, **env}, capture_output=True, text=True,
                              check=True).stdout.strip()
    t.mkdir()
    git("init", "-q", "--bare", "-b", "main", str(t / "origin.git"))
    git("clone", "-q", str(t / "origin.git"), str(seed))
    sha = {}
    for br in ("main", "release/1.4.4", "release/1.4.5"):
        git("checkout", "-q", "-B", br, cwd=seed)
        git("commit", "-q", "--allow-empty", "-m", br, cwd=seed)
        git("push", "-q", "origin", br, cwd=seed)
        sha[br] = git("rev-parse", "HEAD", cwd=seed)
    git("clone", "-q", str(t / "origin.git"), str(t / "inklyne"))
    for br in ("release/1.4.4", "release/1.4.5"):
        git("branch", "-q", "--track", br, f"origin/{br}", cwd=t / "inklyne")
    (t / "gh.json").write_text(json.dumps({
        "milestones": [{"number": 41, "title": "1.4.4", "open_issues": 21, "closed_issues": 0},
                       {"number": 42, "title": "1.4.5", "open_issues": 10, "closed_issues": 1}],
        "prs": [{"number": 2664, "base": "release/1.4.5", "state": "open"},
                {"number": 2600, "base": "release/1.4.4", "state": "open"},
                {"number": 2673, "base": "release/1.4.5", "state": "merged"}]}))
    return sha


class ReleaseRename(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tpl = Template(build)
        cls.addClassCleanup(cls.tpl.cleanup)

    def setUp(self):
        self.home = h = tmp_home(self)
        self.tmp = t = Path(tempfile.mkdtemp(prefix="guildery-rename-"))
        self.addCleanup(shutil.rmtree, t, True)
        self.tpl.copy(h, "h")
        self.tpl.copy(t, "t")
        self.sha = dict(self.tpl.meta)
        (h / "bin/stack").write_text(STACK)
        stubs = t / "stubs"
        stubs.mkdir()
        (stubs / "gh").write_text(GH)
        (stubs / "gh").chmod(0o755)
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("GUILDERY_SESSION_ID", "GUILDERY_INSTANCE_CONF", "GH_FAIL")}
        self.env.update(GUILDERY_HOME=str(h), INKLYNE_DIR=str(t / "inklyne"), INKLYNE_REPO="o/r",
                        SECRETS_FILE=str(t / "absent.env"), GUILDERY_CACHE=str(t / "absent/cache"),
                        PATH=f"{stubs}:{os.environ['PATH']}", GH_LOG=str(t / "gh.log"),
                        GH_STATE=str(t / "gh.json"), GH_ORIGIN=str(t / "origin.git"), STACK_LOG=str(t / "stack.log"),
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t",
                        GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        self.files()

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd, env=self.env, capture_output=True, text=True,
                              check=True).stdout.strip()

    def put(self, rel, text, mtime=None):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        if mtime:
            os.utime(p, (mtime, mtime))
        return p

    def files(self):
        self.put("bridge/grills/1.4.5.json", json.dumps(
            {"version": "1.4.5", "questions": [{"id": "q1", "stakes": "high", "question": "Scope of 1.4.5?"}]},
            ensure_ascii=False, indent=1) + "\n")
        self.put("bridge/grills/1.4.5.auto.json", json.dumps({"version": "1.4.5", "answers": []}, indent=1) + "\n")
        self.answer = self.put("bridge/inbox/processed/20261019T160059-director.md",
                               "---\nfrom: director\nto: product\ngrill: 1.4.5\nquestion: q1\nanswer: A\n"
                               "release: 1.4.5\nthread: grill-1.4.5\n---\nGrill de la release 1.4.5 · q1\n", OLD)
        self.put("bridge/inbox/processed/20261018T093613-director.md",
                 "---\nfrom: director\nto: product\nat: 2026-10-18T09:36:13Z\nscope: 1.4.5\nanswer: agree\n"
                 "release: 1.4.5\nthread: scope-1.4.5-20261018-113552\n---\nCadrage de 1.4.5 validé.\n", OLD + 1)
        self.put("bridge/outbox/sent/20261018T113501-governor-release-1.4.4.md",
                 "---\nfrom: governor\nthread: release-1.4.4-20261018-113501\n---\nOn 1.4.4.\n", OLD + 2)
        self.put("bridge/conversations/release-1.4.5-20261019-172312.json", '{"model": "default"}\n')
        self.put("bridge/straighten/1.4.4.sync.json", json.dumps({"version": "1.4.4", "by": "script"}, indent=1) + "\n")
        self.put("runtime/sync/1.4.4.main", self.sha["main"] + "\n")
        self.put("runtime/spawn-queue/20261019T160000-1-build-2664.json", json.dumps(
            {"role": "build-2664", "args": ["--item", "issue-2664", "--release", "release/1.4.5"],
             "prompt": "20261019T160000-1-build-2664.prompt.md"}, indent=2) + "\n")
        self.put("runtime/spawn-queue/20261019T160000-1-build-2664.prompt.md",
                 "- Release branch: release/1.4.5.\n- Not release/1.4.50.\n")
        self.put("operating/release-summaries.json", json.dumps({"_doc": "cache", "releases": {
            "1.4.4": {"text": "four"}, "1.4.5": {"text": "five"}}}, ensure_ascii=False, indent=1) + "\n")
        self.put("operating/release-moves.json", json.dumps({"_doc": "moves", "prs": {"1875": "release/1.5.0"}}) + "\n")
        self.put("bridge/review/grill-1.4.5-q8-volets.png", "png")
        self.put("bridge/review/pr-2664-avant.png", "png")
        for v in ("1.4.4", "1.4.5"):
            self.put(f"runtime/stacks/{v.replace('.', '-')}/env", f"RELEASE={v}\n")
        self.ended = self.put("runtime/sessions/aaaa1111.json", json.dumps(
            {"id": "aaaa1111", "role": "grill-1.4.5", "status": "done", "thread": "grill-1.4.5",
             "scope": {"items": ["grill-1.4.5"], "release": "1.4.5"}, "release": "1.4.5"}, indent=2) + "\n")

    def rename(self, *args, **env):
        return subprocess.run([str(self.home / "bin/release-rename"), *args], env={**self.env, **env},
                              capture_output=True, text=True, timeout=300)

    def gh_writes(self):
        log = self.tmp / "gh.log"
        return [c for c in map(json.loads, log.read_text().splitlines()) if "-X" in c] if log.exists() else []

    def state(self):
        return json.loads((self.tmp / "gh.json").read_text())

    def origin(self, br):
        return subprocess.run(["git", "-C", str(self.tmp / "origin.git"), "rev-parse", "--verify", "-q", br],
                              capture_output=True, text=True).stdout.strip()

    def snapshot(self):
        return {str(p.relative_to(self.home)): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.home.rglob("*")
                if p.is_file() and p.parts[len(self.home.parts)] not in ("bin", "src") and p.suffix != ".lock"}

    def test_swap_moves_every_store_to_the_other_name(self):
        r = self.rename("--swap", "1.4.4", "1.4.5", "--apply")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        h = self.home
        self.assertEqual({m["number"]: m["title"] for m in self.state()["milestones"]}, {41: "1.4.5", 42: "1.4.4"})
        self.assertEqual(self.origin("release/1.4.4"), self.sha["release/1.4.5"])
        self.assertEqual(self.origin("release/1.4.5"), self.sha["release/1.4.4"])
        self.assertEqual(self.origin("release/1.4.4-swap"), "")
        self.assertEqual({p["number"]: p["base"] for p in self.state()["prs"]},
                         {2664: "release/1.4.4", 2600: "release/1.4.5", 2673: "release/1.4.5"})
        ink = self.tmp / "inklyne"
        self.assertEqual(self.git("rev-parse", "release/1.4.4", cwd=ink), self.sha["release/1.4.5"])
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "release/1.4.4@{upstream}", cwd=ink),
                         "origin/release/1.4.4")
        # The grill moved, never copied: 1.4.4's gate now answers as 1.4.5's did, and back.
        self.assertFalse((h / "bridge/grills/1.4.5.json").exists())
        grill = json.loads((h / "bridge/grills/1.4.4.json").read_text())
        self.assertEqual((grill["version"], grill["questions"][0]["question"]), ("1.4.4", "Scope of 1.4.5?"))
        self.assertEqual(json.loads((h / "bridge/grills/1.4.4.auto.json").read_text())["version"], "1.4.4")
        self.assertEqual(json.loads((h / "bridge/straighten/1.4.5.sync.json").read_text())["version"], "1.4.5")
        self.assertTrue((h / "runtime/sync/1.4.5.main").exists())
        self.assertFalse((h / "runtime/sync/1.4.4.main").exists())
        # Header lines renamed, bodies and mtimes kept.
        self.assertEqual(self.answer.read_text(), "---\nfrom: director\nto: product\ngrill: 1.4.4\nquestion: q1\n"
                         "answer: A\nrelease: 1.4.4\nthread: grill-1.4.4\n---\nGrill de la release 1.4.5 · q1\n")
        self.assertEqual(self.answer.stat().st_mtime, OLD)
        self.assertIn("thread: release-1.4.5-20261018-113501\n---\nOn 1.4.4.",
                      (h / "bridge/outbox/sent/20261018T113501-governor-release-1.4.4.md").read_text())
        self.assertTrue((h / "bridge/conversations/release-1.4.4-20261019-172312.json").exists())
        rec = json.loads(self.ended.read_text())
        self.assertEqual((rec["release"], rec["scope"], rec["thread"], rec["role"]),
                         ("1.4.4", {"items": ["grill-1.4.4"], "release": "1.4.4"}, "grill-1.4.4", "grill-1.4.5"))
        q = h / "runtime/spawn-queue/20261019T160000-1-build-2664"
        self.assertEqual(json.loads(q.with_suffix(".json").read_text())["args"],
                         ["--item", "issue-2664", "--release", "release/1.4.4"])
        self.assertEqual(Path(f"{q}.prompt.md").read_text(), "- Release branch: release/1.4.4.\n- Not release/1.4.50.\n")
        self.assertEqual(json.loads((h / "operating/release-summaries.json").read_text())["releases"],
                         {"1.4.5": {"text": "four"}, "1.4.4": {"text": "five"}})
        # #2673 keeps its recorded base release/1.4.5 on GitHub: filed under 1.4.4, where its work went.
        self.assertEqual(json.loads((h / "operating/release-moves.json").read_text())["prs"],
                         {"1875": "release/1.5.0", "2673": "release/1.4.4"})
        self.assertTrue((h / "bridge/review/grill-1.4.4-q8-volets.png").exists())
        self.assertTrue((h / "bridge/review/pr-2664-avant.png").exists())
        self.assertEqual((self.tmp / "stack.log").read_text(), "rm 1.4.4\nrm 1.4.5\n")
        self.assertEqual([p for p in h.rglob("*1.4.4-swap*")], [])
        ev = [json.loads(l) for f in (h / "memory/log/events").glob("*.jsonl") for l in f.read_text().splitlines()]
        self.assertEqual([(e["kind"], e["ok"], e["left"], e["diffs"], e["gates"]) for e in ev],
                         [("release.rename", True, [], [], {"1.4.5": 1, "1.4.4": 0})])
        with tarfile.open(h / "runtime/rename-1.4.4-1.4.5-swap/backup.tgz") as tar:
            self.assertIn("grill: 1.4.5", tar.extractfile("bridge/inbox/processed/20261019T160059-director.md")
                          .read().decode())

    def test_a_dry_run_changes_nothing(self):
        before = self.snapshot()
        r = self.rename("--swap", "1.4.4", "1.4.5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("milestone #42 « 1.4.5 » → « 1.4.4 »", r.stdout)
        self.assertIn("bridge/inbox/processed/20261019T160059-director.md: grill 1.4.5 → 1.4.4", r.stdout)
        self.assertEqual((self.snapshot(), self.gh_writes()), (before, []))
        self.assertEqual(self.origin("release/1.4.5"), self.sha["release/1.4.5"])

    def test_a_running_session_on_either_release_refuses_it_by_name(self):
        self.put("runtime/sessions/bbbb2222.json", json.dumps(
            {"id": "bbbb2222", "role": "dept-design", "status": "running", "pid": 999999, "scope": {}}))
        self.put("runtime/sessions/bbbb2222.prompt.md", "Prototype for v1.4.4 q7.\n")
        before = self.snapshot()
        r = self.rename("--swap", "1.4.4", "1.4.5", "--apply")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("session bbbb2222 dept-design running on 1.4.4 (prompt)", r.stderr)
        self.assertEqual((self.snapshot(), self.gh_writes()), (before, []))

    def test_a_rename_onto_an_existing_release_is_refused(self):
        r = self.rename("1.4.4", "1.4.5", "--apply")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("1.4.5 already exists: milestone; branch; local; messages; queue; stack; files <v>.auto.json, "
                      "<v>.json, release-<v>-20261019-172312.json; keyed operating/release-summaries.json; "
                      "media grill-<v>-q8-volets.png", r.stderr)
        self.assertEqual(self.gh_writes(), [])

    def test_a_failed_step_stops_and_a_rerun_resumes(self):
        r = self.rename("1.4.5", "1.4.6", "--apply", GH_FAIL="/rename")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("step failed, pass 1 (1.4.5 → 1.4.6), github branch release/1.4.5 → release/1.4.6", r.stderr)
        self.assertEqual(self.state()["milestones"][1]["title"], "1.4.6")
        self.assertTrue((self.home / "bridge/grills/1.4.5.json").exists())
        r = self.rename("1.4.5", "1.4.6", "--apply")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([c[3] for c in self.gh_writes()], ["repos/o/r/milestones/42", "repos/o/r/branches/release%2F1.4.5/rename",
                                                            "repos/o/r/branches/release%2F1.4.5/rename"])
        self.assertEqual(self.origin("release/1.4.6"), self.sha["release/1.4.5"])
        self.assertEqual(json.loads((self.home / "bridge/grills/1.4.6.json").read_text())["version"], "1.4.6")
        self.assertIn("check: nothing left under the old name", r.stdout)

    def provisional(self, *names):
        """Releases launched under a provisional name: a branch on origin, a milestone."""
        seed, st = self.tmp / "seed", self.state()
        for i, v in enumerate(names):
            self.git("checkout", "-q", "-B", f"release/{v}", "main", cwd=seed)
            self.git("commit", "-q", "--allow-empty", "-m", v, cwd=seed)
            self.git("push", "-q", "origin", f"release/{v}", cwd=seed)
            self.sha[f"release/{v}"] = self.git("rev-parse", "HEAD", cwd=seed)
            st["milestones"].append({"number": 50 + i, "title": v, "open_issues": 3, "closed_issues": 0})
        (self.tmp / "gh.json").write_text(json.dumps(st))

    def test_number_gives_each_nature_the_next_free_number_at_that_instant(self):
        self.put("bridge/archives/1.4.3.release.json", "{}\n")   # the line shipped last: 1.4
        self.provisional("patch-banniere", "patch-volets", "mineure-export", "majeure-refonte")
        st = self.state()   # 1.5.0 planned (release-moves.json files #1875 under it): the highest number known
        st["milestones"].append({"number": 45, "title": "1.5.0", "open_issues": 0, "closed_issues": 2})
        (self.tmp / "gh.json").write_text(json.dumps(st))
        self.put("bridge/grills/patch-banniere.json", json.dumps({"version": "patch-banniere", "questions": []}) + "\n")
        msg = self.put("bridge/inbox/processed/20261020T090000-director.md",
                       "---\nfrom: director\nscope: patch-banniere\nthread: scope-patch-banniere\n---\nOK.\n", OLD)
        before = self.snapshot()
        r = self.rename("--number", "patch-banniere")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("number patch-banniere → 1.4.6 (the next free patch now), dry run", r.stdout)
        self.assertEqual((self.snapshot(), self.gh_writes()), (before, []))
        # 1.4.4 and 1.4.5 are taken on the 1.4 line, 1.5.0 above it; each number taken counts for the next one.
        for v, want in (("patch-banniere", "1.4.6"), ("patch-volets", "1.4.7"),
                        ("mineure-export", "1.6.0"), ("majeure-refonte", "2.0.0")):
            r = self.rename("--number", v, "--apply")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("check: nothing left under the old name", r.stdout)
            self.assertEqual(self.origin(f"release/{want}"), self.sha[f"release/{v}"])
            self.assertEqual(self.origin(f"release/{v}"), "")
        self.assertEqual({m["number"]: m["title"] for m in self.state()["milestones"] if m["number"] >= 50},
                         {50: "1.4.6", 51: "1.4.7", 52: "1.6.0", 53: "2.0.0"})
        self.assertEqual(json.loads((self.home / "bridge/grills/1.4.6.json").read_text())["version"], "1.4.6")
        self.assertIn("scope: 1.4.6\nthread: scope-1.4.6\n", msg.read_text())
        ev = [json.loads(l) for f in (self.home / "memory/log/events").glob("*.jsonl") for l in f.read_text().splitlines()]
        self.assertEqual([(e["mode"], e["from"], e["to"], e["ok"]) for e in ev],
                         [("number", "patch-banniere", "1.4.6", True), ("number", "patch-volets", "1.4.7", True),
                          ("number", "mineure-export", "1.6.0", True), ("number", "majeure-refonte", "2.0.0", True)])

    def test_a_provisional_target_or_a_number_to_number_is_refused(self):
        self.provisional("patch-banniere")
        for args, why in ((("1.4.4", "patch-banniere"), "<to> a version x.y.z"),
                          (("--number", "1.4.4"), "--number takes a provisional name"),
                          (("--swap", "patch-banniere", "1.4.4"), "two distinct versions x.y.z")):
            with self.subTest(args=args):
                r = self.rename(*args, "--apply")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(why, r.stderr)
        self.assertEqual(self.gh_writes(), [])


if __name__ == "__main__":
    unittest.main()
