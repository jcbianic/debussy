"""The contract a framing promises, checked at its deposit on a card (ADR 0072, amendment of card 308): the card's type decides, by
the declaration its board gives, whether the framing is checked. A refusal writes nothing. Through `Cards`, on an in-memory ledger."""

import pytest

from conftest import seen_of
from debussy.card import Change, Decide, NewCard
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"

[[types.artifacts]]
id = "build-plan"
label = "Plan"
plan = true

[[types]]
id = "quick"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"

[[types.artifacts]]
id = "build-plan"
label = "Plan"

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")
GOOD = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: capture, structure] deux\n"
BAD = "# Cadrage\n\n## Critères d'acceptation\n\n- [C1: test] un\n- sans repère\n"


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self", type="work"))
    world.cards.create(NewCard(title="Le rapide", board="self", type="quick"))
    return world


def file(tmp_path, text):
    f = tmp_path / "cadrage.md"
    f.write_text(text)
    return f


def test_a_framing_whose_type_declares_a_contract_is_refused_with_the_line_and_nothing_is_written(card, tmp_path):
    before = card.cards.get("1")
    with pytest.raises(DomainError) as e:
        card.cards.deposits.deposit("1", "framing", [file(tmp_path, BAD)], HANDLER)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONTRACT")
    assert "ligne 6" in e.value.why
    after = card.cards.get("1")
    assert after.artifacts == before.artifacts == []
    assert after.journal == before.journal  # no line of the journal
    assert not [f for f in card.media.rglob("*") if f.is_file()]  # nothing in the media


def test_a_framing_whose_type_declares_a_contract_is_deposited_when_well_formed(card, tmp_path):
    assert card.cards.deposits.deposit("1", "framing", [file(tmp_path, GOOD)], HANDLER)


def test_a_framing_whose_type_declares_none_is_not_checked(card, tmp_path):
    assert card.cards.deposits.deposit("2", "framing", [file(tmp_path, BAD)], DIRECTOR)


# ------------------------------------------------------------------------------------------------------------ the grid, read back

THREE = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: capture, structure] deux\n- [C5: structure, test, capture] cinq\n"
ONE = "## Critères d'acceptation\n\n- [C9: test] neuf\n"


def test_there_is_no_contract_before_the_framing(card):
    assert card.cards.get("1").contract is None


def test_the_grid_has_a_row_per_criterion_in_file_order_with_its_promised_cells_only(card, tmp_path):
    card.cards.deposits.deposit("1", "framing", [file(tmp_path, THREE)], HANDLER)
    view = card.cards.get("1").contract
    assert view.type == "framing"
    assert [(r.id, r.text) for r in view.rows] == [("C1", "un"), ("C2", "deux"), ("C5", "cinq")]
    assert [[c.proof for c in r.cells] for r in view.rows] == [["test"], ["capture", "structure"], ["test", "capture", "structure"]]
    assert {c.state for r in view.rows for c in r.cells} == {"promised"}


def test_the_last_framing_makes_the_grid(card, tmp_path):
    card.cards.deposits.deposit("1", "framing", [file(tmp_path, THREE)], HANDLER)
    card.cards.deposits.deposit("1", "framing", [file(tmp_path, ONE)], HANDLER)
    assert [r.id for r in card.cards.get("1").contract.rows] == ["C9"]


def test_a_card_whose_type_declares_no_contract_has_no_grid_even_with_markers(card, tmp_path):
    card.cards.deposits.deposit("2", "framing", [file(tmp_path, THREE)], DIRECTOR)
    assert card.cards.get("2").contract is None


def test_a_framing_deposited_before_the_contract_has_no_grid(card, tmp_path):
    card.cards.deposits.deposit("2", "framing", [file(tmp_path, THREE)], DIRECTOR)  # a type that declares none: nothing read
    card.cards.set("2", Change.to_type("work"))
    assert card.cards.get("2").contract is None


def test_the_count_is_the_criteria_and_the_promised_proofs(card, tmp_path):
    card.cards.deposits.deposit("1", "framing", [file(tmp_path, THREE)], HANDLER)
    view = card.cards.get("1").contract
    assert (view.criteria, view.promised) == (3, 6)


# ------------------------------------------------------------------------------------ the plan's block, crossed with the framing (311:C11)

FRAMED = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: capture, structure] deux\n"
FENCE = "```"


def plan(*tickets, tail=""):
    body = "\n".join(tickets)
    return f"# Plan\n\n{FENCE}toml contract\n{body}\n{FENCE}\n{tail}"


def ticket(id, criteria, **more):
    keys = "".join(f"{k} = {v!r}\n".replace("'", '"') for k, v in more.items())
    return f'[[tickets]]\nid = "{id}"\ncriteria = {list(criteria)!r}\n{keys}'.replace("'", '"')


def planned(tmp_path, text):
    f = tmp_path / "plan.md"
    f.write_text(text)
    return f


@pytest.fixture
def framed(card, tmp_path):
    card.cards.deposits.deposit("1", "framing", [file(tmp_path, FRAMED)], HANDLER)
    return card


def refused_plan(world, tmp_path, text, id="1"):
    with pytest.raises(DomainError) as e:
        world.cards.deposits.deposit(id, "build-plan", [planned(tmp_path, text)], HANDLER)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONTRACT")
    return e.value.why


def test_a_plan_without_a_contract_block_is_refused(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, "# Plan\n\nRien.\n")
    assert "toml contract" in why and "C1, C2" in why


def test_a_plan_citing_an_unknown_criterion_is_refused_naming_it(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"]), ticket("T2", ["C9"])))
    assert "T2 cite C9" in why and "C1, C2" in why


def test_a_criterion_no_ticket_carries_is_refused_naming_it(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, plan(ticket("T1", ["C1"])))
    assert "C2 n'est porté par aucun ticket" in why


def test_a_plan_that_drops_a_promised_structure_is_refused_naming_the_criterion_and_its_tickets(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, plan(ticket("T1", ["C1", "C2"]), ticket("T2", ["C2"])))
    assert "C2 promet `structure`" in why and "(T1, T2)" in why


def test_a_plan_that_keeps_every_criterion_and_structure_is_deposited(framed, tmp_path):  # 311:C11
    assert framed.cards.deposits.deposit("1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"])))], HANDLER)


def test_a_plan_on_a_type_that_declares_no_contract_is_not_checked(card, tmp_path):  # 311:C11
    card.cards.deposits.deposit("2", "framing", [file(tmp_path, FRAMED)], DIRECTOR)
    assert card.cards.deposits.deposit("2", "build-plan", [planned(tmp_path, "# Plan\n\nRien.\n")], DIRECTOR)


def test_a_plan_may_add_a_structure_the_framing_did_not_promise(framed, tmp_path):  # 311:C11
    assert framed.cards.deposits.deposit(
        "1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"], edges=["+card→artifact"])))], HANDLER
    )


def test_a_plan_is_not_checked_when_the_framing_promises_nothing(card, tmp_path):  # 311:C11
    assert card.cards.deposits.deposit("1", "build-plan", [planned(tmp_path, "# Plan\n\nRien.\n")], HANDLER)


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (f"{FENCE}toml contract\n[[tickets]\n{FENCE}\n", "TOML"),
        (plan(ticket("T1", ["C1", "C2"], bricks=["card"]), ticket("T1", ["C1"])), "T1 : `id` est déjà celui d'un autre ticket"),
        (plan(ticket("T1", ["C1", "C2"], bricks=["card"], tests=["x"])), "T1 : la clé « tests » n'existe pas"),
        (plan(ticket("T1", ["C1", "C2"], edges=["card->x"])), "T1 : l'arête « card->x » s'écrit"),
        (plan(ticket("T1", ["C1", "c2"], bricks=["card"])), "T1 : « c2 » n'est pas un critère"),
        (plan(ticket("T1", ["C1", "C2"], bricks=["card"]), tail=plan(ticket("T2", ["C1"]))), "2 blocs"),
    ],
)
def test_a_malformed_block_is_refused_with_its_ticket(framed, tmp_path, text, said):  # 311:C11
    assert said in refused_plan(framed, tmp_path, text)


def test_a_refused_plan_leaves_no_line_and_no_file(framed, tmp_path):  # 311:C11
    before, files = framed.cards.get("1"), sorted(f for f in framed.media.rglob("*") if f.is_file())
    refused_plan(framed, tmp_path, plan(ticket("T1", ["C1"])))
    after = framed.cards.get("1")
    assert after.journal == before.journal and after.artifacts == before.artifacts
    assert sorted(f for f in framed.media.rglob("*") if f.is_file()) == files


# ------------------------------------------------------------------------------------ the ticket column and the promise's size (311:C12)


def test_the_grid_gains_the_ticket_column_once_the_plan_is_deposited(framed, tmp_path):  # 311:C12
    assert [r.tickets for r in framed.cards.get("1").contract.rows] == [[], []]
    framed.cards.deposits.deposit(
        "1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"]), ticket("T2", ["C2"])))], HANDLER
    )
    view = framed.cards.get("1").contract
    assert [r.tickets for r in view.rows] == [["T1"], ["T1", "T2"]]
    assert view.tickets == 2


def test_a_criterion_framed_after_the_plan_has_no_ticket_and_nothing_is_refused(framed, tmp_path):  # 311:C12
    framed.cards.deposits.deposit("1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"])))], HANDLER)
    later = FRAMED + "- [C3: test] trois\n"
    framed.cards.deposits.deposit("1", "framing", [file(tmp_path, later)], HANDLER)
    assert [r.tickets for r in framed.cards.get("1").contract.rows] == [["T1"], ["T1"], []]


def test_the_promise_is_counted_once_per_brick_edge_and_interface(framed, tmp_path):  # 311:C12
    text = plan(
        ticket("T1", ["C1", "C2"], bricks=["card", "board"], edges=["+card→board"], interfaces=["+card:Cards.contract"]),
        ticket("T2", ["C2"], bricks=["card"], edges=["+card→board"], interfaces=["+card:Cards.contract", "-board:Old"]),
    )
    framed.cards.deposits.deposit("1", "build-plan", [planned(tmp_path, text)], HANDLER)
    p = framed.cards.get("1").contract.promise
    assert (p.bricks, p.edges, p.interfaces) == (2, 1, 2)


def test_a_grid_before_any_plan_has_no_promise_size(framed):  # 311:C12
    assert framed.cards.get("1").contract.promise is None


# ------------------------------------------------------------------------------ the Structure cells and the outside row, measured (311:C12, C13)

WORDS = ms.Structure(
    unmeasured={"console": "console"},
    bricks={"card": ("journal.py", "measure.py"), "schema": ("lock.py",)},
    edges=ms.Moved(added=(("card", "artifact"), ("cli", "card")), removed=(("card", "queue"),)),
    names=ms.Moved(added=(("card", "Cards.contract"), ("card", "Cards.extra")), removed=()),
)


def measured(world, structure, owner=1):
    zeros = dict.fromkeys(ms.KINDS, 0)
    m = ms.Measure(commit="abc", dirty=False, base="main", files=(), lines=zeros, added=zeros, removed=zeros, structure=structure)
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(j.measured(owner, "2026-12-02T10:00:00Z", HANDLER, m, "framing"))


def promising(world, tmp_path, **promise):
    world.cards.deposits.deposit("1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], **promise)))], HANDLER)


def structure_cell(world):
    return next(c for c in world.cards.get("1").contract.rows[1].cells if c.proof == "structure")


def test_a_promised_structure_found_by_the_measure_is_verified(framed, tmp_path):  # 311:C12
    promising(framed, tmp_path, bricks=["card"], edges=["+card→artifact", "-card→queue"], interfaces=["+card:Cards.contract"])
    assert structure_cell(framed).state == "promised"  # no measure yet
    measured(framed, WORDS)
    cell = structure_cell(framed)
    assert (cell.state, cell.missing) == ("verified", [])
    assert cell.found == ["card", "+card→artifact", "-card→queue", "+card:Cards.contract"]


def test_a_promised_structure_missing_at_validation_is_unproven(framed, tmp_path):  # 311:C12
    promising(framed, tmp_path, bricks=["card"], edges=["+card→board"])
    measured(framed, WORDS)
    before = structure_cell(framed)
    assert (before.state, before.found, before.missing) == ("promised", ["card"], ["+card→board"])
    framed.cards.set("1", Change.to_state("done"))  # the board's end: the card is at its validation
    after = structure_cell(framed)
    assert (after.state, after.missing) == ("unproven", ["+card→board"])


GATED = """
[board]
name = "Gated"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"

[[types.artifacts]]
id = "build-plan"
label = "Plan"
plan = true

[[types.artifacts]]
id = "demo"
label = "Démo"

[[types.decisions]]
id = "plan"
on = ["build-plan"]
options = [{ id = "go", label = "Go", green = true }]

[[types.decisions]]
id = "validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
from = ["framing"]
when = { decision = "plan" }

[[states]]
id = "done"
from = ["framing", "build"]
end = "success"
when = { decision = "validation" }
"""


@pytest.fixture
def gated(world, tmp_path):
    world.define("gated", GATED)
    world.cards.create(NewCard(title="Le tri", board="gated", type="work"))
    world.cards.deposits.deposit("1", "framing", [file(tmp_path, FRAMED)], HANDLER)
    promising(world, tmp_path, bricks=["card"], edges=["+card→board"])
    measured(world, WORDS)
    return world


def test_a_missing_promise_is_not_unproven_while_only_the_plan_awaits_a_go(gated):  # 311:C12
    assert gated.cards.get("1").awaited  # the Director's go on the plan is waiting
    assert (structure_cell(gated).state, structure_cell(gated).missing) == ("promised", ["+card→board"])


def test_a_missing_promise_is_unproven_once_the_validation_itself_awaits(gated, tmp_path):  # 311:C12
    demo = tmp_path / "demo.md"
    demo.write_text("# Démo\n")
    gated.cards.deposits.deposit("1", "demo", [demo], HANDLER)
    assert structure_cell(gated).state == "unproven"


LANDED = """
[board]
name = "Landed"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"

[[types.artifacts]]
id = "build-plan"
label = "Plan"
plan = true

[[types.artifacts]]
id = "demo"
label = "Démo"

[[types.decisions]]
id = "accept"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }]

[[states]]
id = "framing"

[[states]]
id = "landing"
from = ["framing"]
when = { decision = "accept" }

[[states]]
id = "done"
from = ["landing"]
end = "success"
"""


@pytest.fixture
def landed(world, tmp_path):
    world.define("landed", LANDED)
    world.cards.create(NewCard(title="Le tri", board="landed", type="work"))
    world.cards.deposits.deposit("1", "framing", [file(tmp_path, FRAMED)], HANDLER)
    promising(world, tmp_path, bricks=["card"], edges=["+card→board"])
    measured(world, WORDS)
    return world


def test_a_missing_promise_stays_unproven_after_the_go_whatever_the_decision_is_called(landed, tmp_path):  # 311:C12
    demo = tmp_path / "demo.md"
    demo.write_text("# Démo\n")
    landed.cards.deposits.deposit("1", "demo", [demo], HANDLER)
    assert structure_cell(landed).state == "unproven"  # the validation (here `accept`) awaits
    landed.cards.write("1", Decide(seen=seen_of(landed.cards, "1"), decision="accept", option="ok"), DIRECTOR)
    landed.cards.set("1", Change.to_state("landing"), DIRECTOR)  # the Go is given: the card lands, not at an end
    assert structure_cell(landed).state == "unproven"


def test_the_view_counts_the_structure_cells_by_state_only_once_something_is_judged(framed, tmp_path):  # 311:C12
    promising(framed, tmp_path, bricks=["card"], edges=["+card→board"])
    assert framed.cards.get("1").contract.structure == {}  # nothing measured: all promised, no count
    measured(framed, WORDS)
    assert framed.cards.get("1").contract.structure == {}  # measured, something missing, not at validation: still all promised
    framed.cards.set("1", Change.to_state("done"))
    assert framed.cards.get("1").contract.structure == {"unproven": 2}


def test_the_view_counts_what_the_measure_verified(framed, tmp_path):  # 311:C12
    promising(framed, tmp_path, bricks=["card"])
    measured(framed, WORDS)
    assert framed.cards.get("1").contract.structure == {"verified": 2}


def test_a_structure_the_plan_adds_to_a_criterion_is_judged_and_counted_in_its_row(framed, tmp_path):  # 311:C12
    framed.cards.deposits.deposit(
        "1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"], edges=["+card→board"])))], HANDLER
    )
    measured(framed, WORDS)
    view = framed.cards.get("1").contract
    cell = next(c for c in view.rows[0].cells if c.proof == "structure")  # C1 promised `test` only
    assert (cell.state, cell.found, cell.missing) == ("promised", ["card"], ["+card→board"])
    assert view.promised == 4  # C1: test + structure, C2: capture + structure


def test_a_brick_named_by_a_ticket_without_structure_is_not_left_unjudged(framed, tmp_path):  # 311:C12
    framed.cards.deposits.deposit(
        "1",
        "build-plan",
        [planned(tmp_path, plan(ticket("T1", ["C1"], bricks=["schema"]), ticket("T2", ["C2"], bricks=["card"])))],
        HANDLER,
    )
    measured(framed, WORDS)
    row = framed.cards.get("1").contract.rows[0]
    assert [c.proof for c in row.cells] == ["test", "structure"]
    assert structure_cell(framed).state == "verified"


def test_structure_done_outside_the_plan_goes_to_the_outside_row_by_brick_and_edge(framed, tmp_path):  # 311:C12
    promising(framed, tmp_path, bricks=["card"], edges=["+card→artifact"], interfaces=["+card:Cards.contract"])
    measured(framed, WORDS)
    out = framed.cards.get("1").contract.outside
    assert [(o.kind, o.name, o.files, o.names) for o in out] == [
        ("brick", "card", 0, ["+card:Cards.extra"]),
        ("brick", "schema", 1, []),
        ("edge", "-card→queue", 0, []),
        ("edge", "+cli→card", 0, []),
    ]
    assert "journal.py" not in framed.cards.get("1").contract.model_dump_json()


def test_a_measure_without_structure_reads_unmeasured(framed, tmp_path):  # 311:C12
    promising(framed, tmp_path, bricks=["card"])
    measured(framed, None)
    cell = structure_cell(framed)
    assert (cell.state, cell.why) == ("unmeasured", "")
    assert framed.cards.get("1").contract.outside == []


def test_a_promise_on_the_console_reads_unmeasured_console(framed, tmp_path):  # 311:C12
    promising(framed, tmp_path, bricks=["console"])
    measured(framed, WORDS)
    cell = structure_cell(framed)
    assert (cell.state, cell.why) == ("unmeasured", "console")
    framed.cards.set("1", Change.to_state("done"))
    assert structure_cell(framed).state == "unmeasured"  # never « sans preuve »: nothing could be said
    assert all(o.name != "console" for o in framed.cards.get("1").contract.outside)


def test_a_promise_written_in_the_measure_s_words_is_kept(framed, tmp_path):  # 311:C12
    assert WORDS.edges and WORDS.names and WORDS.bricks
    (a, b), (c, d), (e, name) = WORDS.edges.added[0], WORDS.edges.removed[0], WORDS.names.added[0]
    promising(framed, tmp_path, bricks=list(WORDS.bricks), edges=[f"+{a}→{b}", f"-{c}→{d}"], interfaces=[f"+{e}:{name}"])
    measured(framed, ms.read_structure(ms.structure_data(WORDS)))
    assert structure_cell(framed).state == "verified"


def test_a_card_s_contract_is_read_back_from_a_reopened_ledger(
    tmp_path,
):  # 311:C13 (the reading only: that `schema.lock` stays untouched is the diff's, not this test's)
    from conftest import World  # the same migrations, a new process

    folder, at = tmp_path / "boards", tmp_path / "runtime" / "debussy.sqlite"
    first = World(folder=folder, ledger_at=at)
    first.define("self", BOARD)
    first.cards.create(NewCard(title="Le tri", board="self", type="work"))
    first.cards.deposits.deposit("1", "framing", [file(tmp_path, FRAMED)], HANDLER)
    promising(first, tmp_path, bricks=["card"])
    measured(first, WORDS)
    kept = first.cards.get("1").contract
    assert kept is not None
    first.close()
    second = World(folder=folder, ledger_at=at)
    try:
        assert second.cards.get("1").contract == kept
        assert kept.rows[1].cells[1].state == "verified"
    finally:
        second.close()


@pytest.mark.proves("309:C4")
def test_a_plan_that_says_a_criterion_holds_changes_no_box(framed, tmp_path):
    before = framed.cards.get("1").contract.rows
    claim = "- C1 tenu, vérifié par test_x\n- C2 vérifié\n"
    framed.cards.deposits.deposit(
        "1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"]), tail=claim))], HANDLER
    )
    after = framed.cards.get("1").contract.rows
    assert [[c.model_dump() for c in r.cells if c.proof != "structure"] for r in after] == [
        [c.model_dump() for c in r.cells if c.proof != "structure"] for r in before
    ]
    assert {c.state for r in after for c in r.cells} == {"promised"}
