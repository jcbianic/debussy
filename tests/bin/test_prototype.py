"""bin/prototype (proposal 2026-11-03-d12, lot 1): the cadrage's prototyping workshop. On an
issue or a subject of release <x.y.z>, a throwaway worktree on prototype/<v>-<key>, cut from
origin/release/<x.y.z> (fetched, never cut nor pushed), its pushRemote a remote that doesn't
exist; impeccable's skill installed there by npx when missing (pinned, telemetry off, no
hooks), its absence said in the prompt, which then falls back on the written principles of
operating/prompts/prototype.md; a Product session `prototype-<v>-<key>` (a chantier) started
from it with that prompt. A later run is a new round on the same branch; `rm` drops the worktree
and keeps the branch. A throwaway bare origin stands in for the product's remote, a `git`
wrapper records every call (no push of any kind), a fake claude keeps its stdin (the prompt) and
a fake npx stands in for the registry."""
import json
import os
import shutil
import subprocess
import time
import unittest
from pathlib import Path

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm

CLAUDE = r'''#!/bin/bash
printf '%s\n' "$@" > "$FAKE_DIR/local.args"; cat > "$FAKE_DIR/local.stdin"
exit 0
'''
GIT = r'''#!/bin/bash
printf '%s\n' "$*" >> "$FAKE_DIR/git.calls"
exec "$REAL_GIT" "$@"
'''
# npx impeccable@V install … --scope=project: the skill in the cwd's .claude, as the real one does.
NPX = r'''#!/bin/bash
printf '%s | %s\n' "$*" "$PWD" >> "$FAKE_DIR/npx.calls"
[ -z "${FAKE_NPX_FAIL:-}" ] || { echo "npm error network request to https://registry.npmjs.org failed"; exit 1; }
case " $* " in *" install "*)
  mkdir -p .claude/skills/impeccable
  printf -- '---\nname: impeccable\nversion: 4.8.0\n---\n' > .claude/skills/impeccable/SKILL.md ;;
esac
exit 0
'''
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


class Prototype(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        self.fake = h / "fake"
        self.fake.mkdir()
        self.path = farm(h / "path", {"omp", "curl", "gh", "claude", "git", "npx"})
        for name, body in (("claude", CLAUDE), ("git", GIT), ("npx", NPX)):
            (self.path / name).write_text(body)
            (self.path / name).chmod(0o755)
        (h / "operating/prompts").mkdir(parents=True)
        (h / "operating/prompts/prototype.md").write_text((ROOT / "operating/prompts/prototype.md").read_text())
        self.origin, self.inklyne = h / "origin.git", h / "inklyne"
        self.git(h, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(h, "clone", "-q", str(self.origin), str(self.inklyne))
        (self.inklyne / "README").write_text("product\n")
        self.git(self.inklyne, "add", "README")
        self.git(self.inklyne, "commit", "-qm", "init")
        self.git(self.inklyne, "push", "-q", "origin", "main")
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("GUILDERY_INSTANCE", "GUILDERY_INSTANCE_CONF", "DELIVERY_BASE", "INSTANCE_DIR",
                                 "GUILDERY_SESSION_ID", "PROTOTYPE_IMPECCABLE", "IMPECCABLE_VERSION")}
        load_conf = h / "load.conf"   # the host's load never holds the spawn here
        load_conf.write_text('DRIVE_LOAD_PER_CORE_MAX="100000"\nDRIVE_CPU_WAIT_MAX="100"\n')
        self.env.update(GUILDERY_HOME=str(h), SECRETS_FILE=str(h / "no-secrets.env"), GUILDERY_CACHE=str(h / "cache"),
                        CLAUDE_CREDENTIALS=str(h / "none.json"), PI_CODING_AGENT_DIR=str(h / "omp"),
                        CLAUDE_CONFIG_DIR=str(h / "claude"), TZ="UTC", PATH=str(self.path),
                        INKLYNE_DIR=str(self.inklyne), INKLYNE_REPO="o/product", FAKE_DIR=str(self.fake),
                        REAL_GIT=shutil.which("git"), GUILDERY_INSTANCE_CONF=str(load_conf), **GIT_ENV)

    def git(self, cwd: Path, *args) -> str:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True,
                              env={**os.environ, **GIT_ENV}).stdout.strip()

    def push_branch(self, name: str) -> str:
        """A branch of the product's origin, made outside the logged git."""
        self.git(self.inklyne, "checkout", "-q", "-b", name, "main")
        (self.inklyne / "release.txt").write_text(name)
        self.git(self.inklyne, "add", ".")
        self.git(self.inklyne, "commit", "-qm", name)
        self.git(self.inklyne, "push", "-q", "origin", name)
        sha = self.git(self.inklyne, "rev-parse", "HEAD")
        self.git(self.inklyne, "checkout", "-q", "main")
        self.git(self.inklyne, "branch", "-q", "-D", name)
        return sha

    def proto(self, *argv, **env):
        (self.fake / "local.stdin").unlink(missing_ok=True)
        return subprocess.run([str(ROOT / "bin/prototype"), *argv, "--force-unknown"], capture_output=True, text=True,
                              env={**self.env, **env}, timeout=60)

    def calls(self, name="git.calls") -> list:
        f = self.fake / name
        return f.read_text().splitlines() if f.exists() else []

    def prompt(self) -> str:
        """The prompt the fake claude read, once its file stops growing (the session runs detached)."""
        f, last = self.fake / "local.stdin", None
        for _ in range(200):
            now = f.read_text() if f.exists() else None
            if now and "## This run" in now and now == last:
                return now
            last = now
            time.sleep(0.05)
        self.fail(f"no prompt read: {last!r}")

    def record(self, sid: str) -> dict:
        return json.loads((self.home / "runtime/sessions" / f"{sid}.json").read_text())

    def no_push(self):
        self.assertFalse([c for c in self.calls() if " push" in f" {c}"], self.calls())

    def test_issue_cuts_a_throwaway_branch_installs_impeccable_and_starts_product(self):
        sha = self.push_branch("release/1.5.1")
        r = self.proto("1.5.1", "#1987")
        self.assertEqual(r.returncode, 0, r.stderr)
        wt = self.inklyne / ".claude/worktrees/prototype/1.5.1-issue-1987"
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), sha)   # cut from origin/release/1.5.1
        self.assertEqual(self.git(wt, "rev-parse", "--abbrev-ref", "HEAD"), "prototype/1.5.1-issue-1987")
        self.assertEqual(self.git(self.inklyne, "config", "branch.prototype/1.5.1-issue-1987.pushRemote"), "no-push")
        self.no_push()
        self.assertEqual(self.git(self.origin, "branch", "--list", "prototype/*"), "")   # never on origin
        # impeccable: pinned, telemetry off, installed in the worktree for Claude Code, no hooks.
        npx = self.calls("npx.calls")
        self.assertEqual(npx, [f"-y impeccable@4.8.0 telemetry off | {wt}",
                               f"-y impeccable@4.8.0 install -y --providers=claude --scope=project --no-hooks | {wt}"])
        self.assertTrue((wt / ".claude/skills/impeccable/SKILL.md").is_file())
        # Product's session, from the worktree, scoped to the issue and the release: a chantier.
        sid = r.stdout.strip().splitlines()[-1]
        rec = self.record(sid)
        self.assertEqual(rec["role"], "prototype-1.5.1-issue-1987")
        self.assertEqual(rec["scope"], {"items": ["issue-1987"], "release": "1.5.1", "dept": "product"})
        self.assertTrue(rec["worker"])
        self.assertEqual(Path(rec["cwd"]).resolve(), wt.resolve())
        p = self.prompt()
        self.assertTrue(p.startswith("Prototype inklyne #1987 for the cadrage of release/1.5.1\n"))
        self.assertIn("You are **Product's prototypeur**", p)   # operating/prompts/prototype.md
        self.assertIn("- Impeccable: installed, v4.8.0 (.claude/skills/impeccable)", p)
        self.assertIn("bridge/review/issue-1987-proto-<K>-<slug>.png", p)
        self.assertIn(f"- Manifest: `{self.home}/bridge/review/prototype-1.5.1-issue-1987.json`", p)
        self.assertIn("- Round: the first", p)
        self.assertIn("`gh issue view 1987 -R o/product --comments`", p)

    def test_subject_without_impeccable_falls_back_and_carries_the_note(self):
        self.push_branch("release/1.5.1")
        r = self.proto("release/1.5.1", "Barre d'outils de l'éditeur", "--note", "plus dense sur mobile",
                       FAKE_NPX_FAIL="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        wt = self.inklyne / ".claude/worktrees/prototype/1.5.1-barre-d-outils-de-l-editeur"
        self.assertTrue(wt.is_dir())
        self.assertIn("impeccable: unavailable (install failed: npm error network request", r.stderr)
        rec = self.record(r.stdout.strip().splitlines()[-1])
        self.assertEqual(rec["role"], "prototype-1.5.1-barre-d-outils-de-l-editeur")
        self.assertEqual(rec["scope"], {"release": "1.5.1", "dept": "product"})   # no issue: no item
        p = self.prompt()
        self.assertTrue(p.startswith("Prototype « Barre d'outils de l'éditeur » for the cadrage of release/1.5.1\n"))
        self.assertIn("- Impeccable: unavailable (install failed: npm error network request", p)
        self.assertIn("## Design principles", p)   # the written fallback travels with the prompt
        self.assertIn("bridge/review/prototype-1.5.1-barre-d-outils-de-l-editeur-<K>-<slug>.png", p)
        self.assertIn("- The Director's note for this round: plus dense sur mobile", p)
        self.no_push()

    def test_off_skips_npx(self):
        self.push_branch("release/1.5.1")
        r = self.proto("1.5.1", "12", PROTOTYPE_IMPECCABLE="off")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls("npx.calls"), [])
        self.assertIn("- Impeccable: off (PROTOTYPE_IMPECCABLE=off)", self.prompt())

    def test_no_release_branch_on_origin_refuses_without_cutting_it(self):
        r = self.proto("1.5.1", "1987")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("origin/release/1.5.1 is absent", r.stderr)
        self.no_push()
        self.assertEqual(self.git(self.origin, "branch", "--list", "release/*"), "")
        self.assertFalse((self.inklyne / ".claude/worktrees/prototype").exists())
        self.assertEqual(list((self.home / "runtime/sessions").glob("*.json")), [])

    def test_bad_arguments(self):
        for argv in (("1.5", "1987"), ("1.5.1",), ("1.5.1", "« »")):
            r = self.proto(*argv)
            self.assertEqual(r.returncode, 2, (argv, r.stderr))
        self.assertEqual(list((self.home / "runtime/sessions").glob("*.json")), [])

    def test_delivery_mode_takes_its_base_only(self):
        sha = self.push_branch("staging")
        r = self.proto("1.5.1", "7", DELIVERY_BASE="staging")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("delivery mode (staging)", r.stderr)
        r = self.proto("staging", "7", DELIVERY_BASE="staging")
        self.assertEqual(r.returncode, 0, r.stderr)
        wt = self.inklyne / ".claude/worktrees/prototype/staging-issue-7"
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), sha)
        self.assertEqual(self.record(r.stdout.strip().splitlines()[-1])["scope"],
                         {"items": ["issue-7"], "release": "staging", "dept": "product"})
        self.no_push()

    def test_a_later_run_is_a_new_round_and_rm_keeps_the_branch(self):
        self.push_branch("release/1.5.1")
        self.assertEqual(self.proto("1.5.1", "1987").returncode, 0)
        wt = self.inklyne / ".claude/worktrees/prototype/1.5.1-issue-1987"
        (wt / "VariantA.prototype.vue").write_text("<template>A</template>\n")
        self.git(wt, "add", "VariantA.prototype.vue")
        self.git(wt, "commit", "-qm", "prototype round 1")
        head = self.git(wt, "rev-parse", "HEAD")
        (self.home / "bridge/review").mkdir(parents=True, exist_ok=True)
        (self.home / "bridge/review/prototype-1.5.1-issue-1987.json").write_text('{"round": 1}\n')
        # A chantier: within SPAWN_GAP_S of the first, the next one waits in the spawn queue.
        r = self.proto("1.5.1", "1987")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("runtime/spawn-queue/", r.stderr)
        for q in (self.home / "runtime/spawn-queue").glob("*.json"):
            q.unlink()
        r = self.proto("1.5.1", "1987", "--force", "--note", "B plus aérée")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls("npx.calls")[2:], [])   # the skill is there: not installed again
        p = self.prompt()
        self.assertIn("- Round: a new one", p)
        self.assertIn("- The Director's note for this round: B plus aérée", p)
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), head)
        # rm: other uncommitted work refuses it; impeccable's untracked install doesn't, it goes
        # first; the worktree goes, the branch stays.
        rm = [str(ROOT / "bin/prototype"), "rm", "1.5.1", "1987"]
        (wt / "VariantB.prototype.vue").write_text("<template>B</template>\n")
        r = subprocess.run(rm, capture_output=True, text=True, env=self.env, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue((wt / "VariantB.prototype.vue").is_file())
        (wt / "VariantB.prototype.vue").unlink()
        (wt / ".claude/agents").mkdir()
        (wt / ".claude/agents/impeccable-documenter.md").write_text("agent\n")
        r = subprocess.run(rm, capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(wt.exists())
        self.assertEqual(self.git(self.inklyne, "rev-parse", "prototype/1.5.1-issue-1987"), head)
        # A run after rm takes the branch up again, where it was.
        r = self.proto("1.5.1", "1987", "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), head)
        self.assertIn("- Round: a new one", self.prompt())
        self.no_push()


if __name__ == "__main__":
    unittest.main()
