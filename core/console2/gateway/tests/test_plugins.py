"""Le chargeur d'extensions de la passerelle (plugins.py) : une extension qui sert des routes les déclare dans
extensions/<nom>/src/guildery_<nom>/gateway.py (`register(ctx)`), le cœur ne sait rien d'elle. Une extension absente, coupée (MODULES_OFF) ou
cassée n'a pas de routes (404) et ne fait jamais tomber la passerelle ; l'erreur d'import est une santé, lue sur GET /api/extensions."""
import sys
import textwrap

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from guildery_gateway import plugins

GOOD = '''
from fastapi import APIRouter
from guildery_gateway.plugins import Plugin
IMPORTED.append("{name}")

def register(ctx):
    r = APIRouter()
    @r.get("{path}")
    def hello():
        return ctx.respond({{"hello": "{name}", "home": str(ctx.state_home())}})
    return Plugin(id="{mid}", router=r, features=lambda: ["{name}-feature"], view=lambda: {{"ready": True}}, key="{name}",
                  commands=lambda: ["{name}-go"])
'''


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """Un arbre de code factice : extensions/<nom>/src/guildery_<nom>/gateway.py."""
    imported = []
    monkeypatch.setattr(plugins, "IMPORTED", imported, raising=False)
    made = []

    def make(name, body=None, *, mid=None, path=None):
        pkg = tmp_path / "extensions" / name / "src" / f"guildery_{name}"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("")
        if body is not False:
            (pkg / "gateway.py").write_text("import guildery_gateway.plugins as _p\nIMPORTED = _p.IMPORTED\n" + (body or textwrap.dedent(GOOD).format(name=name, mid=mid or name, path=path or f"/api/{name}/hello")))
        made.append(name)
        return pkg

    yield tmp_path, make, imported
    for n in made:
        for m in [m for m in sys.modules if m.startswith(f"guildery_{n}")]:
            del sys.modules[m]
        sys.path[:] = [p for p in sys.path if f"extensions/{n}/src" not in p]


def ctx(root):
    return plugins.Ctx(code_root=root, state_home=lambda: root, guard_write=None, read_body=None, respond=lambda b, s=200: b, refused=Exception,
                       talk=lambda: None, ledger=None, switches=None, refresh=lambda: None)


def mods(*ids):
    return [{"id": i, "files": [f"extensions/{f}/x"]} for i, f in ids]


def test_a_declared_extension_is_loaded(tree):
    root, make, imported = tree
    make("alpha", mid="alpha-id")
    got = plugins.load(ctx(root), modules=mods(("alpha-id", "alpha")), off=())
    assert [p.id for p in got.plugins] == ["alpha-id"] and got.faults == {}
    p = got.plugins[0]
    assert (p.features(), p.view(), p.key, p.commands()) == (["alpha-feature"], {"ready": True}, "alpha", ["alpha-go"])
    app = FastAPI()
    app.include_router(p.router)
    assert TestClient(app).get("/api/alpha/hello").json() == {"hello": "alpha", "home": str(root)}


def test_an_extension_without_gateway_module_is_just_absent(tree):
    root, make, _ = tree
    make("beta", body=False)
    got = plugins.load(ctx(root), modules=mods(("beta", "beta")), off=())
    assert got.plugins == [] and got.faults == {}


def test_a_module_listed_but_not_on_disk_is_absent(tree):
    root, _, _ = tree
    assert plugins.load(ctx(root), modules=mods(("ghost", "ghost")), off=()).plugins == []


def test_an_extension_not_in_modules_json_is_never_imported(tree):
    root, make, imported = tree
    make("gamma")
    got = plugins.load(ctx(root), modules=[], off=())
    assert got.plugins == [] and imported == []


@pytest.mark.parametrize("word", ["delta-id", "delta"])
def test_an_extension_off_in_modules_off_is_not_mounted_nor_imported(tree, word):
    root, make, imported = tree
    make("delta", mid="delta-id")
    got = plugins.load(ctx(root), modules=mods(("delta-id", "delta")), off=(word,))
    assert got.plugins == [] and imported == []
    app = FastAPI()
    for p in got.plugins:
        app.include_router(p.router)
    assert TestClient(app).get("/api/delta/hello").status_code == 404


def test_an_import_error_is_a_fault_not_a_crash(tree):
    root, make, _ = tree
    make("eps", body="raise RuntimeError('boom')\n")
    make("zeta")
    got = plugins.load(ctx(root), modules=mods(("eps", "eps"), ("zeta", "zeta")), off=())
    assert [p.id for p in got.plugins] == ["zeta"]
    assert "boom" in got.faults["eps"]


def test_a_register_that_raises_is_a_fault(tree):
    root, make, _ = tree
    make("eta", body="def register(ctx):\n    raise ValueError('nope')\n")
    got = plugins.load(ctx(root), modules=mods(("eta", "eta")), off=())
    assert got.plugins == [] and "nope" in got.faults["eta"]


def test_a_module_without_register_is_a_fault(tree):
    root, make, _ = tree
    make("theta", body="X = 1\n")
    got = plugins.load(ctx(root), modules=mods(("theta", "theta")), off=())
    assert got.plugins == [] and "register" in got.faults["theta"]


def test_a_duplicate_route_refuses_the_latecomer(tree):
    root, make, _ = tree
    make("iota", path="/api/shared")
    make("kappa", path="/api/shared")
    got = plugins.load(ctx(root), modules=mods(("iota", "iota"), ("kappa", "kappa")), off=())
    assert [p.id for p in got.plugins] == ["iota"] and "/api/shared" in got.faults["kappa"]


def test_a_route_of_the_core_cannot_be_taken(tree):
    root, make, _ = tree
    make("lambda", path="/api/state")
    got = plugins.load(ctx(root), modules=mods(("lambda", "lambda")), off=(), reserved={("GET", "/api/state")})
    assert got.plugins == [] and "/api/state" in got.faults["lambda"]


def test_the_extensions_view_carries_the_plugin_row_commands_and_fault(tree, monkeypatch):
    from guildery_gateway import extensions
    root, make, _ = tree
    make("mu", mid="mu-id")
    make("nu", body="raise RuntimeError('cassée')\n")
    modules = mods(("mu-id", "mu"), ("nu", "nu"))
    monkeypatch.setattr(plugins, "CURRENT", plugins.load(ctx(root), modules=modules, off=()))
    monkeypatch.setattr(plugins, "modules", lambda: modules)
    body = extensions.view()
    rows = {r["id"]: r for r in body["extensions"]}
    assert rows["mu-id"]["mu"] == {"ready": True}
    assert "cassée" in rows["nu"]["fault"]
    assert body["commands"][:1] == ["mu-go"] and body["commands"][-1] == "switch-set"
