"""A request made from a session, end to end through the CLI (ADR 0051): any caller makes one on a post's board, the post is told, and its
master reads and moves its requests with `card list|state`."""

from debussy.session import Start, Tell

LIVRAISON = '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n'


def test_a_session_makes_a_request_and_the_master_reads_and_moves_it(world, cli):
    world.define("livraison", LIVRAISON)
    post = world.post_of("livraison")  # the id of its board of post was emitted: found by its `for`
    asking = {"DEBUSSY_SESSION_ID": world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:7"))).session}
    r = cli("card", "create", "--board", post, "--title", "Un état des lieux", "--brief", "Où en est-on ?", env=asking)
    assert r.exit_code == 0 and r.output.strip() == "created 1 « Un état des lieux »"  # whatever the caller's own card: no guard
    world.cards.sweep()
    told = [m.body for m in world.sessions.get("master-livraison").messages if "t'attend" in m.body]
    assert len(told) == 1 and "`debussy card show --id 1`" in told[0]
    master = {"DEBUSSY_SESSION_ID": world.sessions.get("master-livraison").session.id}
    shown = cli("card", "show", "--id", "1", env=master).output
    assert (
        f"board {post} « Requêtes du Board Master de Livraison »  type requete  state cadrage  by orch" in shown
        and "Où en est-on ?" in shown
    )
    assert "Un état des lieux" in cli("card", "list", "--board", post, env=master).output
    assert cli("card", "state", "--id", "1", "--to", "en-cours", env=master).output.strip() == "state 1 en-cours"
    assert cli("card", "state", "--id", "1", "--to", "fait", env=master).exit_code == 0
    assert cli("card", "state", "--id", "1", "--to", "cadrage", env=master).exit_code == 3  # fait: only back to en-cours
