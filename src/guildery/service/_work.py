"""_work: the chantiers' own jobs on a product PR, reached through `PullRequests.chantiers()`.

  review(pr, spawn_opts)   bin/pr-review: one reviewer session on a builder's PR, in its worktree (the worktree follows
                           origin first; a stack floor is marked for the sweep)
  sweep()                  bin/sweep: one pass over the open PRs of every release/* branch, each job once per trigger:
                           the size box, the stalls (a review to start, a builder to relaunch, a carried-over review),
                           the ready ones announced (a draft one promoted), the tidy of milestones and labels, the
                           Director's feedback on GitHub
  build(argv)              bin/build: a worktree on a release branch and a builder session (see `_build.py`)

The marks a pass leaves are files under runtime/ (sweep.last, sweep-flagged/pr<N>.*, pr-size/pr<N>.sha,
review-floor/pr<N>); what it tells the governor is a message in its mailbox, what it did is a line of tick.log and an
event. `bin/pr-review` and `bin/pr-size` stay commands of their own: the sweep runs them, as it always did.
"""
from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.domain import verdict as VD
from guildery.repository.git import Git, GitError
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._pr_config import Config

_TLDR = re.compile(r"(^|\n)[ \t>*_#]*TL;?DR", re.I)
_STATE_LABELS = ("pr:ready-for-review", "pr:in-progress", "pr:planning")
_EQ = re.compile(r"^ *[0-9]+: +[0-9a-f]+ = +[0-9]+: +[0-9a-f]+( |$)")
_TIMELINE = """
query($owner:String!, $name:String!, $pr:Int!) { repository(owner:$owner, name:$name) { pullRequest(number:$pr) {
  timelineItems(itemTypes:[HEAD_REF_FORCE_PUSHED_EVENT, BASE_REF_FORCE_PUSHED_EVENT], last:100) { nodes {
    __typename ... on HeadRefForcePushedEvent { createdAt beforeCommit { oid committedDate } afterCommit { oid } }
    ... on BaseRefForcePushedEvent { beforeCommit { oid } afterCommit { oid } } } } } } }"""
_FEEDBACK = """
query($owner:String!, $name:String!) { repository(owner:$owner, name:$name) {
  pullRequests(states:OPEN, first:100) { nodes { number headRefName baseRefName
    reviews(last:30) { nodes { state submittedAt url body } }
    reviewThreads(last:50) { nodes { isResolved comments(last:20) { nodes { createdAt url path line originalLine body } } } }
    comments(last:50) { nodes { createdAt url body } } } } } }"""


class Chantiers:
    """The jobs. `call(argv) -> exit code` runs a command with the caller's own stdout and stderr (a spawn, the grill);
    `out` / `err` write a line to the caller's stdout / stderr; `run(argv) -> (exit code, stdout + stderr)` runs one and
    keeps what it says; `settings` is guildery.conf of the home."""

    def __init__(self, config: Config, *, github: Github, store: StateStore, shell: Callable, environ: Mapping[str, str],
                 clock: Callable[[], datetime], settings: Settings, call: Callable[[list], int], out: Callable[[str], None],
                 err: Callable[[str], None], run: Callable[[list], "tuple[int, str]"] | None = None):
        """`shell(argv, cwd, env, timeout) -> (exit code, output)` runs a command (the default of `run`, in the home with
        `environ`, 600 s); `clock` stamps tick.log and the sweep's marks."""
        self._s, self._call, self.out, self.err = settings, call, out, err
        self._cfg, self._gh, self._store, self._clock = config, github, store, clock
        self._run = run or (lambda argv: shell(argv, config.home, environ, 600))
        self.bin = self._cfg.home / "bin"
        self.runtime = self._cfg.runtime
        self.worktrees = self._cfg.inklyne / ".claude/worktrees"

    # ------------------------------------------------------------------ shared

    def prompt_path(self, name: str) -> Path:
        """operating/prompts/<name>.md: the instance's own wins over the engine's (guildery.conf's prompt_path)."""
        instance = self._s.get("INSTANCE_DIR")
        if instance and (Path(instance) / "operating/prompts" / f"{name}.md").is_file():
            return Path(instance) / "operating/prompts" / f"{name}.md"
        return Path(self._s.get("GUILDERY_HOME") or self._cfg.state) / "operating/prompts" / f"{name}.md"

    def with_prompt(self, text: str, spawn: Callable[[Path], int]) -> int:
        """`spawn(path)` with `text` in a temporary file, removed after."""
        fd, name = tempfile.mkstemp(prefix="guildery-prompt-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            return spawn(Path(name))
        finally:
            Path(name).unlink(missing_ok=True)

    def log(self, text: str) -> None:
        """One line of tick.log, as `date -Iseconds` stamps it."""
        self._cfg.logs.mkdir(parents=True, exist_ok=True)
        with open(self._cfg.logs / "tick.log", "a", encoding="utf-8") as f:
            f.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} {text}\n")

    def build(self, argv: list) -> int:
        """bin/build (see `_build`)."""
        from guildery.service._build import build
        return build(self, argv)

    # ------------------------------------------------------------------ pr-review

    def review(self, pr: str, spawn_opts: list) -> int:
        """bin/pr-review. 0 started (the session id on stdout); 1 no worktree, or gh could not say; 2 the fetch failed,
        5 the worktree diverged from origin or cannot fast-forward (`<why>: not reviewed`), the worktree untouched;
        else `guildery spawn`'s own code. A stack floor (the base is the head of an open PR): runtime/review-floor/pr<N>
        holds the PR below, for the sweep, and the prompt says so; auto/* is no floor, nor is anything when gh fails."""
        cfg = self._cfg
        try:
            view = self._gh.pr(pr, "headRefName,baseRefName")
            branch, base = view["headRefName"], view["baseRefName"]
        except (GithubError, KeyError, TypeError) as e:
            self.err(str(e))
            return 1
        floor = ""
        if not base.startswith("auto/"):
            try:
                floor = str(next(iter(self._gh.prs(head=base, state="open", fields="number") or []), {}).get("number") or "")
            except GithubError:
                floor = ""
        marker = self.runtime / "review-floor" / f"pr{pr}"
        if floor:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(floor + "\n")
        else:
            marker.unlink(missing_ok=True)
        issue = branch.split("-")[0]
        wt = self.worktrees / branch
        if not wt.is_dir():
            self.err(f"no worktree for {branch} at {wt}")
            return 1
        git = Git(wt)
        try:
            git.fetch(base)
        except GitError as e:
            self.err((e.stderr or str(e)).strip())
            return e.returncode or 1
        why = git.follow(branch)
        if why:
            self.err(f"{why}: not reviewed")
            return 2 if why.endswith("cannot fetch it from origin") else 5
        home = self._s.get("GUILDERY_HOME") or str(cfg.state)
        text = f"Review inklyne PR #{pr} ({branch})\n\n" + self.prompt_path("reviewer").read_text(encoding="utf-8", errors="replace")
        text += (f"\n## This run\n- GUILDERY_HOME: {home}\n- PR: #{pr} ({cfg.repo})\n- Issue: #{issue}\n"
                 f"- Branch: {branch} (worktree: {wt})\n- Release branch: {base}\n")
        if floor:
            text += f"- Stack floor: base {base} is the head of open PR #{floor}\n"
        scope = ["--item", f"pr-{pr}", "--release", base, "--dept", "qa"]
        if issue.isdigit():
            scope += ["--item", f"issue-{issue}"]
        return self.with_prompt(text, lambda f: self._call(
            [str(self.bin / "guildery"), "spawn", f"review-{pr}", *scope, "--cwd", str(wt), "--prompt-file", str(f), *spawn_opts]))

    # ------------------------------------------------------------------ sweep

    def sweep(self) -> int:
        """bin/sweep, one pass. Nothing for an instance with no product repository, nor in delivery mode (the product's
        own flow: it writes nothing on GitHub); at most one pass per SWEEP_MIN_INTERVAL_MIN minutes (GitHub's GraphQL
        quota), the stamp touched before any gh call so a pass failing on quota is not retried at every tick."""
        cfg, s = self._cfg, self._s
        if not cfg.repo:
            return 0
        if s.get("DELIVERY_BASE"):
            self.out("delivery mode: sweep skipped")
            return 0
        now = self._clock().timestamp()
        stamp = self.runtime / "sweep.last"
        try:
            if now - stamp.stat().st_mtime < s.number("SWEEP_MIN_INTERVAL_MIN", 5) * 60:
                return 0
        except OSError:
            pass
        self.runtime.mkdir(parents=True, exist_ok=True)
        stamp.touch()
        os.utime(stamp, (now, now))
        self.flagged = self.runtime / "sweep-flagged"
        self.size_dir = self.runtime / "pr-size"
        for d in (self.flagged, self.size_dir, self.runtime / "mailboxes/governor"):
            d.mkdir(parents=True, exist_ok=True)
        try:
            milestones = {m.get("title") for m in self._gh.api(f"repos/{cfg.repo}/milestones?state=open&per_page=100", paginate=True) or []}
        except GithubError:
            milestones = set()
            self.log("sweep: milestone list failed, no milestone set this pass")
        self.milestones = milestones
        try:
            rows = self._gh.prs(state="open", limit=100,
                                fields="number,headRefName,baseRefName,headRefOid,body,isDraft,labels,milestone")
        except GithubError as e:
            self.log(f"sweep: open PR list failed: {e}")
            rows = []
        for row in _stacks(rows or []):
            try:
                self._pr(row)
            except GithubError as e:
                self.log(f"sweep: PR {row['number']} skipped, gh failed: {e}")
        self._tidy_merged()
        self._feedback()
        return 0

    def _mail(self, pr, kind: str, text: str) -> None:
        self._store.post("governor", "sweep", text, f"sweep-pr{pr}-{kind}")

    def _marker(self, name: str) -> str:
        try:
            return (self.flagged / name).read_text().rstrip("\n")
        except OSError:
            return ""

    def _pr(self, row: dict) -> None:
        cfg = self._cfg
        pr, branch, base, head = row["number"], row["headRefName"], row["baseRefName"], row["headRefOid"]
        release, parent = row["release"], row["parent"]
        labels = [x["name"] for x in row.get("labels") or []]
        has_tldr = bool(_TLDR.search(row.get("body") or ""))
        sha_file = self.size_dir / f"pr{pr}.sha"
        if (sha_file.read_text().rstrip("\n") if sha_file.exists() else "") != head:
            code, said = self._run([str(self.bin / "pr-size"), str(pr), "--update"])
            if code == 0:
                sha_file.write_text(head + "\n")
            else:
                if said.strip():
                    self.log(said.strip())
                self.log(f"sweep: pr-size {pr} failed")
        # 4. Tidy: the release's milestone on a PR that has none.
        want = release.removeprefix("release/")
        if not (row.get("milestone") or {}).get("title") and want in self.milestones:
            try:
                self._gh.edit(pr, milestone=want)
                self.log(f"sweep: PR {pr} milestone {want} set")
            except GithubError:
                self.log(f"sweep: milestone {want} on PR {pr} failed")
        wt = self.worktrees / branch
        if not wt.is_dir():
            return   # not built via bin/build (e.g. Director's own session): not ours to chase
        commits = (self._gh.pr(pr, "commits") or {}).get("commits") or []
        last_commit_at = (commits[-1].get("committedDate") if commits else "") or ""
        if not last_commit_at:
            return   # no commits yet, nothing to chase
        v = VD.read_verdict((self._gh.pr(pr, "comments") or {}).get("comments") or [])
        review_at, review_verdict, body = (v.at, v.label, v.body) if v.posted else ("", "ready", "")
        verdict_line = base_ref = ""
        if review_verdict == "blocked by base":
            verdict_line = next((ln for ln in body.splitlines() if re.search(r"verdict.*blocked by base", ln, re.I)), "")
            m = re.search(r"@[\s`]*([0-9a-f]{7,40})", verdict_line)
            base_ref = m.group(1) if m else ""
        # The trigger: the newest unresolved step, commits with no review since them, or a "needs fixes" review with no
        # newer commit fixing it.
        trigger_at = trigger_kind = ""
        if not review_at or _epoch(last_commit_at) > _epoch(review_at):
            trigger_at, trigger_kind = last_commit_at, "unreviewed commits"
        elif review_verdict == "needs fixes":
            trigger_at, trigger_kind = review_at, "needs-fixes review"
        if not trigger_at and review_verdict == "blocked by base":
            return self._blocked_by_base(pr, branch, base, wt, review_at, base_ref, verdict_line)
        if not trigger_at:
            return self._ready(pr, branch, base, release, parent, labels, bool(row.get("isDraft")), has_tldr, review_at)
        # A stack floor turned root: no carry-over, the real review below requests its ci-fast. Once per head, as a tried
        # carry-over (bin/pr-review removes the marker, the next pass must not carry over either).
        carry = self.flagged / f"pr{pr}.carry"
        if trigger_kind == "unreviewed commits" and review_at and parent == "-" and (self.runtime / "review-floor" / f"pr{pr}").exists():
            carry.write_text(head + "\n")
        # Commits that only rebase the reviewed head: the review is carried over, in a comment the next pass reads as the
        # latest review. Tried once per head; a review blocked by base is not carried (its base moved).
        if (trigger_kind == "unreviewed commits" and review_at and review_verdict != "blocked by base"
                and self._marker(f"pr{pr}.carry") != head):
            carry.write_text(head + "\n")
            carried = next((ln for ln in body.splitlines() if "verdict" in ln.lower()), "")
            found = self._rebased_only(pr, base, head, review_at) if carried else None
            if found:
                c_old, c_from, c_mb = found
                text = (f"## Guildery review (reconduite)\n{carried}\n\n"
                        f"Tête {head[:8]} = {c_old[:8]} à la range-diff (rebase seul), revue du {review_at} reconduite.\n"
                        f"La base passée de {c_from[:8]} à {c_mb[:8]} ne touche aucun fichier de la PR. "
                        f"ci-fast ne se reconduit pas : la tête {head[:8]} a besoin de son propre run vert avant le merge.\n\n"
                        "<!-- guildery -->\n")
                try:
                    self._gh.comment(pr, text)
                except GithubError:
                    self.log(f"sweep: carried-review comment on PR {pr} failed")
                else:
                    self._store.log("review.carried", pr=pr, old=c_old, new=head)
                    self.log(f"sweep: PR {pr} review of {review_at} carried over ({c_old[:8]} -> {head[:8]}, rebase only)")
                    return
            elif carried:
                self.log(f"sweep: carried-review comment on PR {pr} failed")
        if self._acted(pr, wt, trigger_at):
            return
        # Flag once per trigger.
        if self._marker(f"pr{pr}.flagged") == trigger_at:
            return
        (self.flagged / f"pr{pr}.flagged").write_text(trigger_at + "\n")
        rc, refusal = 0, ""
        if trigger_kind == "unreviewed commits":
            # The review starts here, not at a governor wake. Started, or queued (spawn exit 3 « en attente », the tick
            # starts it): no mail, a tick.log line and a review.sweep event. Any other failure: the stalled mail, with the
            # refusal's last line. Once per trigger: a refusal is not retried, the governor has it.
            rc, said = self._run([str(self.bin / "pr-review"), str(pr)])
            said = said.rstrip("\n")
            if said:
                self.log(said)
            if rc == 0 or (rc == 3 and "en attente" in said):
                if rc == 0:
                    key, val = "session", (said.splitlines() or [""])[-1]
                    what = f"review-{pr} {val[:8]}"
                else:
                    m = re.search(r"spawn-queue/[^)\s]+\.json", said)
                    key, val = "queued", (m.group(0)[len("spawn-queue/"):] if m else "")
                    what = f"review-{pr} en attente (runtime/spawn-queue/{val})"
                self._store.log("review.sweep", pr=pr, **{key: val})
                self.log(f"sweep: PR {pr} unreviewed since {trigger_at}: bin/pr-review {pr} → {what}")
                return
            refusal = next((ln for ln in reversed(said.splitlines()) if ln.strip()), "") or f"exit {rc}, no output"
        text = (f"PR #{pr} ({branch}) looks stalled: {trigger_kind} at {trigger_at} UTC, nothing since (no session "
                "in its worktree since).\n")
        if trigger_kind == "needs-fixes review":
            text += (f"Last Guildery review said needs fixes. Spawn a follow-up builder on it (bin/guildery spawn build-{pr} "
                     f"--resume <prior id> --cwd {wt} -- \"…the blockers…\"), or bin/build if none ran yet.\n")
        else:
            text += (f"No Guildery review posted since. sweep ran bin/pr-review {pr}, refused (exit {rc}): « {refusal} ». "
                     f"Fix that cause, then run bin/pr-review {pr}.\n")
        self._mail(pr, "stalled", text)

    def _blocked_by_base(self, pr, branch, base, wt, review_at, base_ref, verdict_line) -> None:
        """Nothing for a builder to fix: one message once the base's head is no longer the reviewed one. Marker pr<N>.base
        = "<review_at> <base head the review saw> [mailed]"; a review naming no head takes the first seen."""
        try:
            now_head = (Git(self._cfg.inklyne).read("ls-remote", "origin", f"refs/heads/{base}").split() or [""])[0]
        except GitError:
            now_head = ""
        if not now_head:
            self.log(f"sweep: git ls-remote {base} failed (PR {pr} blocked by base)")
            return
        m_at, m_ref, m_mailed = (self._marker(f"pr{pr}.base").split(" ") + ["", "", ""])[:3]
        if m_at != review_at:
            m_ref, m_mailed = base_ref or now_head, ""
        if not m_mailed and not now_head.startswith(m_ref):
            m_mailed = "mailed"
            said = re.sub(r"^[\s>-]*", "", verdict_line.replace("*", "").replace("`", ""))
            self._mail(pr, "base-moved",
                       f"PR #{pr} ({branch}, onto {base}) was blocked by its base: the Guildery review of {review_at} UTC says « {said} ».\n"
                       f"The base has moved since: {base} is now @ {now_head[:8]} (the review saw {m_ref[:8]}).\n"
                       f"base bougée : rebase + bin/verify + bin/pr-review #{pr} (rebase in {wt}, bin/verify request {pr} --wait, "
                       f"then bin/pr-review {pr}).\n")
        (self.flagged / f"pr{pr}.base").write_text(f"{review_at} {m_ref} {m_mailed}\n")

    def _ready(self, pr, branch, base, release, parent, labels, is_draft, has_tldr, review_at) -> None:
        """Ready for the Director: tell him once per review. A draft one is taken out of draft and relabelled first (a
        resumed builder doesn't redo builder.md step 5). status:blocked holds it: neither promoted nor announced, the
        marker goes so that lifting the label announces it once."""
        if not review_at:
            return
        if "status:blocked" in labels:
            (self.flagged / f"pr{pr}.ready").unlink(missing_ok=True)
            return
        if self._marker(f"pr{pr}.ready") == review_at:
            return
        promoted = still_draft = False
        if is_draft:
            try:
                self._gh.ready(pr)
            except GithubError:
                still_draft = True
                self.log(f"sweep: gh pr ready {pr} failed")
            else:
                promoted = True
                try:
                    self._gh.edit(pr, add_labels=["pr:ready-for-review"], remove_labels=[x for x in ("pr:in-progress", "pr:planning") if x in labels])
                except GithubError:
                    self.log(f"sweep: relabel of PR {pr} failed")
                self.log(f"sweep: PR {pr} out of draft (review {review_at}, nothing pushed since)")
        if not still_draft:
            (self.flagged / f"pr{pr}.ready").write_text(review_at + "\n")
        where = f"onto {base}" if parent == "-" else f"stacked on #{parent}: merge it after #{parent}, then retarget it onto {release}"
        text = f"PR #{pr} ({branch}, {where}) is ready for the Director: the Guildery review of {review_at} UTC says so and nothing was pushed since.\n"
        if promoted:
            text += "It was still draft: sweep took it out of draft (gh pr ready) and labelled it pr:ready-for-review.\n"
        if still_draft:
            text += (f"It is still draft: gh pr ready failed in sweep. Promote it (gh pr ready {pr}, label pr:ready-for-review) "
                     "before telling the Director.\n")
        if not has_tldr:
            text += "Its body has no TL;DR yet: write one (what changes for the writer, plain words) with gh pr edit before telling him.\n"
        text += (f"Tell the Director now (no reply_to): the TL;DR, the app-code size from the PR box, the link, and where to test it "
                 f"(bin/stack ls, once {release} has it).\n")
        self._mail(pr, "ready", text)

    def _acted(self, pr, wt: Path, trigger_at: str) -> bool:
        """Already actioned: a session in this PR's worktree started after the trigger, or one is still running there (a
        builder's own commits always postdate its start), or a review-<pr> / build-<pr> start waits in the spawn queue with
        --cwd on the worktree. No marker in that case, so the next tick re-checks once it ends."""
        sessions = Path(self._s.get("SESSIONS") or self.runtime / "sessions")
        for f in sorted(sessions.glob("*.json")) if sessions.is_dir() else []:
            r = self._store.read(f)
            if not isinstance(r, dict) or r.get("cwd") != str(wt):
                continue
            if r.get("status") == "running" or (r.get("started_at") and _epoch(r["started_at"]) > _epoch(trigger_at)):
                return True
        queue = Path(self._s.get("SPAWN_QUEUE_DIR") or self.runtime / "spawn-queue")
        for f in sorted(queue.glob("*.json")) if queue.is_dir() else []:
            r = self._store.read(f)
            if not isinstance(r, dict) or r.get("role") not in (f"review-{pr}", f"build-{pr}"):
                continue
            args = r.get("args") if isinstance(r.get("args"), list) else []
            if any(a == "--cwd" and isinstance(args[i + 1], str) and args[i + 1].removesuffix("/") == str(wt)
                   for i, a in enumerate(args[:-1])):
                return True
        return False

    def _rebased_only(self, pr, base: str, new: str, at: str):
        """The head a PR's last review read, when its head now only rebases it: the beforeCommit of the first force-push
        since the review, committed before it, the force-pushes after it chaining up to the head. It holds if git
        range-diff says `=` on every commit (no merge commit) and the base change brings nothing touching the PR's files.
        The old fork point is old~<commits now>, and must sit on the base as it was (the base now, or a head it was
        force-pushed from or to): otherwise a commit was dropped from the PR. (old, old fork, new fork), else None
        (nothing pushed since, a force-push missing, any git or gh failure)."""
        repo = self._cfg.repo
        git = Git(self._cfg.inklyne)

        def ok(*args) -> bool:
            try:
                git.read(*args)
                return True
            except GitError:
                return False

        def have(sha: str) -> bool:
            if ok("cat-file", "-e", f"{sha}^{{commit}}"):
                return True
            try:
                git.fetch(sha)
                return True
            except GitError:
                return False
        try:
            tl = self._gh.graphql(_TIMELINE, owner=repo.split("/")[0], name=repo.split("/", 1)[1], pr=int(pr))
            nodes = tl["data"]["repository"]["pullRequest"]["timelineItems"]["nodes"]
        except (GithubError, KeyError, TypeError, ValueError):
            return None
        ev = sorted((n for n in nodes if n.get("__typename") == "HeadRefForcePushedEvent" and n.get("createdAt", "") > at),
                    key=lambda n: n["createdAt"])
        if not ev or any(not n.get("beforeCommit") or not n.get("afterCommit") for n in ev):
            return None
        if not (ev[0]["beforeCommit"]["committedDate"] <= at and ev[-1]["afterCommit"]["oid"] == new
                and all(ev[i]["beforeCommit"]["oid"] == ev[i - 1]["afterCommit"]["oid"] for i in range(1, len(ev)))):
            return None
        old = ev[0]["beforeCommit"]["oid"]
        if not old or not have(old) or not have(new):
            return None
        try:
            git.fetch(f"+refs/heads/{base}:refs/remotes/origin/{base}")
            mb = git.read("merge-base", new, f"origin/{base}")
            k = int(git.read("rev-list", "--count", f"{mb}..{new}"))
            if k <= 0:
                return None
            o = git.read("rev-parse", "-q", "--verify", f"{old}~{k}^{{commit}}")
            if git.read("rev-list", "--merges", f"{mb}..{new}") or git.read("rev-list", "--merges", f"{o}..{old}"):
                return None
            heads = [f"origin/{base}"] + [c["oid"] for n in nodes if n.get("__typename") == "BaseRefForcePushedEvent"
                                          for c in (n.get("beforeCommit"), n.get("afterCommit")) if c and c.get("oid")]
            on_base = False
            for sha in heads:
                if not have(sha):
                    continue
                if ok("merge-base", "--is-ancestor", o, sha):
                    on_base = True
                    break
            if not on_base:
                return None
            rd = [ln for ln in git.read("range-diff", "--no-color", "-s", f"{o}..{old}", f"{mb}..{new}").splitlines() if ln]
            if sum(1 for ln in rd if _EQ.match(ln)) != k or len(rd) != k:
                return None
            pr_files = set(git.read("diff", "--name-only", "--no-renames", o, old).split()) | set(
                git.read("diff", "--name-only", "--no-renames", mb, new).split())
            base_files = set(git.read("diff", "--name-only", "--no-renames", o, mb).split())
        except (GitError, ValueError):
            return None
        return None if pr_files & base_files else (old, o, mb)

    def _tidy_merged(self) -> None:
        """4. Tidy, merged side: PRs merged into release/* still carrying a pr:* state label lose it, and get the release's
        milestone if they have none. One list per label (a PR carrying two shows up twice, with the same line)."""
        lines = set()
        for label in _STATE_LABELS:
            try:
                rows = self._gh.prs(state="merged", label=label, limit=100, fields="number,baseRefName,milestone,labels")
            except GithubError:
                self.log(f"sweep: merged PR list for {label} failed")
                continue
            for r in rows or []:
                if str(r.get("baseRefName", "")).startswith("release/"):
                    lines.add("\t".join([str(r["number"]), r["baseRefName"], (r.get("milestone") or {}).get("title") or "-",
                                         ",".join(x["name"] for x in r.get("labels") or [])]))
        for line in sorted(lines):
            pr, base, milestone, labels = line.split("\t")
            have = labels.split(",")
            drop = [x for x in _STATE_LABELS if x in have]
            what = [f"-{x}" for x in drop]
            want = base.removeprefix("release/")
            set_ms = milestone == "-" and want in self.milestones
            if set_ms:
                what.append(f"milestone {want}")
            if not drop and not set_ms:
                continue
            try:
                self._gh.edit(int(pr), remove_labels=drop, milestone=want if set_ms else None)
                self.log(f"sweep: merged PR {pr} tidied ({' '.join(what)})")
            except GithubError:
                self.log(f"sweep: tidying merged PR {pr} failed ({' '.join(what)})")

    def _feedback(self) -> None:
        """5. Director feedback on GitHub: reviews, inline review comments and PR comments he leaves on any open PR become one
        governor message per batch, verbatim. Everything runs as his account, so authorship can't tell him from us: what the
        Guildery posts is a "Guildery review" or carries the <!-- guildery --> marker, and anything else is his. Marker
        pr<N>.feedback = the newest feedback already handed over."""
        owner, _, name = self._cfg.repo.partition("/")
        try:
            data = self._gh.graphql(_FEEDBACK, owner=owner, name=name)
            nodes = data["data"]["repository"]["pullRequests"]["nodes"]
        except (GithubError, KeyError, TypeError):
            self.log("sweep: Director feedback read failed")
            return
        for p in nodes or []:
            items = [{"at": r["submittedAt"], "kind": "review", "state": r["state"], "url": r["url"], "where": "", "body": r["body"]}
                     for r in (p.get("reviews") or {}).get("nodes") or [] if r.get("state") != "COMMENTED" or len(r.get("body") or "") > 0]
            for t in (p.get("reviewThreads") or {}).get("nodes") or []:
                for c in (t.get("comments") or {}).get("nodes") or []:
                    items.append({"at": c["createdAt"], "kind": "inline comment", "state": "resolved" if t.get("isResolved") else "",
                                  "url": c["url"], "where": f"{c.get('path')}:{c.get('line') or c.get('originalLine') or ''}",
                                  "body": c["body"]})
            items += [{"at": c["createdAt"], "kind": "comment", "state": "", "url": c["url"], "where": "", "body": c["body"]}
                      for c in (p.get("comments") or {}).get("nodes") or []]
            items = sorted((i for i in items if not VD.is_guildery_post(i["body"] or "")), key=lambda i: i["at"] or "")
            if not items:
                continue
            seen = self._marker(f"pr{p['number']}.feedback")
            new = [i for i in items if (i["at"] or "") > seen]
            if not new:
                continue
            (self.flagged / f"pr{p['number']}.feedback").write_text(new[-1]["at"] + "\n")
            text = f"The Director left feedback on GitHub on PR #{p['number']} ({p['headRefName']}, onto {p['baseRefName']}):\n\n"
            for i in new:
                state = f" ({i['state']})" if i["state"] else ""
                where = f" on {i['where']}" if i["where"] else ""
                quoted = "\n".join("  > " + ln for ln in (i["body"] or "").split("\n"))
                text += f"- {i['kind']}{state}{where}, {i['at']} UTC, {i['url']}\n{quoted}\n\n"
            text += "\nTreat it as his word on this PR (see governor.md, Feedback left on GitHub).\n"
            self._mail(p["number"], "feedback", text)


# ---------------------------------------------------------------------- pure helpers

def _epoch(s) -> float:
    """An ISO instant as epoch seconds; 0 when it is not one (`date -d` failing, as sweep read it)."""
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp()


def _stacks(rows: list) -> list:
    """The PRs onto a release/* branch, then those stacked on them (base = the head of a PR already kept), each with the
    release/* branch at the bottom of its stack (`release`) and the PR it stacks on (`parent`, "-" for a release PR)."""
    kept = [{**r, "parent": "-", "release": r["baseRefName"]} for r in rows if str(r.get("baseRefName", "")).startswith("release/")]
    while True:
        heads = {r["headRefName"]: r for r in kept}
        have = {r["number"] for r in kept}
        more = [{**r, "parent": heads[r["baseRefName"]]["number"], "release": heads[r["baseRefName"]]["release"]}
                for r in rows if r["baseRefName"] in heads and r["number"] not in have]
        if not more:
            return kept
        kept += more
