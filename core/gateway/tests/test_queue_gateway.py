"""The Queue brick over HTTP: the jobs, as the brick lists them."""

from debussy.kernel.caller import DIRECTOR, Caller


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


# --- one job, its output, its cancelling, the instance's ceilings, a board's share and steps


def test_a_job_is_read_with_its_place_and_why_it_waits_and_an_unknown_one_is_404(client, world):
    world.executor.stay = True
    world.queue.submit(["a"], "/w", DIRECTOR)
    world.queue.submit(["b"], "/w", DIRECTOR)
    job = client.get("/queue/jobs/2").json()
    assert (job["state"], job["place"], job["held_by"], job["requested_at"]) == (
        "queued",
        1,
        "1 job en cours sur 1 : en attente d'une place",
        job["requested_at"],
    )
    gone = client.get("/queue/jobs/99")
    assert gone.status_code == 404 and gone.json()["code"] == "JOB"


def test_the_output_of_a_job_is_read_from_an_offset_by_a_verb_of_its_own(client, world):
    world.executor.stay = True
    world.queue.submit(["a"], "/w", DIRECTOR)
    world.executor.say(1, "one\n")
    first = client.get("/queue/jobs/1/output").json()
    world.executor.say(1, "two\n")
    rest = client.get("/queue/jobs/1/output", params={"offset": first["offset"]}).json()
    assert (first["text"], rest["text"]) == ("one\n", "two\n")
    assert client.get("/queue/jobs/99/output").status_code == 404
    assert client.get("/queue/jobs/1/output", params={"offset": -1}).status_code == 422


def test_a_job_is_cancelled_as_the_director_and_an_ended_one_is_409(client, world):
    world.executor.stay = True
    world.queue.submit(["a"], "/w", DIRECTOR)
    waiting = world.queue.submit(["b"], "/w", Caller("session", "ab12"))  # the Director cancels the job of any owner
    done = client.post(f"/queue/jobs/{waiting.id}/cancel")
    assert done.status_code == 200 and done.json()["state"] == "cancelled"
    again = client.post(f"/queue/jobs/{waiting.id}/cancel")
    assert again.status_code == 409 and again.json()["code"] == "ENDED"
    assert client.post("/queue/jobs/99/cancel").status_code == 404
    assert client.post("/queue/jobs/1/cancel").json()["state"] == "cancelled" and world.executor.stopped


def test_the_instances_ceilings_are_read_and_set_as_the_director_within_their_bounds(client, world):
    c = client.get("/queue/ceilings").json()
    assert (c["cap"], c["cap_source"], c["timeout_s"], c["hold_at"], c["cap_max"], c["timeout_min"]) == (1, "default", 1800, "bad", 8, 60)
    put = client.put("/queue/ceilings", json={"cap": 3, "timeout_s": 600, "hold_at": "warn"})
    assert put.status_code == 200 and (put.json()["cap"], put.json()["cap_source"], put.json()["hold_at"]) == (3, "ledger", "warn")
    assert world.queue.ceilings().cap == 3  # the pass reads it, with no restart
    assert client.put("/queue/ceilings", json={"reset": ["cap", "hold_at"]}).json()["cap_source"] == "default"
    mem = client.put("/queue/ceilings", json={"mem_mib": 8192}).json()
    assert (mem["mem_mib"], mem["mem_source"], mem["mem_min_mib"], mem["mem_max_mib"]) == (8192, "ledger", 64, 1 << 20)
    assert client.put("/queue/ceilings", json={"reset": ["mem"]}).json()["mem_source"] == "default"


def test_a_ceiling_out_of_its_bounds_or_badly_asked_is_422_and_writes_nothing(client, world):
    for body, code in (
        ({"cap": 9}, "CAP"),
        ({"timeout_s": 59}, "TIMEOUT"),
        ({"hold_at": "hot"}, "HOLD_AT"),
        ({"mem_mib": 32}, "MEM"),
        ({}, "CEILINGS"),
        ({"cap": 2, "reset": ["cap"]}, "CEILINGS"),
    ):
        r = client.put("/queue/ceilings", json=body)
        assert r.status_code == 422 and r.json()["code"] == code, body
    assert client.put("/queue/ceilings", json={"cap": True}).status_code == 422  # not coerced to a cap of 1
    assert client.put("/queue/ceilings", json={"cap": "two"}).status_code == 422
    assert client.put("/queue/ceilings", json={"mem_mib": "8G"}).status_code == 422  # sizes are the CLI's; the wire takes MiB
    assert world.queue.ceilings().cap_source == "default"


def test_a_boards_share_of_the_queue_and_its_test_steps_are_read_on_its_routes(client, world):
    world.define("alpha", BOARD)
    assert client.get("/boards/alpha/queue-share").json() == {"board": "alpha", "share": 0}
    put = client.put("/boards/alpha/queue-share", json={"value": 2})
    assert put.status_code == 200 and put.json() == {"board": "alpha", "share": 2}
    assert world.boards.queue_share("alpha") == 2
    assert client.put("/boards/alpha/queue-share", json={"value": 100}).status_code == 422
    steps = client.get("/boards/alpha/test").json()
    assert [(s["id"], s["argv"], s["cwd"], s["heavy"]) for s in steps] == [("pytest", ["uv", "run", "pytest"], "core", True)]
    for path in ("/boards/nope/queue-share", "/boards/nope/test"):
        assert client.get(path).status_code == 404
    assert client.put("/boards/nope/queue-share", json={"value": 1}).status_code == 404


BOARD = """
[board]
name = "Alpha"

[[states]]
id = "todo"

[[test]]
id = "pytest"
run = "uv run pytest"
cwd = "core"
heavy = true
"""


def test_the_polled_list_is_bounded_to_the_last_ended_jobs(client, world):
    for _ in range(3):
        world.queue.submit(["x"], "/w", DIRECTOR)
        world.queue.sweep()
    assert [j["id"] for j in client.get("/queue/jobs").json()] == [1, 2, 3]
    assert [j["id"] for j in client.get("/queue/jobs", params={"history": 1}).json()] == [3]
    assert client.get("/queue/jobs", params={"history": 501}).status_code == 422


def test_the_line_is_paused_and_resumed_by_the_director(client, world):
    assert client.get("/queue/ceilings").json()["paused_at"] is None
    paused = client.post("/queue/pause")
    assert paused.status_code == 200 and paused.json()["paused_at"] is not None
    assert client.get("/queue/ceilings").json()["paused_at"] == paused.json()["paused_at"]
    world.queue.submit(["a"], "/w", DIRECTOR)
    job = client.get("/queue/jobs/1").json()
    assert (job["state"], job["held_by"]) == ("queued", "file en pause")
    resumed = client.post("/queue/resume")
    assert resumed.status_code == 200 and resumed.json()["paused_at"] is None
    assert client.get("/queue/jobs/1").json()["state"] == "running"


def test_without_an_offset_the_output_is_read_from_its_end_and_a_window_over_a_mebibyte_is_refused(client, world):
    world.executor.stay = True
    world.queue.submit(["a"], "/w", DIRECTOR)
    world.executor.say(1, "0123456789")
    end = client.get("/queue/jobs/1/output", params={"limit": 4}).json()
    assert (end["text"], end["start"], end["offset"], end["size"]) == ("6789", 6, 10, 10)
    assert client.get("/queue/jobs/1/output").json()["text"] == "0123456789"  # the window is 1 MiB by default
    assert client.get("/queue/jobs/1/output", params={"offset": 2, "limit": 3}).json()["text"] == "234"
    assert client.get("/queue/jobs/1/output", params={"limit": (1 << 20) + 1}).status_code == 422
    assert client.get("/queue/jobs/1/output", params={"limit": 0}).status_code == 422


def test_the_raw_output_is_the_whole_file_in_chunks_with_no_path_in_the_answer(client, world):
    world.executor.stay = True
    world.queue.submit(["a"], "/w", DIRECTOR)
    text = "é€😀 ligne\n" * 20_000  # several 64 KiB chunks, cut on characters
    world.executor.say(1, text)
    raw = client.get("/queue/jobs/1/output/raw")
    assert raw.status_code == 200
    assert raw.content == text.encode()
    assert raw.headers["content-type"] == "text/plain; charset=utf-8"
    assert raw.headers["content-disposition"] == 'inline; filename="job-1.out"'
    assert "/" not in raw.headers["content-disposition"].replace("inline;", "") and "jobs" not in str(raw.headers)
    assert client.get("/queue/jobs/99/output/raw").status_code == 404
