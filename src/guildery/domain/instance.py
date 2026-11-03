"""instance: what bin/instance-new writes for a new instance of the engine (the fork model of operating/instances.md §§ 1-3,
declared superseded by Roots): the validity of what it is given, its instance.conf, and the cut of the engine's roster and
workflows to the departments it keeps. Pure: the files are the service's.
"""
from __future__ import annotations

import json
import re
from typing import Any, Iterable

REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
FORBIDDEN = '"$`\\\n'   # no quote, $, backquote, backslash nor newline in a value written between double quotes in instance.conf
GITATTRIBUTES = """# What this instance owns (operating/instances.md § 3): on an update from
# upstream, a file both sides changed keeps this instance's version. Needs
# `git config merge.ours.driver true` in each clone.
constitution.md            merge=ours
norms/**                   merge=ours
departments/**             merge=ours
operating/prompts/**       merge=ours
operating/workflows.json   merge=ours
operating/pipeline.json    merge=ours
"""


class Invalid(ValueError):
    """What an option got wrong, as the message `bin/instance-new` prints (its exit code is 2)."""


def plain(option: str, value: str) -> str:
    """`value` if it can go between double quotes in instance.conf."""
    if any(c in value for c in FORBIDDEN):
        raise Invalid(f"{option}: no quote, $, backquote, backslash nor newline")
    return value


def check_repo(repo: str) -> str:
    if repo and not REPO.fullmatch(repo):
        raise Invalid("--repo: owner/name expected")
    return repo


def keep_departments(depts: str, roster: dict) -> "list[str]":
    """The departments to keep, from the comma-separated `--depts` ([] when none was given): sorted, once each, all of them in
    the engine's roster, the governor among them (the tick's default recipient)."""
    if not depts:
        return []
    keep = sorted({d.strip() for d in depts.split(",") if d.strip()})
    unknown = [k for k in keep if k not in {d["id"] for d in roster["departments"]}]
    if unknown:
        raise Invalid(f"--depts: not in departments/roster.json: {', '.join(unknown)}")
    if "governor" not in keep:
        raise Invalid("--depts: governor is required (the tick's default recipient)")
    return keep


def instance_conf(name: str, repo: str = "", product_dir: str = "") -> str:
    """The instance's own instance/instance.conf: its name, the product it has (none: empty), nothing of the Guildery's product,
    the modules that need the Guildery's product off, loopback only."""
    return (
        "# {n}: this instance of the engine (guildery.conf § Instance,\n"
        "# operating/instances.md § 2), written by bin/instance-new. Versioned in instance/; no secret.\n"
        'INSTANCE_NAME="{n}"\nPRODUCT_NAME="{n}"\nPRODUCT_PITCH=""\nRELEASE_NOTES_URL=""\n'.format(n=name)
        + (f'INKLYNE_REPO="{repo}"\n' if repo else 'INKLYNE_REPO=""   # the product\'s GitHub owner/name: none yet\n')
        + (f'INKLYNE_DIR="{product_dir}"\n' if product_dir else 'INKLYNE_DIR=""    # the product\'s checkout: none yet\n')
        + 'MODULES_OFF="verify stacks release-watch discord"\n'
        "# Loopback only. To open them to the local network: 0.0.0.0 (off loopback,\n"
        "# the console asks for the login set with `bin/console passwd`).\n"
        'STACK_BIND="127.0.0.1"\nCONSOLE_BIND="127.0.0.1"\nREVIEW_BIND="127.0.0.1"\n')


def cut_roster(roster: dict, keep: Iterable[str]) -> dict:
    """The roster with only the departments `keep` (the catalogue of models is left whole)."""
    keep = set(keep)
    return {**roster, "departments": [d for d in roster["departments"] if d["id"] in keep]}


def cut_workflows(w: dict, keep: Iterable[str]) -> dict:
    """workflows.json named only by the departments `keep`: a thread led by another dropped (owner and committee stay), voices, topic
    owners and gestures of another removed, a role row of another dropped or, if it maps an item, kept without its department."""
    keep = set(keep)
    return {**w,
            "threads": {p: {**k, "voices": [v for v in k["voices"] if v in keep]} for p, k in w["threads"].items()
                        if k["lead"] in ("owner", "committee") or k["lead"] in keep},
            "roles": [r if r[1] is None or r[1] in keep else [r[0], None, r[2]] for r in w["roles"]
                      if r[1] is None or r[1] in keep or r[2] is not None],
            "topic_owners": [v for v in w["topic_owners"] if v in keep],
            "issue_gestures": {g: v for g, v in w["issue_gestures"].items() if v in keep}}


def _compact(v: Any) -> str:
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def layout(doc: dict) -> str:
    """A JSON object laid out as the Guildery's own files are: one line per top-level key, and per entry of a top-level object
    or array (each entry compact)."""
    lines = []
    for key, value in doc.items():
        if isinstance(value, dict) and value:
            inner = ",\n".join(f"    {_compact(k)}: {_compact(v)}" for k, v in value.items())
            body = "{\n" + inner + "\n  }"
        elif isinstance(value, list) and value:
            body = "[\n" + ",\n".join(f"    {_compact(e)}" for e in value) + "\n  ]"
        else:
            body = _compact(value)
        lines.append(f"  {_compact(key)}: {body}")
    return "{\n" + ",\n".join(lines) + "\n}\n"
