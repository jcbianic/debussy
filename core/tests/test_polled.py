"""What the console polls is cheap (AGENTS.md): a read it does again and again touches no file, starts no process and calls none of the
World's adapters (the runner, the boards' files, GitHub, the machine). The reads are the console's own: every route a polling
composable reaches (`usePolledRead`, `usePolling`) is read from its source, so a new one is held the day it is written, and each is asked
of the gateway once warm, inside `touching()` (core/conftest.py). Those that touch something today are named, with why: the lists only
shrink. A read of files the gateway's mark stamps (`MARKED`) is read again when the mark moves, as a read of the ledger (ADR 0087,
amended); one that touches what nothing stamps (`TOUCHING`) keeps its period.

A read a page asks ahead (`…Reads`, its meta's `reads`) is held as a polled one: asked of whoever rests a pointer on a link, it must cost
as little, and its answer is drawn, not asked again, while the mark does not move. One that says `outside: true` is asked only once the
reader goes there.

The gateway gives an answer again while the mark stands (`kept.KEPT`, ADR 0126): the reads it does so for are these ones, and each looks at
nothing that the mark does not; those left out say why (`ANEW`), and a page's render alone is given a former answer of some of them (`AGO`)."""

from __future__ import annotations

import contextlib
import functools
import os
import re
import subprocess
from collections.abc import Collection, Iterator
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from fastapi.testclient import TestClient

from conftest import BOARD, TOML, git, touching, write_agent
from debussy.agent import AssignmentTell, Birth
from debussy.board import SetLot
from debussy.build import build, init_ledger
from debussy.card import NewCard
from debussy.kernel import director as door
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell
from debussy_gateway.app import create_app
from debussy_gateway.kept import AGE, AGO, ALSO, FRESH, KEPT, LIVE

CONSOLE = Path(__file__).resolve().parents[1] / "console"

Read = tuple[str, str]  # its `use…Api`, and the method of it that asks


class Once(NamedTuple):
    """A read written once: what it asks, whether it says `outside: true`, and those of its arguments its key does not say."""

    asks: set[Read]
    outside: bool
    unsaid: list[str]


Written = dict[Read, Once]  # by its `…Reads` and its name

# The polled reads that touch the outside today, and why: a debt to pay, or a read made for it. A read listed that no longer touches
# anything leaves the list.
TOUCHING = {
    "/sessions/{}/trace": "what its runs did, read from their streams: the console reads it only while a run goes",
    "/host": "the machine read now (ADR 0019): /proc, every 10 s",
    "/queue/jobs/{}/output": "what a job wrote, read from its file by its end, bounded to 1 MiB: every 2 s while the pane is open on a running job, else when the job is chosen or its state changes",
    "/cards/{}/servers/{}": "l'état d'un serveur : son fichier lu, son processus et son port sondés, et ce que git dit du dossier ; toutes les 2 s tant qu'il démarre, toutes les 15 s tant qu'il tourne",
    "/cards/{}/delegations": "le dernier pas de chaque délégation en run, lu de son flux (reparsé seulement s'il a bougé) : toutes les 2 s tant qu'une délégation de la carte travaille, jamais au repos",
    "/agents/{}/instructions": "the agent's file read, and what git says of it (clean or not, its last commit): every 2 s while the Instance Steward commits it, then no more",
    "/cards/board/{}/clone": "the shape of a board's clone: git read from its refs, without a fetch, 2 + D processes (D: the branches drawn, at most 16): every 60 s while the page is shown",
    "/cards/board/{}/releases": "the first tag of each delivered card: GitHub's merged pull requests (one `gh pr list`) and the clone's tags (a process a tag), read on demand once the lens opens, then every 5 minutes while it stays open",
    "/runners": "each runner's last beat, read from its small file under <runtime>/runners (a beat is kept in a file and moves no mark: ADR 0106): every 10 s while the Observabilité page is shown",
    "/instance/repository": "the instance's folder read by git, no fetch and no lock (one status, a log when behind): every 60 s while a page is shown",
    "/account": "the account of a provider, whose CLI is a process (`claude auth status`): read every 3 s, 2 minutes at most, only while a Claude Code sign-in adopted from the machine is waited for and the tab is shown",
}

# The polled reads of files the gateway's mark stamps (`Keeper.stamp`, held by the test below it): read again when the mark moves, not on
# a period, and why; what a read touches that the stamp does not hold is read again at the latest every 30 s (ADR 0087, D3).
MARKED = {
    "/boards": "the boards' folder (`unloaded`, its entries stamped), its teams' agents and their names: `agents/` (its entries), `cast.toml` and the personas (`Personas.stamp`), stamped; `library.toml`, `debussy.toml` (root files, stamped)",
    "/instance/upkeep": "the root's files (`debussy.toml`, `library.toml`, `cast.toml`, `mcp.toml`), `agents/`, the personas, the restart's and the update's files, the pause, the draft's worktree (its refs and its base's), all stamped; not stamped, read again within 30 s (2 s before): what the gateway's loops keep in memory (the last update check, the repository's watch), the library's copies under <runtime> the personas and avatars are compared to (moved by their update), the draft's files written and not yet committed (a gesture under way)",
    "/agents/{}": "the agent's file, the boards' that give it a post, its name and its persona (`agents/`, its entries), stamped; not stamped, read again each time its page is entered (nothing polls it): the skills the instance keeps, and whether each harness can launch",
    "/instance/setup": "the boards' folder, `agents/`, the cast and the personas, `library.toml` and `debussy.toml`, all stamped: which of them the instance has",
    "/instance/draft": "the draft's two files under <runtime> and its gestures, a git log of its worktree only once the mark moved (its HEAD, its branch's ref and the remote's default branch, `pending`'s base, stamped by the module Git)",
}

# The shell's own reads, of no layer's api. A journal's first page and its digest are read once a page, but a page reloaded asks them again.
SHELL = {"/limits", "/journal", "/journal/digest"}

# What a route is asked with, or it answers nothing, or refuses.
QUERY = {
    "/cards/of-boards": "?board={board}",
    "/journal": "?scope=board:{board}",
    "/assignments/calls": "?day=2026-01-01",
    "/journal/digest": "?scope=board:{board}",
}

# Those of them whose read touches something only when the instance keeps a draft, or a delegation of a card works: the world of the test below has none.
ARMED = {"/instance/draft", "/cards/{}/delegations"}

# The polled reads the gateway answers anew each time: `kept.KEPT` holds every other one, but those `TOUCHING` (ADR 0126). Why: what each says
# that the mark does not, which an answer given again would say late to whoever opens its page.
ANEW = {
    "/agents": "the skills the instance keeps",
    "/agents/{}": "the skills the instance keeps, and whether each harness can launch",
    "/agents/{}/costs": "whether a file of the agent stands in the former folder `roles/`, which the mark does not stamp",
    "/boards/{}": "whether the folder of a clone is there: it is wherever a person designates it, and whoever makes it tells no one",
    "/instance/update": "the last update check, which the gateway's loop keeps in memory",
    "/instance/upkeep": "the last update check and the repository's watch, kept in memory by the gateway's loops, and the library's copies",
    "/queue/jobs": "why a job waits when the machine is loaded: the machine as the pass last read it, kept in memory",
}


def _call(text: str, at: int) -> str:
    """The arguments of the call whose `(` is at `at`, its parentheses balanced."""
    depth = 0
    for i in range(at, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if depth == 0:
            return text[at + 1 : i]
    raise ValueError(f"unbalanced call at {at}")


def api_routes(sources: dict[str, str]) -> dict[str, dict[str, str]]:
    """The GET routes of each `use…Api` composable, by its method: {"useBoardsApi": {"detail": "/boards/{}"}}."""
    routes: dict[str, dict[str, str]] = {}
    for name, text in sources.items():
        helpers = dict(re.findall(r"^const (\w+) = \([^)]*\) => `([^`]*)`;$", text, re.M))
        routes[name] = {}
        for method, rest in re.findall(r"^  (\w+): \([^)]*\) =>\s*gateway(?:<.*?>)?\((.*)$", text, re.M):
            if "method:" in rest:
                continue
            for helper, template in helpers.items():  # `${at(id)}` inside a template, `at(id)` alone
                rest = re.sub(rf"\$\{{{helper}\([^)]*\)\}}", template, rest)
                rest = re.sub(rf"^\s*{helper}\([^)]*\)", f"`{template}`", rest)
            path = re.match(r"""["`]([^"`]*)["`]""", rest.strip())
            if path:
                routes[name][method] = re.sub(r"\$\{[^}]*\}", "{}", path.group(1)).removeprefix("/api")
    return routes


def written_reads(text: str) -> Written:
    """The reads a file writes once (`export const boardReads = (api = useBoardsApi()) => ({ detail: … })`), for the composable that holds
    each and the page that asks it ahead."""
    written: Written = {}
    for reads, api, body in re.findall(r"^export const (\w+Reads) = \(api = (use\w+Api)\(\)\) => \(\{$(.*?)^\}\);$", text, re.M | re.S):
        for name, args, key, read in re.findall(r"^  (\w+): \((.*?)\) => \(\{\s*key: (.*?),\s*fetch: (.*?)(?=^  \S|\Z)", body, re.M | re.S):
            asks = {(api, m) for m in re.findall(r"\bapi\.(\w+)\(", read)}
            unsaid = [a for a in re.findall(r"(\w+)(?:\??:| =) ", args) if not re.search(rf"\b{a}\b", key)]
            written[reads, name] = Once(asks, "outside: true" in read, unsaid)
    return written


def _names(text: str) -> set[str]:
    """The names a text uses. What a string says is none, but what a template puts in it (`${id}`; one that holds another is taken whole);
    nor is what it asks of another (`api.quota`), but a `refresh`."""

    def put(template: re.Match[str]) -> str:
        said = template.group(1)
        return " ".join(re.findall(r"\$\{([^}]*)\}", said)) if said.count("${") == said.count("}") else template.group(0)

    code = re.sub(r"`([^`]*)`", put, re.sub(r'"[^"\n]*"', "", text))
    return set(re.findall(r"(?<![\w)\]?!]\.)\b\w+\b|\brefresh\b", code))


def _calls(text: str, composables: str) -> list[str]:
    """The arguments of each call of these composables, whatever it says of what it reads (`useRead<Page | null>(`)."""
    return [_call(text, m.end() - 1) for m in re.finditer(rf"\b(?:{composables})(?:<[^()]*?>)?\(", text)]


def polled_reads(text: str, written: Written, composables: str = "usePolledRead|usePolling") -> list[tuple[str, set[Read]]]:
    """Each polled read of a file (`usePolledRead`, `usePolling`): its call, and what it asks again and again, through the functions of the
    file it names, the `useRead` a `refresh` reads again, and the reads written once."""
    made = dict(re.findall(r"const (\w+) = (use\w+Api|\w+Reads)\(", text))
    reads = []
    for call in _calls(text, composables):
        reach, expanded = [call], set[str]()
        while names := _names(" ".join(reach)) - expanded:
            expanded |= names
            if "refresh" in names:
                reach += _calls(text, "useRead")
            for name in names:
                found = re.search(rf"^\s*(?:async )?function {name}\(.*?^\s*\}}$", text, re.M | re.S) or re.search(
                    rf"^\s*const {name} = .*$", text, re.M
                )
                if found:
                    reach.append(found.group(0))
        asked: set[Read] = set()
        # `api.detail(`, `reads.detail(`, `boardReads(api).detail(`
        for o, m in re.findall(r"\b(\w+)(?:\(\w*\))?\.(\w+)\(", " ".join(reach)):
            read = made.get(o, o), m
            asked |= written[read].asks if read in written else {read} if o in made else set()
        reads.append((call, asked))
    return reads


@functools.cache
def console_files() -> dict[str, str]:
    """The sources of the console's layers, each by its path, read once for a worker."""
    layers = CONSOLE / "layers"
    files = [f for f in [*layers.rglob("*.ts"), *layers.rglob("*.vue")] if ".test." not in f.name and "node_modules" not in f.parts]
    return {f.relative_to(CONSOLE).as_posix(): f.read_text() for f in files}


@functools.cache
def console_routes() -> dict[str, dict[str, str]]:
    return api_routes({Path(f).stem: text for f, text in console_files().items() if re.search(r"/app/composables/use\w+Api\.ts$", f)})


@functools.cache
def console_written() -> Written:
    written: Written = {}
    for f, text in console_files().items():
        if re.search(r"/app/composables/\w+Reads\.ts$", f):
            read = written_reads(text)
            assert read and len(read) == len(re.findall(r"^  \w+: ", text, re.M)), f"{f}: a read is not of the form this guard reads"
            written |= read
    return written


def routes_of(asked: Collection[Read]) -> frozenset[str]:
    """The routes these reads ask; one whose route cannot be read in the console's source fails."""
    routes = console_routes()
    unread = sorted(f"{api}.{method}" for api, method in asked if method not in routes.get(api, {}))
    assert not unread, f"polled, or asked ahead, but no GET route read for: {unread}"
    return frozenset(routes[api][method] for api, method in asked)


@functools.cache
def console_reads() -> tuple[tuple[str, str, frozenset[str]], ...]:
    """Each polled read of the console's layers: its file, its call, the routes it reads again and again."""
    written = console_written()
    return tuple((f, call, routes_of(asked)) for f, text in console_files().items() for call, asked in polled_reads(text, written))


def polled_routes() -> set[str]:
    """Every route the console reads again and again, or ahead of a reader who has only pointed at a link."""
    ahead = {read for once in console_written().values() if not once.outside for read in once.asks}
    return set().union(routes_of(ahead), *(routes for *_, routes in console_reads())) | SHELL


def test_what_the_console_polls_touches_nothing_outside_the_ledger(world, demo, demo_folder, tmp_path):
    world.remote("acme/b")  # the board's repository, cloned: the clone's shape is read from it
    world.define(  # its cards have an handler: a card's tree is read from it
        "b",
        '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[states]]\nid = "doing"\n[[types]]\nid = "card"\nhandler = "card-handler"\n'
        '[[types.artifacts]]\nid = "app"\nform = "server"\nrecipe = "serve"\n'  # a card's server: its state is read from a file, a process and a port
        '[[repositories]]\nid = "app"\nrepository = "acme/b"\ndefault = true\n[[recipes]]\nid = "serve"\nrun = "true"\n'
        '[lots]\nsteward = "card-handler"\n',  # a lot's conversations: the post's agent is read
    )
    world.boards.lots.set("b", SetLot(name="1.0"))
    world.clone("b")
    subprocess.run(
        ["git", "init", "-q", str(demo_folder)], check=True
    )  # the instance's folder is a repository: its position is read by git
    subprocess.run(
        ["git", "-C", str(demo_folder), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"], check=True
    )
    world.with_servers(tmp_path / "servers")
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    agent = world.folder.parent / "agents" / "card-handler.toml"
    write_agent(agent.parent, "card-handler", "", persona='name = "Mozart"\n')  # a persona to read: the label of its sessions
    old = agent.stat().st_mtime - 60  # settled: a file changed a moment ago is read again, by design (agent/folder.py)
    os.utime(agent, (old, old))
    os.utime(agent.parent, (old, old))
    card = world.cards.create(NewCard(title="Un tableau", board="b"))
    world.assignments.tell(AssignmentTell(name="talk-1", text="salut", birth=Birth(role="card-handler", owner="director", thread="talk")))
    session = world.sessions.tell(Tell(name="s", text="salut", start=Start(cwd="/w"))).session
    job = world.queue.submit(["make"], "/w", DIRECTOR)
    ids = {
        "boards": "b",
        "board": "b",
        "cards": str(card.id),
        "sessions": session,
        "jobs": str(job.id),
        "recruits": "card-handler",
        "servers": "app",
        "agents": "card-handler",
        "lots": "1.0",
    }
    polled = polled_routes()
    assert len(polled) >= 15 and {*TOUCHING, *MARKED} <= polled, sorted({*TOUCHING, *MARKED} - polled)
    touched = {}
    for route in sorted(polled):
        url = re.sub(r"/(\w+)/\{\}", lambda m: f"/{m.group(1)}/{ids[m.group(1)]}", route) + QUERY.get(route, "").format(**ids)
        assert demo.get(url).status_code == 200, url  # warm: what a route reads once (its modules, its views) is not counted
        with touching() as t:
            demo.get(url)
        touched[route] = sorted(set(t))
    # Mistral Vibe's quota is polled by the header: the same route, read for another harness, touches nothing either
    assert demo.get("/account/quota", params={"harness": "vibe"}).status_code == 200
    with touching() as t:
        demo.get("/account/quota", params={"harness": "vibe"})
    assert sorted(set(t)) == [], "the quota of Mistral Vibe is read from the ledger alone (no request to Mistral)"
    assert {r: t for r, t in touched.items() if t and r not in TOUCHING and r not in MARKED} == {}
    assert [r for r in [*TOUCHING, *MARKED] if not touched[r] and r not in ARMED] == [], "no longer touches anything: leaves its list"


def test_the_answers_given_again_are_the_polled_reads_whose_all_the_mark_says():
    """A polled read is kept (`kept.KEPT`), or says why it is read anew: one written tomorrow is in one list or the other."""
    polled, kept = polled_routes(), {re.sub(r"\{\w+\}", "{}", path) for path in KEPT}
    assert kept == polled - {*TOUCHING, *ANEW} and {*ANEW} <= polled and {*LIVE} <= KEPT and {*AGO} <= {*TOUCHING, *ANEW}
    assert {*ALSO} == AGO & {*MARKED}, "a reading of theirs begun before the mark moved is no answer to who asks because it did"


def test_a_page_is_drawn_on_no_former_answer_of_what_it_reads_fresh():
    """What a page reads `fresh` (`useRead`) fixes something on its first answer, which a former one, given to its render, would fix on the past."""
    written = console_written()
    reads = [r for text in console_files().values() for r in polled_reads(text, written, "useRead|usePolledRead")]
    fresh = set[str]().union(*(routes_of(asked) for call, asked in reads if re.search(r"\bfresh: true\b", call)))
    assert {re.sub(r"\{\w+\}", "{}", path) for path in FRESH} == fresh & {re.sub(r"\{\w+\}", "{}", path) for path in KEPT}


def test_an_answer_is_kept_for_less_time_than_a_page_at_rest_waits_to_read_again():
    """Or its read, made for what the clock alone says, would be given the answer it comes to replace, and drawn for as long again."""
    quiet = re.search(r"\bLEDGER_QUIET_MS = ([\d_]+)", (CONSOLE / "app" / "utils" / "polling.ts").read_text())
    assert quiet and int(quiet.group(1).replace("_", "")) > AGE * 1000


@contextlib.contextmanager
def looking(monkeypatch: pytest.MonkeyPatch) -> Iterator[set[str]]:
    """The files looked at inside, by `stat` alone too, which `touching` does not say, and the folders listed, each with a `/`."""
    seen, stat, scandir = set[str](), os.stat, os.scandir

    def looks(path: Any, *a: Any, **k: Any) -> os.stat_result:
        seen.add(str(path))
        return stat(path, *a, **k)

    def lists(path: Any = ".") -> Any:
        seen.add(f"{str(path).rstrip('/')}/")
        return scandir(path)

    with monkeypatch.context() as m:
        m.setattr(os, "stat", looks)
        m.setattr(os, "scandir", lists)
        yield seen


def test_what_a_kept_answer_looks_at_the_mark_looks_at_too(tmp_path, monkeypatch):
    """An answer is given again while the mark stands (ADR 0126): each file its read looks at moves the mark, so that it says what a new one
    would. On the bricks as `build` wires them: the names, the folders and the logins are the real ones."""
    root, state = tmp_path / "root", tmp_path / "state"
    (root / "boards").mkdir(parents=True)
    (root / "debussy.toml").write_text(TOML)
    (root / "boards" / "bd00zz.toml").write_text(
        '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\nhandler = "b158ev"\n'
        '[[repositories]]\nid = "app"\nrepository = "acme/b"\ndefault = true\n[lots]\nsteward = "b158ev"\n'
    )
    write_agent(root / "agents", "b158ev", "", persona='name = "Mozart"\n')
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(root), "DEBUSSY_RUNTIME": str(state), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    init_ledger(s)
    d, alice = build(s), director("alice")
    d.boards.sync()
    monkeypatch.setattr(door, "SCRYPT", (2**4, 8, 1))
    s.directors.found("alice", "Alice", "un mot de passe assez long")
    card = d.cards.create(NewCard(title="Un tableau", board="bd00zz"), alice)
    d.boards.lots.set("bd00zz", SetLot(name="1.0"))
    d.assignments.tell(AssignmentTell(name="talk-1", text="salut", birth=Birth(role="b158ev", owner="director", thread="talk")), alice)
    ids = {
        "agents": "b158ev",
        "board": "bd00zz",
        "boards": "bd00zz",
        "lots": "1.0",
        "cards": str(card.id),
        "sessions": d.sessions.list().sessions[0].id,
    }
    urls = {
        path: re.sub(r"/(\w+)/\{\w+\}", lambda m: f"/{m.group(1)}/{ids[m.group(1)]}", path) + QUERY.get(path, "").format(**ids)
        for path in KEPT
    }
    unsaid: dict[str, list[str]] = {}
    with TestClient(create_app(d, sweep_every=0, update_every=0, watch_every=0)) as client:
        assert {path: client.get(url).status_code for path, url in urls.items()} == dict.fromkeys(KEPT, 200)  # warm
        with looking(monkeypatch) as marked:
            d.mark()
        for path, url in urls.items():
            with looking(monkeypatch) as looked:
                client.get(url)
            for p in looked - marked:
                held = f"{Path(p).parent}/" in marked or p.startswith(str(s.ledger))  # a folder it lists, the ledger it reads
                if p.startswith(str(tmp_path)) and not held:
                    unsaid.setdefault(path, []).append(p)
        assert unsaid == {}, "looked at by a kept answer, and not by the mark"

        def naming(name: str) -> set[str]:
            return {path for path, url in urls.items() if name in client.get(url).text}

        named = {name: naming(name) for name in ("Mozart", "Alice")}
        assert {"/cards/of-boards", "/cards/{id}"} <= named["Mozart"] and {"/cards/board/{board}", "/cards/{id}"} <= named["Alice"]
        for file, name, new, told in (
            (root / "personas" / "b158ev.toml", "Mozart", "Salieri", {"/sessions/{key}"}),  # what its run was told stays
            (state / "directors.json", "Alice", "Alicia", set()),
        ):
            file.write_text(file.read_text().replace(name, new))  # it alone moves: the ledger stands where it was
            assert (naming(name), naming(new)) == (told, named[name]), "what the bricks keep between two reads says the name of today"


def test_the_draft_s_read_touches_the_outside_once_the_instance_keeps_a_draft(drafted_repo):
    """`/instance/draft` reads nothing in a world with no draft (`armed: false`), which the test above is: it is read here, armed."""
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
    with TestClient(create_app(r.world.debussy_for(r.settings), sweep_every=0, update_every=0, watch_every=0)) as client:
        assert client.get("/instance/draft").json()["count"] == 1
        with touching() as t:
            client.get("/instance/draft")
    assert sorted(set(t)) != [], "no longer touches anything: leaves MARKED"


def test_what_a_marked_read_reads_moves_the_mark_and_the_reads_themselves_move_nothing(drafted_repo):
    """`MARKED` holds: each file its reads read moves `Debussy.mark`, what the gateway watches (ADR 0087, amended), and reading them again
    and again moves nothing, or each read would wake the next one. The instance is a repository with its draft, as a real one is."""
    r = drafted_repo
    r.world.boards.edit(
        "x", BOARD.format(name="Deux"), Caller(kind="session", ref="s")
    )  # a gesture makes the draft's worktree: a read does not
    d = r.world.debussy_for(r.settings)
    write_agent(r.root / "agents", "x")  # an agent, so that its page can be
    r.world.boards.lots.set("x", SetLot(name="1.0"))
    lot = "/boards/x/lots/1.0/conversations"  # a lot's conversations name the post's agent from the same files
    marked = [*(url.format("x") for url in MARKED), lot]
    with TestClient(create_app(d, sweep_every=0, update_every=0, watch_every=0)) as client:
        assert all(client.get(url).status_code == 200 for url in marked)
        settled = d.mark()
        assert all(client.get(url).status_code == 200 for url in marked)  # what the first made, the next ones leave as it is
        assert d.mark() == settled
        moves = {
            "debussy.toml": lambda: (r.root / "debussy.toml").write_text((r.root / "debussy.toml").read_text() + "# x\n"),
            "a file of the boards' folder": lambda: (r.root / "boards" / "brouillon.toml").write_text(""),
            "an agent's file": lambda: (r.root / "agents" / "ravel.toml").write_text('title = "Ravel"\n'),
            "what an agent's file says": lambda: (r.root / "agents" / "x.toml").write_text('title = "Xenakis"\n'),
            "a persona added": lambda: (
                (r.root / "personas").mkdir() or (r.root / "personas" / "farrenc.toml").write_text('name = "Farrenc"\n')
            ),
            "a cast line": lambda: (r.root / "cast.toml").write_text('ravel = "farrenc"\n'),
            "a persona renamed": lambda: (r.root / "personas" / "farrenc.toml").write_text('name = "Louise"\n'),
            "library.toml": lambda: (r.root / "library.toml").write_text("[[source]]\n"),
            "mcp.toml": lambda: (r.root / "mcp.toml").write_text(""),
            "the pause": lambda: (r.state / "PAUSE").touch(),
            "a Director's name": lambda: (r.state / "directors.json").write_text("{}"),
            "a restart asked": d.runtime.restart,
            "its record": lambda: (r.state / "RESTARTED").write_text("{}"),
            "a gesture in the draft": lambda: git(r.draft, "commit", "-q", "--allow-empty", "-m", "geste"),
            "a fetch that moves the remote's default": lambda: git(
                r.root, "update-ref", "refs/remotes/origin/main", git(r.root, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "x").strip()
            ),
            "a publication asked": lambda: d.instance.ask_publication(DIRECTOR),
            "its outcome": lambda: (r.state / "PUBLISHED").write_text("{}"),
        }
        for what, move in moves.items():
            before = d.mark()
            move()
            assert d.mark() != before, what
        assert client.get("/instance/draft").json()["count"] == 2  # the gesture of the board, and the one of the test


def test_the_polled_reads_are_read_from_the_consoles_source():
    api = """const at = (id: string) => `/api/things/${encodeURIComponent(id)}`;

export const useThingsApi = (gateway = useGateway()) => ({
  list: (q = "") => gateway<Listing>("/api/things", { query: { q } }),
  detail: (id: string) => gateway<Schemas["Detail"]>(at(id)),
  file: (id: string) => gateway<File>(`${at(id)}/file`),
  edit: (id: string, text: string) => gateway<View>(`${at(id)}/file`, { method: "PUT", body: { text } }),
});
"""
    assert api_routes({"useThingsApi": api}) == {"useThingsApi": {"list": "/things", "detail": "/things/{}", "file": "/things/{}/file"}}
    composable = """export function useThings() {
  const api = useThingsApi();
  const asyncData = useRead("things", () => api.list());
  const { refresh } = asyncData;
  const rereadOpen = () => Promise.all(open.map(readOne));
  const readOne = async (id: string) => { one.value = await api.detail(id); };
  usePolling(() => Promise.all([refresh(), rereadOpen()]), { key: "things" });
  const file = usePolledRead<{ lines: string[] } | null>(() => `the-edit-of-${id.value}`, () => api.file(id.value));
  const value = () => api.edit(id.value, "y");
  async function edit() {
    await api.edit(id.value, "x");
  }
}
"""

    def calls(text: str) -> list[set[Read]]:
        return [asked for _, asked in polled_reads(text, {})]

    assert calls(composable) == [{("useThingsApi", "list"), ("useThingsApi", "detail")}, {("useThingsApi", "file")}]
    assert calls(composable.replace("refresh(), ", "")) == [{("useThingsApi", "detail")}, {("useThingsApi", "file")}]


def test_the_reads_written_once_are_read_from_the_consoles_source():
    written = written_reads("""export const thingReads = (api = useThingsApi()) => ({
  list: () => ({ key: "things", fetch: () => api.list() }),
  /** Its file. */
  file: (id: string, page = 1) => ({
    key: `thing-file-${id}`,
    fetch: () => api.file(id, page).then((file) => ({ ...file, id })), outside: true,
  }),
});
""")
    file, listing = ("useThingsApi", "file"), ("useThingsApi", "list")
    assert written == {("thingReads", "list"): ({listing}, False, []), ("thingReads", "file"): ({file}, True, ["page"])}
    text = """const reads = thingReads(api);
const list = usePolledRead(...readOf(() => reads.list()), { ms: 1000 });
const asked = () => thingReads(api).file(id.value);
const file = usePolledRead(() => asked().key, () => asked().fetch(), { outside: true });
const gone = usePolledRead(...readOf(() => reads.gone()));
"""
    assert [calls for _, calls in polled_reads(text, written)] == [{listing}, {file}, {("thingReads", "gone")}], (
        "one that is not written is no route"
    )


def test_the_key_of_a_read_written_once_says_all_that_it_asks():
    """What was asked ahead under a key is drawn by whoever holds it: a page of a list, a search, a version its key left out would be drawn
    for another."""
    unsaid = {".".join(read): once.unsaid for read, once in console_written().items() if once.unsaid}
    assert not unsaid, f"arguments their keys do not say: {unsaid}"


def test_a_polled_read_outside_the_ledger_says_so_and_only_it_does():
    """A read of the ledger, or of the files the gateway's mark stamps (`MARKED`), is read again when the gateway says the mark moved
    (ADR 0087, amended); nothing says another file, a stream or the machine moved: a read of a route `TOUCHING` names keeps its period,
    `outside: true`, and no other read says it. A read written once says it where it is written too, for the page that asks it ahead; one
    that nothing polls may say it of a file nothing stamps."""
    wrong = [
        f"{'.'.join(read)}: {sorted(routes_of(once.asks))}, and does not say it"
        for read, once in console_written().items()
        if not once.outside and routes_of(once.asks) & set(TOUCHING)
    ]
    for f, call, routes in console_reads():
        touching, says = routes & set(TOUCHING), re.search(r"\boutside: true\b", call) is not None
        if bool(touching) != says:
            wrong.append(f"{f}: {sorted(touching) or 'the ledger alone'}, outside: {says}")
    assert not wrong, "\n".join(sorted(wrong))


def test_each_polled_read_keeps_its_own_routes_and_options():
    text = """const api = useThingsApi();
const list = usePolledRead("things", () => api.list(), { ms: 1000 });
const trace = usePolledRead("trace", () => api.trace(id), { outside: true });
"""
    (first, one), (second, two) = polled_reads(text, {})
    assert one == {("useThingsApi", "list")} and "outside" not in first
    assert two == {("useThingsApi", "trace")} and "outside: true" in second


def test_the_load_asked_when_arming_opens_touches_nothing_outside_the_ledger(world, demo):
    """`GET /plan/intakes/{id}/arming` is read once when the arming opens (never polled), and, like a polled read, from the ledger alone."""
    from debussy.plan import NewIdea, PlanChange

    world.define("b", '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\nhandler = "card-handler"\n')
    key = world.plans.create(NewIdea(title="Un tri", brief="x"), DIRECTOR).key
    world.plans.set(key, PlanChange.triaged("ready", board="b", type="card", brief="x"), DIRECTOR)
    url = f"/plan/intakes/{key.split(':')[1]}/arming"
    assert demo.get(url).status_code == 200
    with touching() as t:
        assert demo.get(url).status_code == 200
    assert sorted(set(t)) == []
    assert "/plan/intakes/{}/arming" not in polled_routes()  # and the console does not poll it


def test_every_cut_of_the_plan_touches_nothing_outside_the_ledger(world, demo):
    """The grouped roadmap (by feature, by board) and a feature's view are read again when the ledger moves, like the plan's default cut."""
    from debussy.plan import NewFeature, NewIdea, PlanChange

    world.define("b", '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\nhandler = "card-handler"\n')
    feature = world.plans.create(NewFeature(title="Un tri", destination="x"), DIRECTOR).key
    key = world.plans.create(NewIdea(title="Une idée", brief="x"), DIRECTOR).key
    world.plans.set(key, PlanChange.attached(feature), DIRECTOR)
    for params in ({"rows": "feature"}, {"rows": "board"}, {"scope": feature}):
        assert demo.get("/plan", params=params).status_code == 200
        with touching() as t:
            assert demo.get("/plan", params=params).status_code == 200
        assert sorted(set(t)) == [], params
