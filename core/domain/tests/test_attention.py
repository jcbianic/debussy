"""What waits for the Director about the instance (`debussy.instance`, attention.py, through `Keeper.state`), whether the Product
answers (`Keeper.product`, product.py) and the instance's icon (`Keeper.icon`)."""

from pathlib import Path

import pytest

from debussy.agent import Unfilled
from debussy.instance.attention import attention
from debussy.instance.cycle import Cycle, Phase
from debussy.instance.product import remote_head, url
from debussy.instance.update import UpdateCheck
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, Instance, read
from debussy.kernel.settings import Settings
from debussy.queue import Pressure
from debussy.session import SetCeilings, Start, Tell

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'


@pytest.fixture
def demo(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return folder


def keeper(world, folder, tmp_path, *, home=None):
    return world.keeper(Settings(home=home, runtime=tmp_path / "state", instance=read(folder)))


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
    assert (a.tone, a.act, a.text) == ("warn", "", "Budget atteint : rien de nouveau ne démarre")
    world.sessions.set_ceilings(SetCeilings(no_budget=True), DIRECTOR)
    assert "budget" not in kinds(k)  # the gate opened: the line goes


def test_recomputed_costs_wait_with_a_budget_for_one_period_and_leave_when_it_is_over(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    world.ledger.db.execute("INSERT INTO session_ceilings (id, recomputed) VALUES (1, 1) ON CONFLICT(id) DO UPDATE SET recomputed = 1")
    world.at = "2026-11-08T10:00:00Z"
    assert "budget_recomputed" not in kinds(k)  # no budget: nothing it counts
    world.sessions.set_ceilings(SetCeilings(budget_usd=50.0, period="day"), DIRECTOR)
    [a] = [a for a in k.state().attention if a.kind == "budget_recomputed"]  # the first read stamps it
    assert (a.tone, a.act) == ("warn", "") and "sans le cumul de la session" in a.text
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
    world.ledger.db.execute("INSERT INTO session_ceilings (id, recomputed) VALUES (1, 1) ON CONFLICT(id) DO UPDATE SET recomputed = 1")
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
    assert (a.tone, a.act, a.text, a.detail) == (
        "warn",
        "",
        "La file des commandes longues est retenue par la machine",
        "machine saturée : cpu 91 % : en attente",
    )
    world.pressure = Pressure()
    world.queue.sweep()
    assert "queue_held" not in kinds(k)  # the machine let the job start: the line goes


def test_what_waits_comes_the_most_pressing_first_each_with_its_act(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path, home=tmp_path / "src")  # from a checkout: the console may update it
    world.published = ["0.2.0"]
    k.check()
    world.sessions.set_ceilings(SetCeilings(budget_usd=1.0), DIRECTOR)
    world.agent.finish(world.sessions.tell(Tell(name="spender", text="x", start=Start(cwd="/w", model="sonnet"))).run, cost=1.5)
    world.sessions.sweep()
    world.product_down = "remote: Repository not found."
    k.product()
    (demo / FILE).write_text(TOML.replace("Démo", "Démo II"))
    got = [(a.kind, a.tone, a.act) for a in k.state().attention]
    assert got == [
        ("budget", "warn", ""),
        ("unreachable", "warn", "check"),
        ("behind", "warn", "update"),
        ("changed", "info", "restart"),
        ("no_session", "info", "start"),
    ]
    by = {a.kind: a for a in k.state().attention}
    assert by["unreachable"].text == "Le Product acme/app ne répond pas" and by["unreachable"].detail == "remote: Repository not found."
    assert (by["behind"].text, by["behind"].detail) == ("Debussy 0.2.0 est publié", "1 version au-dessus de 0.0.0")
    assert by["changed"].detail == "name : Démo → Démo II"
    (demo / FILE).write_text("[instance]\n")  # the file does not read: the session can fix it
    k.start("")
    first = k.state().attention[0]
    assert (first.kind, first.tone, first.act, first.text) == ("unreadable", "bad", "start", "debussy.toml ne se lit pas")


def test_a_port_the_file_now_says_otherwise_is_a_change_a_restart_applies(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    (demo / FILE).write_text(TOML + "[ports]\ngateway = 3251\nconsole = 3250\n")
    [change] = k.state().changes
    assert (change.field, change.running, change.defined) == ("ports", "gateway 3151 · console 3150", "gateway 3251 · console 3250")
    [changed] = [a for a in k.state().attention if a.kind == "changed"]
    assert changed.act == "restart" and changed.detail == "ports : gateway 3151 · console 3150 → gateway 3251 · console 3250"


def test_an_installed_debussy_behind_is_said_without_an_act(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)  # no checkout: installed
    world.published = ["0.1.0", "0.2.0"]
    k.check()
    [behind] = [a for a in k.state().attention if a.kind == "behind"]
    assert behind.act == "" and behind.detail.startswith("2 versions au-dessus de 0.0.0 ; un Debussy installé")


def test_a_dev_instance_is_behind_by_commits():
    u = UpdateCheck(by="commit", channel="stable", running="a1", latest="c3", behind=["b2", "c3"], source="origin/v5", checked_at="t")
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
        product=None,
    )[:1]
    assert (a.kind, a.text, a.detail, a.act) == ("behind", "2 commits de Debussy à tirer sur origin/v5", "dernier : c3", "update")


def test_a_failed_restart_or_update_waits_until_the_next_one_goes_through(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    k.start("")
    cycle = Cycle(tmp_path / "state")
    cycle.ask("update")
    cycle.take()
    cycle.fail("not a fast-forward")
    cycle.settle("0.1.0")
    [a] = k.state().attention
    assert (a.kind, a.tone, a.text, a.detail) == (
        "not_restarted",
        "bad",
        "La dernière mise à jour a échoué",
        "not a fast-forward ; Debussy tourne toujours sur l'ancien code",
    )
    cycle.ask("restart")
    cycle.take()
    cycle.fail("")
    cycle.settle("0.1.0")
    assert k.state().attention[0].text == "Le dernier redémarrage a échoué"
    assert k.state().attention[0].detail == "Debussy est reparti sur l'ancienne définition"
    cycle.ask("restart")
    cycle.take()
    cycle.settle("0.1.0")
    assert kinds(k) == []


def test_a_failed_or_lost_session_of_the_instance_waits(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    told = k.start("")
    world.agent.finish(told.run, rc=1, error=True, result="boom")
    world.sessions.sweep()
    [a] = k.state().attention
    assert (a.kind, a.act, a.text, a.detail) == (
        "session_failed",
        "open",
        f"La session de l'instance {told.name} s'est arrêtée en erreur",
        "L'instance Démo",
    )
    assert (a.session, a.session_name) == (told.session, told.name)
    again = world.sessions.tell(Tell(name=told.session, text="encore"))
    world.agent.vanish(again.run)
    world.sessions.sweep()
    assert k.state().attention[0].text == f"La session de l'instance {told.name} a été perdue (son processus a disparu)"


def test_an_instance_without_a_product_says_so_and_cannot_check_it(world, tmp_path):
    folder = tmp_path / "bare"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "b"\nname = "B"\nversion = "0.1.0"\n')
    k = keeper(world, folder, tmp_path)
    assert (k.state().attention[0].kind, k.state().attention[0].act) == ("no_product", "start")
    with pytest.raises(DomainError) as e:
        k.product()
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_PRODUCT")


def test_the_product_check_is_kept_and_a_check_of_another_product_is_not_used(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    assert k.state().product is None  # nothing touches the network until asked
    p = k.product()
    assert (p.product, p.reachable, p.why, p.checked_at) == ("acme/app", True, "", p.checked_at) and k.state().product == p
    world.product_down = "fatal: could not read Username"
    assert k.product().reachable is False and "unreachable" in kinds(k)
    (demo / FILE).write_text(TOML.replace("acme/app", "acme/other"))
    moved = keeper(world, demo, tmp_path)  # restarted on another Product: the former check says nothing of it
    moved._product = k.state().product
    assert "unreachable" not in kinds(moved)


def test_the_product_is_asked_for_its_head_without_a_prompt(tmp_path):
    assert url("acme/app") == "https://github.com/acme/app.git"
    assert remote_head(str(tmp_path / "nowhere")) != ""  # not a repository: git says why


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


def test_bare_there_is_no_product_nor_icon(world):
    for act in (world.instance.product, world.instance.icon):
        with pytest.raises(DomainError) as e:
            act()
        assert e.value.code == "NO_INSTANCE"


def test_about_says_whether_the_console_may_update_debussy(world, demo, tmp_path):
    assert keeper(world, demo, tmp_path, home=tmp_path / "src").about().updatable is True
    a = keeper(world, demo, tmp_path).about()
    assert a.updatable is False and a.runtime == tmp_path / "state"  # installed
    assert world.instance.about().updatable is False  # bare


def test_the_product_answers_when_its_repository_has_a_head(tmp_path, monkeypatch):
    import subprocess

    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@x", "commit", "-q", "--allow-empty", "-m", "x"], check=True
    )
    assert remote_head(str(repo)) == ""

    def boom(*a, **kw):
        raise OSError("no git here")

    monkeypatch.setattr(subprocess, "run", boom)
    assert remote_head(str(repo)) == "no git here"


def test_agents_that_hold_posts_with_no_file_wait_with_the_template_to_pull():
    i = Instance(folder=Path("/x"), id="d", name="D", version="0.0.0", product="o/r")
    unfilled = [Unfilled(agent="hr", template="hr@1", posts=["Poste (B)"])]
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
        product=None,
        unfilled=unfilled,
    )[-1:]
    assert (a.kind, a.tone, a.text) == ("unfilled", "info", "1 agent sans fichier tenant un poste : générique")
    assert a.detail == "hr (Poste (B)) : debussy instance agents pull --id hr"
