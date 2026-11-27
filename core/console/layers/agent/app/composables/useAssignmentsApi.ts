// The gateway's relay for the Agent brick: a function per route, no rule. The shapes are in utils/assignments.ts. Only the brick's other
// composables call it; the pages go through them.
import type { Installed, LibrarySkill, SkillDetail, SkillSource, SkillUsage } from "../utils/agentSkills";
import type { DocumentList, DocumentRead } from "../utils/agentDocuments";
import type { Instructions } from "../utils/agentInstructions";
import type { PersonaView, AgentAssignments, AgentCosts, AgentDetail, AgentEdited, AgentView, AgentListing, AgentTalk, AssignmentListing, Learning } from "../utils/assignments";
import type { AgentDelegations } from "../utils/agentDelegations";
import type { AgentPreview, AvatarView, TemplateView } from "../utils/library";
import type { Schemas } from "~/utils/gateway.gen";

export const useAssignmentsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The assignments not archived, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<AssignmentListing>("/api/assignments", { query }),
  /** Every agent declared (the core's, the instance's), each with its assignments: files are read, so it is read once, never polled. */
  agents: () => gateway<AgentListing>("/api/agents"),
  /** One agent, its assignments and its versions: its file is read, so it is read once, never polled. */
  agent: (id: string) => gateway<AgentDetail>(`/api/agents/${encodeURIComponent(id)}`),
  /** A page of the agent's assignments (`among`: own, given, received; `version`: only those born of it, with `own` and `received`; `partner`: only those with that agent, never with `own`), newest first, with how many there are in all: on demand, when its tab is shown. */
  agentAssignments: (id: string, query: { among: string; limit: number; offset: number; partner?: string; version?: number }) => gateway<AgentAssignments>(`/api/agents/${encodeURIComponent(id)}/assignments`, { query }),
  /** Its delegations by partner, over the whole history, in one read: how many each way and a line per partner, the most delegations first (no session read). */
  agentDelegations: (id: string) => gateway<AgentDelegations>(`/api/agents/${encodeURIComponent(id)}/delegations`),
  /** What a session of the agent costs over a window (`since`, `until`: days; none: its last 30 days): on demand, when its window changes. */
  costs: (id: string, query: Record<string, string> = {}) => gateway<AgentCosts>(`/api/agents/${encodeURIComponent(id)}/costs`, { query }),
  /** What the agent did with its skills over all its sessions (reads their streams: on demand, while its tab is shown). */
  skillUsage: (id: string) => gateway<SkillUsage[]>(`/api/agents/${encodeURIComponent(id)}/skills/usage`),
  /** Every skill (the instance's, pulled, offered by a library), those installed on `agent` marked; one skill to read (its SKILL.md, its files, its update). */
  catalogue: (agent: string) => gateway<LibrarySkill[]>("/api/skills", { query: { agent } }),
  skill: (name: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}`),
  /** Skills installed on an agent (one a library offers pulled first), or uninstalled (404: a name no library holds): its file is written. */
  /** A conversation's session retitled by the Director (its title is his: the agent does not overwrite it). */
  annotate: (session: string, title: string) => gateway<Schemas["SessionView"]>(`/api/sessions/${encodeURIComponent(session)}/annotate`, { method: "POST", body: { title } }),
  /** The Director writes the agent's role and description (an empty one removes its key); the agent as it is now, 422 when its file cannot be edited so. */
  /** The harness, the model and the effort of an agent, set in its file: a field left out is not touched, an empty one is « the default »; the agent and what a switch of harness dropped (409 HARNESS: it cannot launch). */
  edit: (id: string, body: { harness?: string; model?: string; effort?: string }) => gateway<AgentEdited>(`/api/agents/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  setTitle: (id: string, title: string, description: string) => gateway<AgentView>(`/api/agents/${encodeURIComponent(id)}/title`, { method: "PUT", body: { title, description } }),
  /** The personas of the instance, each with who plays it; one agent cast (409 HELD: another plays it; an empty word: none), a persona written, renamed (409 EXISTS) or removed (409 HELD). */
  personas: () => gateway<PersonaView[]>("/api/personas"),
  cast: (id: string, persona: string) => gateway<AgentView>(`/api/agents/${encodeURIComponent(id)}/persona`, { method: "PUT", body: { persona } }),
  createPersona: (body: { name: string; face: string; personality: string }) => gateway<PersonaView>("/api/personas", { method: "POST", body }),
  writePersona: (word: string, body: { name: string; face: string; personality: string }) => gateway<PersonaView>(`/api/personas/${encodeURIComponent(word)}`, { method: "PUT", body }),
  renamePersona: (word: string, to: string) => gateway<PersonaView>(`/api/personas/${encodeURIComponent(word)}/rename`, { method: "POST", body: { to } }),
  dropPersona: (word: string) => gateway<unknown>(`/api/personas/${encodeURIComponent(word)}`, { method: "DELETE" }),
  install: (id: string, skills: string[]) => gateway<Installed>(`/api/agents/${encodeURIComponent(id)}/skills`, { method: "POST", body: { skills } }),
  uninstall: (id: string, skills: string[]) => gateway<Installed>(`/api/agents/${encodeURIComponent(id)}/skills/remove`, { method: "POST", body: { skills } }),
  /** The libraries plugged in, one plugged in (422: a folder, or one with no skill), unplugged (409: an agent installs one of its skills), their copies read again. */
  sources: () => gateway<SkillSource[]>("/api/skills/sources"),
  sourcesUsage: () => gateway<SkillSource[]>("/api/skills/sources/usage"),
  plug: (source: string) => gateway<SkillSource>("/api/skills/sources", { method: "POST", body: { source } }),
  unplug: (source: string) => gateway<unknown>("/api/skills/sources/remove", { method: "POST", body: { source } }),
  refreshSources: () => gateway<SkillSource[]>("/api/skills/sources/update", { method: "POST", body: { source: "" } }),
  /** Skills pulled, moved to their update (none: each that has one), out of the catalogue (409: an agent installs one): the names acted on (ADR 0077). */
  pull: (skills: string[]) => gateway<string[]>("/api/skills/pull", { method: "POST", body: { skills } }),
  upgrade: (skills: string[]) => gateway<string[]>("/api/skills/upgrade", { method: "POST", body: { skills } }),
  drop: (skills: string[]) => gateway<string[]>("/api/skills/drop", { method: "POST", body: { skills } }),
  /** The avatars the sources offer and the instance has pulled; some pulled (404: no source offers it, 422: no raster image or over 2 MiB, 409: it is there already): the names. */
  avatars: () => gateway<AvatarView[]>("/api/avatars"),
  /** The personas the sources offer, each `own`, `pulled` or `offered` with its `update` (the file is read in the copy: shown, never polled); some pulled with their avatar at the version shown (404 a word no source offers, 422 a face the source lacks, 409 it is there or the source moved); one pulled that changed in its source replaced or kept (the cast is never touched; 409 when it did not). */
  offeredPersonas: () => gateway<PersonaView[]>("/api/personas/offered"),
  pullPersonas: (words: string[], version = "") => gateway<string[]>("/api/personas/pull", { method: "POST", body: { words, version } }),
  choosePersona: (word: string, choice: "replace" | "keep") => gateway<unknown>(`/api/personas/${encodeURIComponent(word)}/${choice}`, { method: "POST" }),
  /** The agent templates (the package's and the sources'), what pulling one would write and grant (written nowhere), and the pull of exactly that version (404, 409 MOVED or already pulled, 422 a file no agent or a command the CLI lacks). */
  templates: () => gateway<TemplateView[]>("/api/templates"),
  previewTemplate: (word: string, source: string) => gateway<AgentPreview>(`/api/templates/${encodeURIComponent(word)}/preview`, { query: { source } }),
  pullTemplate: (word: string, source: string, version: string, pins: Record<string, string> = {}) => gateway<TemplateView>(`/api/templates/${encodeURIComponent(word)}/pull`, { method: "POST", body: { source, version, pins } }),
  pullAvatars: (avatars: string[], collection = "") => gateway<string[]>("/api/avatars/pull", { method: "POST", body: collection ? { avatars, collection } : { avatars } }),
  /** An avatar pulled that changed in its source (the Director alone; 409: it did not): the source's image written over the instance's, or kept
   * as it is; the version moves either way. */
  chooseAvatar: (name: string, choice: "replace" | "keep") => gateway<unknown>(`/api/avatars/${encodeURIComponent(name)}/${choice}`, { method: "POST" }),
  /** A skill of the instance written from nothing, a pulled one made its own, the SKILL.md of one of its own edited: the skill as it is now. */
  writeSkill: (name: string, description: string) => gateway<SkillDetail>("/api/skills/write", { method: "POST", body: { name, description } }),
  unlockSkill: (name: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}/unlock`, { method: "POST" }),
  ownSkill: (name: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}/own`, { method: "POST" }),
  editSkill: (name: string, text: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}`, { method: "PUT", body: { text } }),
  /** The text of an agent's instructions with the fingerprint of its file; the Director's write, which gives the fingerprint back (409: the file moved since). */
  instructions: (id: string) => gateway<Instructions>(`/api/agents/${encodeURIComponent(id)}/instructions`),
  editInstructions: (id: string, text: string, fingerprint: string, message = "") => gateway<Instructions>(`/api/agents/${encodeURIComponent(id)}/instructions`, { method: "PUT", body: { text, fingerprint, message } }),
  /** The paths an agent keeps and the Markdown documents under them (files are read: on demand, while its tab is shown); one document's text; the Director's edit. */
  documents: (id: string) => gateway<DocumentList>(`/api/agents/${encodeURIComponent(id)}/documents`),
  document: (id: string, path: string) => gateway<DocumentRead>(`/api/agents/${encodeURIComponent(id)}/documents/read`, { query: { path } }),
  editDocument: (id: string, path: string, text: string) => gateway<DocumentRead>(`/api/agents/${encodeURIComponent(id)}/documents`, { method: "PUT", body: { path, text } }),
  /** The Director asks it to learn from the assignments `body` chooses: what it opens, followed on its own page (404: unknown agent; 409: nothing to read, or a refusal of what it opens). */
  learn: (id: string, body: Learning) => gateway<Schemas["CardView"]>(`/api/agents/${encodeURIComponent(id)}/learn`, { method: "POST", body }),
  /** A message from the Director to the agent, in the conversation `talk` names, a new one, or by default the newest not archived (ADR 0050). */
  talk: (id: string, text: string, talk: AgentTalk = {}, files: { name: string; data: string }[] = []) =>
    gateway<Schemas["Told"]>(`/api/agents/${encodeURIComponent(id)}/conversations`, { method: "POST", body: { text, files, ...talk } }),
  /** A message from the Director to the instance's steward ABOUT the agent, in the thread `talk` names (`agent-<id>…`), a new one, or by default the newest not archived. */
  discuss: (id: string, text: string, talk: AgentTalk = {}, files: { name: string; data: string }[] = []) =>
    gateway<Schemas["Told"]>(`/api/agents/${encodeURIComponent(id)}/discuss`, { method: "POST", body: { text, files, ...talk } }),
  /** A conversation, by its session's id (the Session brick's route): its runs and its messages, light, read again while its panel is open. */
  conversation: (session: string) => gateway<Schemas["Detail"]>(`/api/sessions/${encodeURIComponent(session)}`, { query: { steps: 0 } }),
  /** What its runs said and did (dearer: read when a run starts or ends, and while one goes). */
  conversationTrace: (session: string) => gateway<Schemas["Trace"]>(`/api/sessions/${encodeURIComponent(session)}/trace`),
});
