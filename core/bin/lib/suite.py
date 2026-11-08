#!/usr/bin/env python3
"""suite — bin/test's parallel runner (run by bin/test, which sets up the hermetic env first).

  suite.py [--fast [FILE…]] [--jobs N] [--record]

The Python tests (tests/**/test_*.py) are discovered once, in this process, as
`unittest discover -s tests -t .` would; each test module is a unit; a module known to be
long (bin/lib/test-durations.json, > SPLIT_S) is cut into chunks of its tests, balanced by
their known durations, each chunk a process that runs its tests in the module's order
(setUpModule and setUpClass run in every chunk, once each). The Node tests (tests/**/*.test.mjs)
are a unit each (`node --test FILE`), run by a fast run too. Units run in their own process, JOBS at a time
(GUILDERY_TEST_JOBS, default the cores), the longest first, each with its own TMPDIR,
stdin closed. Only a failed unit's output is printed, then a recap and the lines bin/land
reads: `Ran N tests in X s` (the Python tests run, all units), `# tests M` (the Node
tests run), `Suite T tests` (the whole suite's count, discovered, whatever ran: what
bin/land compares with the last landing), then OK or FAILED (…).

Extension tests: extensions/<name>/tests/ (it has an __init__.py) is discovered with the core's, as
`extensions.<name>.tests.test_x` (the home is the top level; the unit gets PYTHONPATH = the home, core/src and
every extensions/*/src). A touched file of extensions/<name>/ runs that extension's tests in a fast run.

--fast: only the core (tests/impact.json "core") and the tests the given files touch
(its "map": path → test files; a test file touched is its own test; "none": paths that
touch no test). One path in none of them, or in "full": the whole suite, said. No FILE:
the files changed since the merge-base with main, committed or not. A fast run that
really is one prints `bin/test: fast run, K of U units` (bin/land runs the full suite
in the background after the merge when it sees it).

--record: rewrite bin/lib/test-durations.json with this run's durations (a full run).

Exit: 0 all passed; 128+n if a unit was killed by signal n (bin/land runs it again);
else 1 if a Python unit failed, else the Node unit's code.
"""
import argparse
import fnmatch
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import testqueue  # noqa: E402

ROOT = Path.cwd()
HOME = ROOT.parent            # the tree's root (guildery.conf, extensions/): core/ sits in it
EXT = HOME / "extensions"     # extensions/<name>/tests/ holds extension <name>'s own tests
DURATIONS = ROOT / "bin/lib/test-durations.json"
IMPACT = ROOT / "tests/impact.json"
SPLIT_S = 15        # a module known to take longer is cut into chunks of its tests…
CHUNK_S = 12        # …of about this many seconds of tests each (its fixtures run in every chunk)
UNKNOWN_S = 10      # a module never timed is scheduled as if it took this long

class Unit:
    """A process: a module (target = [module]), a chunk of a long module's tests (target = their
    ids, in the module's order), or a Node test file."""
    def __init__(self, uid, kind, target, path, count, est):
        self.uid, self.kind, self.target, self.path, self.count, self.est = uid, kind, target, path, count, est
        self.rc = None
        self.out = ""
        self.secs = 0.0
        self.ran = 0
        self.stats = {}
        self.tests = {}   # test id → seconds, from unittest --durations

    def is_ext(self):
        return self.path.startswith("extensions/")

    def cmd(self):
        if self.kind == "node":
            return ["node", "--test", *(str(HOME / t) if t.startswith("extensions/") else t for t in self.target)]
        return [sys.executable, "-m", "unittest", "--durations", "0", *self.target]

    def env(self):
        """An extension's unit sees the home (its dotted module name starts at `extensions`) and the packages
        of core and of every extension, as pyrun and the gateway put them; a core unit sees none of that."""
        if not self.is_ext():
            return {}
        paths = [str(HOME), str(ROOT / "src"), *map(str, sorted(EXT.glob("*/src")))]
        return {"PYTHONPATH": os.pathsep.join(paths + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else []))}


def leaves(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from leaves(t)
        else:
            yield t


def discover():
    """(module → its test ids in run order, the modules that failed to load): every Python test,
    as discover finds it. A module that fails to import counts one (its unit reruns it whole)."""
    sys.path.insert(0, str(ROOT))
    sys.path.insert(1, str(HOME))
    loader = unittest.TestLoader()
    # discover() imports every module here: what they print at import is not the runner's output.
    with open(os.devnull, "w") as null:
        saved = sys.stdout
        sys.stdout = null
        try:
            suite = loader.discover("tests", pattern="test_*.py", top_level_dir=str(ROOT))
        finally:
            sys.stdout = saved
    suites = [suite]
    for tests in sorted(EXT.glob("*/tests")):   # extensions/<name>/tests: module names start at `extensions.` (top level = the home)
        if not tests.is_dir() or not (tests / "__init__.py").is_file():
            continue
        with open(os.devnull, "w") as null:
            saved = sys.stdout
            sys.stdout = null
            try:
                suites.append(loader.discover(str(tests), pattern="test_*.py", top_level_dir=str(HOME)))
            finally:
                sys.stdout = saved
    mods, broken = {}, set()
    for t in (t for s in suites for t in leaves(s)):
        if type(t).__module__ == "unittest.loader":   # _FailedTest: an import or load error
            mod = t._testMethodName
            broken.add(mod)
        else:
            mod = type(t).__module__
        mods.setdefault(mod, []).append(t.id())
    return mods, broken


def mod_path(mod):
    return mod.replace(".", "/") + ".py"


def module_of(u):
    return u.path[:-3].replace("/", ".") if u.kind == "py" else u.path


def node_files():
    core = [str(p.relative_to(ROOT)) for p in (ROOT / "tests").rglob("*.test.mjs")]
    ext = [str(p.relative_to(HOME)) for p in EXT.glob("*/tests/**/*.test.mjs")]
    return sorted(core + ext)


def load_json(p, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def make_units(mods, broken, table):
    """The units, each with its estimated seconds (table: bin/lib/test-durations.json)."""
    known, tests = table.get("modules", {}), table.get("tests", {})
    units = []
    for mod, ids in sorted(mods.items()):
        path = mod_path(mod)
        info = known.get(mod, {})
        total = info.get("secs", UNKNOWN_S)
        if mod in broken or total <= SPLIT_S or len(ids) < 2:
            units.append(Unit(mod, "py", [mod], path, len(ids), total))
            continue
        fixture = min(info.get("fixture", 0), total)
        timed = {i: tests[i] for i in ids if i in tests}
        rest = [i for i in ids if i not in timed]
        each = max(0.0, total - fixture - sum(timed.values())) / len(rest) if rest else 0.0
        est = {i: timed.get(i, each) for i in ids}
        k = min(len(ids), max(1, -(-int(total - fixture) // CHUNK_S)))
        bins = [[0.0, []] for _ in range(k)]
        for i in sorted(ids, key=lambda i: -est[i]):   # longest first, into the lightest chunk
            b = min(bins, key=lambda b: b[0])
            b[0] += est[i]
            b[1].append(i)
        order = {i: n for n, i in enumerate(ids)}
        for n, (load, chunk) in enumerate(b for b in bins if b[1]):
            chunk.sort(key=order.get)
            units.append(Unit(f"{mod}#{n + 1}/{k}", "py", chunk, path, len(chunk), fixture + load))
    for f in node_files():
        units.append(Unit(f, "node", [f], f, 0, known.get(f, {}).get("secs", UNKNOWN_S)))
    return units


def glob_match(path, pat):
    if pat.endswith("/"):
        return path.startswith(pat)
    if any(c in pat for c in "*?["):
        return fnmatch.fnmatchcase(path, pat)
    return path == pat


def changed_files():
    def git(*a):
        r = subprocess.run(["git", *a], capture_output=True, text=True)
        return r.stdout.split("\n") if r.returncode == 0 else []
    base = (git("merge-base", "main", "HEAD") or [""])[0]
    files = git("diff", "--name-only", "--no-renames", base) if base else []
    files += git("ls-files", "--others", "--exclude-standard")
    return sorted({f for f in files if f})


def extension_tests(f, test_paths):
    """The tests of extension X when f is in extensions/X/ (its own tests dir, or anything else of it): every test file
    under extensions/X/tests/. Empty for a path of no extension, or of an extension with no tests."""
    parts = f.split("/")
    if len(parts) < 3 or parts[0] != "extensions":
        return set()
    prefix = f"extensions/{parts[1]}/tests/"
    return {p for p in test_paths if p.startswith(prefix)}


def impacted(files, impact, test_paths):
    """(test files to run, None) or (None, reason for the full suite)."""
    if not files:
        return None, "no changed file"
    files = [f[5:] if f.startswith("core/") else f for f in files]   # impact.json names the paths as before core/
    want = set(impact.get("core", []))
    unmapped = []
    for f in files:
        if any(glob_match(f, p) for p in impact.get("full", [])):
            return None, f"{f} asks for the full suite"
        if f in test_paths:
            want.add(f)
            continue
        hit = [tests for pat, tests in impact.get("map", {}).items() if glob_match(f, pat)]
        own = extension_tests(f, test_paths)   # a file of an extension runs that extension's tests, whatever the map says
        if own:
            hit.append(sorted(own))
        if hit:
            for tests in hit:
                want.update(tests)
        elif not any(glob_match(f, p) for p in impact.get("none", [])):
            unmapped.append(f)
    if unmapped:
        more = f" (+{len(unmapped) - 3})" if len(unmapped) > 3 else ""
        return None, f"unmapped path(s) {', '.join(unmapped[:3])}{more}"
    return want, None


WALL_BUDGET_S = 60
RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)
DURATION = re.compile(r"^([\d.]+)s\s+\S+ \((\S+)\)$", re.M)
RESULT = re.compile(r"^(OK|FAILED)(?: \((.*)\))?\s*$", re.M)
NODE_N = re.compile(r"^(?:ℹ|#) (tests|pass|fail|skipped|todo|cancelled) (\d+)$", re.M)

procs = {}
procs_lock = threading.Lock()
stopping = threading.Event()


def run_unit(u, tmp_root):
    if stopping.is_set():
        return u
    tmp = tempfile.mkdtemp(prefix="gt", dir=tmp_root)
    env = dict(os.environ, TMPDIR=tmp, GUILDERY_TEST_QUEUE="off", **u.env())   # a nested bin/test already runs inside this run's slot
    t0 = time.monotonic()
    p = subprocess.Popen(u.cmd(), cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    with procs_lock:
        procs[p.pid] = p
    u.out, _ = p.communicate()
    with procs_lock:
        procs.pop(p.pid, None)
    u.rc, u.secs = p.returncode, time.monotonic() - t0
    shutil.rmtree(tmp, True)
    if u.kind == "py":
        m = RAN.findall(u.out)
        u.ran = int(m[-1]) if m else 0
        u.tests = {i: float(t) for t, i in DURATION.findall(u.out)}
        r = RESULT.findall(u.out)
        if r and r[-1][1]:
            for kv in r[-1][1].split(","):
                k, _, v = kv.strip().partition("=")
                if v.isdigit():
                    u.stats[k] = u.stats.get(k, 0) + int(v)
    else:
        for k, v in NODE_N.findall(u.out):
            u.stats[k] = int(v)
        u.ran = u.stats.get("tests", 0)
    return u


def schedule(units, jobs, tmp_root):
    """Run the units, the longest first, `jobs` at a time; return them all."""
    queue = list(units)
    qlock = threading.Lock()

    def worker():
        while not stopping.is_set():
            with qlock:
                if not queue:
                    return
                u = queue.pop(0)
            run_unit(u, tmp_root)
            if u.rc is not None and u.rc < 0:
                stopping.set()   # killed by a signal: the run is interrupted, as a whole
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, jobs))]
    for t in threads:
        t.start()
    for t in threads:
        while t.is_alive():
            t.join(0.2)
    return units


def stop(signum, _frame):
    stopping.set()
    with procs_lock:
        for p in procs.values():
            try:
                p.send_signal(signum)
            except OSError:
                pass
    sys.exit(128 + signum)


def record(done, old):
    """bin/lib/test-durations.json from a whole run's green units (a failed one keeps its old entry): per module its seconds run alone
    (fixtures once + its tests) and its fixtures' (the process, imports, setUp*Class/Module: a
    unit's time its tests' durations do not explain); the tests' own above 0.05 s."""
    rec = {"_doc": "bin/lib/suite.py's scheduling table, from the last `bin/test --record`: per module "
                   "(and Node file) its seconds run whole and its fixtures' seconds, per test its own. "
                   "Only an order and a cut: a stale table slows bin/test, never changes a result.",
           "modules": dict(old.get("modules", {})), "tests": dict(old.get("tests", {}))}
    per = {}
    for u in done:
        m = module_of(u)
        per.setdefault(m, []).append(u)
    for m, us in per.items():
        own = [max(0.0, u.secs - sum(u.tests.values())) for u in us]
        fixture = sum(own) / len(own)
        tests = sum(sum(u.tests.values()) for u in us)
        rec["modules"][m] = {"secs": round(fixture + tests, 1), "fixture": round(fixture, 1)}
        for u in us:
            rec["tests"].update({i: round(t, 2) for i, t in u.tests.items() if t >= 0.05})
    DURATIONS.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    print(f"bin/test: recorded {DURATIONS.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser(prog="bin/test")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--jobs", type=int, default=int(os.environ.get("GUILDERY_TEST_JOBS") or os.cpu_count() or 4))
    ap.add_argument("--record", action="store_true")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, stop)

    t0 = time.monotonic()
    table = load_json(DURATIONS, {})
    mods, broken = discover()
    total = sum(len(ids) for ids in mods.values())
    units = make_units(mods, broken, table)
    fast_note = ""
    if a.fast:
        files = a.files or changed_files()
        want, why = impacted(files, load_json(IMPACT, {}), {u.path for u in units})
        if want is None:
            print(f"bin/test: fast → the full suite: {why}")
        else:
            # The Node units always: their count is only known by running them (Suite's total).
            picked = [u for u in units if u.path in want or u.kind == "node"]
            fast_note = f"bin/test: fast run, {len(picked)} of {len(units)} units ({len(files)} file(s) touched)"
            units = picked
    units.sort(key=lambda u: -u.est)
    slot = testqueue.acquire(testqueue.priority_of())   # one run at a time on the machine; the wait is not the run's time
    t0 = time.monotonic()
    tmp_root = tempfile.mkdtemp(prefix="gts")
    try:
        schedule(units, a.jobs, tmp_root)
    finally:
        shutil.rmtree(tmp_root, True)
        if slot:
            slot.release()
    secs = time.monotonic() - t0

    done = [u for u in units if u.rc is not None]
    failed = [u for u in done if u.rc != 0]
    for u in failed:
        print(f"\n===== {u.uid} ({u.kind}, exit {u.rc}, {u.secs:.1f} s) =====")
        print(u.out.rstrip())
    py = [u for u in done if u.kind == "py"]
    nd = [u for u in done if u.kind == "node"]
    stats = {}
    for u in py:
        for k, v in u.stats.items():
            stats[k] = stats.get(k, 0) + v
    node_n = sum(u.ran for u in nd)
    slow = sorted(done, key=lambda u: -u.secs)[:5]
    print(f"\nbin/test: {len(done)} of {len(units)} units, {a.jobs} jobs, {secs:.1f} s;"
          f" slowest: {', '.join(f'{u.uid} {u.secs:.0f}s' for u in slow)}")
    if fast_note:
        print(fast_note)
    if failed:
        print(f"bin/test: {len(failed)} unit(s) failed: {', '.join(u.uid for u in failed)}")
    print(f"Ran {sum(u.ran for u in py)} tests in {secs:.3f}s")
    if nd:
        print(f"# tests {node_n}")
    print(f"Suite {total + node_n} tests")
    print(f"Suite wall {secs:.0f}s (budget {WALL_BUDGET_S} s)")
    if secs > WALL_BUDGET_S:
        print(f"bin/test: warning: the run took {secs:.0f} s, over the {WALL_BUDGET_S} s budget (not a failure)")
    if a.record and not a.fast:
        record([u for u in done if u.rc == 0], table)
    if not failed:
        print("OK" + (f" ({', '.join(f'{k}={v}' for k, v in sorted(stats.items()))})" if stats else ""))
        return 0
    stats.setdefault("failed units", len(failed))
    print(f"FAILED ({', '.join(f'{k}={v}' for k, v in sorted(stats.items()))})")
    sig = next((u.rc for u in failed if u.rc < 0), None)
    if sig is not None:
        return 128 - sig
    if any(u.kind == "py" for u in failed):
        return 1
    return failed[0].rc


if __name__ == "__main__":
    sys.exit(main())
