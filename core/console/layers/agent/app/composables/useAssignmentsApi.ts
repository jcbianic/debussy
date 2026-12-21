import type { LibrarySkill, SkillDetail, SkillSource, SkillUsage } from "../utils/agentSkills";
import type { DocumentList, DocumentRead } from "../utils/agentDocuments";
import type { ConnectorCatalogue, ConnectorPage, StrictPlan } from "../utils/agentConnectors";
import type { Instructions } from "../utils/agentInstructions";
import type { PersonaView, AgentAssignments, AgentCosts, AgentDetail, AgentEdit, AgentEdited, AgentListing, AgentTalk, AssignmentListing, Learning } from "../utils/assignments";
import type { AgentDelegations } from "../utils/agentDelegations";
import type { AgentPreview, AvatarView, TemplateView } from "../utils/library";
import type { Schemas } from "~/utils/gateway.gen";

export const useAssignmentsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  list: (query: Record<string, string | number> = {}) => gateway<AssignmentListing>("/api/assignments", { query }),
  /** files are read, so once, never polled */
  agents: () => gateway<AgentListing>("/api/agents"),
  /** files are read: shown, never polled */
  connectors: () => gateway<ConnectorCatalogue>("/api/connectors"),
  strictPlan: (id: string, keep: readonly string[]) => gateway<StrictPlan | null>(`/api/agents/${encodeURIComponent(id)}/strict`, { query: { keep: [...keep] } }),
  connector: (name: string) => gateway<ConnectorPage>(`/api/connectors/${encodeURIComponent(name)}`),
  /** its file is read, so once, never polled */
  agent: (id: string) => gateway<AgentDetail>(`/api/agents/${encodeURIComponent(id)}`),
  /** A page of the agent's assignments (`among`: own, given, received; `version`: only those born of it, with `own` and `received`; `partner`: only those with that agent, never with `own`), newest first, with how many there are in all: on demand, when its tab is shown. */
  agentAssignments: (id: string, query: { among: string; limit: number; offset: number; partner?: string; version?: number }) => gateway<AgentAssignments>(`/api/agents/${encodeURIComponent(id)}/assignments`, { query }),
  agentDelegations: (id: string) => gateway<AgentDelegations>(`/api/agents/${encodeURIComponent(id)}/delegations`),
  costs: (id: string, query: Record<string, string> = {}) => gateway<AgentCosts>(`/api/agents/${encodeURIComponent(id)}/costs`, { query }),
  skillUsage: (id: string) => gateway<SkillUsage[]>(`/api/agents/${encodeURIComponent(id)}/skills/usage`),
  catalogue: (agent: string) => gateway<LibrarySkill[]>("/api/skills", { query: { agent } }),
  skill: (name: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}`),
  /** The one write of an agent, the Director's: a field left out is not touched, an empty one is « the default ». Its harness, model and effort
   *  (409 HARNESS: it cannot launch), its role and description, its instructions under the fingerprint they were read with (409 CHANGED: the
   *  file moved since), the skills it installs and uninstalls (404: a name no library holds), the persona that plays it ("": none; 409 HELD:
   *  another plays it). The agent as it is now, what a switch of harness dropped, its instructions and skills when written; 422 when its file
   *  cannot be edited so. */
  edit: (id: string, body: AgentEdit) => gateway<AgentEdited>(`/api/agents/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  personas: () => gateway<PersonaView[]>("/api/personas"),
  createPersona: (body: { name: string; face: string; personality: string }) => gateway<PersonaView>("/api/personas", { method: "POST", body }),
  writePersona: (word: string, body: { name: string; face: string; personality: string }) => gateway<PersonaView>(`/api/personas/${encodeURIComponent(word)}`, { method: "PUT", body }),
  renamePersona: (word: string, to: string) => gateway<PersonaView>(`/api/personas/${encodeURIComponent(word)}/rename`, { method: "POST", body: { to } }),
  dropPersona: (word: string) => gateway<unknown>(`/api/personas/${encodeURIComponent(word)}`, { method: "DELETE" }),
  /** The libraries plugged in, one plugged in (422: a folder, or one with no skill), unplugged (409: an agent installs one of its skills), their copies read again. */
  sources: () => gateway<SkillSource[]>("/api/skills/sources"),
  sourcesUsage: () => gateway<SkillSource[]>("/api/skills/sources/usage"),
  plug: (source: string) => gateway<SkillSource>("/api/skills/sources", { method: "POST", body: { source } }),
  unplug: (source: string) => gateway<unknown>("/api/skills/sources/remove", { method: "POST", body: { source } }),
  refreshSources: (source = "") => gateway<SkillSource[]>("/api/skills/sources/update", { method: "POST", body: { source } }),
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
  templates: () => gateway<TemplateView[]>("/api/templates"),
  previewTemplate: (word: string, source: string) => gateway<AgentPreview>(`/api/templates/${encodeURIComponent(word)}/preview`, { query: { source } }),
  pullTemplate: (word: string, source: string, version: string, pins: Record<string, string> = {}) => gateway<TemplateView>(`/api/templates/${encodeURIComponent(word)}/pull`, { method: "POST", body: { source, version, pins } }),
  pullAvatars: (avatars: string[], collection = "") => gateway<string[]>("/api/avatars/pull", { method: "POST", body: collection ? { avatars, collection } : { avatars } }),
  /** An avatar pulled that changed in its source (the Director alone; 409: it did not): the source's image written over the instance's, or kept
   * as it is; the version moves either way. */
  chooseAvatar: (name: string, choice: "replace" | "keep") => gateway<unknown>(`/api/avatars/${encodeURIComponent(name)}/${choice}`, { method: "POST" }),
  writeSkill: (name: string, description: string) => gateway<SkillDetail>("/api/skills/write", { method: "POST", body: { name, description } }),
  unlockSkill: (name: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}/unlock`, { method: "POST" }),
  ownSkill: (name: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}/own`, { method: "POST" }),
  editSkill: (name: string, text: string) => gateway<SkillDetail>(`/api/skills/${encodeURIComponent(name)}`, { method: "PUT", body: { text } }),
  instructions: (id: string) => gateway<Instructions>(`/api/agents/${encodeURIComponent(id)}/instructions`),
  documents: (id: string) => gateway<DocumentList>(`/api/agents/${encodeURIComponent(id)}/documents`),
  document: (id: string, path: string) => gateway<DocumentRead>(`/api/agents/${encodeURIComponent(id)}/documents/read`, { query: { path } }),
  editDocument: (id: string, path: string, text: string) => gateway<DocumentRead>(`/api/agents/${encodeURIComponent(id)}/documents`, { method: "PUT", body: { path, text } }),
  learn: (id: string, body: Learning) => gateway<Schemas["CardView"]>(`/api/agents/${encodeURIComponent(id)}/learn`, { method: "POST", body }),
  /** A message from the Director to the agent, in the conversation `talk` names, a new one, or by default the newest not archived (ADR 0050). */
  talk: (id: string, text: string, talk: AgentTalk = {}, files: { name: string; data: string }[] = []) =>
    gateway<Schemas["Told"]>(`/api/agents/${encodeURIComponent(id)}/conversations`, { method: "POST", body: { text, files, ...talk } }),
  discuss: (id: string, text: string, talk: AgentTalk = {}, files: { name: string; data: string }[] = []) =>
    gateway<Schemas["Told"]>(`/api/agents/${encodeURIComponent(id)}/discuss`, { method: "POST", body: { text, files, ...talk } }),
});
