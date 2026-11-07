"""Les noms que bin/lib/console2-shots.mjs écrit (sa sortie --dry-run --json, sans serveur ni navigateur) sont ceux que l'onglet Écrans lit :
`detail.visual_of` les range en une paire avant/après par écran et par appareil (bureau sans suffixe, mobile -mobile), et `--bare` plus le
préfixe que pose `bin/guildery card <id> proof` donne les mêmes noms."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from guildery_gateway import detail

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])
SCRIPT = ROOT / "bin/lib/console2-shots.mjs"
ID = "2026-11-06-d1"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node absent : console2-shots.mjs ne tourne pas")


def dry(*args):
    r = subprocess.run(["node", str(SCRIPT), "--dry-run", "--json", *args], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def names(side, *extra, screens="accueil,board-self,carte"):
    return [s["name"] for s in dry("--screens", screens, "--side", side, *extra)["shots"]]


def raw(files):
    return {"id": ID, "expected_effect": "un geste", "proof_files": [
        {"path": f"bridge/review/{n}", "name": n, "kind": "image", "mtime": "2026-11-06T12:00:00Z"} for n in files]}


def test_the_tool_names_make_a_pair_per_screen_and_device():
    files = names("avant", "--card", ID) + names("apres", "--card", ID)
    v = detail.visual_of(raw(files))
    assert v is not None
    assert [k.id for k in v.keys] == ["accueil", "board-self", "carte"]
    for k in v.keys:
        assert k.devices == ["mobile", "desktop"]
        by = {x.device: x for x in k.variants}
        assert by["desktop"].beforeUrl == f"/api/card/{ID}/artifact/improve-{ID}-{k.id}-avant.png"
        assert by["desktop"].afterUrl == f"/api/card/{ID}/artifact/improve-{ID}-{k.id}-apres.png"
        assert by["mobile"].beforeUrl == f"/api/card/{ID}/artifact/improve-{ID}-{k.id}-mobile-avant.png"
        assert by["mobile"].afterUrl == f"/api/card/{ID}/artifact/improve-{ID}-{k.id}-mobile-apres.png"


def test_every_screen_of_the_table_reads_back():
    every = ",".join(json.loads(subprocess.run(["node", "--input-type=module", "-e",
                                               f"import {{ SCREENS }} from {json.dumps(str(SCRIPT))}; console.log(JSON.stringify(Object.keys(SCREENS)))"],
                                              capture_output=True, text=True, timeout=60, check=True).stdout))
    files = names("avant", "--card", ID, screens=every) + names("apres", "--card", ID, screens=every)
    v = detail.visual_of(raw(files))
    assert sorted(k.id for k in v.keys) == sorted(every.split(","))
    assert all(len(k.variants) == 2 for k in v.keys)


def test_an_avant_alone_is_no_pair():
    assert detail.visual_of(raw(names("avant", "--card", ID))) is None


def test_bare_names_with_the_deposit_prefix_are_the_same():
    bare = names("apres", "--bare")
    assert bare[0] == "accueil-mobile-apres.png"
    assert [f"improve-{ID}-{n}" for n in bare] == names("apres", "--card", ID)
