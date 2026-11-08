"""domain/session_gates: the admission of a session's run (ADR 0013 D2, D10), pure. One table per gate, then the order."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import limits  # noqa: E402
from guildery.domain import session_gates as g  # noqa: E402
from guildery.domain.session_gates import Ask, Facts, Go, Held, Machine, Refused  # noqa: E402

NOW = 1_800_000_000.0
WEEK_START = NOW - 3 * 86400          # 3 days in: allowance (72 + 24) / 168 = 57.1 %


def quota(week=10.0, five=None, age=0):
    return limits.Quota(week_used=week, resets_at=WEEK_START + limits.WEEK_S, fetched_at=NOW - age, five_hour_used=five)


def facts(flags=None, q="ok", **kw):
    snap = limits.Snapshot(now=NOW, flags=flags or {}, quota=quota() if q == "ok" else q,
                           pause_allow=kw.pop("pause_allow", ()), quota_unknown_allow=kw.pop("quota_unknown_allow", ()),
                           departments=frozenset({"design"}))
    base = dict(snapshot=snap, pool_max=6, improve_max=2, spawn_gap="180")
    base.update(kw)
    return Facts(**base)


def verdict(ask, f=None):
    return g.admit(ask, f or facts())


def cause(ask, f=None):
    v = verdict(ask, f)
    return "go" if isinstance(v, Go) else (type(v).__name__, v.cause)


BUILD = Ask(role="build-1903", name="build-1903")
CARD = Ask(role="card-12", name="card-12")
IMPROVE = Ask(role="improve-d1", name="improve-d1")
TM = Ask(role="tm-self-1", name="tm-self-1")
TURN = Ask(role="governor", name="governor@gov-ops", thread="gov-ops")


class Basics(unittest.TestCase):
    def test_a_clear_world_lets_every_kind_through(self):
        for ask in (BUILD, CARD, IMPROVE, TM, TURN, Ask(role="governor", name="governor")):
            with self.subTest(ask=ask.role):
                self.assertIsInstance(verdict(ask), Go)

    def test_gates_is_a_declared_tuple_hard_before_soft(self):
        self.assertIsInstance(g.GATES, tuple)
        kinds = [k for _, k, _ in g.GATES]
        self.assertEqual(kinds, sorted(kinds, key=("hard", "soft").index), "every hard gate is checked before any soft one")
        self.assertEqual([n for n, _, _ in g.GATES][:2], ["closed", "role-off"])

    def test_refused_and_held_carry_cause_then_reason(self):
        self.assertEqual(Refused("PAUSE", "x"), Refused(cause="PAUSE", reason="x"))
        self.assertEqual(Held("QUEUED", "y").cause, "QUEUED")


class HardGates(unittest.TestCase):
    def test_closed(self):
        v = verdict(replace(BUILD, closed=True))
        self.assertEqual((type(v), v.cause), (Refused, "CLOSED"))
        self.assertIn("build-1903", v.reason)

    def test_role_off(self):
        cases = [("off", "board", "rôle désactivé dans le board inklyne"),
                 ("offInh", "board", "rôle désactivé par le modèle (core/etc/model-policy.json enabled: false), pas réactivé dans le board inklyne"),
                 ("offInh", "", "rôle désactivé par le modèle (core/etc/model-policy.json enabled: false)")]
        for state, ctx, reason in cases:
            with self.subTest(state=state, ctx=ctx):
                v = verdict(replace(BUILD, context="inklyne" if ctx else ""), facts(role_state=state))
                self.assertEqual(v, Refused("ROLE_OFF", reason))
        self.assertIsInstance(verdict(BUILD, facts(role_state="on")), Go)

    def test_no_build_holds_workers_only(self):
        f = facts({"NO_BUILD": ""})
        self.assertEqual(verdict(BUILD, f), Refused("NO_BUILD", "chantiers off (operating/NO_BUILD)"))
        for ask in (CARD, TM, TURN, Ask(role="dept-design", name="dept-design"), Ask(role="governor", name="governor")):
            with self.subTest(role=ask.role):
                self.assertIsInstance(verdict(ask, f), Go)

    def test_no_improve(self):
        f = facts({"NO_IMPROVE": "refonte en cours"})
        reason = "auto-amélioration en pause (operating/NO_IMPROVE) : refonte en cours"
        rows = [(IMPROVE, Refused("NO_IMPROVE", reason)), (CARD, Refused("NO_IMPROVE", reason)),
                (replace(CARD, board="inklyne"), None), (TM, Refused("NO_IMPROVE", reason)),
                (Ask(role="boardmaster", name="boardmaster"), Refused("NO_IMPROVE", reason)), (BUILD, None), (TURN, None)]
        for ask, want in rows:
            with self.subTest(role=ask.role, board=ask.board):
                self.assertEqual(verdict(ask, f), want or Go())
        self.assertEqual(verdict(IMPROVE, facts({"NO_IMPROVE": ""})).reason, "auto-amélioration en pause (operating/NO_IMPROVE)")

    def test_pause_and_its_allow_list(self):
        f = facts({"PAUSE": ""}, pause_allow=("governor", "thread"))
        self.assertEqual(verdict(BUILD, f), Refused("PAUSE", "operating/PAUSE"))
        self.assertIsInstance(verdict(Ask(role="governor", name="governor"), f), Go)
        self.assertIsInstance(verdict(Ask(role="x", name="x@t", thread="t"), f), Go)
        self.assertEqual(verdict(replace(TURN, queued=True), f).cause, "PAUSE", "a queued start takes no allow list")
        self.assertEqual(verdict(Ask(role="tm-self-1", name="tm-self-1"), facts({"PAUSE": ""}, pause_allow=("tm-",))).cause, "PAUSE",
                         "PAUSE_ALLOW never lifts a supervisor")

    def test_hardstop_and_quota_hard(self):
        self.assertEqual(verdict(BUILD, facts({"HARDSTOP": ""})), Refused("HARDSTOP", "quota hard-stop (runtime/quota.hardstop)"))
        hard = facts(q=quota(week=96))
        for ask in (BUILD, replace(BUILD, force=True), TM):
            with self.subTest(role=ask.role, force=ask.force):
                self.assertEqual(verdict(ask, hard), Refused("quota-hard", "weekly quota hard cap"))

    def test_quota_unknown(self):
        reason = "quota unknown (no reading, or one over an hour old)"
        for q in (None, quota(age=4000)):
            with self.subTest(q=q):
                self.assertEqual(verdict(BUILD, facts(q=q)), Refused("quota-unknown", reason))
        self.assertIsInstance(verdict(replace(BUILD, force_unknown=True), facts(q=None)), Go)
        self.assertIsInstance(verdict(BUILD, facts(q=None, quota_unknown_allow=("build-",))), Go)
        self.assertEqual(verdict(replace(BUILD, force=True), facts(q=None)).cause, "quota-unknown", "force is not force_unknown")
        self.assertEqual(verdict(replace(BUILD, force_unknown=True, queued=True), facts(q=None)).cause, "quota-unknown")
        self.assertEqual(verdict(replace(TM, force_unknown=True), facts(q=None)).cause, "quota-unknown")

    def test_release_off(self):
        f = facts(release_off={"v1.4": "waiting for the PM", "auto-x": ""})
        v = verdict(replace(BUILD, release="v1.4"), f)
        self.assertEqual(v, Refused("RELEASE_OFF", "release v1.4 en pause (operating/RELEASE_OFF/v1.4) : waiting for the PM; "
                                                   "wait for the Director to relaunch it, don't retry"))
        self.assertEqual(verdict(replace(BUILD, release="auto/x"), f).reason,
                         "release auto-x en pause (operating/RELEASE_OFF/auto-x); wait for the Director to relaunch it, don't retry")
        self.assertIsInstance(verdict(replace(TURN, release="v1.4"), f), Go, "a conversation turn is never held by a release")
        self.assertIsInstance(verdict(replace(BUILD, release="v1.5"), f), Go)
        self.assertIsInstance(verdict(replace(BUILD, release="../v1.4"), f), Go, "not a lane")


class SoftGates(unittest.TestCase):
    def test_five_hour(self):
        f = facts(q=quota(five=95))
        self.assertEqual(verdict(BUILD, f), Held("five-hour", "5-hour window over its hold threshold"))
        self.assertIsInstance(verdict(replace(BUILD, force=True), f), Go)
        self.assertEqual(verdict(replace(BUILD, force=True, queued=True), f).cause, "five-hour")
        self.assertEqual(verdict(replace(TM, force=True), f).cause, "five-hour")

    def test_pace(self):
        ahead = facts(q=quota(week=70))
        self.assertEqual(verdict(BUILD, ahead), Held("ahead-of-pace", "ahead of the weekly pace"))
        self.assertIsInstance(verdict(replace(BUILD, force=True), ahead), Go)
        self.assertEqual(verdict(replace(BUILD, force=True, queued=True), ahead).cause, "ahead-of-pace")
        self.assertEqual(verdict(replace(TM, force=True), ahead),
                         Held("ahead-of-pace", "ahead of the weekly pace (supervisors are paused first)"))

    def test_supervisor_frugal_window(self):
        f = facts(q=quota(five=50))
        self.assertEqual(verdict(TM, f), Held("five-hour-frugal", "5-hour window at its frugal threshold (supervisors are paused first)"))
        self.assertIsInstance(verdict(BUILD, f), Go)

    def test_pool(self):
        full_improve = facts(improve_running=2, workers=0)
        full_total = facts(improve_running=1, workers=5)
        self.assertEqual(verdict(IMPROVE, full_improve),
                         Held("POOL", "pool plein pour l'auto-amélioration (2/2, total 2/6) : rien n'est mis en file"))
        self.assertEqual(verdict(CARD, full_total),
                         Held("POOL", "pool plein pour l'auto-amélioration (1/2, total 6/6) : la carte orchestrée repart à la passe suivante du tick"))
        self.assertIsInstance(verdict(BUILD, full_improve), Go)
        self.assertEqual(verdict(replace(IMPROVE, force=True), full_improve).cause, "POOL", "force never lifts the pool")
        self.assertIsInstance(verdict(IMPROVE, facts(improve_running=1, workers=4)), Go)

    def test_queue_depth(self):
        f = facts(waiting=2)
        self.assertEqual(verdict(BUILD, f), Held("QUEUED", "file de démarrage non vide (2 en attente avant lui)"))
        for ask in (replace(BUILD, queued=True), replace(BUILD, force=True), replace(BUILD, cloud=True),
                    Ask(role="release-manager-v1", name="release-manager-v1"), CARD, TURN):
            with self.subTest(ask=ask):
                self.assertIsInstance(verdict(ask, f), Go)

    def test_spawn_gap(self):
        recent = facts(last_worker_start=NOW - 60)
        self.assertEqual(verdict(BUILD, recent), Held("QUEUED", "dernier chantier démarré il y a 60s (SPAWN_GAP_S 180)"))
        self.assertIsInstance(verdict(BUILD, facts(last_worker_start=NOW - 200)), Go)
        self.assertIsInstance(verdict(BUILD, facts(last_worker_start=NOW - 60, spawn_gap="0")), Go)
        self.assertEqual(verdict(BUILD, facts(spawn_gap="3m")), Held("QUEUED", "SPAWN_GAP_S illisible (3m)"))
        for ask in (replace(BUILD, force=True), replace(BUILD, cloud=True), CARD, TURN):
            with self.subTest(ask=ask):
                self.assertIsInstance(verdict(ask, recent), Go)
        self.assertEqual(verdict(replace(BUILD, queued=True), recent).cause, "QUEUED", "the queue's head still waits for the gap")

    def test_machine_load(self):
        ok = Machine(load1=2.0, cores=4, verify_queue=0, queue_max="3", load_max="1.5", wait_max="20")
        self.assertIsInstance(verdict(BUILD, facts(machine=ok)), Go)
        rows = [(replace(ok, load1=8.0), "machine saturée (file de vérif 0, charge 2.0/cœur)"),
                (replace(ok, verify_queue=5), "machine saturée (file de vérif 5, charge 0.5/cœur)"),
                (replace(ok, verify_queue=None), "machine saturée (file de vérif ?, charge 0.5/cœur)"),
                (replace(ok, load1=None), "machine saturée (file de vérif 0, charge ?/cœur)"),
                (replace(ok, load_max="beaucoup"), "machine saturée (file de vérif 0, charge 0.5/cœur)"),
                (replace(ok, psi=True, cpu_wait=40.0), "machine saturée (file de vérif 0, charge 0.5/cœur, attente CPU 40 %)"),
                (replace(ok, psi=True, cpu_wait=None), "machine saturée (file de vérif 0, charge 0.5/cœur, attente CPU ? %)")]
        for m, reason in rows:
            with self.subTest(reason=reason):
                self.assertEqual(verdict(BUILD, facts(machine=m)), Held("QUEUED", reason))
        self.assertIsInstance(verdict(BUILD, facts(machine=replace(ok, verify_queue=5, verify_off=True))), Go)
        self.assertIsInstance(verdict(BUILD, facts(machine=replace(ok, verify_queue=5, verify_free_roles=("build-",)))), Go)
        self.assertIsInstance(verdict(replace(BUILD, cloud=True), facts(machine=replace(ok, load1=8.0))), Go)
        self.assertIsInstance(verdict(BUILD, facts(machine=None)), Go, "no machine read: it keeps up")


class Order(unittest.TestCase):
    def test_two_gates_answer_the_first(self):
        rows = [
            (replace(BUILD, closed=True), facts({"PAUSE": ""}), "CLOSED"),
            (BUILD, facts({"PAUSE": "", "NO_BUILD": ""}, role_state="off"), "ROLE_OFF"),
            (BUILD, facts({"PAUSE": "", "NO_BUILD": ""}), "NO_BUILD"),
            (IMPROVE, facts({"PAUSE": "", "NO_IMPROVE": ""}), "NO_IMPROVE"),
            (BUILD, facts({"PAUSE": "", "HARDSTOP": ""}), "PAUSE"),
            (BUILD, facts({"HARDSTOP": ""}, q=None), "HARDSTOP"),
            (replace(BUILD, release="v1"), facts(q=None, release_off={"v1": ""}), "quota-unknown"),
            (replace(BUILD, release="v1"), facts(q=quota(week=70), release_off={"v1": ""}), "RELEASE_OFF"),
            (BUILD, facts(q=quota(week=70), waiting=3), "ahead-of-pace"),
            (IMPROVE, facts(q=quota(week=70), improve_running=2), "ahead-of-pace"),
            (IMPROVE, facts(improve_running=2, waiting=3), "POOL"),
            (BUILD, facts(waiting=1, last_worker_start=NOW), "QUEUED"),
        ]
        for ask, f, want in rows:
            with self.subTest(want=want):
                self.assertEqual(verdict(ask, f).cause, want)

    def test_a_hard_gate_wins_over_a_soft_one_whatever_the_old_order(self):
        """The old code checked RELEASE_OFF after the queue: a held start would only be refused later, so hard comes first."""
        v = verdict(replace(BUILD, release="v1"), facts(waiting=3, release_off={"v1": ""}))
        self.assertEqual((type(v), v.cause), (Refused, "RELEASE_OFF"))


class Capacity(unittest.TestCase):
    def test_capacity(self):
        c = g.capacity(facts(workers=3, improve_running=2, waiting=4))
        self.assertEqual(c, g.Capacity(workers=3, cap=4, waiting=4, saturation=""))
        self.assertEqual(g.capacity(facts(improve_running=9)).cap, 0)
        busy = Machine(load1=8.0, cores=4, verify_queue=0, queue_max="3", load_max="1.5", wait_max="20")
        self.assertEqual(g.capacity(facts(machine=busy)).saturation, "file de vérif 0, charge 2.0/cœur")


if __name__ == "__main__":
    unittest.main()
