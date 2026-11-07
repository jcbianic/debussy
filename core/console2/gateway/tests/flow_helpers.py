"""Les lectures de ReleaseFlow (src/guildery/service/release_flow.py) sur des vues de la v1 fabriquées à la main : ce que testaient
`gates_of`, `_question` et `_finding_answer` de releases.py avant que ReleaseFlow ne les porte. Elles passent par l'interface publique
(`list`, `view`), pas par les fonctions internes."""
import time
from types import SimpleNamespace

from conftest import HOME

from guildery.domain.policy import Policy
from guildery.repository.github_fake import FakeGithub
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.release_flow import ReleaseFlow, _Board as Board

IDENT = "0.0.1"


def flow_of(views: dict) -> ReleaseFlow:
    """Un ReleaseFlow à qui l'on donne le tableau calculé (une vue par release) : on ne teste ici que ce qu'il en lit."""
    flow = ReleaseFlow(StateStore(HOME), Settings.load(HOME, {}), FakeGithub(), SimpleNamespace(list=lambda **kw: []), home=HOME, repo="o/r",
                       policy=Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}),
                       departments=lambda: set(), wake=lambda: None, refresh=lambda: "", monotonic=time.monotonic)
    flow._open = lambda: Board(views=views)
    return flow


def gates_of(view: dict) -> list:
    """Les portes d'une vue de la v1 : des objets à `.id`, `.status`, `.done`, `.total`, `.waiting`, `.reason`."""
    view = {"version": IDENT, **view}
    row = next(r for r in flow_of({IDENT: view}).list()["releases"] if r["id"] == IDENT)
    return [SimpleNamespace(**g) for g in row["gates"]]


def _view(section: dict) -> dict:
    return flow_of({IDENT: {"version": IDENT, **section}}).view(IDENT)


def question_of(q: dict, answers: dict, follow: dict) -> dict:
    """Une question du grill telle que la fiche la rend (sans les champs vides)."""
    out = _view({"grill": {"doc": {"questions": [q]}, "answers": answers, "follow": follow}})["grill"]["questions"][0]
    return {k: v for k, v in out.items() if v is not None}


def finding_answer(a):
    """La réponse à un constat telle que la fiche la rend, None quand la v1 n'en dit pas."""
    f = _view({"review": {"doc": {"findings": [{"id": "f"}]}, "answers": {"f": a} if a else {}}})["review"]["findings"][0]["answer"]
    return SimpleNamespace(**f) if f else None
