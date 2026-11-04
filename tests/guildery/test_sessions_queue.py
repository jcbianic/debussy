"""Sessions.open's gate: the gap between chantiers, the machine, the queue of the starts that wait (runtime/spawn-queue/,
the files bin/spawn-drain reads) and the pool of improve-* sessions (runtime/pool/improve/, runtime/improve-queue/)."""
import json
import shutil
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.host import Load  # noqa: E402
from guildery.service.sessions import SessionError  # noqa: E402

from tests.guildery.test_sessions import CONF, Case  # noqa: E402


class Gate(Case):
    def setUp(self):
        super().setUp()
        self.build(CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="180"\nVERIFY_FREE_ROLES="shaper"'))

    def last_start(self, ago_s: int) -> None:
        self.put("runtime/sessions/0000aaaa.json", {"id": "0000aaaa", "role": "build-6", "status": "done", "worker": True,
                                                    "started_at": (self.now - timedelta(seconds=ago_s)).isoformat()})

    def queued(self) -> list:
        return sorted((self.home / "runtime/spawn-queue").glob("*.json"))

    def refused(self, role="build-8", **kw) -> SessionError:
        with self.assertRaises(SessionError) as c:
            self.svc.open(role, "Travail.", **kw)
        for entry in self.queued()[:0]:
            entry.unlink()
        return c.exception

    def drain(self) -> None:
        """The tick started everything that waited."""
        for p in (self.home / "runtime/spawn-queue").glob("*"):
            p.unlink()
        self.now += timedelta(seconds=200)

    def test_a_chantier_started_within_the_gap_waits_in_the_queue_and_the_tick_starts_it(self):
        self.last_start(60)
        e = self.refused(items=("issue-8",), replay=("--item", "issue-8"))
        self.assertEqual(e.code, 3)
        self.assertIn("dernier chantier démarré il y a 60s (SPAWN_GAP_S 180)", str(e))
        self.assertIn("Le tick le démarre à son tour", str(e))
        [entry] = self.queued()
        doc = json.loads(entry.read_text())
        self.assertEqual({k: doc[k] for k in ("role", "reason", "args")},
                         {"role": "build-8", "reason": "dernier chantier démarré il y a 60s (SPAWN_GAP_S 180)", "args": ["--item", "issue-8"]})
        self.assertEqual(doc["queued_at"], "2026-11-03T13:00:00+01:00")
        self.assertTrue(entry.name.endswith("-build-8.json") and entry.name.startswith("20261103T120000-"))
        self.assertEqual((entry.parent / doc["prompt"]).read_text(), "Travail.\n")
        self.assertIn("spawn-queue: build-8 en attente", (self.home / "runtime/logs/tick.log").read_text())
        self.assertEqual(self.agent.launches, [])
        # The gap passed: the tick's start (queued=<entry>) goes through, the entry is the tick's to remove.
        self.last_start(600)
        s = self.svc.open("build-8", "Travail.", queued=entry.name)
        self.assertTrue(s.running)
        self.assertEqual(len(self.queued()), 1)

    def test_first_come_first_served_while_the_queue_holds_an_entry(self):
        self.last_start(60)
        self.refused("review-7")
        self.last_start(600)   # the gate is open, the queue is not empty
        e = self.refused("build-8")
        self.assertIn("file de démarrage non vide (1 en attente avant lui)", str(e))
        self.assertEqual(len(self.queued()), 2)
        # --force, a release-manager-* and the upkeep start past it.
        self.assertTrue(self.svc.open("build-9", "x", force=True).running)
        self.now += timedelta(seconds=200)   # the forced start's gap is over
        self.assertTrue(self.svc.open("release-manager-1.5.1", "x").running)
        self.assertTrue(self.svc.open("governor", "x").running)

    def test_a_start_held_again_stays_in_its_entry_and_is_not_queued_twice(self):
        self.last_start(60)
        self.refused("build-8")
        [entry] = self.queued()
        e = self.refused("build-8", queued=entry.name)
        self.assertEqual(e.code, 3)
        self.assertIn(f"it stays in runtime/spawn-queue/{entry.name}", str(e))
        self.assertEqual(self.queued(), [entry])

    def test_an_open_gate_starts_and_the_record_closes_it_for_the_next_one(self):
        self.last_start(600)
        self.assertTrue(self.svc.open("build-8", "x").running)
        self.assertEqual(self.queued(), [])
        self.assertEqual(self.refused("build-9").code, 3)   # started a moment ago: the gap holds

    def test_a_cloud_chantier_and_an_unreadable_gap(self):
        self.last_start(10)
        self.branches["/w"] = type(self.git("/w"))("7-fix")
        self.assertEqual(self.svc.open("build-8", "x", cwd="/w", cloud=True).agent, "claude-cloud")
        self.build(CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="soon"'))
        self.assertIn("SPAWN_GAP_S illisible (soon)", str(self.refused()))

    def test_an_empty_prompt_is_not_queued(self):
        self.last_start(60)
        with self.assertRaises(SessionError) as c:
            self.svc.open("build-8", "  ")
        self.assertEqual((c.exception.code, self.queued()), (2, []))

    def test_the_machine_must_keep_up(self):
        self.last_start(600)
        cases = {"load": (Load(14.0, 4, False, None), "file de vérif 0, charge 3.5/cœur"),
                 "unreadable load": (Load(None, 4, False, None), "charge ?/cœur"),
                 "cpu pressure": (Load(1.0, 4, True, 80.0), "file de vérif 0, charge 0.2/cœur, attente CPU 80 %"),
                 "unreadable pressure": (Load(1.0, 4, True, None), "attente CPU ? %")}
        for name, (load, said) in cases.items():
            with self.subTest(name):
                self.host._load = load
                self.assertIn("machine saturée (", str(self.refused()))
                self.assertIn(said, json.loads(self.queued()[0].read_text())["reason"])
                self.drain()
        self.host._load = Load(1.0, 4, True, 10.0)
        self.assertTrue(self.svc.open("build-8", "x").running)

    def test_the_verify_queue_counts_unless_it_is_stopped_or_the_role_adds_nothing(self):
        self.last_start(600)
        for i in range(5):
            self.put(f"runtime/verify/queue/{i}.json", {})
        self.assertIn("machine saturée (file de vérif 5, charge 0.0/cœur)", str(self.refused()))
        self.drain()
        self.assertTrue(self.svc.open("shaper-1", "x").running)     # VERIFY_FREE_ROLES
        self.now += timedelta(seconds=200)
        self.put("operating/NO_VERIFY", "")
        self.assertTrue(self.svc.open("build-8", "x").running)      # a stopped queue that grows uses no CPU
        self.now += timedelta(seconds=200)
        self.host._load = Load(99.0, 4)
        self.assertIn("file de vérif à l'arrêt, charge 24.8/cœur", str(self.refused("build-9")))


    def test_a_verify_queue_never_created_is_an_empty_one_not_an_unknown_one(self):
        self.last_start(600)
        shutil.rmtree(self.home / "runtime/verify", ignore_errors=True)   # the verify module is off: the folder was never made
        self.assertTrue(self.svc.open("build-8", "x").running)


class Pool(Case):
    def mark(self, pid: int) -> None:
        self.put(f"runtime/pool/improve/{pid}", "")

    def refused(self) -> SessionError:
        with self.assertRaises(SessionError) as c:
            self.svc.open("improve-d1", "Go.")
        return c.exception

    def test_a_start_leaves_a_marker_named_by_the_runner_and_its_end_frees_it(self):
        s = self.svc.open("improve-d1", "Go.")
        marks = [p.name for p in (self.home / "runtime/pool/improve").glob("*")]
        self.assertEqual(marks, ["4001"])   # the runner's pid, not the spawner's
        self.agent.finish(s.id, result="ok")
        self.svc.control.finish(s.id, 0, 4001)
        self.assertEqual(list((self.home / "runtime/pool/improve").glob("*")), [])

    def test_improve_running_at_its_cap_queues_the_go_once(self):
        self.live |= {101, 102, 103}
        for pid in self.live:
            self.mark(pid)
        e = self.refused()
        self.assertEqual(e.code, 3)
        self.assertIn("pool plein pour l'auto-amélioration (3/3, total 3/13) : ton Go est mis en file, ne relance pas", str(e))
        go = self.home / "runtime/improve-queue/d1"
        first = go.read_text()
        self.now += timedelta(minutes=5)
        self.refused()
        self.assertEqual(go.read_text(), first)   # the first refusal's date kept
        self.live.discard(103)
        self.assertTrue(self.svc.open("improve-d1", "Go.").running)
        self.assertFalse(go.exists())

    def test_chantiers_running_count_in_the_global_pool_and_a_dead_marker_is_ignored(self):
        self.mark(900)   # nobody lives there
        for i in range(13):
            self.put(f"runtime/sessions/w{i}.json", {"id": f"w{i}", "role": "build", "status": "running", "worker": True, "started_at": "2026-11-03T10:00:00+01:00"})
        self.assertIn("(0/3, total 13/13)", str(self.refused()))

    def test_a_card_at_the_cap_is_refused_as_pool_and_writes_nothing_in_the_improve_queue(self):
        self.live |= {101, 102, 103}
        for pid in self.live:
            self.mark(pid)
        with self.assertRaises(SessionError) as c:
            self.svc.open("card-d1", "Go.")
        self.assertEqual((c.exception.code, c.exception.cause), (3, "POOL"))
        self.assertIn("la carte orchestrée repart à la passe suivante du tick", str(c.exception))
        self.assertFalse((self.home / "runtime/improve-queue").exists() and list((self.home / "runtime/improve-queue").glob("*")))

    def test_a_card_admitted_takes_a_place_in_the_pool(self):
        s = self.svc.open("card-d1", "Go.")
        self.assertEqual([p.name for p in (self.home / "runtime/pool/improve").glob("*")], ["4001"])
        self.assertEqual(s.role, "card-d1")

    def test_an_improve_at_the_cap_still_queues_its_go_beside_a_card(self):
        self.live |= {101, 102, 103}
        for pid in self.live:
            self.mark(pid)
        self.refused()
        self.assertTrue((self.home / "runtime/improve-queue/d1").exists())

    def test_a_refused_start_leaves_no_marker_behind(self):
        self.put("operating/RELEASE_OFF/v1.4", "paused\n")
        with self.assertRaises(SessionError):
            self.svc.open("improve-d1", "Go.", release="v1.4")
        self.assertEqual(list((self.home / "runtime/pool/improve").glob("*")), [])


if __name__ == "__main__":
    unittest.main()
