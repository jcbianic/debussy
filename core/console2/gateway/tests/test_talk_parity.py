"""Talk : sur l'état factice de la session, le service lit les messages, conversations et asks que décrit la boîte du module (attentes écrites à la main)."""
import pytest
from conftest import HOME, message, put, stamp

from guildery_gateway import mail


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
    asks = HOME / "bridge/asks.md"
    kept = asks.read_text() if asks.exists() else None   # rendu tel quel : d'autres tests comparent l'arbre
    put("bridge/asks.md", "- [ ] 2026-11-01 Faut-il livrer ? — options: A) oui / B) non — context: c1\n- [x] 2026-10-01 Vieille\n")
    yield
    for n, _, _, box in names:
        (HOME / box / f"{n}.md").unlink(missing_ok=True)
    (HOME / "bridge/conversations/dept-tech-20261101-090000.json").unlink(missing_ok=True)
    asks.unlink(missing_ok=True) if kept is None else asks.write_text(kept)


def test_the_messages_are_the_mailbox_messages(client):
    got = {m["file"]: m for m in (x.as_dict() for x in mail.service().messages()) if m["file"].startswith("pm-")}
    assert set(got) == {"pm-q.md", "pm-a.md", "pm-w.md", "pm-g.md", "pm-ask.md"}
    q = got["pm-q.md"]
    assert (q["from"], q["to"], q["thread"], q["message_id"], q["attachments"], q["body"], q["inbound"], q["handled"], q["via"], q["who"]) == \
        ("director", "tech", "dept-tech-20261101-090000", "1", ["a.png", "b.png"], "**Salut** toi\nsuite", True, True, "discord", "director")
    a = got["pm-a.md"]
    assert (a["from"], a["model"], a["context"], a["inbound"], a["who"], a["body"]) == ("tech", "m1", "12", False, "guildery", "Réponse")
    assert (got["pm-w.md"]["thread"], got["pm-w.md"]["inbound"], got["pm-w.md"]["handled"]) == ("scope-9.9.9", True, False)   # la boîte d'un département : pas lu
    assert got["pm-g.md"]["thread"] == "dept-governor"                                                                          # sans fil : celui du governor
    assert (got["pm-ask.md"]["ask"], got["pm-ask.md"]["thread"]) == ("abcdef0123", "ask-abcdef0123")


def test_the_conversations_are_the_thread_index(client):
    got = {t.id: t for t in mail.service().overview().threads}
    t = got["dept-tech-20261101-090000"]
    assert (t.subject, t.agent, t.count, t.running, t.answered, t.title, t.archived) == \
        ("dept-tech", "tech", 2, False, True, "Salut toi", "2026-11-02T10:00:00+01:00")   # la question et sa réponse ; archivée par son fichier
    t = got["scope-9.9.9"]
    assert (t.subject, t.agent, t.count, t.answered, t.archived) == ("scope-9.9.9", "governor", 1, False, "")
    t = got["ask-abcdef0123"]
    assert (t.agent, t.count, t.answered, t.title) == ("governor", 1, False, "A")


def test_the_asks_are_the_asks_file(client):
    got = mail.service().overview()
    (a,) = [a for a in got.asks if a.date == "2026-11-01"]
    assert (a.date, a.question, a.context, a.raw) == ("2026-11-01", "Faut-il livrer ?", "c1", "2026-11-01 Faut-il livrer ? — options: A) oui / B) non — context: c1")
    assert len(a.key) == 10
    (c,) = [c for c in got.closed if c.raw == "2026-10-01 Vieille"]
    assert len(c.key) == 10
