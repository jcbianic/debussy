"""_launchd_render: the launchd agent of a Guildery service, as the plist a user agent is loaded from. Private to the
repository layer's launchd side (`Launchd` in host.py drives the agents; `service.launch_agents` installs them).

Each agent is ops/launchd/app.guildery.<service>.plist, a template: `__GUILDERY_HOME__` is the home, `__PATH__` the PATH the
agent is installed with (launchd reads no profile), `<!--__INSTANCE_ENV__-->` the GUILDERY_INSTANCE entry of the agents'
environment when one is set (and nothing otherwise). The values are XML-escaped.
"""
from __future__ import annotations

from pathlib import Path

SERVICES = ("tick", "console", "responder", "sync", "gateway", "console2")
INSTANCE_MARK = "<!--__INSTANCE_ENV__-->"


def label(service: str) -> str:
    """The launchd label of a service: `app.guildery.<service>`."""
    return f"app.guildery.{service}"


def _xml(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def template(templates: Path | str, service: str) -> str:
    """The template of `service` under `templates` (ops/launchd)."""
    return (Path(templates) / f"{label(service)}.plist").read_text()


def render(text: str, *, home: str, path: str, instance: str = "") -> str:
    """The plist of a template: the instance entry (none when `instance` is empty), the home and the PATH, XML-escaped."""
    entry = f"<key>GUILDERY_INSTANCE</key><string>{_xml(instance)}</string>" if instance else ""
    return text.replace(INSTANCE_MARK, entry).replace("__GUILDERY_HOME__", _xml(home)).replace("__PATH__", _xml(path))
