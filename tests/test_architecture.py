"""src/guildery layers: api -> service -> repository, service -> domain, repository -> domain; domain imports nothing of ours."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
LAYERS = ("api", "service", "repository", "domain")
ALLOWED = {
    "api": {"api", "service", "domain"},
    "service": {"service", "repository", "domain"},
    "repository": {"repository", "domain"},
    "domain": {"domain"},
}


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


class Architecture(unittest.TestCase):
    def test_the_package_respects_the_layers(self):
        self.assertEqual(violations(SRC), [])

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
