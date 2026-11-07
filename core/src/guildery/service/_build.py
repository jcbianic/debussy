"""_build: bin/build, one builder: a worktree on a release branch and a builder session (reached through
`Chantiers.build`).

  build <issue#> <branch> <specialist> [--release release/<id>|auto/<YYYY-MM-DD>[-<n>] [--routine <objective id>]] [spawn opts]
  build --deps <YYYY-MM> [spawn opts]

Effort (improve-2026-10-05-d5): without --effort in the spawn opts, from the issue's effort:* label against the console's
BUILD_EFFORT (E) on low<medium<high<xhigh<max: effort:small one step below E, effort:medium or no label (gh failing
included) E, effort:large/epic one step above, bounded to low and max. A --effort given here wins. Not for --deps.
Delivery mode (DELIVERY_BASE): --release defaults to it, it alone is taken without the release/ prefix, no grill gate, and
the Guildery only fetches origin/<base>: absent, exit 3, never created nor pushed. Otherwise --release defaults to
RELEASE_BRANCH; a release branch that doesn't exist yet is cut from origin/main and pushed (the Guildery owns release/*),
refused while the release's grill hasn't passed (bin/grill gate: exit 4). auto/<date>[-<n>]: cut from origin/main the same
way, no grill gate; --routine <id> (auto/* only) names the objective of core/etc/routines.json whose file scope the
builder may touch besides AUTO_PATHS. --deps <YYYY-MM>: the open Dependabot frontend/backend PRs onto main, taken together
on deps/<YYYY-MM>, no grill gate; session deps-<YYYY-MM>.
Where (operating/workers.json build.where): `cloud` or `local` (absent or another value: local). In the cloud the
worktree is only the launch point: its branch is pushed (on a relaunch it follows what the cloud session pushed,
fast-forward only), `guildery spawn --cloud` starts the session from it, and the prompt carries norms/L5-quality.md.
"""
from __future__ import annotations

import re
from pathlib import Path

from guildery.domain import layout
from guildery.repository.git import Git
from guildery.repository.github import GithubError
from guildery.service._work import Chantiers

LEVELS = ("low", "medium", "high", "xhigh", "max")
_RELEASE = re.compile(r"(release/.+|auto/[0-9]{4}-[0-9]{2}-[0-9]{2}(-[0-9]+)?)")
_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")
_DEPENDABOT = re.compile(r"dependabot/[^/]+/(frontend|backend)/")
CLOUD_TAIL = ("\n- Where: **cloud** (Claude Code cloud session): the section « En cloud » above replaces every step that names "
              "`$GUILDERY_HOME` or its tools; `norms/L5-quality.md` follows.\n\n"
              "## norms/L5-quality.md (the Guildery's, unreachable from the cloud)\n\n")
AUTO_RULES = ("; entries ending in `/` are directories, the others exact files. Never a protected path (auth, billing, migrations, "
              "infra, AI prompts), even inside them: bin/auto-merge refuses a PR with any file outside these or protected. "
              "Never weaken a test to make it pass (assertion removed, skip). Only the test-factorisation routine may delete a "
              "test, when another covers the same lines with the same or stronger assertions, and then the PR body lists each "
              "deletion with its covering test and the coverage before/after (norms/L5-quality.md 2b). If the cause is in a file "
              "outside these, change nothing there: say so on the issue and stop (it becomes an issue for a release).\n")
DEPS_RUN = """- Rules: `norms/L5-quality.md` § « Mises à jour de dépendances ». Application code may change: the Director merges this PR, never `bin/auto-merge`.
1. **Take the bumps.** For each PR above, `git fetch origin <head>` and cherry-pick its commits (`git cherry-pick origin/main..FETCH_HEAD`): no merge commit (L5 Git flow). A lockfile conflict is resolved by regenerating it (`yarn install` in frontend/, `uv lock` in backend/) from the merged manifest, never by hand. Install both sides (`yarn install --frozen-lockfile`, `uv sync`).
2. **Draft PR at once**, so the queue can verify it and the tick knows the lot is taken: push, then `gh pr create -R {PRODUCT_REPO} --draft --base main --head {branch} --label deps` (create the label once if missing: `gh label create deps -R {PRODUCT_REPO} --description "Lot de mises à jour Dependabot"`), no milestone. Title: `⬆️(deps): lot Dependabot {month} (frontend + backend)`.
3. **Fix what breaks**, through the queue: commit, `$GUILDERY_HOME/bin/verify request <PR#> --wait` (`make ci-fast`), read `failures_tail`, fix, again. Never weaken a test to make it pass (assertion removed, skip, longer timeout without cause): the review treats it as a blocker.
4. **Withdraw a bump** whose fix exceeds the L5 size caps (400 added lines, 15 files, lockfiles excluded: `$GUILDERY_HOME/bin/pr-size --local main`), touches a protected path (auth, billing, migrations, infra, AI prompts) or needs a product decision: keep its previous version (manifest and lockfile), and open one issue for it without milestone (`gh issue create -R {PRODUCT_REPO} --label dept:tech --label type:chore`: package, versions, what breaks, why it was withdrawn, the PR it came from).
5. **Full make ci before the review.** Once ci-fast is green, push, then `$GUILDERY_HOME/bin/verify deps {month} --wait`: `make ci` (E2E, migrations round-trip) on the pushed head of {branch} in the queue's own worktree, behind any release's run. Foreground, with the longest bash timeout you have: it can take 2 h and more. If the wait is cut, the run goes on: `bin/verify status` shows it; while it is queued or running, `bin/verify deps {month} --wait` again answers with the same run; once it has ended, read its `runtime/verify/results/<id>.json`. Exit 0 green; 1 red (`failures_tail`, `checks_log`: fix, ci-fast, push, run it again); 2 refused (push first); 3 not verified (stale: you pushed meanwhile; error: `reason`, not a test failure; run it again once, then say so in the PR and stop).
6. **Ready only on a green make ci** on the PR's head commit: PR body = TL;DR (internal: dependencies, no change for the writer unless a fix changes behaviour), the bumps taken (package, from → to, per side), the fixes made (file, why), the bumps withdrawn with their issue, the make ci result (status, commit sha, finished_at, result path), one line `Remplace #N` per Dependabot PR above. Then `gh pr ready`, label `pr:ready-for-review`. The Director merges it; Dependabot closes its own PRs once main has the versions. Never merge, never close a Dependabot PR."""


class _Stop(Exception):
    def __init__(self, code: int, message: str = ""):
        super().__init__(message)
        self.code = code


def build(ch: Chantiers, argv: list) -> int:
    """The exit code of bin/build: `guildery spawn`'s own once the worktree is there; 1 a missing argument, 2 a bad option,
    3 nothing to build (delivery base absent, no Dependabot PR, gh failing), 4 the grill comes first, 5 the cloud branch
    cannot follow origin."""
    try:
        return _build(ch, list(argv))
    except _Stop as e:
        if str(e):
            ch.err(str(e))
        return e.code


def _build(ch: Chantiers, argv: list) -> int:
    s, cfg = ch._s, ch._cfg
    workers = ch._store.read(Path(s.get("WORKERS_FILE") or Path(s.get("GUILDERY_HOME") or cfg.state) / "operating/workers.json"))
    where = ((workers.get("build") or {}).get("where") or "local") if isinstance(workers, dict) and isinstance(workers.get("build"), dict) else "local"
    if where not in ("cloud", "local"):
        ch.err(f"operating/workers.json build.where: « {where} » unknown, local")
        where = "local"
    cloud = ["--cloud"] if where == "cloud" else []
    ink, repo = cfg.product, cfg.repo
    home = s.get("GUILDERY_HOME") or str(cfg.state)

    def sh(*cmd: str, quiet: bool = False) -> "tuple[int, str]":
        return ch._run(["git", "-C", str(ink), *cmd])

    def must(*cmd: str) -> None:
        """A git call that stops the build when it fails (set -e): its code, its words."""
        code, said = sh(*cmd)
        if code:
            raise _Stop(code, said.strip())

    def cloud_branch(wt: Path, branch: str) -> None:
        """The branch the cloud session clones, on GitHub at the worktree's head."""
        why = Git(wt).follow(branch)
        if why and why.endswith("cannot fetch it from origin"):
            code, said = ch._run(["git", "-C", str(wt), "push", "-q", "-u", "origin", branch])
            if code:
                raise _Stop(code, said.strip())
        elif why:
            raise _Stop(5, f"{why}: not launched in the cloud")
        ch.err(f"where: cloud ({branch} on origin)")

    def cloud_tail() -> str:
        return CLOUD_TAIL + layout.where(home, "norms/L5-quality.md").read_text(encoding="utf-8", errors="replace")

    if argv[:1] == ["--deps"]:
        if len(argv) < 2:
            raise _Stop(1, "--deps needs YYYY-MM")
        month, rest = argv[1], argv[2:]
        if not _MONTH.fullmatch(month):
            raise _Stop(2, f"bad --deps: {month} (YYYY-MM)")
        branch = f"deps/{month}"
        wt = ch.worktrees / branch
        try:
            prs = ch._gh.prs(state="open", base="main", author="app/dependabot", limit=50, fields="number,title,headRefName,url")
        except GithubError:
            raise _Stop(3, "cannot list the Dependabot PRs (gh)") from None
        lots = "\n".join(f"- #{p['number']} `{p['headRefName']}`: {p['title']} ({p['url']})"
                         for p in prs or [] if _DEPENDABOT.match(p.get("headRefName") or ""))
        if not lots:
            raise _Stop(3, "no open Dependabot frontend/backend PR onto main: nothing to build")
        must("fetch", "-q", "origin", "main")
        if not wt.is_dir():
            if sh("rev-parse", "-q", "--verify", f"refs/heads/{branch}")[0] == 0:
                must("worktree", "add", "-q", str(wt), branch)
            elif sh("fetch", "-q", "origin", branch)[0] == 0:
                must("worktree", "add", "-q", "-b", branch, str(wt), f"origin/{branch}")
            else:
                must("worktree", "add", "-q", "-b", branch, str(wt), "origin/main")
                ch.err(f"cut {branch} from origin/main")
        if where != "local":
            cloud_branch(wt, branch)
        text = (f"Dependency update {branch}: the Dependabot lots of {month} for the product\n\n"
                + ch.prompt_path("builder").read_text(encoding="utf-8", errors="replace")
                + "\n## This run: a dependency lot (overrides the steps above where they differ)\n"
                + f"- GUILDERY_HOME: {home}\n- Branch: {branch} (worktree: {wt}), the PR head; base branch: `main`\n"
                + "- No issue, no scope skill; specialists for the fixes: `frontend-dev`, `backend-dev` (builder step 3). "
                  f"The work is these Dependabot PRs onto main:\n{lots}\n"
                + DEPS_RUN.format(PRODUCT_REPO=repo, branch=branch, month=month) + "\n"
                + (cloud_tail() if where != "local" else ""))
        return ch.with_prompt(text, lambda f: ch._call([str(ch.bin / "guildery"), "spawn", f"deps-{month}", "--item", f"deps-{month}",
                                                       "--dept", "tech", "--cwd", str(wt), "--prompt-file", str(f), *cloud, *rest]))

    if len(argv) < 3:
        raise _Stop(1, ["issue number required", "branch required", "specialist required"][len(argv)])
    issue, branch, specialist, rest = argv[0], argv[1], argv[2], argv[3:]
    delivery_base = s.get("DELIVERY_BASE")
    release, routine, spawn_opts = delivery_base or s.get("RELEASE_BRANCH"), "", []
    i = 0
    while i < len(rest):
        if rest[i] in ("--release", "--routine"):
            if i + 1 >= len(rest):
                raise _Stop(1, f"{rest[i]} needs {'a branch' if rest[i] == '--release' else 'an objective id'}")
            if rest[i] == "--release":
                release = rest[i + 1]
            else:
                routine = rest[i + 1]
            i += 2
        else:
            spawn_opts.append(rest[i])
            i += 1
    # Delivery mode: that branch, and only it, is taken as it is. Nothing else: any other base would take the release
    # train's path, which cuts a release/* or auto/* branch from origin/main and PUSHES it to the product's repository.
    delivery = bool(delivery_base) and release == delivery_base
    if delivery_base and not delivery:
        raise _Stop(2, f"delivery mode ({delivery_base}): refusing --release {release}: the Guildery builds on the delivery base "
                       "only, never cuts or pushes another branch")
    if not delivery:
        if not release.startswith(("release/", "auto/")):
            release = f"release/{release}"
        if not _RELEASE.fullmatch(release):
            raise _Stop(2, f"bad --release: {release} (auto/<YYYY-MM-DD>[-<n>])")
    scope = ""
    if routine:
        if not release.startswith("auto/"):
            raise _Stop(2, f"--routine is for auto/<YYYY-MM-DD> only, not {release}")
        from guildery.service._pr_merge import _objective, _scope
        objective = _objective(cfg.catalogue, routine)
        if objective is None:
            raise _Stop(2, f"no objective `{routine}` in {cfg.catalogue}")
        scope = " ".join(_scope(objective))
    wt = ch.worktrees / branch
    if not release.startswith("auto/") and not delivery:
        if ch._call([str(ch.bin / "grill"), "gate", release]) != 0:
            raise _Stop(4, f"refusing to build #{issue} on {release}: its grill comes first")
    if delivery:
        # The delivery base is the product's: fetched, never created nor pushed.
        if sh("fetch", "-q", "origin", release)[0]:
            raise _Stop(3, f"delivery base {release}: origin/{release} is absent (fetch failed); the Guildery never creates or pushes it")
    else:
        must("fetch", "-q", "origin", "main")
        if sh("fetch", "-q", "origin", release)[0]:
            must("push", "-q", "origin", f"origin/main:refs/heads/{release}")
            must("fetch", "-q", "origin", release)
            ch.err(f"cut {release} from origin/main")
    if not wt.is_dir():
        # A cloud relaunch takes up the branch its session pushed; anywhere else, a new branch off the release.
        base = f"origin/{release}"
        if where == "cloud" and sh("fetch", "-q", "origin", branch)[0] == 0:
            base = f"origin/{branch}"
        must("worktree", "add", "-q", "-b", branch, str(wt), base)
    if where != "local":
        cloud_branch(wt, branch)
    if "--effort" not in spawn_opts and where == "local":   # the cloud runs on the account's own model and effort
        label = ""
        try:
            info = ch._gh.api(f"repos/{repo}/issues/{issue}")
            label = next((x["name"] for x in (info or {}).get("labels") or [] if x["name"].startswith("effort:")), "")
        except (GithubError, AttributeError, TypeError, KeyError):
            label = ""
        wanted = s.get("BUILD_EFFORT")
        if wanted in LEVELS:
            e = LEVELS.index(wanted)
            if label == "effort:small" and e > 0:
                e -= 1
            elif label in ("effort:large", "effort:epic") and e < len(LEVELS) - 1:
                e += 1
            spawn_opts += ["--effort", LEVELS[e]]
            ch.err(f"effort {LEVELS[e]} (label {label or 'none'}, réglage {wanted})")
    auto_paths = s.get("AUTO_PATHS")
    text = (f"Build inklyne #{issue} on {branch} ({specialist})\n\n" + ch.prompt_path("builder").read_text(encoding="utf-8", errors="replace")
            + f"\n## This run\n- GUILDERY_HOME: {home}\n- Issue: #{issue} ({repo})\n- Branch: {branch} (worktree: {wt})\n"
              f"- Release branch: {release}\n- Specialist: {specialist}\n")
    if delivery:
        text += (f"- Delivery base: `{release}` (DELIVERY_BASE): the branch is cut from origin/{release} and the PR targets it; "
                 "no release, no milestone. Never push or merge into it.\n")
    if release.startswith("auto/"):
        text += (f"- Auto branch (norms/L5-quality.md § « Branches auto/<date> »): the PR targets `{release}`, no milestone, label `auto`.")
        if routine:
            text += f" Objective `{routine}` (core/etc/routines.json)."
        text += f" Touch only files under: {auto_paths} (AUTO_PATHS)"
        if scope:
            text += f" and {scope} (the objective's file scope, set by the Director)"
        text += AUTO_RULES
    if where != "local":
        text += cloud_tail()
    return ch.with_prompt(text, lambda f: ch._call([str(ch.bin / "guildery"), "spawn", f"build-{issue}", "--item", f"issue-{issue}",
                                                   "--release", release, "--dept", "tech", "--cwd", str(wt), "--prompt-file", str(f),
                                                   *cloud, *spawn_opts]))
