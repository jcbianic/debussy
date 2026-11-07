"""roster — where a home's departments are defined (guildery#29).

The instance's own definition, under INSTANCE_DIR as guildery.conf § Instance
sets it (instance/<id> for GUILDERY_INSTANCE, else the home), wins over
the engine's departments/, which is the catalogue of models:

  roster_path(home)       INSTANCE_DIR/departments/roster.json, else the engine's
  charter_path(home, id)  INSTANCE_DIR/departments/<id>/charter.md, else the engine's
  prompt_path(home, name) INSTANCE_DIR/operating/prompts/<name>.md, else the engine's
                          (guildery.conf's prompt_path is the same rule for the shell)

guildery.conf's ROSTER is the same rule for the shell scripts. Imported by
bin/console, bin/push, bin/lib/factory.py and bin/lib/release_steps.py.
"""
from __future__ import annotations

import os
from pathlib import Path


def instance_dir(home: Path) -> Path:
    """INSTANCE_DIR when guildery.conf exported it (GUILDERY_INSTANCE=<id>), else the home."""
    return Path(os.environ["INSTANCE_DIR"]) if os.environ.get("INSTANCE_DIR") else home


def _first(home: Path, rel: str) -> Path:
    """The instance's file, else the home's, else the Guildery's own instance (instance/guildery/: the default of this repository)."""
    for p in (instance_dir(home) / rel, home / rel, home / "instance/guildery" / rel):
        if p.is_file():
            return p
    return home / rel


def roster_path(home: Path) -> Path:
    return _first(home, "departments/roster.json")


def charter_path(home: Path, dept: str) -> Path:
    return _first(home, f"departments/{dept}/charter.md")


def prompt_path(home: Path, name: str) -> Path:
    """core/prompts/<name>.md: the instance's own wins over the engine's.
    INSTANCE_DIR, exported by guildery.conf, says where the instance is; without
    it, instance_dir(home). No override: the engine's, as before."""
    inst = Path(os.environ["INSTANCE_DIR"]) if os.environ.get("INSTANCE_DIR") else instance_dir(home)
    p = inst / "operating/prompts" / f"{name}.md"
    return p if p.is_file() else home / "core/prompts" / f"{name}.md"
