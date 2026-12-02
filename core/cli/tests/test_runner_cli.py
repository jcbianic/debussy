"""The runner's commands (ADR 0106, card 300): `debussy runner join|serve|list`, and `session tell --runner`."""

import json
import stat
import tomllib


def test_join_without_a_fingerprint_outside_a_terminal_is_refused(bare, tmp_path):
    r = bare("runner", "join", "https://127.0.0.1:9", "--folder", str(tmp_path / "atelier"))
    assert r.exit_code == 2, r.output
    assert "--fingerprint" in r.output
    assert not (tmp_path / "atelier" / "runner.toml").exists()


def fake_join(monkeypatch, said):
    """The door's answer to a join, and what the machine said to it."""
    from debussy.runners import HubHttp, Joined

    def join(url, fingerprint, **kw):
        said.append({"url": url, "fingerprint": fingerprint, **kw})
        return Joined(id=kw["id"] or "r-new", token=f"jeton-{len(said)}")

    monkeypatch.setattr(HubHttp, "join", staticmethod(join))


def test_a_second_join_from_the_same_folder_keeps_its_id(bare, tmp_path, monkeypatch):
    said: list[dict[str, str]] = []
    fake_join(monkeypatch, said)
    folder = str(tmp_path / "atelier")
    args = ("runner", "join", "https://hub:3160", "--folder", folder, "--fingerprint", "AB" * 32, "--login", "jc")
    first = bare(*args, input="mot-de-passe\n")
    assert first.exit_code == 0, first.output
    second = bare(*args, input="mot-de-passe\n")
    assert second.exit_code == 0, second.output
    assert said[0]["id"] == "" and said[1]["id"] == "r-new" and said[1]["token"] == "jeton-1"  # the second renews the first
    kept = tomllib.loads((tmp_path / "atelier" / "runner.toml").read_text())
    assert kept == {"url": "https://hub:3160", "id": "r-new", "token": "jeton-2", "fingerprint": "ab" * 32}
    assert stat.S_IMODE((tmp_path / "atelier" / "runner.toml").stat().st_mode) == 0o600
    assert "mot-de-passe" not in first.output + second.output


def test_serve_takes_an_order_of_the_hub_to_its_end(bare, world, tmp_path, monkeypatch):
    from debussy.runners import HubInMemory

    runners = world.debussy.runners
    runner = runners.join("jc", "laptop").id
    folder = tmp_path / "atelier"
    folder.mkdir()
    (folder / "runner.toml").write_text(f'url = "https://hub:3160"\nid = "{runner}"\ntoken = "x"\nfingerprint = "{"0" * 64}"\n')
    monkeypatch.setattr("debussy_cli.runner.HubHttp", lambda url, fp, id, token: HubInMemory(runners, id, {}))
    order = runners.order(runner, "probe.ping", "corps", "ref-1")  # a family this runner has no performer for: it says so and ends it
    r = bare("runner", "serve", "--folder", str(folder), "--once")
    assert r.exit_code == 0, r.output
    ended = runners.orders_of("ref-1")[0]
    assert ended.id == order.id and ended.taken_at and ended.report.code == 1 and "pas de cette sorte" in ended.report.why


def test_serve_goes_on_after_a_turn_that_fails(bare, tmp_path, monkeypatch):
    from debussy.kernel.errors import refused

    calls = []

    class Failing:
        def pending(self, after, wait):
            calls.append(after)
            raise refused("DOWN", "la porte ne répond pas")

    folder = tmp_path / "atelier"
    folder.mkdir()
    (folder / "runner.toml").write_text(f'url = "https://hub:3160"\nid = "r"\ntoken = "x"\nfingerprint = "{"0" * 64}"\n')
    monkeypatch.setattr("debussy_cli.runner.HubHttp", lambda url, fp, id, token: Failing())

    def sleep(seconds):
        if len(calls) >= 2:
            raise KeyboardInterrupt

    monkeypatch.setattr("debussy_cli.runner.time.sleep", sleep)
    r = bare("runner", "serve", "--folder", str(folder))
    assert r.exit_code == 0 and len(calls) == 2 and "la porte ne répond pas" in r.output and "stopped" in r.output


def test_serve_without_a_join_says_where_to_join(bare, tmp_path):
    r = bare("runner", "serve", "--folder", str(tmp_path / "rien"))
    assert r.exit_code == 1 and "runner join" in r.output


def test_tell_runner_names_a_runner_by_its_name(cli, world):
    runner = world.debussy.runners.join("jc", "laptop")
    r = cli("session", "tell", "--name", "w", "--runner", "laptop", "go")
    assert r.exit_code == 0, r.output
    assert world.debussy.sessions.get("w").session.runner == runner.id
    nobody = cli("session", "tell", "--name", "x", "--runner", "inconnu", "go")
    assert nobody.exit_code == 1 and "inconnu" in nobody.output


def test_list_says_each_runner_with_its_director_and_state(cli, world):
    world.debussy.runners.join("jc", "laptop")
    r = cli("runner", "list")
    assert r.exit_code == 0, r.output
    assert "laptop" in r.output and "jc" in r.output and "protocol 1" in r.output
    assert [x["name"] for x in json.loads(cli("runner", "list", "--json").output)] == ["", "laptop"]
