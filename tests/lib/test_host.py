"""host._host_cpu (proposal 2026-11-03-d1): the CPU level and short label
follow the load as a % of the cores (100 * load / cores) when PSI is absent
or lower, the higher of the two otherwise; same thresholds (50, 80)."""
import unittest
from pathlib import Path
from unittest import mock

from tests import support  # noqa: F401  (bin/lib on sys.path)
import host


def cpu(load: float, cores: int, psi: float | None) -> dict:
    loadavg = lambda p: f"{load:.2f} 0.00 0.00 1/100 1\n" if p == Path("/proc/loadavg") else ""   # noqa: E731
    with mock.patch.object(host, "read", loadavg), mock.patch.object(host.os, "cpu_count", return_value=cores), \
            mock.patch.object(host, "_psi", return_value=psi):
        return host._host_cpu()[0]


class HostCpu(unittest.TestCase):
    def test_a_load_of_8_on_4_cores_without_psi_is_bad(self):
        c = cpu(8.0, 4, None)
        self.assertEqual((c["level"], c["load_pct"], c["short"]), ("bad", 200.0, "CPU charge 200 %"))

    def test_psi_at_0_under_a_high_load_no_longer_reads_0(self):
        c = cpu(3.6, 4, 0.0)
        self.assertEqual((c["level"], c["short"]), ("bad", "CPU charge 90 %"))
        self.assertNotEqual(c["short"], "CPU 0 % en attente")

    def test_the_higher_psi_wins(self):
        c = cpu(1.0, 4, 60.0)
        self.assertEqual((c["level"], c["short"]), ("warn", "CPU 60 % en attente"))

    def test_a_light_load_without_psi_is_ok(self):
        self.assertEqual(cpu(0.4, 4, None)["level"], "ok")


if __name__ == "__main__":
    unittest.main()
