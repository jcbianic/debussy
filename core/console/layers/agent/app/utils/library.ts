// The page Library in the console, without Vue or Nuxt (ADR 0077, ADR 0088): how a source is said (what it offers, by kind), what the Director typed to
// plug one, and where the old addresses of the Library and of the page Skills lead; its views are pages.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { KindCounts } from "../../../../app/utils/libraryKinds.ts";
import { libraryFits, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";
import type { SkillSource } from "./agentSkills.ts";
import type { PersonaView } from "./assignments.ts";
import type { Schemas } from "../../../../app/utils/gateway.gen.ts";

export type AvatarView = Schemas["AvatarView"];
export type TemplateView = Schemas["TemplateView"];
export type AgentPreview = Schemas["AgentPreview"];

/** A source as the Director wrote it, trimmed; empty when there is nothing to plug. */
export const toSourceRequest = (text: string): string => text.trim();

/** The columns of the table of sources beyond skills (their funnel is the table's own): each kind one of the sources offers, headed by its plural
 * noun (the message that counts it, said for two, without its number). A kind of another layer is said by the message its page declares (`units`),
 * and one no page declares has no column. */
export function sourceKinds(sources: readonly Pick<SkillSource, "offers">[], { t }: Tongue, units: KindCounts = {}): { kind: string; label: string }[] {
  const said: KindCounts = { avatar: (n) => t("agent.library.avatars", { n }), agent: (n) => t("agent.library.agents", { n }), persona: (n) => t("agent.library.personas", { n }), ...units };
  const kinds = new Set(sources.flatMap((s) => Object.entries(s.offers).flatMap(([kind, n]) => (kind !== "skill" && n > 0 && said[kind] ? [kind] : []))));
  return [...kinds].map((kind) => ({ kind, label: said[kind]!(2).replace(/^\d+\s*/, "") }));
}

/** The avatars pulled whose source holds another image: their choice, replace or keep, is the tab Updates'. */
export const avatarUpdates = (avatars: readonly AvatarView[]): AvatarView[] => avatars.filter((a) => a.state === "pulled" && !!a.update);

/** The personas pulled whose source holds another file: their choice, replace or keep, is the tab Updates' too. */
export const personaUpdates = (personas: readonly PersonaView[]): PersonaView[] => personas.filter((p) => p.state === "pulled" && !!p.update);

/** Where an old address of the Library leads: `/library` and `/skills` to the view `/library/skills`, `?kind=x` to `/library/x`, `?tab=sources|updates` to
 * `/library/sources|updates` (the old word `libraries` of `/skills` is `sources` too), and `/skills/<name>` to `/library/skills/<name>`; the rest of the query
 * and the hash are kept. */
export function libraryRedirect<Q extends Record<string, unknown>>(params: { name?: unknown }, query: Q, hash: string): { path: string; query: Q; hash: string } {
  const name = params.name ? String(params.name) : "";
  if (name) return { path: `/library/skills/${encodeURIComponent(name)}`, query, hash };
  const { tab, kind, ...rest } = query;
  const view = tab === "sources" || tab === "libraries" ? "sources" : tab === "updates" ? "updates" : (["avatars", "agents", "personas"] as unknown[]).includes(kind) ? String(kind) : "skills";
  return { path: `/library/${view}`, query: rest as unknown as Q, hash };
}

/** Where an avatar's image is served: the instance's once pulled, its source's while offered (the gateway reads it in the source's copy). */
export const avatarImage = (a: Pick<AvatarView, "name" | "state">): string =>
  `/api/avatars/${encodeURIComponent(a.name)}${a.state === "pulled" ? "" : "/upstream"}`;
/** An avatar as a person reads it: its file's name, without its folder nor its extension (the whole name stays in the tooltip). */
export const avatarLabel = (name: string): string => (name.split("/").pop() ?? name).replace(/\.[^.]+$/, "");
/** The avatars `source` offers and the instance has not pulled: what the box « Brancher une source » proposes. */
export const avatarsOffered = (avatars: readonly AvatarView[], source: string): AvatarView[] =>
  avatars.filter((a) => a.state === "offered" && a.source === source);

/** The agent templates the sources offer (the package's, whose `source` is empty, are not the Library's), those of `source` alone when it is given:
 * the catalogue's, and what the box « Brancher une source » lists. */
export const agentsOffered = (templates: readonly TemplateView[], source?: string): TemplateView[] =>
  templates.filter((t) => t.source !== "" && (source === undefined || t.source === source));
/** The skills the screen shows to pin, `{name: version}`: what a pull sends back so that it pins them at the version shown (no source is plugged). */
export const screenPins = (screen: Pick<AgentPreview, "skills_needed">): Record<string, string> =>
  Object.fromEntries((screen.skills_needed ?? []).filter((n) => n.state === "to_pin").map((n) => [n.name, n.version]));
/** Whether the screen forbids the pull: a command the file cites that the CLI lacks. The brick refuses it as well (422). */
export const screenBlocked = (screen: Pick<AgentPreview, "commands">): boolean => screen.commands.some((c) => !!c.wrong);

/** Where the face of a persona is served: the avatar its `face` cites (`avatars/<file>`), the instance's once the persona is pulled or its own, its
 * source's while offered; empty when it has no face (an initial is drawn instead). */
export const personaFace = (p: Pick<PersonaView, "face" | "state">): string => {
  const file = p.face.replace(/^avatars\//, "");
  return file && file !== p.face ? `/api/avatars/${encodeURIComponent(file)}${p.state === "offered" ? "/upstream" : ""}` : "";
};
/** The personas `source` offers and the instance does not have: what the box « Brancher une source » proposes. */
export const personasOffered = (personas: readonly PersonaView[], source: string): PersonaView[] =>
  personas.filter((p) => p.state === "offered" && p.source === source);

/** What the Library names the reads of its views by: one key each, shared by the layout that reads them and the pages that draw them. */
export const LIBRARY_KEYS = {
  catalogue: "skills-catalogue", connectors: "library-connectors", sources: "skills-sources", agents: "skills-agents", avatars: "library-avatars", personas: "library-personas", templates: "library-templates",
} as const;

/** Whether an avatar, a template, a persona shows under the filter (see `skillMatch`): its source, and the term in its word or name, its collection, its personality. */
export const avatarMatch = (a: Pick<AvatarView, "source"> & Partial<Pick<AvatarView, "name" | "collection">>, filter: LibraryFilter): boolean => libraryFits(filter, a.source, a.name, a.collection, a.source);
export const templateMatch = (t: Pick<TemplateView, "source"> & Partial<Pick<TemplateView, "id" | "agent">>, filter: LibraryFilter): boolean => libraryFits(filter, t.source, t.id, t.agent, t.source);
export const personaMatch = (p: Pick<PersonaView, "source"> & Partial<Pick<PersonaView, "word" | "name" | "personality">>, filter: LibraryFilter): boolean => libraryFits(filter, p.source, p.word, p.name, p.personality, p.source);
/** What the view Avatars holds, by source, of what answers the term `q`. */
export const avatarsTally = (avatars: readonly AvatarView[], q = ""): Tally => tallyBy(avatars.filter((a) => avatarMatch(a, { source: "", q })), (a) => a.source);
/** What the view Agents holds, by source: the templates the sources offer. */
export const templatesTally = (templates: readonly TemplateView[], q = ""): Tally => tallyBy(agentsOffered(templates).filter((t) => templateMatch(t, { source: "", q })), (t) => t.source);
/** What the view Personas holds, by source. */
export const personasTally = (personas: readonly PersonaView[], q = ""): Tally => tallyBy(personas.filter((p) => personaMatch(p, { source: "", q })), (p) => p.source);
/** Whether an element with an update (a skill, an avatar, a persona) shows under the filter: its source, and the term in its name alone. */
export const updateMatch = (i: { name: string; source: string }, filter: LibraryFilter): boolean => libraryFits(filter, i.source, i.name);
/** What « update all » sends: the names shown when the views are narrowed, none otherwise (the server takes none for all); never none for an empty narrowing. */
export const upgradeNames = (shown: readonly { name: string }[], filtered: boolean): string[] => (filtered ? shown.map((s) => s.name) : []);
/** What the view Updates holds, by source: the skills, the avatars and the personas whose source moved, those whose name answers the term. */
export const updatesTally = (skills: readonly { name: string; source: string }[], avatars: readonly { name: string; source: string }[], personas: readonly { name: string; source: string }[], q = ""): Tally =>
  tallyBy([...skills, ...avatars, ...personas].filter((i) => updateMatch(i, { source: "", q })), (i) => i.source);
