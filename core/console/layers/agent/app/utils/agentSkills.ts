// The instance's skills in the console, without Vue or Nuxt (ADR 0066, ADR 0077): the gateway's shapes, the tabs of the page Skills, and
// how a skill's state, its agents, its use and a library are said.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import { dayOf } from "../../../../app/utils/format.ts";

export type SkillUsage = Schemas["SkillUsage"];
export type LibrarySkill = Schemas["LibrarySkill"];
export type SkillDetail = Schemas["SkillDetail"];
export type SkillSource = Schemas["SkillSource"];
export type Installed = Schemas["Installed"];

/** How much an agent used a skill: « jamais utilisé », or its calls and when the last one was. */
export const skillUse = (u: Pick<SkillUsage, "calls" | "never_used" | "last_used">, zone: string): string =>
  u.never_used ? "jamais utilisé" : `${u.calls} appel${u.calls > 1 ? "s" : ""} · dernier ${u.last_used ? dayOf(u.last_used, zone) : "—"}`;

/** What is wrong with an installed skill, if anything: it is neither pulled nor the instance's, so a session of the agent lacks it. */
export const skillProblem = (u: Pick<SkillUsage, "installed" | "in_catalogue">): string =>
  u.installed && !u.in_catalogue ? "ni tiré, ni un skill de l'instance : une session n'en dispose pas (tirez-le)" : "";

/** The skills of the catalogue not installed yet on the agent: what the Director may install (one a library offers is pulled first). */
export const installable = (catalogue: readonly LibrarySkill[]): LibrarySkill[] => catalogue.filter((s) => !s.installed);

/** A source as the Director wrote it, trimmed; empty when there is nothing to plug. */
export const toSourceRequest = (text: string): string => text.trim();

/** A library in a line: its source, the version its copy is at, how many skills it offers; or what is wrong with it. */
export const sourceLine = (s: Pick<SkillSource, "source" | "commit" | "skills" | "problem">): string =>
  s.problem ? `${s.source} · ${s.problem}` : `${s.source} · @${s.commit} · ${s.skills} skill${s.skills > 1 ? "s" : ""}`;

/** A skill's state as a pill: the instance's own (made its own from a library, or written), pulled at its version, or to pull. */
export function skillState(s: Pick<LibrarySkill, "state" | "version" | "origin">): { label: string; tone: Tone } {
  if (s.state === "own") return { label: s.origin ? `fait sien · depuis ${s.origin}` : "de l'instance", tone: "active" };
  if (s.state === "pulled") return { label: `tiré · ${s.version}`, tone: "ok" };
  return { label: "à tirer", tone: "neutral" };
}

/** What a skill's update is: a newer version to apply to one pulled, what its library did since for one made the instance's own. */
export const skillUpdate = (s: Pick<LibrarySkill, "state" | "version" | "update">): string =>
  !s.update ? "" : s.state === "pulled" ? `${s.version} → ${s.update}` : `sa bibliothèque a bougé : ${s.update}`;

/** The agents a skill is installed on, in a few words. */
export const skillAgents = (s: Pick<LibrarySkill, "agents">): string => (s.agents.length ? `sur ${s.agents.join(", ")}` : "sur aucun agent");

/** The skills pulled with an update to apply: the tab Mises à jour. */
export const skillUpdates = (catalogue: readonly LibrarySkill[]): LibrarySkill[] => catalogue.filter((s) => s.state === "pulled" && !!s.update);

/** The skills the instance has: its own and those it pulled (what an agent may be given without pulling anything). */
export const skillsHeld = (catalogue: readonly LibrarySkill[]): LibrarySkill[] => catalogue.filter((s) => s.state !== "library");

/** What a library offers that the instance has not pulled: what the Director chooses from once it is plugged. */
export const skillsOffered = (catalogue: readonly LibrarySkill[], source: string): LibrarySkill[] =>
  catalogue.filter((s) => s.source === source && s.state === "library");

export type SkillsFilter = "all" | "mine" | "library";
/** The catalogue as the Director narrows it: by a word of its name or description, and to the skills the instance has or to those to pull. */
export const skillsFiltered = (catalogue: readonly LibrarySkill[], text: string, filter: SkillsFilter): LibrarySkill[] => {
  const word = text.trim().toLowerCase();
  return catalogue.filter((s) => (filter === "all" || (filter === "library") === (s.state === "library"))
    && (!word || `${s.name} ${s.description}`.toLowerCase().includes(word)));
};

/** A skill's page, by its name. */
export const skillPath = (name: string) => `/skills/${encodeURIComponent(name)}`;

/** A SKILL.md without its head (its name and description, which the page says apart): what is read as Markdown. */
export const skillBody = (text: string): string => text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");

/** An agent a skill may be installed on: its id, and its name as a person reads it (its id when it has none). */
export interface SkillCandidate { id: string; name: string }
/** The agents a skill may be installed on: those the instance's files declare (installing writes the file). */
export const skillCandidates = (listing: { agents: readonly { id: string; name: string; declared_by: readonly string[] }[] } | null | undefined): SkillCandidate[] =>
  (listing?.agents ?? []).filter((a) => a.declared_by.includes("instance")).map((a) => ({ id: a.id, name: a.name || a.id }));

/** A skill to write, as the Director typed it. */
export const toNewSkill = (name: string, description: string) => ({ name: name.trim(), description: description.trim() });

export type SkillsTab = "catalogue" | "libraries" | "updates";
const TABS: readonly SkillsTab[] = ["catalogue", "libraries", "updates"];
/** The tab of the page Skills its address shows (the catalogue by default), and the address of a tab. */
export const skillsTab = (query: Record<string, unknown>): SkillsTab => TABS.find((t) => t === query.tab) ?? "catalogue";
export const skillsTabQuery = (tab: SkillsTab): Record<string, string> => (tab === "catalogue" ? {} : { tab });
/** The tabs with their counts. */
export const skillsTabs = (catalogue: readonly LibrarySkill[], sources: readonly SkillSource[]) => [
  { id: "catalogue" as const, label: `Catalogue (${catalogue.length})` },
  { id: "libraries" as const, label: `Bibliothèques (${sources.length})` },
  { id: "updates" as const, label: `Mises à jour (${skillUpdates(catalogue).length})` },
];
