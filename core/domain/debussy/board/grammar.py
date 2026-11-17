"""grammar: a board's file (`boards/<id>.toml`) read into its definition, pure. `parse(text, agents=)` reads it whole into a
`definition.Definition`, or refuses its first mistake with where it is; `starter(name)` is the file a new board starts from. The grammar
below is the one `prompts` gives the session that writes a board.

A **board** says what its cards' states mean: which states exist and in what order, which one a card is born in, whence a card may
enter each and what must hold for it to enter, how the console groups them in columns, its **card types** (what a card of each type
carries: its types of artifact, its **decisions**, the kinds of line of its journal, the **post** of the **orchestrator** it is given,
the agent that makes it move forward), the **repositories** its cards move forward (one by default: the instance's Product unless it names others), its look
(an icon and a colour, to tell it apart at a glance), the post of its **master**, the agent it owns that watches over it as a whole, the
**agents** it declares or completes for its assignments (ADR 0032), which of its states are **end states**, how it weighs its cards' **activity** (ADR 0023),
the cycle of its **lanes** (ADR 0024), the bodies of work its cards are grouped into, and its **routines** (ADR 0041), the cards it opens
by itself at a regular interval, under conditions. The core keeps no meaning of its own: a board is declared by the instance, in a file of its repository (`boards/<id>.toml`),
whose grammar is this module's:

    [board]
    name = "Livraison"                  # required: what the console shows
    description = "…"                   # optional
    icon = "truck"                      # optional: its icon, one of ICONS (default: kanban)
    color = "teal"                      # optional: its colour, one of COLORS (default: none)
    self = true                         # optional: this board is the instance's own, the one that holds its repository (default: false);
                                        # one board at most in an instance
    master = { chef = 2, sous-chef = 1 } # optional: its Board Master's post (default: board-master, the instance's); a post is an agent
                                        # ("chef"), a list (["chef", "sous-chef"]: equal weights) or each agent's weight (1 to 99);
                                        # its long form says its threshold too: { agents = <any of the three>, threshold = 60 }, in
                                        # percent of its sessions' context window, over its model's and the instance's ([relief])
                                        # `master = false` says it has none: `board tell` is refused, nobody is woken for it
    model = "poste"                     # optional: the board takes the core's model of a post's board (ADR 0051) whole: its states, its
                                        # type `requete`, no master. The file then says only name, description, icon and color; any other
                                        # key or table is the model's, refused (the models: poste)

    [[states]]                          # one or more, in order; a card is born in the first (or in the one marked `start = true`)
    id = "todo"                         # a word: lowercase, digits, _ - (40 at most), what the card's state holds
    label = "À faire"                   # optional (default: the id)

    [[states]]
    id = "review"
    from = ["doing"]                    # optional: the states a card may come from (default: any)
    when = { decision = "framing" }     # optional: what must hold to enter (default: nothing); a list is all of them
    demandable = ["demo"]               # optional: the artifact types the Director may demand for entering it (default: none, nothing is asked there);
                                        # it applies the demands, as `{ demanded = true }` in its `when` would (added if missing)

    [[states]]
    id = "done"
    end = "success"                     # optional: an end state, a card there is done whatever its sessions do: "success" or "failure"
    fold = true                         # optional: the console shows the cards there folded to a line by default (the reader may unfold one)
    master = "promoter"                 # optional: its Stage Master's post, an agent the board owns, told each card that enters (ADR 0040)
    master_after = "7d"                 # optional, with master: told a card only once it has stayed that long (1m to 7d), not on entry

    [[columns]]                         # optional: how the console groups the states (default: a column per state);
    id = "work"                         # when given, every state is in exactly one column
    label = "Travail"
    states = ["doing", "review"]

    [[types]]                           # the board's card types (none: the board takes no card); a card has one, the first by default,
    id = "idea"                         # which framing may change while the card's state is on the new type's path
    label = "Idée"                      # optional (default: the id)
    orchestrator = "card-orchestrator"  # optional: the Orchestrator's post of this type, the agent each card is given, born with the
                                        # card (default: none)
    states = ["todo", "review", "done"] # optional: its path, the states its cards go through, in the board's order (default: all)
    from = { done = ["review"] }        # optional: replaces the board's `from` for these states, for its cards

    [[types.artifacts]]                 # optional: the types of artifact a card of this type may carry (files deposited on it)
    id = "diff"
    label = "Le changement"
    group = "Revue"                     # optional: the category the console files it under (its tabs, group by group)
    form = "file"                       # optional: file (shown as it is, the default), questionnaire (a TOML of [[questions]],
                                        # each answered by the Director), captures (a proof plan in TOML, then the screenshots it asks for),
                                        # prototype (one self-contained HTML page the console plays in an isolated frame)
                                        # or link (an https address, a PR, a ticket); see the Card brick
    optional = false                    # optional: true: a card may never carry it, and no entry or decision may ask for it
    description = "…"                   # optional: what it must hold, free text of 600 characters at most (default: none); the
                                        # orchestrator reads it under the artifact in `board show --card-type`, with a demand and
                                        # with the refusal of an entry that asks for it; `card show` prints it
    optional = true                     # optional (default: false): a card may never carry it; its page shows it from its first deposit,
                                        # and no `when` or `on` may ask for it
    interactive = "optional"            # optional: never (the default), optional or always (the default of a questionnaire): a deposit of
                                        # it, flagged (the deposit's interactive flag) when optional, suspends the verdict until it is
                                        # answered (a questionnaire: every question; else a choice or a note), and the pieces of the
                                        # verdict (its `on`) are deposited again after it
    skill = "demo"                      # optional: the recipe, the name of the skill (installed on the agent, ADR 0066) that knows how to
                                        # produce and deposit this type; the orchestrator reads it under the artifact in `board show --card-type`
    axes = { device = ["mobile", "desktop"], theme = ["clair", "sombre"] }
                                        # optional, and only with form = "captures": the axes a capture's config gives a value on
                                        # (words, up to 4 axes of up to 12 unique values); a capture's config then names every axis, and
                                        # a capture is refused when it does not (default: none, and no capture carries a config)
    default = { device = "desktop", theme = "sombre" }
                                        # optional: the config of reference, a value for an axis (an axis left out takes its first value):
                                        # a capture that names no config is taken in it, and the console opens on it, the others apart

    [[types.decisions]]                 # optional: the decisions taken on a card of this type
    id = "framing"                      # a word
    label = "Verdict de cadrage"        # optional (default: the id)
    on = ["diff"]                       # optional: the artifacts it is taken on (each deposited before it may be taken)
                                        # (always the Director's: an agent asks for it, never takes it, ADR 0065; the former `by` is
                                        # still read, and said to be removed)
    options = [                         # one or more, at least one green
      { id = "go", label = "Go", green = true },               # green: it opens the condition `{ decision = "framing" }`
      { id = "revise", label = "Réviser", note = true },       # note: it is taken with a note, for the orchestrator
    ]

    [[types.journal]]                   # optional: the kinds of line its journal takes besides the core's, written by `Cards.write`
    id = "question"                     # a word, none of the core's (created, renamed, state, archived, unarchived, recap, pruned, artifact, decision, reply, progress)
    label = "Question au Directeur"     # optional (default: the id)
    by = "session"                      # optional: director | session (default: either)

    [[types.journal]]
    id = "answer"
    label = "Réponse du Directeur"
    by = "director"
    answers = "question"                # optional: the kind of this type it answers. A line of that kind waits, and the card awaits the
                                        # Director when he may write the answer (`by`), until a line of this kind names it by its place
                                        # in the journal (its author says which line it answers). Never itself, nor a core kind.

    [agents.chef]                       # optional: an agent for its assignments, declared, or completing the instance's (agents/<id>.toml) or the
    model = "sonnet"                    # core's of the same id, field by field: the grammar of an agent is the Agent brick's (ADR 0032)
    instructions = "…"
    function = "board-master"           # the post it may hold: board-master, stage-master, task-master, orchestrator or lane-master (ADR 0042)
    [agents.chef.persona]
    name = "Ravel"

    [activity]                          # optional: how the board weighs its cards' activity (ADR 0023)
    first = "failed"                    # optional: "awaits" (default) or "failed", which a card shows when it awaits the Director
                                        # and its orchestrator failed
    late = 60                           # optional: minutes after which a card awaiting the Director is late (default: never)

    [watch]                             # optional: the task masters, who are told of a card that stopped without a word (ADR 0046)
    master = "gardien"                  # required: their post, an agent the board owns, of the function task-master (like a state's `master`)
    stalled = "30m"                     # required: how long a card must have stood still, unexplained, to be told (1m to 7d)
    pool = 5                            # optional: the cards each task master keeps at most (1 to 20; default 5)

    [[routines]]                        # optional: a card the board opens by itself, every so often, under conditions (ADR 0041)
    id = "architecture"                 # a word, unique among the routines
    label = "Hygiène d'architecture"    # optional (default: the id)
    every = "30m"                       # required: the interval, 1m to 7d (m minutes, h hours, d days)
    type = "work"                       # optional: the type of the card it opens, one the board declares (default: the first)
    title = "Hygiène d'architecture"    # required: the card's title, one line
    brief = "…"                         # optional: the card's text, what the task asks
    [routines.when]                     # optional: what must hold for it to open one, all of it (default: always)
    quota = "ok"                        # the account's quota at worst this level: ok | warn (an unknown quota passes)
    places = 1                          # at least this many places left in the board's capacity (1 to 99)

    [[repositories]]                    # optional: the repositories its cards move forward (ADR 0056); none: the instance's Product alone
    id = "app"                          # a word, unique in the board
    repository = "acme/app"             # owner/name, one each
    role = "the mobile app"             # optional: what is found in it, one line, for the agents
    default = true                      # exactly one of them: the one its cards move forward first, and its lanes'
    [[repositories]]
    id = "api"
    repository = "acme/api"             # (the former `repository = "owner/name"` in [board] is still read, as the default one alone, and
                                        # said to be migrated; with `[[repositories]]` in one file, refused)

    [[presets]]                         # optional: a named set of settings of its pace, applied at once (ADR 0054)
    id = "cadrage"                      # a word, unique among the presets
    label = "Cadrage"                   # optional (default: the id)
    capacity = 0                        # optional: the board's capacity (0: no limit); not named: left as it is
    [presets.states]                    # optional: the capacity of the states it names (0 lifts it); the others are left as they are
    build = 1
    [presets.paused]                    # optional: the states paused (not an end state); the others are resumed. The board's pause is no preset's
    states = ["build"]

    [[lanes.states]]                    # optional: the cycle of its lanes, read like the cards' (id, label, start, from, when, end; no fold)
    id = "scope"                        # a board without it opens no lane; with it, at least one state and one type of lane
    [[lanes.states]]
    id = "ready"
    from = ["scope"]
    when = [{ cards = ["integrated", "closed"] }, { lanes = "landed" }]   # the cards' conditions, and these two, a lane's only (a state, or a
                                        # list): every card of the lane is at one of these states of the board; every lane that lands in
                                        # this one is at one of these states of lanes. Both hold when there is nothing to wait for.

    [[lanes.types]]                     # at least one: a lane has one, fixed when it opens, and is born at the first state of its path
    id = "release"                      # like a card type's (label, artifacts, decisions, journal, orchestrator, states, from), and
    branch = "release"                  # optional: the prefix of its lanes' branch, `release/<id>` (default: lane, so `lane/<id>`)
    wake = ["integrated"]               # optional: the states of cards that wake its lanes' orchestrator (default: all)
    orchestrator = "chef"               # optional: its Lane Master's post, its lanes' orchestrator (default: none)

    [[test]]                            # optional, in order: the steps `debussy test` runs for this board's cards, the first failure stops (ADR 0052)
    id = "pytest"                       # a word, unique among the steps (30 steps at most)
    run = "uv run pytest --cov"         # required: the command, split like a shell would and run WITHOUT one: no pipe, no `&&`, no redirection
                                        # (a script, or `sh -c '…'`, or one more step); never `debussy run …`, `heavy` queues it
    cwd = "core"                        # optional: a folder of the repository, relative to its root and never above it (default: the root)
    heavy = true                        # optional: it goes through the queue, one job per step, where the machine allows (default: false, it
                                        # runs where `debussy test` runs). Without any `[[test]]`, `debussy test` runs its default steps

Every key is known: an unknown one is a mistake, refused. A card goes only through its type's path: it is born at the board's first
state if that is on its path, at its path's first otherwise, and enters a state from where its type, or else the board (kept to the
path), allows. A path follows the board's order and is reached whole from its birth. A card at a state off its type's path, or that the
board does not declare (a **stray**, after the board was edited or its type changed), may move to any state of its path, whatever its
`from`; once there, the `from` holds again. A card whose type the board no longer declares is **off its type**: it moves by the board
alone and carries nothing; it may be given any type. A card may change type only to one whose path holds its state (ADR 0030).

An agent a post takes (its `master`, a state's `master`, the watch's `master`, a type's `orchestrator`) is declared by the board or the instance,
and its function is the post's: a Board Master, a Stage Master, a Task Master, an Orchestrator, a Lane Master; checked when the file is checked, edited
or adopted, given what the instance declares (`parse(text, agents=...)`). Each assignment a post gives draws its agent at
weighted random; an agent alone takes them all (ADR 0042, D3, D4).

A condition (`when`) is one of three forms, the first two naming what at least one card type (a lane type, for a lane) declares, and
concerning only the cards whose type declares it (it holds for the others): `{ artifact = "<type>" }` an artifact of that type was
deposited on the card; `{ decision = "<id>" }` that decision is green and fresh: its last option taken is green, and it was taken after
the last deposit of each artifact it is on (in the journal's order). A decision that is not green moves nothing: the card's orchestrator
reads it and moves the card (ADR 0021, 0022). `{ demanded = true }` (a card's only) holds when each artifact the Director demanded as
required for the entry into this state was deposited after the demand, and when nothing was demanded; it adds to the state's other
conditions, never replaces them (ADR 0044). A state names the types that may be demanded for it, `demandable = ["<type>", ...]` (a card's
only): without it, nothing is asked there; with it, the state applies the demands, `{ demanded = true }` being added to its `when` if it is not there (ADR 0044, D4).

A board's **issue groups** are no part of its file: they are kept by the ledger, set on this machine (ADR 0029). Each names issues of
the board's repository on GitHub by their filters (`IssueGroup`, checked by `checked_group`); a card is **armed** from one of them."""

from __future__ import annotations

import json
import posixpath
import re
import shlex
import tomllib
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from debussy.artifact import AXES_MAX, AXIS_VALUES_MAX, FORMS, INTERACTIVES, ArtifactType
from debussy.board import poste
from debussy.board.definition import (
    Definition,
    Preset,
    Repository,
    Routine,
    TestStep,
)
from debussy.board.model import (
    BOARD_MASTER,
    CAPACITY_MAX,
    COLORS,
    CORE_KINDS,
    DEFAULT_ICON,
    DESCRIPTION_MAX,
    EVERY,
    EVERY_MAX,
    EVERY_UNIT,
    ICONS,
    LABEL_MAX,
    LANE_BRANCH,
    LANE_MASTER,
    LATE_MAX,
    MASTER_ROLE,
    NAME_AN_AGENT,
    ORCHESTRATOR,
    POOL_MAX,
    REPOSITORY,
    ROLE,
    ROUTINE_QUOTAS,
    SHELL_OPERATORS,
    STAGE_MASTER,
    TASK_MASTER,
    TEST_STEPS_MAX,
    WEIGHT_MAX,
    WORD,
)
from debussy.cycle import (
    AWAITS,
    DIRECTOR_ONLY,
    FAILED,
    OUTCOMES,
    SESSION_ONLY,
    WATCH_POOL,
    Activity,
    AllCards,
    AllLanes,
    CardType,
    Column,
    Condition,
    Cycle,
    Decided,
    Decision,
    Demanded,
    Deposited,
    JournalKind,
    Option,
    Post,
    State,
    Watch,
)
from debussy.kernel.errors import invalid


def derived_id(repository: str) -> str:
    """The id a repository named by `[board] repository` takes in `[[repositories]]`: its name, brought back to a word (`depot` if none is left)."""
    word = re.sub(r"[^a-z0-9_-]+", "-", repository.split("/")[1].lower()).strip("-_")[:40]
    return word or "depot"


def parse(text: str, agents: Mapping[str, str] | None = None) -> Definition:
    """A board from the text of its file, checked whole, or the first mistake refused with where it is. `agents`: the agents
    the instance declares, each with its function; the agents its posts take checked declared by the board or the instance, and
    of the post's function (ADR 0042, D4); None: not checked (an adopted definition)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("DEFINITION", f"TOML illisible : {e}") from None
    x = _Reader().board(data)
    if agents is not None:
        known = {**agents, **{id: t.get("function", agents.get(id, "")) for id, t in x.agents}}
        posts = [("board.master", x.master)] + [(f"types[{i}].orchestrator", t.orchestrator) for i, t in enumerate(x.cards.types)]
        posts += [(f"lanes.types[{i}].orchestrator", t.orchestrator) for i, t in enumerate(x.lanes.types)]
        posts += [(f"states[{i}].master", s.master) for i, s in enumerate(x.cards.states)]
        posts += [("watch.master", x.watch.master)] if x.watch else []
        for at, post in [(at, p) for at, p in posts if p is not None]:
            _held(at, post, known, "ni par le board ([agents.{id}]), ni par l'instance (agents/{id}.toml)")
    return x


def post(value: Any, at: str, function: str, agents: Mapping[str, str] | None = None) -> Post:
    """A post declared outside a board's file (the instance's Instance Master, ADR 0042), in the grammar of a board's: an agent, a list
    of agents or their weights, refused with its place `at`; `agents`: the agents the instance declares, each with its
    function, those it takes checked declared and of `function`; None: not checked."""
    p = _Reader().post(value, at, function)
    if agents is not None:
        _held(at, p, agents, "ni par l'instance (agents/{id}.toml)")
    return p


def _held(at: str, post: Post, known: Mapping[str, str], nowhere: str) -> None:
    """Each agent `post` takes is declared (`known`, with its function) and of the post's function; else refused, saying why."""
    for id, _ in post.agents:
        if id not in known:
            raise invalid("DEFINITION", f"{at} : l'agent {id!r} n'est déclaré " + nowhere.format(id=id))
        if known[id] != post.function:
            raise invalid(
                "DEFINITION",
                f"{at} : l'agent {id!r} n'est pas de la fonction {post.function} (la sienne : {known[id] or 'aucune'}) ; un poste ne"
                f' prend que des agents de sa fonction : function = "{post.function}", dans sa déclaration',
            )


def describe(text: str, changes: Mapping[str, str]) -> str:
    """The file `text` with the keys of its `[board]` table set to `changes` (a key to its text; an empty text removes the key, which
    goes back to its default), the rest of the file as it was. A key the table lacks is added at its end."""
    lines = text.splitlines(keepends=True)
    keys: dict[str, tuple[int, int]] = {}  # each key of the table: its first line, past its last
    start = end = quote = None
    key = ""
    for n, line in enumerate(lines):
        head = line.strip()
        if quote is None and head.startswith("["):
            if start is not None:
                break
            start = n + 1 if head.split("#")[0].strip() == "[board]" else None
            continue
        if start is None:
            continue
        if quote is None and "=" in head and not head.startswith("#"):
            key = head.split("=", 1)[0].strip()
            keys[key] = (n, n + 1)
        elif key and (quote is not None):
            keys[key] = (keys[key][0], n + 1)
        for mark in ('"""', "'''"):
            if line.count(mark) % 2:
                quote = None if quote == mark else quote or mark
        if (head and not head.startswith("#")) or quote:
            end = n + 1
    if start is None:
        raise invalid("DEFINITION", "le fichier n'a pas de tableau [board] : un board en a un, avec son nom")
    at = end or start
    out: list[str] = []
    skipping = {n for k in changes if k in keys for n in range(*keys[k])}
    for n, line in enumerate(lines):
        for k in changes:
            if k in keys and keys[k][0] == n and changes[k]:
                out.append(f"{k} = {json.dumps(changes[k], ensure_ascii=False)}\n")
        if n not in skipping:
            out.append(line)
        if n + 1 == at:
            out += [f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in changes.items() if k not in keys and v]
    return "".join(out)


def _places(x: Definition) -> list[tuple[str, int, str]]:
    """Where the file says each post of `x.posts()`, in that order: its table's header, which one of that header (from 0) and its key."""
    found = [("[board]", 0, "master")] if x.master else []
    found += [("[[states]]", i, "master") for i, s in enumerate(x.cards.states) if s.master]
    found += [("[[types]]", i, "orchestrator") for i, t in enumerate(x.cards.types) if t.orchestrator]
    found += [("[[lanes.types]]", i, "orchestrator") for i, t in enumerate(x.lanes.types) if t.orchestrator]
    return [*found, ("[watch]", 0, "master")] if x.watch else found


def _value(chunk: str, key: str) -> Any:
    """What a key's lines say, None when they are not a whole value yet."""
    try:
        return tomllib.loads(chunk).get(key)
    except tomllib.TOMLDecodeError:
        return None


def _added(value: Any, agent: str) -> Any:
    """A post's value with `agent` among its agents: one agent becomes a list (equal weights), a list grows, weights give it 1."""
    if isinstance(value, str):
        return [value, agent]
    if isinstance(value, list):
        return [*value, agent]
    if "agents" in value:
        return {**value, "agents": _added(value["agents"], agent)}
    return {**value, agent: 1}


def _toml(value: Any) -> str:
    """A post's value in the form of the file: a word or a list as JSON says them, a table of weights or its long form inline."""
    if isinstance(value, dict):
        return (
            "{ " + ", ".join(f"{k} = {_toml(v) if k == 'agents' else json.dumps(v, ensure_ascii=False)}" for k, v in value.items()) + " }"
        )
    return json.dumps(value, ensure_ascii=False)


def recruit(text: str, x: Definition, n: int, agent: str) -> str:
    """The file `text`, which says `x`, with `agent` added to its `n`th post (`x.posts()`), the rest of the file as it was: a post held by one
    agent becomes a list, equal weights; a list grows; a table of weights gives the agent 1. A comment after the post's value is kept."""
    header, index, key = _places(x)[n]
    lines = text.splitlines(keepends=True)
    start, tables, quote = None, 0, None
    body: list[int] = []  # the lines of the table, from after its header
    for i, line in enumerate(lines):
        head = line.strip()
        if quote is None and head.startswith("["):
            if start is not None:
                break
            if head.split("#")[0].replace(" ", "") == header:
                if tables == index:
                    start = i + 1
                tables += 1
            continue
        if start is not None:
            body.append(i)
        for mark in ('"""', "'''"):
            if line.count(mark) % 2:
                quote = None if quote == mark else quote or mark
    if start is None:
        raise invalid("DEFINITION", f"le fichier n'a pas le tableau {header} d'où vient ce poste")
    first = next((i for i in body if re.match(rf"\s*{key}\s*=", lines[i])), None)
    if first is None:  # the default Board Master's post, which the file does not say: its agents, then the new one
        post = x.master
        held = [a for a, _ in post.agents] if post else []
        end = max((i for i in body if lines[i].strip() and not lines[i].lstrip().startswith("#")), default=start - 1) + 1
        return "".join([*lines[:end], f"{key} = {_toml(_added(held[0] if len(held) == 1 else held, agent))}\n", *lines[end:]])
    last = first
    while (value := _value("".join(lines[first : last + 1]), key)) is None:
        last += 1
        if last >= len(lines):
            raise invalid("DEFINITION", f"le poste {key} du fichier ne se lit pas")
    comment = next(
        (lines[first][i:].rstrip() for i, c in enumerate(lines[first]) if c == "#" and _value(lines[first][:i], key) is not None), ""
    )
    indent = lines[first][: len(lines[first]) - len(lines[first].lstrip())]
    said = f"{indent}{key} = {_toml(_added(value, agent))}" + (f"  {comment}" if comment else "") + "\n"
    return "".join([*lines[:first], said, *lines[last + 1 :]])


def starter(name: str) -> str:
    """The definition a new board starts from when none is given: three states, a card going forward or back one step, the last a
    success, a column each, and one card type through them all. Meant to be edited."""
    q = json.dumps  # a TOML basic string
    return f"""# Un board de Debussy : ce que veulent dire les états de ses cartes. Son id est le nom de ce fichier.
[board]
name = {q(name)}
description = ""
# Son allure, pour le repérer d'un coup d'œil : une icône et une couleur, chacune parmi celles que Debussy connaît.
icon = "kanban"
color = "blue"

# Les états d'une carte, dans l'ordre ; une carte naît dans le premier (ou celui qui porte `start = true`).
# `from` : les états d'où l'on peut venir (sans : de partout). `end` : une carte y a fini, "success" ou "failure".
[[states]]
id = "todo"
label = "À faire"
from = ["doing"]

[[states]]
id = "doing"
label = "En cours"
from = ["todo", "done"]

[[states]]
id = "done"
label = "Fait"
from = ["doing"]
end = "success"  # un état de fin : une carte qui y est a fini, réussie
fold = true  # ses cartes s'affichent repliées sur une ligne par défaut (le lecteur peut en déplier une)

# Les types de carte : ce qu'une carte porte et son chemin parmi les états (sans `states` : tous). Le premier est
# celui d'une carte qui n'en nomme pas ; le cadrage peut changer le type d'une carte. Sans type, le board ne prend aucune carte.
[[types]]
id = "carte"
label = "Carte"

# Les presets d'allure : un jeu nommé de réglages, que le Directeur pose d'un geste (debussy board preset). Un preset pose ce qu'il
# nomme : la capacité du board (0 : sans limite), celle de ses états, les états en pause (les autres sont repris) ; jamais la
# pause du board. Ils s'appliquent à cette machine : le fichier n'est pas réécrit. Décommentez-les et adaptez-les.
# [[presets]]
# id = "cadrage"
# label = "Cadrage"
# [presets.states]
# doing = 1
# [presets.paused]
# states = ["doing"]
#
# [[presets]]
# id = "construction"
# label = "Construction"
# [presets.states]
# doing = 0
# [presets.paused]
# states = []

# Le master du board : un agent que le board possède, qui veille sur lui tout entier. Son agent, board-master, est celui du core ;
# le board le complète ici (ses instructions, son modèle, son persona…), champ à champ.
[agents.board-master]
instructions = \"\"\"
Tu es le master de ce board. Tu regardes ses cartes, où elles en sont et ce qui bloque,
et tu en rends compte au Directeur en quelques lignes.
\"\"\"
"""


class _Reader:
    """Reads a parsed TOML document as a board, refusing the first thing out of the grammar, with its place (`states[2].from`)."""

    def __init__(self) -> None:
        self.state_ids: set[str] = set()
        self.artifact_ids: set[str] = set()
        self.optional_ids: set[str] = set()  # those of them that are optional: nothing may ask for them
        self.decision_ids: set[str] = set()
        self.paths: dict[str, tuple[Any, Any, str]] = {}  # a type's raw `states` and `from`, and its place, read once the states are
        self.card_states: set[str] = set()  # the states of the cards, which a lane's `wake` and `cards` name
        self.lane = False  # whether the cycle being read is the lanes'
        self.noun, self.types_at = "carte", "types"  # what the cycle being read is of, and where its types are declared
        self.decided_by: list[str] = []  # where a decision still says `by`, the former form (before ADR 0065): to remove

    def board(self, data: dict[str, Any]) -> Definition:
        for moved in ("artifacts", "decisions", "orchestrator"):  # ADR 0021's board-wide keys: a card type's now (ADR 0022)
            if moved in data:
                raise self.bad(
                    moved,
                    f"se déclare dans un type de carte : [[types]] puis [[types.{moved}]]"
                    if moved != "orchestrator"
                    else 'se déclare dans un type de carte : [[types]] puis orchestrator = "<agent>"',
                )
        if "roles" in data:  # the agents' former name, before ADR 0042
            raise self.bad("roles", "se déclare [agents.<id>] ; « roles » ne se lit plus")
        if "master" in data:  # its inline instructions, before ADR 0032
            raise self.bad("master", NAME_AN_AGENT.format(key="master") + ", dans [board]")
        self.keys(
            data,
            "",
            {"board", "states", "columns", "types", "activity", "agents", "lanes", "routines", "presets", "watch", "test", "repositories"},
        )
        head = self.table(data.get("board"), "board")
        model = head["model"] if isinstance(head.get("model"), str) else ""
        if "model" in head:
            data, head = self.modeled(data, head)
        self.keys(head, "board", {"name", "description", "repository", "icon", "color", "self", "master"})
        name = self.text(head.get("name"), "board.name", required=True)
        description = self.text(head.get("description", ""), "board.description", one_line=False)
        former = self.repository(head.get("repository", ""), "board.repository")  # empty: the key is absent or says nothing
        repositories = self.repositories(data.get("repositories", []), former)
        icon = self.among(head.get("icon", DEFAULT_ICON), "board.icon", ICONS, "une icône")
        color = self.among(head["color"], "board.color", COLORS, "une couleur") if "color" in head else ""
        is_self = head.get("self", False)
        if not isinstance(is_self, bool):
            raise self.bad("board.self", f"true ou false, pas {is_self!r}")
        cards = self.cycle(name, data, "")
        columns = self.columns(data.get("columns"), cards.states)
        master = None if head.get("master") is False else self.post(head.get("master", MASTER_ROLE), "board.master", BOARD_MASTER)
        activity = self.activity(data.get("activity", {}))
        agents = self.agents(data.get("agents", {}))
        lanes = (
            self.cycle(name, self.table(data["lanes"], "lanes"), "lanes.", lane=True)
            if "lanes" in data
            else Cycle(name, (), "", noun="lane")
        )
        routines = self.routines(data.get("routines", []), cards)
        presets = self.presets(data.get("presets", []), cards)
        watch = self.watch(data["watch"]) if "watch" in data else None
        tests = self.tests(data.get("test", []))
        return Definition(
            name,
            cards,
            columns,
            description,
            master,
            repositories,
            icon,
            color,
            is_self,
            activity,
            agents,
            lanes,
            routines,
            presets,
            watch,
            model,
            tests,
            bool(former),
            tuple(self.decided_by),
        )

    def repository(self, value: Any, at: str) -> str:
        text = self.text(value, at)
        if text and not REPOSITORY.fullmatch(text):
            raise self.bad(at, f"un dépôt, owner/name, pas {text!r}")
        return text

    def repositories(self, value: Any, former: str) -> tuple[Repository, ...]:
        """The board's repositories: `[[repositories]]`, or `[board] repository` (`former`, the form before ADR 0056) read as the default one."""
        raw = self.tables(value, "repositories")
        if former and raw:
            raise self.bad("repositories", "une seule forme : [[repositories]] remplace board.repository, retirez celui-ci")
        if former:
            return (Repository(derived_id(former), former, "", True),)
        found = tuple(self.connected(x, f"repositories[{i}]") for i, x in enumerate(raw))
        self.unique([r.id for r in found], "repositories")
        self.unique([r.repository for r in found], "repositories")
        if found and sum(r.default for r in found) != 1:
            raise self.bad("repositories", "un dépôt, et un seul, est par défaut (default = true)")
        return found

    def connected(self, x: dict[str, Any], at: str) -> Repository:
        self.keys(x, at, {"id", "repository", "role", "default"})
        repository = self.repository(x.get("repository"), f"{at}.repository")
        if not repository:
            raise self.bad(f"{at}.repository", "un dépôt, owner/name, est attendu")
        return Repository(
            self.word(x.get("id"), f"{at}.id"), repository, self.text(x.get("role", ""), f"{at}.role"), self.flag(x, "default", at)
        )

    def modeled(self, data: dict[str, Any], head: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        """The document of a file that takes a model (ADR 0051): the model's, with the look the file keeps for itself (`poste.OWN`);
        anything else the file says is the model's, refused."""
        model = head["model"]
        if not isinstance(model, str):
            raise self.bad("board.model", f"le nom d'un modèle, un texte : {', '.join(poste.MODELS)}")
        if model not in poste.MODELS:
            raise self.bad("board.model", f"modèle inconnu {model!r} (connus : {', '.join(poste.MODELS)})")
        own = {"model", *poste.OWN}
        for at, found in [*(("board." + k, k) for k in head if k not in own), *((k, k) for k in data if k != "board")]:
            raise self.bad(at, f"ce board prend le modèle {model} : {found} est celle du modèle, rien à y dire")
        if "name" not in head:
            raise self.bad("board.name", "le nom que la console montre, obligatoire")
        document = tomllib.loads(poste.MODELS[model])
        look = {k: v for k, v in head.items() if k in poste.OWN}
        return document, {**document["board"], **look}

    def cycle(self, name: str, data: dict[str, Any], at: str, *, lane: bool = False) -> Cycle:
        """The cycle of the cards (the file's root, `at` empty) or of the lanes (`[lanes]`, `at` its place): its types, then its states,
        whose conditions name what the types declare. A lane's states and types are the cards' one step higher (ADR 0024, D3)."""
        self.lane, self.paths = lane, {}
        self.noun, self.types_at = ("lane", "lanes.types") if lane else ("carte", "types")
        if lane:
            self.keys(data, "lanes", {"states", "types"})
        types = tuple(self.card_type(x, f"{at}types[{i}]") for i, x in enumerate(self.tables(data.get("types", []), f"{at}types")))
        self.unique([x.id for x in types], f"{at}types")
        if lane and not types:
            raise self.bad(
                "lanes.types",
                "un board qui déclare des lanes déclare au moins un type de lane ([[lanes.types]]) : sans type, aucune lane ne s'ouvre",
            )
        self.artifact_ids = {a.id for x in types for a in x.artifacts}
        self.optional_ids = {a.id for x in types for a in x.artifacts if a.optional}
        self.decision_ids = {y.id for x in types for y in x.decisions}
        raw = self.tables(data.get("states", []), f"{at}states")
        if not raw:
            raise self.bad(f"{at}states", f"un board déclare au moins un état ([[{at}states]])")
        ids = [self.word(s.get("id"), f"{at}states[{i}].id") for i, s in enumerate(raw)]
        self.unique(ids, f"{at}states")
        self.state_ids = set(ids)
        if not lane:
            self.card_states = self.state_ids
        states = tuple(self.state(s, f"{at}states[{i}]") for i, s in enumerate(raw))
        starts = [s.get("start") for s in raw]
        for i, v in enumerate(starts):
            if v is not None and not isinstance(v, bool):
                raise self.bad(f"{at}states[{i}].start", "true ou false")
        marked = [ids[i] for i, v in enumerate(starts) if v is True]
        if len(marked) > 1:
            raise self.bad(f"{at}states", f"un seul état porte start = true, pas {', '.join(marked)}")
        cycle = Cycle(name, states, marked[0] if marked else ids[0], noun=self.noun)
        return replace(cycle, types=tuple(self.path(t, cycle) for t in types))

    def card_type(self, x: dict[str, Any], at: str) -> CardType:
        if not self.lane:
            for only in ("wake", "branch"):
                if only in x:
                    raise self.bad(f"{at}.{only}", "n'existe que pour une lane : [[lanes.types]]")
        known = {"id", "label", "artifacts", "decisions", "journal", "orchestrator", "states", "from"}
        self.keys(x, at, {*known, "wake", "branch"} if self.lane else known)
        id = self.word(x.get("id"), f"{at}.id")
        self.paths[id] = (x.get("states"), x.get("from", {}), at)
        artifacts = tuple(
            self.artifact(a, f"{at}.artifacts[{i}]") for i, a in enumerate(self.tables(x.get("artifacts", []), f"{at}.artifacts"))
        )
        self.unique([a.id for a in artifacts], f"{at}.artifacts")
        own = {a.id for a in artifacts}
        decisions = tuple(
            self.decision(y, f"{at}.decisions[{i}]", own, {a.id for a in artifacts if a.optional})
            for i, y in enumerate(self.tables(x.get("decisions", []), f"{at}.decisions"))
        )
        self.unique([y.id for y in decisions], f"{at}.decisions")
        journal = tuple(self.kind(k, f"{at}.journal[{i}]") for i, k in enumerate(self.tables(x.get("journal", []), f"{at}.journal")))
        self.unique([k.id for k in journal], f"{at}.journal")
        self.answering(journal, f"{at}.journal")
        function = LANE_MASTER if self.lane else ORCHESTRATOR
        orchestrator = self.post(x["orchestrator"], f"{at}.orchestrator", function) if "orchestrator" in x else None
        wake = (
            tuple(
                self.ref(w, f"{at}.wake", self.card_states, "un état des cartes du board ([[states]])")
                for w in self.items(x["wake"], f"{at}.wake")
            )
            if "wake" in x
            else ()
        )
        if "wake" in x and not wake:
            raise self.bad(f"{at}.wake", "au moins un état de carte (sans wake : tous)")
        branch = self.word(x["branch"], f"{at}.branch") if "branch" in x else LANE_BRANCH if self.lane else ""
        return CardType(
            id, self.label(x.get("label"), id, f"{at}.label"), artifacts, decisions, journal, orchestrator, branch=branch, wake=wake
        )

    def path(self, t: CardType, cycle: Cycle) -> CardType:
        """A type's path read against its board's states: in their order (all of them when it names none), its own `from` taken from
        it, reached whole from its birth."""
        raw, own, at = self.paths[t.id]
        order = [s.id for s in cycle.states]
        if raw is None:
            path = order
        else:
            path = [self.ref(x, f"{at}.states", self.state_ids, "un état du board") for x in self.items(raw, f"{at}.states")]
            if not path:
                raise self.bad(f"{at}.states", "un type passe par au moins un état : son chemin (sans states : tous)")
            self.unique(path, f"{at}.states")
            if path != sorted(path, key=order.index):
                raise self.bad(f"{at}.states", f"un chemin suit l'ordre du board : {', '.join(sorted(path, key=order.index))}")
        pairs = []
        for state, whence in self.table(own, f"{at}.from").items():
            where = f"{at}.from.{state}"
            self.ref(state, where, set(path), "un état de son chemin")
            pairs.append((state, tuple(self.ref(w, where, set(path), "un état de son chemin") for w in self.items(whence, where))))
        x = replace(t, states=tuple(path), sources=tuple(pairs))
        born = cycle.birth(x)
        reached, grew = {born}, True
        while grew:
            grew = False
            for st in cycle.states:
                whence = cycle.sources(x, st)
                if st.id in path and st.id not in reached and (whence is None or reached & set(whence)):
                    reached.add(st.id)
                    grew = True
        if lost := [p for p in path if p not in reached]:
            gone = cycle.state(lost[0])
            empty = gone is not None and cycle.sources(x, gone) == ()
            why = "le from du board, réduit au chemin, est vide : donnez-lui un from dans le type" if empty else "rien n'y mène"
            raise self.bad(f"{at}.states", f"{lost[0]} est inatteignable depuis {born}, où naît une {self.noun} « {x.label} » : {why}")
        return x

    def kind(self, k: dict[str, Any], at: str) -> JournalKind:
        self.keys(k, at, {"id", "label", "by", "answers"})
        id = self.word(k.get("id"), f"{at}.id")
        if id in CORE_KINDS:
            raise self.bad(f"{at}.id", f"{id} est un genre du core ({', '.join(CORE_KINDS)}) : choisissez-en un autre")
        by = k.get("by", "")
        if by not in ("", DIRECTOR_ONLY, SESSION_ONLY):
            raise self.bad(f"{at}.by", f"director, session, ou rien (l'un et l'autre), pas {by!r}")
        answers = self.word(k["answers"], f"{at}.answers") if "answers" in k else ""
        return JournalKind(id, self.label(k.get("label"), id, f"{at}.label"), by, answers)

    def answering(self, journal: tuple[JournalKind, ...], at: str) -> None:
        """What a kind answers is a kind of its own type (a core kind waits for nothing, and a kind never answers itself)."""
        for i, k in enumerate(journal):
            where = f"{at}[{i}].answers"
            if not k.answers:
                continue
            if k.answers in CORE_KINDS:
                raise self.bad(where, f"{k.answers} est un genre du core, qui n'attend aucune réponse")
            if k.answers == k.id:
                raise self.bad(where, f"{k.id} ne peut pas se répondre à lui-même")
            if k.answers not in {x.id for x in journal}:
                raise self.bad(where, f"{k.answers!r} n'est pas un genre de ce type de {self.noun} ([[{self.types_at}.journal]])")

    def state(self, s: dict[str, Any], at: str) -> State:
        known = {"id", "label", "from", "when", "start", "end"}
        self.keys(s, at, known if self.lane else {*known, "fold", "master", "master_after", "demandable"})
        id = s["id"]
        sources = None
        if "from" in s:
            sources = tuple(self.ref(x, f"{at}.from", self.state_ids, "un état du board") for x in self.items(s["from"], f"{at}.from"))
        when = self.when(s["when"], f"{at}.when") if "when" in s else ()
        demandable = self.demandable(s["demandable"], f"{at}.demandable") if "demandable" in s else ()
        if demandable and not any(isinstance(c, Demanded) for c in when):  # what may be demanded of a state is applied there
            when = (*when, Demanded())
        end = s.get("end", "")
        if "end" in s and end not in OUTCOMES:
            raise self.bad(f"{at}.end", f'comment une {self.noun} y finit : "success" ou "failure", pas {end!r}')
        master = self.post(s["master"], f"{at}.master", STAGE_MASTER) if "master" in s else None
        after = self.minutes(s["master_after"], f"{at}.master_after") if "master_after" in s else 0
        if after and not master:
            raise self.bad(f"{at}.master_after", "un délai n'a de sens qu'avec un stage master : ajoutez master = \"<agent>\"")
        return State(
            id, self.label(s.get("label"), id, f"{at}.label"), sources, when, str(end), self.flag(s, "fold", at), master, after, demandable
        )

    def demandable(self, value: Any, at: str) -> tuple[str, ...]:
        """The artifact types a state may be demanded: each one declared by a card type, once; a state with none is asked nothing."""
        what = "un type d'artefact d'un type de carte ([[types.artifacts]])"
        found = tuple(self.ref(x, at, self.artifact_ids, what) for x in self.items(value, at))
        if not found:
            raise self.bad(at, "au moins un type d'artefact (sans demandable, l'état ne se laisse rien demander)")
        self.unique(list(found), at)
        return found

    def minutes(self, value: Any, at: str) -> int:
        """A duration written `30m`, `2h` or `1d`, in minutes: one minute to a week."""
        found = EVERY.fullmatch(value) if isinstance(value, str) else None
        minutes = int(found[1]) * EVERY_UNIT[found[2]] if found else 0
        if not 1 <= minutes <= EVERY_MAX:
            raise self.bad(at, f'une durée de 1m à 7d ("30m", "2h", "1d"), pas {value!r}')
        return minutes

    def when(self, value: Any, at: str) -> tuple[Condition, ...]:
        """A condition, or a list of them (all of them)."""
        if not isinstance(value, list):
            return (self.condition(value, at),)
        if not value:
            raise self.bad(at, "au moins une condition")
        return tuple(self.condition(c, f"{at}[{i}]") for i, c in enumerate(value))

    def condition(self, value: Any, at: str) -> Condition:
        c = self.table(value, at)
        lane = {"cards", "lanes"} & c.keys()
        if len(c) != 1 or not ({"artifact", "decision", "demanded"} & c.keys() or lane):
            more = " ou { cards = [...] } ou { lanes = [...] }" if self.lane else " ou { demanded = true }"
            raise self.bad(at, f'une condition est {{ artifact = "<type>" }} ou {{ decision = "<id>" }}{more}')
        if "demanded" in c:
            if self.lane:
                raise self.bad(f"{at}.demanded", "n'existe que pour une carte : [[states]]")
            if c["demanded"] is not True:
                raise self.bad(f"{at}.demanded", "true : les artefacts demandés pour entrer dans cet état")
            return Demanded()
        if lane and not self.lane:
            raise self.bad(f"{at}.{next(iter(lane))}", "n'existe que pour une lane : [[lanes.states]]")
        if "cards" in c:
            return AllCards(self.named(c["cards"], f"{at}.cards", self.card_states, "un état des cartes du board ([[states]])"))
        if "lanes" in c:
            return AllLanes(self.named(c["lanes"], f"{at}.lanes", self.state_ids, "un état de lane ([[lanes.states]])"))
        if "artifact" in c:
            what = f"un type d'artefact d'un type de {self.noun} ([[{self.types_at}.artifacts]])"
            return Deposited(
                self.not_optional(self.ref(c["artifact"], f"{at}.artifact", self.artifact_ids, what), f"{at}.artifact", self.optional_ids)
            )
        what = f"une décision d'un type de {self.noun} ([[{self.types_at}.decisions]])"
        return Decided(self.ref(c["decision"], f"{at}.decision", self.decision_ids, what))

    def named(self, value: Any, at: str, known: set[str], what: str) -> tuple[str, ...]:
        """A state or a non-empty list of them, each one of `known`."""
        found = tuple(self.ref(x, at, known, what) for x in (value if isinstance(value, list) else [value]))
        if not found:
            raise self.bad(at, f"au moins un état : {what}")
        return found

    def decision(self, x: dict[str, Any], at: str, artifacts: set[str], optional: set[str]) -> Decision:
        self.keys(x, at, {"id", "label", "on", "by", "options"})
        id = self.word(x.get("id"), f"{at}.id")
        on = tuple(
            self.not_optional(
                self.ref(a, f"{at}.on", artifacts, f"un type d'artefact de ce type de {self.noun} ([[{self.types_at}.artifacts]])"),
                f"{at}.on",
                optional,
            )
            for a in self.items(x.get("on", []), f"{at}.on")
        )
        if "by" in x:  # the former form: a decision is always the Director's now (ADR 0065, D6)
            if x["by"] not in ("", DIRECTOR_ONLY):
                raise self.bad(f"{at}.by", "une décision est toujours prise par le Directeur : retirez by")
            self.decided_by.append(f"{at}.by")
        raw = self.tables(x.get("options", []), f"{at}.options")
        options = tuple(self.option(o, f"{at}.options[{i}]") for i, o in enumerate(raw))
        self.unique([o.id for o in options], f"{at}.options")
        if not any(o.green for o in options):
            raise self.bad(f"{at}.options", "au moins une option verte (green = true)")
        return Decision(id, self.label(x.get("label"), id, f"{at}.label"), options, on)

    def option(self, o: dict[str, Any], at: str) -> Option:
        self.keys(o, at, {"id", "label", "green", "note"})
        id = self.word(o.get("id"), f"{at}.id")
        return Option(id, self.label(o.get("label"), id, f"{at}.label"), self.flag(o, "green", at), self.flag(o, "note", at))

    def post(self, value: Any, at: str, function: str) -> Post:
        """A post of this function (ADR 0042, D3): an agent, a list of agents (equal weights), or a table of agents and their weights;
        or, to say its threshold (D6), its long form, a table of its `agents` (any of the three) and its `threshold`."""
        if isinstance(value, dict) and ("agents" in value or "threshold" in value):
            if not isinstance(value.get("agents"), (str, list, dict)):
                raise self.bad(at, "la forme longue d'un poste nomme ses agents : { agents = <un poste>, threshold = <en %> }")
            self.keys(value, at, {"agents", "threshold"})
            threshold = value.get("threshold", 0)
            if "threshold" in value and (not isinstance(threshold, int) or isinstance(threshold, bool) or not 1 <= threshold <= 100):
                raise self.bad(
                    f"{at}.threshold", f"une part de la fenêtre de contexte, en pour cent, un entier de 1 à 100, pas {threshold!r}"
                )
            return replace(self.post(value["agents"], f"{at}.agents", function), threshold=threshold)
        if isinstance(value, str):
            return Post(function, ((self.agent_named(value, at), 1),))
        if isinstance(value, list) and value:
            ids = [self.agent_named(a, f"{at}[{i}]") for i, a in enumerate(value)]
            self.unique(ids, at)
            return Post(function, tuple((a, 1) for a in ids))
        if isinstance(value, dict) and value:
            for id, w in value.items():
                self.agent_named(id, f"{at}.{id}")
                if not isinstance(w, int) or isinstance(w, bool) or not 1 <= w <= WEIGHT_MAX:
                    raise self.bad(f"{at}.{id}", f"le poids d'un agent, un entier de 1 à {WEIGHT_MAX}, pas {w!r}")
            return Post(function, tuple(value.items()))
        raise self.bad(at, 'un poste prend un agent ("<id>"), une liste d\'agents, ou des agents et leurs poids ({ <id> = 2, <id> = 1 })')

    def agent_named(self, value: Any, at: str) -> str:
        """An agent named: its id."""
        if not isinstance(value, str) or not ROLE.fullmatch(value):
            raise self.bad(at, f"le nom d'un agent, un mot en minuscules, pas {value!r}")
        return value

    def agents(self, value: Any) -> tuple[tuple[str, dict[str, Any]], ...]:
        """The agents' tables, each under an agent's name: what they say is the Agent brick's grammar (`rules.declared`)."""
        table = self.table(value, "agents")
        for id, r in table.items():
            self.agent_named(id, f"agents.{id}")
            self.table(r, f"agents.{id}")
        return tuple(table.items())

    def activity(self, value: Any) -> Activity:
        a = self.table(value, "activity")
        self.keys(a, "activity", {"first", "late"})
        first = a.get("first", AWAITS)
        if first not in (AWAITS, FAILED):
            raise self.bad("activity.first", f"{AWAITS} ou {FAILED}, pas {first!r}")
        late = a.get("late", 0)
        if "late" in a and (not isinstance(late, int) or isinstance(late, bool) or not 1 <= late <= LATE_MAX):
            raise self.bad("activity.late", f"des minutes, de 1 à {LATE_MAX} (une semaine), pas {late!r}")
        return Activity(first, late)

    def watch(self, value: Any) -> Watch:
        """The board's watch (ADR 0046): its task masters' post and its threshold, both required, and its pool."""
        w = self.table(value, "watch")
        self.keys(w, "watch", {"master", "pool", "stalled"})
        if "master" not in w:
            raise self.bad("watch.master", NAME_AN_AGENT.format(key="master") + ", dans [watch]")
        master = self.post(w["master"], "watch.master", TASK_MASTER)
        if "stalled" not in w:
            raise self.bad("watch.stalled", 'depuis combien de temps une carte arrêtée est signalée : stalled = "30m" (de 1m à 7d)')
        stalled = self.minutes(w["stalled"], "watch.stalled")
        pool = w.get("pool", WATCH_POOL)
        if not isinstance(pool, int) or isinstance(pool, bool) or not 1 <= pool <= POOL_MAX:
            raise self.bad("watch.pool", f"le nombre de cartes d'un task master, un entier de 1 à {POOL_MAX}, pas {pool!r}")
        return Watch(master, stalled, pool)

    def tests(self, value: Any) -> tuple[TestStep, ...]:
        raw = self.tables(value, "test")
        if len(raw) > TEST_STEPS_MAX:
            raise self.bad("test", f"{TEST_STEPS_MAX} étapes de test au plus, pas {len(raw)}")
        found = tuple(self.test_step(x, f"test[{i}]") for i, x in enumerate(raw))
        self.unique([s.id for s in found], "test")
        return found

    def test_step(self, x: dict[str, Any], at: str) -> TestStep:
        self.keys(x, at, {"id", "run", "cwd", "heavy"})
        id = self.word(x.get("id"), f"{at}.id")
        text = self.text(x.get("run"), f"{at}.run", required=True)
        try:
            lexer = shlex.shlex(text, posix=True, punctuation_chars=True)  # `make;` is `make` and `;`: an operator is a word of its own
            lexer.whitespace_split = True
            argv = tuple(lexer)
        except ValueError as e:
            raise self.bad(f"{at}.run", f"la commande ne se découpe pas ({e}) : des guillemets mal fermés ?") from None
        if operators := sorted(set(argv) & SHELL_OPERATORS):
            raise self.bad(
                f"{at}.run",
                f"une étape se lance sans shell : « {operators[0]} » n'y a pas de sens ; un script, ou sh -c '…', ou une étape de plus",
            )
        if argv[:2] == ("debussy", "run"):
            raise self.bad(f"{at}.run", "une étape lourde se met en file d'elle-même : heavy = true, pas debussy run")
        return TestStep(id, argv, self.directory(x.get("cwd", ""), f"{at}.cwd"), self.flag(x, "heavy", at))

    def directory(self, value: Any, at: str) -> str:
        """A folder of the repository, relative to its root and never above it: normalised, empty for the root itself."""
        text = self.text(value, at)
        if text.startswith("/") or ".." in text.split("/"):
            raise self.bad(at, f"un dossier du dépôt, relatif à sa racine et jamais au-dessus, pas {text!r}")
        normal = posixpath.normpath(text) if text else ""
        return "" if normal == "." else normal

    def routines(self, value: Any, cards: Cycle) -> tuple[Routine, ...]:
        raw = self.tables(value, "routines")
        if raw and not cards.types:
            raise self.bad(
                "routines", "un board qui déclare des routines déclare au moins un type de carte ([[types]]) : sans type, aucune ne s'ouvre"
            )
        found = tuple(self.routine(x, f"routines[{i}]", {t.id for t in cards.types}) for i, x in enumerate(raw))
        self.unique([r.id for r in found], "routines")
        return found

    def routine(self, x: dict[str, Any], at: str, types: set[str]) -> Routine:
        self.keys(x, at, {"id", "label", "every", "type", "title", "brief", "when"})
        id = self.word(x.get("id"), f"{at}.id")
        minutes = self.minutes(x.get("every"), f"{at}.every")
        type = self.ref(x["type"], f"{at}.type", types, "un type de carte du board ([[types]])") if "type" in x else ""
        when = self.table(x.get("when", {}), f"{at}.when")
        self.keys(when, f"{at}.when", {"quota", "places"})
        quota = self.among(when["quota"], f"{at}.when.quota", ROUTINE_QUOTAS, "un niveau du quota") if "quota" in when else ""
        places = when.get("places", 0)
        if "places" in when and (not isinstance(places, int) or isinstance(places, bool) or not 1 <= places <= CAPACITY_MAX):
            raise self.bad(f"{at}.when.places", f"un nombre de places, de 1 à {CAPACITY_MAX}, pas {places!r}")
        return Routine(
            id,
            self.label(x.get("label"), id, f"{at}.label"),
            minutes,
            self.text(x.get("title"), f"{at}.title", required=True),
            type,
            self.text(x.get("brief", ""), f"{at}.brief", one_line=False),
            quota,
            places,
        )

    def presets(self, value: Any, cards: Cycle) -> tuple[Preset, ...]:
        found = tuple(self.preset(x, f"presets[{i}]", cards) for i, x in enumerate(self.tables(value, "presets")))
        self.unique([p.id for p in found], "presets")
        return found

    def preset(self, x: dict[str, Any], at: str, cards: Cycle) -> Preset:
        self.keys(x, at, {"id", "label", "capacity", "states", "paused"})
        id = self.word(x.get("id"), f"{at}.id")
        known = {s.id for s in cards.states}
        capacity = self.capacity(x["capacity"], f"{at}.capacity") if "capacity" in x else None
        states = tuple(
            (self.ref(s, f"{at}.states", known, "un état du board"), self.capacity(n, f"{at}.states.{s}"))
            for s, n in self.table(x.get("states", {}), f"{at}.states").items()
        )
        paused = None
        if "paused" in x:
            held = self.table(x["paused"], f"{at}.paused")
            self.keys(held, f"{at}.paused", {"states"})
            working = {s.id for s in cards.states if not s.end}
            paused = tuple(
                self.ref(s, f"{at}.paused.states", working, "un état où l'on travaille : un état final n'a pas de pause")
                for s in self.items(held.get("states", []), f"{at}.paused.states")
            )
        return Preset(id, self.label(x.get("label"), id, f"{at}.label"), capacity, states, paused)

    def capacity(self, value: Any, at: str) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= CAPACITY_MAX:
            raise self.bad(at, f"une capacité, de 0 à {CAPACITY_MAX} (0 : sans limite), pas {value!r}")
        return value

    def columns(self, value: Any, states: tuple[State, ...]) -> tuple[Column, ...]:
        if value is None:
            return tuple(Column(s.id, s.label, (s.id,)) for s in states)
        cols: list[Column] = []
        seen: dict[str, str] = {}
        for i, c in enumerate(self.tables(value, "columns")):
            at = f"columns[{i}]"
            self.keys(c, at, {"id", "label", "states"})
            id = self.word(c.get("id"), f"{at}.id")
            held = tuple(
                self.ref(x, f"{at}.states", self.state_ids, "un état du board") for x in self.items(c.get("states"), f"{at}.states")
            )
            for x in held:
                if x in seen:
                    raise self.bad(f"{at}.states", f"{x} est déjà dans la colonne {seen[x]}")
                seen[x] = id
            cols.append(Column(id, self.label(c.get("label"), id, f"{at}.label"), held))
        self.unique([c.id for c in cols], "columns")
        if missing := [s.id for s in states if s.id not in seen]:
            raise self.bad("columns", f"chaque état est dans une colonne : {', '.join(missing)} n'est dans aucune")
        return tuple(cols)

    def artifact(self, a: dict[str, Any], at: str) -> ArtifactType:
        self.keys(a, at, {"id", "label", "group", "form", "optional", "interactive", "description", "axes", "default", "skill"})
        id = self.word(a.get("id"), f"{at}.id")
        group = self.label(a["group"], "", f"{at}.group") if "group" in a else ""
        form = a.get("form", "file")
        if form not in FORMS:
            raise self.bad(f"{at}.form", f"{' ou '.join(FORMS)}, pas {form!r}")
        interactive = a.get("interactive", "always" if form == "questionnaire" else "never")
        if interactive not in INTERACTIVES:
            raise self.bad(f"{at}.interactive", f"{', '.join(INTERACTIVES[:-1])} ou {INTERACTIVES[-1]}, pas {interactive!r}")
        description = self.text(a.get("description", ""), f"{at}.description", one_line=False)
        if len(description) > DESCRIPTION_MAX:
            raise self.bad(f"{at}.description", f"{DESCRIPTION_MAX} caractères au plus")
        axes = self.axes(a["axes"], f"{at}.axes") if "axes" in a else ()
        if axes and form != "captures":
            raise self.bad(f"{at}.axes", "des axes ne se déclarent que sur un artefact de forme captures")
        default = self.default(a["default"], axes, f"{at}.default") if "default" in a else ()
        return ArtifactType(
            id,
            self.label(a.get("label"), id, f"{at}.label"),
            group,
            form,
            self.flag(a, "optional", at),
            interactive,
            description=description,
            axes=axes,
            default=default,
            skill=self.word(a["skill"], f"{at}.skill") if "skill" in a else "",
        )

    def default(self, value: Any, axes: tuple[tuple[str, tuple[str, ...]], ...], at: str) -> tuple[tuple[str, str], ...]:
        """The config of reference of captures: a value of a declared axis, for some axes or all (the others take their first value)."""
        known = dict(axes)
        given = []
        for name, v in self.table(value, at).items():
            if name not in known:
                raise self.bad(f"{at}.{name}", f"{name!r} n'est pas un axe déclaré dans axes")
            if v not in known[name]:
                raise self.bad(f"{at}.{name}", f"{v!r} n'est pas une valeur de l'axe {name} ({', '.join(known[name])})")
            given.append((name, v))
        return tuple(given)

    def axes(self, value: Any, at: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
        """The axes of captures: a table, an axis (a word) a list of its values (words, unique), a few axes, a few values."""
        table = self.table(value, at)
        if len(table) > AXES_MAX:
            raise self.bad(at, f"{AXES_MAX} axes au plus")
        axes = []
        for name, values in table.items():
            self.word(name, f"{at}.{name}")
            listed = [self.word(v, f"{at}.{name}") for v in self.items(values, f"{at}.{name}")]
            if not listed or len(listed) > AXIS_VALUES_MAX:
                raise self.bad(f"{at}.{name}", f"de 1 à {AXIS_VALUES_MAX} valeurs")
            self.unique(listed, f"{at}.{name}")
            axes.append((name, tuple(listed)))
        return tuple(axes)

    def not_optional(self, type: str, at: str, optional: set[str]) -> str:
        """A type an entry or a decision asks for: never an optional one, which a card may go without. A decision's `on` is held to the
        types its own card type declares optional; an entry (`when`), which names a type for every card type, to those any type of the
        cycle declares optional: an id optional in one type and not in another is refused there."""
        if type in optional:
            raise self.bad(at, f"un artefact optionnel ne peut pas être exigé : {type!r} est optional = true")
        return type

    # ---- the shapes

    def bad(self, at: str, why: str) -> Exception:
        return invalid("DEFINITION", f"{at} : {why}" if at else why)

    def keys(self, t: dict[str, Any], at: str, known: set[str]) -> None:
        if unknown := sorted(set(t) - known):
            raise self.bad(f"{at}.{unknown[0]}" if at else unknown[0], f"clé inconnue (connues : {', '.join(sorted(known))})")

    def table(self, value: Any, at: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise self.bad(at, "une table est attendue")
        return value

    def tables(self, value: Any, at: str) -> list[dict[str, Any]]:
        if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
            raise self.bad(at, f"une liste de tables est attendue ([[{at}]])")
        return value

    def items(self, value: Any, at: str) -> list[Any]:
        if not isinstance(value, list):
            raise self.bad(at, "une liste est attendue")
        return value

    def text(self, value: Any, at: str, *, required: bool = False, one_line: bool = True) -> str:
        if not isinstance(value, str) or (required and not value.strip()):
            raise self.bad(at, "un texte non vide est attendu" if required else "un texte est attendu")
        if one_line and ("\n" in value or len(value) > LABEL_MAX * 2):
            raise self.bad(at, f"une ligne, {LABEL_MAX * 2} caractères au plus")
        return value.strip()

    def flag(self, t: dict[str, Any], name: str, at: str) -> bool:
        v = t.get(name, False)
        if not isinstance(v, bool):
            raise self.bad(f"{at}.{name}", "true ou false")
        return v

    def label(self, value: Any, default: str, at: str) -> str:
        if value is None:
            return default
        label = self.text(value, at, required=True)
        if len(label) > LABEL_MAX:
            raise self.bad(at, f"{LABEL_MAX} caractères au plus")
        return label

    def among(self, value: Any, at: str, known: tuple[str, ...], what: str) -> str:
        if value not in known:
            raise self.bad(at, f"{what} parmi {', '.join(known)}, pas {value!r}")
        return str(value)

    def word(self, value: Any, at: str) -> str:
        if not isinstance(value, str) or not WORD.fullmatch(value):
            raise self.bad(at, f"un mot est attendu (minuscules, chiffres, _ -, 40 au plus), pas {value!r}")
        return value

    def ref(self, value: Any, at: str, known: set[str], what: str) -> str:
        word = self.word(value, at)
        if word not in known:
            raise self.bad(at, f"{word!r} n'est pas {what}")
        return word

    def unique(self, ids: list[str], at: str) -> None:
        if twice := sorted({x for x in ids if ids.count(x) > 1}):
            raise self.bad(at, f"{twice[0]} est déclaré deux fois")
