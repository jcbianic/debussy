"""The Queue brick over HTTP: the jobs, as the brick lists them."""


def test_the_queue_lists_its_jobs(client, world):
    assert client.get("/queue/jobs").json() == []
    world.ledger.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES ('director', 'sleep 5', '/w', 'queued', '2026-11-11T10:00:00Z', 1800)"
    )
    [job] = client.get("/queue/jobs").json()
    assert (job["id"], job["state"], job["owner_name"], job["command"], job["returncode"]) == (1, "queued", "director", "sleep 5", None)
