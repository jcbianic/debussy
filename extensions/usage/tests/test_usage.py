"""The extension's rules on its own: its configuration, its vocabulary, its catalogue, its files."""

import json
from datetime import date
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

import debussy_usage
from debussy.kernel.caller import DIRECTOR, director
from debussy.kernel.errors import DomainError, Kind, not_found
from debussy.kernel.extension import console_layers
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings
from debussy_usage import catalogue, events, wire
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
    (file,) = (tmp_path / "inst" / "r" / "extensions" / "usage").glob("*.jsonl")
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


def test_a_click_keeps_the_nearest_of_its_names_the_catalogue_holds_and_writes_no_other(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([("a.vue", '<nav data-test="sidebar"><div data-test="shell"/></nav>')])
    usage.record(
        batch(
            {**CLICK, "el": "nav-k3x9ab", "up": ["sidebar", "shell"]},
            {**CLICK, "el": "shell", "up": ["sidebar"]},
            {**CLICK, "el": "a-1", "up": ["b-2"]},
        )
    )
    assert lines_of(tmp_path) == [{**CLICK, "el": "sidebar"}, {**CLICK, "el": "shell"}, {**CLICK, "el": None}]
    with pytest.raises(ValidationError):
        batch({**CLICK, "up": ["a", "b", "c", "d", "e"]})


def test_a_rail_the_page_folds_is_told_apart():
    assert batch({**VISIT, "rail": "squeezed"}).events[0].rail == "squeezed"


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
    (file,) = (tmp_path / "inst" / "r" / "extensions" / "usage").glob("*.jsonl")
    return [json.loads(line) for line in file.read_text().splitlines()]


def test_blocks_outside_the_catalogue_are_dropped(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([("a.vue", '<BaseFold name="card-rail-cost"/><BaseFold name="card-rail-targets"/>')])
    usage.record(batch({**VISIT, "depth": 4, "blocks": {"card-rail-cost": 2500, "ornithorynque": 9000, "card-rail-targets": 0}}))
    assert lines_of(tmp_path)[0]["blocks"] == {"card-rail-cost": 2500, "card-rail-targets": 0}
    assert "ornithorynque" not in (tmp_path / "inst" / "r" / "extensions" / "usage").glob("*.jsonl").__next__().read_text()


def test_a_visit_of_before_without_depth_still_reads(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([])
    usage.record(batch(VISIT))
    assert lines_of(tmp_path) == [VISIT]


# --- T4: retention, « Effacer », the digest and « Analyser » ---


def days_folder(tmp_path):
    return tmp_path / "inst" / "r" / "extensions" / "usage"


def put(folder, day, *lines):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{day}.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))


def test_files_older_than_days_go_when_the_digest_is_read(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]\ndays = 7"))
    usage._catalogue = catalogue.catalogue([])
    usage.store.today = lambda: date(2026, 11, 22)
    put(days_folder(tmp_path), "2026-11-14", VISIT)  # 8 days ago: gone
    put(days_folder(tmp_path), "2026-11-15", VISIT)  # 7 days ago: kept
    put(days_folder(tmp_path), "2026-11-22", VISIT)
    (days_folder(tmp_path) / "notes.txt").write_text("not mine")
    view = usage.digest(7)
    assert sorted(f.name for f in days_folder(tmp_path).iterdir()) == ["2026-11-15.jsonl", "2026-11-22.jsonl", "notes.txt"]
    assert (view.days, view.kept, view.events) == (7, 7, 1)  # kept is not read: the window is today and the six days before
    assert view.since == "2026-11-15"
    usage.clear()
    assert usage.digest(7).since == ""


def test_only_the_last_n_days_are_read(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([])
    usage.store.today = lambda: date(2026, 11, 22)
    for day in ("2026-11-20", "2026-11-21", "2026-11-22"):
        put(days_folder(tmp_path), day, VISIT, VISIT)
    assert usage.digest(2).events == 4 and "2026-11-20" not in usage.digest(2).markdown


def test_a_day_without_a_file_is_still_a_day_of_the_window(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([])
    usage.store.today = lambda: date(2026, 11, 22)
    for day in ("2026-11-13", "2026-11-16", "2026-11-22"):  # three files over ten days
        put(days_folder(tmp_path), day, VISIT)
    view = usage.digest(7)
    assert view.events == 2 and "du 2026-11-16 au 2026-11-22" in view.markdown and "2026-11-13" not in view.markdown


def test_a_digest_over_the_kept_days_is_refused(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]\ndays = 7"))
    with pytest.raises(DomainError) as e:
        usage.digest(8)
    assert e.value.kind is Kind.INVALID


def test_clear_empties_the_folder_and_resets_the_day_s_count(tmp_path):
    usage = Usage.of(declaring(tmp_path / "inst", "[extensions.usage]"))
    usage._catalogue = catalogue.catalogue([])
    usage.store.cap = 2
    usage.record(batch(VISIT, VISIT, VISIT))  # capped
    assert CAPPED in next(days_folder(tmp_path).glob("*.jsonl")).read_text()
    usage.clear()
    assert list(days_folder(tmp_path).glob("*.jsonl")) == []
    usage.record(batch(VISIT, VISIT, VISIT))  # the count restarts: the cap is reached again, not at once
    assert len(lines_of(tmp_path)) == 3 and usage.digest(7).events == 2


class Boards:
    def __init__(self, known=("k3x9ab",)):
        self.known = known

    def get(self, key):
        if key not in self.known:
            raise not_found("BOARD", "pas de board")
        return SimpleNamespace(board=SimpleNamespace(id=key, name="Produit"))  # a BoardDetail


class Cards:
    def __init__(self):
        self.made = []

    def create(self, req, caller=DIRECTOR):
        if req.board != "k3x9ab":  # Card's own refusal of a board it does not know
            raise not_found("BOARD", "pas de board")
        self.made.append((req, caller))
        return SimpleNamespace(id=7)


def with_cards(tmp_path, toml):
    debussy = declaring(tmp_path / "inst", toml)
    debussy.cards, debussy.boards = Cards(), Boards()
    usage = Usage.of(debussy)
    usage._catalogue = catalogue.catalogue([])
    return usage, debussy.cards


def test_analyse_without_a_board_is_refused(tmp_path):
    usage, cards = with_cards(tmp_path, "[extensions.usage]")
    with pytest.raises(DomainError) as e:
        usage.analyse(7, "# x", DIRECTOR)
    assert e.value.kind is Kind.REFUSED and "board" in e.value.why and cards.made == []
    assert usage.digest(7).board == "" and "board" in usage.digest(7).why


def test_analyse_creates_a_card_with_these_exact_bytes(tmp_path):
    usage, cards = with_cards(tmp_path, '[extensions.usage]\nboard = "k3x9ab"')
    usage.store.today = lambda: date(2026, 11, 22)
    text = "# Usage\n\nL'aperçu, tel quel — é\n"
    assert usage.analyse(7, text, director("alice")) == 7
    ((req, caller),) = cards.made
    assert caller == director("alice") and req.board == "k3x9ab"
    assert req.title == "Analyse de l'usage de la console (7 jours)"
    assert "2026-11-16" in req.brief and "2026-11-22" in req.brief and "usage-7j.md" in req.brief
    (attached,) = req.files
    assert (attached.name, attached.data) == ("usage-7j.md", text.encode())
    view = usage.digest(7)
    assert (view.board, view.why) == ("Produit", "")


def test_a_board_that_is_unknown_says_why_before_the_click(tmp_path):
    usage, cards = with_cards(tmp_path, '[extensions.usage]\nboard = "zzzzzz"')
    view = usage.digest(7)
    assert view.board == "" and "zzzzzz" in view.why
    with pytest.raises(DomainError) as e:
        usage.analyse(7, "# x", DIRECTOR)
    assert e.value.kind is Kind.NOT_FOUND and cards.made == []


@pytest.mark.proves("446:C2")
def test_the_old_folder_is_taken_over_once_at_wire_and_kept_when_the_new_one_exists(tmp_path):
    debussy = declaring(tmp_path / "inst", "[extensions.usage]")
    runtime = debussy.settings.runtime
    (runtime / "usage").mkdir(parents=True)
    (runtime / "usage" / "2026-11-22.jsonl").write_text("{}\n")
    wire(debussy)
    assert (runtime / "extensions" / "usage" / "2026-11-22.jsonl").read_text() == "{}\n"
    assert not (runtime / "usage").exists()
    (runtime / "usage").mkdir()  # an old one comes back while the new exists: the new is kept, the old left
    wire(debussy)
    assert (runtime / "usage").is_dir()
