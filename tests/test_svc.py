"""bin/lib/svc: systemctl --user under Linux, launchctl under Darwin.

uname, systemctl and launchctl are fakes at the head of PATH: each call is noted
(argv, one line, tab-separated); FAKE_RC is their exit code, FAKE_OUT what they
print. No real service manager is ever called.
"""
import os
import re
import subprocess
import unittest

from tests.support import ROOT, tmp_home

SVC = ROOT / "bin/lib/svc"
FAKE = """#!/bin/sh
{ printf '%s' "$(basename "$0")"; for a in "$@"; do printf '\\t%s' "$a"; done; echo; } >> "$FAKE_LOG"
[ -z "$FAKE_OUT" ] || printf '%s\\n' "$FAKE_OUT"
exit "${FAKE_RC:-0}"
"""
UID = os.getuid()


class Svc(unittest.TestCase):
    def setUp(self):
        self.tmp = tmp_home(self)
        shim = self.tmp / "shim"
        shim.mkdir()
        for name in ("systemctl", "launchctl"):
            (shim / name).write_text(FAKE)
            (shim / name).chmod(0o755)
        (shim / "uname").write_text('#!/bin/sh\necho "$FAKE_UNAME"\n')
        (shim / "uname").chmod(0o755)
        self.log = self.tmp / "calls.log"
        self.env = dict(os.environ, PATH=f"{shim}:{os.environ['PATH']}", FAKE_LOG=str(self.log))

    def svc(self, os_name, *args, rc=0, out=""):
        r = subprocess.run([str(SVC), *args], capture_output=True, text=True, timeout=10,
                           env=dict(self.env, FAKE_UNAME=os_name, FAKE_RC=str(rc), FAKE_OUT=out))
        calls = [line.split("\t") for line in self.log.read_text().splitlines()] if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        return r, calls

    # Linux: exactly the systemctl calls bin/land, bin/console and bin/responder made before.
    def test_linux_restart_is_todays_call_and_its_exit_code(self):
        r, calls = self.svc("Linux", "restart", "guildery-console")
        self.assertEqual((r.returncode, calls), (0, [["systemctl", "--user", "restart", "guildery-console"]]))
        r, _ = self.svc("Linux", "restart", "guildery-console", rc=5)
        self.assertEqual(r.returncode, 5)

    def test_linux_start_does_not_block(self):
        r, calls = self.svc("Linux", "start", "guildery-tick.service")
        self.assertEqual((r.returncode, calls),
                         (0, [["systemctl", "--user", "start", "--no-block", "guildery-tick.service"]]))

    def test_linux_is_active_returns_systemctls_code_and_state(self):
        for rc in (0, 3):
            r, calls = self.svc("Linux", "is-active", "--quiet", "guildery-responder", rc=rc)
            self.assertEqual((r.returncode, calls),
                             (rc, [["systemctl", "--user", "is-active", "--quiet", "guildery-responder"]]))
        # bin/console reads the state (a oneshot running is « activating »).
        r, calls = self.svc("Linux", "is-active", "guildery-compact@production.service", rc=3, out="activating")
        self.assertEqual((r.returncode, r.stdout, calls),
                         (3, "activating\n",
                          [["systemctl", "--user", "is-active", "guildery-compact@production.service"]]))

    # Darwin: the launchd agent app.guildery.<name> in the user's GUI domain.
    def test_darwin_start_and_restart_kickstart_the_agent(self):
        r, calls = self.svc("Darwin", "start", "guildery-tick.service")
        self.assertEqual((r.returncode, calls), (0, [["launchctl", "kickstart", f"gui/{UID}/app.guildery.tick"]]))
        r, calls = self.svc("Darwin", "restart", "guildery-console", rc=113)
        self.assertEqual((r.returncode, calls),
                         (113, [["launchctl", "kickstart", "-k", f"gui/{UID}/app.guildery.console"]]))

    def test_darwin_is_active_follows_the_agents_state(self):
        target = f"gui/{UID}/app.guildery.responder"
        running = "gui/501/app.guildery.responder = {\n\tactive count = 1\n\tstate = running\n}"
        stopped = running.replace("state = running", "state = not running")
        for out, rc, want, state in ((running, 0, 0, "active\n"), (stopped, 0, 3, "inactive\n"),
                                     ("", 113, 3, "inactive\n")):   # 113: the agent is not loaded
            r, calls = self.svc("Darwin", "is-active", "guildery-responder", rc=rc, out=out)
            self.assertEqual((r.returncode, r.stdout, calls), (want, state, [["launchctl", "print", target]]))
            r, _ = self.svc("Darwin", "is-active", "--quiet", "guildery-responder", rc=rc, out=out)
            self.assertEqual((r.returncode, r.stdout), (want, ""))

    def test_a_bad_command_or_an_unknown_system_calls_nothing(self):
        for os_name, args, want in (("Linux", ("stop", "guildery-console"), 2), ("Darwin", ("restart",), 2),
                                    ("Linux", ("start", "a", "b"), 2), ("FreeBSD", ("start", "guildery-tick"), 1)):
            r, calls = self.svc(os_name, *args)
            self.assertEqual((r.returncode, calls), (want, []), args)


class ResponderWake(unittest.TestCase):
    def test_the_prompts_service_commands_are_the_allowed_ones(self):
        # The responder runs only pre-approved Bash: a service command its prompt names but
        # bin/responder doesn't allow would be denied (or relayed to the Director).
        allowed = set(re.findall(r'"Bash\((.*)\)"', (ROOT / "bin/responder").read_text()))
        spans = re.findall(r"`([^`\n]+)`", (ROOT / "operating/prompts/responder.md").read_text())
        named = [s for s in spans if "svc" in s or "systemctl" in s]
        self.assertIn("bin/lib/svc start guildery-tick.service", named)
        self.assertEqual([s for s in named if s not in allowed], [])


if __name__ == "__main__":
    unittest.main()
