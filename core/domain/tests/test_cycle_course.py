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
            [("plan", "free"), ("architecture", "free"), ("prototype", "free"), ("notes", "demand")],
        ),
        ("build", "Construction", ["build"], False, [("framing", "build", [("framing", "judged"), ("questions", "answer")])], []),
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
