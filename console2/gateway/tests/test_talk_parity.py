"""Parité v1 / Talk : sur l'état factice de la session, le service lit les mêmes messages, conversations et asks que bin/console (tant que la v1 existe)."""
import pytest
from conftest import HOME, message, put, stamp

from guildery_gateway import mail, v1


@pytest.fixture(scope="module", autouse=True)
def mailbox():
    names = [("pm-q", {"from": "director", "to": "tech", "thread": "dept-tech-20261101-090000", "at": stamp(500), "message_id": "1", "attachments": "a.png, b.png"}, "**Salut** toi\nsuite", "bridge/inbox/processed"),
             ("pm-a", {"from": "tech", "thread": "dept-tech-20261101-090000", "model": "m1", "context": "12"}, "Réponse", "bridge/outbox/sent"),
             ("pm-w", {"from": "ops", "to": "tech", "thread": "scope-9.9.9"}, "d'un dept", "bridge/inbox/to-tech"),
             ("pm-g", {"from": "governor"}, "sans fil", "bridge/outbox"),
             ("pm-ask", {"from": "director", "ask": "abcdef0123", "thread": "ask-abcdef0123", "at": stamp(100)}, "A", "bridge/inbox/processed")]
    for n, meta, body, box in names:
        message(n, meta, body, box)
    put("bridge/conversations/dept-tech-20261101-090000.json", '{"archived": "2026-11-02T10:00:00+01:00"}')
    put("bridge/asks.md", "- [ ] 2026-11-01 Faut-il livrer ? — options: A) oui / B) non — context: c1\n- [x] 2026-10-01 Vieille\n")
    yield
    for n, _, _, box in names:
        (HOME / box / f"{n}.md").unlink(missing_ok=True)
    (HOME / "bridge/conversations/dept-tech-20261101-090000.json").unlink(missing_ok=True)


def test_the_messages_are_the_v1_messages(client):
    want, got = v1.load().messages(), [m.as_dict() for m in mail.service().messages()]
    assert {w["file"] for w in want} >= {"pm-q.md", "pm-w.md", "pm-ask.md"}
    assert got == want


def test_the_conversations_are_the_v1_index(client):
    m = v1.load()
    want = m.thread_index(m.messages(), m.sessions())
    got = mail.service().overview().threads
    assert [t.id for t in got] == [t["id"] for t in want]
    for w, g in zip(want, got):
        assert (g.subject, g.agent, g.count, g.last, g.running, g.answered, g.title, g.archived) == \
            (w["subject"], w["agent"], w["count"], w["last"], w["running"], bool(w["answered"]), w["title"], w["archived"]), w["id"]


def test_the_asks_are_the_v1_asks(client):
    m = v1.load()
    want = m.parse_asks()
    got = mail.service().overview()
    assert [(a.key, a.date, a.question, a.context, a.raw) for a in got.asks] == [(a["key"], a["date"], a["question"], a["context"], a["raw"]) for a in want["open"]]
    assert [(a.key, a.raw) for a in got.closed] == [(a["key"], a["raw"]) for a in want["closed"]]
