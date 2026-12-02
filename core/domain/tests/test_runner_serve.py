"""The runner's half of the orders (ADR 0106, card 300, 300-1.5): what a runner takes from its Hub, once, in order, by family, and what it
fetches for a run. The Hub is `HubInMemory` over a `Runners`; the runs are those of a stand-in for Claude Code."""

import json
import os
import stat
import sys
import time
from contextlib import suppress
from dataclasses import replace

from debussy.kernel.work import Work
from debussy.runners import HubInMemory, Report, Runners, serve
from debussy.schema import open_ledger
from debussy.session import performer
from debussy.session.claude import read_stream
from debussy.session.places import PlaceKey
from debussy.session.remote import Remote
from debussy.session.runner import Launch

ECHO = "import json, sys\nprint(json.dumps({'type': 'result', 'result': sys.stdin.read(), 'num_turns': 1}), flush=True)\n"


class Counting(HubInMemory):
    """A Hub that counts the takes it gives."""

    takes = 0

    def take(self, order, former=""):
        self.takes += 1
        return super().take(order, former)


class Site:
    def __init__(self, tmp_path, stub=ECHO):
        claude = tmp_path / "claude"
        claude.write_text(f"#!{sys.executable}\n{stub}")
        claude.chmod(claude.stat().st_mode | stat.S_IEXEC)
        self.claude = claude
        self.hub_root = tmp_path / "hub"
        self.there = tmp_path / "runner"
        self.runners = Runners(open_ledger(":memory:"), tmp_path / "runners")
        self.runner = self.runners.join("jc", "laptop").id
        self.remote = Remote(self.runners, {"claude": read_stream})
        self.hub = Counting(self.runners, self.runner, {"runtime": self.hub_root})

    def serving(self, performers=None):
        """A runner that starts (or restarts) from its folder."""
        return serve(self.hub, performers or {"run": performer(self.there, {"DEBUSSY_CLAUDE": str(self.claude)})}, self.there)

    def launch(self, run="r-1", told=(("go", ()),)):
        launch = Launch(
            session="s-1", run=run, told=told, cwd=PlaceKey("runtime:work/1"), model="sonnet", harness="claude", runner=self.runner
        )
        return replace(self.remote.launch(launch), harness="claude")  # what `Harnesses` does of the ref

    def ended(self, ref, server):
        for _ in range(500):
            server.turn()
            ev = self.remote.observe(ref)
            if not ev.alive:
                return ev
            time.sleep(0.02)
        raise AssertionError("the run did not end")


def test_a_runner_fetches_a_told_file_by_its_key_and_reads_it_at_its_own_path(tmp_path):
    site = Site(tmp_path)
    key = PlaceKey("runtime:media/sessions/s-1/a.txt")
    (site.hub_root / "media/sessions/s-1").mkdir(parents=True)
    (site.hub_root / "media/sessions/s-1/a.txt").write_text("le contenu du siège")
    ev = site.ended(site.launch(told=(("regarde", (key,)),)), site.serving())
    path = site.there / "media/sessions/s-1/a.txt"
    assert path.read_text() == "le contenu du siège"
    assert str(path) in ev.summary.result and str(site.hub_root) not in ev.summary.result


class Family:
    """A performer that keeps the orders it was given."""

    def __init__(self):
        self.kinds = []

    def perform(self, order, secret, hub):
        self.kinds.append(order.kind)
        return None

    def pump(self, hub):
        pass


def test_an_order_of_a_kind_reaches_its_performer_alone(tmp_path):
    site = Site(tmp_path)
    one, two = Family(), Family()
    for kind in ("one.go", "two.go", "three.go", "one.again"):
        site.runners.order(site.runner, kind, "", "ref")
    site.serving({"one": one, "two": two}).turn()
    assert (one.kinds, two.kinds) == (["one.go", "one.again"], ["two.go"])
    (refused,) = [o for o in site.runners.orders_of("ref") if o.kind == "three.go"]
    assert refused.report is not None and "pas de cette sorte ici" in refused.report.why


class Done(Family):
    """A performer whose orders end at once."""

    def perform(self, order, secret, hub):
        super().perform(order, secret, hub)
        return Report(code=0)


class Dropping(Counting):
    """A Hub whose answer to the first report is lost: the order is taken and done, and the runner learns nothing."""

    dropped = False

    def report(self, order, report):
        if not self.dropped:
            self.dropped = True
            raise OSError("la liaison est coupée")
        super().report(order, report)


def test_a_runner_whose_report_was_lost_takes_its_order_again_by_the_secret_it_kept(tmp_path):
    site = Site(tmp_path)
    site.hub = Dropping(site.runners, site.runner, {})
    (order,) = [site.runners.order(site.runner, "one.go", "", "ref")]
    family = Done()
    with suppress(OSError):  # the link dropped between the take and the report
        site.serving({"one": family}).turn()
    assert [o.taken_at != "" for o in site.runners.orders_of("ref")] == [True]
    site.serving({"one": family}).turn()  # the next turn, or a restart, goes on from the take it kept
    (ended,) = site.runners.orders_of("ref")
    assert ended.id == order.id and ended.report is not None and ended.report.code == 0


class Muting(Counting):
    """A Hub whose answer to the first take is lost: the Hub recorded the take, the runner never saw its secret."""

    muted = False

    def take(self, order, former=""):
        taken = super().take(order, former)
        if not self.muted:
            self.muted = True
            raise OSError("la liaison est coupée")
        return taken


def test_a_runner_whose_take_was_lost_takes_its_order_again_without_a_secret(tmp_path):
    site = Site(tmp_path)
    site.hub = Muting(site.runners, site.runner, {})
    order = site.runners.order(site.runner, "one.go", "", "ref")
    family = Done()
    with suppress(OSError):  # the link dropped after the Hub recorded the take
        site.serving({"one": family}).turn()
    assert [o.taken_at != "" for o in site.runners.orders_of("ref")] == [True] and family.kinds == []
    site.serving({"one": family}).turn()  # the next turn finds its order still pending and takes it again
    (ended,) = site.runners.orders_of("ref")
    assert ended.id == order.id and ended.report is not None and ended.report.code == 0
    assert family.kinds == ["one.go"]


def test_a_runner_restarted_takes_no_order_twice_and_resumes_its_streams(tmp_path, monkeypatch):
    gate = tmp_path / "gate"
    monkeypatch.setenv("GATE", str(gate))
    stub = (
        "import json, os, sys, time\nsys.stdin.read()\n"
        "print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'avant'}]}}), flush=True)\n"
        "while not os.path.exists(os.environ['GATE']):\n    time.sleep(0.02)\n"
        "print(json.dumps({'type': 'result', 'result': 'fait', 'num_turns': 1}), flush=True)\n"
    )
    site = Site(tmp_path, stub)
    ref = site.launch()
    first = site.serving()
    for _ in range(500):
        first.turn()
        if site.remote.observe(ref, steps=5).steps:
            break
        time.sleep(0.02)
    assert [s.text for s in site.remote.observe(ref, steps=5).steps] == ["avant"] and site.hub.takes == 1
    gate.write_text("go")
    (pid,) = [r["ref"]["pid"] for r in json.loads((site.there / "runs.json").read_text()).values()]
    os.waitpid(
        pid, 0
    )  # the supervisor was this process's child: once the first runner is gone, init reaps it, and the second sees it ended
    ev = site.ended(ref, site.serving())  # a new process of the runner: what it has done is on its disk
    assert site.hub.takes == 1  # the order taken is not taken again
    assert ev.summary.result == "fait"
    assert [s.text for s in site.remote.observe(ref, steps=5).steps] == ["avant"]  # what was pushed before the restart is still there, once


def test_a_run_at_a_runner_finds_the_launcher_pinned_to_its_hub_first_on_its_path(tmp_path):
    stub = "import json, shutil\nprint(json.dumps({'type': 'result', 'result': open(shutil.which('debussy')).read(), 'num_turns': 1}), flush=True)\n"
    site = Site(tmp_path, stub)
    work = Work.pinned("https://hub.example:3152", "AB" * 32, tmp=tmp_path / "tmp")
    server = site.serving({"run": performer(site.there, {"DEBUSSY_CLAUDE": str(site.claude)}, work)})
    ev = site.ended(site.launch(), server)
    assert (
        '"https://hub.example:3152"' in ev.summary.result and f'"{"ab" * 32}"' in ev.summary.result
    )  # the Hub's door, pinned, not a gateway here
