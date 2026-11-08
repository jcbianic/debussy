"""instance: the instance Debussy runs for (ADR 0015; `debussy.kernel.instance`). Not a brick: it reads the definition, opens no ledger.

debussy instance show [--json]   which Debussy runs, the instance (its id, name, version, folder, icon) and where its state is"""

from __future__ import annotations

import typer

from debussy.kernel.instance import about
from debussy_cli import wiring
from debussy_cli.common import Json, guarded, output

app = typer.Typer(help="The instance Debussy runs for: its definition (debussy.toml) and the versions.", no_args_is_help=True)


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """Which Debussy runs, for which instance, and where its state is."""
    s = wiring.settings()
    a = about(s.instance)
    i = a.instance
    lines = [f"debussy {a.debussy}"]
    if i is None:
        lines.append("instance - (none: no debussy.toml from here up, and DEBUSSY_INSTANCE is not set)")
    else:
        lines += [f"instance {i.id} ({i.name}) {i.version}", f"folder {i.folder}", f"icon {i.icon or '-'}"]
    lines.append(f"state {s.runtime}")
    output(a, as_json, lambda _: "\n".join(lines))
