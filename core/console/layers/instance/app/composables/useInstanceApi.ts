import type { Persona } from "~/utils/persona";
import type { Schemas } from "~/utils/gateway.gen";
import type { PaletteOffer } from "../utils/palettes";
import type { StyleOffer } from "../utils/styles";
import type { About, DirectorPersona, Instance, InstanceAligned, InstanceRepository, InstanceExtension, InstanceInvited, InstanceLogins, InstanceSetup, InstanceSteward, InstanceArtifactsFirst, InstanceConsoleCommand, InstanceShortcuts, InstanceTold, UpdateCheck, Upkeep, Waiting } from "../utils/instance";
type Upload = { name: string; data: string };   // a file as the gateway takes it, in base64 (ADR 0080)

export const useInstanceApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  about: () => gateway<About>("/api/instance"),
  /** The palettes and the styles the sources offer: their files are read in the copies, so once, never polled. */
  palettes: () => gateway<PaletteOffer[]>("/api/palettes"),
  styles: () => gateway<StyleOffer[]>("/api/styles"),
  update: (fresh = false) => gateway<UpdateCheck>("/api/instance/update", { query: fresh ? { fresh: true } : {} }),
  /** Where the instance's folder stands against the branch it follows: read locally (git, no network); `fresh`: a fetch first (at most one a minute, a few seconds). */
  repository: (fresh = false) => gateway<InstanceRepository>("/api/instance/repository", { query: fresh ? { fresh: true } : {} }),
  upkeep: () => gateway<Upkeep>("/api/instance/upkeep"),
  draft: () => gateway<Waiting>("/api/instance/draft"),
  align: () => gateway<InstanceAligned>("/api/instance/align", { method: "POST" }),
  publishDraft: () => gateway<Waiting>("/api/instance/draft/publish", { method: "POST" }),
  conversations: () => gateway<Schemas["Conversations"]>("/api/instance/conversations"),
  conversationCounts: () => gateway<Schemas["ConversationCounts"]>("/api/instance/conversations/counts"),
  /** The assignment of the instance's steward, by its name; 404 until a first session of the instance has made it born. */
  steward: () => gateway<InstanceSteward>("/api/assignments/instance-steward"),
  assignmentPersona: (key: string) => gateway<Persona | null>(`/api/assignments/${encodeURIComponent(key)}/persona`),
  curtain: () => gateway<Schemas["CurtainView"]>("/api/instance/curtain"),
  /** Does the Product answer? Checked now (a few seconds): read as the page opens and on demand, never on a tick. */
  start: (text: string, files: Upload[] = []) => gateway<InstanceTold>("/api/instance/sessions", { method: "POST", body: { text, ...(files.length ? { files } : {}) } }),
  extensions: () => gateway<InstanceExtension[]>("/api/instance/extensions"),
  /** Where the instance stands in its setup (reads files: when the region is shown and after its acts, never on a period); 404 when Debussy runs bare. */
  setup: () => gateway<InstanceSetup>("/api/instance/setup"),
  /** The steward's proposal (ADR 0117): a new subject on the thread `setup`, told the Product and the steps; the text may be empty. */
  startSetup: (text: string, files: Upload[] = []) =>
    gateway<InstanceTold>("/api/instance/setup/sessions", { method: "POST", body: { text, ...(files.length ? { files } : {}) } }),
  /** A new session of the instance on its extensions, or on one (`extension`: its name): it edits debussy.toml, never the console. */
  startExtensions: (text: string, extension: string | null, files: Upload[] = []) =>
    gateway<InstanceTold>("/api/instance/extensions/sessions", { method: "POST", body: { text, extension, ...(files.length ? { files } : {}) } }),
  restart: () => gateway<{ asked_at: string }>("/api/instance/restart", { method: "POST" }),
  artifactsFirst: () => gateway<InstanceArtifactsFirst>("/api/instance/artifacts"),
  /** The console's shortcuts the instance chooses, as its debussy.toml says them now (no restart: read at each ask). */
  shortcuts: () => gateway<InstanceShortcuts>("/api/instance/shortcuts"),
  setShortcuts: (chosen: Record<string, string[]>) => gateway<InstanceShortcuts>("/api/instance/shortcuts", { method: "PUT", body: { chosen } }),
  startShortcuts: (text: string, commands: InstanceConsoleCommand[], files: Upload[] = []) =>
    gateway<InstanceTold>("/api/instance/shortcuts/sessions", { method: "POST", body: { text, commands, ...(files.length ? { files } : {}) } }),
  setIcon: (image: Blob) =>
    gateway<Instance>("/api/instance/icon", { method: "PUT", body: image, headers: { "content-type": image.type || "application/octet-stream" } }),
  /** The logins and their state, and whether the browser is at the hub's machine (the only place they are managed from). */
  logins: () => gateway<InstanceLogins>("/api/director/logins"),
  invite: (login: string, name: string) => gateway<InstanceInvited>(`/api/director/logins/${encodeURIComponent(login)}/invite`, { method: "POST", body: { name } }),
  /** A revocation, from the hub's machine alone: the logins as they stand after it; 409 `NOT_AT_HUB`, `LAST_LOGIN` (the last active login is reset, never revoked); 404 `LOGIN`. */
  revoke: (login: string) => gateway<InstanceLogins>(`/api/director/logins/${encodeURIComponent(login)}/revoke`, { method: "POST" }),
  /** How the Director is shown (their login's name, else « Directeur », and whether they have an image): read with the page. */
  persona: () => gateway<DirectorPersona>("/api/director/persona"),
  setAvatar: (image: Blob) =>
    gateway<DirectorPersona>("/api/director/avatar", { method: "PUT", body: image, headers: { "content-type": image.type || "application/octet-stream" } }),
  clearAvatar: () => gateway<DirectorPersona>("/api/director/avatar", { method: "DELETE" }),
  apply: (version?: string) => gateway<{ subjects: string[] }>("/api/instance/update", { method: "POST", body: version ? { version } : undefined }),
});
