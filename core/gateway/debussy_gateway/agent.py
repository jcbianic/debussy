"""agent: the Agent brick over HTTP. Each route calls `Assignments` and returns its view.

GET  /assignments?owner=&role=&archived=&all=&limit=&offset=    the assignments not archived (by default), newest first, a page of them and
                                                            how many match
GET  /assignments/{key}                                          an assignment (its name or `assignment:<id>`): its current session, all its sessions
POST /assignments/{key}/close                                    `{outcome}` (`done` or `dropped`): the conversation archived and closed by it (ADR 0092);
                                                            the assignment's view, 422 OUTCOME, 409 WORKING, 404 for an unknown one
GET  /assignments/{key}/persona                                  who speaks in a session whose owner is `key` (`assignment:<id>`, not a name): its agent's name and face,
                                                            a read of its file, which the console reads once; null when no agent owns it (the Director, a
                                                            session), 404 when it names an assignment there is none of
GET  /agents                                                every agent declared (the core's, the instance's) or played, each with its
                                                            assignments and what they cost: a read of files, which the console reads once
GET  /agents/{id}                                           one agent: its identity, its assignments each with its version, its versions,
                                                            how many delegations it gave and received (`counts`):
                                                            a read of its file, which the console reads once
GET  /agents/{id}/costs?since=&until=&version=              what a session of it costs: mean, median, p90, histogram, the days' series,
                                                            over the last 30 days unless `since`/`until` (days) say otherwise (`since=`
                                                            empty: from the first session); the console reads it when its window changes
GET  /agents/{id}/skills/usage                              what it did with its skills over all its sessions: calls, last use, never used
                                                            (reads their streams: the console reads it when its tab is shown, never polled)
POST /agents/{id}/skills                                    skills installed on it (the Director's: its file written), one a library offers pulled
                                                            first, a name no library holds being 404, and the answer's `uncallable` saying which of them its sessions cannot call; POST /agents/{id}/skills/remove uninstalls them
GET  /skills/sources                                        the libraries of skills the instance plugs in; POST /skills/sources plugs one in (422 for a
                                                            folder or one with no skill), POST /skills/sources/remove unplugs it (409 while an agent
                                                            installs one of its skills), POST /skills/sources/update reads their copies again;
                                                            GET /skills/sources/usage the same with `used`, the adopted skills a session called (it reads
                                                            the streams of the whole instance the first time: asked once a page, never polled)
GET  /skills?agent=                                         every skill: the instance's, pulled, offered (ADR 0077), the skills of `agent` marked
                                                            installed; GET /skills/{name} a skill to read, with what its update changes (git is read:
                                                            the console reads both when its page is shown, never polled)
POST /skills/pull, /skills/upgrade, /skills/drop            `{skills}` pulled, moved to their update (none: each that has one), out of the catalogue
                                                            (409 while an agent installs one); each answers the names it acted on
POST /skills/write; POST /skills/{name}/own; POST /skills/{name}/unlock (callable by the model); PUT /skills/{name}    a skill of the instance written from nothing, a pulled one made its own,
                                                            the `SKILL.md` of one of its own edited; each answers the skill as it is now
PUT  /agents/{id}/persona                                   `{persona}` (a word, "" for none): the Director has a persona play the agent, one line of `cast.toml`
                                                            written, never a file of the agent or a persona; the agent's view; 404 NO_PERSONA or NO_FILE,
                                                            409 HELD (another agent plays it, named)
GET  /personas; POST /personas                              the instance's personas, each with who plays it (`PersonaView`); one created from `{name, face,
                                                            personality}`, its word drawn from the name (201, 422)
PUT  /personas/{word}; DELETE /personas/{word}              one rewritten (404 for an unknown word); one removed (204; 409 HELD while an agent plays it)
POST /personas/{word}/rename                                `{to}`: the file renamed and its line rewritten in one act (409 EXISTS, nothing changed)
GET  /personas/offered                                      the personas a plugged source offers, with the name and the personality read in its copy, `pulled`
                                                            or `own` when the instance has that word (`PersonaView`; files read, shown never polled)
POST /personas/pull                                         `{words, version}` pulls each persona with its avatar, at one version, its lines `[[persona]]` and
                                                            `[[avatar]]` written and `cast.toml` never opened; each answered by its word (404 a word no source
                                                            offers, 422 a face the source does not offer, 409 EXISTS or MOVED when `version`, the one shown, moved)
POST /personas/{word}/replace, /personas/{word}/keep        the Director chooses, as for an avatar: the source's file written over the instance's (its new face
                                                            pulled) and the line moved, or only the line moved; the cast is left as it is (204; 409 CURRENT)
GET  /personas/{word}/upstream                              the file as the source holds it, text, to read beside the instance's (404 for a word no source offers)
GET  /avatars                                               every avatar a source offers and the instance has pulled (`AvatarView`); POST /avatars/pull
                                                            `{avatars}` and/or `{collection}` pulls them, each answered by its name (404 a name or collection no source offers, 422 nothing asked, no raster
                                                            image or over 2 MiB, 409 when `avatars/<name>` is there)
GET  /avatars/{w}                                           the instance's image `avatars/<w>`; GET /avatars/{w}/upstream the library's, at the version it
                                                            holds, to show beside it, or before it is pulled (404 for a name no library offers; both are
                                                            files read, the console reads them when they are shown)
GET  /templates                                             every agent template the package carries and each plugged source offers (`TemplateView`: `source`
                                                            set for a source's, `update` the version its file moved to there, a pill, nothing to choose)
GET  /templates/{word}/preview?source=                      what pulling it would write and grant (`AgentPreview`: the file whole, the commands cited each
                                                            with `wrong`, the face and the avatar that offers it); written nowhere (404 no such source or
                                                            template, 422 a file no agent, 409 already pulled)
POST /templates/{word}/pull                                 `{source, version, pins}` pulls exactly what the preview of that `version` showed, and pins the skills
                                                            of `pins` (`{skill: version}`, those the preview says to pin; no source is plugged) (409 MOVED when
                                                            the source or a skill's holds another since, or already pulled; 422 a command the CLI lacks)
POST /avatars/{w}/replace, /avatars/{w}/keep                the Director chooses (ADR 0088): the library's image written over the instance's and the version
                                                            moved, or only the version moved (204; 409 when the library holds no other image)
GET  /agents/{id}/documents                                 the paths it keeps (`owns`, ADR 0068) and the Markdown documents under them: files are read, so the
                                                            console reads it when its tab is shown, never polled
GET  /agents/{id}/documents/read?path=                      one document, its text and the Director's last edits; 404 when the agent does not keep it
PATCH /agents/{id}                                          the Director sets its harness, its model and its effort, `{harness?, model?, effort?}`: a field left out is not touched, "" is the default (an `AgentEdited`: the agent and what a switch of harness dropped; 409 HARNESS while the harness cannot launch)
PUT  /agents/{id}/title                                     the Director writes its persona's title and description, `{title, description}`, an empty one removing
                                                            its key (404 for an agent with no file, 422 for a value or a file that cannot be edited so)
GET  /agents/{id}/instructions                              `{text, fingerprint, commit}`: the text of its instructions, the sha256 of its whole file and where its commit stands (`commit: {state, hash, why}`: `written`, `committing`, `committed`, `failed`; 404 no file)
PUT  /agents/{id}/instructions                              the Director writes `{text, fingerprint, message}`, then the Instance Steward commits the file (`message` optional): the key alone, 409 CHANGED when the file is not the one the
                                                            fingerprint names (nothing written; the console reads `GET` again), 422 a file that cannot be edited so
PUT  /agents/{id}/documents                                 the Director edits a document: `{path, text}` written straight in its file, traced
POST /agents/{id}/learn                                     the Director asks it to learn from the assignments the body chooses
                                                            (ADR 0042, D8): what it opens is another brick's (`learning_router`);
                                                            404 an unknown agent; 409 nothing to read, or a refusal of what opens
POST /agents/rewordings                                     the Director has a draft reworded by an agent (ADR 0081): an assignment owned by
                                                            `reword:<surface>`, one session each; 409 paused, 422 a blank draft or a bad surface
GET  /agents/rewordings/{session}                           its proposal (working, held, done, failed): the ledger alone, polled while it works;
                                                            404 for a session that rewords nothing
POST /agents/{id}/conversations                             the Director says something to the agent, in one of its conversations
                                                            (ADR 0050): the newest not archived, the one `conversation` names, or a
                                                            `new` one; its page lists them (`conversations`); 404 when unknown, 409 paused
GET  /agents/{id}/face                                      the image its persona names, in the instance's repository; 404 when it names
                                                            none or there is none, 422 when it names no image or a file outside

An assignment is spoken to through the brick of its owner, which makes it born when it has to."""

from __future__ import annotations

import mimetypes
from collections.abc import Callable

from fastapi import APIRouter, Query, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from debussy.agent import (
    AgentAssignments,
    AgentCosts,
    AgentDelegations,
    AgentDetail,
    AgentEdit,
    AgentEdited,
    AgentListing,
    AgentPersona,
    AgentPreview,
    AgentView,
    AssignmentDetail,
    AssignmentListing,
    AssignmentView,
    AvatarView,
    DocumentList,
    DocumentRead,
    Installed,
    Instructions,
    LibrarySkill,
    NewPersona,
    PersonaView,
    Reworded,
    Rewording,
    SkillDetail,
    SkillSource,
    SkillUsage,
    TemplateView,
)
from debussy.build import Debussy
from debussy.session import Attachment, Told
from debussy_gateway.director import Directed
from debussy_gateway.instance import SHOWN


class Talk(BaseModel):
    text: str = ""
    files: list[Attachment] = []
    conversation: str = ""
    new: bool = False
    document: str = ""  # a document the agent keeps, which the question is about (ADR 0068)


class Closing(BaseModel):
    outcome: str


class Title(BaseModel):
    title: str
    description: str


class InstructionsEdit(BaseModel):
    text: str
    fingerprint: str  # the file's, as `GET` gave it: a file changed since is refused (409 CHANGED)
    message: str = ""  # the commit's message; empty: `agent(<id>) : instructions`


class Casting(BaseModel):
    persona: str  # a word, or "" for none


class Renaming(BaseModel):
    to: str


class Edit(BaseModel):
    path: str
    text: str


class Names(BaseModel):
    skills: list[str]


class AvatarNames(BaseModel):
    avatars: list[str] = []
    collection: str = ""


class PersonaPull(BaseModel):
    words: list[str]
    version: str = ""  # the short id of the version the screen showed


class TemplatePull(BaseModel):
    source: str
    version: str = ""
    pins: dict[str, str] = {}  # the skills the preview showed to pin, with the version it showed


class SourceRef(BaseModel):
    source: str = ""


class NewSkill(BaseModel):
    name: str
    description: str = ""


class SkillText(BaseModel):
    text: str


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["assignments"])

    @r.get("/assignments", response_model=AssignmentListing)
    def list_assignments(
        owner: str = "",
        role: str = "",
        archived: bool = False,
        all: bool = False,
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> AssignmentListing:
        return bricks().assignments.list(owner=owner, role=role, archived=None if all else archived, limit=limit, offset=offset)

    @r.get("/assignments/{key}", response_model=AssignmentDetail)
    def get_assignment(key: str) -> AssignmentDetail:
        return bricks().assignments.get(key)

    @r.post("/assignments/{key}/close", response_model=AssignmentView)
    def close_assignment(key: str, body: Closing, caller: Directed) -> AssignmentView:
        return bricks().assignments.close(key, body.outcome, caller)

    @r.get("/assignments/{key}/persona", response_model=AgentPersona | None)
    def assignment_persona(key: str) -> AgentPersona | None:
        return bricks().assignments.persona(key)

    @r.get("/agents", response_model=AgentListing)
    def list_declared_agents() -> AgentListing:
        return bricks().assignments.agents()

    @r.get("/agents/{id}", response_model=AgentDetail)
    def get_agent(id: str) -> AgentDetail:
        return bricks().assignments.agent(id)

    @r.get("/agents/{id}/assignments", response_model=AgentAssignments)
    def agent_assignments(
        id: str,
        among: str = "own",
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
        partner: str = "",
        version: int | None = Query(None, ge=1),
    ) -> AgentAssignments:
        return bricks().assignments.agent_assignments(id, among, limit, offset, partner, version)

    @r.get("/agents/{id}/delegations", response_model=AgentDelegations)
    def agent_delegations(id: str) -> AgentDelegations:
        return bricks().assignments.delegations(id)

    @r.get("/agents/{id}/costs", response_model=AgentCosts)
    def agent_costs(id: str, since: str | None = None, until: str | None = None, version: int | None = Query(None, ge=1)) -> AgentCosts:
        return bricks().assignments.costs(id, since, until, version)

    @r.get("/agents/{id}/skills/usage", response_model=list[SkillUsage])
    def agent_skill_usage(id: str) -> list[SkillUsage]:
        return bricks().assignments.skill_usage(id)

    @r.post("/agents/{id}/skills", response_model=Installed)
    def install_skills(id: str, body: Names, caller: Directed) -> Installed:
        return bricks().assignments.install_skills(id, body.skills, caller)

    @r.post("/agents/{id}/skills/remove", response_model=Installed)
    def uninstall_skills(id: str, body: Names, caller: Directed) -> Installed:
        return Installed(agent=id, skills=bricks().assignments.skills.uninstall(id, body.skills, caller))

    @r.get("/skills/sources", response_model=list[SkillSource])
    def skill_sources() -> list[SkillSource]:
        return bricks().assignments.skills.sources()

    @r.get("/skills/sources/usage", response_model=list[SkillSource])
    def skill_sources_usage() -> list[SkillSource]:
        return bricks().assignments.library_usage()

    @r.post("/skills/sources", response_model=SkillSource, status_code=201)
    def plug_skill_source(body: SourceRef, caller: Directed) -> SkillSource:
        return bricks().assignments.skills.add(body.source, caller)

    @r.post("/skills/sources/remove", status_code=204)
    def unplug_skill_source(body: SourceRef, caller: Directed) -> None:
        bricks().assignments.skills.remove(body.source, caller)

    @r.post("/skills/sources/update", response_model=list[SkillSource])
    def update_skill_sources(body: SourceRef, caller: Directed) -> list[SkillSource]:
        return bricks().assignments.skills.update(body.source, caller)

    @r.get("/skills", response_model=list[LibrarySkill])
    def skill_catalogue(agent: str = "") -> list[LibrarySkill]:
        return bricks().assignments.skills.catalogue(agent)

    @r.get("/skills/{name}", response_model=SkillDetail)
    def skill_detail(name: str) -> SkillDetail:
        return bricks().assignments.skills.show(name)

    @r.post("/skills/pull", response_model=list[str])
    def pull_skills(body: Names, caller: Directed) -> list[str]:
        return bricks().assignments.skills.pull(body.skills, caller)

    @r.post("/skills/upgrade", response_model=list[str])
    def upgrade_skills(body: Names, caller: Directed) -> list[str]:
        return bricks().assignments.skills.upgrade(body.skills, caller)

    @r.post("/skills/drop", response_model=list[str])
    def drop_skills(body: Names, caller: Directed) -> list[str]:
        return bricks().assignments.skills.drop(body.skills, caller)

    @r.post("/skills/write", response_model=SkillDetail, status_code=201)
    def write_skill(body: NewSkill, caller: Directed) -> SkillDetail:
        skills = bricks().assignments.skills
        skills.write(body.name, body.description, caller)
        return skills.show(body.name)

    @r.post("/skills/{name}/own", response_model=SkillDetail)
    def own_skill(name: str, caller: Directed) -> SkillDetail:
        skills = bricks().assignments.skills
        skills.own(name, caller)
        return skills.show(name)

    @r.post("/skills/{name}/unlock", response_model=SkillDetail)
    def unlock_skill(name: str, caller: Directed) -> SkillDetail:
        skills = bricks().assignments.skills
        skills.unlock(name, caller)
        return skills.show(name)

    @r.put("/skills/{name}", response_model=SkillDetail)
    def edit_skill(name: str, body: SkillText, caller: Directed) -> SkillDetail:
        skills = bricks().assignments.skills
        skills.edit(name, body.text, caller)
        return skills.show(name)

    @r.get("/agents/{id}/documents", response_model=DocumentList)
    def agent_documents(id: str) -> DocumentList:
        return bricks().assignments.documents.listing(id)

    @r.get("/agents/{id}/documents/read", response_model=DocumentRead)
    def agent_document(id: str, path: str) -> DocumentRead:
        return bricks().assignments.documents.read(id, path)

    @r.put("/agents/{id}/documents", response_model=DocumentRead)
    def edit_agent_document(id: str, body: Edit, caller: Directed) -> DocumentRead:
        return bricks().assignments.documents.write(id, body.path, body.text, caller)

    @r.put("/agents/{id}/title", response_model=AgentView)
    def set_agent_title(id: str, body: Title, caller: Directed) -> AgentView:
        return bricks().assignments.set_title(id, body.title, body.description, caller)

    @r.get("/agents/{id}/instructions", response_model=Instructions)
    def agent_instructions(id: str) -> Instructions:
        return bricks().assignments.instructions(id)

    @r.put("/agents/{id}/instructions", response_model=Instructions)
    def set_agent_instructions(id: str, body: InstructionsEdit, caller: Directed) -> Instructions:
        return bricks().assignments.set_instructions(id, body.text, body.fingerprint, caller, body.message)

    @r.patch("/agents/{id}", response_model=AgentEdited)
    def edit_agent(id: str, body: AgentEdit, caller: Directed) -> AgentEdited:
        return bricks().assignments.edit(id, body, caller)

    @r.put("/agents/{id}/persona", response_model=AgentView)
    def cast_agent(id: str, body: Casting, caller: Directed) -> AgentView:
        return bricks().assignments.cast(id, body.persona, caller)

    @r.get("/personas", response_model=list[PersonaView])
    def list_personas() -> list[PersonaView]:
        return bricks().assignments.personas.list()

    @r.get("/personas/offered", response_model=list[PersonaView])
    def offered_personas() -> list[PersonaView]:
        return bricks().assignments.personas.offered()

    @r.post("/personas/pull", response_model=list[str])
    def pull_personas(body: PersonaPull, caller: Directed) -> list[str]:
        return bricks().assignments.personas.pull(body.words, caller, body.version)

    @r.get("/personas/{word}/upstream", response_class=Response, responses={200: {"content": {"text/plain": {}}}})
    def persona_upstream(word: str) -> Response:
        return Response(bricks().assignments.personas.upstream(word), media_type="text/plain; charset=utf-8")

    @r.post("/personas/{word}/replace", status_code=204, response_class=Response)
    def replace_persona(word: str, caller: Directed) -> None:
        bricks().assignments.personas.replace(word, caller)

    @r.post("/personas/{word}/keep", status_code=204, response_class=Response)
    def keep_persona(word: str, caller: Directed) -> None:
        bricks().assignments.personas.keep(word, caller)

    @r.post("/personas", response_model=PersonaView, status_code=201)
    def create_persona(body: NewPersona, caller: Directed) -> PersonaView:
        return bricks().assignments.personas.write("", body.name, body.face, body.personality, caller)

    @r.put("/personas/{word}", response_model=PersonaView)
    def write_persona(word: str, body: NewPersona, caller: Directed) -> PersonaView:
        return bricks().assignments.personas.write(word, body.name, body.face, body.personality, caller)

    @r.post("/personas/{word}/rename", response_model=PersonaView)
    def rename_persona(word: str, body: Renaming, caller: Directed) -> PersonaView:
        return bricks().assignments.personas.rename(word, body.to, caller)

    @r.delete("/personas/{word}", status_code=204, response_class=Response)
    def drop_persona(word: str, caller: Directed) -> Response:
        bricks().assignments.personas.drop(word, caller)
        return Response(status_code=204)

    @r.post("/agents/rewordings", response_model=Told, status_code=201)
    def reword(body: Rewording, caller: Directed) -> Told:
        return bricks().assignments.reword(body, caller)

    @r.get("/agents/rewordings/{session}", response_model=Reworded)
    def reworded(session: str) -> Reworded:
        return bricks().assignments.reworded(session)

    @r.post("/agents/{id}/conversations", response_model=Told, status_code=201)
    def converse(id: str, body: Talk, caller: Directed) -> Told:
        return bricks().assignments.converse(
            id,
            body.text,
            caller,
            conversation=body.conversation,
            new=body.new,
            files=body.files,
            about=body.document,
        )

    @r.post("/agents/{id}/discuss", response_model=Told, status_code=201)
    def discuss(id: str, body: Talk, caller: Directed) -> Told:
        """A message to the instance's steward ABOUT the agent (`conversations` speaks to the agent itself), in one of its threads."""
        return bricks().instance.discuss(id, body.text, caller, conversation=body.conversation, new=body.new, files=body.files)

    @r.get("/agents/{id}/face", response_class=FileResponse, responses={200: {"content": {"image/*": {}}}})
    def agent_face(id: str) -> FileResponse:
        return FileResponse(bricks().assignments.face(id), headers=SHOWN)

    def shown(data: bytes, name: str) -> Response:
        return Response(data, media_type=mimetypes.guess_type(name)[0] or "application/octet-stream", headers=SHOWN)

    @r.get("/templates", response_model=list[TemplateView])
    def list_templates() -> list[TemplateView]:
        return bricks().assignments.templates.list()

    @r.get("/templates/{word}/preview", response_model=AgentPreview)
    def preview_template(word: str, source: str) -> AgentPreview:
        return bricks().assignments.templates.preview(word, source)

    @r.post("/templates/{word}/pull", response_model=TemplateView)
    def pull_template(word: str, body: TemplatePull, caller: Directed) -> TemplateView:
        return bricks().assignments.templates.pull(word, caller, source=body.source, version=body.version, pins=body.pins)

    @r.get("/avatars", response_model=list[AvatarView])
    def list_avatars() -> list[AvatarView]:
        return bricks().assignments.avatars.list()

    @r.post("/avatars/pull", response_model=list[str])
    def pull_avatars(body: AvatarNames, caller: Directed) -> list[str]:
        return bricks().assignments.avatars.pull(body.avatars, caller, collection=body.collection)

    @r.get("/avatars/{w}", response_class=Response, responses={200: {"content": {"image/*": {}}}})
    def avatar(w: str) -> Response:
        return shown(bricks().assignments.avatars.image(w), w)

    @r.get("/avatars/{w}/upstream", response_class=Response, responses={200: {"content": {"image/*": {}}}})
    def avatar_upstream(w: str) -> Response:
        return shown(bricks().assignments.avatars.upstream(w), w)

    @r.post("/avatars/{w}/replace", status_code=204, response_class=Response)
    def replace_avatar(w: str, caller: Directed) -> None:
        bricks().assignments.avatars.replace(w, caller)

    @r.post("/avatars/{w}/keep", status_code=204, response_class=Response)
    def keep_avatar(w: str, caller: Directed) -> None:
        bricks().assignments.avatars.keep(w, caller)

    return r
