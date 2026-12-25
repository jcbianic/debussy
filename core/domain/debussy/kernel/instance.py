"""instance: the instance Debussy runs for, as its own repository declares it (ADR 0015). Not a brick: every brick runs for it, none
owns it, and its definition is a versioned file of its repository, not a table of the ledger.

    # <the instance's repository>/debussy.toml
    [instance]
    id = "acme"                 # [a-z0-9][a-z0-9-]*, stable (never changed): it names the instance's state folder
    name = "Acme"               # what the console shows; free, `debussy instance rename` changes it
    version = "0.1.0"           # the instance's own version, X.Y.Z, tagged vX.Y.Z in its repository
    channel = "nightly"         # optional: the tags of Debussy it takes, "stable" (default: its published versions) or "nightly"
                                # (its nightlies too); what `update check` counts (ADR 0015, C1)
    icon = "imagery/logo.svg"   # optional: a file of the repository, by a relative path
    curtain = "…"               # optional: the console's curtain scene, read by `debussy.instance` (curtain.py), not here
    language = "fr"             # optional: the console's language for a browser that chose none, "fr" (default) or "en" (ADR 0069)
    product = "acme/shop"       # the Product: the repository (owner/name) the instance moves forward
    steward = "ravel"           # optional: its Instance Steward's post, in the grammar of a board's (an agent;
                                # ADR 0042): agents of the post instance-steward; without it, the core's agent, instance-steward

    [priority]                  # optional: who is served first when sessions wait for a place (ADR 0038); each list, the most urgent first
    posts     = ["instance-steward", "board-steward", "handler"]   # the post of the agent a session plays (ADR 0042, D4)
    boards    = ["self", "libon"]
    states    = ["landing", "build"]

    [[groups]]                  # optional, as many as you like, in the order the console shows them: how the instance's boards are grouped
    name = "Inklyne"            # optional: without one, the group has no heading
    boards = ["inklyne", "inklyne-studio"]   # the boards' ids, in this order; a board in one group only; an id no board has is left out

    [ports]                     # optional: where `debussy start` listens, on 127.0.0.1, each a number from 1 to 65535 and the two apart
    gateway = 3251              # default 3151
    console = 3250              # default 3150; an option of `debussy start`, then DEBUSSY_GATEWAY_PORT and DEBUSSY_CONSOLE_PORT, come first

    [listen]                    # optional: the address the console listens on, the only service that listens off 127.0.0.1 (ADR 0107)
    address = "192.168.1.20"    # a private IP address of this machine (never 0.0.0.0, a name or a public address); default 127.0.0.1;
                                # `--listen` of `debussy start`, then DEBUSSY_LISTEN_ADDRESS, come first; `debussy start` judges it

    [runners]                   # optional: the door where the Directors' machines join and take their orders, in TLS (ADR 0106 D6); without it, no door
    listen = "192.168.1.20"     # a private IP address of this machine, judged as `[listen]` is; `port` (default 3152) is optional

    [relief]                    # optional: how full a session's context may get before its assignment is relieved or starts a new
    threshold = 70              # session (ADR 0042, D6): a share of its model's window, in percent (default: 70)
    models = { opus = 60 }      # a model's own, over the instance's; a post's, in a board's file, over both

    [archive]                   # optional: who archives the cards that stay finished, on every board; without it, nothing does
    agent = "nadia"             # the archivist: an agent of the post stage-steward the instance (or the core) declares, told of a card finished for `after`
    after = "14d"               # optional: how long a card stays at a final state before it is told, `<n>m|h|d`, 1m to 365d (default 7d)
    prune = true                # optional: the archivist also prunes: only the last version of each type of artifact keeps its file (default false)

    [artifacts]                 # optional: the artifact types every board's cards read first in each group (card 556), the most urgent first;
    first = ["walkthrough", "review"]   # read at each ask, so a change applies at once; a board's own list comes before it, a type a board does not
                                # declare is ignored on it; a list that does not read is ignored whole (`artifacts_first` says why), never a reason to stop

    [routines]                  # optional: what bounds the routines that arm an issue, on every board (ADR 0041, card 670)
    live = 20                   # a routine that arms opens no card once its board has this many alive (1 to 999); read at each ask; without
                                # it, or while it does not read, no routine that arms opens a card on its own (`routines_live` says why)

    [extensions.<name>]         # optional: an extension the instance turns on, its own configuration in the table (ADR 0057; `kernel.extension`)
    language = "fr"             # `enabled = false` turns it off; the kernel keeps the rest as written and the extension validates it

    # <the instance's repository>/.env.local     git-ignored, this machine's own settings (ADR 0020, amended)
    DEBUSSY_GATEWAY_PORT=3251   # `KEY=value` lines, `#` comments; only the keys below are read, others are ignored
    DEBUSSY_CONSOLE_PORT=3250   # over `[ports]`, under the shell's environment
    DEBUSSY_LISTEN_ADDRESS=192.168.1.20   # over `[listen] address`, the same
    DEBUSSY_CLAUDE_DIR=.claude-b  # where Claude Code keeps this instance's login and transcripts (default: `.claude-instance/` at the
                                # instance's root, git-ignored, made when needed; relative: from the instance's root); it holds nothing
                                # of the user's own `~/.claude`, no CLAUDE.md, command or skill
    DEBUSSY_VIBE_DIR=.vibe-b    # the same for Mistral Vibe (its `VIBE_HOME`; default: `.vibe-instance/`); never `~/.vibe`
    DEBUSSY_VIBE=/opt/bin/vibe  # the Vibe executable (default: `vibe` on the PATH)

    find(Path.cwd())     the first folder from there up that holds a `debussy.toml`, or None
    read(folder)         its `Instance`; a bad file is INVALID, a folder without one NOT_FOUND
    artifacts_first(folder)   its `[artifacts] first` as the file says it now, or why it does not read (`ArtifactsFirst`; never raises)
    routines_live(folder)   its `[routines] live` as the file says it now, or why there is none (`RoutinesLive`; never raises)
    read_local(folder)   the settings of its `.env.local` (`LOCAL_KEYS` only), {} when there is none
    is_port(value)       whether a value is a port: an integer from 1 to 65535 (the one rule, the file's and the environment's)
    debussy_version()    the version of Debussy that runs (its package's, as its tag says it)
    debussy_build()      that version and the commit it was installed at (the package's metadata, PEP 610; empty in a checkout)
    tagged(version)      a version of the package as its tag says it: `0.2.0.dev3` is the nightly `0.2.0-nightly.3` (ADR 0015, C2)
    released(version)    the tag a version stands on: `0.2.0-nightly.3+2.g0fed43a`, a checkout 2 commits above it, is `0.2.0-nightly.3`

Only what every brick needs to know the instance it runs for (`Settings` reads it); what Debussy does for the instance (create it,
say what runs, its versions, its session, its restart) is the module `debussy.instance`, which reads `steward` too: the kernel keeps it
as written, a post being read by the grammar of the brick that gives posts (Board's) and checked against the agents' functions."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable, Mapping
from importlib.metadata import PackageNotFoundError, distribution, version
from pathlib import Path, PurePosixPath
from typing import Any, Literal, get_args

from pydantic import Field

from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.views import View

FILE = "debussy.toml"
INSTANCE_KEYS = ("id", "name", "version", "channel", "icon", "product", "language", "steward", "curtain")
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
VERSION = re.compile(r"\d+\.\d+\.\d+")
PRODUCT = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
Channel = Literal["stable", "nightly"]
Language = Literal["fr", "en"]


class Priority(View):
    """Who is served first when sessions wait for a place: the function of the agent a session plays, then the board, then the state
    it works at, each list the most urgent first. What a list does not name comes after what it names (an agent without a function
    too); an empty list orders nothing (ADR 0038). The words of a function are the bricks', which the kernel does not know."""

    posts: tuple[str, ...] = ()
    boards: tuple[str, ...] = ()
    states: tuple[str, ...] = ()

    def rank(self, post: str, board: str, state: str) -> tuple[int, int, int]:
        """Where a session stands: its post, its board, its state, each as its place in its list (the lowest first)."""
        return tuple(  # type: ignore[return-value]
            (order.index(word) if word in order else len(order)) if order else 0
            for order, word in ((self.posts, post), (self.boards, board), (self.states, state))
        )


RUNNERS_PORT = 3152
GATEWAY_PORT, CONSOLE_PORT = 3151, 3150  # where `debussy start` listens when nothing says otherwise: the only place they are written


def is_port(value: object) -> bool:
    """Whether a value is a port: an integer from 1 to 65535 (a bool is no port). The one rule, the file's and the environment's."""
    return isinstance(value, int) and not isinstance(value, bool) and 0 < value < 65536


class Ports(View):
    """Where `debussy start` listens, on 127.0.0.1: the gateway's port and the console's. A view of the instance, which the console
    shows in its definition."""

    gateway: int = GATEWAY_PORT
    console: int = CONSOLE_PORT


Origin = Literal["option", "environment", "debussy.toml", "default"]


def port(env: Mapping[str, str], key: str, instance: Instance | None) -> tuple[int, Origin]:
    """The port `key` (`gateway` or `console`) and where it came from: `DEBUSSY_<KEY>_PORT` of `env`, else the instance's file if it
    writes it (even as the default), else the default; a number from 1 to 65535, or the request is invalid. The one resolution: the
    stack that starts the services and the launcher of the work, which reaches the gateway, ask it."""
    name = f"DEBUSSY_{key.upper()}_PORT"
    given = env.get(name, "")
    if given:
        if not given.isdecimal() or not is_port(int(given)):
            raise invalid("PORT", f"port invalide : {name} vaut « {given} », il faut un nombre de 1 à 65535")
        return int(given), "environment"
    if instance and key in instance.ports_written:
        return getattr(instance.ports, key), "debussy.toml"
    return getattr(Ports(), key), "default"


LOOPBACK = "127.0.0.1"  # where the console listens when nothing says otherwise; the gateway listens there always


THRESHOLD = 70  # the instance's threshold when its file says none (ADR 0042, D6: the default left open, proposed at 70 %)


class Relief(View):
    """How full a session's context may get before its assignment is relieved or starts a new session, in percent of its model's
    window: the instance's `threshold`, a model's in `models` over it (ADR 0042, D6)."""

    threshold: int = THRESHOLD
    models: dict[str, int] = Field(default_factory=dict)

    def of(self, model: str, post: int = 0) -> int:
        """The threshold of a session of `model`: the post's when it says one (`post`, 0: none), else its model's, else the instance's.
        A model is found by its name, or by the word of its name a served model holds (`opus` in `claude-opus-5-5`)."""
        if post:
            return post
        words = model.split("-")
        return next((t for m, t in self.models.items() if m == model or m in words), self.threshold)


ARCHIVE_AFTER = 7 * 24 * 60  # how long a finished card waits for its archivist when the file says none, in minutes: a week
ARCHIVE_AFTER_MAX = 365 * 24 * 60
AFTER = re.compile(r"(\d{1,4})([mhd])")
AFTER_UNIT = {"m": 1, "h": 60, "d": 24 * 60}


class Archive(View):
    """Who archives the cards finished on any board of the instance, and how long after they finished: the archivist, an agent the
    instance declares, and `after`, in minutes. The kernel reads the words; that the agent exists is checked where the agents are known."""

    agent: str
    after: int = ARCHIVE_AFTER
    prune: bool = False


Group = tuple[str, tuple[str, ...]]


class Instance(View):
    folder: Path
    id: str
    name: str
    version: str
    icon: str | None = None
    language: Language = "fr"
    product: str | None = None
    ports: Ports = Ports()
    listen: str = Field(default=LOOPBACK, exclude=True)
    listen_written: bool = Field(default=False, exclude=True)
    runners_listen: str = Field(default="", exclude=True)
    runners_port: int = Field(default=RUNNERS_PORT, exclude=True)
    channel: Channel = Field(default="stable", exclude=True)  # the console reads it in an update check, which it acts on
    ports_written: frozenset[str] = Field(default=frozenset(), exclude=True)
    priority: Priority = Field(default=Priority(), exclude=True)  # the engine's, not the console's: no view of the instance carries it
    relief: Relief = Field(default=Relief(), exclude=True)
    archive: Archive | None = Field(default=None, exclude=True)
    groups: tuple[Group, ...] = Field(default=(), exclude=True)
    steward: Any = Field(default=None, exclude=True)
    extensions: Any = Field(
        default=None, exclude=True
    )  # `[extensions]` as written, read by `kernel.extension`: a table that does not read stops nothing


LOCAL = ".env.local"
LOCAL_KEYS = (
    "DEBUSSY_GATEWAY_PORT",
    "DEBUSSY_CONSOLE_PORT",
    "DEBUSSY_LISTEN_ADDRESS",
    "DEBUSSY_CLAUDE_DIR",
    "DEBUSSY_VIBE_DIR",
    "DEBUSSY_VIBE",
)
CLAUDE_FOLDER = (
    ".claude-instance"  # Claude Code's folder of the instance, by default: its login and its transcripts, at its root, never versioned
)
VIBE_FOLDER = ".vibe-instance"


def read_local(folder: Path) -> dict[str, str]:
    """The recognised settings of `<folder>/.env.local`: `KEY=value` lines (`export ` and quotes allowed, `#` lines ignored); the
    shell's environment is stronger, the instance's `debussy.toml` weaker. A key not in `LOCAL_KEYS` is not read."""
    try:
        text = (folder / LOCAL).read_text()
    except OSError:
        return {}
    found: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip().removeprefix("export ").strip()
        key, eq, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if line.startswith("#") or not eq or key not in LOCAL_KEYS:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        found[key] = value
    return found


def find(start: Path) -> Path | None:
    for p in (start, *start.parents):
        if (p / FILE).is_file():
            return p
    return None


def read(folder: Path) -> Instance:
    path = folder / FILE
    if not path.is_file():
        raise not_found("NO_INSTANCE", f"{path} : aucune instance n'y est définie")
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_INSTANCE_FILE", f"{path} : {e}") from None
    section = data.get("instance")

    def bad(why: str) -> DomainError:
        return invalid("BAD_INSTANCE", f"{path} : {why}")

    if not isinstance(section, dict):
        raise bad("pas de table [instance]")
    if unknown := sorted(set(section) - {*INSTANCE_KEYS}):
        raise bad(f"instance : clé inconnue {unknown[0]!r}, {', '.join(INSTANCE_KEYS)} sont attendues")
    fields = {k: section.get(k) for k in ("id", "name", "version", "icon", "product", "channel")}
    if not isinstance(fields["id"], str) or not ID.fullmatch(fields["id"]):
        raise bad("id : minuscules, chiffres et -, selon [a-z0-9][a-z0-9-]*")
    if not isinstance(fields["name"], str) or not fields["name"].strip():
        raise bad("name : un texte non vide est attendu")
    if not isinstance(fields["version"], str) or not VERSION.fullmatch(fields["version"]):
        raise bad("version : X.Y.Z est attendu")
    icon = fields["icon"]
    if icon is not None and (not isinstance(icon, str) or PurePosixPath(icon).is_absolute() or ".." in PurePosixPath(icon).parts):
        raise bad("icon : un chemin relatif, dans le dossier de l'instance")
    product = fields["product"]
    if product is not None and (not isinstance(product, str) or not PRODUCT.fullmatch(product)):
        raise bad("product : un dépôt, owner/name")
    channel = section.get("channel", "stable")
    if channel not in get_args(Channel):
        raise bad("channel : stable ou nightly est attendu")
    language = section.get("language", "fr")
    if language not in get_args(Language):
        raise bad("language : fr ou en est attendu")
    ports = _ports(data.get("ports", {}), bad)
    listen = _listen(data.get("listen", {}), bad)
    runners_listen, runners_port = _runners(data.get("runners", {}), bad)
    priority = _priority(data.get("priority", {}), bad)
    return Instance(
        folder=folder,
        id=fields["id"],
        name=fields["name"],
        version=fields["version"],
        icon=icon,
        language=language,
        product=product,
        channel=channel,
        ports=ports,
        ports_written=frozenset(data.get("ports", {})),
        listen=listen or LOOPBACK,
        listen_written=bool(listen),
        runners_listen=runners_listen,
        runners_port=runners_port,
        priority=priority,
        relief=_relief(data.get("relief", {}), bad),
        archive=_archive(data["archive"], bad) if "archive" in data else None,
        groups=_groups(data.get("groups", []), bad),
        steward=section.get("steward"),
        extensions=data.get("extensions"),
    )


def _ports(table: object, bad: Callable[[str], DomainError]) -> Ports:
    """`[ports]` read: each key a port, the two apart (a key left out is the default, so one written can meet it: the message says so)."""
    if not isinstance(table, dict):
        raise bad("ports : une table est attendue, [ports]")
    if unknown := sorted(set(table) - set(Ports.model_fields)):
        raise bad(f"ports : clé inconnue {unknown[0]!r}, gateway ou console sont attendues")
    for name, value in table.items():
        if not is_port(value):
            raise bad(f"ports.{name} : un numéro de port, un entier de 1 à 65535")
    ports = Ports(**table)
    if ports.gateway == ports.console:
        left = [k for k in Ports.model_fields if k not in table]
        if left:  # only one written: the other keeps its default, which it meets
            raise bad(
                f"ports.{next(iter(table))} : {ports.gateway} est déjà le port par défaut de {left[0]} ; donnez aussi ports.{left[0]}"
            )
        raise bad(f"ports : le gateway et la console ne peuvent pas écouter sur le même port ({ports.gateway})")
    return ports


def _listen(table: object, bad: Callable[[str], DomainError]) -> str:
    """`[listen]` read: its `address`, a text, as written ("" when the table or the key is left out). Whether it may be listened on is
    for `debussy start` to judge."""
    if not isinstance(table, dict):
        raise bad("listen : une table est attendue, [listen]")
    if unknown := sorted(set(table) - {"address"}):
        raise bad(f"listen : clé inconnue {unknown[0]!r}, address est attendue")
    address = table.get("address", "")
    if not isinstance(address, str) or ("address" in table and not address.strip()):
        raise bad("listen.address : une adresse IP, un texte non vide")
    return address.strip()


def _runners(table: object, bad: Callable[[str], DomainError]) -> tuple[str, int]:
    """`[runners]` read: the address the door listens on ("" when the table is left out: no door) and its port. Whether the address
    may be listened on is for `debussy start` to judge, as for `[listen]`."""
    if not isinstance(table, dict):
        raise bad("runners : une table est attendue, [runners]")
    if unknown := sorted(set(table) - {"listen", "port"}):
        raise bad(f"runners : clé inconnue {unknown[0]!r}, listen ou port sont attendues")
    if table and "listen" not in table:
        raise bad("runners.listen : une adresse IP est attendue, la porte n'écoute nulle part sans elle")
    address = table.get("listen", "")
    if not isinstance(address, str) or ("listen" in table and not address.strip()):
        raise bad("runners.listen : une adresse IP, un texte non vide")
    if "port" in table and not is_port(table["port"]):
        raise bad("runners.port : un numéro de port, un entier de 1 à 65535")
    return address.strip(), table.get("port", RUNNERS_PORT)


def _priority(table: object, bad: Callable[[str], DomainError]) -> Priority:
    """`[priority]` read: its lists of words, each without duplicate."""
    if not isinstance(table, dict):
        raise bad("priority : une table est attendue, [priority]")
    if "roles" in table:  # ADR 0038 as first written: by role, an agent's id since ADR 0042
        raise bad('[priority] roles ne se lit plus : la priorité se dit par poste, [priority] posts = ["board-steward", …]')
    if unknown := sorted(set(table) - set(Priority.model_fields)):
        raise bad(f"priority : clé inconnue {unknown[0]!r}, posts, boards ou states sont attendues")
    for name, words in table.items():
        if not isinstance(words, list) or not all(isinstance(w, str) and w.strip() for w in words) or len(set(words)) != len(words):
            raise bad(f"priority.{name} : une liste de mots, sans doublon, du plus urgent au moins urgent")
    return Priority(**{name: tuple(ws) for name, ws in table.items()})


def _groups(tables: object, bad: Callable[[str], DomainError]) -> tuple[Group, ...]:
    """`[[groups]]` read: each a table with an optional `name` and its `boards`, ids named once in the whole file."""
    if not isinstance(tables, list) or not all(isinstance(t, dict) for t in tables):
        raise bad("groups : une liste de tables est attendue, [[groups]]")
    groups, seen = [], set()
    for n, table in enumerate(tables, 1):
        if unknown := sorted(set(table) - {"name", "boards"}):
            raise bad(f"groups {n} : clé inconnue {unknown[0]!r}, name ou boards sont attendues")
        name = table.get("name", "")
        if not isinstance(name, str) or ("name" in table and not name.strip()):
            raise bad(f"groups {n}.name : un texte non vide est attendu")
        ids = table.get("boards")
        if not isinstance(ids, list) or not all(isinstance(i, str) and ID.fullmatch(i) for i in ids):
            raise bad(f"groups {n}.boards : une liste d'identifiants de boards est attendue")
        if again := next((i for i in ids if i in seen or ids.count(i) > 1), None):
            raise bad(f"groups {n}.boards : le board {again!r} est nommé deux fois")
        seen.update(ids)
        groups.append((name.strip(), tuple(ids)))
    return tuple(groups)


class ArtifactsFirst(View):
    first: list[str] = Field(default_factory=list)
    problem: str = ""  # why the list does not read: it is then ignored whole, and Debussy runs on


def artifacts_first(folder: Path) -> ArtifactsFirst:
    """The instance's `[artifacts] first` as its file says it now, read at each ask and never raising: a file that is missing, a table that
    is no table, a list that is no list of texts, an unknown key, a TOML that does not parse, give no list and say why."""
    try:
        data = tomllib.loads((folder / FILE).read_text()).get("artifacts", {})
    except OSError:
        return ArtifactsFirst()
    except tomllib.TOMLDecodeError as e:
        return ArtifactsFirst(problem=f"{FILE} : artifacts : le fichier ne se lit pas ({e})")
    if not isinstance(data, dict):
        return ArtifactsFirst(problem=f"{FILE} : artifacts : une table [artifacts] est attendue")
    if unknown := sorted(set(data) - {"first"}):
        return ArtifactsFirst(problem=f"{FILE} : artifacts.{unknown[0]} : clé inconnue, seule first est attendue")
    first = data.get("first", [])
    if not isinstance(first, list) or not all(isinstance(x, str) and x for x in first):
        return ArtifactsFirst(problem=f"{FILE} : artifacts.first : une liste de types d'artefact (des textes) est attendue")
    return ArtifactsFirst(first=list(dict.fromkeys(first)))


LIVE_MAX = 999


class RoutinesLive(View):
    live: int = 0  # 0: no bound
    problem: str = ""  # why there is none


def routines_live(folder: Path) -> RoutinesLive:
    """The instance's `[routines] live` as its file says it now, read at each ask and never raising: a file, a table or a key that is
    missing, a value out of 1 to 999, an unknown key, a TOML that does not parse, give no bound and say why."""

    def none(why: str) -> RoutinesLive:
        return RoutinesLive(problem=f"{FILE} : [routines] live {why}")

    try:
        data = tomllib.loads((folder / FILE).read_text()).get("routines", {})
    except OSError:
        return none("n'est pas réglée")
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        return none(f"ne se lit pas ({e})")
    if not isinstance(data, dict):
        return none("ne se lit pas : une table [routines] est attendue")
    if unknown := sorted(set(data) - {"live"}):
        return none(f"ne se lit pas : routines.{unknown[0]} est une clé inconnue")
    if "live" not in data:
        return none("n'est pas réglée")
    live = data["live"]
    if not isinstance(live, int) or isinstance(live, bool) or not 1 <= live <= LIVE_MAX:
        return none(f"ne se lit pas : un entier de 1 à {LIVE_MAX}, pas {live!r}")
    return RoutinesLive(live=live)


def _relief(table: object, bad: Callable[[str], DomainError]) -> Relief:
    def share(v: object) -> bool:
        return isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 100

    if not isinstance(table, dict):
        raise bad("relief : une table est attendue, [relief]")
    if unknown := sorted(set(table) - set(Relief.model_fields)):
        raise bad(f"relief : clé inconnue {unknown[0]!r}, threshold ou models sont attendues")
    threshold = table.get("threshold", THRESHOLD)
    if not share(threshold):
        raise bad("relief.threshold : une part de la fenêtre de contexte, en pour cent, un entier de 1 à 100")
    models = table.get("models", {})
    if not isinstance(models, dict) or not all(isinstance(m, str) and m and share(t) for m, t in models.items()):
        raise bad("relief.models : une table de modèles et de leurs seuils, { opus = 60 }, chacun un entier de 1 à 100")
    return Relief(threshold=threshold, models=models)


def _archive(table: object, bad: Callable[[str], DomainError]) -> Archive:
    """`[archive]` read: an archivist's id, and when a finished card is told to it, a duration from a minute to a year."""
    if not isinstance(table, dict):
        raise bad("archive : une table est attendue, [archive]")
    if unknown := sorted(set(table) - set(Archive.model_fields)):
        raise bad(f"archive : clé inconnue {unknown[0]!r}, agent ou after sont attendues")
    agent = table.get("agent")
    if not isinstance(agent, str) or not ID.fullmatch(agent):
        raise bad("archive.agent : l'identifiant d'un agent de l'instance est attendu, selon [a-z0-9][a-z0-9-]*")
    prune = table.get("prune", False)
    if not isinstance(prune, bool):
        raise bad("archive.prune : true ou false")
    if "after" not in table:
        return Archive(agent=agent, prune=prune)
    found = AFTER.fullmatch(table["after"]) if isinstance(table["after"], str) else None
    after = int(found[1]) * AFTER_UNIT[found[2]] if found else 0
    if not 1 <= after <= ARCHIVE_AFTER_MAX:
        raise bad(f'archive.after : une durée de 1m à 365d ("30m", "2h", "14d"), pas {table["after"]!r}')
    return Archive(agent=agent, after=after, prune=prune)


def tagged(v: str) -> str:
    """A version of the package as its tag says it (`0.2.0.dev3` is `0.2.0-nightly.3`); a published version is unchanged. A checkout
    above its tag keeps how far (`0.2.0.dev3+2.g0fed43a` is `0.2.0-nightly.3+2.g0fed43a`): the version is the tag's, tools/version.py."""
    return re.sub(r"\.dev(\d+)(?=\+|$)", r"-nightly.\1", v)


def released(v: str) -> str:
    """The version of the tag `v` stands on: itself at a tag, the tag below it in a checkout above one (its local part dropped)."""
    return v.partition("+")[0]


def debussy_version() -> str:
    """The version of Debussy that runs, as its tag says it: a nightly reads `0.2.0-nightly.3`, never `0.2.0.dev3` (ADR 0015, C2)."""
    return tagged(version("debussy"))


COMMIT_SHORT = 7


def debussy_build() -> tuple[str, str]:
    """The version of Debussy that runs and the commit it was installed at: read from the package's metadata (`direct_url.json`,
    PEP 610), never from git. The commit is empty when Debussy runs from a checkout, or from a published version (no VCS)."""
    try:
        raw = distribution("debussy").read_text("direct_url.json")
        commit = (json.loads(raw).get("vcs_info") or {}).get("commit_id", "") if raw else ""
    except PackageNotFoundError, ValueError, AttributeError:
        commit = ""
    return debussy_version(), str(commit)[:COMMIT_SHORT]
