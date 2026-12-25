import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import type { AgentListing } from "./assignments.ts";
import { dayOf, type Tongue } from "../../../../app/utils/format.ts";
import { libraryFits, libraryMatches, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";

export type SkillUsage = Schemas["SkillUsage"];
export type LibrarySkill = Schemas["LibrarySkill"];
export type SkillDetail = Schemas["SkillDetail"];
export type SkillSource = Schemas["SkillSource"];

export const skillUse = (u: Pick<SkillUsage, "calls" | "never_used" | "last_used">, zone: string, { t }: Tongue): string =>
  u.never_used ? t("agent.skill.never") : t("agent.skill.used", { n: u.calls, last: u.last_used ? dayOf(u.last_used, zone) : "—" });

export interface AgentSkill {
  name: string;
  skill: LibrarySkill | null;
  use: SkillUsage | null;
  installed: boolean;
  /** gone: installed, no source holds it; called: called, not installed. */
  problem: "" | "gone" | "called";
  folder: string;
}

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

export const agentSkillGroups = (tiles: readonly AgentSkill[], text = "", source = "all"): { installed: AgentSkill[]; available: AgentSkill[] } => {
  const kept = tiles.filter((c) => matches(c, text) && fromSource(c, source));
  return { installed: kept.filter((c) => c.installed), available: kept.filter((c) => !c.installed) };
};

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

export function skillState(s: Pick<LibrarySkill, "state" | "version" | "origin">, { t }: Tongue): { label: string; tone: Tone } {
  if (s.state === "own") return { label: s.origin ? t("agent.skill.ownFrom", { origin: s.origin }) : t("agent.skill.ownInstance"), tone: "active" };
  if (s.state === "pulled") return { label: t("agent.skill.pulled", { version: s.version }), tone: "ok" };
  return { label: t("agent.skill.toPull"), tone: "neutral" };
}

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

export const skillUpdate = (s: Pick<LibrarySkill, "state" | "version" | "update">, { t }: Tongue): string =>
  !s.update ? "" : s.state === "pulled" ? `${s.version} → ${s.update}` : t("agent.skill.libraryMoved", { update: s.update });

export type SkillHolder = { id: string; name: string; title: string; description: string; persona: { id: string; name: string; has_face: boolean }; known: boolean };

export function skillHolders(ids: readonly string[], listing: AgentListing | null | undefined): SkillHolder[] {
  const holders = ids.map((id): SkillHolder => {
    const a = listing?.agents.find((x) => x.id === id);
    return a
      ? { id, name: a.shown || a.name, title: a.title, description: a.description, persona: { id, name: a.name, has_face: !!a.face }, known: true }
      : { id, name: id, title: "", description: "", persona: { id, name: id, has_face: false }, known: false };
  });
  return [...holders.filter((h) => h.known).sort((a, b) => a.name.localeCompare(b.name)), ...holders.filter((h) => !h.known)];
}

export const skillAgents = (s: Pick<LibrarySkill, "agents">, listing: AgentListing | null | undefined, { t }: Tongue): string =>
  (s.agents.length ? t("agent.skill.onAgents", { agents: listing ? skillHolders(s.agents, listing).map((h) => h.name).join(", ") : "…" }) : t("agent.skill.onNone"));

export const skillUpdates = (catalogue: readonly LibrarySkill[]): LibrarySkill[] => catalogue.filter((s) => s.state === "pulled" && !!s.update);

const skillsHeld = (catalogue: readonly LibrarySkill[]): LibrarySkill[] => catalogue.filter((s) => s.state !== "library");

/** The one count of the page of skills, what is in use and what is left to pull: the total is its tab's (`skillsTally`) under the same filter. */
export const skillsCounts = (catalogue: readonly LibrarySkill[], filter: LibraryFilter, { t }: Tongue): string => {
  const shown = catalogue.filter((s) => skillMatch(s, filter));
  const held = skillsHeld(shown).length;
  return [t("agent.libraryPage.ownSection", { n: shown.length }), t("agent.libraryPage.inUse", { n: held }), t("agent.libraryPage.sectionOffered", { n: shown.length - held })].join(" · ");
};

export const skillsOffered = (catalogue: readonly LibrarySkill[], source: string): LibrarySkill[] =>
  catalogue.filter((s) => s.source === source && s.state === "library");

export type SkillsFilter = "all" | "mine" | "library";
export const skillsFiltered = (catalogue: readonly LibrarySkill[], text: string, filter: SkillsFilter): LibrarySkill[] =>
  catalogue.filter((s) => (filter === "all" || (filter === "library") === (s.state === "library")) && skillMatch(s, { source: "", q: text }));

export interface SkillsFolder {
  label: string;
  folder: string;
  skills: LibrarySkill[];
  pulled: number;
  updates: number;
}

export interface SkillsSection {
  source: string;
  kind: "instance" | "library" | "unplugged";
  library: SkillSource | null;
  skills: LibrarySkill[];
  /** `skills` by folder: the root's first (no label), then the folders by name, their skills by name; a folder left empty is left out. A label is
   *  only said when the whole library holds two folders or more (the root counting for one), and without the prefix all its folders share. */
  folders: SkillsFolder[];
  pulled: number;
  offered: number;
  own: number;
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

export function skillsGrouped(catalogue: readonly LibrarySkill[], sources: readonly SkillSource[], text: string, filter: SkillsFilter, source = ""): SkillsSection[] {
  const shown = skillsFiltered(catalogue, text, filter).filter((s) => skillMatch(s, { source }));
  const plugged = new Set(sources.map((s) => s.source));
  const gone = [...new Set(catalogue.filter((s) => s.state !== "own" && !plugged.has(s.source)).map((s) => s.source))].sort();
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

export const skillPath = (name: string) => `/library/skills/${encodeURIComponent(name)}`;

export const skillBody = (text: string): string => text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");

/** An agent a skill may be installed on: its id, and its name as a person reads it (`shown`, never its id). */
export interface SkillCandidate { id: string; name: string }
/** None until the agents are read: it is not that there is none. */
export const skillCandidates = (listing: { agents: readonly { id: string; shown: string; declared_by: readonly string[] }[] } | null | undefined): SkillCandidate[] | undefined =>
  listing?.agents.filter((a) => a.declared_by.includes("instance")).map((a) => ({ id: a.id, name: a.shown }));

export const candidatesMatching = (candidates: SkillCandidate[], text: string): SkillCandidate[] => {
  const word = text.trim().toLowerCase();
  return word ? candidates.filter((c) => c.name.toLowerCase().includes(word)) : candidates;
};

export const toNewSkill = (name: string, description: string) => ({ name: name.trim(), description: description.trim() });

export const skillsTally = (catalogue: readonly LibrarySkill[], q = ""): Tally => tallyBy(catalogue.filter((s) => skillMatch(s, { source: "", q })), (s) => s.source);

export const skillMatch = (s: Pick<LibrarySkill, "source"> & Partial<Pick<LibrarySkill, "name" | "description" | "path">>, filter: LibraryFilter): boolean =>
  libraryFits(filter, s.source, s.name, s.description, s.path, s.source);
export const sourceMatch = (s: Pick<SkillSource, "source">, filter: LibraryFilter): boolean => libraryFits(filter, s.source, s.source);

export const sourcesTally = (sources: readonly SkillSource[], q = ""): Tally => tallyBy(sources.filter((s) => sourceMatch(s, { source: "", q })), (s) => s.source);
