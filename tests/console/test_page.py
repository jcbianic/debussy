"""The console page's shell (proposal 2026-10-05-d11): index.html only links its
script, style and fonts, each of them a file bin/console serves from bridge/console/.
And what a department's page shows under « KPI » (proposal 2026-10-08-air2): bin/console's
kpis_compute, its value of the day from each source, « non mesuré » when a source fails."""
import json
import re
import unittest
from datetime import datetime, timedelta
from html.parser import HTMLParser
from unittest import mock

from tests.support import ROOT, load_script, tmp_home

SERVER = load_script("console")   # bin/console, for its KPI
CONSOLE = ROOT / "bridge/console"
GENERATED = {"/manifest.webmanifest"}   # answered by bin/console itself, no file behind it


class Shell(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.scripts, self.inline, self.styles = [], [], [], 0
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self._in_script = True
            if a.get("src"):
                self.scripts.append(a["src"])
                self.refs.append(a["src"])
        elif tag == "link" and a.get("href"):
            self.refs.append(a["href"])
        elif tag == "style":
            self.styles += 1

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = False

    def handle_data(self, data):
        if self._in_script and data.strip():
            self.inline.append(data.strip()[:80])


class Page(unittest.TestCase):
    def setUp(self):
        self.page = Shell()
        self.page.feed((CONSOLE / "index.html").read_text())

    def test_no_inline_script_or_style(self):
        # a rebased hunk that puts code back in index.html: it belongs in app.js or console.css
        self.assertEqual(self.page.inline, [])
        self.assertEqual(self.page.styles, 0)

    def test_every_local_reference_is_a_file(self):
        local = [r for r in self.page.refs if r.startswith("/") and r not in GENERATED]
        self.assertIn("/app.js", local)
        self.assertIn("/console.css", local)
        missing = [r for r in local if not (CONSOLE / r.lstrip("/")).is_file()]
        self.assertEqual(missing, [])

    def test_app_js_loads_last(self):
        # app.js reads the globals of the tab scripts and starts the page (connect()): after them
        self.assertEqual(self.page.scripts[-1], "/app.js")

    def test_css_fonts_are_woff2_files(self):
        urls = re.findall(r"url\(([^)]+)\)", (CONSOLE / "console.css").read_text())
        self.assertEqual(len(urls), 3)
        for u in urls:
            with self.subTest(url=u):
                self.assertRegex(u, r"^fonts/[a-z0-9-]+\.woff2$")
                self.assertEqual((CONSOLE / u).read_bytes()[:4], b"wOF2")


def ts(days=0, hours=0) -> str:
    return (datetime.now(SERVER.PARIS) - timedelta(days=days, hours=hours)).isoformat(timespec="seconds")


MAIN_LOG = ("\x1e" + ts(1) + "\tRelease 1.3.13 (#2305)\n\n* fix(a): one (#2214)\n\n"
            '* Revert "test(landing): one mount (#2171)"\n\n* chore(scope): define scope\n'
            "\x1e" + ts(2) + '\tRevert "fix(b): two (#2200)"\n\nThis reverts commit abc.\n'
            "\x1e" + ts(3) + "\tdocs: why we Revert \"x\" sometimes\n")
LEDGER = """# Metrics history

| Release | Date | BE app | CCN>15 | Cov % | BE>600L | FE>500L |
|---|---|---|---|---|---|---|
| _in preparation_ | — | 197478 | 27 | 97.12 | 85 | 87 |
| Δ vs v1.3.11 |  | +42850 | +0 | ? | -1 | +0 |
| v1.3.11 | 2026-10-04 | 154628 | 27 | ? | 86 | 87 |
| v1.3.10 | 2026-10-02 | 154564 | 30 | ? | 88 | 90 |
"""


class KpiSources(unittest.TestCase):
    def test_success_counts_ended_sessions_per_family_and_poste(self):
        since = (datetime.now(SERVER.PARIS) - timedelta(days=6)).date().isoformat()
        s = lambda st, model, role="build-1", days=0: {"status": st, "model_id": model, "role": role, "started_at": ts(days)}   # noqa: E731
        c = SERVER.kpi_success([
            s("done", "claude-opus-5-5"), s("failed", "opus"), s("lost", "claude-sonnet-5-5"),
            s("stopped", "opus"), s("running", "opus"),           # stopped by someone, not over: out
            s("failed", "opus", days=8),                           # before the window: out
            s("done", "sonnet", role="improve-2026-10-08-air2")], since)
        self.assertEqual((c["ok"], c["n"]), (2, 4))
        self.assertEqual(c["models"], {"opus": [1, 2], "sonnet": [1, 2]})
        self.assertEqual(c["types"], {"release": [1, 3], "auto-amélioration": [1, 1]})

    def test_ci_at_review_takes_the_last_result_before_the_review(self):
        r = lambda pr, st, hours, **k: {"pr": pr, "mode": "fast", "status": st, "finished_at": ts(hours=hours), **k}   # noqa: E731
        rev = lambda pr: {"kind": "pr.reviewed", "pr": pr, "ts": ts(hours=5)}   # noqa: E731
        c = SERVER.kpi_ci_at_review([rev(1), rev(2), rev(3), rev(4), rev(5)], [
            r(1, "red", 8), r(1, "green", 6), r(1, "red", 1),      # green before the review; the red after it doesn't count
            r(2, "green", 8), r(2, "red", 6),                       # red last before the review
            r(3, "green", 7, repeat={"series": "s3"}), r(3, "red", 6.5, repeat={"series": "s3"}),
            r(3, "green", 6, repeat={"series": "s3"}),              # a red series is never green
            {"pr": 4, "mode": "full", "status": "green", "finished_at": ts(hours=6)},   # a make ci, not ci-fast
        ])                                                          # 5: never verified
        self.assertEqual((c["green"], c["n"]), (1, 5))
        self.assertEqual(c["miss"], [2, 3, 4, 5])

    def test_main_log_releases_and_reverts(self):
        m = SERVER.kpi_main_log(MAIN_LOG)
        self.assertEqual([r["version"] for r in m["releases"]], ["1.3.13"])
        self.assertEqual([r["subject"][:25] for r in m["reverts"]], ['Revert "test(landing): on', 'Revert "fix(b): two (#220'])

    def test_complexity_reads_the_pending_row_against_the_last_frozen(self):
        c = SERVER.kpi_complexity(LEDGER)
        self.assertEqual(c["now"], {"CCN>15": "27", "BE>600L": "85", "FE>500L": "87"})
        self.assertEqual(c["base"], {"release": "v1.3.11", "CCN>15": "27", "BE>600L": "86", "FE>500L": "87"})
        self.assertIsNone(SERVER.kpi_complexity("| Release | CCN>15 |\n|---|---|\n| v1.3.11 | 27 |\n"))

    def test_lands_count_improvements_only_in_the_window(self):
        today = datetime.now(SERVER.PARIS).date()
        c = SERVER.kpi_lands({"improve-a": {"ts": ts(1)}, "improve-b": {"ts": ts(6)}, "improve-c": {"ts": ts(9)},
                               "land-svc": {"ts": ts(1)}}, today)
        self.assertEqual(c["n"], 2)
        self.assertEqual(sum(w["n"] for w in c["weeks"]), 3)   # four ISO weeks: c (9 days ago) is in them

    def test_ratio_keeps_the_raw_counts(self):
        self.assertEqual(SERVER.ratio(149, 195), "76 % (149/195)")
        self.assertEqual(SERVER.ratio(1, 0), "1/0")   # a revert with no merged PR in the window still shows


class Kpis(unittest.TestCase):
    """kpis_compute end to end on a throwaway home: inklyne's git, the events, the review results."""
    def setUp(self):
        self.home = tmp_home(self)
        self.git = lambda *a, **k: MAIN_LOG if a[0] == "log" else LEDGER
        for name, value in (("LOG", self.home / "memory/log"), ("RUNTIME", self.home / "runtime"), ("_LAND_OK", {}),
                            ("NORTH_STAR_BASELINE", self.home / "bridge/data/north-star-baseline.md"),
                            ("igit", lambda *a, **k: self.git(*a, **k))):
            p = mock.patch.object(SERVER, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(SERVER.CACHE, {"security": {"n": 2, "numbers": [723, 1974], "at": ts()}})
        p.start()
        self.addCleanup(p.stop)
        evs = [{"ts": ts(hours=3), "kind": "pr.reviewed", "pr": 2378, "verdict": "ready"},
               {"ts": ts(hours=4), "kind": "pr.merged", "pr": 2370, "base": "release/1.3.14"},
               {"ts": ts(hours=4), "kind": "pr.merged", "pr": 2305, "base": "main", "title": "Release 1.3.13"},
               {"ts": ts(hours=4), "kind": "land.ok", "slug": "improve-2026-10-08-d20"}]
        for e in evs:   # each in its Paris day's file (a fixture 3 h old is yesterday's at 1 a.m.)
            with (self.home / "memory/log/events" / f'{e["ts"][:10]}.jsonl').open("a") as f:
                f.write(json.dumps(e) + "\n")
        (self.home / "runtime/verify/results/1-pr2378-ecd3e2ca.json").write_text(json.dumps(
            {"pr": 2378, "mode": "fast", "status": "green", "finished_at": ts(hours=4)}))

    def kpi(self, out, dept, key):
        return next(r for r in out[dept] if r["key"] == key)

    def test_values_dated_and_sourced(self):
        out = SERVER.kpis_compute([], [])
        self.assertEqual(self.kpi(out, "qa", "ci_green")["value"], "100 % (1/1) revues")
        self.assertEqual(self.kpi(out, "tech", "reverts")["value"], "200 % (2/1)")
        self.assertEqual(self.kpi(out, "governor", "releases_moving")["value"], "1 livrée · 1 PR intégrées")
        self.assertEqual(self.kpi(out, "ops", "landed")["value"], "1")
        self.assertEqual(self.kpi(out, "security", "findings")["value"], "2")
        for rows in out.values():
            for r in rows:
                with self.subTest(kpi=r["key"]):
                    self.assertTrue(r["at"] and r["freq"])
                    self.assertTrue(r["source"] or not r["measured"])
                    self.assertEqual(r["value"] == "non mesuré", not r["measured"])
                    self.assertTrue(r["measured"] or r["detail"].startswith("il manque "))
        rows = [r for d, v in out.items() if d != "data" for r in v]
        self.assertEqual(out["data"][0]["value"], f'{sum(r["measured"] for r in rows)}/{len(rows)} KPI mesurés')

    def test_a_failing_source_gives_no_value(self):
        def down(*a, **k):
            raise RuntimeError("git log: not a git repository")
        self.git = down
        out = SERVER.kpis_compute([], [])
        for dept, key in (("tech", "reverts"), ("tech", "complexity"), ("governor", "releases_moving"), ("ops", "releases_week")):
            with self.subTest(kpi=key):
                r = self.kpi(out, dept, key)
                self.assertEqual((r["value"], r["measured"]), ("non mesuré", False))
                self.assertIn("not a git repository", r["detail"])
        self.assertTrue(self.kpi(out, "air", "success")["measured"])   # the others still computed

    def test_north_star_only_from_the_directors_archived_run(self):
        self.assertFalse(self.kpi(SERVER.kpis_compute([], []), "product", "north_star")["measured"])
        SERVER.NORTH_STAR_BASELINE.parent.mkdir(parents=True)
        SERVER.NORTH_STAR_BASELINE.write_text("| week | active_writers |\n")
        r = self.kpi(SERVER.kpis_compute([], []), "product", "north_star")
        self.assertTrue(r["measured"])
        self.assertRegex(r["value"], r"^relevé du \d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
