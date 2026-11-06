"""La parenté d'une carte orchestrée (LOCAL-PATCHES.md n° 20) : la mère (ligne `child` de son journal, dans l'ordre du découpage) et la sous-carte (`parent` de sa
ligne armed) deviennent `CardView.orchestrated.children` / `.parent` ; une carte classique ou non découpée n'a ni l'une ni l'autre."""
import pytest
from conftest import DAY, HOME, proposal
from test_card_exchanges import line
from test_commands import gw, post, signed_in, tree, wakes, written   # noqa: F401 (fixtures)

M, C1, C2, SOLO, CLASSIC = (f"{DAY}-{s}" for s in ("m1", "m2", "m3", "m4", "m5"))
IDS = (M, C1, C2, SOLO, CLASSIC)


def journal(cid: str, *lines: str):
    p = HOME / "memory/log/cards" / f"{cid}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n")


def armed(**f):
    return line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context="", **f)


@pytest.fixture(autouse=True)
def cards():
    for cid in IDS:
        proposal(cid, f"Carte {cid}")
    journal(M, armed(), line(1, "child", "engine", id=C1), line(2, "child", "engine", id=C2))
    journal(C1, armed(parent=M))
    journal(C2, armed(parent=M))
    journal(SOLO, armed())
    yield
    for cid in IDS:
        (HOME / "memory/log/cards" / f"{cid}.jsonl").unlink(missing_ok=True)
        (HOME / f"memory/log/proposals/{cid}.json").unlink(missing_ok=True)


def view(task):
    return next(c for c in gw().get("/api/state").json()["cards"] if c["task"] == task)


def test_a_mother_lists_its_children_in_split_order(wakes):   # noqa: F811
    o = view(M)["orchestrated"]
    assert o["children"] == [C1, C2] and "parent" not in o


def test_a_child_names_its_mother(wakes):   # noqa: F811
    for cid in (C1, C2):
        o = view(cid)["orchestrated"]
        assert o["parent"] == M and "children" not in o


def test_an_unsplit_or_classic_card_has_neither_key(wakes):   # noqa: F811
    o = view(SOLO)["orchestrated"]
    assert "parent" not in o and "children" not in o
    assert "orchestrated" not in view(CLASSIC)
