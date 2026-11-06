"""bin/tick --dry-run (proposal 2026-10-05-d20): the steps a tick would take on
the current state, printed, with nothing written and no child that acts."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

from tests.support import ROOT, tmp_home

TICK = ROOT / "bin/tick"
# What a dry run must never call: the network, the services, the tick lock.
WATCHED = ("gh", "curl", "systemctl", "flock", "git")


def files(home: Path) -> dict:
    """Every file under the home (directories left out): path → (size, mtime, sha256)."""
    out = {}
    for p in home.rglob("*"):
        if p.is_file() or p.is_symlink():
            st = p.lstat()
            out[str(p.relative_to(home))] = (st.st_size, st.st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
    return out


class TickDryRun(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        h = self.home
        (h / "departments/roster.json").write_text('{"departments": [{"id": "product", "name": "Produit"}]}\n')
        # A Director message to route, a turn waiting in the governor's box, a
        # reply to file, agent mail that would wake the governor.
        (h / "bridge/inbox/hello.md").write_text("---\nfrom: director\n---\nBonjour\n")
        (h / "bridge/inbox/to-governor").mkdir()
        (h / "bridge/inbox/to-governor/turn.md").write_text("---\nthread: dept-governor\n---\nOù en est la release ?\n")
        (h / "bridge/outbox/reply.md").write_text("---\nfrom: governor\nthread: dept-governor\nchannel: console\n---\nOK\n")
        (h / "runtime/mailboxes/governor/20261006T100000-sweep.md").write_text("from: sweep\n\nPR #1 needs fixes\n")
        (h / "operating/prompts").mkdir()
        (h / "operating/prompts/governor.md").write_text("# governor\n")
        (h / "memory/journal").mkdir(parents=True)
        (h / "memory/journal/2026-10-06.md").write_text("# journal\n")
        # A fresh quota reading, well on pace: the whole tick runs (no reading
        # is quota unknown, which stops it at step 4).
        now = int(time.time())
        iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
        self.usage = h / "runtime/usage.json"
        self.usage.write_text(json.dumps({"fetched_at": now,
                                          "five_hour": {"utilization": 10, "resets_at": iso(now + 7200)},
                                          "seven_day": {"utilization": 10, "resets_at": iso(now + 3 * 86400)}}))
        # Recording stubs for what must not run; git still answers the reads.
        stubs = Path(tempfile.mkdtemp(prefix="guildery-tick-stubs-"))
        self.addCleanup(shutil.rmtree, stubs, True)
        self.calls = stubs / "calls.log"
        real_git = shutil.which("git")
        for name in WATCHED:
            tail = f'exec {real_git} "$@"' if name == "git" else "exit 1"
            (stubs / name).write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.calls}"\n{tail}\n')
            (stubs / name).chmod(0o755)
        # No real credentials: no file, and on macOS no Keychain (bin/usage's fallback), so the
        # quota is never fetched, nor a token read.
        (stubs / "security").write_text("#!/bin/sh\nexit 1\n")
        (stubs / "security").chmod(0o755)
        # df of / answers TEST_DF_AVAIL_B bytes free (100 GiB by default: the host's disk never shows).
        (stubs / "df").write_text('#!/bin/sh\nif [ "$*" = "-B1 --output=avail /" ]; then printf \'Avail\\n%s\\n\' "$TEST_DF_AVAIL_B"; exit 0; fi\n'
                                  f'exec {shutil.which("df")} "$@"\n')
        (stubs / "df").chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in ("TICK_DRY_RUN", "MODULES_OFF")}
        self.env.update(GUILDERY_HOME=str(h), PATH=f"{stubs}:{os.environ['PATH']}",
                        GUILDERY_CACHE=str(h / "absent/cache"),   # parent missing: nothing created
                        SECRETS_FILE=str(h / "absent.env"), INKLYNE_DIR=str(h / "absent/inklyne"),
                        CLAUDE_CREDENTIALS=str(h / "absent/credentials.json"), TEST_DF_AVAIL_B=str(100 << 30))

    def dry(self, *args: str, **env: str) -> list[str]:
        before = files(self.home)
        r = subprocess.run([str(TICK), *args], env={**self.env, **env}, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(files(self.home), before, "a dry run created, changed or removed a file")
        calls = self.calls.read_text().splitlines() if self.calls.exists() else []
        self.assertEqual([c for c in calls if not c.startswith("git ") or " fetch" in c], [],
                         "a dry run called gh, curl, systemctl, flock or git fetch")
        lines = r.stdout.splitlines()
        self.assertFalse([l for l in lines if re.match(r"\d{4}-\d\d-\d\dT", l)], "timestamped lines")
        return lines

    @staticmethod
    def steps(lines: list[str]) -> list[str]:
        """The step ids, in order, each once: a step line is the unindented one."""
        ids = []
        for l in lines:
            if l and not l.startswith(" ") and l.split()[0] not in ids:
                ids.append(l.split()[0])
        return ids

    def test_paused_stops_at_paused(self):
        (self.home / "operating/PAUSE").write_text("Director: pause\n")
        lines = self.dry("--dry-run")
        self.assertEqual(self.steps(lines)[-1], "3")
        self.assertIn("    log: paused", lines)
        self.assertIn("paused", lines[-1])

    def test_quota_unknown_stops_at_4_and_notifies_once_an_hour(self):
        self.usage.unlink()
        lines = self.dry("--dry-run")
        self.assertEqual(self.steps(lines)[-1], "4")
        self.assertIn("    act: drive_state quota-unknown", "\n".join(lines))
        self.assertEqual(len([l for l in lines if l.startswith("    act: bin/notify ")]), 1)
        self.assertNotIn("act: bin/converse", "\n".join(lines))
        # Notified less than an hour ago: no second notice.
        stamp = self.home / "runtime/drive/quota-unknown.notified"
        stamp.parent.mkdir(exist_ok=True)
        stamp.touch()
        os.utime(stamp, (time.time() - 1800,) * 2)
        lines = self.dry("--dry-run")
        self.assertEqual(self.steps(lines)[-1], "4")
        self.assertFalse([l for l in lines if l.startswith("    act: bin/notify ")])

    def launch_deaths(self, n: int, ago: int = 300):
        """The governor's last `n` sessions died at launch (1 s, 0 turn, omp's
        « No API key »), 150 s apart, the last one started `ago` s ago."""
        now = int(time.time())
        iso = lambda t: datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")
        for i in range(n):
            at = now - ago - (n - 1 - i) * 150
            sid = f"dead{i}"
            rec = self.home / f"runtime/sessions/{sid}.json"
            rec.write_text(json.dumps({"id": sid, "role": "governor", "status": "failed", "started_at": iso(at),
                                       "ended_at": iso(at + 1), "exit_code": 1, "turns": 0, "cost_usd": 0}))
            os.utime(rec, (at + 1,) * 2)
            (self.home / "runtime/logs").mkdir(parents=True, exist_ok=True)
            (self.home / f"runtime/logs/{sid}.err").write_text(
                "error: No API key found for anthropic.\n\nUse /login, set an API key environment variable\n")

    def test_launch_outage_holds_the_wake_and_notifies_once(self):
        """Proposal 2026-10-31-d7: 4 launch deaths, the last 5 min ago: the next try is 10 min after it."""
        self.launch_deaths(4)
        lines = self.dry("--dry-run")
        text = "\n".join(lines)
        self.assertEqual(self.steps(lines)[-1], "6")
        self.assertNotIn("act: bin/guildery spawn governor", text)
        notices = [l for l in lines if l.startswith("    act: bin/notify ")]
        self.assertEqual(len(notices), 1)
        self.assertIn("error: No API key found for anthropic. Use /login", notices[0])
        self.assertIn("rôles touchés : governor ×4", notices[0])
        self.assertIn("    act: drive_state launch-outage error: No API key found for anthropic. : 4 morts depuis", text)
        self.assertIn("act: touch -d @<tick> runtime/drive/launch-outage.notified", text)
        # A conversation turn still starts (step 4b, before the guard).
        self.assertIn("act: bin/converse governor dept-governor", text)
        # Notified less than 6 hours ago: held, no second notice.
        stamp = self.home / "runtime/drive/launch-outage.notified"
        stamp.parent.mkdir(exist_ok=True)
        stamp.touch()
        os.utime(stamp, (time.time() - 5 * 3600,) * 2)
        lines = self.dry("--dry-run")
        self.assertFalse([l for l in lines if l.startswith("    act: bin/notify ")])
        self.assertNotIn("act: bin/guildery spawn governor", "\n".join(lines))
        self.assertIn("act: drive_state launch-outage", "\n".join(lines))
        # Past the next try (3 deaths: 5 min after the last one, started 7 min ago): one wake.
        for p in (self.home / "runtime/sessions").glob("dead*.json"):
            p.unlink()
        self.launch_deaths(3, ago=420)
        self.assertIn("act: bin/guildery spawn governor", "\n".join(self.dry("--dry-run")))

    def test_no_outage_wakes_and_clears_the_stamp(self):
        self.launch_deaths(2)
        stamp = self.home / "runtime/drive/launch-outage.notified"
        stamp.parent.mkdir(exist_ok=True)
        stamp.touch()
        text = "\n".join(self.dry("--dry-run"))
        self.assertIn("act: rm -f runtime/drive/launch-outage.notified", text)
        self.assertIn("    log: launch outage over", text)
        self.assertIn("act: bin/guildery spawn governor", text)
        self.assertNotIn("launch-outage", text.replace("runtime/drive/launch-outage.notified", ""))

    def test_lists_the_steps_and_acts_nothing(self):
        for how, args, env in (("--dry-run", ("--dry-run",), {}), ("TICK_DRY_RUN=1", (), {"TICK_DRY_RUN": "1"})):
            with self.subTest(how=how):
                lines = self.dry(*args, **env)
                self.assertEqual(self.steps(lines),
                                 ["1", "1b", "1c", "2", "2b", "2c", "3", "3'", "3''", "3'''", "4", "4b",
                                  "5", "5a", "5a'", "5b", "5c", "6"])
                text = "\n".join(lines)
                # What the state calls for, printed: the route, the filing, the
                # turn, the wake; the release sync needs GitHub.
                self.assertIn("act: mv bridge/inbox/hello.md bridge/inbox/to-governor/", text)
                self.assertIn("act: mv bridge/outbox/reply.md bridge/outbox/sent/", text)
                self.assertIn("act: bin/converse governor dept-governor", text)
                self.assertIn("act: bin/guildery spawn governor", text)
                self.assertIn("5a' sync: non évalué : dépend de gh", text)
                calls = self.calls.read_text() if self.calls.exists() else ""
                self.assertNotIn("push", calls)   # step 2c pr: the PR of a context card is neither pushed nor opened by a dry run
                self.assertNotIn("gh pr", calls)

    def test_delivery_mode_runs_no_release_step(self):
        # DELIVERY_BASE (an instance that delivers straight onto a branch): no release train, so no
        # release step is scanned (grill, release-review, sync, straighten, release-watch, postmortem).
        text = "\n".join(self.dry("--dry-run", DELIVERY_BASE="staging"))
        self.assertIn("5a' release steps: skipped (delivery mode: DELIVERY_BASE=staging", text)
        self.assertNotIn("5a' sync", text)
        # Unset, the steps are asked as before.
        self.assertIn("5a' sync: non évalué : dépend de gh", "\n".join(self.dry("--dry-run")))

    def turns_at_4b(self) -> list[str]:
        """The governor's turns step 4b starts, with a second thread waiting
        (newer than dept-governor's message)."""
        box = self.home / "bridge/inbox/to-governor"
        (box / "card.md").write_text("---\nthread: issue-2261\n---\nEt celle-ci ?\n")
        os.utime(box / "turn.md", (time.time() - 60,) * 2)
        lines = self.dry("--dry-run")
        at = next(i for i, l in enumerate(lines) if l.startswith("4b "))
        end = next(i for i in range(at + 1, len(lines)) if lines[i] and not lines[i].startswith(" "))
        return [l for l in lines[at:end] if l.startswith("    act: bin/converse ")]

    def test_governor_threads_get_a_turn_each_up_to_the_cap(self):
        self.assertEqual(self.turns_at_4b(), ["    act: bin/converse governor dept-governor",
                                              "    act: bin/converse governor issue-2261"])

    def test_governor_turns_max_1_starts_the_oldest_thread_only(self):
        (self.home / "instance.conf").write_text('GOVERNOR_TURNS_MAX="1"\n')
        self.assertEqual(self.turns_at_4b(), ["    act: bin/converse governor dept-governor"])

    def idle_auto(self, pool: dict, queued: bool, used: float = 10, before: float = 9.9) -> str:
        """The drive line of a dry run where everything but the idle rule lets an
        auto mail go: a routine on, the machine and the disk read as keeping up,
        AUTO_MODE idle on `pool`; the week at `used` % now and `before` % two
        hours ago, the reset in 72 h (by default ~86 % of the week set to be lost)."""
        h = self.home
        (h / "operating/routines.json").write_text(json.dumps({"routines": [
            {"id": "flake", "title": "Tests instables", "goal": "g", "priority": "normale", "enabled": True}]}))
        (h / "operating/workers.json").write_text(json.dumps({**pool, "auto": "idle"}))
        for p in ("operating/routines.json", "operating/workers.json"):   # in the auto key: one state across runs
            os.utime(h / p, (1_790_000_000,) * 2)
        (h / "instance.conf").write_text('MIN_FREE_GIB="0" DRIVE_LOAD_PER_CORE_MAX="1000" DRIVE_CPU_WAIT_MAX="100"\n')
        if queued:   # a Go refused for a full pool: the chantiers borrow no improve place
            (h / "runtime/improve-queue").mkdir(parents=True, exist_ok=True)
            (h / "runtime/improve-queue/2026-10-07-d9").write_text("2026-10-07T08:00:00+02:00\n")
        # Two hours ago the week was at `before`, now at `used`: the rate of the projection.
        u = json.loads(self.usage.read_text())
        u["seven_day"]["utilization"] = used
        self.usage.write_text(json.dumps(u))
        then = datetime.fromtimestamp(u["fetched_at"] - 7200).astimezone().isoformat(timespec="seconds")
        (h / "runtime/logs").mkdir(parents=True, exist_ok=True)
        (h / "runtime/logs/tick.log").write_text(
            f"{then} idle ({before} % utilisés · resets {u['seven_day']['resets_at'][:16]}Z)\n")
        lines = self.dry("--dry-run")
        return next(l for l in lines if l.startswith("    drive: "))

    def test_idle_auto_goes_on_while_more_slots_are_free_than_kept(self):
        # pool 5, improve 1, no Go waiting: 5 chantier slots, 0 running.
        drive = self.idle_auto({"pool": 5, "improve": 1}, queued=False)
        self.assertIn("auto: non évalué : dépend de gh (lot de la semaine", drive)
        self.assertNotIn("no auto", drive)

    def test_idle_auto_refused_when_free_slots_are_only_the_kept_one(self):
        # pool 2, improve 1, a Go waiting: the chantiers' cap is 1, its one free slot kept.
        drive = self.idle_auto({"pool": 2, "improve": 1}, queued=True)
        self.assertIn("no auto: 1 slot(s) libre(s), 1 gardé(s) pour la release", drive)

    def test_an_auto_start_waiting_in_the_queue_counts_against_auto_max(self):
        """Proposal 2026-10-23-d3: a start held in runtime/spawn-queue/ with
        `--release auto/…` is an auto chantier; one for a release is not."""
        queue = self.home / "runtime/spawn-queue"
        queue.mkdir(parents=True)
        entry = lambda name, rel: (queue / f"{name}.json").write_text(json.dumps({
            "queued_at": "2026-10-22T20:29:40Z", "role": name, "reason": "gap", "prompt": f"{name}.prompt.md",
            "args": ["--model", "default", "--release", rel]}))
        entry("20261022T202940-1-build-1", "1.5.1")
        self.assertNotIn("no auto", self.idle_auto({"pool": 5, "improve": 1}, queued=False))
        entry("20261022T202941-2-build-2833", "auto/2026-10-26")
        self.assertIn("no auto: 1/1 auto chantiers (dont 1 en file)",
                      self.idle_auto({"pool": 5, "improve": 1}, queued=False))

    def auto_after_mail(self, age_h: float, key: str | None = None, **change) -> str:
        """The drive line once runtime/drive/auto.key holds the state the previous
        dry run read (or `key`, written as is) as mailed `age_h` hours ago;
        `session` adds a session of the lot, `burn` a 5-hour burn instruction."""
        session, budget = self.home / "runtime/sessions/s-auto.json", self.home / "operating/budget.json"
        held = self.home / "runtime/drive/auto.key"
        for p in (session, budget, held):
            p.unlink(missing_ok=True)
        first = self.idle_auto({"pool": 5, "improve": 1}, queued=False)
        branch = re.search(r"sinon (auto/\S+),", first).group(1)
        at = int(time.time() - age_h * 3600)
        if key is None:
            key = json.dumps({"key": re.search(r"clé ([0-9a-f]{64})", first).group(1),
                              "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))})
        held.parent.mkdir(parents=True, exist_ok=True)
        held.write_text(key + "\n")
        if change.get("session"):
            session.parent.mkdir(parents=True, exist_ok=True)
            session.write_text(json.dumps({"id": "s-auto", "role": "review-1", "release": branch,
                                           "status": "done", "model": "m"}))
        if change.get("burn"):
            until = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600))
            budget.write_text(json.dumps({"five_hour": {"mode": "burn", "until": until}}))
        drive = self.idle_auto({"pool": 5, "improve": 1}, queued=False)
        self.held_at = datetime.fromtimestamp(at, ZoneInfo("Europe/Paris")).strftime("%H:%M")
        return drive

    def test_auto_held_while_the_state_is_the_last_mails_and_younger_than_the_cap(self):
        """Proposal 2026-10-23-d3: same lot, objective, sessions and settings as
        the last auto mail, under 4 h ago: no mail."""
        for age_h in (0.1, 3.9):
            with self.subTest(age_h=age_h):
                drive = self.auto_after_mail(age_h)
                self.assertIn(f"no auto: même état que le mail de {self.held_at}", drive)

    def test_auto_goes_on_a_new_state_an_old_mail_a_burn_or_an_unreadable_key(self):
        for why, kw in (("a session of the lot", {"age_h": 0.1, "session": True}),
                        ("4 h since the mail", {"age_h": 4.02}),
                        ("1 h cap under burn", {"age_h": 1.02, "burn": True}),
                        ("unreadable key", {"age_h": 0.1, "key": "not json"})):
            with self.subTest(why=why):
                drive = self.auto_after_mail(**kw)
                self.assertIn("auto: non évalué : dépend de gh (lot de la semaine", drive)
                self.assertNotIn("no auto", drive)

    def objection_wakes(self, thread: str, sender: str, marked: bool) -> list[str]:
        """The sends to Product step 2b prints for one reply of `sender` in
        `thread`, written by a session of its own in that thread."""
        h = self.home
        started = datetime.fromtimestamp(time.time() - 3600).astimezone().isoformat(timespec="seconds")
        (h / "runtime/sessions/s-voice.json").write_text(json.dumps({
            "id": "s-voice", "role": f"dept-{sender}", "scope": {"dept": sender}, "thread": thread,
            "started_at": started, "status": "done", "model": "m"}))
        marker = "objection: yes\n" if marked else ""
        (h / "bridge/outbox/voice.md").write_text(
            f"---\nfrom: {sender}\nthread: {thread}\nreply_to: x\n{marker}channel: console\n---\nNon : #1 hors du patch.\n")
        lines = self.dry("--dry-run")
        return [l for l in lines if l.startswith("    act: env GUILDERY_SESSION_ID=")]

    def test_an_objection_in_a_cadrage_wakes_product(self):
        self.assertEqual(self.objection_wakes("scope-9.9.9", "qa", True), [
            "    act: env GUILDERY_SESSION_ID=s-voice bin/guildery send product --thread scope-9.9.9 "
            "qa conteste ta proposition (sa réponse est dans le fil) : tour de synthèse."])
        self.assertEqual(len(self.objection_wakes("grill-9.9.9", "tech", True)), 1)

    def test_no_marker_product_itself_or_a_topic_grill_wakes_no_one(self):
        for thread, sender, marked in (("scope-9.9.9", "qa", False), ("scope-9.9.9", "product", True),
                                       ("grill-topic-x", "qa", True)):
            with self.subTest(thread=thread, sender=sender, marked=marked):
                self.assertEqual(self.objection_wakes(thread, sender, marked), [])

    def test_auto_goes_when_the_week_is_behind_the_line_though_little_is_lost(self):
        # 96 h of 168 gone: the line is at 57.1 %, the week at 52.1 % (5 points
        # behind); at 0.6 %/h for the 72 h left, ~5 % lost, under AUTO_MIN_LOST_PCT.
        drive = self.idle_auto({"pool": 5, "improve": 1}, queued=False, used=52.1, before=50.9)
        self.assertIn("auto: non évalué : dépend de gh (lot de la semaine", drive)
        self.assertIn("déclenché par 5 points de retard sur la ligne droite", drive)
        self.assertNotIn("no auto", drive)

    def test_no_auto_when_the_week_is_ahead_of_the_line(self):
        # The week at 60 %, 2.9 points ahead of the line; ~4 % lost at 0.5 %/h.
        drive = self.idle_auto({"pool": 5, "improve": 1}, queued=False, used=60, before=59)
        self.assertIn("no auto: ~4 % perdus, -2.9 points de retard (seuils 10 %, 3 points)", drive)

    def test_auto_goes_on_the_projected_loss_late_in_a_week_ahead_of_the_line(self):
        # Under « Tout consommer » (no weekly pace), the week at 84 %, 26.9 points ahead
        # of the line: at 0.05 %/h for the 72 h left, ~12.4 % lost, over
        # AUTO_MIN_LOST_PCT (10) though 20 % can no longer be.
        until = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 86400))
        (self.home / "operating/budget.json").write_text(json.dumps({"week": {"mode": "burn", "until": until}}))
        drive = self.idle_auto({"pool": 5, "improve": 1}, queued=False, used=84, before=83.9)
        self.assertIn("déclenché par ~12.4 % perdus au reset", drive)
        self.assertNotIn("no auto", drive)

    def disk_lines(self, gib: int) -> list[str]:
        """Step 5's disk warning with `gib` GiB free on /: its step line and its acts."""
        lines = self.dry("--dry-run", TEST_DF_AVAIL_B=str(gib << 30))
        return [l for l in lines if l.startswith("5 disk") or l.startswith("    act: ") and "disk" in l]

    def test_disk_under_the_warning_mails_the_governor_once_a_day(self):
        """Under DISK_WARN_GIB (12) free GiB on /, one `from: disk` mail, then none for 24 h."""
        self.assertEqual(self.disk_lines(10), ["5 disk: 10 GiB free on /, under 12: mail the governor",
                                               "    act: write runtime/mailboxes/governor/<now>-disk.md",
                                               "    act: touch -d @<tick> runtime/disk.warned"])
        for gib in (12, 13):
            self.assertEqual(self.disk_lines(gib), [f"5 disk: {gib} GiB free on /, warning under 12"])
        warned = self.home / "runtime/disk.warned"
        warned.touch()
        os.utime(warned, (time.time() - 23 * 3600,) * 2)
        self.assertEqual(self.disk_lines(10), ["5 disk: 10 GiB free on /, under 12, governor warned less than 24 h ago"])
        os.utime(warned, (time.time() - 25 * 3600,) * 2)
        self.assertIn("    act: write runtime/mailboxes/governor/<now>-disk.md", self.disk_lines(10))

    def test_no_improve_skips_landing_queue_and_instance_prs(self):
        """operating/NO_IMPROVE (Director, 2026-10-08): no landing, no « relance » mail for a queued Go,
        no instance-PR pass (a new PR wakes AIOps to frame it); without the file all three are due."""
        queue = self.home / "runtime/improve-queue"
        queue.mkdir(parents=True)
        (queue / "2026-10-08-d1").write_text("2026-10-08T09:00:00+00:00\n")
        text = "\n".join(self.dry("--dry-run"))
        self.assertIn("2c land: the longest-waiting ready improve-* branch", text)
        self.assertIn("2c improve-queue: relaunch improve-2026-10-08-d1", text)
        self.assertIn("3' instance-prs: due", text)
        self.assertIn("act: bin/instance-prs", text)
        (self.home / "operating/NO_IMPROVE").write_text("Debussy\n")
        lines = self.dry("--dry-run")
        text = "\n".join(lines)
        for step in ("2c land: skipped (operating/NO_IMPROVE)", "2c pr: skipped (operating/NO_IMPROVE)", "2c improve-queue: skipped (operating/NO_IMPROVE)",
                     "3' instance-prs: skipped (operating/NO_IMPROVE)"):
            self.assertIn(step, lines)
        self.assertNotIn("improve-queue-", text)   # no mail to the governor
        self.assertNotIn("act: bin/instance-prs", text)
        self.assertEqual(self.steps(lines), ["1", "1b", "1c", "2", "2b", "2c", "3", "3'", "3''", "3'''", "4", "4b",
                                             "5", "5a", "5a'", "5b", "5c", "6"])   # the rest of the tick goes on

    def ops_run_model(self, policy: dict | None, used: float = 10) -> str:
        """The --model of step 6's ops run, the console's governor default at slow,
        the week `used` % with 3 days left (10: on pace, 80: ahead)."""
        conv = self.home / "bridge/conversations"
        conv.mkdir(parents=True, exist_ok=True)
        (conv / "defaults.json").write_text('{"governor": {"model": "slow"}}\n')
        pol = self.home / "operating/model-policy.json"
        if policy is None:
            pol.unlink(missing_ok=True)
        else:
            pol.write_text(json.dumps(policy))
        usage = json.loads(self.usage.read_text())
        usage["seven_day"]["utilization"] = used
        self.usage.write_text(json.dumps(usage))
        spawn = [l for l in self.dry("--dry-run") if "act: bin/guildery spawn governor" in l]
        self.assertEqual(len(spawn), 1, spawn)
        return re.search(r"--model (\S+)", spawn[0]).group(1)

    def test_ops_run_takes_governor_ops_over_the_governor_default(self):
        """Proposal 2026-10-19-d1: model-policy.json's governor-ops wins over the
        console's governor default; ahead of pace, scout all the same."""
        policy = {"governor-ops": {"model": "default", "smol": "scout"}}
        self.assertEqual(self.ops_run_model(policy), "default")
        self.assertEqual(self.ops_run_model(policy, used=80), "scout")

    def test_ops_run_without_governor_ops_takes_the_governor_default(self):
        self.assertEqual(self.ops_run_model({"build": {"model": "default"}}), "slow")
        self.assertEqual(self.ops_run_model(None), "slow")


if __name__ == "__main__":
    unittest.main()
