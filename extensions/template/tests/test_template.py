"""The extension's tests: on the core's public verbs, with its fake agent and an in-memory ledger, no process, no network."""
import debussy_template
from debussy.repository.agent_fake import FakeAgent
from debussy.repository.session_store import SqliteSessionStore
from debussy.service.sessions import Sessions


def sessions():
    return Sessions(SqliteSessionStore(":memory:"), FakeAgent())


def test_the_extension_speaks_as_itself():
    s = sessions()
    told = debussy_template.example(s, "bonjour")
    assert (told.outcome, told.name) == ("started", f"{debussy_template.NAME}-example")
    d = s.get(told.name)
    assert d.session.owner == debussy_template.NAME and d.messages[0].sender == debussy_template.NAME


def test_telling_again_reaches_the_same_session():
    s = sessions()
    first = debussy_template.example(s, "un")
    assert debussy_template.example(s, "deux").outcome == "queued" and s.get(first.name).session.pending == 1
