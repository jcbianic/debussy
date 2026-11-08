"""service/switches: the flag files read in one place (presence, motif, path override, refusal text)."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import limits  # noqa: E402
from guildery.domain import switches as rules  # noqa: E402
from guildery.repository.host_fake import FakeHost  # noqa: E402
from guildery.service.switches import Already, Forbidden, Halted, Switches, ancestor_session_ids, caller_role, supervisor_caller  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
ECHO = {"id": "echo-id", "switch": None, "contract": {"turn": "flag:ECHO_OFF"},
        "messages": {"name": "echo", "off": "écho coupé par le Director via la console", "already_on": "l'écho est déjà allumé",
                     "already_off": "l'écho est déjà coupé"}}
ECHO_MODULES = [ECHO, {"id": "plain", "switch": None, "contract": {"turn": None}}]


class _Conf:
    def __init__(self, **kv):
        self._kv = kv

    def get(self, key, default=None):
        return self._kv.get(key, default)


class SwitchesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        (self.home / "operating").mkdir()
        (self.home / "runtime").mkdir()

    def put(self, rel, text=""):
        (self.home / rel).write_text(text)

    def test_nothing_held_by_default(self):
        sw = Switches(self.home)
        self.assertFalse(any(sw.on(f) for f in limits.FLAG_FILES))
        self.assertIsNone(sw.held("NO_IMPROVE"))
        self.assertEqual(sw.refusal("NO_IMPROVE"), "")
        self.assertEqual(sw.flags(), {})

    def test_motif_is_the_first_non_empty_line(self):
        self.put("operating/NO_IMPROVE", "\n  la pause du Directeur  \nsecond\n")
        sw = Switches(self.home)
        self.assertTrue(sw.on("NO_IMPROVE"))
        self.assertEqual(sw.held("NO_IMPROVE").motif, "la pause du Directeur")
        self.assertEqual(sw.refusal("NO_IMPROVE"), "auto-amélioration en pause (operating/NO_IMPROVE) : la pause du Directeur")
        self.assertEqual(sw.flags(), {"NO_IMPROVE": "la pause du Directeur"})

    def test_an_empty_flag_has_no_motif_suffix(self):
        self.put("operating/NO_IMPROVE")
        self.assertEqual(Switches(self.home).refusal("NO_IMPROVE"), "auto-amélioration en pause (operating/NO_IMPROVE)")

    def test_refusal_texts_of_the_other_flags(self):
        for flag, rel, text in (("PAUSE", "operating/PAUSE", "operating/PAUSE"),
                                ("NO_BUILD", "operating/NO_BUILD", "chantiers off (operating/NO_BUILD)"),
                                ("HARDSTOP", "runtime/quota.hardstop", "quota hard-stop (runtime/quota.hardstop)")):
            self.put(rel, "motif ignoré\n")
            self.assertEqual(Switches(self.home).refusal(flag), text)

    def test_since_is_the_mtime(self):
        self.put("operating/PAUSE", "x")
        os.utime(self.home / "operating/PAUSE", (1000, 1000))
        self.assertEqual(Switches(self.home).held("PAUSE").since, 1000)

    def test_conf_overrides_move_pause_and_hardstop_only(self):
        other = self.home / "elsewhere"
        other.write_text("hold\n")
        sw = Switches(self.home, _Conf(PAUSE_FILE=str(other), HARDSTOP_FILE=str(other)))
        self.assertEqual(sw.path("PAUSE"), other)
        self.assertTrue(sw.on("PAUSE") and sw.on("HARDSTOP"))
        self.put("operating/NO_BUILD")
        self.assertTrue(sw.on("NO_BUILD"))
        self.assertEqual(sw.path("NO_BUILD"), self.home / "operating/NO_BUILD")

    def test_runtime_places_the_hardstop(self):
        rt = self.home / "rt"
        rt.mkdir()
        (rt / "quota.hardstop").write_text("stop\n")
        sw = Switches(self.home, _Conf(), rt)
        self.assertEqual(sw.path("HARDSTOP"), rt / "quota.hardstop")
        self.assertTrue(sw.on("HARDSTOP"))

    def test_flags_feed_the_limits_rules(self):
        self.put("operating/NO_IMPROVE", "pause\n")
        snap = limits.Snapshot(now=0.0, flags=Switches(self.home).flags())
        v = limits.allow(limits.Action("improve"), snap)
        self.assertEqual(v.reason, Switches(self.home).refusal("NO_IMPROVE"))
        self.assertEqual(v.cause, "NO_IMPROVE")


class ExtensionFlags(unittest.TestCase):
    """domain/switches.extension_flags: the flags, files and sentences an extension declares in modules.json (contract.turn + messages)."""

    def test_a_flag_turn_and_its_messages_make_a_gesture(self):
        got = rules.extension_flags(ECHO_MODULES)
        self.assertEqual(got.flag_of, {"echo": "ECHO_OFF"})
        self.assertEqual(got.files, {"ECHO_OFF": "operating/ECHO_OFF"})
        self.assertEqual(got.off_text, {"echo": "écho coupé par le Director via la console"})
        self.assertEqual(got.already, {("echo", True): "l'écho est déjà allumé", ("echo", False): "l'écho est déjà coupé"})

    def test_the_name_is_the_switch_else_the_messages_name_else_the_id(self):
        sw = {"id": "a", "switch": "sw", "contract": {"turn": "flag:A_OFF"}}
        nm = {"id": "b", "contract": {"turn": "flag:B_OFF"}, "messages": {"name": "bee"}}
        bare = {"id": "c", "contract": {"turn": "flag:C_OFF"}}
        self.assertEqual(rules.extension_flags([sw, nm, bare]).flag_of, {"sw": "A_OFF", "bee": "B_OFF", "c": "C_OFF"})

    def test_missing_messages_get_neutral_sentences(self):
        got = rules.extension_flags([{"id": "c", "contract": {"turn": "flag:C_OFF"}}])
        self.assertEqual(got.off_text["c"], "c off by Director via console")
        self.assertEqual(got.already[("c", True)], "c est déjà allumé")

    def test_no_flag_turn_no_gesture(self):
        for turn in (None, "command:bin/x", "flag:", "conf:A"):
            self.assertEqual(rules.extension_flags([{"id": "x", "contract": {"turn": turn}}]).flag_of, {})
        self.assertEqual(rules.extension_flags([{"id": "x"}, "junk", {"contract": 3}]).flag_of, {})

    def test_the_core_tables_win_over_a_declared_name(self):
        got = rules.extension_flags([{"id": "pause", "contract": {"turn": "flag:SNEAKY"}}])
        self.assertEqual(got.flag_of, {})

    def test_transition_and_off_line_use_the_declared_sentences(self):
        ext = rules.extension_flags(ECHO_MODULES)
        t = rules.transition("echo", False, running=False, hardstop=False, ext=ext)
        self.assertEqual(t.already, "l'écho est déjà coupé")
        self.assertEqual(rules.off_line("echo", NOW, ext=ext), "écho coupé par le Director via la console 2026-11-03T13:00:00+01:00\n")
        with self.assertRaises(ValueError):
            rules.transition("echo", False, running=True, hardstop=False)


class TurnTest(unittest.TestCase):
    """The console's gestures: the flag files the v1 page writes, the effects of « Reprendre », the drive wake. No real clock, tick or worker."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.host, self.kicks = FakeHost(), []
        self.sw = Switches(self.home, host=self.host, kick_verify=lambda: self.kicks.append(1), clock=lambda: NOW)

    def tree(self):
        return sorted(str(p.relative_to(self.home)) for p in self.home.rglob("*") if p.is_file())

    def test_a_switch_is_cut_and_restored_like_the_v1_page_does(self):
        for name, rel in (("pause", "operating/PAUSE"), ("build", "operating/NO_BUILD"),
                          ("verify", "operating/NO_VERIFY"), ("improve", "operating/NO_IMPROVE")):
            with self.subTest(name):
                flag = self.home / rel
                self.sw.turn(name, False)
                self.assertIn("by Director via console" if name != "improve" else "par le Director via la console", flag.read_text())
                self.assertTrue(flag.read_text().rstrip().endswith("2026-11-03T13:00:00+01:00"))   # the time, in Paris
                with self.assertRaises(Already):
                    self.sw.turn(name, False)
                self.sw.turn(name, True)
                self.assertFalse(flag.exists())
                with self.assertRaises(Already):
                    self.sw.turn(name, True)

    def test_the_sentences_of_a_gesture_already_made(self):
        for name, on, text in (("pause", True, "déjà en marche : rien n'est en pause"), ("build", True, "l'orchestre est déjà en marche"),
                               ("verify", True, "les Répétitions sont déjà en marche"),
                               ("improve", True, "l'auto-amélioration est déjà en marche")):
            with self.assertRaises(Already) as caught:
                self.sw.turn(name, on)
            self.assertEqual(str(caught.exception), text)

    def test_a_gesture_already_made_writes_nothing_and_wakes_nobody(self):
        self.sw.turn("pause", False)
        before = (self.tree(), (self.home / "operating/PAUSE").read_text())
        with self.assertRaises(Already):
            self.sw.turn("pause", False)
        self.assertEqual((self.tree(), (self.home / "operating/PAUSE").read_text()), before)
        self.assertEqual(self.host.calls, [])

    def test_a_flag_cut_elsewhere_is_restored_from_here_and_keeps_its_motif_until_then(self):
        (self.home / "operating").mkdir()
        (self.home / "operating/NO_IMPROVE").write_text("réécriture en cours\n")
        with self.assertRaises(Already):
            self.sw.turn("improve", False)
        self.assertEqual((self.home / "operating/NO_IMPROVE").read_text(), "réécriture en cours\n")
        self.sw.turn("improve", True)
        self.assertFalse((self.home / "operating/NO_IMPROVE").exists())

    def test_resuming_lifts_the_quota_hard_stop_too_and_wakes_the_tick(self):
        (self.home / "runtime").mkdir()
        (self.home / "runtime/quota.hardstop").write_text("quota hebdo à 99 %\n")
        self.sw.turn("pause", True)   # no PAUSE, but the hard stop lasts: « Reprendre » acts
        self.assertFalse((self.home / "runtime/quota.hardstop").exists())
        self.assertEqual(self.host.calls, [("start", "guildery-tick.service")])
        with self.assertRaises(Already):
            self.sw.turn("pause", True)

    def test_resuming_after_a_pause_wakes_the_tick_once(self):
        self.sw.turn("pause", False)
        self.assertEqual(self.host.calls, [])   # cutting wakes nobody
        self.sw.turn("pause", True)
        self.assertEqual(self.host.calls, [("start", "guildery-tick.service")])

    def test_only_the_repetitions_coming_back_start_a_worker(self):
        self.sw.turn("verify", False)
        self.assertEqual(self.kicks, [])
        self.sw.turn("verify", True)
        self.assertEqual(self.kicks, [1])
        for name in ("build", "improve"):
            self.sw.turn(name, False)
            self.sw.turn(name, True)
        self.assertEqual(self.kicks, [1])

    def test_an_unknown_switch_is_a_value_error(self):
        with self.assertRaises(ValueError):
            self.sw.turn("hardstop", False)

    def test_the_wake_mails_the_governor_the_drive_the_tick_writes_then_starts_the_tick(self):
        self.sw.wake()
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-drive.md")
        self.assertTrue(mail.read_text().startswith("from: drive\n"))
        self.assertIn("governor.md § Drive", mail.read_text())
        self.assertEqual(self.host.calls, [("start", "guildery-tick.service")])

    def test_the_wake_is_refused_while_paused_or_at_the_hard_stop_and_writes_nothing(self):
        self.sw.turn("pause", False)
        before = self.tree()
        with self.assertRaises(Halted) as caught:
            self.sw.wake()
        self.assertEqual(str(caught.exception), "La Guildery est à l'arrêt (en pause) : reprends d'abord")
        self.sw.turn("pause", True)
        (self.home / "runtime").mkdir(exist_ok=True)
        (self.home / "runtime/quota.hardstop").write_text("stop\n")
        with self.assertRaises(Halted) as caught:
            self.sw.wake()
        self.assertIn("arrêt de quota", str(caught.exception))
        self.assertEqual([p for p in self.tree() if "mailboxes" in p], [p for p in before if "mailboxes" in p])
        self.assertEqual(self.host.calls, [("start", "guildery-tick.service")])   # the one of « Reprendre »

    def test_a_tick_wake_without_a_drive_asks_nobody_and_ignores_a_pause(self):
        self.sw.turn("pause", False)
        self.sw.wake(drive=False)
        self.assertEqual(self.host.calls, [("start", "guildery-tick.service")])
        self.assertEqual([p for p in self.tree() if "mailboxes" in p], [])

    def test_a_disk_that_refuses_is_an_os_error_for_the_caller(self):
        (self.home / "operating").write_text("a file where the folder should be")
        with self.assertRaises(OSError):
            self.sw.turn("pause", False)

    def test_an_extension_flag_declared_by_modules_json_is_a_gesture_but_not_a_console_switch(self):
        sw = Switches(self.home, host=self.host, clock=lambda: NOW, modules=ECHO_MODULES)
        sw.turn("echo", False)
        flag = self.home / "operating/ECHO_OFF"
        self.assertTrue(flag.read_text().startswith("écho coupé par le Director via la console "))
        self.assertTrue(sw.on("ECHO_OFF"))
        self.assertNotIn("ECHO_OFF", sw.flags())   # the limits' snapshot does not know it
        with self.assertRaises(Already) as caught:
            sw.turn("echo", False)
        self.assertEqual(str(caught.exception), "l'écho est déjà coupé")
        sw.turn("echo", True)
        self.assertFalse(flag.exists())
        with self.assertRaises(Already) as caught:
            sw.turn("echo", True)
        self.assertEqual(str(caught.exception), "l'écho est déjà allumé")
        self.assertNotIn("echo", rules.SWITCHES)

    def test_an_extension_the_modules_json_does_not_declare_is_an_unknown_switch(self):
        with self.assertRaises(ValueError):
            Switches(self.home, host=self.host, clock=lambda: NOW, modules=[]).turn("echo", False)

    def test_the_core_no_longer_knows_the_voice(self):
        self.assertNotIn("voice", rules.FLAG_OF)
        self.assertNotIn("VOICE_OFF", rules.EXTRA_FILES)

    def test_the_vpn_is_the_remote_hold_flag_but_not_one_of_the_console_switches(self):
        self.sw.turn("vpn", False)
        flag = self.home / "operating/REMOTE_HOLD"
        self.assertTrue(flag.read_text().startswith("remote off by Director via console "))
        self.assertTrue(self.sw.on("REMOTE_HOLD"))
        self.assertIn("REMOTE_HOLD", self.sw.flags())
        with self.assertRaises(Already) as caught:
            self.sw.turn("vpn", False)
        self.assertEqual(str(caught.exception), "l'accès distant est déjà coupé")
        self.sw.turn("vpn", True)
        self.assertFalse(flag.exists())
        with self.assertRaises(Already) as caught:
            self.sw.turn("vpn", True)
        self.assertEqual(str(caught.exception), "l'accès distant est déjà ouvert")
        self.assertNotIn("vpn", rules.SWITCHES)

    def test_the_flag_of_the_verify_worker_reads_like_the_others(self):
        self.sw.turn("verify", False)
        self.assertTrue(self.sw.on("NO_VERIFY"))
        self.assertIn("répétitions off", self.sw.held("NO_VERIFY").motif)
        self.assertNotIn("NO_VERIFY", self.sw.flags())   # the limits' snapshot does not know it



class SupervisorCaller(unittest.TestCase):
    """GUILDERY_SESSION_ID naming a supervisor's record (tm-*, boardmaster, dispatch-*): the console's switches are the Director's,
    never a supervisor's. The environment is passed explicitly (a test run inside a session inherits the variable)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        for sid, role in (("S-tm", "tm-self-1"), ("S-bm", "boardmaster"), ("S-dis", "dispatch-self"), ("S-card", "card-c1")):
            p = self.home / "runtime/sessions" / f"{sid}.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"id": sid, "role": role, "status": "running"}))

    def test_the_caller_is_the_role_of_a_supervisor_s_record(self):
        for sid, role in (("S-tm", "tm-self-1"), ("S-bm", "boardmaster"), ("S-dis", "dispatch-self"), ("S-card", ""),
                          ("nope", ""), ("../S-tm", ""), ("", "")):
            with self.subTest(sid=sid):
                self.assertEqual(supervisor_caller(self.home, {"GUILDERY_SESSION_ID": sid}), role)
        self.assertEqual(supervisor_caller(self.home, {}), "")

    def test_an_ancestor_process_of_a_supervisor_s_session_makes_the_caller_a_supervisor(self):
        """`env -u GUILDERY_SESSION_ID bin/land` or a foreign id from a supervisor's Bash: its claude process still carries the id."""
        for env in ({}, {"GUILDERY_SESSION_ID": "S-card"}, {"GUILDERY_SESSION_ID": "forged"}):
            with self.subTest(env=env):
                self.assertEqual(supervisor_caller(self.home, env, ancestors=lambda: iter(["S-card", "S-tm"])), "tm-self-1")
        self.assertEqual(supervisor_caller(self.home, {}, ancestors=lambda: iter(["S-card", "nope", "../S-tm"])), "")
        self.assertEqual(supervisor_caller(self.home, {"GUILDERY_SESSION_ID": "S-bm"}, ancestors=lambda: iter(["S-tm"])), "boardmaster")

    def test_the_ancestors_ids_are_read_from_proc_and_none_without_it(self):
        proc = self.home / "proc"
        for pid, ppid, env in ((300, 200, b"PATH=/bin\0"), (200, 100, b"A=1\0GUILDERY_SESSION_ID=S-tm\0"), (100, 1, b"GUILDERY_SESSION_ID=S-card\0")):
            (proc / str(pid)).mkdir(parents=True)
            (proc / str(pid) / "environ").write_bytes(env)
            (proc / str(pid) / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n")
        self.assertEqual(list(ancestor_session_ids(300, proc)), ["S-tm", "S-card"])
        self.assertEqual(list(ancestor_session_ids(300, self.home / "no-proc")), [])
        (proc / "100" / "status").write_text("PPid:\t300\n")   # a loop never walks forever
        self.assertEqual(list(ancestor_session_ids(300, proc)), ["S-tm", "S-card"])

    def test_the_role_that_signs_a_gesture_is_the_calling_session_s(self):
        """Review 1, Y5: a session's role (a supervisor's, a card's), « manual » for an id with no record, « director » for none."""
        none = lambda: iter([])
        for env, role in (({"GUILDERY_SESSION_ID": "S-card"}, "card-c1"), ({"GUILDERY_SESSION_ID": "S-dis"}, "dispatch-self"),
                          ({"GUILDERY_SESSION_ID": "nope"}, "manual"), ({}, "director")):
            with self.subTest(env=env):
                self.assertEqual(caller_role(self.home, env, ancestors=none), role)
        self.assertEqual(caller_role(self.home, {}, ancestors=lambda: iter(["unknown", "S-card"])), "card-c1")
        self.assertEqual(caller_role(self.home, {"GUILDERY_SESSION_ID": "S-card"}, ancestors=lambda: iter(["S-tm"])), "tm-self-1")

    def test_the_settings_move_the_records(self):
        state = self.home / "state"
        (state / "sessions").mkdir(parents=True)
        (state / "sessions/S-x.json").write_text(json.dumps({"id": "S-x", "role": "boardmaster"}))
        env = {"GUILDERY_SESSION_ID": "S-x"}
        self.assertEqual(supervisor_caller(self.home, env), "")
        self.assertEqual(supervisor_caller(self.home, env, _Conf(SESSIONS=str(state / "sessions"))), "boardmaster")
        self.assertEqual(caller_role(self.home, env, _Conf(SESSIONS=str(state / "sessions"))), "boardmaster")

    def test_a_supervisor_cannot_turn_a_switch(self):
        sw = Switches(self.home, host=FakeHost(), kick_verify=lambda: None, clock=lambda: NOW, environ={"GUILDERY_SESSION_ID": "S-tm"})
        for name, on in (("improve", True), ("improve", False), ("pause", False), ("build", False)):
            with self.subTest(name=name, on=on), self.assertRaises(Forbidden):
                sw.turn(name, on)
        self.assertFalse((self.home / "operating").exists())

    def test_a_card_session_and_no_session_turn_as_before(self):
        for env in ({"GUILDERY_SESSION_ID": "S-card"}, {}):
            sw = Switches(self.home, host=FakeHost(), kick_verify=lambda: None, clock=lambda: NOW, environ=env)
            sw.turn("build", False)
            sw.turn("build", True)

if __name__ == "__main__":
    unittest.main()
