"""Lot 5 : le cadrage d'une carte Guildery dit son périmètre (les fichiers) et une carte sans thème est « À classer » (mot de la v1)."""
from conftest import DAY, arm

A1 = f"{DAY}-a1"   # conftest : cadrée, thème t1 (« Board »), files ["bin/x"]


def cards(client):
    return {c["task"]: c for c in client.get("/api/state").json()["cards"]}


def test_scope_is_the_files_the_card_changes(client):
    f = cards(client)[A1]["framing"]["fields"]
    assert f["scope"] == "bin/x" and "files" not in f and f["theme"] == "Board"


def test_a_card_without_a_theme_is_to_sort_not_guessed_from_its_title(client):
    arm(f"{DAY}-b1", "armed")   # une idée que son orchestrateur n'a pas encore cadrée : sans thème
    by = cards(client)
    ideas = [c for c in by.values() if c["step"] == "framing"]
    assert [c["task"] for c in ideas] == [f"{DAY}-b1"] and all(c["theme"] == "À classer" for c in ideas)
    assert by[A1]["theme"] == "Board"
