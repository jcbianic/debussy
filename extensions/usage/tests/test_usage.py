"""The extension's rules on its own: its configuration, its vocabulary, its catalogue, its files."""

import json
from datetime import date
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

import debussy_usage
from debussy.kernel.extension import console_layers
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings
from debussy_usage import catalogue, events
from debussy_usage.service import Usage
from debussy_usage.store import CAPPED, Store


def declaring(tmp_path, toml):
    tmp_path.mkdir(exist_ok=True)
    (tmp_path / "debussy.toml").write_text(f'{toml}\n[instance]\nid = "a"\nname = "A"\nversion = "0.1.0"\n')
    return SimpleNamespace(settings=Settings(home=None, runtime=tmp_path / "r", instance=read(tmp_path)))


def test_wire_takes_days_and_board_and_refuses_anything_else(tmp_path):
    debussy_usage.wire(declaring(tmp_path, '[extensions.usage]\ndays = 7\nboard = "k3x9ab"'))
    assert debussy_usage.options(declaring(tmp_path, "[extensions.usage]")) == (30, None)
    with pytest.raises(ValueError, match="surprise"):
        debussy_usage.wire(declaring(tmp_path, "[extensions.usage]\nsurprise = 1"))
    with pytest.raises(ValueError, match="board"):
        debussy_usage.wire(declaring(tmp_path, "[extensions.usage]\nboard = 3"))
    assert not (tmp_path / "r").exists()  # no file


@pytest.mark.parametrize("days", ["0", "366", "true", '"7"', "1.5"])
def test_wire_refuses_days_out_of_bounds(tmp_path, days):
    with pytest.raises(ValueError, match="days"):
        debussy_usage.wire(declaring(tmp_path, f"[extensions.usage]\ndays = {days}"))


def test_the_catalogue_keeps_literal_data_tests_and_ignores_bound_ones():
    found = catalogue.catalogue(
        [
            (
                "A.vue",
                '<UButton data-test="save" /><div :data-test="`row-${id}`" /><p v-bind:data-test="x" /><span data-test="row"/><i data-test="Bad_1"/>',
            ),
            ("B.vue", '<span data-test="save"></span>'),
        ]
    )
    assert set(found.elements) == {"save", "row"}
    assert found.elements["save"].files == {"A.vue", "B.vue"} and found.elements["save"].interactive
    assert not found.elements["row"].interactive


def test_the_catalogue_keeps_the_literal_names_of_folds():
    found = catalogue.catalogue([("R.vue", '<BaseFold icon="x" name="card-rail-cost" :open="a > b"><BaseFold :name="dyn" /></BaseFold>')])
    assert found.blocks == {"card-rail-cost"}


def test_the_catalogue_reads_the_console_and_the_layers_turned_on(tmp_path, monkeypatch):
    console = tmp_path / "home" / "core" / "console"
    (console / "app").mkdir(parents=True)
    (console / "layers" / "x").mkdir(parents=True)
    (console / "app" / "a.vue").write_text('<button data-test="in-app"/>')
    (console / "layers" / "x" / "b.vue").write_text('<button data-test="in-layer"/>')
    (console / "node_modules").mkdir()
    (console / "node_modules" / "c.vue").write_text('<button data-test="vendor"/>')
    (console / "app" / "node_modules").mkdir()
    (console / "app" / "node_modules" / "d.vue").write_text('<button data-test="vendor-too"/>')
    ext = tmp_path / "ext"
    ext.mkdir()
    (ext / "e.vue").write_text('<button data-test="in-extension"/>')
    folder = tmp_path / "inst"
    folder.mkdir()
    (folder / "debussy.toml").write_text('[instance]\nid = "a"\nname = "A"\nversion = "0.1.0"\n[extensions.usage]\n')
    settings = Settings(home=tmp_path / "home", runtime=tmp_path / "r", instance=read(folder))
    monkeypatch.setattr(catalogue, "console_layers", lambda instance: console_layers(instance, found=lambda: {"usage": ext}))
    assert set(catalogue.read(settings).elements) == {"in-app", "in-layer", "in-extension"}


CLICK = {"type": "click", "page": "cards-id", "el": "composer", "role": "field"}
VISIT = {"type": "visit", "page": "index", "active_ms": 1200, "width": "wide", "rail": "open", "lang": "fr"}
DRAFT = {
    "type": "draft",
    "page": "cards-id",
    "surface": "card-handler",
    "outcome": "sent",
    "reword": "none",
    "first_ms": 800,
    "active_ms": 4000,
    "files": 2,
}
COMMAND = {"type": "command", "page": "index", "id": "go.boards-id", "via": "key"}


def batch(*e):
    return events.Batch.model_validate_json(json.dumps({"events": list(e)}))


def test_the_three_types_are_accepted():
    assert len(batch(CLICK, VISIT, COMMAND).events) == 3
    assert batch({**CLICK, "el": None}).events[0].el is None


def test_an_unknown_key_refuses_the_batch():
    for e in (CLICK, VISIT, COMMAND):
        with pytest.raises(ValidationError):
            batch({**e, "text": "hello"})
    with pytest.raises(ValidationError):
        events.Batch.model_validate_json('{"events": [], "more": 1}')
    with pytest.raises(ValidationError):
        batch({k: v for k, v in CLICK.items() if k != "role"})


def test_an_unknown_type_or_capped_refuses_the_batch():
    for t in ("scroll", "capped", "Click"):
        with pytest.raises(ValidationError):
            batch({"type": t})


@pytest.mark.parametrize(
    "bad",
    [
        {**VISIT, "active_ms": -1},
        {**VISIT, "active_ms": 86_400_001},
        {**VISIT, "active_ms": 1.5},
        {**VISIT, "width": "huge"},
        {**VISIT, "lang": "fra"},
        {**VISIT, "page": "cards/12"},
        {**VISIT, "page": "a" * 65},
        {**COMMAND, "id": "Go.x"},
        {**COMMAND, "id": "go." + "a" * 70},
        {**COMMAND, "via": "mouse"},
        {**CLICK, "role": "div"},
        {**CLICK, "page": "Cards"},
    ],
)
def test_a_duration_or_a_format_out_of_bounds_refuses_the_batch(bad):
    with pytest.raises(ValidationError):
        batch(bad)


def test_a_click_on_a_word_outside_the_catalogue_is_kept_with_el_null(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([("a.vue", '<button data-test="composer"/><BaseFold name="rail-cost"/>')])
    usage.record(batch({**CLICK, "el": "ornithorynque"}, CLICK, {**CLICK, "el": "rail-cost"}, VISIT))
    (file,) = (tmp_path / "inst" / "r" / "usage").glob("*.jsonl")
    lines = [json.loads(line) for line in file.read_text().splitlines()]
    assert [line.get("el", "-") for line in lines] == [None, "composer", "rail-cost", "-"]
    assert "ornithorynque" not in file.read_text()


DAY = date(2026, 11, 22)


def test_events_are_appended_to_the_file_of_their_utc_day(tmp_path):
    today = [DAY]
    store = Store(tmp_path / "usage", 30, today=lambda: today[0])
    store.add([{"b": 1, "a": 2}])
    store.add([{"c": 3}])
    today[0] = date(2026, 11, 23)
    store.add([{"d": 4}])
    assert (tmp_path / "usage" / "2026-11-22.jsonl").read_text() == '{"a":2,"b":1}\n{"c":3}\n'
    assert (tmp_path / "usage" / "2026-11-23.jsonl").read_text() == '{"d":4}\n'


def test_past_the_day_s_cap_events_are_dropped_and_one_capped_is_written(tmp_path):
    store = Store(tmp_path, 30, cap=3, today=lambda: DAY)
    store.add([{"n": i} for i in range(2)])
    store.add([{"n": i} for i in range(2, 6)])
    store.add([{"n": 9}])
    lines = (tmp_path / "2026-11-22.jsonl").read_text().splitlines()
    assert lines == ['{"n":0}', '{"n":1}', '{"n":2}', CAPPED]
    again = Store(tmp_path, 30, cap=3, today=lambda: DAY)  # a restart counts the lines and knows the cap was written
    again.add([{"n": 10}])
    assert (tmp_path / "2026-11-22.jsonl").read_text().splitlines() == lines


def test_a_draft_holds_its_closed_keys():
    assert batch(DRAFT, {**DRAFT, "outcome": "abandoned", "reword": "accepted", "files": 20}).events[1].reword == "accepted"
    for bad in (
        {**DRAFT, "text": "hello"},
        {**DRAFT, "length": 12},
        {**DRAFT, "outcome": "typed"},
        {**DRAFT, "reword": "refused"},
        {**DRAFT, "files": 21},
        {**DRAFT, "files": -1},
        {**DRAFT, "first_ms": 86_400_001},
        {**DRAFT, "active_ms": -1},
        {**DRAFT, "surface": "Card Handler"},
        {k: v for k, v in DRAFT.items() if k != "outcome"},
    ):
        with pytest.raises(ValidationError):
            batch(bad)


def test_a_visit_s_depth_and_blocks_are_bounded():
    assert batch({**VISIT, "depth": 10, "blocks": {"card-rail-cost": 0}}).events[0].depth == 10
    assert batch({**VISIT, "depth": 0, "blocks": {f"b{i}": i for i in range(50)}}).events[0].depth == 0
    for bad in (
        {**VISIT, "depth": 11, "blocks": {}},
        {**VISIT, "depth": -1, "blocks": {}},
        {**VISIT, "depth": 1, "blocks": {f"b{i}": 1 for i in range(51)}},
        {**VISIT, "depth": 1, "blocks": {"Bad Name": 1}},
        {**VISIT, "depth": 1, "blocks": {"ok": 86_400_001}},
        {**VISIT, "depth": 1, "blocks": {"ok": -1}},
    ):
        with pytest.raises(ValidationError):
            batch(bad)


def lines_of(tmp_path):
    (file,) = (tmp_path / "inst" / "r" / "usage").glob("*.jsonl")
    return [json.loads(line) for line in file.read_text().splitlines()]


def test_blocks_outside_the_catalogue_are_dropped(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([("a.vue", '<BaseFold name="card-rail-cost"/><BaseFold name="card-rail-targets"/>')])
    usage.record(batch({**VISIT, "depth": 4, "blocks": {"card-rail-cost": 2500, "ornithorynque": 9000, "card-rail-targets": 0}}))
    assert lines_of(tmp_path)[0]["blocks"] == {"card-rail-cost": 2500, "card-rail-targets": 0}
    assert "ornithorynque" not in (tmp_path / "inst" / "r" / "usage").glob("*.jsonl").__next__().read_text()


def test_a_visit_of_before_without_depth_still_reads(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([])
    usage.record(batch(VISIT))
    assert lines_of(tmp_path) == [VISIT]
