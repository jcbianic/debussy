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
   folder (alembic_heads: main gained a migration since the release chained
   its own, improve-2026-10-25-d3) is a `conflict` too, with the release's
   migrations absent from main: nothing pushed, the worktree back at `old`.
   Else `git push --force-with-lease=<branch>:<old> origin HEAD:<branch>`.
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

Writes <key>.sync.json (straightener.md's format, plus "by": "script") and one
release.sync event {version, old, new, prs, left} in memory/log/events/. An
auto lot (auto-<lot>) the same on auto/<lot>: its PR to main is never listed nor
touched. Paths come from release_steps at call time (RS.HOME, RS.STRAIGHTEN,
RS.INBOX), so tests/support.py tmp_home covers them.
"""
import ast
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo

import release_steps as RS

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


def alembic_heads(wt, rev: str) -> tuple[dict[str, list[str]], set[str], list[str]]:
    """Tree `rev`'s Alembic heads by `versions/` folder (every `*/versions/*.py`,
    no product path): ({folder: [heads]}, its migration files, the files ast
    can't read). `revision` and `down_revision` are literals (a tuple: several
    parents); a head is a revision no other one cites. A file whose aren't
    literals is skipped; one with no `revision` is not a migration."""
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
        graph.setdefault(str(p.parent), {})[ids["revision"]] = parents
    heads = {}
    for folder, revs in graph.items():
        cited = {x for parents in revs.values() for x in parents}
        heads[folder] = sorted(r for r in revs if r not in cited)
    return heads, files, unread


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
            meta, _ = RS.frontmatter(f.read_text(errors="replace"))
            mtime = f.stat().st_mtime
        except OSError:
            continue
        if meta.get("pr") == str(n) and meta.get("verdict") in VERDICTS:
            at = RS._when(meta.get("at", ""))
            said.append((at.timestamp() if at else mtime, meta["verdict"]))
    return bool(said) and max(said)[1] == "approve"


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
        heads, mine, unread = alembic_heads(wt, "HEAD")
        base, theirs, _ = alembic_heads(wt, "origin/main")
        # a main already forked is not the release's business; a new folder may have one head
        forks = [h for d, h in sorted(heads.items()) if len(h) > max(1, len(base.get(d, [])))]
        if forks:
            why = (f"{br} : " + " ; ".join(f"{len(h)} têtes Alembic après le rebase ({', '.join(h)})" for h in forks)
                   + " ; abandonné, rien poussé, aucune PR touchée")
            run("checkout", "-q", "--detach", old, cwd=wt)
            event("release.sync", version=version, old=old, new=old, prs=[], left=[why])
            return {"status": "conflict", "head": old, "files": sorted(mine - theirs), "why": why}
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
