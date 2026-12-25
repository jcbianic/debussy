import contextlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

from debussy.kernel import extension
from debussy.kernel.errors import DomainError
from debussy.kernel.settings import Settings
from debussy_cli import stack
from debussy_cli.stack import Command, Stack, StartError


def settings(tmp_path, **env):
    return stack.Site.of(Settings.from_env({"DEBUSSY_HOME": str(tmp_path), **env}))


def console(tmp_path, *, modules=True, built=False):
    """A console in a checkout at `tmp_path`, its dependencies installed from its lockfile (`modules`) and, if `built`, built from its
    sources as they are."""
    c = tmp_path / "core" / "console"
    (c / "app").mkdir(parents=True)
    (c / "app" / "app.vue").write_text("<template />")
    (c / "pnpm-lock.yaml").write_text("lock v1")
    if modules:
        (c / "node_modules" / ".bin").mkdir(parents=True)
        (c / "node_modules" / ".bin" / "nuxt").touch()
        (c / "node_modules" / stack.LOCKED).write_text(stack.lock_key(c))
    if built:
        (c / ".output" / "server").mkdir(parents=True)
        (c / ".output" / "server" / "index.mjs").write_text("")
        (c / ".output" / stack.MARKER).write_text(stack.sources_key(c))
    return c


def test_a_fresh_checkout_installs_then_builds_from_its_sources(tmp_path):
    s = settings(tmp_path)
    console(tmp_path, modules=False)
    steps = stack.prepare_steps(s)
    assert [x.name for x in steps] == ["install", "build"]
    assert steps[0].argv == ("pnpm", "install", "--frozen-lockfile")
    c = tmp_path / "core" / "console"
    assert steps[0].marker == (c / "node_modules" / stack.LOCKED, stack.lock_key(c))
    assert steps[1].env == {"MIMALLOC_PURGE_DELAY": "0"} and steps[1].marker == (c / ".output" / ".built-from", stack.sources_key(c))
    script = json.loads((Path(__file__).parents[2] / "console" / "package.json").read_text())["scripts"]["build"].split()
    assert steps[1].argv == (f"{c}/node_modules/.bin/{script[0]}", *script[1:])  # not under `pnpm`, which a stopped start leaves at work


def test_a_checkout_named_by_a_relative_path_is_built_by_its_own_nuxt(tmp_path, monkeypatch):
    c = console(tmp_path)
    monkeypatch.chdir(tmp_path)
    (build,) = stack.prepare_steps(settings(Path(".")))
    assert build.argv[0] == f"{c}/node_modules/.bin/nuxt"  # run in the console's folder, from where a relative path leads nowhere


def test_a_build_from_other_sources_is_redone_as_after_a_pull(tmp_path):
    c = console(tmp_path, built=True)
    (c / "layers" / "instance").mkdir(parents=True)
    (c / "layers" / "instance" / "nuxt.config.ts").write_text("export default {}")
    assert [x.name for x in stack.prepare_steps(settings(tmp_path))] == ["build"]
    (c / "node_modules" / "x").mkdir()
    (c / ".nuxt").mkdir()
    assert stack.sources_key(c) == stack.sources_key(c)


def with_layer(tmp_path, files=None):
    """A site that builds with the console layer of an extension turned on, a folder outside the console's sources."""
    layer = tmp_path / "ext" / "console"
    layer.mkdir(parents=True)
    for name, text in (files or {"nuxt.config.ts": "export default {}"}).items():
        (layer / name).write_text(text)
    return replace(settings(tmp_path), layers=(layer,)), layer


def test_the_console_is_built_with_the_layers_of_the_extensions_turned_on(tmp_path):
    c = console(tmp_path, built=True)
    s, layer = with_layer(tmp_path)
    assert [x.name for x in stack.prepare_steps(s)] == ["build"]
    [build] = stack.prepare_steps(s)
    assert build.env == {"MIMALLOC_PURGE_DELAY": "0", stack.LAYERS: str(layer)}
    assert build.marker == (c / ".output" / ".built-from", stack.sources_key(c, s.layers))
    [dev] = [x for x in stack.commands(s, dev=True) if x.name == "console"]
    assert dev.env[stack.LAYERS] == str(layer)
    [nxt] = stack.next_console_steps(s)
    assert nxt.env[stack.LAYERS] == str(layer) and nxt.env["CONSOLE_OUTPUT_DIR"]


def test_a_layer_of_an_extension_turned_off_leaves_the_build_as_it_was(tmp_path):
    c = console(tmp_path, built=True)
    s = settings(tmp_path)
    assert stack.prepare_steps(s) == [] and stack.LAYERS not in stack.prepare_steps(s, build=True)[0].env
    assert stack.sources_key(c) == stack.sources_key(c, ())


def test_the_key_of_the_sources_follows_the_layers_files_and_their_place(tmp_path):
    c = console(tmp_path)
    one, layer = with_layer(tmp_path)
    before = stack.sources_key(c, one.layers)
    (layer / "plugin.ts").write_text("export default 1")
    assert stack.sources_key(c, one.layers) != before != stack.sources_key(c)
    other = tmp_path / "other"
    other.mkdir()
    assert stack.sources_key(c, (layer, other)) != stack.sources_key(c, (other, layer))


def test_dependencies_from_another_lockfile_are_installed_again(tmp_path):
    c = console(tmp_path, built=True)
    (c / "pnpm-lock.yaml").write_text("lock v2")
    assert [x.name for x in stack.prepare_steps(settings(tmp_path))] == ["install", "build"]


def test_an_up_to_date_build_is_not_redone(tmp_path):
    console(tmp_path, built=True)
    assert stack.prepare_steps(settings(tmp_path)) == []


def test_a_build_serves_any_gateway_address_which_the_console_reads_when_it_runs(tmp_path):
    console(tmp_path, built=True)
    s = settings(tmp_path, DEBUSSY_GATEWAY_PORT="9999")
    assert stack.prepare_steps(s) == []  # another port, the same build: an e2e on a free port builds once
    [co] = [x for x in stack.commands(s) if x.name == "console"]
    assert co.env["NUXT_CORE_URL"] == "http://127.0.0.1:9999"


def test_build_flag_forces_the_build(tmp_path):
    console(tmp_path, built=True)
    assert [x.name for x in stack.prepare_steps(settings(tmp_path), build=True)] == ["build"]


def test_a_build_without_its_marker_is_redone(tmp_path):
    c = console(tmp_path, built=True)
    (c / ".output" / stack.MARKER).unlink()
    assert [x.name for x in stack.prepare_steps(settings(tmp_path))] == ["build"]


def built_with(s, text):
    """`.output` as a build of `s`'s sources would leave it, its server saying `text`."""
    out = s.console_dir / ".output"
    (out / "server").mkdir(parents=True, exist_ok=True)
    (out / "server" / "index.mjs").write_text(text)
    (out / stack.MARKER).write_text(stack.built_for(s))


def test_a_build_from_other_layers_is_set_aside_and_serves_again_when_they_do(tmp_path):
    c = console(tmp_path)
    plain = settings(tmp_path)
    layered, _ = with_layer(tmp_path)
    built_with(plain, "plain")
    assert not stack.reuse_console(plain) and stack.prepare_steps(plain) == []
    assert not stack.reuse_console(layered)
    assert not (c / ".output").exists() and [x.name for x in stack.prepare_steps(layered)] == ["build"]
    built_with(layered, "layered")
    assert stack.reuse_console(plain)
    assert (c / ".output" / "server" / "index.mjs").read_text() == "plain" and stack.prepare_steps(plain) == []
    assert stack.reuse_console(layered) and (c / ".output" / "server" / "index.mjs").read_text() == "layered"


def test_two_starts_of_a_checkout_prepare_its_console_one_after_the_other_and_share_the_build(tmp_path):
    console(tmp_path)
    s, told, waits, found = settings(tmp_path), [], threading.Event(), []

    def say(text):
        told.append(text)
        waits.set()

    def second():
        with stack.preparing(s, say):
            found.append(stack.prepare_steps(s))

    with stack.preparing(s, told.append):
        assert [x.name for x in stack.prepare_steps(s)] == ["build"]
        other = threading.Thread(target=second)
        other.start()
        assert waits.wait(10)
        other.join(0.05)  # were it not held, it would go on meanwhile
        assert other.is_alive() and not found
        built_with(s, "first")
    other.join(10)
    assert found == [[]] and told == ["console: another start is preparing it, waiting…"]


def test_at_most_three_builds_stay_aside_the_oldest_goes(tmp_path):
    c = console(tmp_path)
    sites = [replace(settings(tmp_path), layers=(tmp_path / f"layer{i}",)) for i in range(5)]
    for i, s in enumerate(sites):
        (tmp_path / f"layer{i}").mkdir()
        (tmp_path / f"layer{i}" / "x.ts").write_text(str(i))
        for old in (c / stack.ASIDE).glob("*"):
            os.utime(old, (0, old.stat().st_mtime - 1))  # of an age with the next, were both set aside in one tick of the file system
        stack.reuse_console(s)
        built_with(s, str(i))
    stack.reuse_console(settings(tmp_path))
    kept = sorted(p.name for p in (c / stack.ASIDE).iterdir())
    assert kept == sorted(stack.built_for(s) for s in sites[2:])


def test_a_build_with_a_marker_of_an_older_form_is_not_set_aside(tmp_path):
    c = console(tmp_path)
    (c / ".output" / "server").mkdir(parents=True)
    (c / ".output" / "server" / "index.mjs").write_text("")
    (c / ".output" / stack.MARKER).write_text("http://127.0.0.1:3151 0123456789abcdef")
    assert not stack.reuse_console(settings(tmp_path)) and not (c / stack.ASIDE).exists()
    assert [x.name for x in stack.prepare_steps(settings(tmp_path))] == ["build"]


def test_dev_mode_never_builds(tmp_path):
    console(tmp_path)
    assert stack.prepare_steps(settings(tmp_path), dev=True) == []
    console_dir = tmp_path / "core" / "console"
    shutil.rmtree(console_dir / "node_modules")
    assert [x.name for x in stack.prepare_steps(settings(tmp_path), dev=True)] == ["install"]


def test_the_services_start_gateway_first(tmp_path):
    s = settings(tmp_path, DEBUSSY_GATEWAY_PORT="4000", DEBUSSY_CONSOLE_PORT="4001")
    gw, co = stack.commands(s)
    assert (gw.name, co.name) == ("gateway", "console")
    assert gw.argv == (sys.executable, "-m", "debussy_gateway.app") and gw.url == "http://127.0.0.1:4000/health"
    assert (
        gw.env["DEBUSSY_GATEWAY_PORT"] == "4000"
        and gw.env["DEBUSSY_HOME"] == str(tmp_path)
        and gw.env["DEBUSSY_RUNTIME"] == str(tmp_path / "runtime")
    )
    assert gw.env["DEBUSSY_START_PID"] == str(os.getpid()), "the gateway knows the start that takes its requests (567 C1)"
    assert co.argv == ("node", "--no-memory-reducer", ".output/server/index.mjs") and co.url == "http://127.0.0.1:4001"
    assert co.env["PORT"] == "4001" and co.env["NUXT_CORE_URL"] == "http://127.0.0.1:4000" and co.cwd == tmp_path / "core" / "console"
    assert co.env["NITRO_SHUTDOWN_TIMEOUT"] == "1000", (
        "the stream a browser holds (/api/changes) never ends: the stop waits a second for it"
    )


def an_instance(tmp_path, ports=""):
    folder = tmp_path / "acme"
    folder.mkdir(exist_ok=True)
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n' + ports)
    return {"DEBUSSY_INSTANCE": str(folder), "XDG_STATE_HOME": str(tmp_path / "st")}


def test_the_ports_come_from_the_default_then_the_file_then_the_environment(tmp_path):
    none = settings(tmp_path)
    assert (none.gateway_port, none.console_port, none.gateway_from, none.console_from) == (3151, 3150, "default", "default")
    bare = settings(tmp_path, **an_instance(tmp_path))
    assert (bare.gateway_port, bare.console_port, bare.gateway_from) == (3151, 3150, "default")
    file = an_instance(tmp_path, "[ports]\ngateway = 3251\nconsole = 3250\n")
    s = settings(tmp_path, **file)
    assert (s.gateway_port, s.console_port, s.gateway_from, s.console_from) == (3251, 3250, "debussy.toml", "debussy.toml")
    s = settings(tmp_path, DEBUSSY_GATEWAY_PORT="4000", **file)
    assert (s.gateway_port, s.gateway_from) == (4000, "environment")
    assert (s.console_port, s.console_from) == (3250, "debussy.toml")


def test_a_port_the_file_leaves_out_keeps_its_default_and_says_so(tmp_path):
    s = settings(tmp_path, **an_instance(tmp_path, "[ports]\nconsole = 3250\n"))
    assert (s.gateway_port, s.gateway_from, s.console_port, s.console_from) == (3151, "default", 3250, "debussy.toml")


def test_a_port_the_file_writes_at_its_default_is_still_the_file_s(tmp_path):
    s = settings(tmp_path, **an_instance(tmp_path, "[ports]\ngateway = 3151\n"))
    assert (s.gateway_port, s.gateway_from, s.console_from) == (3151, "debussy.toml", "default")


def test_the_two_ports_must_differ_whatever_gave_them(tmp_path):
    same = settings(tmp_path, DEBUSSY_CONSOLE_PORT="3251", **an_instance(tmp_path, "[ports]\ngateway = 3251\n"))
    with pytest.raises(DomainError) as e:
        stack.apart(same)
    assert e.value.code == "PORT" and "gateway (debussy.toml)" in e.value.why and "console (environment)" in e.value.why
    assert "3251" in e.value.why
    assert stack.apart(settings(tmp_path)).gateway_port == 3151


@pytest.mark.parametrize("value", [0, 65536, -1])
def test_a_port_an_option_gives_is_held_to_the_same_rule(value):
    with pytest.raises(DomainError) as e:
        stack.option_port("--gateway-port", value)
    assert e.value.code == "PORT" and "--gateway-port" in e.value.why
    assert stack.option_port("--gateway-port", 65535) == 65535


def test_the_services_listen_where_the_file_says(tmp_path):
    s = settings(tmp_path, **an_instance(tmp_path, "[ports]\ngateway = 3251\nconsole = 3250\n"))
    gw, co = stack.commands(s)
    assert gw.env["DEBUSSY_GATEWAY_PORT"] == "3251" and gw.url == "http://127.0.0.1:3251/health"
    assert co.env["PORT"] == "3250" and co.env["NUXT_CORE_URL"] == "http://127.0.0.1:3251"


@pytest.mark.parametrize("given", ["0", "65536", "abc", "-1", "3.5"])
def test_a_port_the_environment_gives_wrong_is_invalid_whatever_the_file_says(tmp_path, given):
    with pytest.raises(DomainError) as e:
        settings(tmp_path, DEBUSSY_CONSOLE_PORT=given, **an_instance(tmp_path, "[ports]\nconsole = 3250\n"))
    assert e.value.code == "PORT" and "DEBUSSY_CONSOLE_PORT" in e.value.why


def test_the_gateway_is_told_the_instance_so_the_sessions_it_runs_know_it(tmp_path):
    assert "DEBUSSY_INSTANCE" not in stack.commands(settings(tmp_path))[0].env
    folder = tmp_path / "acme"
    folder.mkdir()
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    gw = stack.commands(settings(tmp_path, DEBUSSY_INSTANCE=str(folder), XDG_STATE_HOME=str(tmp_path / "st")))[0]
    assert gw.env["DEBUSSY_INSTANCE"] == str(folder) and gw.env["DEBUSSY_RUNTIME"] == str(tmp_path / "st" / "debussy" / "acme")


def test_dev_runs_nuxt_dev_on_the_console_port(tmp_path):
    co = stack.commands(settings(tmp_path), dev=True)[1]
    assert co.argv[:4] == ("pnpm", "exec", "nuxt", "dev") and "3150" in co.argv


PRIVATE = "192.168.1.20"


def test_the_console_listens_on_loopback_unless_an_option_the_environment_or_the_file_says_otherwise(tmp_path):
    none = settings(tmp_path, **an_instance(tmp_path))
    assert (none.listen, none.listen_from, none.console_url) == ("127.0.0.1", "default", "http://127.0.0.1:3150")
    file = settings(tmp_path, **an_instance(tmp_path, f'[listen]\naddress = "{PRIVATE}"\n'))
    assert (file.listen, file.listen_from, file.console_url) == (PRIVATE, "debussy.toml", f"http://{PRIVATE}:3150")
    env = settings(tmp_path, DEBUSSY_LISTEN_ADDRESS="10.0.0.5", **an_instance(tmp_path, f'[listen]\naddress = "{PRIVATE}"\n'))
    assert (env.listen, env.listen_from) == ("10.0.0.5", "environment")
    assert settings(tmp_path, DEBUSSY_LISTEN_ADDRESS="").listen_from == "default"
    assert stack.option_listen(" 10.0.0.6 ") == "10.0.0.6"
    with pytest.raises(DomainError) as e:
        stack.option_listen(" ")
    assert e.value.code == "LISTEN" and "--listen" in e.value.why


def test_an_address_of_ipv6_is_bracketed_in_the_url():
    assert replace(stack.Site(None, Path("/r")), listen="fd00::5").console_url == "http://[fd00::5]:3150"


def test_the_console_listens_on_the_address_and_the_gateway_on_loopback(tmp_path):
    s = replace(settings(tmp_path), listen=PRIVATE)
    gw, co = stack.commands(s)
    assert co.env["HOST"] == PRIVATE and co.url == f"http://{PRIVATE}:3150"
    assert gw.url == "http://127.0.0.1:3151/health" and "HOST" not in gw.env  # the gateway's listen is loopback in its own main
    assert co.env["NUXT_CORE_URL"] == "http://127.0.0.1:3151"
    assert co.env["DEBUSSY_CONSOLE_HOSTS"] == f"{PRIVATE}:3150"


def test_on_loopback_the_console_answers_to_its_loopback_names_and_the_gateway_is_not_exposed(tmp_path):
    gw, co = stack.commands(settings(tmp_path))
    assert co.env["HOST"] == "127.0.0.1"
    assert co.env["DEBUSSY_CONSOLE_HOSTS"].split(",") == ["127.0.0.1:3150", "localhost:3150", "[::1]:3150"]
    assert "DEBUSSY_LISTEN_EXPOSED" not in gw.env


def test_off_loopback_the_gateway_is_told_the_seat_is_exposed_so_the_key_opens_no_door(tmp_path):
    gw, _ = stack.commands(replace(settings(tmp_path), listen=PRIVATE))
    assert gw.env["DEBUSSY_LISTEN_EXPOSED"] == "1"


def refused(tmp_path, listen, *, dev=False, logins=None, **env):
    return stack.listen_refusal(replace(settings(tmp_path, **env), listen=listen, listen_from="option"), dev=dev, logins=logins)


@pytest.mark.parametrize("listen", ["127.0.0.1", "::1", PRIVATE, "10.1.2.3", "172.16.0.9", "fd00::5"])
def test_loopback_and_private_addresses_may_be_listened_on(tmp_path, listen):
    assert refused(tmp_path, listen, logins=1) is None


@pytest.mark.parametrize("listen", ["0.0.0.0", "::"])
def test_refuse_an_unspecified_address(tmp_path, listen):
    why = refused(tmp_path, listen, logins=1)
    assert why and listen in why and "every interface" in why and "from option" in why


@pytest.mark.parametrize("listen", ["8.8.8.8", "1.1.1.1", "2606:4700::1"])
def test_refuse_an_address_that_is_not_private(tmp_path, listen):
    why = refused(tmp_path, listen, logins=1)
    assert why and listen in why and "private" in why


@pytest.mark.parametrize("listen", ["localhost", "seat.local", "192.168.1"])
def test_refuse_a_name_rather_than_an_ip_address(tmp_path, listen):
    why = refused(tmp_path, listen, logins=1)
    assert why and listen in why and "IP address" in why


def test_refuse_dev_off_loopback_and_allow_it_on_loopback(tmp_path):
    why = refused(tmp_path, PRIVATE, dev=True, logins=1)
    assert why and "--dev" in why and "loopback" in why
    assert refused(tmp_path, "127.0.0.1", dev=True, logins=0) is None


def test_refuse_to_listen_off_loopback_without_an_active_login(tmp_path):
    why = refused(tmp_path, PRIVATE, logins=0)
    assert why and "login" in why and "debussy director invite" in why
    assert refused(tmp_path, PRIVATE, logins=None) is None
    assert refused(tmp_path, "127.0.0.1", logins=0) is None


def test_no_console_is_the_gateway_alone(tmp_path):
    assert [c.name for c in stack.commands(settings(tmp_path), console=False)] == ["gateway"]


class Proc:
    def __init__(self, pid, alive=True, rc=None):
        self.pid, self.alive, self.returncode = pid, alive, rc

    def poll(self):
        return None if self.alive else self.returncode


class Fakes:
    def __init__(self, tmp_path, ready_after=1):
        self.procs: list[Any] = []
        self.started: list[Any] = []
        self.killed: list[tuple[int, int]] = []
        self.answers: dict[str, Any] = {}
        self.t, self.ready_after = 0.0, ready_after
        self.probes: dict[str, int] = {}
        self.stack = Stack(
            tmp_path / "logs",
            popen=self.popen,
            run=self.run,
            probe=self.probe,
            which=lambda e: "/bin/" + e,
            clock=lambda: self.t,
            sleep=self.sleep,
            kill=lambda pid, sig: self.killed.append((pid, sig)),
            say=lambda m: self.said.append(m),
        )
        self.said, self.ran, self.envs, self.rc = [], [], [], 0

    def popen(self, argv, **kw):
        p = Proc(100 + len(self.procs))
        self.procs.append(p)
        self.started.append((argv, kw["cwd"], kw["env"], kw.get("start_new_session")))
        return p

    def run(self, argv, **kw):
        self.ran.append((argv, kw["cwd"], kw["stdout"]))
        self.envs.append(kw["env"])
        return subprocess.CompletedProcess(argv, self.rc)

    def probe(self, url):
        self.probes[url] = self.probes.get(url, 0) + 1
        return self.answers.get(url, self.probes[url] > self.ready_after)

    def sleep(self, s):
        self.t += s


def svc(name, url="http://x/", **kw):
    return Command(name, (name,), kw.pop("cwd", None) or __import__("pathlib").Path("/"), url=url, **kw)


@pytest.mark.proves("445:C3")
def test_a_port_another_program_holds_says_its_pid_and_not_debussy_stop(tmp_path):
    f = Fakes(tmp_path)
    f.answers["http://127.0.0.1:3451/health"] = True
    st = Stack(tmp_path / "logs", probe=f.probe, which=lambda e: "/bin/" + e, occupant={3451: (4242, "python3")}.get)
    with pytest.raises(StartError) as e:
        st.up([svc("gateway", "http://127.0.0.1:3451/health", origin="debussy.toml")])
    assert str(e.value) == (
        "gateway: http://127.0.0.1:3451/health already answers: pid 4242 (python3), not this instance's; "
        "free the port or set another (port from debussy.toml)"
    )
    assert "debussy stop" not in str(e.value)


def test_a_port_held_by_what_cannot_be_read_keeps_the_message_as_it_was(tmp_path):
    f = Fakes(tmp_path)
    f.answers["http://127.0.0.1:3451/health"] = True
    asked = []
    st = Stack(tmp_path / "logs", probe=f.probe, which=lambda e: "/bin/" + e, occupant=lambda p: asked.append(p))
    with pytest.raises(StartError) as e:
        st.up([svc("gateway", "http://127.0.0.1:3451/health", origin="debussy.toml")])
    assert str(e.value) == (
        "gateway: http://127.0.0.1:3451/health already answers, something else is running there (port from debussy.toml)"
    )
    f.answers["http://c/"] = True
    with pytest.raises(StartError, match="something else is running there"):
        st.up([svc("console", "http://c/")])
    assert asked == [3451]


def test_a_port_that_already_answers_says_where_it_was_set(tmp_path):
    f = Fakes(tmp_path)
    f.answers["http://c/"] = True
    with pytest.raises(StartError, match=r"http://c/ already answers.*\(port from debussy\.toml\)"):
        f.stack.up([svc("console", "http://c/", origin="debussy.toml")])


def test_the_services_say_where_their_port_came_from(tmp_path):
    s = settings(tmp_path, DEBUSSY_GATEWAY_PORT="4000", **an_instance(tmp_path, "[ports]\nconsole = 3250\n"))
    assert [c.origin for c in stack.commands(s)] == ["environment", "debussy.toml"]


def test_up_starts_each_service_in_its_own_process_group_and_waits_for_it(tmp_path):
    f = Fakes(tmp_path)
    f.stack.up([svc("gateway", "http://g/"), svc("console", "http://c/")])
    assert [a[0][0] for a in f.started] == ["gateway", "console"] and all(a[3] for a in f.started)
    assert f.probes["http://g/"] >= 2 and any("gateway up on http://g/" in m for m in f.said)


def test_the_environment_of_a_service_is_added_to_the_callers(tmp_path):
    f = Fakes(tmp_path)
    f.stack.up([svc("gateway", env={"PORT": "9"})])
    assert f.started[0][2]["PORT"] == "9" and "PATH" in f.started[0][2]


def test_a_port_that_already_answers_is_refused_and_nothing_is_left_running(tmp_path):
    f = Fakes(tmp_path)
    f.answers["http://c/"] = True
    with pytest.raises(StartError, match="already answers"):
        f.stack.up([svc("gateway", "http://g/"), svc("console", "http://c/")])
    assert f.killed and f.killed[0][1] == signal.SIGTERM


def test_a_service_that_dies_at_start_is_reported_with_its_log(tmp_path):
    f = Fakes(tmp_path, ready_after=99)
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "gateway.log").write_text("boom: address in use\n")
    orig = f.popen

    def popen_dead(argv, **kw):
        p = orig(argv, **kw)
        p.alive, p.returncode = False, 3
        return p

    f.stack._popen = popen_dead
    with pytest.raises(StartError, match=r"gateway stopped at start \(exit 3\):\nboom: address in use"):
        f.stack.up([svc("gateway", "http://g/")])


def test_a_service_that_never_answers_times_out(tmp_path):
    f = Fakes(tmp_path, ready_after=10**9)
    with pytest.raises(StartError, match="did not answer on http://g/ within 5 s"):
        f.stack.up([svc("gateway", "http://g/")], timeout=5)
    assert f.killed


def test_a_missing_executable_is_named(tmp_path):
    f = Fakes(tmp_path)
    f.stack._which = lambda e: None
    with pytest.raises(StartError, match="`gateway` not found"):
        f.stack.up([svc("gateway")])
    with pytest.raises(StartError, match="`pnpm` not found"):
        f.stack.run([Command("install", ("pnpm", "install"), tmp_path)])


def test_wait_names_the_service_that_exited(tmp_path):
    f = Fakes(tmp_path)
    f.stack.up([svc("gateway", "http://g/"), svc("console", "http://c/")])
    f.procs[1].alive, f.procs[1].returncode = False, 1
    assert f.stack.wait() == "console"


def test_wait_returns_none_on_interrupt(tmp_path):
    f = Fakes(tmp_path)
    f.stack.up([svc("gateway", "http://g/")])
    f.stack._sleep = lambda s: (_ for _ in ()).throw(KeyboardInterrupt())
    assert f.stack.wait() is None


def test_down_terminates_then_kills_what_resists(tmp_path):
    f = Fakes(tmp_path)
    f.stack.up([svc("gateway", "http://g/"), svc("console", "http://c/")])
    f.procs[0].alive, f.procs[0].returncode = False, 0
    f.killed.clear()
    f.stack.down(grace=1)
    assert (100, signal.SIGTERM) in f.killed and (101, signal.SIGTERM) in f.killed
    assert (101, signal.SIGKILL) in f.killed and (100, signal.SIGKILL) not in f.killed
    f.killed.clear()
    f.stack.down()
    assert f.killed == []


def test_down_ignores_a_process_that_is_already_gone(tmp_path):
    f = Fakes(tmp_path)
    f.stack.up([svc("gateway", "http://g/")])
    f.stack._kill = lambda pid, sig: (_ for _ in ()).throw(ProcessLookupError())
    f.stack.down(grace=0)


def test_prepare_runs_steps_in_order_and_writes_the_marker(tmp_path):
    f = Fakes(tmp_path)
    marker = tmp_path / "out" / stack.MARKER
    f.stack.run(
        [Command("install", ("pnpm", "install"), tmp_path), Command("build", ("pnpm", "build"), tmp_path, marker=(marker, "http://g"))]
    )
    assert [r[0][1] for r in f.ran] == ["install", "build"] and marker.read_text() == "http://g"


def test_a_failing_step_stops_the_start_with_its_log_and_writes_no_marker(tmp_path):
    f = Fakes(tmp_path)
    f.rc = 1
    marker = tmp_path / "out" / stack.MARKER
    with pytest.raises(StartError, match="build failed \\(exit 1\\)"):
        f.stack.run([Command("build", ("pnpm", "build"), tmp_path, marker=(marker, "x"))])
    assert not marker.exists()


def test_steps_not_logged_write_to_the_terminal_and_fail_without_a_tail(tmp_path):
    f = Fakes(tmp_path)
    f.stack.run([Command("ruff", ("uv", "run", "ruff"), tmp_path)], logged=False)
    assert f.ran[0][2] is None and not (tmp_path / "logs" / "ruff.log").exists()
    f.rc = 2
    with pytest.raises(StartError, match=r"^ruff failed \(exit 2\)$"):
        f.stack.run([Command("ruff", ("uv", "run", "ruff"), tmp_path)], logged=False)


def test_a_step_that_does_not_inherit_runs_in_its_own_environment_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("DEBUSSY_RUNTIME", "/the/instance")
    f = Fakes(tmp_path)
    f.stack.run([Command("ruff", ("ruff",), tmp_path, {"A": "1"}, inherit=False), Command("fmt", ("fmt",), tmp_path, {"A": "1"})])
    assert f.envs[0] == {"A": "1"}
    assert f.envs[1]["A"] == "1" and f.envs[1]["DEBUSSY_RUNTIME"] == "/the/instance"


class Host:
    """The processes `running` and `stop` see: which pids live, which answer SIGTERM by exiting, what the gateway says."""

    def __init__(self, alive=(), answers=True, obeys=True):
        self.alive, self.answers, self.obeys = set(alive), answers, obeys
        self.signals: list[tuple[int, int]] = []
        self.t = 0.0

    def kill(self, pid, sig):
        if sig:
            self.signals.append((pid, sig))
        if pid not in self.alive:
            raise ProcessLookupError
        if sig == signal.SIGTERM and self.obeys:
            self.alive.discard(pid)

    def probe(self, url):
        return self.answers

    def sleep(self, s):
        self.t += s


def up(tmp_path, pid=4242):
    s = settings(tmp_path)
    s.runtime.mkdir(parents=True)
    stack.mark_up(s, pid)
    return s


def test_running_is_the_pid_of_a_start_whose_process_lives_and_gateway_answers(tmp_path):
    s = up(tmp_path)
    h = Host(alive={4242})
    assert stack.running(s, kill=h.kill, probe=h.probe) == 4242 and h.signals == []


def test_nothing_runs_without_a_pid_file(tmp_path):
    assert stack.running(settings(tmp_path), kill=Host().kill, probe=Host().probe) is None


@pytest.mark.parametrize("host", [Host(alive=()), Host(alive={4242}, answers=False)], ids=["process gone", "gateway silent"])
def test_a_pid_file_left_behind_is_not_running_and_is_removed(tmp_path, host):
    s = up(tmp_path)
    assert stack.running(s, kill=host.kill, probe=host.probe) is None and not stack.pidfile(s).exists()


def test_mark_down_removes_the_pid_file(tmp_path):
    s = up(tmp_path)
    stack.mark_down(s)
    stack.mark_down(s)
    assert not stack.pidfile(s).exists()


def test_stop_interrupts_the_start_as_ctrl_c_would_and_waits_until_it_is_gone(tmp_path):
    s = up(tmp_path)
    h = Host(alive={4242})
    assert stack.stop(s, kill=h.kill, probe=h.probe, clock=lambda: h.t, sleep=h.sleep) == 4242
    assert h.signals == [(4242, signal.SIGTERM)] and not stack.pidfile(s).exists()


def test_stop_with_nothing_up_signals_nothing(tmp_path):
    h = Host()
    assert stack.stop(settings(tmp_path), kill=h.kill, probe=h.probe) is None and h.signals == []


def test_a_start_that_does_not_stop_in_time_is_reported_and_left_alone(tmp_path):
    s = up(tmp_path)
    h = Host(alive={4242}, obeys=False)
    with pytest.raises(StartError, match=r"pid 4242\) did not stop within 3 s"):
        stack.stop(s, kill=h.kill, probe=h.probe, clock=lambda: h.t, sleep=h.sleep, timeout=3)
    assert h.signals == [(4242, signal.SIGTERM)] and stack.pidfile(s).exists()


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_a_real_process_comes_up_answers_and_goes_down(tmp_path):
    port = _free_port()
    url = f"http://127.0.0.1:{port}/"
    real = Stack(tmp_path / "logs")
    cmd = Command("web", (sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"), tmp_path, url=url)
    real.up([cmd], timeout=20)
    try:
        assert stack.http_ok(url)
    finally:
        real.down()
    assert not stack.http_ok(url)


def test_a_real_process_that_dies_is_reported(tmp_path):
    real = Stack(tmp_path / "logs")
    with pytest.raises(StartError, match=r"stopped at start \(exit 1\):\n.*kaboom"):
        real.up(
            [Command("bad", (sys.executable, "-c", "import sys; print('kaboom'); sys.exit(1)"), tmp_path, url="http://127.0.0.1:1/")],
            timeout=20,
        )


def test_http_ok_is_false_on_a_closed_port_and_true_on_an_http_error(tmp_path):
    assert not stack.http_ok(f"http://127.0.0.1:{_free_port()}/")
    assert not stack.http_ok("not a url")


class Late(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(1.2)
        self.send_error(503)


@pytest.mark.slow
def test_a_gateway_under_load_which_answers_late_is_up():
    with HTTPServer(("127.0.0.1", 0), Late) as late:
        threading.Thread(target=late.serve_forever, daemon=True).start()
        assert stack.http_ok(f"http://127.0.0.1:{late.server_port}/health")
        late.shutdown()


@pytest.mark.slow
def test_an_address_that_takes_no_connection_is_given_up_long_before_a_late_answer():
    with socket.create_server(("127.0.0.1", 0), backlog=0) as deaf, contextlib.ExitStack() as held:
        with pytest.raises(TimeoutError):
            while True:  # until its queue is full: what comes then is dropped, as by the router of another network
                held.enter_context(socket.create_connection(deaf.getsockname(), timeout=0.2))
        asked = time.monotonic()
        assert not stack.http_ok(f"http://127.0.0.1:{deaf.getsockname()[1]}/health")
        assert time.monotonic() - asked < 5


def installed(tmp_path):
    return stack.Site(None, tmp_path / "state")


def shipped(tmp_path, files=("package.json", "app/app.vue")):
    src = tmp_path / "wheel" / "console"
    for f in files:
        (src / f).parent.mkdir(parents=True, exist_ok=True)
        (src / f).write_text(f)
    return src


def test_installed_the_console_lives_in_the_state_and_the_gateway_in_the_instance(tmp_path):
    s = replace(installed(tmp_path), instance=tmp_path / "acme")
    assert s.console_dir == tmp_path / "state" / "console"
    gw = stack.commands(s)[0]
    assert gw.cwd == tmp_path / "acme" and "DEBUSSY_HOME" not in gw.env and gw.env["DEBUSSY_INSTANCE"] == str(tmp_path / "acme")
    assert stack.commands(installed(tmp_path))[0].cwd == tmp_path / "state"


def test_stage_lays_the_sources_out_once_per_version_and_keeps_the_dependencies(tmp_path):
    s, src = installed(tmp_path), shipped(tmp_path)
    assert stack.stage_console(s, src, "0.1.0")
    c = s.console_dir
    assert (c / "app" / "app.vue").read_text() == "app/app.vue" and (c / stack.STAGED).read_text() == "0.1.0"
    assert not stack.stage_console(s, src, "0.1.0")
    (c / "node_modules").mkdir()
    (c / "node_modules" / stack.LOCKED).write_text(stack.lock_key(c))
    (c / ".output").mkdir()
    (c / "app" / "gone.vue").write_text("a page the next version dropped")
    (src / "app" / "app.vue").write_text("v2")
    assert stack.stage_console(s, src, "0.2.0")
    assert (c / "app" / "app.vue").read_text() == "v2" and (c / "node_modules").is_dir()
    assert not (c / "app" / "gone.vue").exists() and not (c / ".output").exists()
    assert [x.name for x in stack.prepare_steps(s)] == ["build"]


def test_stage_does_nothing_in_a_checkout_and_says_when_the_wheel_has_no_console(tmp_path):
    assert not stack.stage_console(settings(tmp_path), tmp_path / "none", "0.1.0")
    with pytest.raises(StartError, match="not in this installation"):
        stack.stage_console(installed(tmp_path), tmp_path / "none", "0.1.0")


def test_wait_stops_for_a_restart_asked(tmp_path):
    f = Fakes(tmp_path)
    f.stack.up([svc("gateway", "http://g/")])
    asked = iter([False, False, True])
    assert f.stack.wait(until=lambda: next(asked)) == stack.RESTART


def test_the_next_console_is_built_aside_only_when_its_sources_changed(tmp_path):
    c = console(tmp_path, built=True)
    s = settings(tmp_path)
    assert stack.next_console_steps(s) == []
    (c / "app" / "app.vue").write_text("<template>v2</template>")
    [build] = stack.next_console_steps(s)
    assert build.env["CONSOLE_OUTPUT_DIR"] == str(c / stack.NEXT) and build.marker == (c / stack.NEXT / stack.MARKER, stack.built_for(s))
    (c / "pnpm-lock.yaml").write_text("lock v2")
    assert [x.name for x in stack.next_console_steps(s)] == ["install", "build"]


def test_switching_puts_the_console_built_aside_in_place_of_the_one_that_served(tmp_path):
    c = console(tmp_path, built=True)
    s = settings(tmp_path)
    stack.switch_console(s)
    assert (c / ".output" / "server" / "index.mjs").is_file()
    (c / stack.NEXT / "server").mkdir(parents=True)
    (c / stack.NEXT / "server" / "index.mjs").write_text("next")
    (c / stack.NEXT / stack.MARKER).write_text(stack.built_for(s))
    stack.switch_console(s)
    assert (c / ".output" / "server" / "index.mjs").read_text() == "next" and not (c / stack.NEXT).exists()


def test_a_next_build_left_by_an_interrupted_update_is_not_switched_in(tmp_path):
    c = console(tmp_path, built=True)
    s = settings(tmp_path)
    (c / stack.NEXT / "server").mkdir(parents=True)
    (c / stack.NEXT / "server" / "index.mjs").write_text("stale")
    (c / stack.NEXT / stack.MARKER).write_text("0000000000000000")
    stack.switch_console(s)
    assert (c / ".output" / "server" / "index.mjs").read_text() == "" and not (c / stack.NEXT).exists()


def test_an_update_starts_without_the_next_build_an_interrupted_one_left(tmp_path):
    c = console(tmp_path, built=True)
    s = settings(tmp_path)
    (c / stack.NEXT).mkdir()
    (c / stack.NEXT / "leftover").write_text("x")
    assert stack.next_console_steps(s) == [] and not (c / stack.NEXT).exists()


def test_nuxt_builds_where_it_is_told():
    assert "process.env.CONSOLE_OUTPUT_DIR" in (Path(stack.__file__).resolve().parents[2] / "console" / "nuxt.config.ts").read_text()


def test_nuxt_never_asks_for_its_telemetry_consent():
    """A build has no terminal: Nuxt's consent prompt would crash it (`uv_tty_init returned EINVAL`)."""
    assert "telemetry: false" in (Path(stack.__file__).resolve().parents[2] / "console" / "nuxt.config.ts").read_text()


@pytest.mark.skipif(sys.platform != "linux", reason="stack.listeners reads /proc, which only Linux has")
def test_listeners_finds_the_process_that_listens_on_a_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        assert os.getpid() in stack.listeners(sock.getsockname()[1])


def test_a_descriptor_that_closes_during_the_scan_does_not_hide_the_others_of_its_process(tmp_path):
    proc = tmp_path / "proc"
    (proc / "net").mkdir(parents=True)
    header = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
    (proc / "net" / "tcp").write_text(
        header + "   0: 0100007F:0BB8 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000        0 123\n"
    )
    fds = proc / "30" / "fd"
    fds.mkdir(parents=True)
    (fds / "0").write_text("")  # no link any more: what a descriptor closed between the listing and its reading looks like
    (fds / "1").symlink_to("socket:[123]")
    (proc / "31").mkdir()
    assert stack.listeners(3000, proc) == [30]


def test_nobody_is_found_on_a_port_nothing_listens_on():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    assert stack.listeners(port) == []


def fake_proc(tmp_path, s, *, runtime=None, cwd=None):
    """/proc as `orphans` reads it: pid 10 listens on the gateway port with `runtime` in its environment, pid 20 on the console's, in `cwd`."""
    proc = tmp_path / "proc"
    (proc / "10").mkdir(parents=True)
    (proc / "10" / "environ").write_text(f"A=1\0DEBUSSY_RUNTIME={runtime or s.runtime}\0")
    (proc / "20").mkdir()
    (proc / "20" / "cwd").symlink_to(cwd or s.console_dir)
    return proc


def owners_of(s):
    return lambda port: {s.gateway_port: [10], s.console_port: [20]}.get(port, [])


def test_the_orphans_are_the_gateway_of_this_runtime_and_the_console_of_this_site(tmp_path):
    s = settings(tmp_path)
    assert stack.orphans(s, owners=owners_of(s), proc=fake_proc(tmp_path, s)) == [10, 20]


def test_what_else_listens_on_those_ports_is_left_alone(tmp_path):
    s = settings(tmp_path)
    proc = fake_proc(tmp_path, s, runtime="/elsewhere", cwd=tmp_path)
    assert stack.orphans(s, owners=owners_of(s), proc=proc) == []


@pytest.mark.proves("445:C4")
def test_without_proc_the_orphans_are_found_by_lsof_and_ps(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)
    s = replace(settings(tmp_path / "link"), runtime=tmp_path / "run time")
    cwd_real = Path(os.path.realpath(s.console_dir))
    mine = f"DEBUSSY_RUNTIME={s.runtime}"
    listening = lambda port: ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"]  # noqa: E731
    env = lambda pid: ["ps", "eww", "-o", "command=", "-p", str(pid)]  # noqa: E731
    cwd = lambda pid: ["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"]  # noqa: E731
    answers = {
        tuple(listening(s.gateway_port)): "10\n11\n12\n13\n",
        tuple(env(10)): f"python3 -m x A=1 {mine}\n",
        tuple(env(11)): "python3 -m x DEBUSSY_RUNTIME=/elsewhere\n",
        tuple(env(12)): f"python3 -m x {mine}-old A=1\n",
        tuple(env(13)): "",
        tuple(listening(s.console_port)): "20\n21\n22\n",
        tuple(cwd(20)): f"p20\nfcwd\nn{cwd_real}\n",
        tuple(cwd(21)): f"p21\nfcwd\nn{tmp_path}\n",
        tuple(cwd(22)): "",
    }
    asked = lambda argv: answers.get(tuple(argv), "")  # noqa: E731
    assert stack.orphans(s, proc=tmp_path / "no-proc", ask=asked) == [10, 20]


needs_lsof = pytest.mark.skipif(shutil.which("lsof") is None, reason="lsof is not installed")


@needs_lsof
@pytest.mark.proves("445:C5")
def test_without_proc_lsof_finds_the_process_that_listens_on_a_port(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        assert os.getpid() in stack.listeners(sock.getsockname()[1], tmp_path / "no-proc")


@needs_lsof
@pytest.mark.proves("445:C5")
def test_without_proc_the_console_is_found_by_its_real_working_directory(tmp_path, monkeypatch):
    s = settings(tmp_path)
    s.console_dir.mkdir(parents=True)
    monkeypatch.chdir(s.console_dir)
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        free = closed.getsockname()[1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        s = replace(s, console_port=sock.getsockname()[1], gateway_port=free)
        assert stack.orphans(s, proc=tmp_path / "no-proc") == [os.getpid()]


def test_without_proc_or_lsof_nobody_is_found(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    assert stack.listeners(3000, tmp_path / "no-proc") == []


def test_reap_without_orphans_looks_once(tmp_path):
    s, h, looked = settings(tmp_path), Host(), []

    def find(_):
        looked.append(1)
        return []

    assert stack.reap(s, find=find, kill=h.kill, sleep=h.sleep) == []
    assert looked == [1] and h.signals == []


def test_reap_stops_the_orphans_by_their_process_group(tmp_path):
    s, h, gone = settings(tmp_path), Host(alive={10, 20}), [10, 20]

    def kill(pid, sig):
        h.kill(pid, sig)

    assert stack.reap(s, find=lambda _: [p for p in gone if p in h.alive], kill=kill, sleep=h.sleep) == [10, 20]
    assert h.signals == [(10, signal.SIGTERM), (20, signal.SIGTERM)]


def test_reap_kills_what_resists_and_does_nothing_without_orphans(tmp_path):
    s, h = settings(tmp_path), Host(alive={10}, obeys=False)
    clock = lambda: h.t  # noqa: E731
    stack.reap(s, find=lambda _: [10], kill=h.kill, clock=clock, sleep=h.sleep, timeout=1)
    assert h.signals == [(10, signal.SIGTERM), (10, signal.SIGKILL)]
    h.signals.clear()
    assert stack.reap(s, find=lambda _: [], kill=h.kill, sleep=h.sleep) == [] and h.signals == []


def test_the_console_sources_are_the_wheels_force_include_and_exist_in_the_checkout():
    """What `debussy start` stages is what the wheel ships (plus the lint tools an extension's repository reuses, which the build does not
    read, so out of `SOURCES`: a change to them must not rebuild the console), and all are in the checkout: a source missing from either
    breaks the build of an installed Debussy (the i18n folder's catalogues once were)."""
    import re
    import tomllib

    cli = Path(stack.__file__).parents[1]
    forced = tomllib.loads((cli / "pyproject.toml").read_text())["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    shipped = {dest.removeprefix("debussy_cli/console/") for dest in forced.values() if dest.startswith("debussy_cli/console/")}
    assert shipped == set(stack.SOURCES) | set(stack.LINT_TOOLS)
    assert all((cli.parent / "console" / name).exists() for name in shipped)
    for tool in stack.LINT_TOOLS:  # they stand alone: node's own modules, the Vue compiler, and each other
        imports = re.findall(r'from "([^"]+)"', (cli.parent / "console" / tool).read_text())
        assert all(i.startswith(("node:", "./")) or i == "vue/compiler-sfc" for i in imports), (tool, imports)


def test_a_module_that_writes_what_the_console_s_sources_import_is_shipped_with_what_it_imports():
    """A source that imports `#build/x.mjs` reads what a module of the console writes at the build: not in the wheel, an installed Debussy
    builds no console (its icons), and the checkout says nothing. What a package writes comes with it: Nuxt's config, Nuxt UI's themes."""
    import re

    console = Path(stack.__file__).parents[2] / "console"
    shipped = [
        f for name in stack.SOURCES for f in ((console / name).rglob("*") if (console / name).is_dir() else [console / name]) if f.is_file()
    ]
    code = {f: f.read_text() for f in shipped if f.suffix in (".ts", ".vue") and ".test." not in f.name}
    for made in {name for text in code.values() for name in re.findall(r'from "#build/(?!app\.config"|ui/)([\w./-]+)"', text)}:
        makers = [f for f, text in code.items() if f'filename: "{made}"' in text]
        assert makers, made
        assert all((f.parent / i).resolve() in shipped for f in makers for i in re.findall(r'from "(\.[^"]+)"', code[f])), makers


def test_the_certificate_is_made_once_and_its_fingerprint_survives_a_restart(tmp_path):
    import hashlib
    import ssl
    import stat

    first = stack.certificate(tmp_path)
    tls = tmp_path / "runners" / "tls"
    cert, key = tls / "cert.pem", tls / "key.pem"
    assert first == hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    assert stat.S_IMODE(key.stat().st_mode) == 0o600
    made = (cert.read_bytes(), key.read_bytes())
    assert stack.certificate(tmp_path) == first
    assert (cert.read_bytes(), key.read_bytes()) == made


def test_without_runners_listen_no_door_is_started(tmp_path):
    s = settings(tmp_path)
    assert (s.runners_listen, s.runners_port) == ("", 3152) and [c.name for c in stack.commands(s)] == ["gateway", "console"]
    asked = settings(tmp_path, **an_instance(tmp_path, '[runners]\nlisten = "127.0.0.1"\nport = 4152\n'))
    assert (asked.runners_listen, asked.runners_port, asked.runners_from) == ("127.0.0.1", 4152, "debussy.toml")
    gw, door, co = stack.commands(asked)
    assert [c.name for c in (gw, door, co)] == ["gateway", "runners", "console"]
    assert door.url == "https://127.0.0.1:4152/health"
    assert door.env["DEBUSSY_RUNNERS_ADDRESS"] == "127.0.0.1" and door.env["DEBUSSY_RUNNERS_PORT"] == "4152"
    assert door.env["DEBUSSY_RUNTIME"] == str(asked.runtime) and door.argv[-1] == "debussy_gateway.door"
    assert door.cwd == gw.cwd and door.origin == "debussy.toml"
    assert (
        door.env["DEBUSSY_GATEWAY_PORT"] == "3151"
    )  # what a command run at the door's `/cli` hands on, so its runs reach the gateway again
    assert not any("DEBUSSY_RUNNERS" in k for k in gw.env)  # the gateway on loopback does not hold the door


def runners_refused(tmp_path, listen, *, logins=None):
    return stack.runners_refusal(replace(settings(tmp_path), runners_listen=listen, runners_from="debussy.toml"), logins=logins)


def test_runners_listen_takes_the_refusals_of_listen(tmp_path):
    assert runners_refused(tmp_path, "", logins=0) is None
    for ok in ("127.0.0.1", "::1", PRIVATE, "fd00::5"):
        assert runners_refused(tmp_path, ok, logins=1) is None
    for bad, said in (
        ("door.example", "not an IP"),
        ("0.0.0.0", "every interface"),
        ("::", "every interface"),
        ("8.8.8.8", "not a private"),
    ):
        why = runners_refused(tmp_path, bad, logins=1)
        assert why and bad in why and said in why and "[runners] listen" in why and "from debussy.toml" in why
    why = runners_refused(tmp_path, PRIVATE, logins=0)
    assert why and "no Director has an active login" in why
    assert runners_refused(tmp_path, "127.0.0.1", logins=0) is None


def test_start_refuses_without_openssl_and_says_why(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(StartError) as e:
        stack.certificate(tmp_path)
    assert "openssl" in str(e.value) and "not installed" in str(e.value) and not (tmp_path / "runners" / "tls").exists()

    def broken(argv, **kw):
        return subprocess.CompletedProcess(argv, 1, "", "unknown option")

    monkeypatch.undo()
    with pytest.raises(StartError) as e:
        stack.certificate(tmp_path, run=broken)
    assert "exit 1" in str(e.value) and "unknown option" in str(e.value) and not (tmp_path / "runners" / "tls" / "key.pem").exists()


@pytest.mark.parametrize(
    ("listen", "runners", "local"),
    [("127.0.0.1", "", True), ("127.0.0.1", "127.0.0.1", True), ("192.168.1.20", "", False), ("127.0.0.1", "192.168.1.20", False)],
    ids=["nothing else", "runners on loopback", "console private", "runners private"],
)
def test_a_site_is_local_when_nothing_listens_off_loopback(tmp_path, listen, runners, local):
    assert stack.Site(None, tmp_path, listen=listen, runners_listen=runners).local is local


def door_site(tmp_path):
    return replace(settings(tmp_path), runners_listen="127.0.0.1", runners_port=4152)


@pytest.mark.proves("445:C4")
def test_the_door_of_the_runners_of_this_runtime_is_an_orphan_too(tmp_path):
    s = door_site(tmp_path)
    proc = fake_proc(tmp_path, s)
    (proc / "30").mkdir()
    (proc / "30" / "environ").write_text(f"DEBUSSY_RUNTIME={s.runtime}\0")
    (proc / "31").mkdir()
    (proc / "31" / "environ").write_text("DEBUSSY_RUNTIME=/elsewhere\0")
    owners = lambda port: {s.gateway_port: [10], 4152: [30, 31], s.console_port: [20]}.get(port, [])  # noqa: E731
    assert stack.orphans(s, owners=owners, proc=proc) == [10, 30, 20]


@pytest.mark.proves("445:C4")
def test_without_proc_the_door_of_the_runners_is_found_too(tmp_path):
    s = door_site(tmp_path)
    env = lambda pid: ("ps", "eww", "-o", "command=", "-p", str(pid))  # noqa: E731
    answers = {
        ("lsof", "-nP", "-iTCP:4152", "-sTCP:LISTEN", "-t"): "30\n31\n",
        env(30): f"python3 -m x DEBUSSY_RUNTIME={s.runtime}\n",
        env(31): "python3 -m x DEBUSSY_RUNTIME=/elsewhere\n",
    }
    asked = lambda argv: answers.get(tuple(argv), "")  # noqa: E731
    assert stack.orphans(s, proc=tmp_path / "no-proc", ask=asked) == [30]


def test_without_runners_listen_the_door_s_port_is_not_searched(tmp_path):
    s = settings(tmp_path)
    seen = []

    def owners(port):
        seen.append(port)
        return []

    assert stack.orphans(s, owners=owners, proc=tmp_path / "no-proc") == []
    assert set(seen) == {s.gateway_port, s.console_port}


@pytest.mark.proves("445:C3")
def test_the_occupant_of_a_port_is_this_process_with_or_without_proc(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        port = sock.getsockname()[1]
        if sys.platform == "linux":
            held = stack.occupant(port)
            assert held and held[0] == os.getpid() and held[1]
        if shutil.which("lsof"):
            held = stack.occupant(port, tmp_path / "no-proc")
            assert held and held[0] == os.getpid() and held[1]


def test_without_proc_the_occupant_is_named_by_ps(tmp_path):
    out: dict[tuple[str, ...], str] = {
        ("lsof", "-nP", "-iTCP:80", "-sTCP:LISTEN", "-t"): "4242\n",
        ("ps", "-o", "comm=", "-p", "4242"): "/opt/homebrew/bin/python3\n",
    }
    no = tmp_path / "no-proc"
    assert stack.occupant(80, no, ask=lambda a: out.get(tuple(a), "")) == (4242, "python3")
    assert stack.occupant(80, no, ask=lambda a: "") is None
    assert stack.occupant(80, no, ask=lambda a: out.get(tuple(a), "") if a[0] == "lsof" else "") is None


def breaking_stack(tmp_path, log_text, ran):
    """A `Stack` whose build fails whenever the extensions' layers are given, and writes `log_text` to its log."""

    def run(argv, *, cwd, env, stdout, **_):
        ran.append(dict(env))
        broken = stack.LAYERS in env
        if broken and stdout:
            stdout.write(log_text.encode())
        return subprocess.CompletedProcess(argv, 1 if broken else 0)

    return Stack(tmp_path / "logs", run=run, which=lambda e: "/bin/" + e)


@pytest.mark.proves("446:C3")
def test_a_build_a_layer_breaks_is_made_again_without_layers_and_the_layer_is_recorded_failed(tmp_path):
    c = console(tmp_path, built=True)
    s, layer = with_layer(tmp_path)
    s = replace(s, layer_names=("probe",))
    ran: list[dict[str, str]] = []
    breaking_stack(tmp_path, f"x\nERROR  {layer}/pages/a.vue: Unexpected token\n", ran).run(stack.prepare_steps(s))
    assert [stack.LAYERS in e for e in ran] == [True, False]
    assert (c / ".output" / stack.MARKER).read_text() == stack.sources_key(c)
    [(name, why)] = extension.condemned(s.runtime)["failed"].items()
    assert name == "probe" and "Unexpected token" in why and "sans aucune couche" in why and "logs/build.log" in why


@pytest.mark.proves("446:C3")
def test_a_log_that_names_no_layer_makes_every_layer_failed_as_not_attributed(tmp_path):
    console(tmp_path, built=True)
    s, _ = with_layer(tmp_path)
    s = replace(s, layer_names=("probe",))
    breaking_stack(tmp_path, "something odd\n", []).run(stack.prepare_steps(s))
    assert "non attribuée" in extension.condemned(s.runtime)["failed"]["probe"]


@pytest.mark.proves("446:C3")
def test_the_next_start_on_the_same_sources_does_not_try_the_layers_again(tmp_path):
    c = console(tmp_path, built=True)
    s, layer = with_layer(tmp_path)
    s = replace(s, layer_names=("probe",))
    breaking_stack(tmp_path, f"{layer} broke", []).run(stack.prepare_steps(s))
    assert stack.prepare_steps(s) == []
    assert stack.LAYERS not in next(x for x in stack.commands(s) if x.name == "console").env
    (layer / "nuxt.config.ts").write_text("export default { fixed: 1 }")
    [build] = stack.prepare_steps(s)
    assert build.marker and stack.LAYERS in build.env and build.marker[1] == stack.sources_key(c, s.layers)


@pytest.mark.proves("446:C3")
def test_a_build_with_layers_that_succeeds_clears_the_record(tmp_path):
    console(tmp_path, built=True)
    s, layer = with_layer(tmp_path)
    s = replace(s, layer_names=("probe",))
    breaking_stack(tmp_path, f"{layer} broke", []).run(stack.prepare_steps(s))
    (layer / "nuxt.config.ts").write_text("export default { fixed: 1 }")
    Fakes(tmp_path).stack.run(stack.prepare_steps(s))
    assert extension.condemned(s.runtime) == {}


@pytest.mark.proves("446:C3")
def test_the_next_console_of_an_update_falls_back_the_same_way(tmp_path):
    c = console(tmp_path, built=True)
    s, layer = with_layer(tmp_path)
    s = replace(s, layer_names=("probe",))
    ran: list[dict[str, str]] = []
    breaking_stack(tmp_path, f"{layer} broke", ran).run(stack.next_console_steps(s))
    assert [stack.LAYERS in e for e in ran] == [True, False] and all(e["CONSOLE_OUTPUT_DIR"] for e in ran)
    assert (c / stack.NEXT / stack.MARKER).read_text() == stack.sources_key(c)
    stack.switch_console(s)
    assert (c / ".output" / stack.MARKER).read_text() == stack.sources_key(c)


@pytest.mark.proves("446:C3")
def test_a_return_to_sources_already_built_with_their_layers_drops_the_record_of_the_broken_ones(tmp_path):
    c = console(tmp_path, built=True)
    s, layer = with_layer(tmp_path)
    s = replace(s, layer_names=("probe",))
    good = stack.sources_key(c, s.layers)
    built_with(s, "L1")
    (layer / "nuxt.config.ts").write_text("export default { broken: 1 }")
    stack.reuse_console(s)
    (s.console_dir / ".output" / "server").mkdir(parents=True, exist_ok=True)
    (s.console_dir / ".output" / "server" / "index.mjs").write_text("bare")
    breaking_stack(tmp_path, f"{layer} broke", []).run(stack.prepare_steps(s))
    assert extension.condemned(s.runtime)
    (layer / "nuxt.config.ts").write_text("export default {}")
    assert stack.sources_key(c, s.layers) == good
    assert stack.reuse_console(s) and stack.prepare_steps(s) == []
    assert extension.condemned(s.runtime)
    stack.settle(s)
    assert extension.condemned(s.runtime) == {}
    stack.settle(s)
