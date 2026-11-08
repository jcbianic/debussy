"""Les écrans d'une carte (card-visual) : les paires bridge/review/improve-<id>-<écran>[-mobile]-avant|apres.<ext> deviennent `visual`
(une clé par écran, une variante par appareil), servies par GET /api/card/<tâche>/artifact/<fichier> sous la seule tâche de la carte.
Le prototype (card-proto) : les images improve-<id>-proto-<écran>.<ext> deviennent `proto` (un écran chacune, sa légende le .txt du même nom),
jamais une paire d'Écrans ni une ligne de preuve du journal."""
from conftest import HOME

from guildery_gateway import detail

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
ID = "2026-11-02-d1"


def f(name, kind="image", mtime="2026-11-03T13:00:00Z"):
    return {"path": f"bridge/review/{name}", "name": name, "kind": kind, "mtime": mtime}


def raw(*names, **kw):
    return {"id": ID, "expected_effect": "un geste", "proof_files": [f(n) for n in names], **kw}


def test_a_pair_per_screen_and_device():
    v = detail.visual_of(raw(f"improve-{ID}-header-avant.png", f"improve-{ID}-header-apres.png",
                             f"improve-{ID}-header-mobile-avant.png", f"improve-{ID}-header-mobile-apres.png"))
    assert [k.id for k in v.keys] == ["header"]
    k = v.keys[0]
    assert k.name == "Header" and k.devices == ["mobile", "desktop"] and k.expected == "un geste"
    by = {x.device: x for x in k.variants}
    assert by["desktop"].beforeUrl == f"/api/card/{ID}/artifact/improve-{ID}-header-avant.png"
    assert by["mobile"].afterUrl == f"/api/card/{ID}/artifact/improve-{ID}-header-mobile-apres.png"


def test_no_pair_no_visual():
    assert detail.visual_of(raw()) is None
    assert detail.visual_of(raw(f"improve-{ID}-header-avant.png")) is None   # un « avant » seul ne passe pas pour un écran nouveau
    assert detail.visual_of(raw(f"improve-{ID}.md", f"improve-{ID}-smoke.txt")) is None
    assert detail.visual_of(raw("improve-2026-11-02-d2-header-avant.png", "improve-2026-11-02-d2-header-apres.png")) is None   # une autre carte


def test_artifact_route_is_bound_to_the_card(client):
    for n in ("avant", "apres"):
        (HOME / f"bridge/review/improve-{ID}-header-{n}.png").parent.mkdir(parents=True, exist_ok=True)
        (HOME / f"bridge/review/improve-{ID}-header-{n}.png").write_bytes(PNG)
    (HOME / "bridge/review/improve-2026-11-02-d2-header-avant.png").write_bytes(PNG)
    (HOME / f"bridge/review/improve-{ID}.md").write_text("note")
    ok = client.get(f"/api/card/{ID}/artifact/improve-{ID}-header-avant.png")
    assert ok.status_code == 200 and ok.content == PNG and ok.headers["content-type"] == "image/png"
    for task, name in [(ID, "improve-2026-11-02-d2-header-avant.png"), ("2026-11-02-d2", f"improve-{ID}-header-avant.png"),
                       (ID, f"improve-{ID}.md"), (ID, "..%2Fsecret.png"), (ID, f"improve-{ID}-absent.png")]:
        assert client.get(f"/api/card/{task}/artifact/{name}").status_code == 404, (task, name)


def test_proto_screens_with_their_caption():
    (HOME / "bridge/review").mkdir(parents=True, exist_ok=True)
    (HOME / f"bridge/review/improve-{ID}-proto-fiche.txt").write_text("  La fiche au Cadrage, onglet Prototype ouvert.\n" + "x" * 400)
    p = detail.proto_of(raw(f"improve-{ID}-proto-tableau.png", f"improve-{ID}-proto-fiche.png", f"improve-{ID}-header-avant.png",
                            "improve-2026-11-02-d2-proto-fiche.png", f"improve-{ID}.md"))
    assert [s.id for s in p.screens] == ["fiche", "tableau"]   # dans l'ordre des noms ; une autre carte, une paire, la note : écartées
    fiche, tableau = p.screens
    assert fiche.name == "Fiche" and fiche.url == f"/api/card/{ID}/artifact/improve-{ID}-proto-fiche.png" and fiche.capturedAt == "2026-11-03T13:00:00Z"
    assert fiche.caption.startswith("La fiche au Cadrage") and len(fiche.caption) <= detail.CAPTION_MAX
    assert tableau.caption is None   # pas de .txt : pas de légende


def test_no_proto_no_section():
    assert detail.proto_of(raw()) is None
    assert detail.proto_of(raw(f"improve-{ID}-header-avant.png", f"improve-{ID}-header-apres.png")) is None
    assert detail.proto_of({"id": ID, "proof_files": [f(f"improve-{ID}-proto-fiche.md", kind="md")]}) is None


def test_a_proto_file_is_neither_a_pair_nor_a_proof():
    r = raw(f"improve-{ID}-proto-fiche-avant.png", f"improve-{ID}-proto-fiche-apres.png", f"improve-{ID}-proto-tableau.png", stage="framing")
    assert detail.visual_of(r) is None
    assert not [e for e in detail._journal(r, [], "framing", []) if "Preuve" in e.text]
    assert [s.id for s in detail.proto_of(r).screens] == ["fiche-apres", "fiche-avant", "tableau"]


def test_proto_is_served_by_the_artifact_route(client):
    (HOME / "bridge/review").mkdir(parents=True, exist_ok=True)
    (HOME / f"bridge/review/improve-{ID}-proto-fiche.png").write_bytes(PNG)
    ok = client.get(f"/api/card/{ID}/artifact/improve-{ID}-proto-fiche.png")
    assert ok.status_code == 200 and ok.content == PNG
    assert client.get(f"/api/card/2026-11-02-d2/artifact/improve-{ID}-proto-fiche.png").status_code == 404
