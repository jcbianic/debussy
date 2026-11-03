"""bin/console routines_save: an objective's file scope (`paths`, Director
2026-10-05, ask 1908e8d7a7 B), validated when saved, never protected."""
import json
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


@ice
class RoutineScope(unittest.TestCase):
    def setUp(self):
        self.cat = tmp_home(self) / "operating/routines.json"
        p = mock.patch.object(CONSOLE, "ROUTINE_CAT", self.cat)
        p.start()
        self.addCleanup(p.stop)
        self.cat.write_text(json.dumps({"about": "a", "routines": [
            {"id": "flake", "title": "Flakes", "goal": "g", "enabled": True, "priority": "normale", "by": "x", "at": "y"}]}))

    def stored(self, oid="flake"):
        return next(o for o in json.loads(self.cat.read_text())["routines"] if o["id"] == oid)

    def test_scope_saved_cleaned_and_kept_when_left_out(self):
        o = CONSOLE.routines_save({"id": "flake", "paths": [" backend/pyproject.toml ", "backend/app/core/", "", "backend/pyproject.toml"]})
        self.assertEqual(o["paths"], ["backend/pyproject.toml", "backend/app/core/"])
        CONSOLE.routines_save({"id": "flake", "title": "Flakes, again"})
        self.assertEqual(self.stored()["paths"], ["backend/pyproject.toml", "backend/app/core/"])

    def test_empty_scope_is_absent(self):
        CONSOLE.routines_save({"id": "flake", "paths": ["backend/app/core/"]})
        CONSOLE.routines_save({"id": "flake", "paths": []})
        self.assertNotIn("paths", self.stored())
        CONSOLE.routines_save({"title": "Build backend", "goal": "g"})
        self.assertNotIn("paths", self.stored("build-backend"))

    def test_refused_entries_leave_the_file_unchanged(self):
        before = self.cat.read_text()
        for bad in (["backend/app/auth/"], ["backend/alembic/env.py"], ["infra/"], ["frontend/src/ai/prompts.ts"],
                    ["/etc/passwd"], ["backend/../infra/"], ["backend//app/"], ["./backend/"], ["backend/*.py"],
                    ["backend/app core.py"], "backend/", [3], ["x" * 201], [f"f{i}" for i in range(21)]):
            with self.subTest(paths=bad), self.assertRaises(ValueError):
                CONSOLE.routines_save({"id": "flake", "paths": bad})
        self.assertEqual(self.cat.read_text(), before)

    def test_author_is_not_auth(self):
        self.assertEqual(CONSOLE.routines_save({"id": "flake", "paths": ["backend/app/authoring/"]})["paths"],
                         ["backend/app/authoring/"])
