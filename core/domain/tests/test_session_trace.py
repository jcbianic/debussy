import json

from debussy.session.model import Run
from debussy.session.trace import Call, Edit, Init, RunTrace, Usage
from debussy.session.trace import digest as digest_of


def tr(**kw) -> RunTrace:
    return RunTrace(**kw)


def digest(traces):
    """The trace of a session whose runs `n` left these traces."""
    return digest_of("s1", [(Run(f"r{n}", "s1", n, "done", "t"), t) for n, t in traces], "/w")


def test_an_edit_is_a_diff_with_its_counts():
    d = digest([(1, tr(edits=(Edit("/w/a.py", "x = 1\n", "x = 2\ny = 3\n"),)))])
    (c,) = d.changes
    assert (c.path, c.kind, c.added, c.removed, c.run) == ("/w/a.py", "edit", 2, 1, 1)
    assert "-x = 1" in c.diff and "+x = 2" in c.diff and "+y = 3" in c.diff
    assert not any(line.startswith(("---", "+++")) for line in c.diff)


def test_a_write_is_all_additions():
    d = digest([(2, tr(edits=(Edit("/w/new.py", "", "a\nb\nc\n"),)))])
    (c,) = d.changes
    assert (c.kind, c.added, c.removed, c.run) == ("write", 3, 0, 2)


def test_the_edits_of_a_file_across_runs_add_up_and_keep_the_last_run():
    d = digest(
        [(1, tr(edits=(Edit("/w/a.py", "a\n", "b\n"),))), (3, tr(edits=(Edit("/w/a.py", "c\n", "d\ne\n"), Edit("/w/b.py", "", "z\n"))))]
    )
    by_path = {c.path: c for c in d.changes}
    assert (by_path["/w/a.py"].added, by_path["/w/a.py"].removed, by_path["/w/a.py"].run) == (3, 2, 3)
    assert set(by_path) == {"/w/a.py", "/w/b.py"}


def test_a_long_diff_is_cut_but_its_counts_are_whole():
    d = digest([(1, tr(edits=(Edit("/w/big.txt", "", "\n".join(str(i) for i in range(1000)) + "\n"),)))])
    (c,) = d.changes
    assert c.added == 1000 and len(c.diff) < 500 and "plus" in c.diff[-1]


def test_skills_are_counted_with_the_runs_that_used_them():
    d = digest(
        [
            (1, tr(calls=(Call("Skill", "tdd", skill="tdd"),))),
            (2, tr(calls=(Call("Read", "a"), Call("Skill", "pr", skill="pr")))),
            (4, tr(calls=(Call("Skill", "tdd", skill="tdd"),))),
        ]
    )
    got = {s.name: (s.count, s.runs) for s in d.skills}
    assert got == {"tdd": (2, [1, 4]), "pr": (1, [2])}


def test_tools_are_counted_by_name():
    d = digest([(1, tr(calls=(Call("Read", "a"), Call("Edit", "b"), Call("Read", "c"))))])
    assert d.access is not None and {t.name: t.uses for t in d.access.tools} == {"Read": 2, "Edit": 1}
    assert [(r.n, [s.tool.name for s in r.steps if s.tool]) for r in d.runs] == [
        (1, ["Read", "Edit", "Read"])
    ]  # no order: the calls in turn


def test_connectors_are_the_servers_of_the_latest_init_with_their_calls():
    init = Init(mode="bypassPermissions", servers=(("github", "connected"), ("gmail", "connected")))
    d = digest([(1, tr(init=init, calls=(Call("mcp__github__get_me", "x"), Call("mcp__github__list_issues", "y"), Call("Read", "z"))))])
    assert [(c.name, c.status, c.calls) for c in d.connectors] == [("github", "connected", 2), ("gmail", "connected", 0)]
    assert d.access is not None and d.access.mode == "bypassPermissions"


def test_the_context_is_the_latest_usage_with_an_unknown_window_when_none_is_known():
    d = digest([(1, tr(usage=Usage(used=50_000, window=0))), (2, tr(usage=Usage(used=120_000, window=1_000_000)))])
    assert d.context is not None and (d.context.used, d.context.window) == (120_000, 1_000_000)
    d = digest([(1, tr(usage=Usage(used=50_000)))])
    assert d.context is not None and (d.context.used, d.context.window, d.context.share, d.context.level) == (50_000, 0, None, "unknown")


def test_the_context_carries_its_share_and_its_level():
    def context(used, window=1_000):
        d = digest([(1, tr(usage=Usage(used=used, window=window)))])
        assert d.context is not None
        return d.context.share, d.context.level

    assert context(699) == (0.699, "ok")
    assert context(700) == (0.7, "warn")
    assert context(849) == (0.849, "warn")
    assert context(850) == (0.85, "bad")
    assert context(5_000) == (1.0, "bad")  # beyond the window (the window said may be smaller than the run): the share stops at 1
    assert context(10, window=0) == (None, "unknown")  # no window said, and the model unknown: no share


def test_the_context_names_the_model_served_and_keeps_its_window_while_a_run_goes():
    opus, sonnet = Init(model="claude-opus-x"), Init(model="claude-sonnet-y")
    done = (1, tr(init=opus, usage=Usage(used=50_000, window=1_000_000)))
    d = digest([done, (2, tr(init=opus, usage=Usage(used=60_000)))])  # run 2 goes on: no `result`, no window yet
    assert d.context is not None and (d.context.used, d.context.window, d.context.model) == (60_000, 1_000_000, "claude-opus-x")
    d = digest([done, (2, tr(init=sonnet, usage=Usage(used=60_000)))])  # another model: its window is not known yet
    assert d.context is not None and (d.context.window, d.context.share, d.context.model) == (0, None, "claude-sonnet-y")
    d = digest([done, (2, tr(init=Init(mode="bypassPermissions")))])  # a run that used nothing changes nothing
    assert d.context is not None and (d.context.used, d.context.model) == (50_000, "claude-opus-x")


def test_a_run_s_steps_are_its_words_and_calls_in_the_order_they_came():
    t = tr(says=("je lis", "je corrige"), calls=(Call("Read", "/w/a.py", "42 lignes"), Call("Edit", "/w/a.py", ok=False)), order="stst")
    (run,) = digest([(1, t)]).runs
    assert [(s.say, s.tool.name if s.tool else None) for s in run.steps] == [
        ("je lis", None),
        ("", "Read"),
        ("je corrige", None),
        ("", "Edit"),
    ]
    assert run.steps[1].tool is not None and (run.steps[1].tool.output, run.steps[3].tool and run.steps[3].tool.ok) == ("42 lignes", False)


def test_what_the_order_does_not_cover_follows_words_then_calls():
    (run,) = digest([(1, tr(says=("un", "deux"), calls=(Call("Bash", "ls"),), order="t"))]).runs
    assert [s.say or (s.tool and s.tool.name) for s in run.steps] == ["Bash", "un", "deux"]


def test_nothing_traced_digests_to_nothing():
    d = digest([])
    assert (d.runs, d.changes, d.skills, d.connectors, d.access, d.context) == ([], [], [], [], None, None)
    assert (d.session, d.cwd) == ("s1", "/w")


# ---- the call's own time, and the MCP server it belongs to


def stream(*events):
    from debussy.session.stream import parse_stream

    return parse_stream([json.dumps(e) for e in events])[2]


def use(name, at=None):
    ev = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t", "name": name, "input": {}}]}}
    return {**ev, **({"timestamp": at} if at else {})}


def test_a_call_is_dated_by_the_event_that_carries_it_and_empty_without():
    t = stream(use("Read", "2026-11-08T10:00:03.250Z"), use("Read"))
    (run,) = digest([(1, t)]).runs
    assert [s.tool.at for s in run.steps if s.tool] == ["2026-11-08T10:00:03Z", ""]


def test_a_tool_of_an_mcp_server_says_its_server_and_its_tool_and_another_says_neither():
    t = stream(use("mcp__github__get_issue"), use("Read"))
    (run,) = digest([(1, t)]).runs
    assert [(s.tool.server, s.tool.server_tool) for s in run.steps if s.tool] == [("github", "get_issue"), ("", "")]


def test_servers_are_read_when_an_init_of_a_run_was_read():
    init = {"type": "system", "subtype": "init", "mcp_servers": []}
    assert digest([(1, stream(init))]).servers_read is True
    assert digest([(1, stream(use("Read")))]).servers_read is False
    assert digest([(1, stream(use("Read"))), (2, stream(init))]).servers_read is True


def test_the_window_is_deduced_from_the_model_served_when_the_stream_says_none():
    def shown(model, window=0, used=143_000):
        d = digest([(1, tr(init=Init(model=model), usage=Usage(used=used, window=window)))])
        assert d.context is not None
        return d.context

    c = shown("claude-sonnet-5-5")  # a run still going, no `result`: the table says 1M
    assert (c.window, round(c.share, 2), c.level) == (1_000_000, 0.14, "ok")
    assert shown("claude-opus-5-5").window == 1_000_000
    assert shown("claude-haiku-4-5-20251001").window == 200_000
    assert shown("claude-haiku-5-5").window == 1_000_000  # a prefix, not a word: haiku 4.5 and 5.5 differ
    assert shown("claude-opus-5-5", window=200_000).window == 200_000  # the stream wins over the table
    c = shown("claude-foo-9")  # unknown, never seen: no window, no share
    assert (c.window, c.share, c.level) == (0, None, "unknown")


def test_an_unknown_model_is_judged_on_the_window_kept_from_a_run_that_said_it():
    init = Init(model="claude-foo-9")
    done = (1, tr(init=init, usage=Usage(used=50_000, window=300_000)))
    d = digest([done, (2, tr(init=init, usage=Usage(used=150_000)))])
    assert d.context is not None and (d.context.window, d.context.share, d.context.level) == (300_000, 0.5, "ok")
