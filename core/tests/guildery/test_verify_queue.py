"""The cut of a run at its timeout, where the process group is already gone."""
import signal
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service import _verify_queue as VQ  # noqa: E402


class Stop(unittest.TestCase):
    def test_a_group_that_is_gone_is_a_cut_already_done_whatever_the_errno(self):
        """macOS answers EPERM (not ESRCH) to killpg on a group left with a zombie leader."""
        for err in (ProcessLookupError, PermissionError):
            with self.subTest(err=err.__name__):
                proc = mock.Mock(pid=4242)
                with mock.patch.object(VQ.os, "killpg", side_effect=err) as kp:
                    VQ._stop(proc, True, grace_s=0)
                self.assertEqual([c.args[1] for c in kp.call_args_list], [signal.SIGTERM, signal.SIGKILL])
                self.assertEqual(proc.wait.call_count, 2)


if __name__ == "__main__":
    unittest.main()
