"""Host: the systemd and launchd adapters against canned command output and a fake /proc, and the fake the services use."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.host import Launchd, Systemd, for_platform, stack_unit  # noqa: E402
from guildery.repository.host_fake import FakeHost  # noqa: E402


class Cmds:
    """A `run` that records argv and answers from a table keyed by the first words of the command."""
    def __init__(self, answers=None):
        self.argvs, self.answers = [], answers or {}

    def __call__(self, argv):
        self.argvs.append(argv)
        for prefix, out in self.answers.items():
            if " ".join(argv).startswith(prefix):
                return out
        return 0, ""


VM = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               1000.
Pages inactive:                           2000.
Pages speculative:                         500.
"""
TOP = "CPU usage: 5.0% user, 5.0% sys, 90.0% idle\nCPU usage: 10.0% user, 10.0% sys, 80.0% idle\n"


class SystemdTest(unittest.TestCase):
    def test_units_go_through_systemctl_user(self):
        c = Cmds({"systemctl --user is-active guildery-a": (0, "active\n"), "systemctl --user is-active guildery-b": (3, "inactive\n")})
        h = Systemd(run=c, sleep=lambda s: None)
        self.assertTrue(h.start("guildery-tick.service"))
        self.assertEqual(c.argvs[-1], ["systemctl", "--user", "start", "--no-block", "guildery-tick.service"])
        self.assertTrue(h.is_active("guildery-a.service"))
        self.assertEqual(h.state("guildery-b.service"), "inactive")
        self.assertEqual(h.state("guildery-nothing.service"), "inactive")   # systemctl said nothing

    def test_restart_waits_once_then_names_the_units_not_active(self):
        slept = []
        c = Cmds({"systemctl --user is-active guildery-b": (3, "failed\n"), "systemctl --user is-active": (0, "active\n")})
        h = Systemd(run=c, sleep=slept.append)
        self.assertEqual(h.restart("guildery-a.service", "guildery-b.service", settle=3), ["guildery-b.service"])
        self.assertEqual(slept, [3])
        self.assertEqual([a[2] for a in c.argvs if a[2] == "restart"], ["restart", "restart"])

    def test_activating_is_not_active_but_is_a_state(self):
        h = Systemd(run=Cmds({"systemctl": (3, "activating\n")}))
        self.assertEqual(h.state("u"), "activating")
        self.assertFalse(h.is_active("u"))

    def test_stack_unit_is_the_template_of_bin_stack(self):
        self.assertEqual(stack_unit("origin/1.2.3"), "guildery-stack@origin-1-2-3.service")
        c = Cmds({"systemctl": (0, "active\n")})
        self.assertTrue(Systemd(run=c).stack_up("1.2"))
        self.assertEqual(c.argvs[-1][-1], "guildery-stack@1-2.service")

    def test_metrics_from_proc(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "meminfo").write_text("MemTotal: 8388608 kB\nMemAvailable: 4194304 kB\nSwapTotal: 1048576 kB\nSwapFree: 524288 kB\n")
            (p / "stat").write_text("cpu  100 0 100 800 0 0 0 0\n")
            m = Systemd(d, proc=p, run=Cmds(), sleep=lambda s: (p / "stat").write_text("cpu  150 0 150 900 0 0 0 0\n")).metrics()
            self.assertEqual((m.mem_total, m.mem_available), (8 * 1024 ** 3, 4 * 1024 ** 3))
            self.assertEqual((m.swap_total, m.swap_free), (1024 ** 3, 512 * 1024 ** 2))
            self.assertEqual(m.cpu_percent, 50.0)   # 100 busy of 200
            self.assertGreater(m.disk_free, 0)
            self.assertGreaterEqual(m.cores, 1)

    def test_no_proc_is_an_empty_reading_not_an_error(self):
        m = Systemd(proc="/nonexistent", run=Cmds(), sleep=lambda s: None).metrics()
        self.assertEqual((m.mem_total, m.swap_total, m.cpu_percent), (0, None, 0.0))


class LoadTest(unittest.TestCase):
    """What the gate of a new chantier reads: load per core and the CPU pressure, and when the machine booted."""

    def test_the_cpu_pressure_is_the_some_line_avg60_and_absent_without_psi(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            ld = Systemd(proc=p, run=Cmds()).load()
            self.assertEqual((ld.psi, ld.cpu_wait), (False, None))
            self.assertIsNotNone(ld.load1)
            (p / "pressure").mkdir()
            (p / "pressure/cpu").write_text("some avg10=1.00 avg60=42.50 avg300=3.00 total=1\nfull avg10=0.00 avg60=9.00 avg300=0.00 total=0\n")
            self.assertEqual((Systemd(proc=p, run=Cmds()).load().psi, Systemd(proc=p, run=Cmds()).load().cpu_wait), (True, 42.5))
            (p / "pressure/cpu").write_text("garbled\n")
            self.assertEqual((Systemd(proc=p, run=Cmds()).load().psi, Systemd(proc=p, run=Cmds()).load().cpu_wait), (True, None))
        self.assertEqual(Launchd(run=Cmds()).load().psi, False)

    def test_boot_time_from_uptime_then_sysctl(self):
        h = Systemd(run=Cmds({"uptime -s": (0, "2026-11-01 08:30:15\n")}))
        self.assertEqual(h.boot_time().strftime("%Y-%m-%d %H:%M:%S"), "2026-11-01 08:30:15")
        mac = Systemd(run=Cmds({"uptime -s": (1, ""), "sysctl -n kern.boottime": (0, "{ sec = 1759700000, usec = 12 } Sun Oct  5 2025\n")}))
        self.assertEqual(int(mac.boot_time().timestamp()), 1759700000)
        self.assertIsNone(Systemd(run=Cmds({"uptime -s": (1, ""), "sysctl": (1, "")})).boot_time())


class LaunchdTest(unittest.TestCase):
    def test_labels_and_kickstart(self):
        c = Cmds()
        h = Launchd(run=c, uid=501)
        self.assertTrue(h.start("guildery-tick.service"))
        self.assertEqual(c.argvs[-1], ["launchctl", "kickstart", "gui/501/app.guildery.tick"])
        h.restart("guildery-gateway.service")
        self.assertEqual(c.argvs[-2], ["launchctl", "kickstart", "-k", "gui/501/app.guildery.gateway"])
        self.assertEqual(c.argvs[-1], ["launchctl", "print", "gui/501/app.guildery.gateway"])

    def test_running_means_active(self):
        c = Cmds({"launchctl print gui/1/app.guildery.gateway": (0, "x = 1\n\tstate = running\n"),
                  "launchctl print gui/1/app.guildery.sync": (0, "\tstate = waiting\n")})
        h = Launchd(run=c, uid=1)
        self.assertTrue(h.is_active("guildery-gateway"))
        self.assertFalse(h.is_active("guildery-sync.service"))
        self.assertFalse(h.is_active("guildery-responder.service"))   # not loaded

    def test_a_templated_unit_is_not_mapped(self):
        c = Cmds({"launchctl": (0, "state = running\n")})
        h = Launchd(run=c, uid=1)
        self.assertFalse(h.start("guildery-compact@production.service"))
        self.assertFalse(h.is_active("guildery-compact@production.service"))
        self.assertFalse(h.stack_up("1.2"))
        self.assertEqual(c.argvs, [])

    def test_metrics_from_vm_stat_sysctl_and_top(self):
        c = Cmds({"vm_stat": (0, VM), "sysctl -n hw.memsize": (0, "17179869184\n"),
                  "sysctl -n vm.swapusage": (0, "total = 2048.00M  used = 512.00M  free = 1536.00M\n"), "top": (0, TOP)})
        m = Launchd(run=c).metrics()
        self.assertEqual(m.mem_total, 16 * 1024 ** 3)
        self.assertEqual(m.mem_available, 3500 * 16384)
        self.assertEqual((m.swap_total, m.swap_free), (2048 * 2**20, 1536 * 2**20))
        self.assertEqual(m.cpu_percent, 20.0)

    def test_commands_that_fail_leave_zeros(self):
        m = Launchd(run=lambda argv: (1, "")).metrics()
        self.assertEqual((m.mem_total, m.mem_available, m.swap_total, m.cpu_percent), (0, 0, None, 0.0))


class FakeHostTest(unittest.TestCase):
    def test_platform_picks_the_adapter(self):
        self.assertIsInstance(for_platform(platform="darwin"), Launchd)
        self.assertIsInstance(for_platform(platform="linux"), Systemd)

    def test_the_fake_follows_the_port(self):
        f = FakeHost(up=["guildery-responder.service"], broken=["guildery-gateway.service"])
        self.assertEqual(f.restart("guildery-responder.service", "guildery-gateway.service", settle=3), ["guildery-gateway.service"])
        self.assertTrue(f.start("guildery-tick.service") and f.is_active("guildery-tick.service"))
        f.up.add("guildery-stack@1-2.service")
        self.assertTrue(f.stack_up("1.2"))
        self.assertEqual(f.metrics().cores, 4)


if __name__ == "__main__":
    unittest.main()
