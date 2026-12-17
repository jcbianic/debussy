"""What the handler hears of the Director (card 119): each act arrives as the Director's own words, with the kind of act and where it
lands, and nothing the relay adds: no « ta carte », no title, no « Relis-la », no command. Through `Cards`, on an in-memory ledger."""

from conftest import seen_of
from debussy.card import Answer, Ask, Comment, Decide, NewCard, Write
from debussy.kernel.caller import DIRECTOR, Caller

TITLE = "Zéphyr introuvable"
HANDLER = Caller("session", "id-0001")

BOARD = """
[board]
name = "Retour"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser le cadrage", note = true }]

[[types.journal]]
id = "line"
label = "Ligne du Directeur"
by = "director"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
demandable = ["framing"]
"""

DAG = (
    "[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n"
    "[[nodes.questions]]\nid = 'q1'\ntext = 'Quelle cible ?'\ncontext = 'Ce qui est demandé.'\n"
    "options = [{id='x',label='X'},{id='y',label='Y'}]\n"
)
FORBIDDEN = ("ta carte", TITLE, "Relis-la", "debussy card show")


def test_no_message_the_handler_gets_of_the_director_carries_the_relay(world, tmp_path):
    world.define("retour", BOARD)
    world.cards.create(NewCard(title=TITLE, board="retour"))
    deposit = lambda type, name, body: world.cards.deposits.deposit("1", type, [_file(tmp_path, name, body)], HANDLER)[0]  # noqa: E731
    framing = deposit("framing", "cadrage.md", "un\ndeux\n")
    plan = deposit("plan", "dag.toml", DAG)
    mails = lambda: [m.body for m in world.sessions.get("card-1").messages]  # noqa: E731
    before = len(mails())

    world.cards.write("1", Answer(artifact=plan.id, question="q1", option="x"), DIRECTOR)
    deposit("framing", "cadrage-v2.md", "un\ndeux\ntrois\n")  # after the answers: the verdict is receivable
    world.cards.write("1", Decide(seen=seen_of(world.cards, "1"), decision="framing", option="revise", note="Encore."), DIRECTOR)
    world.cards.write("1", Ask(required=["framing"]), DIRECTOR)
    world.cards.write("1", Write(kind="line", text="Une ligne."), DIRECTOR)
    world.cards.write("1", Comment(artifact=framing.id, line=2, text="Pourquoi ?"), DIRECTOR)
    world.cards.write("1", Comment(artifact=plan.id, box="a", text="Pense au cache."), DIRECTOR)

    heard = mails()[before:]
    assert len(heard) >= 6
    assert [(w, m) for m in heard for w in FORBIDDEN if w in m] == []


def _file(tmp_path, name, body):
    f = tmp_path / name
    f.write_text(body)
    return f
