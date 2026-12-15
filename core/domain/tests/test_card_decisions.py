"""`Cards` and what its board declares (ADR 0021): the handler a card is given, the artifacts deposited on it, the decisions taken
on it, and the conditions they open. Through the interface, on an in-memory ledger shared with `Sessions` and `Boards`."""

from pathlib import Path

import pytest

from conftest import seen_of
from debussy import card as card_brick
from debussy.board import HANDLER_ROLE, SetCapacity
from debussy.card import Change, Comment, Decide, NewCard, Write
from debussy.card.store import CardStore
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell

AUTO = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"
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
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser le cadrage", note = true }]

[[types.decisions]]
id = "validation"
label = "Validation"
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
when = { artifact = "demo" }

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

[[types]]
id = "fix"
label = "Correction"
"""

HANDLER = Caller("session", "id-0001")  # the first session of the world: the handler of the first card
FREE = Caller("session", "id-0099")  # a session no card owns (and the ledger does not know): the card's own rule holds it to none


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def auto(world):
    world.define("auto", AUTO)
    return world


def new(w, title="Un tableau", board="auto", caller=DIRECTOR):
    return str(w.cards.create(NewCard(title=title, brief="Une page.", board=board), caller).id)


def deposit(w, c, type, tmp_path, name="f.txt", caller=None, body="x"):
    f = tmp_path / name
    f.write_text(body)
    return w.cards.deposit(c, type, [f], caller or (HANDLER if c == "1" else FREE))[0]


def decide(w, c, decision, option, note="", caller=DIRECTOR, seen=None):
    """A decision taken on a fresh reading of the card, unless `seen` says what was read."""
    return w.cards.write(c, Decide(decision=decision, option=option, note=note, seen=seen_of(w.cards, c) if seen is None else seen), caller)


# ---- the handler


def test_a_cards_handler_is_of_the_role_its_type_names_and_keeps_it_when_the_board_names_another(world):
    (world.folder.parent / "agents").mkdir()
    (world.folder.parent / "agents" / "dev-lead.toml").write_text('model = "opus"\ninstructions = "Tu mènes le dev."\n')
    world.define("dev", AUTO.replace('handler = "card-handler"', 'handler = "dev-lead"'))
    c = new(world, board="dev")
    o = world.cards.get(c).handler
    assert o is not None and (o.role, o.model) == ("dev-lead", "opus")
    world.define("dev", AUTO)  # the board names another role: the card's handler keeps its own
    assert world.cards.tell(c, "Où en es-tu ?").session == o.id and world.cards.get(c).handler.role == "dev-lead"


BRIEF_BEFORE_ADR_0056 = (
    "## Le board « Auto » (`auto`)\n\nÀ lire pour t'orienter :\n"
    "- `debussy board show --id auto --workflow` : les états du board, d'où l'on entre dans chacun, ce qu'il faut pour y entrer, ses types de carte ;\n"
    "- `debussy board show --id auto --card-type work` : le type de ta carte (`work`), ce qu'elle porte et ce que prend son journal.\n\n"
    "L'équipe du board : `board-steward`, `card-handler`.\n\n"
    "## Ta carte : 1 « Un tableau »\nUne page.\n\n"
    "Relis-la, avec ses artefacts, ses décisions, où elle peut aller et ce qu'elle attend : `debussy card show --id 1`."
)


APP_API = (
    AUTO
    + '[[repositories]]\nid = "app"\nrepository = "acme/app"\nrole = "l\'app mobile"\ndefault = true\n'
    + '[[repositories]]\nid = "api"\nrepository = "acme/api"\nrole = "l\'API"\n'
)


@pytest.mark.parametrize("repositories", ["", '[[repositories]]\nid = "only"\nrepository = "acme/only"\ndefault = true\n'])
def test_a_board_with_one_repository_gives_its_handler_the_same_brief_as_before(world, repositories):
    world.define("auto", AUTO + repositories)
    c = new(world)
    [first] = world.sessions.get(f"card-{c}").messages
    assert first.body == BRIEF_BEFORE_ADR_0056


def test_the_handler_is_told_its_agents_brief_then_its_posts_brief_then_the_data_of_its_birth(world):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "card-handler.toml").write_text('brief = "Tu es un handler."\n')
    world.define(
        "auto",
        AUTO.replace('handler = "card-handler"', 'handler = { agents = "card-handler", brief = "Ici : cadrage puis PR." }'),
    )
    c = new(world)
    [first] = world.sessions.get(f"card-{c}").messages
    assert first.body.index("Tu es un handler.") < first.body.index("Ici : cadrage puis PR.") < first.body.index("## Le board")


def test_the_handler_is_told_each_repository_and_where_it_is(world):
    world.remote("acme/api")
    world.define("auto", APP_API)
    world.clone("auto", repository="api")
    c = world.cards.create(NewCard(title="Un tableau", brief="Une page.", board="auto")).id
    [first] = world.sessions.get(f"card-{c}").messages
    runtime = world.folder.parent / "runtime" / "clones"
    assert "## Les dépôts du board" in first.body and first.body.index("## Les dépôts du board") < first.body.index("## Ta carte")
    assert f"- `app` (par défaut) : acme/app, l'app mobile ; clone : {runtime / 'auto'} (absent : pas encore cloné)" in first.body
    assert f"- `api` : acme/api, l'API ; clone : {runtime / 'auto+api'} (présent)" in first.body
    assert f"une carte qui touche deux dépôts a une branche `card-{c}` dans chacun" in first.body and "git" not in first.body
    assert f"une branche `card-{c}` dans chacun" in first.body and "L'ordre de fusion des PR est à toi" in first.body


def test_a_generic_agent_with_no_instruction_and_no_brief_is_born_on_a_card_and_told_its_data(world):
    (world.folder.parent / "agents").mkdir()
    (world.folder.parent / "agents" / "satie.toml").write_text("")  # no instructions, no brief
    world.define("dev", AUTO.replace('handler = "card-handler"', 'handler = "satie"'))
    c = new(world, board="dev")
    o = world.cards.get(c).handler
    assert o is not None and o.role == "satie"  # born, its first session started
    [first] = world.sessions.get(o.id).messages
    assert (
        "## Ta carte : 1 « Un tableau »" in first.body and "`debussy card show --id 1`" in first.body
    )  # never blank: the data and the pointer
    assert not world.agent.launches[0][0].args  # nothing of its own to be told: no system prompt


def test_the_handler_is_born_knowing_the_boards_team_its_holders_then_its_recruits(world):
    world.define("dev", AUTO.replace('name = "Auto"\n', 'name = "Auto"\nrecruits = ["satie", "card-handler"]\n'))
    [first] = world.sessions.get(world.cards.get(new(world, board="dev")).handler.name).messages
    assert "L'équipe du board : `board-steward`, `card-handler`, `satie`." in first.body
    assert first.body.index("L'équipe du board") < first.body.index("## Ta carte")  # data of the board, before the card
    assert "card recruit" not in first.body and "board recruit" not in first.body  # no command to recruit: data only


def test_a_card_is_given_its_boards_handler_an_agent_it_owns_born_with_it(auto):
    c = new(auto)
    d = auto.cards.get(c)
    o = d.handler
    assert o is not None and (o.name, o.role, o.cwd) == ("card-1", HANDLER_ROLE, str(auto.folder.parent))
    agent = auto.assignments.get(o.owner).assignment
    assert (agent.name, agent.owner, agent.role, agent.current.id) == ("card-1", "card:1", HANDLER_ROLE, o.id)
    assert [s.id for s in d.sessions] == [o.id]
    [first] = auto.sessions.get("card-1").messages
    assert first.body.startswith("## Le board") and "## Ta carte : 1 « Un tableau »" in first.body and "Une page." in first.body
    args = auto.agent.launches[0][0].args
    assert "--append-system-prompt" not in args  # the instance declares no file of it: nothing of its own to be told
    assert (
        "card artifact" not in first.body  # what to do is its agent's (ADR 0017, A12)
        and "debussy board show --id auto --workflow" in first.body  # sent to read the board, not told it
        and "Verdict de cadrage" not in first.body
        and "Verdict de cadrage" in auto.boards.card_type("auto").text
    )


def test_a_board_without_an_handler_gives_none_and_a_card_on_no_board_has_none(auto):
    auto.add_board("plain", "todo", "done")
    c, loose = new(auto, board="plain"), new(auto, board="")
    assert auto.cards.get(c).handler is None and auto.sessions.list().total == 0
    assert kind_of(lambda: auto.cards.tell(c, "Où en es-tu ?")) == (Kind.NOT_FOUND, "NO_HANDLER")
    assert kind_of(lambda: auto.cards.tell(loose, "Où en es-tu ?")) == (Kind.NOT_FOUND, "NO_HANDLER")


def test_a_card_created_during_the_pause_stays_and_the_first_message_starts_its_handler(auto):
    auto.paused = True
    c = new(auto)
    assert auto.cards.get(c).handler is None  # the pause refused it: the card stays
    auto.paused = False
    told = auto.cards.tell(c, "Commence.")
    assert (told.outcome, told.name) == ("started", "card-1")
    [first] = auto.sessions.get("card-1").messages
    assert "## Ta carte : 1" in first.body and first.body.endswith("---\n\nCommence.")
    assert auto.cards.tell(c, "Et ensuite ?").name == "card-1"  # the same session, from then on


def test_a_session_of_another_owner_under_the_handlers_name_does_not_block_it(auto):
    auto.paused = True
    c = new(auto)
    auto.paused = False
    auto.sessions.tell(Tell(name="card-1", text="x", start=Start()))
    told = auto.cards.tell(c, "Commence.")
    assert told.outcome == "started" and told.name != "card-1"  # started under a name the brick chose
    d = auto.cards.get(c)
    assert d.handler is not None and d.handler.name == told.name
    assert auto.assignments.get(d.handler.owner).assignment.owner == "card:1"
    assert [m.body for m in auto.sessions.get("card-1").messages] == ["x"]  # the squatter was not told


def test_two_messages_in_a_row_start_one_handler(auto):
    auto.paused = True
    c = new(auto)
    auto.paused = False
    first, second = auto.cards.tell(c, "un"), auto.cards.tell(c, "deux")
    assert (first.outcome, second.outcome, second.name) == ("started", "queued", "card-1")
    assert len(auto.assignments.owned_by(["card:1"])["card:1"].sessions) == 1 and auto.assignments.list(owner="card:1").total == 1


def test_a_blank_message_to_the_handler_is_refused(auto):
    c = new(auto)
    before = len(auto.sessions.get("card-1").messages)
    assert kind_of(lambda: auto.cards.tell(c, "")) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: auto.cards.tell(c, " \n ")) == (Kind.INVALID, "TEXT")
    assert len(auto.sessions.get("card-1").messages) == before


# ---- artifacts


def test_an_artifact_is_kept_in_the_media_and_written_in_the_journal(auto, tmp_path):
    c = new(auto)
    a = deposit(auto, c, "demo", tmp_path, "capture écran.png", body="png")
    assert (a.type, a.label, a.name, a.actor) == ("demo", "La démo", "capture écran.png", "id-0001")
    kept = auto.cards.artifact(c, str(a.id))
    assert kept.name == "capture écran.png" and kept.path.startswith(str(auto.media / "1")) and Path(kept.path).read_text() == "png"
    (tmp_path / "capture écran.png").unlink()  # the file deposited is a copy: the session's folder may go
    assert Path(auto.cards.artifact(c, str(a.id)).path).read_text() == "png"
    d = auto.cards.get(c)
    assert [(x.type, x.name) for x in d.artifacts] == [("demo", "capture écran.png")]
    assert [(e.kind, e.text, e.actor) for e in d.journal][-1] == ("artifact", "capture écran.png", "id-0001")


def test_several_files_of_a_type_are_several_deposits(auto, tmp_path):
    c = new(auto)
    deposit(auto, c, "demo", tmp_path, "a.gif")
    deposit(auto, c, "demo", tmp_path, "b.png")
    assert [x.name for x in auto.cards.get(c).artifacts] == ["a.gif", "b.png"]


def test_an_artifact_is_refused_with_the_reason(auto, tmp_path):
    c, loose = new(auto), new(auto, board="")
    assert kind_of(lambda: deposit(auto, c, "proof", tmp_path)) == (Kind.INVALID, "ARTIFACT")
    assert kind_of(lambda: deposit(auto, loose, "demo", tmp_path)) == (Kind.INVALID, "NO_BOARD")
    assert kind_of(lambda: auto.cards.deposit(c, "demo", [tmp_path / "absent.gif"])[0]) == (Kind.NOT_FOUND, "FILE")
    auto.cards.set(c, Change.archived())
    assert kind_of(lambda: deposit(auto, c, "demo", tmp_path)) == (Kind.REFUSED, "ARCHIVED")
    assert not auto.media.exists() or not any(auto.media.rglob("*.txt"))  # nothing kept for a refused deposit


def test_a_deposit_refused_after_its_copy_keeps_nothing(auto, tmp_path, monkeypatch):
    c = new(auto)
    keep = auto.cards._artifacts._media.keep  # the module Artefact copies the files of a deposit

    def archived_meanwhile(card, source, **kw):  # another process archives the card while the file is copied
        name = keep(card, source, **kw)
        auto.cards.set(c, Change.archived())
        return name

    monkeypatch.setattr(auto.cards._artifacts._media, "keep", archived_meanwhile)
    assert kind_of(lambda: deposit(auto, c, "demo", tmp_path)) == (Kind.REFUSED, "ARCHIVED")
    assert [f for f in (auto.media / "1").rglob("*") if f.is_file()] == []  # nothing kept, whatever folder it was to go in


def test_a_file_that_cannot_be_kept_is_refused(auto, tmp_path):
    c = new(auto)
    auto.media.mkdir(parents=True)
    (auto.media / "1").write_text("not a folder")
    assert kind_of(lambda: deposit(auto, c, "demo", tmp_path)) == (Kind.INVALID, "FILE")


def test_an_artifacts_file_is_found_by_its_line(auto, tmp_path):
    c = new(auto)
    a = deposit(auto, c, "demo", tmp_path)
    assert kind_of(lambda: auto.cards.artifact(c, "1")) == (Kind.NOT_FOUND, "ARTIFACT")  # the line that created it
    assert kind_of(lambda: auto.cards.artifact(c, "x")) == (Kind.NOT_FOUND, "ARTIFACT")
    assert kind_of(lambda: auto.cards.artifact(c, "99")) == (Kind.NOT_FOUND, "ARTIFACT")
    for f in (auto.media / "1").rglob("*"):
        if f.is_file():
            f.unlink()
    assert kind_of(lambda: auto.cards.artifact(c, str(a.id))) == (Kind.NOT_FOUND, "ARTIFACT")


def test_an_artifacts_label_is_its_type_once_the_board_no_longer_declares_it(auto, tmp_path):
    c = new(auto)
    deposit(auto, c, "demo", tmp_path)
    auto.define("auto", '[board]\nname = "Auto"\n[[states]]\nid = "framing"\n')
    assert [x.label for x in auto.cards.get(c).artifacts] == ["demo"]


# ---- decisions


def test_a_decision_awaited_once_its_artifacts_are_there_opens_the_state_it_guards(auto, tmp_path):
    c = new(auto)
    assert auto.cards.get(c).awaited == []
    assert kind_of(lambda: auto.cards.set(c, Change.to_state("build"))) == (Kind.REFUSED, "CONDITION")
    deposit(auto, c, "framing", tmp_path)
    d = auto.cards.get(c)
    assert [x.id for x in d.awaited] == ["framing"] and [x.label for x in d.awaited[0].options] == ["Go", "Réviser le cadrage"]
    assert (d.moves[0].state, d.moves[0].refused) == (
        "build",
        "pour entrer dans build, il faut une décision verte « Verdict de cadrage »",
    )
    taken = decide(auto, c, "framing", "go").taken
    assert (taken.decision, taken.option, taken.text, taken.green, taken.actor) == (
        "framing",
        "go",
        "Verdict de cadrage : Go",
        True,
        "director",
    )
    assert auto.sessions.get("card-1").messages[-1].body == "Décision, Verdict de cadrage : Go (verte).\nElle ouvre la gate de build."
    d = auto.cards.get(c)
    assert d.awaited == [] and d.moves[0].refused == "" and [x.text for x in d.decisions] == ["Verdict de cadrage : Go"]
    assert auto.cards.set(c, Change.to_state("build"), HANDLER).state == "build"  # the handler moves the card, not the core


def test_a_decision_that_is_not_green_moves_nothing_and_its_note_goes_to_the_handler(auto, tmp_path):
    c = new(auto)
    deposit(auto, c, "framing", tmp_path)
    assert kind_of(lambda: decide(auto, c, "framing", "revise")) == (Kind.INVALID, "NOTE")
    decided = decide(auto, c, "framing", "revise", "  Trop large : une page seulement.  ")
    assert (decided.taken.green, decided.taken.note, decided.told) == (False, "Trop large : une page seulement.", "queued")
    assert auto.cards.get(c).card.state == "framing" and auto.cards.get(c).awaited == []  # the handler's turn
    told = auto.sessions.get("card-1").messages[-1].body
    assert told == (
        "Décision, Verdict de cadrage : Réviser le cadrage.\nNote : Trop large : une page seulement.\nElle n'ouvre aucune gate."
    )
    deposit(auto, c, "framing", tmp_path)  # a new framing: the decision is awaited again
    assert [x.id for x in auto.cards.get(c).awaited] == ["framing"]


def test_a_decision_is_refused_to_a_session_even_its_own_cards_handler(auto, tmp_path):
    c = new(auto)
    deposit(auto, c, "framing", tmp_path)
    for caller in (HANDLER, Caller("session", "id-0099")):  # a decision is the Director's: a session asks for it (ADR 0065, D6)
        assert kind_of(lambda caller=caller: decide(auto, c, "framing", "go", caller=caller)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert auto.cards.get(c).decisions == []
    decide(auto, c, "framing", "go")
    auto.cards.set(c, Change.to_state("build"), HANDLER)
    deposit(auto, c, "demo", tmp_path)
    auto.cards.set(c, Change.to_state("review"), HANDLER)
    assert kind_of(lambda: decide(auto, c, "validation", "ok", caller=HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    d = auto.cards.get(c)  # a party is keyed by its id and read by its name, in every view of the card
    assert {(x.actor, x.actor_name) for x in d.artifacts} == {("id-0001", "card-handler · Un tableau")}
    assert {(x.actor, x.actor_name) for x in d.decisions} == {("director", "director")}


def test_a_validation_taken_before_a_new_demo_no_longer_opens_the_state(auto, tmp_path):
    c = new(auto)
    deposit(auto, c, "framing", tmp_path)
    decide(auto, c, "framing", "go")
    auto.cards.set(c, Change.to_state("build"))
    deposit(auto, c, "demo", tmp_path)
    auto.cards.set(c, Change.to_state("review"))
    decide(auto, c, "validation", "ok")
    deposit(auto, c, "demo", tmp_path)  # a new demo since: the validation is no longer fresh
    assert kind_of(lambda: auto.cards.set(c, Change.to_state("delivered"))) == (Kind.REFUSED, "CONDITION")
    assert [x.id for x in auto.cards.get(c).awaited] == ["validation"]


def test_a_decision_is_refused_with_the_reason(auto, tmp_path):
    c, loose = new(auto), new(auto, board="")
    assert kind_of(lambda: decide(auto, c, "framing", "go")) == (Kind.REFUSED, "NO_ARTIFACT")
    assert kind_of(lambda: decide(auto, c, "shipping", "go")) == (Kind.INVALID, "DECISION")
    assert kind_of(lambda: decide(auto, loose, "framing", "go")) == (Kind.INVALID, "NO_BOARD")
    auto.cards.set(c, Change.archived())
    assert kind_of(lambda: decide(auto, c, "framing", "go")) == (Kind.REFUSED, "ARCHIVED")


def test_a_decision_is_kept_when_telling_the_handler_is_refused(auto, tmp_path):
    c = new(auto)
    deposit(auto, c, "framing", tmp_path)
    auto.paused = True
    decided = decide(auto, c, "framing", "go")
    assert decided.told == "" and "pause" in decided.why and [x.text for x in auto.cards.get(c).decisions] == ["Verdict de cadrage : Go"]


def test_a_decision_on_a_card_whose_handler_was_born_during_the_pause_starts_its_first_session(auto, tmp_path):
    auto.paused = True
    c = new(auto)
    auto.paused = False
    deposit(auto, c, "framing", tmp_path)
    assert decide(auto, c, "framing", "go").told == "started"
    [first] = auto.sessions.get("card-1").messages
    assert "## Ta carte : 1" in first.body and "Verdict de cadrage : Go" in first.body.split("---")[-1]


def test_a_boards_cards_are_offered_the_moves_their_own_journal_opens(auto, tmp_path):
    assert auto.cards.reads.on_board("auto").total == 0
    a, b = new(auto, "A"), new(auto, "B")
    deposit(auto, b, "framing", tmp_path)
    decide(auto, b, "framing", "go")
    deposit(auto, a, "framing", tmp_path)
    placed = {p.card.title: p for p in auto.cards.reads.on_board("auto").columns[0].states[0].cards}
    assert auto.cards.get(str(a)).moves[0].refused and auto.cards.get(str(b)).moves[0].refused == ""
    assert [x.label for x in placed["A"].awaited] == ["Verdict de cadrage"] and placed["B"].awaited == []  # seen on the board
    assert a != b


# ---- the ledger


def test_the_migration_that_brings_the_journals_data_keeps_every_line(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V3)], migrate=True)
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Ancienne', 't', 't', 'director')")
    old.db.execute("INSERT INTO card_journal (card_id, at, actor_kind, kind, text) VALUES (1, 't', 'director', 'created', 'Ancienne')")
    del old
    [e] = Journal(open_ledger(path, migrate=True)).of("card:1")
    assert (e.kind, e.text, e.data) == ("created", "Ancienne", {})


# ---- the card's type and its journal (ADR 0022)


def test_a_card_has_its_boards_first_type_or_the_one_it_is_given_and_is_carried_as_it_says(auto, tmp_path):
    c, fix = new(auto), str(auto.cards.create(NewCard(title="Un bug", board="auto", type="fix")).id)
    assert auto.cards.get(c).card.type == "work" and auto.cards.get(fix).card.type == "fix"
    d = auto.cards.get(fix)
    assert d.type is not None and (d.type.id, d.type.label) == ("fix", "Correction") and d.handler is None  # its type gives none
    assert kind_of(lambda: deposit(auto, fix, "demo", tmp_path)) == (Kind.INVALID, "ARTIFACT")
    assert (
        auto.cards.set(fix, Change.to_state("build")).state == "build"
    )  # the framing decision is not a correction's: it does not concern it
    assert kind_of(lambda: auto.cards.create(NewCard(title="T", board="auto", type="bug"))) == (Kind.INVALID, "TYPE")
    assert kind_of(lambda: auto.cards.create(NewCard(title="T", type="fix"))) == (Kind.INVALID, "TYPE")  # on no board, no type
    assert auto.cards.get(new(auto, board="")).type is None


def test_a_line_of_a_kind_its_type_declares_is_written_by_whom_it_allows_and_told_to_the_handler(auto):
    c = new(auto)
    asked = auto.cards.write(c, Write(kind="question", text="  Une page ou deux ?  "), HANDLER)
    assert (asked.entry.kind, asked.entry.label, asked.entry.text, asked.told) == (
        "question",
        "Question au Directeur",
        "Une page ou deux ?",
        "",
    )
    answered = auto.cards.write(c, Write(kind="answer", text="Une seule."))
    assert answered.told == "queued" and auto.sessions.get("card-1").messages[-1].body == "Réponse : Une seule."  # no anchor
    d = auto.cards.get(c)
    assert [(e.kind, e.label) for e in d.journal][-2:] == [("question", "Question au Directeur"), ("answer", "Réponse")]
    assert [k.id for k in d.writable] == ["answer"]  # what the Director may write, for the console
    assert kind_of(lambda: auto.cards.write(c, Write(kind="question", text="x"))) == (Kind.REFUSED, "NOT_YOURS")
    assert kind_of(lambda: auto.cards.write(c, Write(kind="state", text="build"))) == (Kind.INVALID, "KIND")
    assert kind_of(lambda: auto.cards.write(c, Write(kind="answer", text=" "))) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: auto.cards.write(c, Write(kind="answer", text="x" * 4001))) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: auto.cards.write(new(auto, board=""), Write(kind="answer", text="x"))) == (Kind.INVALID, "NO_BOARD")
    auto.cards.set(c, Change.archived())
    assert kind_of(lambda: auto.cards.write(c, Write(kind="answer", text="x"))) == (Kind.REFUSED, "ARCHIVED")


def test_a_card_whose_type_its_board_no_longer_declares_is_off_its_type(auto):
    fix = str(auto.cards.create(NewCard(title="Un bug", board="auto", type="fix")).id)
    auto.define("auto", AUTO.split('[[types]]\nid = "fix"')[0])
    d = auto.cards.get(fix)
    assert d.card.type == "fix" and d.type is not None and (d.type.id, d.type.decisions) == ("", [])  # it carries nothing


def test_the_migration_that_brings_the_cards_type_keeps_every_card_with_none(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V4)], migrate=True)
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Ancienne', 't', 't', 'director')")
    del old
    [c] = CardStore(open_ledger(path, migrate=True)).listed()
    assert (c.title, c.type) == ("Ancienne", "")


def test_files_alone_go_to_the_handler_and_the_text_is_not_asked(auto):
    from debussy.session import Attachment

    c = new(auto)
    file = Attachment(name="photo.png", data=b"\x89PNG")
    told = auto.cards.tell(c, "", files=[file])
    [view] = auto.sessions.get(told.session).messages[-1].files
    assert auto.sessions.attachment(told.session, view.name).read_bytes() == b"\x89PNG"


def test_the_handler_is_told_of_a_rename_unless_it_made_it_and_keeps_its_name_and_sessions(auto):
    c = str(auto.cards.create(NewCard(title="", brief="Une page.", board="auto")).id)  # titled by no one yet: its own to rename
    before = auto.cards.get(c).handler
    assert before is not None
    auto.cards.set(c, Change.titled("Un tableau précis"), Caller("session", before.id))  # by itself: not told
    assert not any("renommée" in m.body for m in auto.sessions.get("card-1").messages)
    auto.cards.set(c, Change.titled("Un autre titre"))  # by the Director: told
    assert "Ta carte 1 a été renommée : « Un tableau précis » devient « Un autre titre »." in auto.sessions.get("card-1").messages[-1].body
    after = auto.cards.get(c).handler
    assert after is not None and (after.name, after.id) == (before.name, before.id)
    assert [s.id for s in auto.cards.get(c).sessions] == [before.id]


# ---- what the handler is told, as the Director said it (card 119)

ASKING = AUTO.replace('id = "review"\nfrom = ["build"]', 'id = "review"\nfrom = ["build"]\ndemandable = ["demo"]').replace(
    'when = { decision = "framing" }', 'when = { decision = "framing" }\ndemandable = ["demo", "framing"]'
)


@pytest.fixture
def asking(world):
    world.define("auto", ASKING)
    return world


def last(w):
    return w.sessions.get("card-1").messages[-1].body


def test_a_decision_with_a_note_and_a_file_reaches_the_handler_with_nothing_added_but_the_paths(auto, tmp_path):
    from debussy.session import Attachment

    c = new(auto)
    deposit(auto, c, "framing", tmp_path)
    auto.cards.write(
        c,
        Decide(
            seen=seen_of(auto.cards, c),
            decision="framing",
            option="revise",
            note="Trop large.",
            files=[Attachment(name="p.png", data=b"x")],
        ),
    )
    body = last(auto)
    head, _, tail = body.partition("\n")
    assert head == "Décision, Verdict de cadrage : Réviser le cadrage."
    assert tail.startswith("Note : Trop large.") and "p.png" in tail
    assert "Relis-la" not in body and "ta carte" not in body and "Un tableau" not in body


def test_a_green_decision_says_green_before_the_full_stop(auto, tmp_path):
    c = new(auto)
    deposit(auto, c, "framing", tmp_path)
    decide(auto, c, "framing", "go")
    assert last(auto) == "Décision, Verdict de cadrage : Go (verte).\nElle ouvre la gate de build."


def test_a_decision_with_a_demand_carries_its_line_without_an_order(asking, tmp_path):
    from debussy.card import Ask

    c = new(asking)
    deposit(asking, c, "framing", tmp_path)
    asking.cards.write(
        c, Decide(seen=seen_of(asking.cards, c), decision="framing", option="revise", note="Encore.", ask=Ask(required=["demo"]))
    )
    body = last(asking)
    assert body.startswith(
        "Décision, Verdict de cadrage : Réviser le cadrage.\nNote : Encore.\nElle n'ouvre aucune gate.\nDemande, pour « "
    )
    assert body.endswith("« La démo » (obligatoire).")
    assert "dépose-les" not in body and "Relis-la" not in body


def test_a_green_decision_whose_demand_holds_the_gate_it_would_open_opens_none(asking, tmp_path):
    from debussy.card import Ask

    c = new(asking)
    deposit(asking, c, "framing", tmp_path)
    asking.cards.write(c, Decide(seen=seen_of(asking.cards, c), decision="framing", option="go", ask=Ask(required=["demo"])))
    assert last(asking).startswith("Décision, Verdict de cadrage : Go (verte).\nElle n'ouvre aucune gate.\nDemande, pour « ")


def test_a_demand_alone_reaches_the_handler_as_its_line(asking):
    from debussy.card import Ask

    c = new(asking)
    asking.cards.write(c, Ask(required=["demo"], optional=["framing"]))
    body = last(asking)
    assert body.startswith("Demande, pour « ") and "« La démo » (obligatoire), « Le cadrage » (facultatif)" in body
    assert "Relis-la" not in body and "ta carte" not in body


def test_a_message_told_to_the_handler_reaches_it_as_it_is(auto):
    c = new(auto)
    auto.cards.tell(c, "Bonjour")
    assert last(auto) == "Bonjour"


# ---- a decision on an optional artifact (ADR 0021, card 67)

PLANNED = """
[board]
name = "Planned"

[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "plan"
label = "Le plan"
optional = true

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing", "plan"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
from = ["framing"]
when = { decision = "framing" }
"""


@pytest.fixture
def planned(world):
    world.define("planned", PLANNED)
    return world


def awaited_on(w, c):
    return [(x.id, x.on) for x in w.cards.get(c).awaited]


def test_a_decision_on_an_optional_artifact_is_awaited_and_taken_without_it(planned, tmp_path):
    c = new(planned, board="planned")
    deposit(planned, c, "framing", tmp_path)
    assert awaited_on(planned, c) == [("framing", ["framing"])]  # the plan, not deposited, is ignored
    decide(planned, c, "framing", "go")  # and does not refuse the verdict
    assert planned.cards.set(c, Change.to_state("build"), HANDLER).state == "build"


def test_an_optional_artifact_deposited_is_covered_by_the_decision_and_closed_by_it(planned, tmp_path):
    c = new(planned, board="planned")
    deposit(planned, c, "framing", tmp_path)
    deposit(planned, c, "plan", tmp_path)
    assert awaited_on(planned, c) == [("framing", ["framing", "plan"])]
    decide(planned, c, "framing", "go")
    shelf = {s.type: s for g in planned.cards.get(c).groups for s in g.types}["plan"]
    assert [v.decision.option for v in shelf.versions] == ["go"]  # the version of the plan is closed by the verdict
    assert planned.cards.get(c).awaited == []


def test_an_optional_artifact_deposited_again_or_for_the_first_time_after_the_verdict_makes_it_stale(planned, tmp_path):
    c = new(planned, board="planned")
    deposit(planned, c, "framing", tmp_path)
    decide(planned, c, "framing", "go")
    deposit(planned, c, "plan", tmp_path)  # a first deposit, which the Director did not see
    assert awaited_on(planned, c) == [("framing", ["framing", "plan"])]
    assert kind_of(lambda: planned.cards.set(c, Change.to_state("build"))) == (Kind.REFUSED, "CONDITION")
    decide(planned, c, "framing", "go")
    deposit(planned, c, "plan", tmp_path)  # deposited again
    assert [x.id for x in planned.cards.get(c).awaited] == ["framing"]


def test_a_card_gone_past_the_verdict_is_not_made_stray_by_a_later_plan(planned, tmp_path):
    c = new(planned, board="planned")
    deposit(planned, c, "framing", tmp_path)
    decide(planned, c, "framing", "go")
    planned.cards.set(c, Change.to_state("build"))
    deposit(planned, c, "plan", tmp_path)  # in build: freshness is judged at the entry only
    assert planned.cards.get(c).card.state == "build" and planned.cards.reads.on_board("planned").strays == []


# ---- a verdict sent back is asked again when the card comes back to its gate (card 461)

RETURNS = """
[board]
name = "Returns"

[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "demo"
label = "La démo"
optional = true

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]

[[states]]
id = "framing"

[[states]]
id = "go"
from = ["framing"]
when = { artifact = "framing" }

[[states]]
id = "build"
from = ["framing", "go", "validation"]
when = { decision = "framing" }

[[states]]
id = "validation"
from = ["build"]

[[states]]
id = "delivered"
from = ["validation"]
when = { decision = "validation" }
"""


@pytest.fixture
def returns(world):
    world.define("returns", RETURNS)
    return world


def at_validation(w, tmp_path, demo):
    c = new(w, board="returns")
    deposit(w, c, "framing", tmp_path)
    decide(w, c, "framing", "go")
    w.cards.set(c, Change.to_state("build"))
    if demo:
        deposit(w, c, "demo", tmp_path)
    w.cards.set(c, Change.to_state("validation"))
    return c


@pytest.mark.proves("461:C1")
def test_a_validation_sent_back_without_a_demo_is_awaited_again_when_the_card_comes_back_to_its_gate(returns, tmp_path):
    c = at_validation(returns, tmp_path, demo=False)
    assert [x.id for x in returns.cards.get(c).awaited] == ["validation"]
    decide(returns, c, "validation", "fix", "Une note.")
    assert returns.cards.get(c).awaited == []
    returns.cards.set(c, Change.to_state("build"))
    assert returns.cards.get(c).awaited == []
    returns.cards.set(c, Change.to_state("validation"))
    assert [x.id for x in returns.cards.get(c).awaited] == ["validation"]


@pytest.mark.proves("461:C2")
def test_a_validation_sent_back_on_its_demo_is_awaited_again_on_the_same_demo(returns, tmp_path):
    c = at_validation(returns, tmp_path, demo=True)
    decide(returns, c, "validation", "fix", "Une note.")
    assert returns.cards.get(c).awaited == []
    returns.cards.set(c, Change.to_state("build"))
    returns.cards.set(c, Change.to_state("validation"))
    d = returns.cards.get(c)
    assert [(x.id, x.on) for x in d.awaited] == [("validation", ["demo"])]
    assert len([a for a in d.artifacts if a.type == "demo"]) == 1  # no new deposit


def rest(w, name="card-1"):
    """The handler ends its run (and the one a decision started) without depositing anything more."""
    while (run := w.sessions.get(name).runs[-1]).status != "done":
        w.agent.finish(run.id)
        w.sessions.sweep()


@pytest.mark.proves("461:C3")
def test_a_verdict_sent_back_is_in_the_handlers_hand_until_the_card_comes_back(returns, tmp_path):
    c = at_validation(returns, tmp_path, demo=True)
    decide(returns, c, "validation", "fix", "Une note.")
    rest(returns)
    a = returns.cards.get(c).activity
    assert (a.word, a.waits_for, a.waits_on) == ("idle", "handler", "redéposer « La démo » (antérieur au verdict « Corriger »)")
    assert returns.cards.reads.awaiting().cards == []
    returns.cards.set(c, Change.to_state("build"))
    returns.cards.set(c, Change.to_state("validation"))
    assert returns.cards.get(c).activity.word == "awaits"


@pytest.mark.proves("461:C4")
def test_a_framing_revised_then_go_is_awaited_again_on_the_framing_already_deposited(returns, tmp_path):
    c = new(returns, board="returns")
    deposit(returns, c, "framing", tmp_path)
    decide(returns, c, "framing", "revise", "Plus court.")
    assert returns.cards.get(c).awaited == []
    returns.cards.set(c, Change.to_state("go"), HANDLER)
    assert [x.id for x in returns.cards.get(c).awaited] == ["framing"]


@pytest.mark.proves("461:C8")
def test_the_boards_read_sees_a_verdict_asked_again_on_a_board_without_tested(returns, tmp_path):
    c = at_validation(returns, tmp_path, demo=False)
    decide(returns, c, "validation", "fix", "Une note.")
    assert returns.cards.reads.awaiting().cards == []
    returns.cards.set(c, Change.to_state("build"))
    returns.cards.set(c, Change.to_state("validation"))
    assert [(a.card.id, a.word) for a in returns.cards.reads.awaiting().cards] == [(int(c), "awaits")]


# ---- a decision that carries comments (card 349)


@pytest.fixture
def reviewed(auto, tmp_path):
    """A card at its validation: the demo deposited, the Director's verdict awaited."""
    c = new(auto)
    deposit(auto, c, "framing", tmp_path)
    decide(auto, c, "framing", "go")
    auto.cards.set(c, Change.to_state("build"))
    demo = deposit(auto, c, "demo", tmp_path)
    auto.cards.set(c, Change.to_state("review"))
    return c, demo


def with_comments(w, c, decision, option, comments, note="", caller=DIRECTOR):
    return w.cards.write(c, Decide(decision=decision, option=option, note=note, seen=seen_of(w.cards, c), comments=comments), caller)


@pytest.mark.proves("349:C2")
def test_a_decision_carrying_comments_writes_them_then_the_decision_and_takes_the_card_off_the_awaiting(reviewed, auto):
    c, demo = reviewed
    decided = with_comments(auto, c, "validation", "fix", [Comment(artifact=demo.id, text="Le bandeau déborde.")], note="À reprendre.")
    d = auto.cards.get(c)
    assert decided.taken.note == "À reprendre.\n- f.txt : « Le bandeau déborde. »"
    assert d.awaited == [] and [x.text for x in d.decisions][-1] == "Validation : Corriger"
    assert c not in [x.card.id for x in auto.cards.reads.awaiting().cards]


@pytest.mark.proves("349:C3")
def test_the_handler_is_told_the_decision_then_the_comments_in_one_message_that_does_not_say_the_card_stays(reviewed, auto):
    c, demo = reviewed
    before = len(auto.sessions.get("card-1").messages)
    with_comments(auto, c, "validation", "fix", [Comment(artifact=demo.id, text="Trop haut.")], note="À reprendre.")
    [told] = [m.body for m in auto.sessions.get("card-1").messages[before:]]
    assert told.startswith("Décision, Validation : Corriger.\nNote : À reprendre.")
    assert "Retour :\n- f.txt : « Trop haut. »" in told and "la carte ne bouge pas" not in told


@pytest.mark.proves("349:C6")
def test_a_comment_on_the_framing_with_revise_writes_that_decision(auto, tmp_path):
    c = new(auto)
    framing = deposit(auto, c, "framing", tmp_path)
    decided = with_comments(auto, c, "framing", "revise", [Comment(artifact=framing.id, text="Trop large.")])
    assert (decided.taken.option, decided.taken.note) == ("revise", "- f.txt : « Trop large. »")  # the option's note is the comments
    assert auto.cards.get(c).awaited == []


@pytest.mark.proves("349:C7")
def test_a_session_may_not_decide_with_comments_and_the_journal_stays(reviewed, auto):
    c, demo = reviewed
    lines = len(auto.cards.get(c).decisions)
    for caller in (HANDLER, FREE):
        assert kind_of(
            lambda caller=caller: with_comments(auto, c, "validation", "fix", [Comment(artifact=demo.id, text="x")], caller=caller)
        ) == (
            Kind.REFUSED,
            "DIRECTOR_ONLY",
        )
    d = auto.cards.get(c)
    assert len(d.decisions) == lines and [x.id for x in d.awaited] == ["validation"]


def test_a_decision_carrying_comments_has_the_shape_of_a_send(reviewed, auto):
    c, demo = reviewed
    from debussy.card.model import COMMENT_MAX

    many = [Comment(artifact=demo.id, text=str(i)) for i in range(COMMENT_MAX + 1)]
    assert kind_of(lambda: with_comments(auto, c, "validation", "fix", many, note="n")) == (Kind.INVALID, "COMMENT")
    empty = [Comment(artifact=demo.id)]
    assert kind_of(lambda: with_comments(auto, c, "validation", "fix", empty, note="n")) == (Kind.INVALID, "COMMENT")
    assert decide(auto, c, "validation", "ok").taken.green  # no comments: as before


def test_a_decision_with_a_comment_refused_writes_neither_the_comment_nor_the_decision(reviewed, auto):
    c, demo = reviewed
    mark = lambda: len(auto.cards.get(c).artifacts)  # noqa: E731
    journal = auto.cards.get(c).seen
    bad = [Comment(artifact=demo.id, text="ok"), Comment(artifact=9999, text="absent")]
    with pytest.raises(DomainError):
        with_comments(auto, c, "validation", "fix", bad, note="n")
    assert auto.cards.get(c).seen == journal and [x.id for x in auto.cards.get(c).awaited] == ["validation"] and mark()


def test_a_decision_refused_stale_writes_no_comment(reviewed, auto, tmp_path):
    c, demo = reviewed
    read = seen_of(auto.cards, c)
    deposit(auto, c, "demo", tmp_path)  # the gate changed since the reading
    after = auto.cards.get(c).seen
    line = Decide(decision="validation", option="fix", seen=read, comments=[Comment(artifact=demo.id, text="Zorglub")])
    assert kind_of(lambda: auto.cards.write(c, line, DIRECTOR))[1] == "STALE"
    assert auto.cards.get(c).seen == after  # not a line more: neither the comment nor the decision


def test_a_comment_on_a_line_of_a_text_passes_in_a_decision(reviewed, auto, tmp_path):
    c, _ = reviewed
    text = deposit(auto, c, "demo", tmp_path, "t.txt", body="un\ndeux\ntrois")
    decided = with_comments(auto, c, "validation", "fix", [Comment(artifact=text.id, line=2, text="Pourquoi ?")])
    assert "Pourquoi ?" in decided.taken.note


def test_an_option_that_asks_for_a_note_takes_the_comments_for_it(reviewed, auto):
    c, demo = reviewed
    assert kind_of(lambda: decide(auto, c, "validation", "fix")) == (Kind.INVALID, "NOTE")
    assert with_comments(auto, c, "validation", "fix", [Comment(artifact=demo.id, text="Non.")]).taken.note.startswith("- ")


@pytest.mark.proves("461:C7")
def test_a_validation_sent_back_on_its_demo_tells_the_resting_handler_once(returns, tmp_path):
    c = at_validation(returns, tmp_path, demo=True)
    decide(returns, c, "validation", "fix", "Une note.")
    rest(returns)
    returns.cards.sweep()
    rest(returns)
    returns.cards.sweep()
    told = [m.body for m in returns.sessions.get("card-1").messages if "est au repos" in m.body]
    assert len(told) == 1 and "« Validation » attend « La démo » déposé après la ligne" in told[0]


@pytest.mark.parametrize("n", [1, 10])
def test_the_pass_reads_no_activity_of_a_resting_card_already_told_what_it_owes(returns, tmp_path, n):
    cards = [at_validation(returns, tmp_path, demo=True) for _ in range(n)]
    for c in cards:
        decide(returns, c, "validation", "fix", "Une note.")
        rest(returns, f"card-{c}")
    returns.cards.sweep()  # each handler at rest is told what its card owes, which wakes it
    for c in cards:
        rest(returns, f"card-{c}")
    returns.boards.set_capacity("returns", SetCapacity(value=n + 1))  # the ledger moved: the next pass runs
    with returns.ledger.metered() as took:
        returns.cards.sweep()
    assert all(len([m for m in returns.sessions.get(f"card-{c}").messages if "est au repos" in m.body]) == 1 for c in cards)
    assert took.statements <= 36  # what it owes and where it was told; before, the whole activity of the cards at rest too: 59


@pytest.mark.proves("461:C3")
def test_a_verdict_sent_back_with_no_demo_still_names_the_handler_on_the_resting_card(returns, tmp_path):
    c = at_validation(returns, tmp_path, demo=False)
    decide(returns, c, "validation", "fix", "Une note.")
    rest(returns)
    a = returns.cards.get(c).activity
    assert (a.word, a.waits_for, a.waits_on) == ("idle", "handler", "verdict « Validation » : Corriger")
    returns.cards.set(c, Change.to_state("build"))
    returns.cards.set(c, Change.to_state("validation"))
    assert returns.cards.get(c).activity.word == "awaits"
