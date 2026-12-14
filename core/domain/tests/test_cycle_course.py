"""The shape of a type's course (`CycleRules.course`): its stages cut by its decisions, its decisions before the state each opens, and
the place of each type of artifact. Pure: built from a definition alone, no card."""

from debussy.artifact import ArtifactType
from debussy.cycle import (
    CardType,
    Cycle,
    Cycles,
    Decided,
    Decision,
    Deposited,
    Facts,
    Option,
    State,
)

GO = Option("go", "Go", green=True)
REVISE = Option("revise", "Réviser", note=True)


def shape(cycle: Cycle, type: str = ""):
    stages = Cycles.of(cycle).cards.course(Facts(type=type))
    return [
        (
            s.id,
            s.label,
            s.states,
            s.result,
            [(x.decision.id, x.before, [(p.type, p.role) for p in x.pieces]) for x in s.decisions],
            [(p.type, p.role) for p in s.pieces],
        )
        for s in stages
    ]


def debussy_like() -> Cycle:
    """Cadrage (plan, architecture, prototype) ◆ Verdict de cadrage, Construction, « À valider » as the result stage."""
    work = CardType(
        "work",
        "Travail",
        artifacts=(
            ArtifactType("plan", "Plan"),
            ArtifactType("architecture", "Architecture"),
            ArtifactType("prototype", "Prototype", form="prototype"),
            ArtifactType("framing", "Le cadrage"),
            ArtifactType("questions", "Questions", form="questionnaire", interactive="always"),
            ArtifactType("notes", "Notes"),
            ArtifactType("before_after", "Avant/Après", form="captures"),
            ArtifactType("pr", "La PR", form="link"),
        ),
        decisions=(
            Decision("framing", "Verdict de cadrage", (GO, REVISE), on=("framing",)),
            Decision("validation", "Validation", (GO, REVISE), on=("before_after",)),
        ),
    )
    return Cycle(
        "Debussy",
        (
            State("framing", "Cadrage"),
            State("build", "Construction", when=(Decided("framing"),), demandable=("notes",)),
            State("validation", "À valider", when=(Deposited("before_after"),)),
            State("delivered", "Livrée", when=(Decided("validation"), Deposited("pr")), end="success"),
        ),
        "framing",
        (work,),
    )


def test_the_stages_of_a_debussy_shaped_type_are_cut_by_its_decisions_and_the_last_one_judges_the_result():
    assert shape(debussy_like()) == [
        (
            "framing",
            "Cadrage",
            ["framing"],
            False,
            [],
            [("plan", "free"), ("architecture", "free"), ("notes", "demand")],
        ),
        (
            "build",
            "Construction",
            ["build"],
            False,
            [("framing", "build", [("prototype", "answer"), ("framing", "judged"), ("questions", "answer")])],
            [],
        ),
        # the waiting room entered on the deposit of what it judges starts the result stage, which runs to the end
        (
            "validation",
            "À valider",
            ["validation", "delivered"],
            True,
            [("validation", "delivered", [("before_after", "judged")])],
            [("pr", "entry")],
        ),
    ]


def test_a_medicis_shaped_type_has_the_same_structure_with_the_demo_judged():
    work = CardType(
        "work",
        "Travail",
        artifacts=(
            ArtifactType("framing", "Le cadrage"),
            ArtifactType("questions", "Questions", form="questionnaire", interactive="optional"),
            ArtifactType("demo", "La démo"),
        ),
        decisions=(
            Decision("framing", "Verdict de cadrage", (GO, REVISE), on=("framing",)),
            Decision("validation", "Validation", (GO, REVISE), on=("demo",)),
        ),
    )
    cycle = Cycle(
        "Medicis",
        (
            State("framing", "Cadrage"),
            State("build", "Construction", when=(Decided("framing"),)),
            State("validation", "À valider", when=(Deposited("demo"),)),
            State("delivered", "Livrée", when=(Decided("validation"),), end="success"),
        ),
        "framing",
        (work,),
    )
    assert shape(cycle) == [
        ("framing", "Cadrage", ["framing"], False, [], []),
        ("build", "Construction", ["build"], False, [("framing", "build", [("framing", "judged"), ("questions", "answer")])], []),
        ("validation", "À valider", ["validation", "delivered"], True, [("validation", "delivered", [("demo", "judged")])], []),
    ]


def test_a_result_with_no_waiting_room_starts_at_the_decision_itself():
    work = CardType(
        "work",
        "Travail",
        artifacts=(ArtifactType("demo", "La démo"),),
        decisions=(Decision("validation", "Validation", (GO,), on=("demo",)),),
    )
    cycle = Cycle(
        "Court",
        (State("todo", "À faire"), State("done", "Faite", when=(Decided("validation"),), end="success")),
        "todo",
        (work,),
    )
    assert shape(cycle) == [
        ("todo", "À faire", ["todo"], False, [], []),
        ("done", "Faite", ["done"], True, [("validation", "done", [("demo", "judged")])], []),
    ]


def test_a_board_without_a_decision_makes_a_stage_of_each_state():
    work = CardType(
        "work",
        "Travail",
        artifacts=(ArtifactType("note", "Note"), ArtifactType("spec", "Spec")),
    )
    cycle = Cycle(
        "Simple",
        (
            State("todo", "À faire"),
            State("doing", "En cours", when=(Deposited("spec"),)),
            State("done", "Faite", end="success"),
        ),
        "todo",
        (work,),
    )
    assert shape(cycle) == [
        ("todo", "À faire", ["todo"], False, [], [("note", "free")]),
        ("doing", "En cours", ["doing"], False, [], [("spec", "entry")]),
        ("done", "Faite", ["done"], False, [], []),
    ]


def test_a_type_with_a_path_of_its_own_is_cut_on_that_path_alone():
    work = CardType(
        "work",
        "Travail",
        decisions=(Decision("framing", "Verdict", (GO,)),),
        states=("framing", "build"),
    )
    cycle = Cycle(
        "Chemin",
        (State("framing", "Cadrage"), State("side", "À côté"), State("build", "Construction", when=(Decided("framing"),))),
        "framing",
        (work,),
    )
    assert [(s[0], s[2]) for s in shape(cycle)] == [("framing", ["framing"]), ("build", ["build"])]


def test_no_state_no_course():
    assert Cycles.none().cards.course(Facts()) == []


def test_the_shape_is_drawn_once_per_type_and_each_reader_gets_its_own_copy():
    rules = Cycles.of(debussy_like()).cards
    first = rules.course(Facts(type="work"))
    first[0].pieces.clear()  # a card fills its copy: the shape stays whole for the next one
    assert rules.course(Facts(type="work"))[0].pieces != []


def answers(cycle: Cycle, facts: Facts) -> list[str]:
    """The types to answer before the first decision of the course, once the card's facts have spared what it goes without."""
    (slot,) = [x for s in Cycles.of(cycle).cards.course(facts) for x in s.decisions if x.decision.id == "framing"]
    return [p.type for p in slot.pieces if p.role == "answer"]


def test_a_form_the_director_answers_is_to_answer_even_when_it_never_suspends_the_verdict():
    assert ArtifactType("p", "P", form="prototype", interactive="never").answered
    assert ArtifactType("q", "Q", form="questionnaire").answered
    assert ArtifactType("d", "D", form="dag").answered
    assert ArtifactType("n", "N", interactive="optional").answered
    assert not ArtifactType("n", "N").answered
    assert not ArtifactType("c", "C", form="captures").answered


def test_a_piece_to_answer_stays_while_its_decision_is_open_and_goes_once_it_is_green_with_no_deposit():
    cycle = debussy_like()
    assert answers(cycle, Facts(type="work")) == ["prototype", "questions"]
    assert answers(cycle, Facts(type="work", deposits={"framing": 1}, decisions={"framing": ("go", 2)})) == []  # Go: spared


def test_a_revision_keeps_the_piece_and_a_new_framing_after_the_go_brings_it_back():
    cycle = debussy_like()
    assert answers(cycle, Facts(type="work", deposits={"framing": 1}, decisions={"framing": ("revise", 2)})) == ["prototype", "questions"]
    assert answers(cycle, Facts(type="work", deposits={"framing": 3}, decisions={"framing": ("go", 2)})) == ["prototype", "questions"]


def test_536_spare_keeps_a_piece_to_answer_that_a_wish_names():
    cycle = debussy_like()
    taken = {"framing": ("go", 2)}
    assert answers(cycle, Facts(type="work", deposits={"framing": 1}, decisions=taken, wishes={"prototype": 3})) == ["prototype"]


def test_a_deposited_piece_is_not_spared():
    cycle = debussy_like()
    taken = {"framing": ("go", 2)}
    assert answers(cycle, Facts(type="work", deposits={"framing": 1, "prototype": 1}, decisions=taken)) == ["prototype"]


def test_a_piece_to_answer_goes_under_a_decision_before_the_state_that_asks_or_may_be_asked_for_it():
    cycle = debussy_like()
    late = CardType(
        "late",
        "Late",
        artifacts=(ArtifactType("framing", "Le cadrage"), ArtifactType("proto", "Prototype", form="prototype")),
        decisions=cycle.types[0].decisions,
    )
    cycle = Cycle(
        "Late",
        (
            State("framing", "Cadrage"),
            State("build", "Construction", when=(Decided("framing"),)),
            State("validation", "À valider", when=(Deposited("before_after"), Deposited("proto"))),
            State("delivered", "Livrée", when=(Decided("validation"),), end="success"),
        ),
        "framing",
        (late,),
    )
    # asked for an entry or demandable: `answer` still wins, under the first decision that follows the state asking for it
    stages = Cycles.of(cycle).cards.course(Facts(type="late"))
    where = [(x.decision.id, [p.type for p in x.pieces if p.role == "answer"]) for s in stages for x in s.decisions]
    assert where == [("framing", []), ("validation", ["proto"])]
