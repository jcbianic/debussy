"""The CLI's root: what importing its first modules costs."""

import subprocess
import sys


def test_relay_loads_neither_the_domain_nor_the_stack_at_import():
    """`common`, `wiring` and `relay` choose a command before any brick is needed: `debussy.build` and `debussy_cli.stack` wait."""
    probe = "import sys, debussy_cli.relay; print(sorted(m for m in ('debussy.build', 'debussy_cli.stack') if m in sys.modules))"
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "[]"
