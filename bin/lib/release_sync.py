"""release_sync — an open release caught up with main by script, no model
(improve-2026-10-08-d17).

When main moves, bin/tick asks every other open release, and every auto lot
whose PR to main is open, for a sync (bridge/straighten/<key>.request, first
line `sync`). bin/straighten runs sync() first: operating/prompts/
straightener.md § Mode sync steps 1–4, in the straighten-<key> worktree
(RS.worktree, detached at the branch's head `old`):

1. The branch: `git fetch origin main <branch>`, `git rebase origin/main`. A
   conflict is aborted, nothing pushed, no PR touched: status `conflict` with
   its files, and bin/straighten spawns sync-<key>, the one case that needs
   judgement (any other stop, a refused push, is `failed`: the agent too).
   A rebased tree with more Alembic heads than origin/main in a `versions/`
   folder (fork(): main gained a migration since the release chained its own,
   improve-2026-10-25-d3) is a `conflict` too: nothing pushed, the worktree
   back at `old`, its why naming the release's migrations and whether the
   session may re-parent them (reparentable: main one head, the release one
   root). Else `git push --force-with-lease=<branch>:<old> origin HEAD:<branch>`.
2. Each open PR onto the branch: skipped while a running session's role or
   scope names it or its issue (HOLDERS, RS.running_records); else in its
   worktree (<checkout>/.claude/worktrees/<head branch>, added if missing),
   clean and at origin/<head>: `rebase --onto <new> $(merge-base HEAD <old>)`,
   `push --force-with-lease=<head>:<prev>`. A conflict is aborted and that PR
   left with its files.
3. Its review holds when `git range-diff <old>..<prev> <new>..HEAD` says `=` on
   every commit (`done`); otherwise `left` « re-revue », who governor.
4. `bin/verify request <N> --no-wait` only for a PR whose latest ci-fast is red
   or that is approved (his console verdict, or an APPROVED review).

The session pushes a re-parent only through `release_sync.py reparent
<version> <old>` (reparent(), norms/L5-quality.md § Protected paths: the one
migration edit pushed before Security reads it): reparent_check redoes the
rebase of `old` on origin/main itself (a conflict: refused) and refuses (the
worktree back at `old`, nothing pushed) unless HEAD's tree differs from that
rebase only by the release root's `down_revision` / `Revises:` lines and its
test's `PARENT_REVISION` line (whole lines, old parent → main's head), main's
migrations are those of origin/main byte for byte (one the release edits
stays as the rebase has it), main has one head, the release one root, now on
it, and the tree no more heads than main. Pushed: the script's rebase plus
one commit of its own carrying the tree of the HEAD it checked (its diff the
mailed one; none when the trees are equal), never the session's commits, the
worktree then detached on it and the checkout's local branch, if there is
one, moved onto it (one another worktree holds is left where it is, a `left`
line names it, and the session's commits it carries, if any); one
release.reparent event and one mail to the governor with that diff,
Security's read before main. `release_sync.py heads` prints fork() for the
session, which stays detached and never takes the branch's name
(straightener.md step 1, improve-2026-10-31-d6).

The wall (improve-2026-11-01-d6): a sync-<key> session started on a
`conflict` leaves runtime/sync/<key>.wall (keep_wall: the branch's head `old`,
the files where the script stopped, origin/main's sha when it stopped). At the
next request, wall_unchanged() says whether the script meets that same wall:
same head, same files, and origin/main, since the kept sha, touches none of
them (nor, for a migration, its `versions/` folder). Then bin/straighten
removes the request, « mur inchangé » in the tick's log, no session. Head,
files or sha absent or unreadable, a `failed` stop, a diff git can't make: not
the same wall, a session as before.

Writes <key>.sync.json (straightener.md's format, plus "by": "script") and one
release.sync event {version, old, new, prs, left} in memory/log/events/. An
auto lot (auto-<lot>) the same on auto/<lot>: its PR to main is never listed nor
touched. Paths come from release_steps at call time (RS.HOME, RS.STRAIGHTEN,
RS.INBOX), so tests/support.py tmp_home covers them.
"""
import ast
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo

import release_steps as RS
from guildery.domain import verdict as VD   # noqa: E402  (src/ is on sys.path since release_steps)

PARIS = ZoneInfo("Europe/Paris")
# The sessions that hold a PR (straightener.md § Mode sync): role or scope item
# <holder>-<N>, N the PR or one of its issues.
HOLDERS = ("build", "fix", "review", "demo", "pr", "issue")
VERDICTS = ("approve", "hold", "changes")   # his console verdicts that set or take back an approve
# One pair line of git range-diff: `1:  abc1234 = 1:  def5678 subject`.
RANGE_PAIR = re.compile(r"^ {0,3}(?:\d+|-+):\s+[0-9a-f-]+\s+([=!<>])\s+(?:\d+|-+):\s+[0-9a-f-]+")


def run(*args, cwd) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)


def rebase(cwd, *args) -> tuple[list[str], str] | None:
    """`git rebase <args>`: None when it went through; else aborted, and
    (conflicted files, git's error)."""
    out = run("rebase", *args, cwd=cwd)
    if out.returncode == 0:
        return None
    files = run("diff", "--name-only", "--diff-filter=U", cwd=cwd).stdout.split()
    run("rebase", "--abort", cwd=cwd)
    return files, (out.stderr or out.stdout).strip()[:300]


def alembic_graph(wt, rev: str) -> tuple[dict[str, dict[str, tuple[list[str], str]]], set[str], list[str]]:
    """Tree `rev`'s Alembic revisions by `versions/` folder (every `*/versions/*.py`,
    no product path): ({folder: {revision: (parents, path)}}, its migration
    files, the files ast can't read). `revision` and `down_revision` are
    literals (a tuple: several parents); a file whose aren't is skipped, one
    with no `revision` is not a migration. Nothing is executed."""
    graph, files, unread = {}, set(), []
    for path in RS.git("ls-tree", "-r", "--name-only", rev, cwd=wt).splitlines():
        p = PurePosixPath(path)
        if p.suffix != ".py" or p.parent.name != "versions":
            continue
        files.add(path)
        ids = {}
        try:
            for n in ast.parse(RS.git("show", f"{rev}:{path}", cwd=wt)).body:
                target = n.target if isinstance(n, ast.AnnAssign) else n.targets[0] if isinstance(n, ast.Assign) else None
                if isinstance(target, ast.Name) and target.id in ("revision", "down_revision"):
                    ids[target.id] = ast.literal_eval(n.value)
        except (SyntaxError, ValueError, TypeError):
            unread.append(path)
            continue
        if "revision" not in ids:
            continue
        down = ids.get("down_revision")
        parents = [] if down is None else [down] if isinstance(down, str) else down
        if not isinstance(ids["revision"], str) or not isinstance(parents, (list, tuple)) \
                or not all(isinstance(x, str) for x in parents):
            unread.append(path)
            continue
        graph.setdefault(str(p.parent), {})[ids["revision"]] = (list(parents), path)
    return graph, files, unread


def heads_of(graph: dict) -> dict[str, list[str]]:
    """{folder: its heads}: the revisions no other one cites."""
    return {d: sorted(set(revs) - {x for ps, _ in revs.values() for x in ps}) for d, revs in graph.items()}


def ancestors(revs: dict, start: list[str]) -> set[str]:
    """`start` and every revision below it in one folder's graph."""
    seen, todo = set(), list(start)
    while todo:
        r = todo.pop()
        if r in revs and r not in seen:
            seen.add(r)
            todo += revs[r][0]
    return seen


def fork(wt, rev: str = "HEAD", base: str = "origin/main") -> dict:
    """Tree `rev` against `base`: heads of each, the folders with more heads
    than base (`forks`; a new folder may have one), the release's migrations
    (files absent from base) and its shape: in each folder where it has some,
    main's head and the release's root with its parents (`shape`), or why the
    session may not re-parent there (`problems`: main more than one head, the
    release not exactly one root; Security, improve-2026-10-25-d3)."""
    graph, files, unread = alembic_graph(wt, rev)
    base_graph, base_files, _ = alembic_graph(wt, base)
    heads, main_heads = heads_of(graph), heads_of(base_graph)
    shape, problems = {}, []
    for d, revs in sorted(graph.items()):
        mine = {r for r, (_, path) in revs.items() if path not in base_files}
        if not mine:
            continue
        roots = sorted(r for r in mine if not set(revs[r][0]) <= mine)
        mh = main_heads.get(d, [])
        if len(mh) > 1:
            problems.append(f"main a {len(mh)} têtes Alembic dans {d} ({', '.join(mh)})")
        if len(roots) != 1:
            problems.append(f"la release a {len(roots)} racines dans {d} ({', '.join(roots)})")
        if len(mh) <= 1 and len(roots) == 1:
            shape[d] = {"main": mh[0] if mh else "", "root": roots[0], "parents": revs[roots[0]][0]}
    return {"heads": heads, "main_heads": main_heads, "release": sorted(files - base_files), "unread": unread,
            "forks": {d: h for d, h in sorted(heads.items()) if len(h) > max(1, len(main_heads.get(d, [])))},
            "shape": shape, "problems": problems, "graph": graph, "base_graph": base_graph, "base_files": base_files}


# The only lines a re-parent may change (L5 § Protected paths), each matched
# whole: in the release's root, `down_revision` and its docstring's `Revises:`;
# in the root's test, `PARENT_REVISION`. The revision named is checked apart.
_ID = r"""(?P<q>["'])(?P<id>[\w.-]+)(?P=q)"""
_ANN = r"(?::\s*[\w\[\], .|]+?)?"
REPARENT_LINES = {"migration": re.compile(rf"\s*down_revision\s*{_ANN}\s*=\s*{_ID}\s*|\s*Revises:\s*(?P<rid>[\w.-]+)\s*"),
                  "test": re.compile(rf"\s*PARENT_REVISION\s*{_ANN}\s*=\s*{_ID}\s*")}


def changed_lines(wt, a: str, b: str, path: str) -> list[str]:
    """The lines `git diff a b -- path` changes, `+` or `-` then the content:
    read after the file's first `@@`, by their first character only, so a
    content line that itself starts with `++` or `--` is never taken for a
    header."""
    out, body = [], False
    for x in run("diff", "-U0", "--no-renames", "--no-color", "--no-ext-diff", a, b, "--", path, cwd=wt).stdout.split("\n"):
        if x.startswith("@@"):
            body = True
        elif body and x[:1] in ("+", "-"):
            out.append(x)
    return out


def reparent_check(wt, old: str, base: str = "origin/main") -> tuple[list[str], dict, str, str, str]:
    """Security's bound on a re-parent (improve-2026-10-25-d3), HEAD in `wt`
    (clean, containing `base`): the script rebases `old` on `base` itself (a
    conflict: refused) and compares HEAD's tree with that rebase, whatever
    commits led there (reparent() pushes that tree on the rebase, never those
    commits). Only the root of the release's migrations may move, from its
    parent to main's head (its file: REPARENT_LINES `migration`, whole lines,
    those two revisions), with its test (a file under a test path naming the
    root: `PARENT_REVISION`); main's migrations are base's byte for byte, and
    one the release edits stays as the rebase has it (put back at base's
    byte, the release's edit would drop unseen: refused, improve-2026-10-25-d5);
    main has one head, the release one root, and HEAD no more heads than main.
    Returns (problems, {folder: shape + `skipped`: main's revisions a
    database at the release's old chain never ran}, the rebase, the HEAD it
    checked, its diff to the rebase); no problem: pushable, that HEAD's tree
    and none read later (improve-2026-10-26-d3). The worktree ends at HEAD,
    or at `old` when the rebase conflicts."""
    if run("status", "--porcelain", "--untracked-files=no", cwd=wt).stdout.strip():
        return ["le worktree a des changements non commités"], {}, "", "", ""
    new = RS.git("rev-parse", "HEAD", cwd=wt)
    if run("merge-base", "--is-ancestor", base, new, cwd=wt).returncode != 0:
        return [f"HEAD ne contient pas {base} : refaire le rebase"], {}, "", "", ""
    RS.git("checkout", "-q", "--detach", old, cwd=wt)
    stop = rebase(wt, base)
    if stop:
        files, err = stop
        return [f"le rebase de {old[:9]} sur {base}, refait par le script, est en conflit ({', '.join(files) or err}) : "
                "un rebase résolu à la main ne se re-parente pas"], {}, "", "", ""
    rebased = RS.git("rev-parse", "HEAD", cwd=wt)
    RS.git("checkout", "-q", "--detach", new, cwd=wt)
    before, after = fork(wt, rebased, base), fork(wt, new, base)
    problems, base_files = list(before["problems"]), before["base_files"]
    names = RS.git("diff", "--name-only", "--no-renames", base, new, cwd=wt).splitlines()
    problems += [f"{p} n'est plus celle de {base}, une migration de main" for p in names if p in base_files]
    roots = {before["graph"][d][s["root"]][1]: s for d, s in before["shape"].items()}
    for path in RS.git("diff", "--name-only", "--no-renames", rebased, new, cwd=wt).splitlines():
        if path in base_files:
            if path not in names:   # else said above
                problems.append(f"{path} : la release édite cette migration de main et HEAD la remet à l'octet de {base}, "
                                "son édition tomberait sans se voir dans le diff : pas de re-parentage, au gouverneur (left)")
            continue
        kind, s = "migration", roots.get(path)
        if s is None:
            kind, body = "test", run("show", f"{new}:{path}", cwd=wt)
            s = next((s for s in roots.values() if body.returncode == 0 and s["root"] in body.stdout
                      and any("test" in part for part in PurePosixPath(path).parts)), None)
        if s is None:
            problems.append(f"touche {path}, ni la racine des migrations de la release ni son test")
            continue
        lines = changed_lines(wt, rebased, new, path)
        if not lines:
            problems.append(f"{path} : changé sans ligne lisible")
        for x in lines:
            m = REPARENT_LINES[kind].fullmatch(x[1:])
            got = m and (m.groupdict().get("id") or m.groupdict().get("rid"))
            if not m or (got != s["main"] if x[0] == "+" else got not in s["parents"]):
                problems.append(f"{path} : ligne refusée ({x[:80]})")
                break
    problems += [f"{p} illisible par ast" for p in after["unread"] if p in after["release"]]
    for d, s in before["shape"].items():
        now = after["shape"].get(d, {})
        if s["main"] and (now.get("root") != s["root"] or now.get("parents") != [s["main"]]):
            problems.append(f"racine {s['root']} pas posée sur la tête de main {s['main']}")
        base_revs = before["base_graph"].get(d, {})
        s["skipped"] = sorted(ancestors(base_revs, [s["main"]]) - ancestors(base_revs, s["parents"])) if s["main"] else []
    problems += [f"{len(h)} têtes Alembic dans {d} ({', '.join(h)})" for d, h in after["forks"].items()]
    return problems, before["shape"], rebased, new, run("diff", "--no-color", "--no-ext-diff", rebased, new, cwd=wt).stdout


def reparent(version: str, old: str, *, wt) -> dict:
    """Push the session's re-parent (straightener.md step 1), HEAD in `wt`:
    reparent_check first. Refused, or the commit or the push failing: the
    worktree back at `old`, nothing pushed, status refused | failed with
    `why`. Else it pushes what Security reads, not the session's commits
    (improve-2026-10-25-d5): the script's rebase of `old` plus one commit of
    its own (`commit-tree`, the checkout's identity) carrying the tree of the
    HEAD reparent_check checked, never one read after it, so `git show` of it
    is the mailed diff; that tree equal to the rebase's: the rebase alone, no
    empty commit. The session's commits, merges and removed files stay in the
    worktree, which ends detached on the pushed commit, and the checkout's
    local branch, if there is one, is moved onto it (improve-2026-10-26-d3:
    nothing pushed by that name brings them back); another worktree holding
    it, git refuses: still done, a `left` line names it; when it carries
    commits `git cherry <new> <branch>` finds nowhere in the push (a session
    that took the name with `checkout -B`, improve-2026-10-31-d6), the line
    counts them and says never to push it by its name. Pushed: one
    release.reparent event and one mail to the governor (a hidden `.part`
    then os.replace: bin/tick only reads *.md) with that diff, Security's
    read before main; status done with `what` for `done` and `left`, `head`
    the pushed commit."""
    br = RS.branch(version)
    RS.git("fetch", "-q", "origin", "main", br, cwd=wt)
    problems, shape, rebased, checked, diff = reparent_check(wt, old)
    status, new = ("refused" if problems else "done"), rebased
    roots = ", ".join(f"{s['root']} ← {s['main']}" for s in shape.values())
    if not problems and RS.git("rev-parse", f"{checked}^{{tree}}", cwd=wt) != RS.git("rev-parse", f"{rebased}^{{tree}}", cwd=wt):
        made = run("commit-tree", f"{checked}^{{tree}}", "-p", rebased, "-m",
                   f"Re-parent the release's Alembic root on main's head ({roots})\n\n"
                   f"release_sync.py reparent {version}: old {old}, rebased on origin/main {rebased}", cwd=wt)
        if made.returncode != 0:
            status, problems = "failed", [f"commit-tree refusé : {(made.stderr or made.stdout).strip()[:200]}"]
        new = made.stdout.strip()
    if not problems:
        push = run("push", "-q", f"--force-with-lease={br}:{old}", "origin", f"{new}:refs/heads/{br}", cwd=wt)
        if push.returncode != 0:
            status, problems = "failed", [f"push --force-with-lease refusé : {push.stderr.strip()[:200]}"]
    if problems:
        why = f"{br} : re-parentage refusé ({' ; '.join(problems)}) ; worktree remis à {old[:9]}, rien poussé"
        run("checkout", "-q", "--detach", old, cwd=wt)
        event("release.reparent", version=version, old=old, new=old, left=[why])
        return {"status": status, "head": old, "why": why}
    run("checkout", "-q", "--detach", new, cwd=wt)
    moved = None
    if run("show-ref", "--verify", "--quiet", f"refs/heads/{br}", cwd=wt).returncode == 0:
        moved = run("branch", "-f", br, new, cwd=wt)
    what = (f"{br} : migration re-parentée ({roots}), contrôle `release_sync.py reparent` passé, push --force-with-lease "
            + ("du rebase refait par le script, tel quel" if new == rebased
               else "du rebase refait par le script et d'un commit portant l'arbre contrôlé")
            + f" : {old[:9]} → {new[:9]}")
    left = [{"check": "other", "why": f"migration re-parentée ({roots}) : Security relit avant main le diff contre le rebase de "
                                     f"{old[:9]} refait par le script ({rebased[:9]} → {new[:9]}, dans le mail ; "
                                     "L5 § Protected paths)", "who": "governor", "refs": []}]
    if moved is not None and moved.returncode != 0:
        msg = (moved.stderr or moved.stdout).strip()[:400]   # git's message names the worktree: cut at 200 it lost that path (French git, /private/var)
        n = run("cherry", new, br, cwd=wt).stdout.split().count("+")
        s = "s" if n > 1 else ""
        left.append({"check": "other", "why": (f"la branche locale {br} porte {n} commit{s} non poussé{s} (git cherry {new[:9]} {br}) "
                                               f"et une autre worktree la tient : ne jamais la pousser par son nom ; {msg}" if n
                                               else f"la branche locale {br} n'a pas été déplacée sur {new[:9]} : {msg}"),
                     "who": "governor", "refs": []})
    skipped = sorted({x for s in shape.values() for x in s["skipped"]})
    if skipped:
        left.append({"check": "other", "why": f"une stack ou un staging qui a déjà appliqué la chaîne de la release saute "
                                              f"les migrations de main {', '.join(skipped)} (#2906 §5)", "who": "governor", "refs": []})
    event("release.reparent", version=version, old=old, new=new, rebased=rebased, left=[x["why"] for x in left])
    box = RS.HOME / "runtime/mailboxes/governor"
    box.mkdir(parents=True, exist_ok=True)
    name = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-reparent-{version}.md"
    tmp = box / f".{name}.part"   # bin/tick only reads *.md
    tmp.write_text("from: straighten\n\n" + what + ".\n\n" + "\n".join(f"- {x['why']}" for x in left)
                   + f"\n\nLe diff ({rebased[:9]} → {new[:9]}) :\n\n```diff\n{diff}```\n")
    os.replace(tmp, box / name)
    return {"status": "done", "head": new, "what": what, "left": left}


def open_prs(repo: str, br: str) -> list[dict]:
    """Open PRs onto `br`; a gh failure, timeout or unreadable answer is a
    RuntimeError, so bin/straighten's scan skips this sync and goes on."""
    try:
        out = subprocess.run(["gh", "pr", "list", "-R", repo, "--base", br, "--state", "open", "--limit", "100",
                              "--json", "number,headRefName,body,closingIssuesReferences,reviewDecision"],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError(f"gh pr list --base {br}: {e}") from e
    if out.returncode != 0:
        raise RuntimeError(f"gh pr list --base {br}: {out.stderr.strip()[:300]}")
    try:
        return json.loads(out.stdout)
    except ValueError as e:
        raise RuntimeError(f"gh pr list --base {br}: unreadable answer ({e})") from e


def holder(p: dict, running: list[dict]) -> str:
    """The role of a running session that holds the PR, or ""."""
    names = {f"{h}-{n}" for h in HOLDERS for n in (p["number"], *RS.linked_issues(p))}
    for s in running:
        scope = s.get("scope") if isinstance(s.get("scope"), dict) else {}
        if {s.get("role") or "", *(scope.get("items") or [])} & names:
            return s.get("role") or "?"
    return ""


def ci_red(n: int) -> bool:
    """The PR's latest ci-fast in the verify queue's results is red."""
    found = []
    for f in (RS.HOME / "runtime/verify/results").glob(f"*-pr{n}-*.json"):
        try:
            r = json.loads(f.read_text())
            found.append((f.stat().st_mtime, r))
        except (OSError, ValueError):
            continue
    fast = [(t, r) for t, r in found if isinstance(r, dict) and r.get("pr") == n and r.get("mode") == "fast"]
    return bool(fast) and max(fast, key=lambda x: x[0])[1].get("status") == "red"


def approved(p: dict) -> bool:
    """An APPROVED review, or his latest console verdict on the PR is approve."""
    if p.get("reviewDecision") == "APPROVED":
        return True
    n, said = p["number"], []
    for f in [*RS.INBOX.glob("*.md"), *RS.INBOX.glob("to-*/*.md"), *(RS.INBOX / "processed").glob("*.md")]:
        try:
            meta, body = RS.frontmatter(f.read_text(errors="replace"))
            mtime = f.stat().st_mtime
        except OSError:
            continue
        if meta.get("pr") == str(n) and meta.get("verdict") in VERDICTS:
            at = RS._when(meta.get("at", ""))
            said.append({"verdict": meta["verdict"], "at": at.timestamp() if at else mtime, "body": body})
    # An approve with a note is waiting for the governor's read, still an approve here.
    return VD.may_merge(sorted(said, key=lambda v: v["at"]), notes_block=False)


def verify(n: int) -> str:
    """Queue a ci-fast of the PR's worktree head: its id; raises when refused."""
    out = subprocess.run([str(RS.HOME / "bin/verify"), "request", str(n), "--no-wait"],
                         capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise RuntimeError((out.stderr or out.stdout).strip()[:300] or f"rc={out.returncode}")
    try:
        return str(json.loads(out.stdout).get("id") or "?")
    except (ValueError, AttributeError):
        return out.stdout.strip()[:80] or "?"


def review_holds(old: str, prev: str, new: str, cur: str, cwd) -> tuple[bool, str]:
    """(`=` on every commit, what range-diff said) between the PR before and after."""
    out = run("range-diff", f"{old}..{prev}", f"{new}..{cur}", cwd=cwd)
    if out.returncode != 0:
        return False, f"range-diff a échoué : {out.stderr.strip()[:200]}"
    marks = [m[1] for line in out.stdout.splitlines() if (m := RANGE_PAIR.match(line))]
    if all(k == "=" for k in marks):
        return True, f"« = » sur {len(marks)} commit(s)"
    return False, ", ".join(f"{marks.count(k)} « {k} »" for k in "=!<>" if k in marks)


def event(kind: str, **data) -> None:
    """One event in memory/log/events/<Paris day>.jsonl, as bin/observe writes them."""
    d = datetime.now(PARIS)
    (RS.HOME / "memory/log/events").mkdir(parents=True, exist_ok=True)
    with open(RS.HOME / "memory/log/events" / f"{d.date().isoformat()}.jsonl", "a") as f:
        f.write(json.dumps({"ts": d.isoformat(timespec="seconds"), "kind": kind, **data}, ensure_ascii=False) + "\n")


def wall_path(version: str) -> Path:
    return RS.HOME / "runtime/sync" / f"{version}.wall"


def watched(files: list[str]) -> list[str]:
    """The paths main must not touch for a wall to hold: its files, plus the
    `versions/` folder of a migration (a new head on main changes a fork)."""
    dirs = {str(PurePosixPath(f).parent) for f in files if PurePosixPath(f).parent.name == "versions"}
    return sorted(set(files) | dirs)


def main_sha(wt) -> str:
    """origin/main's sha in the worktree (the one sync() just fetched), "" if none."""
    return run("rev-parse", "-q", "--verify", "origin/main", cwd=wt).stdout.strip()


def keep_wall(version: str, res: dict) -> None:
    """The wall a sync-<key> session is started on: a conflict's head, files and
    res["main"] (main_sha() read right after sync()). Anything else, none kept."""
    p = wall_path(version)
    main = res.get("main") or ""
    if res.get("status") != "conflict" or not res.get("files") or not res.get("head") or not main:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = {"version": version, "head": res["head"], "files": sorted(res["files"]), "main": main,
           "at": datetime.now(PARIS).isoformat(timespec="seconds")}
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False) + "\n")
    tmp.replace(p)


def wall_unchanged(version: str, res: dict, wt) -> str:
    """Whether sync()'s stop `res` is the kept wall: a conflict, the same head
    and files, origin/main touching none of watched(files) since the kept sha.
    Its reason when it is, "" otherwise (a session as before)."""
    try:
        w = json.loads(wall_path(version).read_text())
        head, files, main = w["head"], w["files"], w["main"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    if not (isinstance(head, str) and isinstance(main, str) and isinstance(files, list) and files
            and all(isinstance(f, str) and f for f in files)):
        return ""
    if res.get("status") != "conflict" or res.get("head") != head or sorted(res.get("files") or []) != sorted(files):
        return ""
    now = main_sha(wt)
    diff = run("diff", "--name-only", main, now, "--", *watched(files), cwd=wt) if now else None
    if diff is None or diff.returncode != 0 or diff.stdout.strip():
        return ""
    return (f"mur inchangé depuis {w.get('at') or '?'} : {RS.branch(version)} à {head[:9]}, "
            f"bute sur {', '.join(files)}, que main n'a pas touchés ({main[:9]} → {now[:9]}) ; pas de session")

def sync_pr(p: dict, br: str, old: str, new: str, checkout: str, done: list, left: list) -> bool:
    """One open PR rebased onto the new branch (step 2–4): True once pushed."""
    n, head = p["number"], p.get("headRefName") or ""
    path = Path(checkout) / ".claude/worktrees" / head
    try:
        RS.git("fetch", "-q", "origin", f"+refs/heads/{head}:refs/remotes/origin/{head}", cwd=checkout)
        if not path.is_dir():
            RS.git("worktree", "add", "-q", str(path), head, cwd=checkout)
        prev, there = RS.git("rev-parse", "HEAD", cwd=path), RS.git("rev-parse", f"origin/{head}", cwd=path)
    except RuntimeError as e:
        left.append({"check": "rebase", "why": f"#{n} ({head}) : worktree indisponible : {e}", "who": "governor", "refs": [n]})
        return False
    if run("status", "--porcelain", "--untracked-files=no", cwd=path).stdout.strip():
        left.append({"check": "rebase", "why": f"#{n} : son worktree {path} a des changements non commités, pas rebasée",
                     "who": "governor", "refs": [n]})
        return False
    if prev != there:
        left.append({"check": "rebase", "why": f"#{n} : son worktree est à {prev[:9]}, pas à origin/{head} ({there[:9]}), pas rebasée",
                     "who": "governor", "refs": [n]})
        return False
    if run("merge-base", "--is-ancestor", new, "HEAD", cwd=path).returncode == 0:
        done.append({"check": "rebase", "what": f"#{n} ({head}) déjà sur {br} ({new[:9]}), rien poussé", "refs": [n]})
        return False
    try:
        base = RS.git("merge-base", "HEAD", old, cwd=path)
    except RuntimeError as e:
        left.append({"check": "rebase", "why": f"#{n} : pas de base commune avec {old[:9]} : {e}", "who": "governor", "refs": [n]})
        return False
    stop = rebase(path, "--onto", new, base)
    if stop:
        files, err = stop
        left.append({"check": "rebase", "why": (f"#{n} : rebase --onto {br} en conflit dans {', '.join(files)} ; abandonné, rien poussé"
                                                if files else f"#{n} : rebase --onto {br} a échoué : {err}"),
                     "who": "governor", "refs": [n]})
        return False
    cur = RS.git("rev-parse", "HEAD", cwd=path)
    push = run("push", "-q", f"--force-with-lease={head}:{prev}", "origin", f"HEAD:{head}", cwd=path)
    if push.returncode != 0:
        run("reset", "-q", "--hard", prev, cwd=path)   # clean at prev before: as found
        left.append({"check": "rebase", "why": f"#{n} : push --force-with-lease refusé : {push.stderr.strip()[:200]}",
                     "who": "governor", "refs": [n]})
        return False
    done.append({"check": "rebase", "what": f"#{n} ({head}) rebasée --onto {br}, push --force-with-lease : {prev[:9]} → {cur[:9]}",
                 "refs": [n]})
    holds, said = review_holds(old, prev, new, cur, path)
    if holds:
        done.append({"check": "other", "what": f"revue tient : #{n}, range-diff {said}", "refs": [n]})
    else:
        left.append({"check": "other", "why": f"#{n} re-revue : range-diff {said}", "who": "governor", "refs": [n]})
    why = "dernier ci-fast rouge" if ci_red(n) else "approuvée, attend son merge" if approved(p) else ""
    if why:
        try:
            done.append({"check": "other", "what": f"#{n} re-vérifiée ({why}) : bin/verify request {verify(n)}", "refs": [n]})
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            left.append({"check": "other", "why": f"#{n} ({why}) : bin/verify request refusé : {e}", "who": "governor", "refs": [n]})
    return True


def sync(version: str, old: str, *, wt, checkout: str, repo: str) -> dict:
    """§ Mode sync steps 1–4 for one release or auto lot. Returns {status: done |
    conflict | failed, head, files, why, summary}; on done, <key>.sync.json
    written. Raises RuntimeError when GitHub can't list its PRs (nothing touched:
    the request waits for the next tick)."""
    br = RS.branch(version)
    prs = open_prs(repo, br)
    RS.git("fetch", "-q", "origin", "main", br, cwd=wt)
    RS.git("checkout", "-q", "--detach", old, cwd=wt)
    behind = RS.git("rev-list", "--count", "HEAD..origin/main", cwd=wt)
    stop = rebase(wt, "origin/main")
    if stop:
        files, err = stop
        why = (f"{br} : git rebase origin/main en conflit dans {', '.join(files)} ; abandonné, rien poussé, aucune PR touchée"
               if files else f"{br} : git rebase origin/main a échoué : {err}")
        event("release.sync", version=version, old=old, new=old, prs=[], left=[why])
        return {"status": "conflict" if files else "failed", "head": old, "files": files, "why": why}
    new = RS.git("rev-parse", "HEAD", cwd=wt)
    if new == old:
        done = [{"check": "rebase", "what": f"{br} déjà à jour sur origin/main, rien poussé", "refs": []}]
    else:
        f = fork(wt)
        if f["forks"]:   # a main already forked is not the release's business; a new folder may have one head
            shape = " ; ".join(f"main 1 tête {s['main'] or '(aucune)'}, la release 1 racine {s['root']} ← "
                               f"{', '.join(s['parents']) or 'rien'}" for s in f["shape"].values())
            why = (f"{br} : " + " ; ".join(f"{len(h)} têtes Alembic après le rebase ({', '.join(h)})" for h in f["forks"].values())
                   + f" ; migrations de la release : {', '.join(f['release'])} ; "
                   + (f"pas re-parentable par la session : {' ; '.join(f['problems'])}" if f["problems"]
                      else f"re-parentable ({shape}) par `release_sync.py reparent`")
                   + " ; abandonné, rien poussé, aucune PR touchée")
            run("checkout", "-q", "--detach", old, cwd=wt)
            event("release.sync", version=version, old=old, new=old, prs=[], left=[why])
            return {"status": "conflict", "head": old, "files": f["release"], "why": why}
        unread = f["unread"]
        push = run("push", "-q", f"--force-with-lease={br}:{old}", "origin", f"HEAD:{br}", cwd=wt)
        if push.returncode != 0:
            why = f"{br} : push --force-with-lease refusé ({old[:9]} → {new[:9]}) : {push.stderr.strip()[:200]}"
            run("checkout", "-q", "--detach", old, cwd=wt)
            event("release.sync", version=version, old=old, new=old, prs=[], left=[why])
            return {"status": "failed", "head": old, "files": [], "why": why}
        done = [{"check": "rebase", "what": f"{br} rebasée sur origin/main ({behind} commit(s) de retard), "
                                            f"push --force-with-lease : {old[:9]} → {new[:9]}"
                                            + (f" ; ignoré(s), illisible(s) par ast : {', '.join(unread)}" if unread else ""),
                 "refs": []}]
    left, rebased = [], []
    running = RS.running_records()
    for p in sorted(prs, key=lambda p: p["number"]):
        if role := holder(p, running):
            left.append({"check": "rebase", "why": f"#{p['number']} sautée : session {role} en cours ; la prochaine sync la prend",
                         "who": "governor", "refs": [p["number"]]})
        elif sync_pr(p, br, old, new, checkout, done, left):
            rebased.append(p["number"])
    summary = (f"{br} {'déjà à jour' if new == old else 'rebasée sur main'} par script ; "
               + (f"{len(rebased)} PR rebasée(s) sur {len(prs)} ouverte(s)" if prs else "aucune PR ouverte dessus")
               + (f", {len(left)} point(s) laissé(s) au gouverneur." if left else "."))
    doc = {"version": version, "generated_at": datetime.now(PARIS).isoformat(timespec="seconds"), "head": new,
           "summary": summary, "done": done, "left": left, "by": "script"}
    (RS.STRAIGHTEN / f"{version}.sync.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    event("release.sync", version=version, old=old, new=new, prs=rebased, left=[x["why"] for x in left])
    return {"status": "done", "head": new, "files": [], "why": "", "summary": summary}


if __name__ == "__main__":
    # The straightener's commands, in the release's worktree (straightener.md step 1).
    import sys
    if sys.argv[1:2] == ["heads"] and len(sys.argv) == 2:
        out = {k: v for k, v in fork(Path.cwd()).items() if k not in ("graph", "base_graph", "base_files")}
        print(json.dumps(out, ensure_ascii=False, indent=2))
    elif sys.argv[1:2] == ["reparent"] and len(sys.argv) == 4:
        res = reparent(sys.argv[2], sys.argv[3], wt=Path.cwd())
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res["status"] == "done" else 1)
    else:
        sys.exit("usage: release_sync.py heads | reparent <version> <old>   (in the release's worktree)")
