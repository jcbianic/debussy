"""Réglages › Général en lecture (settings.py) : GET /api/settings/schema et /api/settings sur l'état factice (pas d'instance.conf). La valeur
est celle du bash ; la source dit d'où elle vient (core, instance.conf, env de la passerelle) et cite la ligne réelle, jamais un numéro
écrit dans le test."""
import os
import re
import subprocess
from pathlib import Path

import pytest

from conftest import HOME, put

from guildery_gateway.paths import CODE_ROOT

from guildery_gateway.models import EffectiveSettingsView, SettingKeyView, SettingValueView, SettingsSchemaView

GENERAL = ["INSTANCE_NAME", "INSTANCE_TAGLINE", "PRODUCT_NAME", "PRODUCT_PITCH", "INKLYNE_REPO", "INKLYNE_DIR",
           "RELEASE_NOTES_URL", "ENGINE_REPO", "CONSOLE_PORT", "CONSOLE2_PORT", "CONSOLE2_TLS"]
CONF = CODE_ROOT / "guildery.conf"
CONTRACT = Path(__file__).resolve().parents[2] / "contract/contract/settings.ts"


def first_line(key: str) -> int:
    return next(n for n, line in enumerate(CONF.read_text().splitlines(), 1) if line.startswith(f"{key}="))


def bash_value(key: str) -> str:
    """`. guildery.conf; echo "$KEY"` dans l'environnement de la passerelle, l'état pour GUILDERY_HOME."""
    out = subprocess.run(["bash", "-c", f'. "{CONF}"; printf %s "${key}"'], capture_output=True, text=True,
                         env={**os.environ, "GUILDERY_HOME": str(HOME)}).stdout
    return out


def by_key(client) -> dict[str, dict]:
    r = client.get("/api/settings")
    assert r.status_code == 200
    return {v["key"]: v for v in r.json()["values"]}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Aucune des onze clés dans l'environnement de la passerelle, sauf celles qu'un test pose."""
    for k in GENERAL:
        monkeypatch.delenv(k, raising=False)


@pytest.fixture()
def instance_conf():
    p = HOME / "instance.conf"
    yield lambda text: put("instance.conf", text)
    p.unlink(missing_ok=True)


def test_the_schema_lists_the_general_tab_in_order_and_nothing_else(client):
    r = client.get("/api/settings/schema")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["schema"] == 1 and set(body) == {"schema", "keys"}
    assert [k["key"] for k in body["keys"]] == GENERAL
    for k in body["keys"]:
        assert k["group"] == "general" and k["produced"] is True and k["layers"] == ["instance"] and k["effect"] == "restart"
        assert k["label"] and k["doc"] and "secret" not in k
    types = {k["key"]: k["type"] for k in body["keys"]}
    assert types["CONSOLE_PORT"] == types["CONSOLE2_PORT"] == "int"
    assert next(k for k in body["keys"] if k["key"] == "CONSOLE2_TLS")["enum"] == ["off", "auto", "on"]


def test_without_instance_conf_every_value_is_guildery_conf_at_its_line(client):
    body = client.get("/api/settings").json()
    assert body["manifest"] == "legacy" and body["orphans"] == [] and body["envOverrides"] == [] and body["obsoleteEnv"] == []
    assert [v["key"] for v in body["values"]] == GENERAL
    for v in body["values"]:
        assert set(v) == {"key", "value", "layer", "source", "editable", "why"}
        assert v["layer"] == "core" and v["source"] == f"guildery.conf:{first_line(v['key'])}"
        assert str(v["value"]) == bash_value(v["key"]) and v["editable"] is False and v["why"] == "unavailable"
    vals = {v["key"]: v["value"] for v in body["values"]}
    assert vals["INSTANCE_NAME"] == "Guildery" and isinstance(vals["CONSOLE_PORT"], int) and isinstance(vals["CONSOLE2_PORT"], int)


def test_instance_conf_wins_at_its_last_line(client, instance_conf, monkeypatch):
    monkeypatch.setenv("CONSOLE2_TLS", "on")   # instance.conf est sourcé après : il l'emporte sur l'environnement
    instance_conf('# Les réglages de l\'instance.\nINSTANCE_NAME="Brouillon"\nPRODUCT_NAME="Mauricio"   # le produit\n'
                  'INSTANCE_NAME="Mauricio"\nCONSOLE2_TLS="auto"\n')
    v = by_key(client)
    assert v["INSTANCE_NAME"] == {"key": "INSTANCE_NAME", "value": "Mauricio", "layer": "instance", "source": "instance.conf:4",
                                  "editable": False, "why": "unavailable"}
    assert v["PRODUCT_NAME"]["value"] == "Mauricio" and v["PRODUCT_NAME"]["source"] == "instance.conf:3"
    assert v["CONSOLE2_TLS"]["value"] == "auto" and v["CONSOLE2_TLS"]["layer"] == "instance"
    assert v["INKLYNE_REPO"]["layer"] == "core"
    assert client.get("/api/settings").json()["envOverrides"] == []


def test_the_gateway_environment_counts_only_where_guildery_conf_reads_it(client, monkeypatch):
    monkeypatch.setenv("CONSOLE2_PORT", "3999")
    monkeypatch.setenv("INKLYNE_DIR", "/srv/produit")
    monkeypatch.setenv("CONSOLE_PORT", "")              # vide : ${CONSOLE_PORT:-…} prend la valeur de guildery.conf
    monkeypatch.setenv("INSTANCE_NAME", "Ignoré")       # INSTANCE_NAME="Guildery" ne lit pas l'environnement
    body = client.get("/api/settings").json()
    v = {x["key"]: x for x in body["values"]}
    assert v["CONSOLE2_PORT"] == {"key": "CONSOLE2_PORT", "value": 3999, "layer": "env", "source": "env CONSOLE2_PORT",
                                  "editable": False, "why": "unavailable"}
    assert v["INKLYNE_DIR"]["value"] == "/srv/produit" and v["INKLYNE_DIR"]["layer"] == "env"
    assert v["CONSOLE_PORT"]["layer"] == "core" and str(v["CONSOLE_PORT"]["value"]) == bash_value("CONSOLE_PORT")
    assert v["INSTANCE_NAME"]["layer"] == "core" and v["INSTANCE_NAME"]["value"] == "Guildery"
    assert body["envOverrides"] == ["INKLYNE_DIR", "CONSOLE2_PORT"]   # dans l'ordre de l'onglet


def test_reading_writes_nothing_in_the_state(client):
    before = {str(p.relative_to(HOME)): p.stat().st_mtime_ns for p in sorted(HOME.rglob("*")) if p.is_file()}
    client.get("/api/settings")
    client.get("/api/settings/schema")
    assert {str(p.relative_to(HOME)): p.stat().st_mtime_ns for p in sorted(HOME.rglob("*")) if p.is_file()} == before


def _ts_fields(name: str) -> set[str]:
    body = re.search(rf"export type {name} = \{{(.*?)\n\}};", CONTRACT.read_text(), re.S)[1]
    return set(re.findall(r"^\s*(\w+)\??:", body, re.M))


def test_the_models_match_the_vendored_settings_contract():
    alias = lambda m: {f.alias or n for n, f in m.model_fields.items()}   # noqa: E731
    for model in (SettingKeyView, SettingValueView, EffectiveSettingsView):
        assert alias(model) == _ts_fields(model.__name__), model.__name__
    assert alias(SettingsSchemaView) == {"schema", "keys"}
