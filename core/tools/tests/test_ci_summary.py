"""`tools/ci_summary.py`: the Markdown the `full` job writes to its run summary, read from the JUnit files there are."""

import importlib.util
import json
import sys
from pathlib import Path

CORE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("debussy_ci_summary", CORE / "tools" / "ci_summary.py")
assert spec and spec.loader
cs = importlib.util.module_from_spec(spec)
sys.modules["debussy_ci_summary"] = cs
spec.loader.exec_module(cs)

JUNIT = """<testsuites><testsuite name="s" tests="4" time="3.5">
<testcase classname="a.b" name="ok" time="1.0"/>
<testcase classname="a.b" name="bad" time="2.0"><failure message="boom&#10;second line">trace</failure></testcase>
<testcase classname="a.b" name="err" time="0.5"><error message="{long}"/></testcase>
<testcase classname="a.b" name="skip" time="0"><skipped/></testcase>
</testsuite></testsuites>""".replace("{long}", "x" * 500)


def test_a_suite_is_counted_and_its_failures_listed_with_a_truncated_first_line(tmp_path):
    junit = tmp_path / "p.xml"
    junit.write_text(JUNIT)
    out = cs.summary({"pytest": junit}, None)
    assert "| pytest | 1 | 2 | 1 | 3.5 s |" in out
    assert "`a.b.bad`: boom" in out and "second line" not in out
    assert "x" * 200 not in out


def test_a_missing_suite_is_said_and_the_report_figures_are_listed(tmp_path):
    report = tmp_path / "r.json"
    report.write_text(json.dumps({"coverage.line": 91.5, "structure": {"a": 1}, "proof:309:C1:e2e:a": 0}))
    out = cs.summary({"e2e": tmp_path / "none.xml"}, report)
    assert "| e2e | no report |" in out
    assert "`coverage.line`: 91.5" in out and "structure" not in out and "proof:" not in out


def test_a_truncated_junit_is_said_unreadable_and_the_other_suites_still_show(tmp_path):
    cut = tmp_path / "cut.xml"
    cut.write_text(JUNIT[:80])
    good = tmp_path / "good.xml"
    good.write_text(JUNIT)
    out = cs.summary({"e2e": cut, "pytest": good}, None)
    assert "| e2e | JUnit illisible |" in out
    assert "| pytest | 1 | 2 | 1 | 3.5 s |" in out
