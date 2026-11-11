"""The Queue brick over HTTP: the jobs, as the brick lists them."""

from debussy.kernel.caller import DIRECTOR


def test_the_queue_lists_its_jobs_with_their_place_and_why_they_wait(client, world):
    assert client.get("/queue/jobs").json() == []
    world.executor.stay = True
    world.queue.submit(["sleep", "5"], "/w", DIRECTOR)
    world.queue.submit(["pnpm", "e2e"], "/w", DIRECTOR)
    first, second = client.get("/queue/jobs").json()
    assert (first["id"], first["state"], first["place"], first["returncode"]) == (1, "running", None, None)
    assert (second["state"], second["owner_name"], second["command"], second["place"]) == ("queued", "director", "pnpm e2e", 1)
    assert second["held_by"] == "1 job en cours sur 1 : en attente d'une place"


def test_the_engines_pass_starts_the_next_job(client, world):
    world.executor.stay = True
    world.queue.submit(["a"], "/w", DIRECTOR)
    world.queue.submit(["b"], "/w", DIRECTOR)
    world.executor.finish(1, 0)
    assert world.debussy.sweep()["queue"].started == 1
    assert [j["state"] for j in client.get("/queue/jobs").json()] == ["done", "running"]
