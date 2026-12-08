// The instance's skills in the console, without Vue or Nuxt (ADR 0066, ADR 0077): the gateway's shapes, and how a skill's state, its
// agents and its use are said. The page Library's own (its tabs, its sources, its old addresses) is utils/library.ts.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import type { AgentListing } from "./assignments.ts";
import { dayOf, type Tongue } from "../../../../app/utils/format.ts";
import { libraryFits, libraryMatches, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";

export type SkillUsage = Schemas["SkillUsage"];
export type LibrarySkill = Schemas["LibrarySkill"];
export type SkillDetail = Schemas["SkillDetail"];
export type SkillSource = Schemas["SkillSource"];

/** How much an agent used a skill: « jamais utilisé », or its calls and when the last one was. */
export const skillUse = (u: Pick<SkillUsage, "calls" | "never_used" | "last_used">, zone: string, { t }: Tongue): string =>
  u.never_used ? t("agent.skill.never") : t("agent.skill.used", { n: u.calls, last: u.last_used ? dayOf(u.last_used, zone) : "—" });

/** One skill of an agent's tab, whatever says it exists: its catalogue line, its use, what is wrong with it. */
export interface AgentSkill {
  name: string;
  /** Its catalogue line (the agent's: `installed` is right); null when no source holds it. */
  skill: LibrarySkill | null;
  /** Null when it is neither installed nor ever called. */
  use: SkillUsage | null;
  installed: boolean;
  /** gone: installed, no source holds it; called: called, not installed. */
  problem: "" | "gone" | "called";
  /** Its folder, said only when its source holds two folders or more. */
  folder: string;
}

/** Why a session of the agent cannot call an installed skill: « non appelable : outil Skill absent »; empty when it can. */
export const skillUncallable = (u: Pick<SkillUsage, "uncallable">, { t }: Tongue): string =>
  u.uncallable === "no_tool" ? t("agent.skill.noTool") : u.uncallable === "human_only" ? t("agent.skill.humanOnly") : "";

/** The catalogue and the usage merged, one tile per name, sorted by name: the catalogue line says whether a skill is held, never `in_catalogue`. */
export function agentSkillTiles(catalogue: readonly LibrarySkill[], usage: readonly SkillUsage[]): AgentSkill[] {
  const lines = new Map(catalogue.map((s) => [s.name, s]));
  const uses = new Map(usage.map((u) => [u.name, u]));
  const folders = new Map<string, Set<string>>();
  for (const s of catalogue) folders.set(s.source, (folders.get(s.source) ?? new Set()).add(s.folder));
  return [...new Set([...lines.keys(), ...uses.keys()])].sort((a, b) => a.localeCompare(b)).map((name): AgentSkill => {
    const skill = lines.get(name) ?? null;
    const u = uses.get(name) ?? null;
    const installed = skill ? skill.installed : !!u?.installed;
    const called = !!u && !u.never_used;
    return { name, skill, use: installed || called ? u : null, installed,
      problem: installed && !skill ? "gone" : !installed && called ? "called" : "",
      folder: skill && (folders.get(skill.source)?.size ?? 0) > 1 ? skill.folder : "" };
  });
}

const OWN = "skills/";
const matches = (c: AgentSkill, text: string): boolean => libraryMatches(text, c.name, c.skill?.description);
const fromSource = (c: AgentSkill, source: string): boolean => source === "all" || c.skill?.source === source;

/** The skills in two groups, those installed then those to install, narrowed by the words of the name or description (case and accents aside) and by a source:
 *  `"all"`, `"skills/"` (the instance's) or a library. A tile no source holds passes with `"all"` alone. */
export const agentSkillGroups = (tiles: readonly AgentSkill[], text = "", source = "all"): { installed: AgentSkill[]; available: AgentSkill[] } => {
  const kept = tiles.filter((c) => matches(c, text) && fromSource(c, source));
  return { installed: kept.filter((c) => c.installed), available: kept.filter((c) => !c.installed) };
};

/** The options of the source filter: all, the instance's (always there), then each library the catalogue holds, by name; each counts the
 *  tiles the search leaves. */
export function agentSkillSources(tiles: readonly AgentSkill[], text: string): { id: string; label: string; count: number }[] {
  const libraries = [...new Set(tiles.flatMap((c) => (c.skill && c.skill.source !== OWN ? [c.skill.source] : [])))].sort((a, b) => a.localeCompare(b));
  const found = tiles.filter((c) => matches(c, text));
  return [{ id: "all", label: "", count: found.length }, { id: OWN, label: "", count: found.filter((c) => c.skill?.source === OWN).length },
    ...libraries.map((id) => ({ id, label: id, count: found.filter((c) => c.skill?.source === id).length }))];
}

/** The rows of the libraries: those of the usage (Utilisés read) when they are fresh, else the plain ones, read with the page: after an act,
 *  or while the usage is read, or when it failed or was not asked. The plain rows' « Utilisés » is null. */
export const skillsLibraryRows = (sources: SkillSource[], usage: SkillSource[] | null | undefined, reading: boolean): SkillSource[] =>
  usage && !reading ? usage : sources;

/** A skill's state as a pill: the instance's own (made its own from a library, or written), pulled at its version, or to pull. */
export function skillState(s: Pick<LibrarySkill, "state" | "version" | "origin">, { t }: Tongue): { label: string; tone: Tone } {
  if (s.state === "own") return { label: s.origin ? t("agent.skill.ownFrom", { origin: s.origin }) : t("agent.skill.ownInstance"), tone: "active" };
  if (s.state === "pulled") return { label: t("agent.skill.pulled", { version: s.version }), tone: "ok" };
  return { label: t("agent.skill.toPull"), tone: "neutral" };
}

/** What a plugin brings, before any install: « 1 skill, 3 hooks, 5 agents », in a fixed order, the non-zero kinds only; "" for a skill. */
export function skillBrings(s: Pick<LibrarySkill, "form" | "brings">, { t }: Tongue): string {
  const b = s.brings ?? {};
  if (s.form !== "plugin") return "";
  const parts = [
    b.skills ? t("agent.skills.brings.skills", { n: b.skills }) : "",
    b.hooks ? t("agent.skills.brings.hooks", { n: b.hooks }) : "",
    b.agents ? t("agent.skills.brings.agents", { n: b.agents }) : "",
    b.commands ? t("agent.skills.brings.commands", { n: b.commands }) : "",
    b.servers ? t("agent.skills.brings.servers", { n: b.servers }) : "",
    b.others ? t("agent.skills.brings.others", { n: b.others }) : "",
  ];
  return parts.filter(Boolean).join(", ");
}

/** What a skill's update is: a newer version to apply to one pulled, what its library did since for one made the instance's own. */
export const skillUpdate = (s: Pick<LibrarySkill, "state" | "version" | "update">, { t }: Tongue): string =>
  !s.update ? "" : s.state === "pulled" ? `${s.version} → ${s.update}` : t("agent.skill.libraryMoved", { update: s.update });

export type SkillHolder = { id: string; name: string; title: string; description: string; persona: { id: string; name: string; has_face: boolean }; known: boolean };

/** The agents holding a skill, as the listing knows them: by name, sorted, with their title, description and face; an id with no agent comes last, as its id. */
export function skillHolders(ids: readonly string[], listing: AgentListing | null | undefined): SkillHolder[] {
  const holders = ids.map((id): SkillHolder => {
    const a = listing?.agents.find((x) => x.id === id);
    return a
      ? { id, name: a.shown || a.name, title: a.title, description: a.description, persona: { id, name: a.name, has_face: !!a.face }, known: true }
      : { id, name: id, title: "", description: "", persona: { id, name: id, has_face: false }, known: false };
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
/** The catalogue as the Director narrows it: by the term (the fields of `skillMatch`), and to the skills the instance has or to those to pull. */
export const skillsFiltered = (catalogue: readonly LibrarySkill[], text: string, filter: SkillsFilter): LibrarySkill[] =>
  catalogue.filter((s) => (filter === "all" || (filter === "library") === (s.state === "library")) && skillMatch(s, { source: "", q: text }));

/** The skills of a folder of a section; `label` is empty for the root, or when the library has but one folder. */
export interface SkillsFolder {
  label: string;
  /** The folder's whole path, as the skills say it: the key of its fold (`label` is shortened). */
  folder: string;
  skills: LibrarySkill[];
  /** What the folder's shown skills hold that its fold hides: those pulled, and those with an update to apply. */
  pulled: number;
  updates: number;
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

/** A folder's label: its path without the shared segments, and without a leading `skills/` (the place every library keeps its skills, never worth saying) unless nothing else is left. */
const labelOf = (folder: string, cut: number): string => {
  const parts = folder.split("/").slice(cut);
  return (parts[0] === "skills" && parts.length > 1 ? parts.slice(1) : parts).join("/");
};

/** A section's skills by folder: the labels are decided on `whole`, the library unfiltered, so they do not move while the Director types. */
function foldersOf(whole: readonly LibrarySkill[], shown: readonly LibrarySkill[]): SkillsFolder[] {
  const distinct = [...new Set(whole.map((s) => s.folder))];
  const named = distinct.length > 1;
  const cut = named ? sharedPrefix(distinct) : 0;
  const groups = new Map<string, LibrarySkill[]>();
  for (const s of shown) groups.set(s.folder, [...(groups.get(s.folder) ?? []), s]);
  return [...groups.entries()].sort(([a], [b]) => (a === "" ? -1 : b === "" ? 1 : a.localeCompare(b)))
    .map(([folder, skills]) => ({ label: named ? labelOf(folder, cut) : "", folder, skills: skills.sort(byName),
      pulled: skills.filter((s) => s.state === "pulled").length, updates: skills.filter((s) => !!s.update).length }));
}

/**
 * The catalogue in sections (it takes it whole: the homonyms are counted on it, unfiltered): skills/ first, then each plugged library in the
 * order of `sources`, then one section per source no longer plugged. A skill is in one section, the first of its source. The search and the
 * filter apply first; a section left empty is hidden, but skills/ stays, empty, when the instance has none of its own, with no filter and no word.
 */
export function skillsGrouped(catalogue: readonly LibrarySkill[], sources: readonly SkillSource[], text: string, filter: SkillsFilter, source = ""): SkillsSection[] {
  const shown = skillsFiltered(catalogue, text, filter).filter((s) => skillMatch(s, { source }));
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
  const bare = !catalogue.some((s) => s.state === "own") && filter === "all" && !text.trim() && !source;
  return parts.map((p, i): SkillsSection => {
    const skills = [...mine[i]!].sort(byName);
    const count = (state: LibrarySkill["state"]) => skills.filter((s) => s.state === state).length;
    const held = p.library && !p.library.problem ? catalogue.filter((s) => s.source === p.library!.source).length : 0;
    return { source: p.source, kind: p.kind, library: p.library, skills, folders: foldersOf(wholes[i]!, skills), pulled: count("pulled"), offered: count("library"), own: count("own"),
      elsewhere: p.library && !p.library.problem ? Math.max(0, (p.library.available ?? 0) - held) : 0 };
  }).filter((s) => s.skills.length || (s.kind === "instance" && bare));
}

/** A skill's page, by its name. */
export const skillPath = (name: string) => `/library/skills/${encodeURIComponent(name)}`;

/** A SKILL.md without its head (its name and description, which the page says apart): what is read as Markdown. */
export const skillBody = (text: string): string => text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");

/** An agent a skill may be installed on: its id, and its name as a person reads it (`shown`, never its id). */
export interface SkillCandidate { id: string; name: string }
/** The agents a skill may be installed on: those the instance's files declare (installing writes the file). */
export const skillCandidates = (listing: { agents: readonly { id: string; shown: string; declared_by: readonly string[] }[] } | null | undefined): SkillCandidate[] =>
  (listing?.agents ?? []).filter((a) => a.declared_by.includes("instance")).map((a) => ({ id: a.id, name: a.shown }));

/** The candidates whose name holds the typed word (case aside); the id is an address, never searched. No word: the list itself. */
export const candidatesMatching = (candidates: SkillCandidate[], text: string): SkillCandidate[] => {
  const word = text.trim().toLowerCase();
  return word ? candidates.filter((c) => c.name.toLowerCase().includes(word)) : candidates;
};

/** A skill to write, as the Director typed it. */
export const toNewSkill = (name: string, description: string) => ({ name: name.trim(), description: description.trim() });

/** What the view Skills holds, by source, of what answers the term `q`. */
export const skillsTally = (catalogue: readonly LibrarySkill[], q = ""): Tally => tallyBy(catalogue.filter((s) => skillMatch(s, { source: "", q })), (s) => s.source);

/** Whether a skill shows under the filter: its source is the one chosen, and the term is in its name, description, path or source. */
export const skillMatch = (s: Pick<LibrarySkill, "source"> & Partial<Pick<LibrarySkill, "name" | "description" | "path">>, filter: LibraryFilter): boolean =>
  libraryFits(filter, s.source, s.name, s.description, s.path, s.source);
/** Whether a source plugged shows under the filter: it is the one chosen, and the term is in its name. */
export const sourceMatch = (s: Pick<SkillSource, "source">, filter: LibraryFilter): boolean => libraryFits(filter, s.source, s.source);

/** What the view Sources holds, by source: each source plugged counts for one, if it answers the term. */
export const sourcesTally = (sources: readonly SkillSource[], q = ""): Tally => tallyBy(sources.filter((s) => sourceMatch(s, { source: "", q })), (s) => s.source);
