"""The console's types are generated from the gateway's OpenAPI, never written by hand. This side holds that the document the console
generates from is the gateway's as it is now; `app/utils/gateway.gen.test.ts` holds that the types are the document's."""

from pathlib import Path

from debussy_gateway import openapi

DOCUMENT = Path(__file__).resolve().parents[1] / "console" / "gateway.openapi.json"


def test_the_consoles_copy_of_the_gateways_openapi_is_up_to_date():
    assert DOCUMENT.read_text(encoding="utf-8") == openapi.text(), "the gateway changed: run `pnpm gen:gateway` in core/console"


def test_a_view_says_every_field_is_there():
    schemas = openapi.document()["components"]["schemas"]
    view = schemas["SessionView"]
    assert set(view["required"]) == set(view["properties"])  # defaults included: the console never guesses a missing field
    assert "required" not in schemas["Start"] or "owner" not in schemas["Start"]["required"]  # a request's defaults stay optional
