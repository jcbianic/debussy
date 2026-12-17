// The gateway's relay for the instance: a function per route, no rule. The shapes are in utils/instance.ts.
import type { Persona } from "~/utils/persona";
import type { Schemas } from "~/utils/gateway.gen";
import type { About, DirectorPersona, Instance, InstanceRepository, InstanceExtension, InstanceInvited, InstanceLogins, InstanceSetup, InstanceSteward, InstanceArtifactsFirst, InstanceConsoleCommand, InstanceShortcuts, InstanceTold, UpdateCheck, Upkeep, Waiting } from "../utils/instance";
type Upload = { name: string; data: string };   // a file as the gateway takes it, in base64 (ADR 0080)

export const useInstanceApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  about: () => gateway<About>("/api/instance"),
  /** The last check of the updates (the gateway checks on its own, at start then every 6 h); `fresh`: a check now, which
   * queries Debussy's repository (a few seconds). */
  update: (fresh = false) => gateway<UpdateCheck>("/api/instance/update", { query: fresh ? { fresh: true } : {} }),
  /** Where the instance's folder stands against the branch it follows: read locally (git, no network); `fresh`: a fetch first (at most one a minute, a few seconds). */
  repository: (fresh = false) => gateway<InstanceRepository>("/api/instance/repository", { query: fresh ? { fresh: true } : {} }),
  /** The upkeep: its sessions, its definition, the restart, the pause, and what waits for the Director (computed by the domain). */
  upkeep: () => gateway<Upkeep>("/api/instance/upkeep"),
  /** What waits in the draft (a read of files, outside the ledger), and how the last publication went. */
  draft: () => gateway<Waiting>("/api/instance/draft"),
  /** Ask the `debussy start` that runs to publish the draft (202; the Director's alone); 409 `NOTHING_TO_PUBLISH`. */
  publishDraft: () => gateway<Waiting>("/api/instance/draft/publish", { method: "POST" }),
  /** The instance's conversations in one call (the ledger alone): the Director's, the working boards' and the steward's, each assignment carrying whose turn it is (`hand`). */
  conversations: () => gateway<Schemas["Conversations"]>("/api/instance/conversations"),
  /** The assignment of the instance's steward, by its name; 404 until a first session of the instance has made it born. */
  steward: () => gateway<InstanceSteward>("/api/assignments/instance-steward"),
  /** Who speaks for an assignment (its `key`, `assignment:<id>`): its agent's name, face and function. */
  assignmentPersona: (key: string) => gateway<Persona | null>(`/api/assignments/${encodeURIComponent(key)}/persona`),
  /** The scene of the waiting screen the instance declares, checked and rewritten by the core; `scene: null`: it declares none (the lake); 422 `BAD_CURTAIN`: refused (the lake too). */
  curtain: () => gateway<Schemas["CurtainView"]>("/api/instance/curtain"),
  /** Does the Product answer? Checked now (a few seconds): read as the page opens and on demand, never on a tick. */
  /** A new session of the instance: its brief, then the text (which may be empty). */
  start: (text: string, files: Upload[] = []) => gateway<InstanceTold>("/api/instance/sessions", { method: "POST", body: { text, ...(files.length ? { files } : {}) } }),
  /** The extensions the instance declares and how each loaded (as at its start). */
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
  /** The artifact types the instance's `[artifacts] first` puts first on every board, as its debussy.toml says them now, or why it does not read. */
  artifactsFirst: () => gateway<InstanceArtifactsFirst>("/api/instance/artifacts"),
  /** The console's shortcuts the instance chooses, as its debussy.toml says them now (no restart: read at each ask). */
  shortcuts: () => gateway<InstanceShortcuts>("/api/instance/shortcuts"),
  /** The Director's shortcuts, by command id, written over the file's `[shortcuts]` tables. */
  setShortcuts: (chosen: Record<string, string[]>) => gateway<InstanceShortcuts>("/api/instance/shortcuts", { method: "PUT", body: { chosen } }),
  /** A new session of the instance on its shortcuts: told their grammar and the console's commands, then the text. */
  startShortcuts: (text: string, commands: InstanceConsoleCommand[], files: Upload[] = []) =>
    gateway<InstanceTold>("/api/instance/shortcuts/sessions", { method: "POST", body: { text, commands, ...(files.length ? { files } : {}) } }),
  /** A new icon, the image as the body: written in the instance's folder and named in its definition, as the file now says it. */
  setIcon: (image: Blob) =>
    gateway<Instance>("/api/instance/icon", { method: "PUT", body: image, headers: { "content-type": image.type || "application/octet-stream" } }),
  /** The logins and their state, and whether the browser is at the hub's machine (the only place they are managed from). */
  logins: () => gateway<InstanceLogins>("/api/director/logins"),
  /** An invitation, from the hub's machine alone: its secret (the console composes the link); 409 `NOT_AT_HUB`, `ACTIVE`, `REVOKED`; 422 `LOGIN`, `NAME`. */
  invite: (login: string, name: string) => gateway<InstanceInvited>(`/api/director/logins/${encodeURIComponent(login)}/invite`, { method: "POST", body: { name } }),
  /** A revocation, from the hub's machine alone: the logins as they stand after it; 409 `NOT_AT_HUB`, `LAST_LOGIN` (the last active login is reset, never revoked); 404 `LOGIN`. */
  revoke: (login: string) => gateway<InstanceLogins>(`/api/director/logins/${encodeURIComponent(login)}/revoke`, { method: "POST" }),
  /** How the Director is shown (their login's name, else « Directeur », and whether they have an image): read with the page. */
  persona: () => gateway<DirectorPersona>("/api/director/persona"),
  /** The Director's image, the image as the body (PNG, JPEG or WebP, 512 KB at most; the gateway refuses the rest). */
  setAvatar: (image: Blob) =>
    gateway<DirectorPersona>("/api/director/avatar", { method: "PUT", body: image, headers: { "content-type": image.type || "application/octet-stream" } }),
  clearAvatar: () => gateway<DirectorPersona>("/api/director/avatar", { method: "DELETE" }),
  /** Update Debussy (the Director alone): an installed Debussy's pin goes in the draft and is published as a pull request (T7), then the `debussy start` that runs prepares the new code while it serves (a checkout pulled; an
   * installed Debussy's pin moved to `version`, the last of its channel by default) and runs again on it. */
  apply: (version?: string) => gateway<{ subjects: string[] }>("/api/instance/update", { method: "POST", body: version ? { version } : undefined }),
});
