"""What waits for the Director about the instance (`debussy.instance`, attention.py, through `Keeper.state`) and the instance's
icon (`Keeper.icon`)."""

from pathlib import Path

import pytest

from debussy import instance
from debussy.account import Closed
from debussy.agent import AgentLink, ConnectorTrouble, ConnectorTroubles, Unfilled
from debussy.instance.attention import Attention, Change, attention
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError
from debussy.kernel.instance import FILE, Instance, read
from debussy.kernel.settings import Settings
from debussy.library import AvatarView, Miscast, PersonaView
from debussy.queue import Pressure
from debussy.runtime import Cycle, Phase, UpdateCheck
from debussy.session import RateWindowView, SetCeilings, Start, Tell

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'


@pytest.fixture
def demo(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return folder


def keeper(world, folder, tmp_path, *, home=None):
    return world.keeper(Settings(home=home, runtime=tmp_path / "state", instance=read(folder)))


def kept_and_runtime(world, folder, tmp_path, *, home=None):
    """The instance's module and the runtime it reads, for what the runtime checks (the versions above the running one)."""
    s = Settings(home=home, runtime=tmp_path / "state", instance=read(folder))
    here = world.runtime_for(s)
    return instance.wire(s, world.sessions, world.assignments, here, queue_held=lambda: world.queue.held()), here


def kinds(k):
    return [a.kind for a in k.state().attention]


def test_a_fresh_instance_waits_for_its_session_and_nothing_else(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    [a] = k.state().attention
    assert (a.kind, a.tone, a.act) == ("no_session", "info", "start")
    k.start("")
    assert kinds(k) == []  # its session started: nothing waits


def test_a_reached_budget_waits_for_the_director(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    assert "budget" not in kinds(k)  # no budget: nothing to reach
    world.sessions.set_ceilings(SetCeilings(budget_usd=1.0), DIRECTOR)
    t = world.sessions.tell(Tell(name="spender", text="x", start=Start(cwd="/w", model="sonnet")))
    world.agent.finish(t.run, cost=1.5)
    world.sessions.sweep()
    [a] = [a for a in k.state().attention if a.kind == "budget"]
    assert (a.tone, a.act) == ("warn", "")
    world.sessions.set_ceilings(SetCeilings(no_budget=True), DIRECTOR)
    assert "budget" not in kinds(k)  # the barrier opened: the line goes


def test_a_pace_that_holds_waits_for_the_director_after_the_budget_with_its_reason(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    assert "pace" not in kinds(k)  # burn: nothing holds
    world.at = "2026-11-05T15:00:00Z"
    run = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w", model="sonnet"))).run
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=0.62, resets_at="2026-11-09T15:00:00Z", status="allowed"))
    world.sessions.sweep()
    world.accounts.set_pace("target", "seven_day")
    [a] = [a for a in k.state().attention if a.kind == "pace"]
    assert (a.tone, a.act) == ("warn", "")
    assert a.why == "rythme dépassé : 7 j à 62 % pour une cible de 43 % : en attente"
    assert k.state().pace_held == a.why
    world.accounts.set_pace("burn", "seven_day")
    assert "pace" not in kinds(k)  # the barrier opened: the line goes


def test_the_pace_line_comes_right_after_the_budget_line():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    out = attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=True,
        budget_recomputed=True,
        pace_held="rythme dépassé",
        queue_held="q",
        update=None,
    )
    assert [a.kind for a in out][:4] == ["budget", "pace", "budget_recomputed", "queue_held"]


def test_recomputed_costs_wait_with_a_budget_for_one_period_and_leave_when_it_is_over(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    world.ledger.db.execute(
        "INSERT INTO session_ceilings (runner, recomputed) VALUES ('', 1) ON CONFLICT(runner) DO UPDATE SET recomputed = 1"
    )
    world.at = "2026-11-08T10:00:00Z"
    assert "budget_recomputed" not in kinds(k)  # no budget: nothing it counts
    world.sessions.set_ceilings(SetCeilings(budget_usd=50.0, period="day"), DIRECTOR)
    [a] = [a for a in k.state().attention if a.kind == "budget_recomputed"]  # the first read stamps it
    assert (a.tone, a.act) == ("warn", "")
    assert "budget" not in kinds(k)  # it does not hang on the budget being reached
    world.at = "2026-11-09T09:00:00Z"
    assert "budget_recomputed" in kinds(k)  # within the day
    world.at = "2026-11-09T10:01:00Z"
    assert "budget_recomputed" not in kinds(k)  # a day later: what the budget counts has none of the old rule
    world.sessions.set_ceilings(SetCeilings(budget_usd=50.0, period="month"), DIRECTOR)
    assert "budget_recomputed" in kinds(k)  # a longer period still holds the day it began in


def test_recomputed_costs_and_a_reached_budget_can_both_show(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    world.ledger.db.execute(
        "INSERT INTO session_ceilings (runner, recomputed) VALUES ('', 1) ON CONFLICT(runner) DO UPDATE SET recomputed = 1"
    )
    world.sessions.set_ceilings(SetCeilings(budget_usd=1.0), DIRECTOR)
    t = world.sessions.tell(Tell(name="spender", text="x", start=Start(cwd="/w", model="sonnet")))
    world.agent.finish(t.run, cost=1.5)
    world.sessions.sweep()
    assert {"budget", "budget_recomputed"} <= set(kinds(k))


def test_a_line_held_by_the_machine_waits_for_the_director_with_nothing_to_press(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    world.pressure = Pressure("bad", "cpu 91 %")
    world.queue.submit(["pnpm", "e2e"], "/w", DIRECTOR)  # the pass saw the machine bad: the job waits
    [a] = [a for a in k.state().attention if a.kind == "queue_held"]
    assert (a.tone, a.act, a.why) == ("warn", "", "machine saturée : cpu 91 % : en attente")
    world.pressure = Pressure()
    world.queue.sweep()
    assert "queue_held" not in kinds(k)  # the machine let the job start: the line goes


def test_a_paused_line_is_told_to_the_director_even_with_nothing_waiting(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    world.queue.pause(DIRECTOR)
    [a] = [a for a in k.state().attention if a.kind == "queue_held"]
    assert (a.tone, a.act, a.why) == ("warn", "", "file en pause")
    world.queue.resume(DIRECTOR)
    assert "queue_held" not in kinds(k)


def test_what_waits_comes_the_most_pressing_first_each_with_its_act(world, demo, tmp_path):
    (demo / "pyproject.toml").write_text('debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    k, here = kept_and_runtime(world, demo, tmp_path)  # installed and pinned: the console may update it
    world.published = ["0.2.0"]
    here.updates(fresh=True)
    world.sessions.set_ceilings(SetCeilings(budget_usd=1.0), DIRECTOR)
    world.agent.finish(world.sessions.tell(Tell(name="spender", text="x", start=Start(cwd="/w", model="sonnet"))).run, cost=1.5)
    world.sessions.sweep()
    (demo / FILE).write_text(TOML.replace("Démo", "Démo II"))
    got = [(a.kind, a.tone, a.act) for a in k.state().attention]
    assert got == [
        ("budget", "warn", ""),
        ("behind", "warn", "update"),
        ("changed", "info", "restart"),
        ("no_session", "info", "start"),
    ]
    by = {a.kind: a for a in k.state().attention}
    b = by["behind"]
    assert (b.by, b.latest, b.count, b.running) == ("tag", "0.2.0", 1, "0.0.0")
    assert [(c.field, c.running, c.defined) for c in by["changed"].changes] == [("name", "Démo", "Démo II")]
    (demo / FILE).write_text("[instance]\n")  # the file does not read: the session can fix it
    k.start("")
    with world.ledger.lock:
        world.ledger.db.execute("PRAGMA user_version=1000")  # a ledger the code reads wrongly comes before all
    assert [a.kind for a in k.state().attention][:2] == ["ledger_mismatch", "unreadable"]
    with world.ledger.lock:
        world.ledger.db.execute(f"PRAGMA user_version={len(__import__('debussy.schema').schema.MIGRATIONS)}")
    first = k.state().attention[0]
    assert (first.kind, first.tone, first.act) == ("unreadable", "bad", "start") and first.why


def test_a_port_the_file_now_says_otherwise_is_a_change_a_restart_applies(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    (demo / FILE).write_text(TOML + "[ports]\ngateway = 3251\nconsole = 3250\n")
    [change] = k.state().changes
    assert (change.field, change.running, change.defined) == ("ports", "gateway 3151 · console 3150", "gateway 3251 · console 3250")
    [changed] = [a for a in k.state().attention if a.kind == "changed"]
    assert changed.act == "restart" and changed.changes == [change]


def test_an_extension_turned_on_or_off_in_the_file_is_a_change_a_restart_applies_and_its_configuration_is_never_shown(
    world, demo, tmp_path
):
    (demo / FILE).write_text(TOML + '[extensions.alpha]\nkey = "secret"\n')
    k = keeper(world, demo, tmp_path)
    k.start("")
    assert k.state().changes == []
    (demo / FILE).write_text(TOML + '[extensions.alpha]\nkey = "secret"\nenabled = false\n[extensions.beta]\n')
    [change] = k.state().changes
    assert (change.field, change.running, change.defined) == ("extensions", "alpha", "alpha, beta")
    assert (change.running_off, change.defined_off, change.reconfigured) == ([], ["alpha"], False)
    [changed] = [a for a in k.state().attention if a.kind == "changed"]
    assert changed.act == "restart" and "secret" not in str(changed.changes)
    (demo / FILE).write_text(TOML + '[extensions.alpha]\nkey = "other"\n')
    [change] = k.state().changes
    assert (change.running, change.defined, change.reconfigured) == ("alpha", "alpha", True)


def test_an_installed_debussy_behind_is_said_without_an_act_unless_its_instance_pins_a_tag(world, demo, tmp_path):
    k, here = kept_and_runtime(world, demo, tmp_path)  # no checkout: installed
    world.published = ["0.1.0", "0.2.0"]
    here.updates(fresh=True)
    [behind] = [a for a in k.state().attention if a.kind == "behind"]
    assert (behind.act, behind.updatable, behind.count, behind.running) == ("", False, 2, "0.0.0")
    (demo / "pyproject.toml").write_text(
        'debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n'
    )  # it pins a tag: its update moves it
    k, here = kept_and_runtime(world, demo, tmp_path)
    here.updates(fresh=True)
    [behind] = [a for a in k.state().attention if a.kind == "behind"]
    assert (behind.act, behind.updatable, behind.count) == ("update", True, 2)


def test_an_instance_is_behind_by_versions():
    u = UpdateCheck(by="tag", channel="stable", running="0.1.0", latest="0.3.0", behind=["0.2.0", "0.3.0"], source="u", checked_at="t")
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    [a] = attention(
        instance=i,
        updatable=True,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=u,
    )[:1]
    assert (a.kind, a.by, a.count, a.source, a.latest, a.act) == ("behind", "tag", 2, "u", "0.3.0", "update")


def test_a_failed_restart_or_update_waits_until_the_next_one_goes_through(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    cycle = Cycle(tmp_path / "state")
    cycle._ask("update")
    cycle.take()
    cycle.fail("not a fast-forward")
    cycle.settle("0.1.0")
    [a] = k.state().attention
    assert (a.kind, a.tone, a.cycle, a.why) == ("not_restarted", "bad", "update", "not a fast-forward")
    cycle._ask("restart")
    cycle.take()
    cycle.fail("")
    cycle.settle("0.1.0")
    assert (k.state().attention[0].cycle, k.state().attention[0].why) == ("restart", "")
    cycle._ask("restart")
    cycle.take()
    cycle.settle("0.1.0")
    assert kinds(k) == []


def test_a_failed_or_lost_session_of_the_instance_waits(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    told = k.start("")
    world.agent.finish(told.run, rc=1, error=True, result="boom")
    world.sessions.sweep()
    [a] = k.state().attention
    assert (a.kind, a.act, a.status, a.session_title) == ("session_failed", "open", "failed", "L'instance Démo")
    assert (a.session, a.session_name) == (told.session, "instance-steward · steward · pour instance-steward")
    again = world.sessions.tell(Tell(name=told.session, text="encore"))
    world.agent.vanish(again.run)
    world.sessions.sweep()
    assert k.state().attention[0].status == "lost"


def test_an_instance_without_a_product_says_so(world, tmp_path):
    folder = tmp_path / "bare"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "b"\nname = "B"\nversion = "0.1.0"\n')
    k = keeper(world, folder, tmp_path)
    assert (k.state().attention[0].kind, k.state().attention[0].act) == ("no_product", "start")


def test_the_icon_is_a_file_inside_the_instance_s_folder(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    with pytest.raises(DomainError) as e:
        k.icon()
    assert e.value.code == "NO_ICON"  # none declared
    (demo / FILE).write_text(TOML + 'icon = "imagery/logo.svg"\n')
    k = keeper(world, demo, tmp_path)
    with pytest.raises(DomainError) as e:
        k.icon()
    assert e.value.code == "NO_ICON"  # declared, not there
    (demo / "imagery").mkdir()
    (demo / "imagery" / "logo.svg").write_text("<svg/>")
    assert k.icon() == (demo / "imagery" / "logo.svg").resolve()
    (tmp_path / "outside.svg").write_text("<svg/>")
    (demo / "imagery" / "logo.svg").unlink()
    (demo / "imagery" / "logo.svg").symlink_to(tmp_path / "outside.svg")  # a link out of the folder is not the instance's
    with pytest.raises(DomainError) as e:
        k.icon()
    assert e.value.code == "NO_ICON"


def test_bare_there_is_no_icon(world):
    with pytest.raises(DomainError) as e:
        world.instance.icon()
    assert e.value.code == "NO_INSTANCE"


def test_about_says_whether_the_console_may_update_debussy(world, demo, tmp_path):
    assert keeper(world, demo, tmp_path, home=tmp_path / "src").about().updatable is False  # from a checkout: never updated (ADR 0064 D2)
    a = keeper(world, demo, tmp_path).about()
    assert a.updatable is False and a.runtime == tmp_path / "state"  # installed, its instance pins no tag
    (demo / "pyproject.toml").write_text('debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    assert keeper(world, demo, tmp_path).about().updatable is True  # installed and pinned: it moves its pin
    assert world.instance.about().updatable is False  # bare


def test_agents_that_hold_posts_with_no_file_wait_with_the_template_to_pull():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    unfilled = [Unfilled(agent="hr", posts=["Poste (B)"])]
    [a] = attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=None,
        unfilled=unfilled,
    )[-1:]
    assert (a.kind, a.tone, a.count) == ("unfilled", "info", 1)
    assert [(u.agent, u.posts) for u in a.unfilled] == [("hr", ["Poste (B)"])]


def test_a_cast_that_is_wrong_waits_with_the_personas_in_cause_and_never_for_a_clean_one():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")

    def waits(miscast):
        return attention(
            instance=i,
            updatable=False,
            problem="",
            changed=[],
            sessions=[],
            cycle=Phase(),
            paused=False,
            budget_held=False,
            budget_recomputed=False,
            queue_held="",
            update=None,
            miscast=miscast,
        )

    assert [a.kind for a in waits(Miscast())] == ["no_session"]
    [*_, a] = waits(Miscast(orphans=["farrenc"], unknown=["ghost"], doubles=["farrenc"], unreadable="cast.toml : mal écrit"))
    assert (a.kind, a.tone, a.act, a.names, a.why) == ("miscast", "info", "", ["farrenc", "ghost"], "cast.toml : mal écrit")
    assert [x.kind for x in waits(Miscast(unknown=["g"]))] == ["no_session", "miscast"]  # after the others: the last of the list


def ledger_alert(ledger, reads):
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    return attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=True,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=None,
        ledger=ledger,
        reads=reads,
    )


def test_a_ledger_ahead_of_the_code_or_behind_it_is_said_first_with_both_versions_and_nothing_to_press():
    [ahead, *others] = ledger_alert(89, 88)
    assert (ahead.kind, ahead.tone, ahead.act) == ("ledger_mismatch", "bad", "")
    assert (ahead.ledger, ahead.reads) == (89, 88)
    assert [a.kind for a in others][:1] == ["paused"]  # it comes before what else waits
    [behind, *_] = ledger_alert(87, 88)
    assert (behind.ledger, behind.reads) == (87, 88)


def test_an_attention_carries_facts_and_no_sentence():
    assert not {"text", "detail"} & set(Attention.model_fields)  # the console words it from the kind (ADR 0073)


def test_a_ledger_the_code_reads_says_nothing():
    assert "ledger_mismatch" not in [a.kind for a in ledger_alert(88, 88)]


def test_the_keeper_gives_the_ledger_and_the_version_its_code_reads_and_waits_when_they_differ(world, demo, tmp_path):
    from debussy import schema

    k = keeper(world, demo, tmp_path)
    k.start("")
    n = len(schema.MIGRATIONS)
    st = k.state()
    assert (st.ledger, st.reads) == (n, n) and "ledger_mismatch" not in kinds(k)
    with world.ledger.lock:
        world.ledger.db.execute(f"PRAGMA user_version={n + 1}")  # a newer Debussy migrated the file
    st = k.state()
    assert (st.ledger, st.reads, st.attention[0].kind) == (n + 1, n, "ledger_mismatch")


def test_avatars_changed_in_their_library_wait_one_line_with_their_count_and_names_that_leads_to_the_library():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    moved = [
        AvatarView(name="bach.png", source="acme/templates", state="pulled", version="aaaaaaa", update="bbbbbbb"),
        AvatarView(name="liszt.jpg", source="acme/templates", state="pulled", version="aaaaaaa", update="ccccccc"),
    ]
    waits = attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=None,
        unfilled=[Unfilled(agent="hr", posts=["Poste (B)"])],
        avatars=moved,
    )
    assert [a.kind for a in waits[-2:]] == ["unfilled", "template_changed"]
    one = waits[-1]
    assert (one.tone, one.count, one.names, one.act) == ("info", 2, ["bach.png", "liszt.jpg"], "library")


def test_a_persona_changed_in_its_library_counts_with_the_avatars_in_the_one_line():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    waits = attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=None,
        avatars=[AvatarView(name="bach.png", source="acme/templates", state="pulled", version="aaaaaaa", update="bbbbbbb")],
        personas=[
            PersonaView(word="farrenc", name="Farrenc", state="pulled", source="acme/templates", version="aaaaaaa", update="bbbbbbb")
        ],
    )
    [one] = [a for a in waits if a.kind == "template_changed"]
    assert (one.count, one.names, one.act) == (2, ["bach.png", "farrenc"], "library")


def test_a_closed_quota_waits_for_the_director_as_a_bad_line_and_the_pace_line_goes(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    world.at = "2026-11-05T15:00:00Z"
    run = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w", model="sonnet"))).run
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=1.0, resets_at="2026-11-09T15:00:00Z", status="rejected"))
    world.sessions.sweep()
    world.accounts.set_pace("target", "seven_day")
    assert "pace" not in kinds(k) and "quota" in kinds(k)
    [a] = [a for a in k.state().attention if a.kind == "quota"]
    assert (a.tone, a.act, a.window, a.until) == ("bad", "", "seven_day", "2026-11-09T15:00:00Z")
    world.at = "2026-11-09T15:00:01Z"  # the window started again
    assert "quota" not in kinds(k)


def test_the_quota_line_comes_after_the_session_failures_and_before_the_budget():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    out = attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=True,
        budget_held=True,
        budget_recomputed=False,
        pace_held="quota atteint (7 j) : repart à 15:00 UTC",
        queue_held="",
        update=None,
        closed=Closed(kind="seven_day", until="2026-11-09T15:00:00Z"),
    )
    assert [a.kind for a in out][:3] == ["quota", "paused", "budget"]
    assert "pace" not in [a.kind for a in out]


# the connectors (card 185, T3b): a line a kind of problem, naming the agents, gone once the problem is


def waits_with(connectors):
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    return attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=None,
        connectors=connectors,
    )


def test_each_kind_of_connector_problem_is_one_line_with_its_tone_and_its_agents():
    lead, scout = AgentLink(id="lead", name="Lead"), AgentLink(id="scout", name="Scout")
    t = ConnectorTroubles(
        failed=[ConnectorTrouble(server="github", status="needs-auth", agents=[lead, scout])],
        undeclared=[ConnectorTrouble(server="claude_ai_Gmail", status="undeclared", agents=[lead])],
        undefined=[ConnectorTrouble(server="ghost", status="undefined", agents=[scout])],
        unrestricted=[lead, scout],
        unreadable="mcp.toml : cassé",
    )
    got = waits_with(t)
    assert [(a.kind, a.tone) for a in got] == [
        ("mcp_failed", "bad"),
        ("mcp_undeclared", "bad"),
        ("mcp_undefined", "warn"),
        ("no_session", "info"),
        ("mcp_unrestricted", "info"),
    ]
    failed, undeclared, undefined, _, unrestricted = got
    assert [(c.server, c.status, [x.id for x in c.agents]) for c in failed.connectors] == [("github", "needs-auth", ["lead", "scout"])]
    assert failed.act == "connectors"  # 352:C3: the line leads to the connectors, where the server's row is
    assert [c.command for c in failed.connectors] == [""]  # a server that starts a command has no login
    assert undeclared.connectors[0].server == "claude_ai_Gmail"
    assert (undefined.why, undefined.connectors[0].server) == ("mcp.toml : cassé", "ghost")
    assert (unrestricted.act, unrestricted.count, [x.id for x in unrestricted.agents]) == ("agents", 2, ["lead", "scout"])


def test_no_connector_problem_no_line():
    assert [a.kind for a in waits_with(ConnectorTroubles())] == ["no_session"]


def test_the_connector_lines_come_and_go_with_the_problems(world, demo, tmp_path):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text('mcp = ["ghost"]\n')
    k = keeper(world, demo, tmp_path)
    k.start("")
    assert kinds(k) == ["mcp_undefined"]
    (root / "mcp.toml").write_text('[ghost]\ncommand = "x"\n')
    assert kinds(k) == []
    (root / "agents" / "lead.toml").write_text("")
    assert kinds(k) == ["mcp_unrestricted"]
    (root / "agents" / "lead.toml").write_text("mcp = []\n")
    assert kinds(k) == []


def repo_view(**kw):
    from debussy.instance import InstanceRepository

    return InstanceRepository(**{"folder": "/x", "commit": "7afe0e8", "branch": "main", "upstream": "origin/main", **kw})


@pytest.mark.proves("343:C1")
@pytest.mark.proves("343:C3")
def test_a_repository_behind_and_ahead_wait_for_the_director_before_changed():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    cmd = "git -C /x pull --rebase"
    seen = repo_view(state="tracked", behind=3, ahead=1, command=cmd)
    got = attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[Change(field="name", running="a", defined="b")],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=None,
        repository=seen,
    )
    assert [(a.kind, a.tone) for a in got][:3] == [("repo_behind", "warn"), ("repo_ahead", "info"), ("changed", "info")]
    behind, ahead = got[0], got[1]
    assert (behind.count, behind.source, behind.command) == (3, "origin/main", cmd)  # the module Git's command, as it came
    assert ahead.count == 1


@pytest.mark.proves("343:C9")
@pytest.mark.parametrize("state", ["none", "detached", "untracked", "gone"])
def test_no_repository_line_without_a_followed_branch(state):
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    got = attention(
        instance=i,
        updatable=False,
        problem="",
        changed=[],
        sessions=[],
        cycle=Phase(),
        paused=False,
        budget_held=False,
        budget_recomputed=False,
        queue_held="",
        update=None,
        repository=repo_view(state=state, behind=2, ahead=2),
    )
    assert [a.kind for a in got] == ["no_session"]


@pytest.mark.proves("352:C3")
def test_a_remote_server_to_reconnect_carries_the_command_that_logs_in_and_only_it():
    lead = AgentLink(id="lead", name="Lead")
    t = ConnectorTroubles(
        failed=[
            ConnectorTrouble(server="notion", status="needs-auth", kind="remote", connectable=True, agents=[lead]),
            ConnectorTrouble(server="linear", status="failed", kind="remote", agents=[lead]),
            ConnectorTrouble(server="notes", status="needs-auth", kind="local", agents=[lead]),
        ],
    )
    failed = waits_with(t)[0]
    assert [(c.server, c.command) for c in failed.connectors] == [
        ("notion", "debussy account login --mcp notion"),
        ("linear", ""),  # failed is not a login to make
        ("notes", ""),
    ]


def test_nobody_taking_the_requests_comes_first_with_its_command_and_the_gestures_waiting():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")

    def read(taker: bool = True, asked: int = 0) -> list[Attention]:
        return attention(
            instance=i, updatable=False, problem="", changed=[], sessions=[], cycle=Phase(), paused=False, budget_held=False,
            budget_recomputed=False, queue_held="", update=None, ledger=1, reads=2, taker=taker, asked=asked,
        )  # fmt: skip

    out = read(taker=False, asked=3)
    assert [a.kind for a in out][:2] == ["no_taker", "ledger_mismatch"]
    assert (out[0].tone, out[0].act, out[0].command, out[0].count) == ("bad", "", "debussy start", 3)
    assert "no_taker" not in [a.kind for a in read()]
