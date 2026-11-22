// The instance's skills in the console, without Vue or Nuxt (ADR 0066, ADR 0077): the gateway's shapes, the tabs of the page Skills, and
// how a skill's state, its agents, its use and a library are said.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import type { AgentListing } from "./assignments.ts";
import { dayOf, type Tongue } from "../../../../app/utils/format.ts";

export type SkillUsage = Schemas["SkillUsage"];
export type LibrarySkill = Schemas["LibrarySkill"];
export type SkillDetail = Schemas["SkillDetail"];
export type SkillSource = Schemas["SkillSource"];
export type Installed = Schemas["Installed"];

/** How much an agent used a skill: « jamais utilisé », or its calls and when the last one was. */
export const skillUse = (u: Pick<SkillUsage, "calls" | "never_used" | "last_used">, zone: string, { t }: Tongue): string =>
  u.never_used ? t("agent.skill.never") : t("agent.skill.used", { n: u.calls, last: u.last_used ? dayOf(u.last_used, zone) : "—" });

/** What is wrong with an installed skill, if anything: it is neither pulled nor the instance's, so a session of the agent lacks it. */
export const skillProblem = (u: Pick<SkillUsage, "installed" | "in_catalogue">, { t }: Tongue): string =>
  u.installed && !u.in_catalogue ? t("agent.skill.gone") : "";

/** The skills of the catalogue not installed yet on the agent: what the Director may install (one a library offers is pulled first). */
export const installable = (catalogue: readonly LibrarySkill[]): LibrarySkill[] => catalogue.filter((s) => !s.installed);

/** A source as the Director wrote it, trimmed; empty when there is nothing to plug. */
export const toSourceRequest = (text: string): string => text.trim();

/** A library in a line: its source, the version its copy is at, how many skills it offers; or what is wrong with it. */
export const sourceLine = (s: Pick<SkillSource, "source" | "commit" | "skills" | "problem">, { t }: Tongue): string =>
  s.problem ? `${s.source} · ${s.problem}` : t("agent.skill.library", { source: s.source, commit: s.commit, n: s.skills });

/** A skill's state as a pill: the instance's own (made its own from a library, or written), pulled at its version, or to pull. */
export function skillState(s: Pick<LibrarySkill, "state" | "version" | "origin">, { t }: Tongue): { label: string; tone: Tone } {
  if (s.state === "own") return { label: s.origin ? t("agent.skill.ownFrom", { origin: s.origin }) : t("agent.skill.ownInstance"), tone: "active" };
  if (s.state === "pulled") return { label: t("agent.skill.pulled", { version: s.version }), tone: "ok" };
  return { label: t("agent.skill.toPull"), tone: "neutral" };
}

/** What a skill's update is: a newer version to apply to one pulled, what its library did since for one made the instance's own. */
export const skillUpdate = (s: Pick<LibrarySkill, "state" | "version" | "update">, { t }: Tongue): string =>
  !s.update ? "" : s.state === "pulled" ? `${s.version} → ${s.update}` : t("agent.skill.libraryMoved", { update: s.update });

export type SkillHolder = { id: string; name: string; department: string; persona: { id: string; name: string; has_face: boolean }; known: boolean };

/** The agents holding a skill, as the listing knows them: by name, sorted, with their department and face; an id with no agent comes last, as its id. */
export function skillHolders(ids: readonly string[], listing: AgentListing | null | undefined): SkillHolder[] {
  const holders = ids.map((id): SkillHolder => {
    const a = listing?.agents.find((x) => x.id === id);
    return a
      ? { id, name: a.name, department: a.department, persona: { id, name: a.name, has_face: !!a.face }, known: true }
      : { id, name: id, department: "", persona: { id, name: id, has_face: false }, known: false };
  });
  return [...holders.filter((h) => h.known).sort((a, b) => a.name.localeCompare(b.name)), ...holders.filter((h) => !h.known)];
}

/** The agents a skill is installed on, in a few words: their names. */
export const skillAgents = (s: Pick<LibrarySkill, "agents">, listing: AgentListing | null | undefined, { t }: Tongue): string =>
  (s.agents.length ? t("agent.skill.onAgents", { agents: skillHolders(s.agents, listing).map((h) => h.name).join(", ") }) : t("agent.skill.onNone"));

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

/** The skills of a folder of a section; `label` is empty for the root, or when the library has but one folder. */
export interface SkillsFolder {
  label: string;
  skills: LibrarySkill[];
}

/** A part of the catalogue: skills/, a plugged library, or a library no longer plugged whose skills are still pulled. */
export interface SkillsSection {
  source: string;
  kind: "instance" | "library" | "unplugged";
  library: SkillSource | null;
  /** What the search and the filter leave, by name. */
  skills: LibrarySkill[];
  /** `skills` by folder: the root's first (no label), then the folders by name, their skills by name; a folder left empty is left out. A label is
   *  only said when the whole library holds two folders or more (the root counting for one), and without the prefix all its folders share. */
  folders: SkillsFolder[];
  /** The counts of `skills`: pulled, offered by the library, the instance's own. */
  pulled: number;
  offered: number;
  own: number;
  /** The library's skills the catalogue shows under another source (a name taken, or one made the instance's own); 0 for a library with a problem. */
  elsewhere: number;
}

const byName = (a: LibrarySkill, b: LibrarySkill) => a.name.localeCompare(b.name);
const OWN_SOURCE = "skills/";

/** The segments every folder of a library shares, from the start: never a part of a segment, never a whole folder (it would have no label left). */
const sharedPrefix = (folders: readonly string[]): number => {
  const parts = folders.filter(Boolean).map((f) => f.split("/"));
  const first = parts[0] ?? [];
  const room = Math.min(...parts.map((p) => p.length - 1), first.length);
  let n = 0;
  while (n < room && parts.every((p) => p[n] === first[n])) n++;
  return n;
};

/** A section's skills by folder: the labels are decided on `whole`, the library unfiltered, so they do not move while the Director types. */
function foldersOf(whole: readonly LibrarySkill[], shown: readonly LibrarySkill[]): SkillsFolder[] {
  const distinct = [...new Set(whole.map((s) => s.folder))];
  const named = distinct.length > 1;
  const cut = named ? sharedPrefix(distinct) : 0;
  const groups = new Map<string, LibrarySkill[]>();
  for (const s of shown) groups.set(s.folder, [...(groups.get(s.folder) ?? []), s]);
  return [...groups.entries()].sort(([a], [b]) => (a === "" ? -1 : b === "" ? 1 : a.localeCompare(b)))
    .map(([folder, skills]) => ({ label: named ? folder.split("/").slice(cut).join("/") : "", skills: skills.sort(byName) }));
}

/**
 * The catalogue in sections (it takes it whole: the homonyms are counted on it, unfiltered): skills/ first, then each plugged library in the
 * order of `sources`, then one section per source no longer plugged. A skill is in one section, the first of its source. The search and the
 * filter apply first; a section left empty is hidden, but skills/ stays, empty, when the instance has none of its own, with no filter and no word.
 */
export function skillsGrouped(catalogue: readonly LibrarySkill[], sources: readonly SkillSource[], text: string, filter: SkillsFilter): SkillsSection[] {
  const shown = skillsFiltered(catalogue, text, filter);
  const plugged = new Set(sources.map((s) => s.source));
  const gone = [...new Set(catalogue.filter((s) => s.state !== "own" && !plugged.has(s.source)).map((s) => s.source))].sort();
  // Which skills each section takes, in order, of a list: the same rule for the whole catalogue (the folders' labels) and for the result.
  const parts: { source: string; kind: SkillsSection["kind"]; library: SkillSource | null; of: (s: LibrarySkill) => boolean }[] = [
    { source: OWN_SOURCE, kind: "instance", library: null, of: (s) => s.state === "own" },
    ...sources.map((l) => ({ source: l.source, kind: "library" as const, library: l, of: (s: LibrarySkill) => s.state !== "own" && s.source === l.source })),
    ...gone.map((source) => ({ source, kind: "unplugged" as const, library: null, of: (s: LibrarySkill) => s.state !== "own" && s.source === source })),
  ];
  const split = (list: readonly LibrarySkill[]) => {
    const taken = new Set<string>();
    return parts.map((p) => list.filter((s) => !taken.has(s.name) && p.of(s) && taken.add(s.name)));
  };
  const wholes = split(catalogue);
  const mine = split(shown);
  const bare = !catalogue.some((s) => s.state === "own") && filter === "all" && !text.trim();
  return parts.map((p, i): SkillsSection => {
    const skills = [...mine[i]!].sort(byName);
    const count = (state: LibrarySkill["state"]) => skills.filter((s) => s.state === state).length;
    const held = p.library && !p.library.problem ? catalogue.filter((s) => s.source === p.library!.source).length : 0;
    return { source: p.source, kind: p.kind, library: p.library, skills, folders: foldersOf(wholes[i]!, skills), pulled: count("pulled"), offered: count("library"), own: count("own"),
      elsewhere: p.library && !p.library.problem ? Math.max(0, p.library.skills - held) : 0 };
  }).filter((s) => s.skills.length || (s.kind === "instance" && bare));
}

/** A skill's page, by its name. */
export const skillPath = (name: string) => `/skills/${encodeURIComponent(name)}`;

/** A SKILL.md without its head (its name and description, which the page says apart): what is read as Markdown. */
export const skillBody = (text: string): string => text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");

/** An agent a skill may be installed on: its id, and its name as a person reads it (`shown`, never its id). */
export interface SkillCandidate { id: string; name: string }
/** The agents a skill may be installed on: those the instance's files declare (installing writes the file). */
export const skillCandidates = (listing: { agents: readonly { id: string; shown: string; declared_by: readonly string[] }[] } | null | undefined): SkillCandidate[] =>
  (listing?.agents ?? []).filter((a) => a.declared_by.includes("instance")).map((a) => ({ id: a.id, name: a.shown }));

/** A skill to write, as the Director typed it. */
export const toNewSkill = (name: string, description: string) => ({ name: name.trim(), description: description.trim() });

export type SkillsTab = "catalogue" | "libraries" | "updates";
const TABS: readonly SkillsTab[] = ["catalogue", "libraries", "updates"];
/** The tab of the page Skills its address shows (the catalogue by default), and the address of a tab. */
export const skillsTab = (query: Record<string, unknown>): SkillsTab => TABS.find((t) => t === query.tab) ?? "catalogue";
export const skillsTabQuery = (tab: SkillsTab): Record<string, string> => (tab === "catalogue" ? {} : { tab });
/** The tabs with their counts. */
export const skillsTabs = (catalogue: readonly LibrarySkill[], sources: readonly SkillSource[], { t }: Tongue) => [
  { id: "catalogue" as const, label: t("agent.skillsPage.tabCatalogue", { n: catalogue.length }) },
  { id: "libraries" as const, label: t("agent.skillsPage.tabLibraries", { n: sources.length }) },
  { id: "updates" as const, label: t("agent.skillsPage.tabUpdates", { n: skillUpdates(catalogue).length }) },
];
