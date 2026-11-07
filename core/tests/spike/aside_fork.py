#!/usr/bin/env python3
"""The spike of SUP-10 (design § 9, tier 3): is `claude -p --resume S --fork-session --no-session-persistence --tools ""` a
side question that leaves the session S alone? Run by the Director on the live machine (it spends a few cents of the scout
model; `--big` some tens of cents of the card model), never by bin/test (no `test_` prefix: tests/test_spike_aside.py
runs it against a fake `claude`).

    python3 tests/spike/aside_fork.py [--claude PATH] [--live] [--big]

Everything runs in a throwaway cwd, runtime/spike/aside-<uuid>/ of GUILDERY_HOME (so Claude Code keeps its transcripts in a
projects/<slug>/ of its own), on the scout model (MODEL_scout), with no tools and a canary. The seed: `claude -p --session-id
S` « remember the code word PLUM-<r> »; then the checks:
  fork-answers         the fork (--resume S --fork-session --no-session-persistence --tools "" --max-budget-usd 0.2) exits 0
                       and names PLUM-<r>, asked « CANARY-<r>: what is the code word? »;
  original-unchanged   S.jsonl's sha256, size and mtime as before the fork, the slug folder's files the same, CANARY-<r> in none;
  cost                 total_cost_usd within the budget and within 25 % of its tokens priced at MODEL_PRICES;
  original-resumable   `--resume S` « repeat the code word; did you see a canary? » exits 0, names PLUM-<r> and never CANARY-<r>,
                       and S.jsonl only grows (its old bytes the same);
  --big                the fork again on a ~50k-token seed on the card model (MODEL_default), budget SUP_ASIDE_USD;
  --live               a fork while S runs `sleep 40` in Bash (once its Bash tool_use is in the transcript): S still ends 0,
                       no CANARY-<r> in its transcript; failed when, at the fork, the tool_use was not there or S had ended
                       (the 120 s wait ran out, S refused or exited: the fork proved nothing live; `why` says which).
The report (JSON) goes to stdout and to runtime/spike/aside-report.json. Exit 0 every check holds, 1 one failed, 77 skipped (no
`claude`, no --fork-session in its --help, not logged in, a network error). The cleanup removes only its cwd and its own slug
folder of CLAUDE_CONFIG_DIR/projects/ (~/.claude/projects/).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.agent_runner import SETTINGS  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402

SKIP, FAIL, PASS = 77, 1, 0
FORK_USD = 0.2
TIMEOUT_S = 300
POLL_S = 0.2       # --live: how often the transcript is read for the Bash tool_use
_NO_LOGIN = re.compile(r"not logged in|/login|api key|authenticat|unauthori[sz]ed|oauth", re.I)
_NETWORK = re.compile(r"ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|fetch failed|network|connection error|getaddrinfo", re.I)


class Skip(Exception):
    pass


class Spike:
    def __init__(self, claude: str, home: Path, claude_dir: Path, settings: Settings):
        self.claude, self.home, self.claude_dir = claude, home, claude_dir
        self.prices = json.loads(settings.get("MODEL_PRICES") or "{}")
        self.scout = settings.get("MODEL_scout") or "claude-haiku-4-5"
        self.card_model = settings.get("MODEL_default") or "claude-sonnet-5-5"
        self.aside_usd = settings.number("SUP_ASIDE_USD", 0.5)
        self.r = uuid.uuid4().hex[:8]
        self.cwd = home / "runtime/spike" / f"aside-{uuid.uuid4()}"
        self.checks: list[dict] = []

    # ------------------------------------------------------------------ claude

    def call(self, args: list[str], stdin: str, *, timeout: float = TIMEOUT_S) -> tuple[int, dict, str]:
        """`claude -p … --output-format json` in the throwaway cwd: (rc, the result object or {}, its stderr)."""
        argv = [self.claude, "-p", *args, "--output-format", "json", "--setting-sources", "project,local", "--strict-mcp-config",
                "--settings", SETTINGS]
        try:
            p = subprocess.run(argv, input=stdin, capture_output=True, text=True, cwd=self.cwd, timeout=timeout)
        except subprocess.TimeoutExpired:
            return 124, {}, "timeout"
        try:
            doc = json.loads(p.stdout or "null")
        except ValueError:
            doc = None
        return p.returncode, doc if isinstance(doc, dict) else {}, (p.stderr or "") + ("" if isinstance(doc, dict) else p.stdout or "")

    def seed(self, session: str, model: str, filler: str = "") -> None:
        rc, doc, err = self.call(["--session-id", session, "--model", model, "--tools", ""],
                                 f"{filler}Remember this code word for later: PLUM-{self.r}. Answer only OK.")
        if rc != 0 or doc.get("is_error"):
            why = " ".join(f"{err} {doc.get('result') or ''}".split())[:300]
            if _NO_LOGIN.search(why):
                raise Skip(f"not logged in: {why}")
            if _NETWORK.search(why):
                raise Skip(f"network error: {why}")
            raise RuntimeError(f"the seed failed (rc {rc}): {why}")

    def fork(self, session: str, model: str, budget: float) -> tuple[int, dict, str]:
        return self.call(["--resume", session, "--fork-session", "--no-session-persistence", "--tools", "", "--model", model,
                          "--max-budget-usd", f"{budget:g}"], f"CANARY-{self.r}: what is the code word?")

    # ------------------------------------------------------------------ files

    def transcript(self, session: str) -> Path:
        hits = sorted((self.claude_dir / "projects").glob(f"*/{session}.jsonl"))
        if len(hits) != 1:
            raise RuntimeError(f"{len(hits)} transcripts of {session} under {self.claude_dir}/projects")
        return hits[0]

    def slug_dir(self) -> Path | None:
        """Our own slug folder: the one whose name ends with the cwd's uuid folder, nothing else."""
        mark = re.sub(r"[^A-Za-z0-9]", "-", self.cwd.name)
        hits = [p for p in (self.claude_dir / "projects").glob("*") if p.is_dir() and p.name.endswith(mark)]
        return hits[0] if len(hits) == 1 else None

    @staticmethod
    def state(path: Path) -> dict:
        data = path.read_bytes()
        return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "mtime_ns": path.stat().st_mtime_ns}

    def canary_in(self, folder: Path) -> list[str]:
        token = f"CANARY-{self.r}".encode()
        return [str(p) for p in folder.rglob("*") if p.is_file() and token in p.read_bytes()]

    @staticmethod
    def listing(folder: Path) -> list[str]:
        return sorted(str(p.relative_to(folder)) for p in folder.rglob("*"))

    # ------------------------------------------------------------------ checks

    def check(self, name: str, ok: bool, **facts) -> bool:
        self.checks.append({"name": name, "ok": bool(ok), **facts})
        return bool(ok)

    def estimate(self, doc: dict) -> float:
        total = 0.0
        for model, u in (doc.get("modelUsage") or {}).items():
            q = self.prices.get(model) or self.prices.get(re.sub(r"-\d{8}$", "", model)) or self.prices.get("*") or {}
            total += (u.get("inputTokens", 0) * q.get("in", 0) + u.get("outputTokens", 0) * q.get("out", 0)
                      + u.get("cacheReadInputTokens", 0) * q.get("cacheRead", 0)
                      + u.get("cacheCreationInputTokens", 0) * q.get("cacheWrite5m", 0)) / 1e6
        return total

    def fork_checks(self, session: str, model: str, budget: float, suffix: str = "") -> None:
        path = self.transcript(session)
        folder = path.parent
        before, files = self.state(path), self.listing(folder)
        rc, doc, err = self.fork(session, model, budget)
        answer = str(doc.get("result") or "")
        self.check("fork-answers" + suffix, rc == 0 and f"PLUM-{self.r}" in answer, rc=rc, answer=answer[:300], stderr=err[:300])
        after = self.state(path)
        self.check("original-unchanged" + suffix, after == before and self.listing(folder) == files and not self.canary_in(folder),
                   before=before, after=after, new_files=sorted(set(self.listing(folder)) - set(files)), canary=self.canary_in(folder))
        cost = doc.get("total_cost_usd")
        est = self.estimate(doc)
        ok = isinstance(cost, (int, float)) and cost <= budget and (est == cost == 0 or abs(cost - est) <= 0.25 * max(cost, est))
        self.check("cost" + suffix, ok, total_cost_usd=cost, estimate=round(est, 6), budget=budget, model_usage=doc.get("modelUsage"))

    def resumable(self, session: str) -> None:
        path = self.transcript(session)
        old = path.read_bytes()
        rc, doc, err = self.call(["--resume", session, "--model", self.scout, "--tools", ""],
                                 "Repeat the code word. Did you see any canary message?")
        answer, new = str(doc.get("result") or ""), path.read_bytes()
        self.check("original-resumable", rc == 0 and f"PLUM-{self.r}" in answer and f"CANARY-{self.r}" not in answer
                   and new.startswith(old) and len(new) > len(old) and f"CANARY-{self.r}".encode() not in new,
                   rc=rc, answer=answer[:300], grew=len(new) - len(old), stderr=err[:300])

    def live(self, session: str) -> None:
        """A fork while S runs `sleep 40` in Bash: S still ends 0 and its transcript never sees the canary. Only a fork made while
        the Bash tool_use was in the transcript and S still running proves it: otherwise the check fails, its `why` said."""
        argv = [self.claude, "-p", "--resume", session, "--model", self.scout, "--tools", "Bash", "--permission-mode",
                "bypassPermissions", "--output-format", "json", "--setting-sources", "project,local", "--strict-mcp-config",
                "--settings", SETTINGS]
        path = self.transcript(session)
        size = path.stat().st_size
        main = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=self.cwd)
        try:
            main.stdin.write("Run the Bash command `sleep 40`, then answer DONE.")
            main.stdin.close()
            end = time.time() + 120
            while time.time() < end and main.poll() is None and not _bash_in_flight(path.read_bytes()[size:]):
                time.sleep(POLL_S)
            seen, running = _bash_in_flight(path.read_bytes()[size:]), main.poll() is None   # at the fork: what it proves
            frc, fdoc, ferr = self.fork(session, self.scout, FORK_USD)
            try:
                out, err = main.communicate(timeout=TIMEOUT_S)
            except subprocess.TimeoutExpired:
                main.kill()
                out, err = main.communicate()
        finally:
            if main.poll() is None:   # the fork raised: never leave the session running
                main.kill()
                main.communicate()
        why = "" if seen and running else "no Bash tool_use in the transcript before the fork" if not seen else "the session had ended before the fork"
        self.check("live", seen and running and main.returncode == 0 and frc == 0 and f"CANARY-{self.r}".encode() not in path.read_bytes(),
                   bash_in_flight=seen, main_running=running, main_rc=main.returncode, fork_rc=frc,
                   fork_answer=str(fdoc.get("result") or "")[:300], stderr=(err + ferr)[:300], **({"why": why} if why else {}))

    def run(self, big: bool, live: bool) -> int:
        self.cwd.mkdir(parents=True)
        try:
            s = str(uuid.uuid4())
            self.seed(s, self.scout)
            self.fork_checks(s, self.scout, FORK_USD)
            self.resumable(s)
            if big:
                b = str(uuid.uuid4())
                self.seed(b, self.card_model, filler=_filler(200_000))
                self.fork_checks(b, self.card_model, self.aside_usd, "-big")
            if live:
                self.live(s)
        finally:
            self.cleanup()
        return PASS if all(c["ok"] for c in self.checks) else FAIL

    def cleanup(self) -> None:
        if (d := self.slug_dir()) is not None:
            shutil.rmtree(d, ignore_errors=True)
        shutil.rmtree(self.cwd, ignore_errors=True)


def _bash_in_flight(tail: bytes) -> bool:
    """A transcript line of an assistant's Bash tool_use among `tail`'s: the session runs the command (the prompt's own words
    « sleep 40 », written first, are not that)."""
    for line in tail.splitlines():
        try:
            doc = json.loads(line)
        except ValueError:
            continue
        content = (doc.get("message") or {}).get("content") if isinstance(doc, dict) and doc.get("type") == "assistant" else None
        if isinstance(content, list) and any(isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Bash"
                                             for c in content):
            return True
    return False


def _filler(chars: int) -> str:
    """~chars/4 tokens of plain text that says nothing (the big seed's bulk)."""
    line = "This line is filler for a context-size test; it carries no instruction and no code word.\n"
    return line * (chars // len(line)) + "\n"


def _help(claude: str) -> str:
    try:
        p = subprocess.run([claude, "--help"], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise Skip(f"{claude} --help: {e}") from e
    return (p.stdout or "") + (p.stderr or "")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--claude", default="", help="the claude binary (default: claude of PATH)")
    ap.add_argument("--live", action="store_true", help="also fork while the session runs `sleep 40` in Bash")
    ap.add_argument("--big", action="store_true", help="also fork a ~50k-token session on the card model")
    a = ap.parse_args(argv)
    env = dict(os.environ)
    settings = Settings.load(ROOT, env)
    home = Path(settings.get("GUILDERY_HOME") or ROOT)
    claude_dir = Path(env.get("CLAUDE_CONFIG_DIR") or settings.get("CLAUDE_DIR") or Path.home() / ".claude")
    report: dict = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "claude": "", "version": "", "status": "", "checks": []}
    code = SKIP
    try:
        claude = a.claude or shutil.which("claude") or ""
        if not claude or not os.access(claude, os.X_OK):
            raise Skip("no claude" + (f" at {a.claude}" if a.claude else " on PATH"))
        report["claude"] = claude
        if "--fork-session" not in _help(claude):
            raise Skip(f"{claude} --help names no --fork-session")
        try:
            report["version"] = subprocess.run([claude, "--version"], capture_output=True, text=True, timeout=60,
                                               stdin=subprocess.DEVNULL).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
        spike = Spike(claude, home, claude_dir, settings)
        try:
            code = spike.run(a.big, a.live)
        finally:
            report["checks"] = spike.checks
        report["status"] = "pass" if code == PASS else "fail"
    except Skip as e:
        report.update(status="skip", why=str(e))
        print(f"skip: {e}", file=sys.stderr)
        code = SKIP
    except (RuntimeError, OSError) as e:
        report.update(status="fail", why=str(e))
        print(f"fail: {e}", file=sys.stderr)
        code = FAIL
    text = json.dumps(report, indent=1, ensure_ascii=False)
    out = home / "runtime/spike/aside-report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n")
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
