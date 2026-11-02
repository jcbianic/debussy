"""Delivery base and per-instance prompts (the engine's generic side).

DELIVERY_BASE (guildery.conf; empty = off): bin/build takes it as the base, cuts
the worktree from origin/<base>, fetches it and never creates or pushes it (an
absent origin/<base> is an error, no push), runs no grill gate for it; any other
base keeps the rules of before. bin/sweep writes nothing on GitHub in that mode.
prompt_path (guildery.conf for the shell, roster.prompt_path for Python): the
instance's operating/prompts/<name>.md wins over the engine's, else the engine's.
A throwaway bare origin stands in for the product's remote; a `git` wrapper
records every call, so "no push of any kind" is read from its log.
"""
import os
import shutil
import subprocess
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm
import roster

CLAUDE = r'''#!/bin/bash
d=$FAKE_DIR
printf '%s\n' "$@" > "$d/local.args"; cat > "$d/local.stdin"
exit 0
'''
GH = r'''#!/bin/bash
printf '%s\n' "$*" >> "$FAKE_DIR/gh.calls"
exit 0
'''
GIT = r'''#!/bin/bash
printf '%s\n' "$*" >> "$FAKE_DIR/git.calls"
exec "$REAL_GIT" "$@"
'''
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


class Base(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        self.fake = h / "fake"
        self.fake.mkdir()
        real_git = shutil.which("git")
        self.path = farm(h / "path", {"omp", "curl", "gh", "claude", "git"})
        for name, body in (("claude", CLAUDE), ("gh", GH), ("git", GIT)):
            (self.path / name).write_text(body)
            (self.path / name).chmod(0o755)
        (h / "operating/prompts").mkdir(parents=True)
        for p in ("builder.md", "reviewer.md"):
            (h / "operating/prompts" / p).write_text((ROOT / "operating/prompts" / p).read_text())
        (h / "norms").mkdir()
        (h / "norms/L5-quality.md").write_text("# L5\n")
        self.origin, self.inklyne = h / "origin.git", h / "inklyne"
        self.git(h, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(h, "clone", "-q", str(self.origin), str(self.inklyne))
        (self.inklyne / "README").write_text("product\n")
        self.git(self.inklyne, "add", "README")
        self.git(self.inklyne, "commit", "-qm", "init")
        self.git(self.inklyne, "push", "-q", "origin", "main")
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("GUILDERY_INSTANCE", "GUILDERY_INSTANCE_CONF", "DELIVERY_BASE", "INSTANCE_DIR")}
        self.env.update(GUILDERY_HOME=str(h), SECRETS_FILE=str(h / "no-secrets.env"), GUILDERY_CACHE=str(h / "cache"),
                        CLAUDE_CREDENTIALS=str(h / "none.json"), PI_CODING_AGENT_DIR=str(h / "omp"), TZ="UTC",
                        PATH=str(self.path), INKLYNE_DIR=str(self.inklyne), INKLYNE_REPO="o/product",
                        FAKE_DIR=str(self.fake), REAL_GIT=real_git, **GIT_ENV)
        self.env.pop("GUILDERY_SESSION_ID", None)
        # The host's load and CPU wait never hold a build's spawn here (guildery.conf spawn_gate: a loaded machine defers it, exit 3).
        self.load_conf = h / "load.conf"
        self.load_conf.write_text('DRIVE_LOAD_PER_CORE_MAX="100000"\nDRIVE_CPU_WAIT_MAX="100"\n')

    def git(self, cwd: Path, *args) -> str:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True,
                              env={**os.environ, **GIT_ENV}).stdout.strip()

    def push_branch(self, name: str) -> str:
        """A branch of the product's origin, made as its own team would (outside the logged git)."""
        self.git(self.inklyne, "checkout", "-q", "-b", name, "main")
        (self.inklyne / f"{name}.txt").write_text(name)
        self.git(self.inklyne, "add", ".")
        self.git(self.inklyne, "commit", "-qm", name)
        self.git(self.inklyne, "push", "-q", "origin", name)
        sha = self.git(self.inklyne, "rev-parse", "HEAD")
        self.git(self.inklyne, "checkout", "-q", "main")
        return sha

    def build(self, *extra, **env):
        return subprocess.run([str(ROOT / "bin/build"), "7", "7-fix-thing", "frontend-dev", "--force-unknown", *extra],
                              capture_output=True, text=True,
                              env={**self.env, "GUILDERY_INSTANCE_CONF": str(self.load_conf), **env}, timeout=60)

    def calls(self, name="git.calls") -> list:
        f = self.fake / name
        return f.read_text().splitlines() if f.exists() else []

    def prompt(self) -> str:
        for _ in range(100):
            if (self.fake / "local.stdin").exists() and (self.fake / "local.args").exists():
                time.sleep(0.2)
                break
            time.sleep(0.1)
        return (self.fake / "local.args").read_text() + (self.fake / "local.stdin").read_text()


class DeliveryBuild(Base):
    def test_base_set_cuts_from_origin_base_and_never_pushes(self):
        sha = self.push_branch("staging")
        self.fake_calls_reset()
        r = self.build(DELIVERY_BASE="staging")
        self.assertEqual(r.returncode, 0, r.stderr)
        wt = self.inklyne / ".claude/worktrees/7-fix-thing"
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), sha)           # cut from origin/staging
        self.assertEqual(self.git(wt, "rev-parse", "--abbrev-ref", "HEAD"), "7-fix-thing")   # work branch named as before
        calls = self.calls()
        self.assertIn("fetch -q origin staging", " ".join(calls))
        self.assertFalse([c for c in calls if " push" in f" {c}"], calls)     # no push of any kind
        self.assertNotIn("fetch -q origin main", calls)                       # main is not needed here
        self.assertEqual(list((self.home / "bridge/grills").glob("*")), [], "no grill")
        self.assertIn("Delivery base: `staging`", self.prompt())

    def fake_calls_reset(self):
        (self.fake / "git.calls").unlink(missing_ok=True)

    def test_base_absent_is_an_error_without_push(self):
        r = self.build(DELIVERY_BASE="staging")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("origin/staging is absent", r.stderr)
        self.assertFalse([c for c in self.calls() if " push" in f" {c}"])
        self.assertEqual(self.git(self.origin, "branch", "--list", "staging"), "")
        self.assertFalse((self.inklyne / ".claude/worktrees/7-fix-thing").exists())

    def test_explicit_release_equal_to_base_is_taken_as_is(self):
        sha = self.push_branch("staging")
        r = self.build("--release", "staging", DELIVERY_BASE="staging")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git(self.inklyne / ".claude/worktrees/7-fix-thing", "rev-parse", "HEAD"), sha)

    def test_other_bases_are_refused_in_delivery_mode_without_any_push(self):
        # In delivery mode the release train's path (cut release/* or auto/* from origin/main and
        # push it to the product's repository) is closed: a stale release name must never reach it.
        for rel in ("1.0.0", "release/1.0.0", "auto/2026-10-26"):
            self.fake_calls_reset()
            r = self.build("--release", rel, DELIVERY_BASE="staging")
            self.assertEqual(r.returncode, 2, (rel, r.stderr))
            self.assertIn("delivery mode (staging): refusing", r.stderr)
            self.assertFalse([c for c in self.calls() if " push" in f" {c}"], (rel, self.calls()))
            self.assertEqual(self.git(self.origin, "branch", "--list", "release/*", "auto/*"), "", rel)
            self.assertFalse((self.inklyne / ".claude/worktrees/7-fix-thing").exists(), rel)

    def test_base_not_set_behaves_as_before(self):
        r = self.build("--release", "auto/2026-10-26")
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = " ".join(self.calls())
        self.assertIn("fetch -q origin main", calls)
        self.assertIn("push -q origin origin/main:refs/heads/auto/2026-10-26", calls)
        self.assertEqual(self.git(self.origin, "rev-parse", "refs/heads/auto/2026-10-26"),
                         self.git(self.origin, "rev-parse", "refs/heads/main"))
        self.assertNotIn("Delivery base", self.prompt())
        self.fake_calls_reset()
        r = self.build()    # RELEASE_BRANCH, the grill gate first, as ever
        self.assertEqual(r.returncode, 4, r.stderr)


class DeliverySweep(Base):
    def sweep(self, **env):
        (self.home / "runtime/logs").mkdir(parents=True, exist_ok=True)
        return subprocess.run([str(ROOT / "bin/sweep")], capture_output=True, text=True,
                              env={**self.env, **env}, timeout=60)

    def test_delivery_mode_writes_nothing_on_github(self):
        r = self.sweep(DELIVERY_BASE="staging")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("delivery mode: sweep skipped", r.stdout)
        self.assertEqual(self.calls("gh.calls"), [])
        self.assertFalse((self.home / "runtime/sweep.last").exists())

    def test_without_delivery_base_sweep_runs_as_before(self):
        self.sweep()
        self.assertTrue((self.home / "runtime/sweep.last").exists())   # the pass started (its stamp)
        self.assertTrue(self.calls("gh.calls"))                         # and looked at GitHub


class PromptPath(Base):
    def conf_prompt(self, name, **env):
        script = f'. "{ROOT}/guildery.conf" || exit $?; prompt_path {name}'
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env={**self.env, **env})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def instance(self, name="builder"):
        d = self.home / "instances/acme/operating/prompts"
        d.mkdir(parents=True)
        (self.home / "instances/acme/instance.conf").write_text('INKLYNE_REPO="o/acme"\n')
        (d / f"{name}.md").write_text("# instance's own builder, marker-override\n")
        return d / f"{name}.md"

    def test_no_override_is_the_engines(self):
        engine = self.home / "operating/prompts/builder.md"
        self.assertEqual(self.conf_prompt("builder"), str(engine))
        (self.home / "instances/acme").mkdir(parents=True)
        (self.home / "instances/acme/instance.conf").write_text("")
        self.assertEqual(self.conf_prompt("builder", GUILDERY_INSTANCE="acme"), str(engine))   # an instance without that prompt
        with mock.patch.dict(os.environ, {"INSTANCE_DIR": ""}):
            self.assertEqual(roster.prompt_path(self.home, "builder"), engine)
        self.assertEqual(roster.prompt_path(self.home, "unknown"), self.home / "operating/prompts/unknown.md")

    def test_override_wins_in_shell_and_python(self):
        own = self.instance()
        self.assertEqual(self.conf_prompt("builder", GUILDERY_INSTANCE="acme"), str(own))
        self.assertEqual(self.conf_prompt("reviewer", GUILDERY_INSTANCE="acme"), str(self.home / "operating/prompts/reviewer.md"))
        with mock.patch.dict(os.environ, {"INSTANCE_DIR": str(self.home / "instances/acme")}):
            self.assertEqual(roster.prompt_path(self.home, "builder"), own)
            self.assertEqual(roster.prompt_path(self.home, "reviewer"), self.home / "operating/prompts/reviewer.md")
        with mock.patch.dict(os.environ, {"INSTANCE_DIR": ""}):   # legacy instance/ folder, as roster_path
            (self.home / "instance").mkdir()
            (self.home / "instance/instance.conf").write_text("")
            self.assertEqual(roster.prompt_path(self.home, "builder"), self.home / "operating/prompts/builder.md")

    def test_build_prompt_follows_the_override(self):
        self.instance()
        r = self.build("--release", "auto/2026-10-26", GUILDERY_INSTANCE="acme")
        self.assertEqual(r.returncode, 0, r.stderr)
        p = self.prompt()
        self.assertIn("marker-override", p)

    def test_build_prompt_without_override_is_the_engines(self):
        r = self.build("--release", "auto/2026-10-26")
        self.assertEqual(r.returncode, 0, r.stderr)
        p = self.prompt()
        engine = (self.home / "operating/prompts/builder.md").read_text()
        self.assertIn(engine.strip().splitlines()[0], p)
        self.assertIn(engine[:2000], p)


class InstancePrompts(unittest.TestCase):
    """The Mauricio instance's builder and reviewer: the delivery process, the bans in so many words, no other product."""
    DIR = ROOT / "instances/mauricio/operating/prompts"

    def test_both_exist_and_are_neutral(self):
        for name in ("builder.md", "reviewer.md"):
            text = (self.DIR / name).read_text()
            low = text.lower()
            for word in ("inklyne", "yarn", "make ci", "milestone", "grill", "bin/verify request"):
                self.assertNotIn(word, low.replace("no `bin/verify`", ""), f"{name}: {word}")

    def test_builder_process_and_bans(self):
        text = (self.DIR / "builder.md").read_text()
        for needle in ("AWAITING-VERDICT", ".scopes/scope-<branch>.md", "`scope` skill", "`review-and-fix`", "`/commit`",
                       "`create-pr`", "rebasing", "never a merge commit", "uv run ruff check && uv run pytest",
                       "npm run lint && npm run stylelint && npm test", "`git push` to `staging` or to `main`",
                       "`gh pr merge`, with or without `--admin`", "Promoting `staging` to `main`", "`render`, `gcloud` or `bq`",
                       "Any write outside your work branch", ".github/", "render.yaml", "backend/alembic/", "Stripe",
                       "Never work on, or branch from, `main`", "<!-- guildery -->"):
            self.assertIn(needle, text)

    def test_reviewer_keeps_the_contract(self):
        text = (self.DIR / "reviewer.md").read_text()
        for needle in ("`Guildery review`", "<!-- guildery -->", "ready for Director", "needs fixes", "blocked by base",
                       "gh pr checks", "`gh pr merge` (with or without `--admin`)", "`git push` of any kind"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
