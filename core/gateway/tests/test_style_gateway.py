"""The kind `style` of the library over HTTP: each route calls the instance's `Keeper` as the Director; refusals become 404, 422, 409."""

import dataclasses
import subprocess

from debussy import git
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy.library import Upstream, parse_source

STYLE = 'name = "Atelier"\nbase = "partition"\nradius = 4\nelevation = "flat"\n'


def test_the_library_serves_the_styles_a_source_offers_their_screen_and_the_pull_over_http(gateway, world, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "styles").mkdir(parents=True)
    (root / "styles" / "atelier.toml").write_text(STYLE)
    (root / "styles" / "hostile.toml").write_text('base = "orbite"\nfont-ui = "Comic; }"\n')
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "styles"], check=True)
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')
    up = Upstream(folder / "library.toml", tmp_path / "rt", fetch=lambda url, here: git.clone(f"file://{root}", here))
    keeper = world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)), upstream=up)
    up.declare("style", check=lambda name: name, only="Director").plug(parse_source("acme/looks"), DIRECTOR)
    client = gateway(dataclasses.replace(world.debussy, instance=keeper))
    params = {"source": "acme/looks"}

    listed = client.get("/styles")
    assert listed.status_code == 200
    assert [(s["word"], s["state"], s["base"]) for s in listed.json()] == [
        ("atelier", "to_pull", "partition")
    ]  # the hostile one is not offered
    shown = client.get("/styles/atelier/preview", params=params)
    assert shown.status_code == 200 and shown.json()["values"] == {"radius": 4, "elevation": "flat"}
    bad = client.get("/styles/hostile/preview", params=params)
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_STYLE" and "font-ui" in bad.text
    assert client.get("/styles/nope/preview", params=params).status_code == 404
    moved = client.post("/styles/atelier/pull", json={**params, "version": "0000000"})
    assert moved.status_code == 409 and moved.json()["code"] == "MOVED"
    done = client.post("/styles/atelier/pull", json={**params, "version": shown.json()["version"]})
    assert done.status_code == 200 and done.json()["state"] == "pulled"
    assert (folder / "styles" / "atelier.toml").read_text() == STYLE
    assert client.post("/styles/hostile/pull", json=params).status_code == 422
    assert client.post("/styles/atelier/pull", json=params).status_code == 409  # EXISTS
