def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True and r.json()["v"] == 1   # le détail (uptime, recalcul…) : test_journal.py
