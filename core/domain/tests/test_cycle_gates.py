"""The gates of a card (`CycleRules.gates`): for each state ahead of it, whether its entry is open or who holds it and what is missing."""

from dataclasses import replace

import pytest

from debussy.board import grammar
from debussy.cycle import Child, Cycles, Facts
from debussy.kernel.errors import DomainError

# A board with decisions: a card is framed, a decision on its framing lets it be built, a demo and its validation deliver it.
GATED = """
[board]
name = "Auto"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [
  { id = "go", label = "Go", green = true },
  { id = "revise", label = "Réviser le cadrage", note = true },
]

[[types.decisions]]
id = "validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
from = ["framing", "review"]
when = { decision = "framing" }

[[states]]
id = "review"
from = ["build"]
when = [{ artifact = "demo" }]

[[states]]
id = "delivered"
from = ["review"]
when = { decision = "validation" }

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"

[[types.journal]]
id = "phase"

[[types]]
id = "fix"
label = "Correction"
"""

KIDS = GATED.replace('when = { decision = "validation" }', 'when = [{ decision = "validation" }, { children = "ended" }]')
FRAMED = GATED.replace(
    'from = ["framing", "review"]\nwhen = { decision = "framing" }',
    'from = ["framing", "review"]\nwhen = [{ decision = "framing" }, { children = { decision = "framing" } }]',
)
UNSAID = GATED.replace(
    '[[types.artifacts]]\nid = "demo"\nlabel = "La démo"',
    '[[types.artifacts]]\nid = "demo"\nlabel = "La démo"\ndescription = "Ce que le Directeur verra."',
)


def rules(text=GATED):
    return Cycles.of(grammar.parse(text).cards).cards


def held(facts, text=GATED):
    return {g.state: g for g in rules(text).gates(facts)}


def test_a_gate_whose_conditions_all_hold_is_open_and_the_card_s_own_state_is_not_listed():
    gates = held(Facts("framing", {"framing": 2}, {"framing": ("go", 3)}))
    assert "framing" not in gates
    assert gates["build"].open and gates["build"].holds == []
    assert gates["build"].label == "build"


def test_a_state_its_from_excludes_is_not_ahead():
    assert [g.state for g in rules().gates(Facts("framing"))] == ["build"]


def test_a_missing_artifact_makes_the_handler_hold_the_gate_with_the_brief_of_its_type():
    gates = held(Facts("build"), UNSAID)
    (hold,) = gates["review"].holds
    assert (hold.who, hold.what) == ("handler", "un artefact « La démo »")
    assert hold.briefs == ["« La démo » : Ce que le Directeur verra."]


def test_a_decision_awaited_makes_the_director_hold_the_gate_and_names_it():
    gates = held(Facts("framing", {"framing": 2}))
    (hold,) = gates["build"].holds
    assert (hold.who, hold.what) == ("director", "verdict « Verdict de cadrage »")


def test_pieces_older_than_the_answers_make_the_handler_hold_the_gate_again():
    facts = Facts("framing", {"framing": 2}, interactive_at=5)
    (hold,) = held(facts)["build"].holds
    assert (hold.who, hold.what) == ("handler", "redéposer « Le cadrage » (antérieur aux réponses)")


def test_a_decision_whose_pieces_are_absent_makes_the_handler_hold_the_gate():
    (hold,) = held(Facts("framing"))["build"].holds
    assert (hold.who, hold.what) == ("handler", "déposer « Le cadrage »")


def test_an_interactive_deposit_without_answer_makes_the_director_hold_the_gate():
    facts = Facts("framing", {"framing": 2}, unresolved=("framing",))
    (hold,) = held(facts)["build"].holds
    assert hold.who == "director" and hold.what.startswith("réponses")


def test_a_verdict_taken_and_not_green_hands_the_gate_to_the_handler_with_the_option():
    facts = Facts("framing", {"framing": 2}, {"framing": ("revise", 3)})
    (hold,) = held(facts)["build"].holds
    assert (hold.who, hold.what) == ("handler", "verdict « Verdict de cadrage » : Réviser le cadrage")


@pytest.mark.proves("461:C4")
def test_a_verdict_not_green_is_awaited_again_after_a_state_line_and_a_green_one_is_not():
    def awaited(option, moved):
        facts = Facts("framing", {"framing": 2}, {"framing": (option, 3)}, moved=moved)
        return [x.id for x in rules().awaited(facts)]

    assert awaited("revise", 4) == ["framing"]
    assert awaited("revise", 2) == []
    assert awaited("go", 4) == []


def test_sub_cards_at_work_hold_the_gate_and_are_numbered():
    facts = Facts("review", {"demo": 4}, {"validation": ("ok", 5)}, children=(Child(12, ""), Child(14, ""), Child(15, "success")))
    (hold,) = held(facts, KIDS)["delivered"].holds
    assert (hold.who, hold.what) == ("children", "sous-cartes en cours : 12, 14")


def test_sub_cards_without_the_decision_hold_the_gate_and_are_numbered():
    facts = Facts(
        "framing",
        {"framing": 2},
        {"framing": ("go", 3)},
        children=(Child(12, "", ("framing",)), Child(14, "", ()), Child(15, "success", ("framing",))),
    )
    (hold,) = held(facts, FRAMED)["build"].holds
    assert (hold.who, hold.what) == ("children", "sous-cartes sans « Verdict de cadrage » vert : 12")


def test_a_mother_without_her_own_go_keeps_the_gate_shut_though_her_sub_cards_are_framed():
    facts = Facts("framing", {"framing": 2}, children=(Child(12, "", ()),))
    (hold,) = held(facts, FRAMED)["build"].holds
    assert hold.who == "director"


def test_a_mother_whose_gate_reads_her_sub_cards_awaits_no_verdict_for_it():
    go = Facts("framing", {"framing": 2}, {"framing": ("go", 3)}, children=(Child(12, "", ("framing",)),))
    plain, kids = rules(), rules(FRAMED)
    assert [x.id for x in kids.awaited(go)] == [x.id for x in plain.awaited(go)]
    assert kids.course(go) == plain.course(go)


def test_a_gate_may_be_held_by_two_hands():
    facts = Facts("review", {"demo": 4}, children=(Child(12, ""),))
    assert [h.who for h in held(facts, KIDS)["delivered"].holds] == ["director", "children"]


def test_a_demand_of_the_director_makes_the_handler_hold_the_gate_for_the_artifacts_still_missing():
    from debussy.cycle import model as c

    text = GATED.replace('from = ["build"]\nwhen = [{ artifact = "demo" }]', 'from = ["build"]\ndemandable = ["demo"]')
    facts = Facts("build", {"demo": 4}, demands={"review": c.Demand(place=5, required=("demo",))})
    (hold,) = held(facts, text)["review"].holds
    assert (hold.who, hold.what) == ("handler", "les artefacts demandés : « La démo »")


def test_a_stray_sees_the_gates_of_its_whole_path():
    assert [g.state for g in rules().gates(Facts("gone"))] == ["framing", "build", "review", "delivered"]


FACTS = [
    Facts("framing"),
    Facts("framing", {"framing": 2}),
    Facts("framing", {"framing": 2}, {"framing": ("go", 3)}),
    Facts("framing", {"framing": 2}, {"framing": ("revise", 3)}),
    Facts("framing", {"framing": 2}, interactive_at=5),
    Facts("build", {"framing": 2}, {"framing": ("go", 3)}),
    Facts("build", {"framing": 2, "demo": 4}, {"framing": ("go", 3)}),
    Facts("review", {"demo": 4}),
    Facts("review", {"demo": 4}, {"validation": ("ok", 5)}),
    Facts("review", {"demo": 4}, {"validation": ("fix", 5)}),
    Facts("gone"),
    Facts("delivered", {"demo": 4}),
    Facts("framing", {"framing": 2}, {"framing": ("go", 3)}, children=(Child(12, "", ("framing",)),)),
    Facts("framing", {"framing": 2}, {"framing": ("go", 3)}, children=(Child(12, "", ()), Child(13, "failure", ("framing",)))),
    Facts("framing", {"framing": 2}, children=(Child(12, "", ()),)),
]


@pytest.mark.parametrize("facts", FACTS)
@pytest.mark.parametrize("text", [GATED, KIDS, FRAMED])
def test_a_gate_is_open_exactly_when_the_board_admits_the_entry(facts, text):
    cycle = grammar.parse(text).cards
    gates = {g.state: g for g in Cycles.of(cycle).cards.gates(facts)}
    for s in cycle.states:
        if s.id == facts.state:
            assert s.id not in gates
            continue
        try:
            cycle.admit(facts, s.id)
            admitted = True
        except DomainError as e:
            admitted = False
            absent = e.code in ("PATH", "FROM")
        if s.id in gates:
            assert gates[s.id].open == admitted
        else:
            assert not admitted and absent


BOTH = FRAMED.replace(
    'from = ["review"]\nwhen = { decision = "validation" }',
    'from = ["framing", "review"]\nwhen = [{ decision = "validation" }, { children = "ended" }]',
)


def test_reunion_lists_only_the_open_gates_that_read_the_sub_cards():
    cycle = rules(BOTH)
    ended = Child(12, "success", ("framing",))
    both = Facts("framing", {"framing": 2}, {"framing": ("go", 3), "validation": ("ok", 4)}, children=(ended,))
    assert [(g[0], g[1]) for g in cycle.reunion(both)] == [("build", "build"), ("delivered", "delivered")]
    assert cycle.reunion(both)[0][2] == "toutes ses sous-cartes avec une décision verte « Verdict de cadrage »"
    assert cycle.reunion(both)[1][2] == "toutes ses sous-cartes terminées"
    working = replace(both, children=(Child(12, "", ("framing",)),))
    assert cycle.reunion(working) == []
    plain = Facts("build", {"framing": 2, "demo": 4}, {"framing": ("go", 3)}, children=(ended,))
    assert "review" in [g.state for g in cycle.gates(plain) if g.open] and cycle.reunion(plain) == []


# A gate read without a card (`Cycle.entry`): what each condition of a state's entry is, as the file writes it, and whose hand it is.
def entry(state, text=GATED):
    return [(n.kind, n.label, n.hand) for n in grammar.parse(text).cards.entry(state)]


def test_a_gate_without_a_card_gives_each_condition_its_kind_label_and_hand():
    assert entry("review") == [("artifact", "La démo", "handler")]
    assert [n[0] for n in entry("delivered")] == ["decision"]
    kids = [n.kind for n in grammar.parse(KIDS).cards.entry("delivered")]
    assert kids == ["decision", "children"]
    assert grammar.parse(KIDS).cards.entry("delivered")[1].hand == "children"
    assert entry("framing") == []


def test_a_verdict_without_a_card_is_the_director_s_even_with_no_piece_deposited():
    # With no piece deposited, a card's gate is the handler's to open (`_hold`); with no card, the verdict is still the Director's.
    assert entry("build") == [("decision", "Verdict de cadrage", "director")]
    assert held(Facts("framing"))["build"].holds[0].who == "handler"


def test_the_hand_of_a_gate_without_a_card_is_the_one_hold_gives_a_card_awaited():
    awaited = held(Facts("framing", {"framing": 2}))["build"].holds[0].who
    assert awaited == entry("build")[0][2] == "director"


DEMANDING = GATED.replace(
    '[[states]]\nid = "review"\nfrom = ["build"]\nwhen = [{ artifact = "demo" }]',
    '[[states]]\nid = "review"\nfrom = ["build"]\ndemandable = ["demo"]\nwhen = [{ artifact = "demo" }, { demanded = true }]',
)


def test_a_demanded_condition_is_the_handler_s_and_names_the_types_the_director_may_demand():
    (_, demanded) = grammar.parse(DEMANDING).cards.entry("review")
    assert (demanded.kind, demanded.hand, demanded.demandable) == ("demanded", "handler", ("La démo",))


def test_a_gate_without_a_card_tells_the_form_of_the_artifact_it_takes_and_of_those_that_may_be_demanded():
    shaped = DEMANDING.replace('id = "demo"\nlabel = "La démo"', 'id = "demo"\nlabel = "La démo"\nform = "captures"')
    (artifact, demanded) = grammar.parse(shaped).cards.entry("review")
    assert (artifact.form, demanded.forms) == ("captures", ("captures",))
    assert grammar.parse(shaped).cards.entry("build")[0].form == ""


def test_a_gate_without_a_card_names_the_ids_the_file_writes_and_what_a_decision_judges_and_offers():
    (decision,) = grammar.parse(GATED).cards.entry("build")
    assert (decision.id, decision.judges) == ("framing", ("Le cadrage",))
    assert decision.options == (("Go", True), ("Réviser le cadrage", False))
    (artifact, demanded) = grammar.parse(DEMANDING).cards.entry("review")
    assert (artifact.id, demanded.ids) == ("demo", ("demo",))


# The verdicts of a type's path (`Cycle.verdicts`): where the Director's verdict opens a state, and whether a gate only asks again the verdict an earlier one asked.
ASKED_AGAIN = GATED.replace(
    '[[states]]\nid = "review"\nfrom = ["build"]',
    '[[states]]\nid = "again"\nfrom = ["build"]\nwhen = { decision = "framing" }\n\n[[states]]\nid = "review"\nfrom = ["again"]',
)


def verdicts(text, type_id="idea"):
    c = grammar.parse(text).cards
    t = c.type(type_id)
    assert t is not None
    return [(v.state, v.decision, v.same_as) for v in c.verdicts(t)]


def test_a_verdict_asked_again_on_every_way_is_the_same_as_the_first():
    assert verdicts(ASKED_AGAIN) == [("build", "framing", ""), ("again", "framing", "build"), ("delivered", "validation", "")]


def test_a_gate_with_a_single_verdict_carries_the_mark_and_a_type_without_a_decision_has_none():
    assert verdicts(GATED) == [("build", "framing", ""), ("delivered", "validation", "")]
    assert verdicts(GATED, "fix") == []


def test_a_gate_reached_without_crossing_the_first_carries_the_mark():
    c = grammar.parse(ASKED_AGAIN).cards
    from_start = ASKED_AGAIN.replace('id = "again"\nfrom = ["build"]', 'id = "again"\nfrom = ["framing", "build"]')
    assert verdicts(from_start) == [("build", "framing", ""), ("again", "framing", ""), ("delivered", "validation", "")]
    fix = c.type("fix")
    assert fix is not None and c.verdicts(fix) == ()


# Where a card of a type may be born (`CardTypeView.births`): each state of its path that is not an end, and what a card born there still owes
# that the states it skips would have given it.
ENDING = GATED.replace('id = "delivered"\n', 'id = "delivered"\nend = "success"\n').replace(
    'id = "framing"\n\n[[states]]\nid = "build"', 'id = "framing"\nlabel = "Cadrage"\n\n[[states]]\nid = "build"\nlabel = "Implémentation"'
)


def births(text=ENDING, type_id="idea"):
    return {b.state: [(o.decision, o.label, o.gate, o.gate_label) for o in b.owes] for b in rules(text).type(type_id).births}


@pytest.mark.proves("473:C9")
def test_a_card_born_past_a_verdict_still_owes_it_for_the_state_it_would_come_back_to():
    assert births()["review"] == [("framing", "Verdict de cadrage", "build", "Implémentation")]


@pytest.mark.proves("473:C9")
def test_a_card_born_where_its_type_is_born_or_before_any_verdict_owes_nothing_and_an_end_is_not_a_birth():
    assert births() == {"framing": [], "build": [], "review": [("framing", "Verdict de cadrage", "build", "Implémentation")]}


# The gates that ask an artifact (`ArtifactTypeView.gates`) and its rank in the file (`index`), on a board whose artifacts have no `group`
# (so `staged` reorders them): a deposit asks it, a decision taken on it asks it, a demandable asks it; none: nothing does.
ASKED = """
[board]
name = "Work"

[[types]]
id = "work"
label = "Travail"

[[types.artifacts]]
id = "questions"
label = "Questions"

[[types.artifacts]]
id = "demo"
label = "Avant / Après"
optional = true

[[types.artifacts]]
id = "pr"
label = "La PR"

[[types.artifacts]]
id = "prototype"
label = "Le prototype"

[[types.artifacts]]
id = "build-plan"
label = "Le plan"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }]

[[types]]
id = "quick"
label = "Rapide"
states = ["framing", "go", "implement", "landing", "delivered"]

[[types.artifacts]]
id = "pr"
label = "La PR"

[[types]]
id = "large"
label = "Grand"
states = ["framing", "go", "delivered"]

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "go"
label = "En attente du Go"
when = { artifact = "framing" }

[[states]]
id = "plan"
label = "Plan"
when = { decision = "framing" }
demandable = ["prototype"]

[[states]]
id = "implement"
label = "Implémentation"
when = [{ decision = "framing" }, { artifact = "build-plan" }]

[[states]]
id = "review"
label = "Revue"
when = { artifact = "pr" }

[[states]]
id = "validation"
label = "À valider"
demandable = ["demo"]

[[states]]
id = "landing"
label = "Atterrissage"
when = [{ decision = "validation" }, { artifact = "pr" }]

[[states]]
id = "delivered"
label = "Livré"
end = "success"
"""


def gates_of(type_id, artifact):
    a = {a.id: a for a in rules(ASKED).type(type_id).artifacts}[artifact]
    return [(g.state, g.by, g.decision) for g in a.gates]


@pytest.mark.proves("533:C9")
def test_an_artifact_is_asked_by_each_gate_of_the_path_that_reads_it_a_deposit_a_decision_taken_on_it_or_a_demand():
    assert gates_of("work", "framing") == [("go", "deposit", ""), ("plan", "verdict", "framing"), ("implement", "verdict", "framing")]
    assert gates_of("work", "prototype") == [("plan", "demand", "")]
    assert gates_of("work", "demo") == [("validation", "demand", ""), ("landing", "verdict", "validation")]
    assert gates_of("work", "pr") == [("review", "deposit", ""), ("landing", "deposit", "")]
    assert gates_of("work", "questions") == []


@pytest.mark.proves("533:C9")
def test_a_gate_is_labelled_with_its_state_and_its_decision():
    g = {a.id: a for a in rules(ASKED).type("work").artifacts}["demo"].gates[1]
    assert (g.state, g.label, g.decision, g.decision_label) == ("landing", "Atterrissage", "validation", "Validation")


@pytest.mark.proves("533:C9")
def test_only_the_gates_on_the_path_of_the_type_ask_the_artifact():
    assert gates_of("quick", "pr") == [("landing", "deposit", "")]
    assert gates_of("large", "framing") == [("go", "deposit", "")]


@pytest.mark.proves("533:C9")
def test_an_artifact_carries_its_rank_in_the_file_whatever_the_order_it_is_served_in():
    served = rules(ASKED).type("work").artifacts
    assert [a.id for a in served] != ["questions", "demo", "pr", "prototype", "build-plan", "framing"]
    assert {a.id: a.index for a in served} == {"questions": 0, "demo": 1, "pr": 2, "prototype": 3, "build-plan": 4, "framing": 5}


@pytest.mark.proves("533:C9")
def test_the_artifact_of_a_card_says_the_same_gates():
    assert rules(ASKED).artifact(Facts("framing", type="work"), "framing").gates != []


WAITS = """
[board]
name = "Attend"

[[types]]
id = "work"

[[states]]
id = "framing"

[[states]]
id = "plan"
from = ["framing"]
when = { blockers = "integrated" }

[[states]]
id = "validation"
label = "À valider"

[[states]]
id = "integrated"
label = "Intégrée"

[[states]]
id = "delivered"
end = "success"

[[states]]
id = "closed"
end = "failure"
"""


def blocked(*links):
    """A card at `framing` of the board `WAITS`, blocked by cards at these states, as its board reads them."""
    return Facts("framing", type="work", blockers=rules(WAITS).blockers([(n, state, False) for n, state in links]))


@pytest.mark.proves("641:C4")
def test_blockers_short_of_the_named_state_hold_the_gate_and_each_is_named_with_its_state():
    facts = blocked((609, "validation"), (610, "framing"), (611, "integrated"))
    (hold,) = held(facts, WAITS)["plan"].holds
    assert (hold.who, hold.what) == ("blockers", "attend 609 (À valider), 610 (framing)")
    with pytest.raises(DomainError) as e:
        rules(WAITS).admit(facts, "plan")
    assert e.value.why == (
        "pour entrer dans plan, il faut que les cartes qui la bloquent soient à « Intégrée » : 609 (À valider), 610 (framing)"
    )


@pytest.mark.proves("641:C4")
@pytest.mark.parametrize("state", ["integrated", "delivered"])
def test_a_blocker_at_the_named_state_further_or_ended_in_success_lifts_the_gate(state):
    assert held(blocked((609, state)), WAITS)["plan"].open


def test_a_blocker_ended_in_failure_lifts_nothing_though_it_is_declared_after_the_named_state():
    (hold,) = held(blocked((609, "closed")), WAITS)["plan"].holds
    assert hold.what == "attend 609 (closed)"


def test_the_condition_is_said_in_words_and_is_the_hand_of_the_blockers():
    assert {s.id: s.when for s in Cycles.of(grammar.parse(WAITS).cards).cards.states}["plan"] == (
        "les cartes qui la bloquent à « Intégrée »"
    )
    (need,) = grammar.parse(WAITS).cards.entry("plan")
    assert (need.kind, need.label, need.hand, need.id) == ("blockers", "Intégrée", "blockers", "integrated")


@pytest.mark.proves("641:C10")
def test_a_board_that_does_not_write_blockers_judges_a_blocked_card_as_any_other():
    facts = Facts("framing", {"framing": 2}, {"framing": ("go", 3)})
    waiting = replace(facts, blockers=rules().blockers([(609, "framing", False)]))
    assert rules().gates(waiting) == rules().gates(facts)
    assert rules().moves(waiting) == rules().moves(facts)
