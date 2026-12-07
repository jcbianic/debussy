"""connectors: the MCP servers the instance defines, `mcp.toml` at its root (ADR 0097; an adapter: it reads a file). One table per server,
named by `identity.SERVER` and defined by `command`, `args` and the names of its variables (`env`, never their values: those stay in the
instance's `.env.local`). It is read again only when its `stat` moves, so a server added there is given at the next launch with no restart.

    [github]
    command = "npx"
    args = ["-y", "@modelcontextprotocol/server-github"]
    env = ["GITHUB_TOKEN"]

    [notion]                          # a remote server: `url` instead of `command`; `transport` is `http` (default) or `sse`
    url = "https://mcp.notion.com/mcp"
    env = ["NOTION_TOKEN"]
    headers = { Authorization = "Bearer ${NOTION_TOKEN}" }   # only ${VAR} of `env`, never a value written here

    Connectors(root).read()   (the servers by name, why the file is unreadable): a file that is unreadable defines nothing, as a whole,
                              and says why; no file defines nothing and says nothing
    Connectors(root).present(names)   among `names`, those `.env.local` gives a value: names only, no value leaves this file"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from debussy.agent.identity import SERVER
from debussy.kernel import dotenv
from debussy.kernel.instance import LOCAL
from debussy.kernel.work import CONTEXT
from debussy.session import McpServer

FILE = "mcp.toml"  # at the root of the instance
VARIABLE = re.compile(r"[A-Z_][A-Z0-9_]*")
HEADER_NAME = re.compile(r"[A-Za-z0-9-]+")
VARIABLE_USE = re.compile(r"\$\{([A-Z_][A-Z0-9_]*)\}")
KEYS = {"local": ("command", "args", "env"), "remote": ("url", "transport", "env", "headers")}
TRANSPORTS = ("http", "sse")
LOCALHOST = ("localhost", "127.0.0.1", "[::1]")


class Connectors:
    """The servers `mcp.toml` of the instance `root` defines (None: no instance, none defined)."""

    def __init__(self, root: Path | None):
        self._path = root / FILE if root is not None else None
        self._local = root / LOCAL if root is not None else None
        self._present: tuple[tuple[int, int] | None, tuple[str, ...], set[str]] = (None, (), set())
        self._read: tuple[tuple[int, int] | None, tuple[dict[str, McpServer], str]] = (None, ({}, ""))

    def read(self) -> tuple[dict[str, McpServer], str]:
        if self._path is None:
            return {}, ""
        try:
            st = self._path.stat()
        except OSError:
            self._read = (None, ({}, ""))
            return self._read[1]
        seen = (st.st_mtime_ns, st.st_size)
        if self._read[0] != seen:
            self._read = (seen, _parse(self._path))
        return self._read[1]

    def present(self, names: Iterable[str]) -> set[str]:
        """The names among `names` that `.env.local` gives a value, read again only when its `stat` or `names` move. Never a value."""
        asked = tuple(sorted(set(names)))
        if self._local is None or not asked:
            return set()
        try:
            st = self._local.stat()
        except OSError:
            self._present = (None, (), set())
            return set()
        seen = (st.st_mtime_ns, st.st_size)
        if self._present[:2] != (seen, asked):
            self._present = (seen, asked, dotenv.present(self._local, asked))
        return set(self._present[2])


def _parse(path: Path) -> tuple[dict[str, McpServer], str]:
    try:
        table = tomllib.loads(path.read_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        return {}, f"{FILE} : {e}"
    servers: dict[str, McpServer] = {}
    for name, value in table.items():
        try:
            servers[name] = _server(name, value)
        except ValueError as e:
            return {}, f"{FILE}.{name} : {e}"
    return servers, ""


def _server(name: str, value: Any) -> McpServer:
    if not SERVER.fullmatch(name):
        raise ValueError("un nom de serveur est en minuscules, chiffres et -, 40 caractères au plus")
    if not isinstance(value, dict):
        raise ValueError("une table est attendue")
    if "url" in value and "command" in value:
        raise ValueError("un serveur est défini par command ou par url, pas par les deux")
    kind = "remote" if "url" in value else "local"
    if unknown := sorted(set(value) - set(KEYS[kind])):
        raise ValueError(f"clé inconnue {unknown[0]!r} ; un serveur {kind} connaît {', '.join(KEYS[kind])}")
    env = value.get("env", [])
    if not isinstance(env, list) or not all(isinstance(x, str) and VARIABLE.fullmatch(x) for x in env):
        raise ValueError("env : une liste de noms de variables (MAJUSCULES) est attendue, jamais de valeurs")
    if used := sorted(set(env) & set(CONTEXT)):
        raise ValueError(f"env : {used[0]} est une variable du contexte de l'instance, qu'un serveur ne reçoit pas")
    if kind == "remote":
        return _remote(value, tuple(env))
    command, args = value.get("command"), value.get("args", [])
    if not isinstance(command, str) or not command.strip():
        raise ValueError("command : un texte non vide est attendu")
    if not isinstance(args, list) or not all(isinstance(x, str) for x in args):
        raise ValueError("args : une liste de textes est attendue")
    return McpServer(command=command.strip(), args=tuple(args), env=tuple(env))


def _remote(value: dict[str, Any], env: tuple[str, ...]) -> McpServer:
    url, transport, headers = value["url"], value.get("transport", "http"), value.get("headers", {})
    if not isinstance(url, str) or not url.strip():
        raise ValueError("url : un texte non vide est attendu")
    parts = urlsplit(url.strip())
    if not (parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in LOCALHOST)) or not parts.hostname:
        raise ValueError("url : https est attendu, ou http vers localhost seulement")
    if transport not in TRANSPORTS:
        raise ValueError(f"transport : {' ou '.join(TRANSPORTS)} est attendu")
    if not isinstance(headers, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in headers.items()):
        raise ValueError("headers : une table nom → gabarit de texte est attendue")
    for header, template in headers.items():
        if not HEADER_NAME.fullmatch(header):
            raise ValueError(f"headers.{header!r} : un nom d'en-tête est une suite de lettres, de chiffres et de tirets")
        used = set(VARIABLE_USE.findall(template))
        if not used:
            raise ValueError(
                f"headers.{header} : une valeur écrite en dur n'a pas sa place ici ; elle contient ${{VARIABLE}}, lue dans .env.local"
            )
        if missing := sorted(used - set(env)):
            raise ValueError(f"headers.{header} : ${{{missing[0]}}} est absente de env")
    return McpServer(url=url.strip(), transport=transport, headers=headers, env=env)
