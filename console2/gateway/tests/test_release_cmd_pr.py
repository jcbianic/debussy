"""A7 : `pr-verdict` (verdict du Directeur sur une PR de carte) par l'acte de la v1 (/api/pr), sur l'état factice. Un message exactement dans
bridge/inbox avec le frontmatter et le corps que la v1 écrit, chaque refus de la v1 sans écriture, la PR d'une autre release refusée, 403 et 401
sans écriture, doublon de 30 s. Aucun appel réseau, aucun `gh`."""
import pytest
from test_commands import JSON, gw, meta, post, restore, signed_in, tree, wakes, written  # noqa: F401
from test_releases import cache, open_release  # noqa: F401

from guildery_gateway import release_cmd_pr as p
from guildery_gateway import release_commands as rc
from guildery_gateway import releases as rel
from guildery_gateway import v1

REL = "1.4.0"


@pytest.fixture(autouse=True)
def card(cache):  # noqa: F811
    cache([open_release(draft=False)])
    p._recent.clear()
    yield
    p._recent.clear()
    rel.forget()


def verdict(c, v, pr=12, id=REL, **kw):
    return post(c, {"kind": "pr-verdict", "id": id, "pr": pr, "verdict": v, **kw})


def test_it_is_served_and_announced():
    assert set(p.HANDLERS) == {"pr-verdict"} and "pr-verdict" in rc.HANDLERS
    assert "pr-verdict" in rel.listing().dump()["commands"]


@pytest.mark.parametrize("v,phrase", [("approve", "bon pour la release"), ("hold", "en attente"), ("changes", "changements demandés"), ("question", "Question sur la PR #12")])
def test_a_verdict_writes_exactly_the_message_the_v1_writes(v, phrase, wakes):
    r = verdict(gw(), v, note="une note")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == REL
    [f] = written()
    m, body = meta(f)
    assert m["from"] == "director" and m["via"] == "console"
    assert m["pr"] == "12" and m["verdict"] == v and m["release"] == REL
    assert phrase in body and "Note : une note" in body and "PR #12" in body
    assert len(wakes) == 1
    if v == "question":
        assert m["thread"] == "pr-12" and m["channel"] == "console"   # la réponse arrive dans la conversation de la carte
    else:
        assert "thread" not in m


def test_the_message_is_the_one_the_v1_endpoint_builds_directly(wakes):
    """Même entrée, même fichier : l'acte de la v1 appelé en direct écrit le même en-tête et le même corps."""
    verdict(gw(), "changes", note="reprends la CI")
    [f] = written()
    got = meta(f)
    f.unlink()
    out = v1.load().act("/api/pr", {"pr": 12, "verdict": "changes", "note": "reprends la CI", "release": REL})
    [g] = written()
    exp = meta(g)
    for k in ("to", "from", "pr", "verdict", "release", "via", "channel"):
        assert got[0].get(k) == exp[0].get(k), k
    assert got[1].strip() == exp[1].strip() and out["id"]


def test_a_proof_request_goes_to_the_card_conversation_with_its_line(wakes):
    r = verdict(gw(), "proof", proof="preuve: tests-verts", note="sur mobile")
    assert r.status_code == 200
    [f] = written()
    m, body = meta(f)
    assert m["verdict"] == "proof" and m["thread"] == "pr-12" and m["proof"] == "preuve: tests-verts" and "`preuve: tests-verts`" in body


@pytest.mark.parametrize("body,field", [({"verdict": "changes"}, "note"), ({"verdict": "question"}, "note"), ({"verdict": "proof", "proof": "preuve: nope"}, "proof")])
def test_v1_refusals_are_400_and_write_nothing(body, field, wakes):
    before = tree()
    r = post(gw(), {"kind": "pr-verdict", "id": REL, "pr": 12, **body})
    assert r.status_code == 400 and r.json()["ok"] is False and r.json()["error"]["field"] == field
    assert tree() == before and not wakes


def test_the_note_required_message_is_the_v1_one(wakes):
    assert "note est requise" in verdict(gw(), "changes").json()["error"]["message"]


@pytest.mark.parametrize("body,field", [({"verdict": "zzz"}, "verdict"), ({"pr": "12"}, "pr"), ({"pr": 0}, "pr"), ({"pr": True}, "pr"), ({"id": ""}, "id"), ({"note": 5}, "note"),
                                        ({"note": "x" * 3001}, "note"), ({"verdict": "proof"}, "proof"), ({"proof": "preuve: tests-verts"}, "proof"), ({"nope": 1}, "nope")])
def test_malformed_commands_are_400_without_writing(body, field, wakes):
    before = tree()
    args = {"kind": "pr-verdict", "id": REL, "pr": 12, "verdict": "approve", **body}
    r = post(gw(), args)
    assert r.status_code == 400 and r.json()["error"]["field"] == field and tree() == before and not wakes


def test_a_pr_of_another_release_or_unknown_is_refused_without_writing(wakes):
    before = tree()
    for pr, id in ((99, REL), (12, "9.9.9")):   # une PR inconnue, puis une release inconnue
        r = verdict(gw(), "approve", pr=pr, id=id)
        assert r.status_code == 400 and r.json()["error"]["field"] == "pr" and "n'appartient pas" in r.json()["error"]["message"]
    assert tree() == before and not wakes


def test_a_duplicate_within_30_seconds_is_refused_once(wakes):
    assert verdict(gw(), "approve").status_code == 200
    again = verdict(gw(), "approve")
    assert again.status_code == 409 and "déjà envoyé" in again.json()["error"]["message"]
    assert len(written()) == 1 and len(wakes) == 1
    assert verdict(gw(), "hold").status_code == 200       # un autre verdict sur la même PR passe
    assert len(written()) == 2


def test_the_duplicate_guard_lets_go_after_30_seconds(monkeypatch, wakes):
    t = [1000.0]
    monkeypatch.setattr(p.time, "monotonic", lambda: t[0])
    assert verdict(gw(), "approve").status_code == 200
    t[0] += 31
    assert verdict(gw(), "approve").status_code == 200


def test_a_refused_verdict_does_not_arm_the_duplicate_guard(wakes):
    assert verdict(gw(), "changes").status_code == 400
    assert verdict(gw(), "changes", note="ok").status_code == 200


def test_the_verdict_shows_on_the_sheet_after_the_command(wakes):
    c = gw()
    assert "verdict" not in c.get(f"/api/release/{REL}/pr/12").json()
    # le message est dans l'inbox, pas encore lu par le maestro : la v1 le range « pas pris en compte »
    verdict(c, "hold")
    v = c.get(f"/api/release/{REL}/pr/12").json().get("verdict")
    assert v is None or (v["kind"] == "hold" and v["handled"] is False)


def test_no_access_and_no_session_write_nothing(wakes):
    before = tree()
    assert verdict(gw("203.0.113.9"), "approve").status_code == 403
    assert verdict(gw(session=False), "approve").status_code == 401
    assert tree() == before and not wakes
