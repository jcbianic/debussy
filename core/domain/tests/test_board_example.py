"""The example board `docs/examples/self.toml` (ADR 0021) reads with the grammar, and a card goes through it whole: framed, decided on,
built, shown, sent back, validated, landed and delivered, moved by its handler, the Director deciding."""

from pathlib import Path

import pytest

from conftest import seen_of
from debussy.board import grammar
from debussy.card import Answer, Change, Decide, NewCard, Progress, Write
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

EXAMPLES = Path(__file__).resolve().parents[3] / "docs" / "examples"
EXAMPLE = EXAMPLES / "self.toml"
TAILLES = EXAMPLES / "tailles.toml"
HANDLER = Caller("session", "id-0001")  # the first card's handler, the world's first session


def test_the_example_board_reads_and_a_card_goes_through_it_whole(world, tmp_path):
    b = world.define("self", EXAMPLE.read_text())
    assert [s.id for s in b.states] == ["framing", "build", "validation", "landing", "delivered", "closed"]
    assert b.types[0].handler is not None and [x.id for x in b.types[0].decisions] == ["framing", "validation"]
    assert [s.id for s in b.states if s.end] == ["delivered", "closed"] and b.activity.late == 60
    assert b.watch is not None and (b.watch.steward.function, b.watch.stalled, b.watch.pool) == ("task-steward", 30, 5)
    c = str(world.cards.create(NewCard(title="Une idée", board="self")).id)
    assert world.cards.get(c).handler is not None

    def deposit(type):
        f = tmp_path / f"{type}.md"
        f.write_text(type)
        world.cards.deposits.deposit(c, type, [f], HANDLER)

    def move(to):
        return world.cards.set(c, Change.to_state(to), HANDLER).state

    def decide(decision, option, note=""):
        world.cards.write(c, Decide(seen=seen_of(world.cards, c), decision=decision, option=option, note=note), DIRECTOR)

    deposit("framing")
    assert [x.id for x in world.cards.get(c).awaited] == ["framing"]
    decide("framing", "revise", "Plus petit.")
    with pytest.raises(DomainError):
        move("build")  # not green: the handler reframes
    deposit("framing")
    decide("framing", "go")
    assert move("build") == "build"
    with pytest.raises(DomainError):
        move("validation")  # no demo yet
    deposit("demo")
    assert move("validation") == "validation"
    decide("validation", "fix", "Le bouton est mal placé.")
    assert move("build") == "build"
    deposit("demo")
    assert move("validation") == "validation"
    decide("validation", "ok")
    with pytest.raises(DomainError):
        move("landing")  # the Director validated, but no pull request is declared on the card yet
    world.cards.deposits.deposit(c, "pr", caller=HANDLER, url="https://github.com/acme/produit/pull/12", title="Une idée")
    assert move("landing") == "landing" and move("delivered") == "delivered"
    with pytest.raises(DomainError):
        move("closed")  # a card delivered is not closed afterwards


def test_the_boards_the_core_ships_read():
    from debussy.board import poste

    shipped = [*EXAMPLES.glob("*.toml")]
    assert len(shipped) == 7
    for file in shipped:
        grammar.parse(file.read_text(encoding="utf-8"))
    grammar.parse(poste.TEXT)


def test_the_boards_the_core_ships_delegate_by_agent_delegate():
    shipped = [*EXAMPLES.glob("*.toml")]
    for file in shipped:
        assert "session tell --create" not in file.read_text(encoding="utf-8"), file.name
    for name in ("self.toml", "meta.toml"):
        assert "debussy agent delegate" in (EXAMPLES / name).read_text(encoding="utf-8")


def test_the_release_board_reads_whole_and_the_question_of_a_card_is_answered_by_naming_it(world):
    """The release board reads whole; its cards' questions wait for their answer (`answers`)."""
    cards = (EXAMPLES / "release.toml").read_text()
    assert [k.answers for t in grammar.parse(cards).cards.types for k in t.journal] == ["", "question"]
    world.define("release", cards)
    c = str(world.cards.create(NewCard(title="Une idée", board="release")).id)
    asked = world.cards.write(c, Write(kind="question", text="Une page ou deux ?"), HANDLER).entry
    assert [(w.id, w.kind) for w in world.cards.get(c).waiting] == [(asked.id, "question")]
    assert world.cards.get(c).activity.word == "asks"
    world.cards.write(c, Write(kind="answer", text="Une seule.", to=asked.id), DIRECTOR)
    assert world.cards.get(c).waiting == [] and world.cards.get(c).activity.word == "running"


def test_the_handler_of_the_example_board_asks_the_director_by_a_question_in_the_journal(world):
    """A card of the `self` board that asks waits for the Director (`debussy card awaiting`) until he answers: a `progress` alone says nothing."""
    world.define("self", EXAMPLE.read_text())
    c = str(world.cards.create(NewCard(title="Une idée", board="self")).id)
    world.cards.write(c, Progress(text="J'attends le feu vert."), HANDLER)
    assert world.cards.get(c).activity.word not in ("asks", "awaits")
    asked = world.cards.write(c, Write(kind="question", text="Conflit de fond : lequel garder ?"), HANDLER).entry
    assert world.cards.get(c).activity.word == "asks"
    world.cards.write(c, Write(kind="answer", text="Celui de #341.", to=asked.id), DIRECTOR)
    assert world.cards.get(c).waiting == [] and world.cards.get(c).activity.word not in ("asks", "awaits")


def test_the_example_board_keeps_a_card_out_of_a_step_until_what_the_director_demanded_for_it_is_deposited(world, tmp_path):
    from debussy.card import Ask

    world.define("self", EXAMPLE.read_text())
    c = str(world.cards.create(NewCard(title="Une idée", board="self", ask=Ask(to="validation", required=["postmortem"]))).id)

    def deposit(type):
        f = tmp_path / f"{type}.md"
        f.write_text(type)
        world.cards.deposits.deposit(c, type, [f], HANDLER)

    deposit("framing")
    world.cards.write(c, Decide(seen=seen_of(world.cards, c), decision="framing", option="go"), DIRECTOR)
    world.cards.set(c, Change.to_state("build"), HANDLER)
    deposit("demo")
    with pytest.raises(DomainError) as e:
        world.cards.set(c, Change.to_state("validation"), HANDLER)
    assert "les artefacts demandés" in e.value.why
    deposit("postmortem")
    assert world.cards.set(c, Change.to_state("validation"), HANDLER).state == "validation"


class Sized:
    """A card of the three-sizes board `tailles.toml`, moved by the Director, whose files are deposited as it goes."""

    def __init__(self, world, tmp_path, type):
        self.world, self.tmp = world, tmp_path
        world.define("tailles", TAILLES.read_text())
        self.c = self.new("Une idée", type)

    def new(self, title, type=""):
        return str(self.world.cards.create(NewCard(title=title, board="tailles", type=type)).id)

    def deposit(self, type, card=""):
        f = self.tmp / f"{type}.md"
        f.write_text(type)
        self.world.cards.deposits.deposit(card or self.c, type, [f], DIRECTOR)

    def move(self, to, card=""):
        return self.world.cards.set(card or self.c, Change.to_state(to), DIRECTOR).state

    def decide(self, decision, option):
        self.world.cards.write(self.c, Decide(seen=seen_of(self.world.cards, self.c), decision=decision, option=option), DIRECTOR)

    def decide_on(self, card, decision, option):
        self.world.cards.write(card, Decide(seen=seen_of(self.world.cards, card), decision=decision, option=option), DIRECTOR)

    def frame_all(self, *cards):
        for n in cards:
            if self.world.cards.get(str(n)).card.type == "m":
                self.deposit("framing", str(n))
                self.decide_on(str(n), "framing", "go")

    def awaited(self):
        return [x.id for x in self.world.cards.get(self.c).awaited]

    def refused(self, to):
        with pytest.raises(DomainError):
            self.move(to)


def test_a_small_card_goes_to_delivered_with_no_framing_verdict_and_never_returns_to_build(world, tmp_path):
    s = Sized(world, tmp_path, "s")
    assert world.cards.get(s.c).card.type == "s" and s.awaited() == []
    s.refused("go")  # no Go on a small card's path
    s.deposit("plan")
    assert s.move("build") == "build"  # nothing was decided on its framing
    s.refused("validation")  # no demo yet
    s.deposit("demo")
    assert s.move("validation") == "validation" and s.awaited() == ["validation"]
    s.refused("build")  # one passage only: a fix is a new card, or a larger size
    s.decide("validation", "ok")
    s.refused("landing")  # no pull request declared yet
    world.cards.deposits.deposit(s.c, "pr", caller=DIRECTOR, url="https://github.com/acme/produit/pull/12", title="Une idée")
    assert s.move("landing") == "landing" and s.move("delivered") == "delivered"


def test_a_small_card_that_becomes_medium_in_validation_is_framed_and_given_its_go_before_building(world, tmp_path):
    s = Sized(world, tmp_path, "s")
    s.deposit("plan")
    s.move("build")
    s.deposit("demo")
    s.move("validation")
    assert world.cards.set(s.c, Change.to_type("m"), DIRECTOR).type == "m"
    s.refused("build")  # a medium card builds on a framing verdict, which this one never had
    assert s.move("framing") == "framing"
    s.deposit("framing")
    assert s.move("go") == "go"
    s.refused("build")  # the verdict is not taken yet
    s.decide("framing", "go")
    assert s.move("build") == "build"


def test_a_medium_card_does_not_await_the_size_and_a_card_to_size_does(world, tmp_path):
    medium = Sized(world, tmp_path, "m")
    assert medium.awaited() == []
    medium.deposit("triage")
    assert medium.awaited() == []  # the triage of a medium card proposes, the Director has nothing to settle
    medium.deposit("framing")
    assert medium.awaited() == ["framing"]
    tri = Sized(world, tmp_path, "tri")
    tri.refused("go")  # no triage yet
    tri.deposit("triage")
    assert tri.awaited() == ["taille"]
    tri.refused("go")  # the size is not settled
    tri.decide("taille", "l")
    assert tri.awaited() == [] and tri.move("go") == "go"


def test_a_large_card_enters_validation_once_its_sub_cards_have_ended_and_never_builds(world, tmp_path):
    from debussy.card import Split, SubCard

    s = Sized(world, tmp_path, "l")
    s.refused("build")  # not on its path
    first, second = (x.id for x in world.cards.split(s.c, Split(cards=[SubCard(title="Un", type="s"), SubCard(title="Deux", type="m")])))
    s.frame_all(first, second)
    s.refused("ongoing")  # card 573: a mother does not go ahead of her sub-cards, still at framing
    world.ledger.db.execute("UPDATE cards SET state='ongoing' WHERE id=?", (int(s.c),))  # as a mother of before 573 left it
    s.refused("validation")  # both sub-cards work
    s.move("closed", str(first))
    s.refused("validation")  # one still works
    s.move("closed", str(second))
    # card 573 (T2): the first one ended, the mother was brought back to the second's framing; her path skips what it walks (T4 widens it)
    world.ledger.db.execute("UPDATE cards SET state='ongoing' WHERE id=?", (int(s.c),))
    assert s.move("validation") == "validation"
    s.refused("build")
    assert s.move("delivered") == "delivered"


def test_a_large_card_goes_on_once_its_sub_cards_are_framed(world, tmp_path):
    from debussy.card import Split, SubCard

    s = Sized(world, tmp_path, "l")
    first, _ = (x.id for x in world.cards.split(s.c, Split(cards=[SubCard(title="Un", type="m"), SubCard(title="Deux", type="s")])))
    s.refused("ongoing")  # the medium one is not framed
    s.deposit("framing", str(first))
    s.decide_on(str(first), "framing", "go")
    # a small one has no framing verdict: it counts. The mother is still held by the bounds of her sub-cards, at `framing` (card 573):
    # `tailles.toml`'s `l` path skips the states they walk, so this board needs widening (card 573, T4).
    with pytest.raises(DomainError) as e:
        s.move("ongoing")
    assert e.value.code == "BOUNDS"


META = EXAMPLES / "meta.toml"  # the example of a board whose cards keep their references under « Liens »


def test_the_default_board_shelves_a_notion_page_under_links_and_nothing_under_the_pull_request(world):
    """Card 133, criterion 6: on the default board, a link deposited `--type link` goes under « Références » → « Liens », never under
    « La PR »; the type « Liens » empty says its description, as every empty type does."""
    world.define("meta", META.read_text(encoding="utf-8"))
    c = str(world.cards.create(NewCard(title="Une idée", board="meta")).id)

    def shelf():
        return {(g.label, t.type): t for g in world.cards.get(c).groups for t in g.types}

    empty = shelf()[("Références", "link")]
    assert (empty.label, empty.form, empty.count) == ("Liens", "link", 0)
    assert empty.description == "Pages Notion, artefacts Claude, toute référence utile à la carte."
    page = "https://www.notion.so/acme/Feuille-de-route-2b41"
    a = world.cards.deposits.deposit(c, "link", caller=HANDLER, url=page, title="Feuille de route")[0]
    held = shelf()
    assert held[("Références", "link")].count == 1 and held[("Livraison", "pr")].count == 0
    assert [(x.id, x.kind) for x in world.cards.links(c).links] == [(a.id, "notion")]


def test_the_brief_of_the_default_work_type_says_the_links_type_and_where_a_reference_goes():
    """The handler reads « Liens » among its artifacts, under « La PR » the sentence that sends any other reference there."""
    from debussy.board import prompts

    work = next(t for t in grammar.parse(META.read_text(encoding="utf-8")).cards.types if t.id == "work")
    text = prompts.card_type(work)
    assert "- `link` Liens (un lien)\n  Pages Notion, artefacts Claude, toute référence utile à la carte." in text
    assert "- `pr` La PR (un lien)\n  La PR de livraison. Une autre référence (Notion, Claude…) se dépose sous `link`." in text
    link = next(a for a in work.artifacts if a.id == "link")
    assert not link.optional  # an optional type hides while empty: this one says its description


def test_the_sizes_board_declares_the_figures_it_tracks():
    usual = grammar.parse(TAILLES.read_text()).targets.usual
    assert [(u.name, u.side, u.low, u.high) for u in usual] == [("coverage", "low", 80.0, None), ("debts", "high", None, None)]


@pytest.mark.proves("424:C5")
def test_a_design_card_does_not_end_without_a_handoff_deposited_and_decided_green(world, tmp_path):
    world.define("design", (EXAMPLES / "handoff-design.toml").read_text())
    c = str(world.cards.create(NewCard(title="Maquette paiement", board="design")).id)

    def deposit():
        f = tmp_path / "remise.md"
        f.write_text("Les écrans de paiement.")
        world.cards.deposits.deposit(c, "remise", [f], HANDLER)

    def decide(option, note=""):
        world.cards.write(c, Decide(seen=seen_of(world.cards, c), decision="remise", option=option, note=note), DIRECTOR)

    def end():
        return world.cards.set(c, Change.to_state("delivered"), HANDLER).state

    world.cards.set(c, Change.to_state("design"), HANDLER)
    with pytest.raises(DomainError):
        end()  # no handoff
    deposit()
    with pytest.raises(DomainError):
        end()  # deposited, not decided
    decide("redo", "Il manque l'état d'erreur.")
    with pytest.raises(DomainError):
        end()  # a red verdict
    deposit()
    decide("ok")
    assert end() == "delivered"


def test_a_backend_card_waits_for_the_reception_questionnaire_then_the_directors_go(world, tmp_path):
    world.define("backend", (EXAMPLES / "handoff-backend.toml").read_text())
    c = str(world.cards.create(NewCard(title="API de paiement", board="backend")).id)

    def build():
        return world.cards.set(c, Change.to_state("build"), HANDLER).state

    with pytest.raises(DomainError):
        build()  # nothing received yet
    f = tmp_path / "reception.toml"
    f.write_text(
        '[[questions]]\nid = "ecrans"\ntext = "Les écrans sont-ils tous couverts ?"\ncontext = "La remise liste ses écrans."\n'
        'options = [{ id = "yes", label = "Oui" }, { id = "no", label = "Non" }]\n'
    )
    [q] = world.cards.deposits.deposit(c, "reception", [f], HANDLER)
    with pytest.raises(DomainError):
        build()  # no Go
    with pytest.raises(DomainError):  # the Director's go is not receivable while the questionnaire waits
        world.cards.write(c, Decide(seen=seen_of(world.cards, c), decision="go", option="go"), DIRECTOR)
    world.cards.write(c, Answer(artifact=q.id, question="ecrans", option="yes"), DIRECTOR)
    world.cards.write(c, Decide(seen=seen_of(world.cards, c), decision="go", option="go"), DIRECTOR)
    assert build() == "build"


@pytest.mark.proves("442:C4")
def test_a_resume_card_is_born_in_review_and_delivered_with_its_demo_and_its_pr(world, tmp_path):
    from debussy.card import Pulled
    from debussy.git import Pull

    world.define("reprise", (EXAMPLES / "reprise.toml").read_text())
    url = "https://github.com/acme/produit/pull/42"
    world.on_pulls[url] = Pull("open", "Reprendre le tableau", "equipe/tableau", "main", body="Le contexte.")
    c = str(world.cards.create(Pulled(board="reprise", pull="42", type="reprise")).id)
    assert world.cards.get(c).card.state == "review"
    f = tmp_path / "demo.md"
    f.write_text("demo")
    world.cards.deposits.deposit(c, "demo", [f], DIRECTOR)
    assert world.cards.set(c, Change.to_state("validation"), DIRECTOR).state == "validation"
    world.cards.write(c, Decide(seen=seen_of(world.cards, c), decision="validation", option="ok"), DIRECTOR)
    world.cards.deposits.deposit(c, "pr", caller=DIRECTOR, url=url, title="Reprendre le tableau")
    assert world.cards.set(c, Change.to_state("landing"), DIRECTOR).state == "landing"
    assert world.cards.set(c, Change.to_state("delivered"), DIRECTOR).state == "delivered"


@pytest.mark.proves("473:C8")
def test_the_resume_example_declares_its_walkthrough_and_its_review(world):
    board = world.define("reprise", (EXAMPLES / "reprise.toml").read_text())
    reprise = next(t for t in board.types if t.id == "reprise")
    by_id = {a.id: a for a in reprise.artifacts}
    assert by_id["visite"].walkthrough and by_id["visite"].form == "file"
    assert by_id["revue"].findings and by_id["revue"].form == "file"
