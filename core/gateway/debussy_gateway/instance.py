"""instance: the instance Debussy runs for, over HTTP (ADR 0015). Not a brick: each route calls `Debussy.instance` (`debussy.instance`)
and returns its view. The director is the caller.

GET  /instance          {debussy: "0.0.0", checkout, commit: the checkout's (its short hash) | null, instance: {folder, id, name,
                        version, icon, product} | null, runtime, dev: the checkout of Debussy the instance runs from on this
                        machine (a dev instance; its mode, in the ledger) | null, updatable: the console may update this Debussy}
GET  /instance/icon     the file of the instance's icon (`icon` in its definition); 404 when none is declared or found
PUT  /instance/icon     the image as the body: the Director's new icon, written in the instance's folder and named in its
                        `debussy.toml` (a restart applies it when its name changed); the definition as the file says it now; 422 for
                        what is no image (PNG, JPEG, GIF, WebP, ICO, SVG) or weighs more than 512 Kio, 404 when Debussy runs bare
GET  /instance/curtain  {file, scene, layers, bytes}: the scene of the waiting screen the instance declares (`[instance] curtain`), read at each
                        ask (no restart), checked and rewritten (ADR 0114): `scene` null when it declares none (the lake); 422
                        `BAD_CURTAIN`, with the line and the reason, for a file that is absent, outside the folder or refused
GET  /instance/favicon  the console's favicon, drawn from that icon (an SVG); 404 as the icon
GET  /instance/update?fresh=
                        {running, latest, behind: [versions above the running one], up_to_date, source, checked_at}: the last
                        check (the gateway checks at start and then every few hours, `app.create_app(update_every=)`), or, with
                        fresh, one now (the console's « Vérifier »); 404 when Debussy's repository does not answer
GET  /instance/repository?fresh=
                        {state: none | detached | untracked | gone | tracked, folder, commit, branch, upstream, behind, ahead, modified,
                        incoming: [{commit, subject, when}], command: the module Git's pull command, gap: "" | behind | ahead | both,
                        fetched_at, checked_at, failed, read_at}: where the instance's folder stands against the branch it follows, read
                        now and locally (no fetch); with fresh, a fetch first, at most one a minute (the gateway also fetches at start
                        and every 10 min, card 343); `none` when Debussy runs bare
GET  /instance/upkeep   {sessions: the instance's sessions, newest first, speaker: who speaks in the newest | null, defined: the definition as its file
                        says it now | null, problem, changed: it differs from the one Debussy runs with, changes: the fields that differ,
                        phase: where the restart and update cycle is (nothing | asked | going | done | failed, with its kind and times), paused,
                        update: the update the Director asked, composed by the server: {step: asked | publishing | aligning | preparing |
                        ready | switching | done, target, running, asked_at, pr, url, others, reason: '' | conflict | failed |
                        align_refused | cycle, why, held: under way and nothing takes it up} | null,
                        ledger: the schema version of the ledger now, reads: the one this Debussy reads up to (they differ when
                        another Debussy migrated the ledger, or an older copy replaced it: `ledger_mismatch` in attention),
                        attention: what waits for the Director, the most pressing first, each with its act}
GET  /instance/draft    {armed, subjects, count, asked, outcome}: what waits in the draft (one subject a gesture, oldest first), whether a
                        publication is asked and not taken yet, and how the last one went (`outcome`: state publishing | published |
                        conflict | align_refused | failed, with title, url, why, at, invalid, blockers, restart, following; on `conflict` the Instance
                        Steward is called and `why` is empty, else it says why it could not be (card 662); an `align` with no publication to end leaves it); a read of files, outside the ledger
POST /instance/align    the root brought up to its remote and the new definition taken up (`Aligned`: start, end, changed, pin_before,
                        pin_after, following, reloaded, invalid, left), for the Director or a session; a pin or lock that moved asks the
                        update of the `debussy start` that runs; 409 `ALIGN_BLOCKED` (a cause a line) | `ALIGN_BUSY` | `ALIGN_FETCH` |
                        `NO_REPOSITORY` | `NO_TAKER`, 404 `NO_INSTANCE`
POST /instance/draft/publish
                        ask the `debussy start` that runs to publish the draft (202): the Director's alone (a gesture of his publishes
                        by itself); 403 for a session, 409 `NOTHING_TO_PUBLISH` or `NO_TAKER` (the `start` that launched the gateway is gone), 404 `NO_DRAFT`
GET  /instance/conversations
                        {conversations: [{kind: talk | steward | recruit | instance | about, board, board_name, about, about_name,
                        assignment}], direct: [session]}: the conversations the Director may take up, in one read of the ledger: theirs with an agent, the
                        working boards' with their steward and recruits, the instance's own subjects and discussions (never its commits);
                        the open ones and those closed for under 7 days, each `assignment` carrying its `hand` (card 205); and `direct`, the
                        sessions a Director started that nothing above owns, over for under 7 days (a named Director's own and the shared ones)
GET  /instance/conversations/counts
                        {director}: how many of them wait for the Director; what the console's sidebar polls on every page
POST /instance/sessions {text}  a new session of the instance (in its folder, its first message the brief then the text, which
                        may be empty); the Director then speaks to it on its session page; 404 when Debussy runs bare
GET  /instance/artifacts {first, problem}: the artifact types the instance's `[artifacts] first` puts first on every board (card 556), as its file
                        says them now (read at each ask), or `problem`, why it does not read (then `first` is empty); empty when Debussy runs bare
GET  /instance/shortcuts {chosen: {command id: [keys]}, problem}: the console's shortcuts the instance chooses, its `[shortcuts]`
                        tables as the file says them now (read at each ask: no restart; `problem`, why they do not read); none bare
PUT  /instance/shortcuts {chosen}  the Director's shortcuts, written over those tables; as the file now says them; 422 for a key
                        that is no shortcut or one given to two commands, 409 when the file chooses them elsewhere, 404 bare
POST /instance/shortcuts/sessions {text, commands: [{id, label, page, keys}]}  a new session of the instance on its shortcuts: the
                        brief, their grammar and the console's commands (which the console alone knows) with their keys, then the
                        text; 404 when Debussy runs bare
GET  /instance/setup    {steps: [{id, done, detail, session}], next, open, count}: where the instance stands in its setup, seven steps worked
                        out from what exists (ADR 0117); the console reads it on arrival and after its acts, never on a period; 404 bare
GET  /instance/extensions
                        [{name, state: loaded | off | absent | failed, why}]: the extensions the instance declares and how each loaded
                        (as at its start: a change of `debussy.toml` shows after a restart); the core names none (ADR 0057)
POST /instance/setup/sessions {text, files}
                        the steward's proposal: a new subject on the thread `setup`, told the Product, the sources and the steps' states,
                        pointed to the skill `onboard-instance`; the Director then talks to it on its session page; 404 when Debussy runs bare
POST /instance/extensions/sessions {text, extension}
                        a new session of the instance on its extensions, or on one (`extension`: its name; left out: in general), told
                        how they are declared and their state now: it is the session that edits `debussy.toml`, never the console;
                        404 for a name the instance does not declare, or when Debussy runs bare
POST /instance/reload   what needs no restart, done now: the boards synced ({synced: {registered, adopted, relieved}}), the agents' files
                        read again ({agents: [{id, state: valid | invalid | new | changed, why}]}), the boards that do not read
                        ({boards: [{id, state: invalid | unreadable | unloaded, why}]}), and what still needs a restart (`restart`: the
                        fields of `debussy.toml` that differ; `problem` when it does not read)
POST /instance/restart  ask the `debussy start` that runs to restart, for the definition to be read again (202); 422 while the
                        definition does not read, 404 when Debussy runs bare, 409 `NO_TAKER` (the `start` that launched the gateway is gone)
GET  /palettes            [PaletteView]: the palettes the instance pulled and those the plugged libraries offer, each with its tokens by mode
                        (`light`, `dark`), `update` set when its file moved in its source; read when shown, never polled
GET  /palettes/{word}/preview?source=   the screen of a palette of that source, written nowhere; 422 `BAD_PALETTE` (naming the key and the mode)
                        for a file that is no palette, 404 NO_SOURCE | NO_PALETTE
POST /palettes/{word}/pull {source, version}   the file copied as `palettes/<word>.toml` and its line kept; 409 MOVED | EXISTS
GET  /styles, GET /styles/{word}/preview?source=, POST /styles/{word}/pull {source, version}
                        the kind `style` the same way (ADR 0093, D12), [StyleView] with its `base` and its `values`; 422 `BAD_STYLE`
                        (naming the key) for a file that is no style, 404 NO_SOURCE | NO_STYLE, 409 MOVED | EXISTS
POST /instance/update {version}
                        update Debussy (202) to `version` of its channel (default: the last): its pin and lock written in the draft as « Pin
                        Debussy N », the publication asked as any gesture of the Director's (`Waiting`, as GET /instance/draft says it); the
                        merge then aligns the root, and the alignment asks the update, whose stages are `phase` of GET /instance/upkeep. A
                        checkout is refused, 409 `NO_TAKER` when the `start` that launched the gateway is gone, and an instance with no draft has its pin written in place and the update asked at once. No body
                        is the default. 422 for a version the channel does not offer (and one asked of a checkout), `LOCK_FAILED` when `uv lock`
                        fails (the draft is as it was), 409 when the instance pins Debussy by no tag or there is nothing above the running
                        version, 409 `NO_TAKER` when the `start` that launched the gateway is gone, 404 when Debussy runs bare
GET  /instance/curtain  {file, scene, layers, bytes}: the scene of the waiting screen the instance declares (`[instance] curtain`), read at each
                        ask (no restart), checked and rewritten (ADR 0114): `scene` null when it declares none (the lake); 422
                        `BAD_CURTAIN`, with the line and the reason, for a file that is absent, outside the folder or refused
GET  /instance/favicon  the console's favicon, drawn from that icon (an SVG); 404 as the icon
GET  /instance/update?fresh=
                        {running, latest, behind: [versions above the running one], up_to_date, source, checked_at}: the last
                        check (the gateway checks at start and then every few hours, `app.create_app(update_every=)`), or, with
                        fresh, one now (the console's « Vérifier »); 404 when Debussy's repository does not answer
GET  /instance/upkeep   {sessions: the instance's sessions, newest first, defined: the definition as its file
                        says it now | null, problem, changed: it differs from the one Debussy runs with, changes: the fields that differ,
                        phase: where the restart and update cycle is (nothing | asked | going | done | failed, with its kind and times), paused,
                        update: the update the Director asked, composed by the server: {step: asked | publishing | aligning | preparing |
                        ready | switching | done, target, running, asked_at, pr, url, others, reason: '' | conflict | failed |
                        align_refused | cycle, why, held: under way and nothing takes it up} | null,
                        ledger: the schema version of the ledger now, reads: the one this Debussy reads up to (they differ when
                        another Debussy migrated the ledger, or an older copy replaced it: `ledger_mismatch` in attention),
                        attention: what waits for the Director, the most pressing first, each with its act}
GET  /instance/draft    {armed, subjects, count, asked, outcome}: what waits in the draft (one subject a gesture, oldest first), whether a
                        publication is asked and not taken yet, and how the last one went (`outcome`: state publishing | published |
                        conflict | align_refused | failed, with title, url, why, files; `why` of a `conflict` is empty when the Instance Steward is
                        called, card 662); a read of files, outside the ledger
POST /instance/draft/publish
                        ask the `debussy start` that runs to publish the draft (202): the Director's alone (a gesture of his publishes
                        by itself); 403 for a session, 409 `NOTHING_TO_PUBLISH` or `NO_TAKER` (the `start` that launched the gateway is gone), 404 `NO_DRAFT`
GET  /instance/conversations
                        {conversations: [{kind: talk | steward | recruit | instance | about, board, board_name, about, about_name,
                        assignment}], direct: [session]}: the conversations the Director may take up, in one read of the ledger: theirs with an agent, the
                        working boards' with their steward and recruits, the instance's own subjects and discussions (never its commits);
                        the open ones and those closed for under 7 days, each `assignment` carrying its `hand` (card 205); and `direct`, the
                        sessions a Director started that nothing above owns, over for under 7 days (a named Director's own and the shared ones)
POST /instance/sessions {text}  a new session of the instance (in its folder, its first message the brief then the text, which
                        may be empty); the Director then speaks to it on its session page; 404 when Debussy runs bare
GET  /instance/artifacts {first, problem}: the artifact types the instance's `[artifacts] first` puts first on every board (card 556), as its file
                        says them now (read at each ask), or `problem`, why it does not read (then `first` is empty); empty when Debussy runs bare
GET  /instance/shortcuts {chosen: {command id: [keys]}, problem}: the console's shortcuts the instance chooses, its `[shortcuts]`
                        tables as the file says them now (read at each ask: no restart; `problem`, why they do not read); none bare
PUT  /instance/shortcuts {chosen}  the Director's shortcuts, written over those tables; as the file now says them; 422 for a key
                        that is no shortcut or one given to two commands, 409 when the file chooses them elsewhere, 404 bare
POST /instance/shortcuts/sessions {text, commands: [{id, label, page, keys}]}  a new session of the instance on its shortcuts: the
                        brief, their grammar and the console's commands (which the console alone knows) with their keys, then the
                        text; 404 when Debussy runs bare
GET  /instance/setup    {steps: [{id, done, detail, session}], next, open, count}: where the instance stands in its setup, seven steps worked
                        out from what exists (ADR 0117); the console reads it on arrival and after its acts, never on a period; 404 bare
GET  /instance/extensions
                        [{name, state: loaded | off | absent | failed, why}]: the extensions the instance declares and how each loaded
                        (as at its start: a change of `debussy.toml` shows after a restart); the core names none (ADR 0057)
POST /instance/setup/sessions {text, files}
                        the steward's proposal: a new subject on the thread `setup`, told the Product, the sources and the steps' states,
                        pointed to the skill `onboard-instance`; the Director then talks to it on its session page; 404 when Debussy runs bare
POST /instance/extensions/sessions {text, extension}
                        a new session of the instance on its extensions, or on one (`extension`: its name; left out: in general), told
                        how they are declared and their state now: it is the session that edits `debussy.toml`, never the console;
                        404 for a name the instance does not declare, or when Debussy runs bare
POST /instance/reload   what needs no restart, done now: the boards synced ({synced: {registered, adopted, relieved}}), the agents' files
                        read again ({agents: [{id, state: valid | invalid | new | changed, why}]}), the boards that do not read
                        ({boards: [{id, state: invalid | unreadable | unloaded, why}]}), and what still needs a restart (`restart`: the
                        fields of `debussy.toml` that differ; `problem` when it does not read)
POST /instance/restart  ask the `debussy start` that runs to restart, for the definition to be read again (202); 422 while the
                        definition does not read, 404 when Debussy runs bare, 409 `NO_TAKER` (the `start` that launched the gateway is gone)
GET  /palettes            [PaletteView]: the palettes the instance pulled and those the plugged libraries offer, each with its tokens by mode
                        (`light`, `dark`), `update` set when its file moved in its source; read when shown, never polled
GET  /palettes/{word}/preview?source=   the screen of a palette of that source, written nowhere; 422 `BAD_PALETTE` (naming the key and the mode)
                        for a file that is no palette, 404 NO_SOURCE | NO_PALETTE
POST /palettes/{word}/pull {source, version}   the file copied as `palettes/<word>.toml` and its line kept; 409 MOVED | EXISTS
GET  /styles, GET /styles/{word}/preview?source=, POST /styles/{word}/pull {source, version}
                        the kind `style` the same way (ADR 0093, D12), [StyleView] with its `base` and its `values`; 422 `BAD_STYLE`
                        (naming the key) for a file that is no style, 404 NO_SOURCE | NO_STYLE, 409 MOVED | EXISTS
POST /instance/update {version}
                        ask the `debussy start` that runs to update Debussy and run again on the new code (202): a checkout pulled and
                        synced, an installed Debussy moved to `version` of its channel (default: the last), its pin rewritten and
                        pushed; where it is, the cycle's stages, is `phase` of GET /instance/upkeep. No body is the default. 422 for a
                        version the channel does not offer (and one asked of a checkout), 409 when the instance pins Debussy by no tag
                        or there is nothing above the running version, 409 `NO_TAKER` when the `start` that launched the gateway is gone, 404 when Debussy runs bare"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Body, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from debussy.build import Debussy
from debussy.instance import (
    About,
    Aligned,
    ConsoleCommand,
    ConversationCounts,
    Conversations,
    CurtainView,
    InstanceRepository,
    PaletteView,
    Reloaded,
    Setup,
    Shortcuts,
    StyleView,
    UpkeepState,
    Waiting,
)
from debussy.kernel.extension import Extension
from debussy.kernel.instance import ArtifactsFirst, Instance
from debussy.runtime import Restart, UpdateCheck, locked
from debussy.session import Attachment, Told
from debussy_gateway.director import Who
from debussy_gateway.lanes import Route

# An icon is shown, never run: opened on its own, an SVG of the instance's folder runs no script in the console's origin.
SHOWN = {"Cache-Control": "no-cache", "Content-Security-Policy": "default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox"}


class Say(BaseModel):
    text: str = ""
    files: list[Attachment] = []


class UpdateTarget(BaseModel):
    version: str | None = None


class Chosen(BaseModel):
    chosen: dict[str, list[str]] = Field(default_factory=dict)


class SayShortcuts(Say):
    commands: list[ConsoleCommand] = Field(default_factory=list)


class LibraryPull(BaseModel):
    source: str
    version: str = ""  # the short id the screen showed; the pull is refused (MOVED) when the source holds another


class SayExtensions(Say):
    extension: str | None = None


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/instance", tags=["instance"])

    @r.get("", response_model=About)
    def show() -> About:
        return bricks().instance.about()

    @r.get("/icon", response_class=FileResponse, responses={200: {"content": {"image/*": {}}}})
    def icon() -> FileResponse:
        return FileResponse(bricks().instance.icon(), headers=SHOWN)

    @r.put("/icon", response_model=Instance)
    def set_icon(content: bytes = Body(media_type="image/*")) -> Instance:
        return bricks().instance.set_icon(content)

    @r.get("/curtain", response_model=CurtainView)
    def curtain() -> CurtainView:
        return bricks().instance.curtain()

    @r.get("/favicon", response_class=Response, responses={200: {"content": {"image/svg+xml": {}}}})
    def favicon() -> Response:
        return Response(bricks().instance.favicon(), media_type="image/svg+xml", headers=SHOWN)

    @r.get("/update", response_model=UpdateCheck)
    def check(fresh: bool = Query(False)) -> UpdateCheck:
        return bricks().runtime.updates(fresh)

    @r.get("/repository", response_model=InstanceRepository)
    def repository(fresh: bool = Query(False)) -> InstanceRepository:
        return bricks().instance.repository(fresh)

    @r.get("/upkeep", response_model=UpkeepState)
    def upkeep() -> UpkeepState:
        return bricks().instance.state()

    @r.get("/conversations", response_model=Conversations)
    def conversations(who: Who) -> Conversations:
        return bricks().instance.conversations(who)

    @r.get("/conversations/counts", response_model=ConversationCounts)
    def conversation_counts() -> ConversationCounts:
        return bricks().instance.conversation_counts()

    @r.post("/sessions", response_model=Told)
    def start(body: Say, who: Who) -> Told:
        return bricks().instance.start(body.text, files=body.files, caller=who)

    @r.get("/artifacts", response_model=ArtifactsFirst)
    def artifacts() -> ArtifactsFirst:
        return bricks().instance.artifacts_first()

    @r.get("/shortcuts", response_model=Shortcuts)
    def shortcuts() -> Shortcuts:
        return bricks().instance.shortcuts()

    @r.put("/shortcuts", response_model=Shortcuts)
    def set_shortcuts(body: Chosen) -> Shortcuts:
        return bricks().instance.set_shortcuts(body.chosen)

    @r.post("/shortcuts/sessions", response_model=Told)
    def start_shortcuts(body: SayShortcuts, who: Who) -> Told:
        return bricks().instance.start_shortcuts(body.text, body.commands, files=body.files, caller=who)

    @r.get("/setup", response_model=Setup)
    def setup() -> Setup:
        return bricks().instance.setup()

    @r.get("/extensions", response_model=list[Extension])
    def extensions() -> list[Extension]:
        return list(bricks().instance.about().extensions)

    @r.post("/extensions/sessions", response_model=Told)
    def start_extensions(body: SayExtensions, who: Who) -> Told:
        return bricks().instance.start_extensions(body.text, body.extension, files=body.files, caller=who)

    @r.post("/setup/sessions", response_model=Told)
    def start_setup(body: Say, who: Who) -> Told:
        return bricks().instance.start_setup(body.text, files=body.files, caller=who)

    @r.get("/draft", response_model=Waiting)
    def draft() -> Waiting:
        return bricks().instance.draft()

    @r.post("/draft/publish", response_model=Waiting, status_code=202)
    def publish(who: Who) -> Waiting:
        return bricks().instance.ask_publication(who)

    @r.post("/align", response_model=Aligned)
    def align(who: Who) -> Aligned:
        return bricks().instance.align(caller=who)

    @r.post("/reload", response_model=Reloaded)
    def reload() -> Reloaded:
        return bricks().instance.reload()

    @r.post("/restart", response_model=Restart, status_code=202)
    def restart(who: Who) -> Restart:
        return bricks().instance.restart(caller=who)

    @r.post("/update", response_model=Waiting, status_code=202)
    def update(who: Who, body: UpdateTarget | None = None) -> Waiting:
        return bricks().instance.update(version=body.version if body else None, caller=who, lock=locked)

    return r


def palettes_router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/palettes", tags=["library"])

    @r.get("", response_model=list[PaletteView])
    def palettes() -> list[PaletteView]:
        return bricks().instance.palettes()

    @r.get("/{word}/preview", response_model=PaletteView)
    def preview_palette(word: str, source: str) -> PaletteView:
        return bricks().instance.preview_palette(word, source)

    @r.post("/{word}/pull", response_model=PaletteView)
    def pull_palette(word: str, body: LibraryPull, who: Who) -> PaletteView:
        return bricks().instance.pull_palette(word, body.source, body.version, caller=who)

    return r


def styles_router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/styles", tags=["library"])

    @r.get("", response_model=list[StyleView])
    def styles() -> list[StyleView]:
        return bricks().instance.styles()

    @r.get("/{word}/preview", response_model=StyleView)
    def preview_style(word: str, source: str) -> StyleView:
        return bricks().instance.preview_style(word, source)

    @r.post("/{word}/pull", response_model=StyleView)
    def pull_style(word: str, body: LibraryPull, who: Who) -> StyleView:
        return bricks().instance.pull_style(word, body.source, body.version, caller=who)

    return r
