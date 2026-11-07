"""src/guildery layers: api -> service -> repository, service -> domain, repository -> domain; domain imports nothing of ours.
And the core knows no extension by name: the voice (modules.json id `voix`) lives in extensions/voice (docs/operating/extensions.md)."""
import ast
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[1])
SRC = ROOT / "core/src"
LAYERS = ("api", "service", "repository", "domain")
ALLOWED = {
    "api": {"api", "service", "domain"},
    "service": {"service", "repository", "domain"},
    "repository": {"repository", "domain"},
    "domain": {"domain"},
}


# The core's Python (the engine and the console v2's gateway) says neither `voice` nor `voix`, but for the ROLE sense: the voices of a
# conversation (who can speak in a thread: the department, a second voice that contests a proposal, a supervisor's session).
NAMES = re.compile(r"voice|voix", re.IGNORECASE)
ROLE_SENSE = {   # file (relative to core/) → why the word stays
    "src/guildery/domain/policy.py": "Policy.voices_for: who speaks in a thread",
    "src/guildery/service/talk.py": "a second voice contested Product's proposal",
    "src/guildery/service/_converse.py": "« a second voice in it »: a conversation's speaker",
    "src/guildery/service/_tick_messages.py": "a second voice contested Product's proposal",
    "src/guildery/service/sessions.py": "the voices of a batch: who speaks",
}


def extension_names(core: Path = ROOT / "core") -> list[str]:
    """Files of the core's Python naming the voice extension, the role-sense allowlist aside."""
    found = []
    for f in sorted([*(core / "src").rglob("*.py"), *(core / "console2/gateway/guildery_gateway").rglob("*.py")]):
        rel = f.relative_to(core).as_posix()
        if rel not in ROLE_SENSE and NAMES.search(f.read_text()):
            found.append(rel)
    return found


def violations(src: Path) -> list[str]:
    """What breaks the layer rules under `src` (the folder holding the guildery package)."""
    found = []
    for f in sorted((src / "guildery").rglob("*.py")):
        parts = f.relative_to(src).with_suffix("").parts  # guildery, layer, ...
        if len(parts) < 2 or parts[1] not in LAYERS:
            continue
        layer = parts[1]
        pkg = list(parts[:-1])
        for name in imported_modules_of(f, pkg):
            top = name.split(".")
            if top[0] == "guildery":
                target = top[1] if len(top) > 1 else None
                if target is not None and target not in ALLOWED[layer]:
                    found.append(f"{f.relative_to(src)}: {layer} imports {name}")
            elif layer == "domain" and top[0] not in sys.stdlib_module_names:
                found.append(f"{f.relative_to(src)}: domain imports non-stdlib {name}")
    return found


def imported_modules_of(path: Path, pkg: list[str]) -> list[str]:
    """Absolute dotted names a file imports; relative imports resolved from its package `pkg`."""
    tree = ast.parse(path.read_text(), str(path))
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = pkg[: len(pkg) - (n.level - 1)]
                mod = ".".join(base + ([n.module] if n.module else []))
                out.append(mod)
                if not n.module:
                    out += [f"{mod}.{a.name}" for a in n.names]
            else:
                out.append(n.module or "")
                out += [f"{n.module}.{a.name}" for a in n.names if a.name != "*"]
    return out

VERB_CEILING = 7
# The explicit exceptions to the ceiling: "<layer>/<module>.py:<Class>" -> its current number of public verbs. A ratchet: a
# ceiling is only ever lowered (the test fails when a class has fewer verbs than its entry: lower the entry), never raised.
VERB_EXCEPTIONS = {
    "repository/github.py:GhCli": 10,
    "repository/agent_runner.py:AgentRunner": 8,
    "repository/agent_runner.py:ClaudeCli": 8,
    "repository/host.py:Host": 8,
    "service/sessions.py:Sessions": 9,
}


def public_verbs(src: Path) -> dict[str, int]:
    """Public verbs per public class of every public module (no `_` prefix, no `*_fake`) of service/ and repository/.

    A verb is a public method of a top-level class whose name has no `_` prefix: instance methods, classmethods and
    staticmethods alike, except the factories `open` and `for_tree` (and `__init__`, which is not public); properties
    are attributes, not verbs. Exception classes are skipped (they have no verbs of their own)."""
    out = {}
    for layer in ("service", "repository"):
        for f in sorted((src / "guildery" / layer).glob("*.py")):
            if f.name.startswith("_") or f.stem.endswith("_fake"):
                continue
            for c in ast.parse(f.read_text()).body:
                if not isinstance(c, ast.ClassDef) or c.name.startswith("_"):
                    continue
                verbs = [m.name for m in c.body if isinstance(m, ast.FunctionDef | ast.AsyncFunctionDef)
                         and not m.name.startswith("_") and m.name not in ("open", "for_tree")
                         and not any(isinstance(d, ast.Name) and d.id in ("property", "cached_property") for d in m.decorator_list)]
                out[f"{layer}/{f.name}:{c.name}"] = len(verbs)
    return out


def private_reaches(path: Path) -> list[str]:
    """Where a file reads a private (`_x`) attribute that is not its own: `self.<a>._x` (an attribute of the object held in
    another attribute; `self._o`, the owner a private helper module of the same class is handed, is the one allowed holder),
    and `Name._x` where Name is a module or class imported from the guildery package."""
    tree = ast.parse(path.read_text(), str(path))
    imported = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("guildery") or isinstance(n, ast.ImportFrom) and n.level:
            imported |= {a.asname or a.name for a in n.names}
        elif isinstance(n, ast.Import):
            imported |= {a.asname or a.name.split(".")[0] for a in n.names if a.name.startswith("guildery")}
    found = []
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Attribute) and n.attr.startswith("_") and not n.attr.startswith("__")):
            continue
        v = n.value
        if isinstance(v, ast.Attribute) and isinstance(v.value, ast.Name) and v.value.id in ("self", "cls") and v.attr != "_o":
            found.append(f"{path.name}:{n.lineno}: self.{v.attr}.{n.attr}")
        elif isinstance(v, ast.Name) and v.id in imported:
            found.append(f"{path.name}:{n.lineno}: {v.id}.{n.attr}")
    return found


# The console v2's gateway is an `api`-tier caller of the package (core/console2/gateway/): it may import `api`, `service` and `domain`,
# never an adapter of an external system from `repository` (gh, git, claude, the host: it asks a service, which holds the
# ports and the factory `for_tree`/`open` that builds the real ones) and never a private `_` module of a service.
# The kernel (Director, 2026-11-03): `StateStore` and `Settings` are the two primitives the whole package is built on (the state
# files, guildery.conf), not systems of their own: the gateway is the composition root, it builds them to hand them to the services
# (`Sessions.for_tree(...)`, `ProposalFlow.for_tree(home, StateStore(home), settings(), ...)`), and hiding them behind a facade would be
# a pass-through that fails the deletion test. What the gateway must NOT do with them is keep business rules that read and write
# the state itself: those are a service's.
GATEWAY = ROOT / "core/console2" / "gateway" / "guildery_gateway"
GATEWAY_KERNEL = ("guildery.repository.state_store", "guildery.repository.settings")
# The ratchet of what is left outside the kernel: "<file>" -> its number of distinct `guildery.repository.<module>` imports.
# Only ever lowered (the test fails when a file has fewer than its entry: lower it, or remove the entry at 0), never raised, no new file.
GATEWAY_REPOSITORY_REACH = {"host.py": 1}


def gateway_imports(gateway: Path) -> "tuple[dict[str, int], list[str]]":
    """What the gateway's files import of the package: ({file: number of distinct guildery.repository.<module> imports, the kernel
    (`GATEWAY_KERNEL`) apart}, [`file: guildery.service._x` for each private service module imported])."""
    reach, private = {}, []
    for f in sorted(gateway.rglob("*.py")):
        targets = set()
        for n in ast.walk(ast.parse(f.read_text(), str(f))):
            names = []
            if isinstance(n, ast.ImportFrom) and not n.level and n.module:
                names = [n.module] if n.module != "guildery.repository" else [f"{n.module}.{a.name}" for a in n.names]
                names += [f"{n.module}.{a.name}" for a in n.names if n.module == "guildery.service"]
            elif isinstance(n, ast.Import):
                names = [a.name for a in n.names]
            for name in names:
                if name.startswith("guildery.repository.") and name not in GATEWAY_KERNEL:
                    targets.add(name)
                parts = name.split(".")
                if parts[:2] == ["guildery", "service"] and len(parts) > 2 and parts[2].startswith("_"):
                    private.append(f"{f.relative_to(gateway)}: {name}")
        if targets:
            reach[str(f.relative_to(gateway))] = len(targets)
    return reach, sorted(set(private))


class CoreKnowsNoExtension(unittest.TestCase):
    def test_no_voice_in_the_core(self):
        self.assertEqual(extension_names(), [], "the voice extension is named by the core: it belongs in extensions/voice (the role sense of « voice » is allowed in ROLE_SENSE)")

    def test_the_allowlist_has_no_dead_entry(self):
        for rel in ROLE_SENSE:
            self.assertRegex((ROOT / "core" / rel).read_text(), NAMES, f"{rel} no longer says voice: drop it from ROLE_SENSE")


class Architecture(unittest.TestCase):
    def test_the_package_respects_the_layers(self):
        self.assertEqual(violations(SRC), [])

    def test_no_public_class_exceeds_the_verb_ceiling_but_the_listed_ones(self):
        counts = public_verbs(SRC)
        over = {k: n for k, n in counts.items() if n > VERB_EXCEPTIONS.get(k, VERB_CEILING)}
        self.assertEqual(over, {}, f"more public verbs than allowed ({VERB_CEILING}, or the entry of VERB_EXCEPTIONS)")
        for k, ceiling in VERB_EXCEPTIONS.items():
            with self.subTest(k):
                self.assertIn(k, counts, "an exception for a class that is gone: remove it")
                self.assertGreater(ceiling, VERB_CEILING, "an exception must exceed the ceiling: remove it")
                self.assertEqual(counts[k], ceiling, "fewer verbs than the entry: lower it (a ratchet, never raised)")

    def test_no_module_reads_a_private_attribute_of_another(self):
        found = [v for f in sorted((SRC / "guildery").rglob("*.py")) for v in private_reaches(f)]
        self.assertEqual(found, [])

    def test_the_private_reach_check_sees_what_converse_used_to_do(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "m.py"
            f.write_text("from guildery.service.talk import Talk\nclass C:\n    def a(self):\n        return self._talk._current('x')\n"
                         "    def b(self):\n        return Talk._cache + self._o._ok + self._own\n")
            got = private_reaches(f)
        self.assertEqual(len(got), 2, got)

    def test_the_gateway_reaches_into_repository_no_more_than_listed(self):
        reach, _ = gateway_imports(GATEWAY)
        more = {k: n for k, n in reach.items() if n > GATEWAY_REPOSITORY_REACH.get(k, 0)}
        self.assertEqual(more, {}, "the gateway imports guildery.repository beyond its entry of GATEWAY_REPOSITORY_REACH: ask a service")
        for k, n in GATEWAY_REPOSITORY_REACH.items():
            with self.subTest(k):
                self.assertGreater(n, 0, "an entry at 0: remove it")
                self.assertEqual(reach.get(k, 0), n, "fewer imports than the entry (or the file is gone): lower it (a ratchet, never raised)")

    def test_the_gateway_never_imports_a_private_module_of_a_service(self):
        self.assertEqual(gateway_imports(GATEWAY)[1], [])

    def test_the_gateway_check_sees_the_forms_an_import_takes(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.py").write_text("from guildery.repository.settings import Settings\nfrom guildery.repository import host, git\n"
                                          "import guildery.repository.github\nfrom guildery.service import _x, ledger\n"
                                          "from guildery.service._y import Y\nfrom guildery.service.ledger import Ledger\n")
            (Path(d) / "b.py").write_text("from guildery.service.talk import Talk\nfrom . import a\n")
            reach, private = gateway_imports(Path(d))
        self.assertEqual(reach, {"a.py": 3})   # settings is the kernel: not counted
        self.assertEqual(private, ["a.py: guildery.service._x", "a.py: guildery.service._y"])

    def test_every_layer_folder_exists(self):
        for layer in LAYERS:
            self.assertTrue((SRC / "guildery" / layer / "__init__.py").is_file(), layer)

    def test_the_check_flags_a_forbidden_import(self):
        cases = {
            ("domain", "import guildery.service"): "domain imports guildery.service",
            ("domain", "import requests"): "non-stdlib requests",
            ("repository", "from guildery.service import x"): "repository imports guildery.service",
            ("service", "from guildery import api"): "service imports guildery.api",
            ("api", "from ..repository import x"): "api imports guildery.repository",
        }
        for (layer, line), expect in cases.items():
            with self.subTest(layer=layer, line=line), tempfile.TemporaryDirectory() as d:
                pkg = Path(d) / "guildery"
                for name in ("", *LAYERS):
                    (pkg / name).mkdir(parents=True, exist_ok=True)
                    (pkg / name / "__init__.py").write_text("")
                (pkg / layer / "mod.py").write_text(line + "\n")
                got = violations(Path(d))
                self.assertTrue(got, "no violation reported")
                self.assertTrue(any(expect in g for g in got), got)

    def test_the_check_accepts_allowed_imports(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d) / "guildery"
            for name in ("", *LAYERS):
                (pkg / name).mkdir(parents=True, exist_ok=True)
                (pkg / name / "__init__.py").write_text("")
            (pkg / "api" / "a.py").write_text("from guildery.service import s\nimport guildery.domain.x\n")
            (pkg / "domain" / "d.py").write_text("import json\nfrom . import y\nfrom guildery.domain import z\n")
            self.assertEqual(violations(Path(d)), [])


if __name__ == "__main__":
    unittest.main()
