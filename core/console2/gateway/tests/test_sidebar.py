"""La section de la barre que déclare l'instance (`operating/sidebar.json`, sidebar.py, MAPPING.md § 27) : servie dans GET /api/extensions
(`sidebar`) et annoncée par `features` (`sidebar`) seulement quand le fichier vaut quelque chose ; sinon la barre reste celle d'avant."""
import json
import shutil

import pytest
from conftest import HOME

from guildery_gateway import production, sidebar

FILE = HOME / "operating/sidebar.json"
CTX_DIR = HOME / "contexts"
TEMPO = {"id": "tempo", "label": "Tempo", "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "delivered", "label": "Livré"}]}}
BAR = {"title": "Production", "icon": "i-lucide-factory", "links": [{"label": "Tempo", "context": "tempo"}]}


@pytest.fixture(autouse=True)
def clean():
    def wipe():
        FILE.unlink(missing_ok=True)
        shutil.rmtree(CTX_DIR, ignore_errors=True)
        production.forget()
    wipe()
    yield
    wipe()


def declare(doc=BAR, raw: str | None = None, contexts=(TEMPO,)):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(raw if raw is not None else json.dumps(doc))
    CTX_DIR.mkdir(exist_ok=True)
    for c in contexts:
        (CTX_DIR / f"{c['id']}.json").write_text(json.dumps(c))


def served(client):
    return client.get("/api/state").json()["features"], client.get("/api/extensions").json().get("sidebar")


def test_without_file_the_bar_is_what_it_was(client):
    features, bar = served(client)
    assert "sidebar" not in features and bar is None


def test_a_context_link_opens_the_production_board_on_that_context(client):
    declare()
    features, bar = served(client)
    assert "sidebar" in features
    assert bar == {"title": "Production", "icon": "i-lucide-factory",
                   "links": [{"label": "Tempo", "to": "/board/production?context=tempo", "context": "tempo"}]}


def test_adding_a_context_is_one_line_and_a_page_link_is_served_as_is():
    doc = {"title": "Production", "links": [{"label": "Tempo", "context": "tempo"}, {"label": "Data", "context": "data"},
                                            {"label": "Releases", "to": "/releases"}]}
    declare(doc)
    assert sidebar.view(["tempo", "data"])["links"] == [
        {"label": "Tempo", "to": "/board/production?context=tempo", "context": "tempo"},
        {"label": "Data", "to": "/board/production?context=data", "context": "data"},
        {"label": "Releases", "to": "/releases"}]
    assert sidebar.view(["tempo", "data"])["icon"] == sidebar.DEFAULT_ICON   # sans icône : celle de la production


def test_a_link_to_an_undeclared_context_is_dropped_never_an_unfiltered_board():
    declare({"title": "Production", "links": [{"label": "Tempo", "context": "tempo"}, {"label": "Data", "context": "data"}]})
    assert [ln["label"] for ln in sidebar.view(["tempo"])["links"]] == ["Tempo"]
    assert sidebar.view([]) is None                                  # plus aucun lien : rien n'est servi
    declare({"title": "Production", "links": [{"label": "Self", "context": "self"}]})
    assert sidebar.view(["tempo"]) is None                           # self n'est pas un contexte de production


@pytest.mark.parametrize("raw", [
    "{pas du json",
    json.dumps([BAR]),
    json.dumps({**BAR, "title": ""}),
    json.dumps({**BAR, "title": "x" * 41}),
    json.dumps({**BAR, "icon": "<svg>"}),
    json.dumps({**BAR, "links": []}),
    json.dumps({**BAR, "links": "Tempo"}),
    json.dumps({**BAR, "links": [{"label": "Tempo"}]}),                                        # ni context ni to
    json.dumps({**BAR, "links": [{"label": "Tempo", "context": "tempo", "to": "/releases"}]}),  # les deux
    json.dumps({**BAR, "links": [{"label": "Ailleurs", "to": "//evil.example/x"}]}),            # une autre origine
    json.dumps({**BAR, "links": [{"label": "Ailleurs", "to": "https://evil.example/"}]}),
])
def test_an_invalid_file_is_not_served_and_the_bar_falls_back(client, raw):
    declare(raw=raw)
    features, bar = served(client)
    assert "sidebar" not in features and bar is None
