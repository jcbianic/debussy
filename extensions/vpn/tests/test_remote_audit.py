"""RemoteAudit: the accounting of the remote console's access, at its interface: a fake judge (the access rules), a recording ledger,
a real StateStore on a throwaway home, a clock we move by hand. No sleep, no real time."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain.moment import paris_epoch  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.remote_audit import EVENT_EVERY_S, HOLD, RECENT, STATE, RemoteAudit  # noqa: E402

PHONE, STRANGER = "10.0.0.7", "10.0.0.99"


class Said:
    def __init__(self, reason):
        self.reason = reason


class Judge:
    """The access rules, as the audit asks them: LAN/loopback is local, the VPN addresses are remote, the listed ones are devices."""

    def __init__(self):
        self.listed = {PHONE: "telephone"}
        self.cut = False

    def client(self, ip):
        return ip, ip.startswith("10.")

    def devices(self):
        return dict(self.listed)

    def refusal(self, ip):
        if self.cut:
            return Said("closed")
        return None if ip in self.listed else Said("unknown")


class Ledger:
    def __init__(self):
        self.events = []

    def record(self, kind, **fields):
        self.events.append((kind, fields))

    def kinds(self):
        return [k for k, _ in self.events]


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        (self.home / "runtime").mkdir()
        (self.home / "operating").mkdir()
        self.judge, self.ledger, self.now = Judge(), Ledger(), 1_000_000.0
        self.audit = self.make()

    def make(self):
        return RemoteAudit(StateStore(self.home), self.ledger, lambda: self.judge, self.home, clock=lambda: self.now)

    def saved(self):
        p = self.home / STATE
        return json.loads(p.read_text()) if p.exists() else None

    def hold(self, text="remote off\n"):
        (self.home / HOLD).write_text(text)


class Admit(Case):
    def test_a_local_client_goes_on_and_nothing_is_noted_or_written(self):
        self.assertEqual(self.audit.admit("192.168.1.42"), "")
        self.audit.flush()
        self.assertEqual((self.audit.last, self.audit.recent, self.ledger.events, self.saved()), ({}, [], [], None))

    def test_a_listed_device_goes_on_and_its_use_is_counted(self):
        self.assertEqual(self.audit.admit(PHONE), "")
        self.assertEqual(self.audit.last, {"telephone": self.now})
        self.audit.flush()
        self.assertEqual(self.saved()["last"], {"telephone": self.now})

    def test_an_unknown_address_is_refused_with_the_reason_and_remembered_by_address(self):
        self.assertEqual(self.audit.admit(STRANGER), "unknown")
        self.assertEqual(self.audit.refused, {STRANGER: {"count": 1, "last": paris_epoch(self.now)}})
        self.assertEqual(self.audit.recent, [{"at": paris_epoch(self.now), "ip": STRANGER, "device": "", "reason": "unknown"}])

    def test_a_cut_refuses_a_listed_device_by_name_and_does_not_count_it_as_an_unknown_address(self):
        self.judge.cut = True
        self.assertEqual(self.audit.admit(PHONE), "closed")
        self.assertEqual((self.audit.refused, self.audit.recent[0]["device"]), ({}, "telephone"))

    def test_only_the_last_twenty_refusals_are_kept(self):
        for _ in range(RECENT + 5):
            self.audit.admit(STRANGER)
            self.now += 1
        self.assertEqual(len(self.audit.recent), RECENT)
        self.assertEqual(self.audit.refused[STRANGER]["count"], RECENT + 5)


class Events(Case):
    def test_the_first_refusal_makes_an_event_and_the_next_ones_within_a_minute_wait_for_the_flush(self):
        self.audit.admit(STRANGER)
        self.assertEqual(self.ledger.events, [("remote.refused", {"ip": STRANGER, "device": "", "reason": "unknown", "count": 1})])
        self.now += 10
        self.audit.admit(STRANGER)
        self.audit.admit(STRANGER)
        self.audit.flush()
        self.assertEqual(self.ledger.kinds(), ["remote.refused"])   # not due yet

    def test_a_flush_after_a_minute_makes_one_event_with_the_count_of_the_wait(self):
        self.audit.admit(STRANGER)
        self.now += 10
        self.audit.admit(STRANGER)
        self.audit.admit(STRANGER)
        self.now += EVENT_EVERY_S
        self.audit.flush()
        self.assertEqual(self.ledger.events[-1], ("remote.refused", {"ip": STRANGER, "device": "", "reason": "unknown", "count": 2}))
        self.audit.flush()
        self.assertEqual(len(self.ledger.events), 2)   # nothing left to say

    def test_a_reason_and_an_address_each_have_their_own_rhythm(self):
        self.audit.admit(STRANGER)
        self.audit.admit("10.0.0.98")
        self.assertEqual(len(self.ledger.events), 2)


class Hold(Case):
    def test_a_cut_made_on_discord_is_recorded_once_with_its_text(self):
        self.hold("remote off by Director via Discord\n")
        self.audit.flush()
        self.audit.flush()
        self.assertEqual(self.ledger.events, [("remote.cut", {"by": "discord", "renewed": False, "text": "remote off by Director via Discord"})])
        self.assertEqual(self.saved()["hold"]["by"], "discord")

    def test_a_cut_made_from_the_console_is_credited_to_the_console(self):
        text = "remote off by Director via console 2026-11-06T10:00:00+01:00"
        self.hold(text + "\n")
        self.audit.flush()
        self.assertEqual(self.ledger.events, [("remote.cut", {"by": "console", "renewed": False, "text": text})])
        self.assertEqual(self.saved()["hold"]["by"], "console")

    def test_a_renewal_is_recorded_as_such(self):
        self.hold()
        self.audit.flush()
        os.utime(self.home / HOLD, (1_500_000_000, 1_500_000_000))   # touched again: another mtime
        self.audit.flush()
        self.assertEqual([f["renewed"] for k, f in self.ledger.events if k == "remote.cut"], [False, True])

    def test_lifting_the_cut_records_the_reopening_with_when_it_was_cut(self):
        self.hold()
        self.audit.flush()
        cut = self.audit.hold["at"]
        (self.home / HOLD).unlink()
        self.audit.flush()
        self.assertEqual(self.ledger.events[-1], ("remote.reopen", {"by": "discord", "cut": paris_epoch(cut)}))
        self.assertIsNone(self.audit.hold)
        self.assertIsNone(self.saved()["hold"])


class Persistence(Case):
    def test_the_file_is_written_only_when_something_changed(self):
        self.audit.flush()
        self.assertIsNone(self.saved())   # nothing happened: no file
        self.audit.admit(PHONE)
        self.audit.flush()
        first = (self.home / STATE).stat().st_mtime_ns
        self.audit.flush()
        self.assertEqual((self.home / STATE).stat().st_mtime_ns, first)

    def test_a_new_audit_starts_from_the_file(self):
        self.audit.admit(PHONE)
        self.audit.admit(STRANGER)
        self.audit.flush()
        again = self.make()
        self.assertEqual((again.last, again.refused, again.recent), (self.audit.last, self.audit.refused, self.audit.recent))

    def test_a_damaged_file_is_an_empty_state(self):
        (self.home / STATE).write_text("not json")
        self.assertEqual((self.make().last, self.make().recent), ({}, []))

    def test_reload_takes_what_the_v1_wrote_and_keeps_the_later_use_of_each_device(self):
        self.audit.admit(PHONE)   # counted here at `now`
        (self.home / STATE).write_text(json.dumps({"last": {"telephone": self.now + 50, "tablette": 5.0}, "refused": {STRANGER: {"count": 4, "last": "x"}},
                                                    "recent": [{"at": 1, "ip": STRANGER, "device": "", "reason": "unknown"}], "hold": None}))
        self.audit.reload()
        self.assertEqual(self.audit.last, {"telephone": self.now + 50, "tablette": 5.0})
        self.assertEqual(self.audit.refused[STRANGER]["count"], 4)
        self.audit.flush()   # the merged state is written back
        self.assertEqual(self.saved()["last"], self.audit.last)


if __name__ == "__main__":
    unittest.main()
