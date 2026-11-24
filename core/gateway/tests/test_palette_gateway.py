"""The kind `palette` of the library over HTTP: each route calls the instance's `Keeper` as the Director; refusals become 404, 422, 409."""

import dataclasses
import subprocess

from debussy import git
from debussy.instance import palette
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy.library import Upstream, parse_source


def palette_text(**change):
    light = dict.fromkeys(palette.TOKENS, "#336699") | {k.replace("_", "-"): v for k, v in change.items()}
    rows = lambda mode: "".join(f'{k} = "{v}"\n' for k, v in mode.items())  # noqa: E731
    return f'name = "Aurore"\n[light]\n{rows(light)}[dark]\n{rows(dict.fromkeys(palette.TOKENS, "#112233"))}'


def test_the_library_serves_the_palettes_a_source_offers_their_screen_and_the_pull_over_http(gateway, world, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "palettes").mkdir(parents=True)
    (root / "palettes" / "aurore.toml").write_text(palette_text())
    (root / "palettes" / "aurore.css").write_text("html { color: red }")
    (root / "palettes" / "url.toml").write_text(palette_text(ink="url(x.png)"))
    (root / "palettes" / "glass.toml").write_text(palette_text(docked="rgb(1 2 3 / .5)"))
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "palettes"], check=True)
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')
    up = Upstream(folder / "library.toml", tmp_path / "rt", fetch=lambda url, here: git.clone(f"file://{root}", here))
    keeper = world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)), upstream=up)
    up.declare("palette", check=lambda name: name, only="Director").plug(parse_source("acme/looks"), DIRECTOR)
    client = gateway(dataclasses.replace(world.debussy, instance=keeper))
    params = {"source": "acme/looks"}

    (offer,) = client.get("/palettes").json()[:1]
    assert offer["word"] == "aurore" and offer["state"] == "to_pull" and set(offer["light"]) == set(palette.TOKENS)
    assert [p["word"] for p in client.get("/palettes").json()] == ["aurore"]  # the invalid ones are not offered, the .css never
    shown = client.get("/palettes/aurore/preview", params=params)
    assert shown.status_code == 200 and shown.json()["dark"]["ink"] == "#112233"
    bad = client.get("/palettes/url/preview", params=params)
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_PALETTE" and "ink (light)" in bad.text
    assert client.get("/palettes/glass/preview", params=params).status_code == 422  # a translucent docked
    assert client.get("/palettes/aurore.css/preview", params=params).status_code == 404
    assert client.post("/palettes/aurore/pull", json={**params, "version": "0000000"}).status_code == 409  # MOVED
    done = client.post("/palettes/aurore/pull", json={**params, "version": shown.json()["version"]})
    assert done.status_code == 200 and done.json()["state"] == "pulled"
    assert (folder / "palettes" / "aurore.toml").read_text() == palette_text()
    assert [(p["word"], p["state"], p["update"]) for p in client.get("/palettes").json()] == [("aurore", "pulled", "")]
    assert client.post("/palettes/aurore/pull", json=params).status_code == 409  # EXISTS
