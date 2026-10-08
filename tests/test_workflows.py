"""operating/workflows.json (proposal 2026-10-05-d25): who leads which
conversation and which department a role belongs to, read by bin/console at
start, its built-in copy when the file is missing or invalid."""
import contextlib
import io
import json
import unittest
from unittest import mock

from tests.support import ROOT, load_script, tmp_home
from roster import roster_path   # bin/lib, on sys.path once tests.support is imported

CONSOLE = load_script("console")
FILE = ROOT / "operating/workflows.json"
# The departments of this tree, as its scripts resolve them (bin/lib/roster.py): the
# Guildery's, or an instance's cut by bin/instance-new --depts (operating/instances.md § 3).
ROSTER = {d["id"] for d in json.loads(roster_path(ROOT).read_text())["departments"]}


def cut(w: dict, ids: set) -> dict:
    """w named only by the departments ids, by bin/instance-new's rule: a thread
    led by another dropped (owner and committee stay), voices, topic owners and
    gestures of another removed, a role row of another dropped or, if it maps an
    item, kept without its department. The Guildery's roster names every
    department of the built-in copy: there the cut is the copy itself."""
    return dict(w,
                threads={p: dict(k, voices=[v for v in k["voices"] if v in ids]) for p, k in w["threads"].items()
                         if k["lead"] in ("owner", "committee") or k["lead"] in ids},
                roles=[r if r[1] is None or r[1] in ids else [r[0], None, r[2]] for r in w["roles"]
                       if r[1] is None or r[1] in ids or r[2] is not None],
                topic_owners=[v for v in w["topic_owners"] if v in ids],
                issue_gestures={g: v for g, v in w["issue_gestures"].items() if v in ids})


# What bin/console answered before the file (product_led, threads()'s lead,
# scope_of), for a first message to no one and one to tech.
THREADS = {   # subject: (holder, lead with no `to`, lead with to=tech)
    "scope-1.3.10": ("product", "product", "product"),
    "grill-1.3.10": ("product", "product", "product"),
    "grill-topic-x": ("", "governor", "tech"),
    "proposal-x": ("", "ops", "tech"),
    "dept-tech": ("", "tech", "tech"),
    "committee-2026-10-05": ("", "committee", "tech"),
    "issue-12": ("", "governor", "tech"),
}
ROLES = {   # role: scope_of's (items, dept) for a record without scope nor thread
    "build-12": (["issue-12"], "tech"), "review-34": (["pr-34"], "qa"), "improve-x": (["proposal-x"], "ops"),
    "grill-1.3.10": (["grill-1.3.10"], "product"), "grill-topic-x": (["grill-topic-x"], "product"),
    "release-review-1.3.10": (["review-1.3.10"], "qa"), "demo-3": (["issue-3"], None),
    "straighten-1.3.10": (["straighten-1.3.10"], "devops"), "postmortem-1.3.10": (["postmortem-1.3.10"], "ops"),
    "brief-ab12": (["ask-ab12"], "governor"), "compact-x": ([], "ops"), "governor": ([], "governor"),
    "dept-tech": ([], "tech"), "build-foo": ([], "tech"), "improve-": ([], "ops"),
}


class Workflows(unittest.TestCase):
    def use(self, w):
        p = mock.patch.object(CONSOLE, "WF", w)
        p.start()
        self.addCleanup(p.stop)

    def load(self, path):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            w = CONSOLE.load_workflows(path)
        return w, err.getvalue()

    def shipped(self):
        w, err = self.load(FILE)
        self.assertEqual(err, "")
        return w

    def test_shipped_file_is_v1_and_the_built_in_copy(self):
        # a missing file then behaves exactly like the shipped one (in an
        # instance with fewer departments: like the copy cut to its roster)
        w = self.shipped()
        self.assertEqual({k: v for k, v in w.items() if k != "about"}, cut(CONSOLE.WORKFLOWS_BUILTIN, ROSTER))

    def test_every_department_named_is_in_the_roster(self):
        w = self.shipped()
        named = {("lead", p): k["lead"] for p, k in w["threads"].items() if k["lead"] not in ("owner", "committee")}
        named |= {("voice", p, v): v for p, k in w["threads"].items() for v in k["voices"]}
        named |= {("role", r): d for r, d, _ in w["roles"] if d}
        named |= {("topic_owner", v): v for v in w["topic_owners"]}
        named |= {("gesture", g): v for g, v in w["issue_gestures"].items()}
        self.assertEqual({k: v for k, v in named.items() if v not in ROSTER}, {})

    def test_shipped_file_gives_todays_leads_and_scopes(self):
        # The built-in copy gives today's values; the shipped file too, but for
        # the departments its roster lacks (an instance's): a thread such a
        # department led is no thread (the governor answers), a role of its has
        # no department, it owns no topic and no gesture.
        builtin = CONSOLE.WORKFLOWS_BUILTIN
        for w, ids in ((self.shipped(), ROSTER), (builtin, None)):
            def gone(dept):
                return ids is not None and dept is not None and dept not in ids
            self.use(w)
            for subj, want in THREADS.items():
                p = max((p for p in builtin["threads"] if subj.startswith(p + "-")), key=len, default="")
                if p and gone(builtin["threads"][p]["lead"]) and builtin["threads"][p]["lead"] not in ("owner", "committee"):
                    want = ("", "governor", "tech")
                holder, lead, to_tech = want
                with self.subTest(subject=subj, file=ids is not None):
                    self.assertEqual(CONSOLE.thread_holder(subj), holder)
                    self.assertEqual(CONSOLE.thread_agent(subj), lead)
                    self.assertEqual(CONSOLE.thread_agent(subj, "tech"), to_tech)
            for role, (items, dept) in ROLES.items():
                if not role.startswith("dept-") and gone(dept):   # dept-<id>: its own name gives the department
                    dept = None
                with self.subTest(role=role, file=ids is not None):
                    self.assertEqual(CONSOLE.scope_of({"role": role}), {"items": items, "dept": dept})
            self.assertEqual(list(w["topic_owners"]), [v for v in ("product", "tech") if not gone(v)])
            self.assertEqual(set(w["issue_gestures"].values()), {v for v in ("governor", "product", "qa", "design") if not gone(v)})

    def test_missing_or_invalid_file_falls_back_with_a_log_line(self):
        home = tmp_home(self)
        good = json.loads(FILE.read_text())
        bad = {
            "missing": None, "not json": "{", "version 2": dict(good, version=2),
            "lead not a string": dict(good, threads=dict(good["threads"], scope={"lead": 3, "voices": []})),
            "voices missing": dict(good, threads=dict(good["threads"], dept={"lead": "owner"})),
            "row of two": dict(good, roles=good["roles"] + [["x-", "tech"]]),
            "bad regex": dict(good, roles=good["roles"] + [["(x", "tech", None]]),
            "item group past the regex's": dict(good, roles=good["roles"] + [["x-(.+)", None, "x-{1}"]]),
            "row with neither": dict(good, roles=good["roles"] + [["x-", None, None]]),
            "gestures a list": dict(good, issue_gestures=["governor"]),
        }
        for why, content in bad.items():
            with self.subTest(why):
                path = home / "operating/workflows.json"
                path.unlink(missing_ok=True)
                if content is not None:
                    path.write_text(content if isinstance(content, str) else json.dumps(content))
                w, err = self.load(path)
                self.assertIs(w, CONSOLE.WORKFLOWS_BUILTIN)
                self.assertTrue(err.startswith("console: workflows.json not used ("), err)
                self.assertEqual(err.count("\n"), 1)

    def test_another_instance_declares_its_own(self):
        w = json.loads(json.dumps(CONSOLE.WORKFLOWS_BUILTIN))   # not the shipped file: an instance may have cut its grill
        w["threads"]["grill"]["lead"] = "research"
        w["threads"]["review"] = {"lead": "audit", "holds": True, "voices": ["audit"]}
        w["roles"] = [["(build|fix)-", "engineering", None], ["build-(\\d+)$", None, "issue-{0}"]]
        home = tmp_home(self)
        (home / "operating/workflows.json").write_text(json.dumps(w))
        self.use(self.load(home / "operating/workflows.json")[0])
        self.assertEqual(CONSOLE.thread_holder("grill-1.3.10"), "research")
        self.assertEqual(CONSOLE.thread_holder("grill-topic-x"), "")
        self.assertEqual(CONSOLE.thread_holder("review-2026"), "audit")
        self.assertEqual(CONSOLE.scope_of({"role": "build-12"}), {"items": ["issue-12"], "dept": "engineering"})
