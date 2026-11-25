// The page Library in the console, without Vue or Nuxt (ADR 0077, ADR 0088): its tabs and how the address holds them, how a source is said
// (what it offers, by kind), what the Director typed to plug one, and where the old addresses of the page Skills lead.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { KindCounts, LibraryKindLink } from "../../../../app/utils/libraryKinds.ts";
import { skillUpdates, type LibrarySkill, type SkillSource } from "./agentSkills.ts";
import type { PersonaView } from "./assignments.ts";
import type { Schemas } from "../../../../app/utils/gateway.gen.ts";

export type AvatarView = Schemas["AvatarView"];
export type TemplateView = Schemas["TemplateView"];
export type AgentPreview = Schemas["AgentPreview"];

/** A source as the Director wrote it, trimmed; empty when there is nothing to plug. */
export const toSourceRequest = (text: string): string => text.trim();

/** A source in a line: where it is read from, the version its copy is at, and what it offers beyond skills (their figures are beside it),
 * none at zero (« 2 avatars · 1 agent · 2 palettes »); or what is wrong with it. A kind of another layer is said by the message its page declares
 * (`units`), and one no page declares is not said. */
export function sourceLine(s: Pick<SkillSource, "source" | "commit" | "offers" | "problem">, { t }: Tongue, units: KindCounts = {}): string {
  if (s.problem) return `${s.source} · ${s.problem}`;
  const said: KindCounts = { avatar: (n) => t("agent.library.avatars", { n }), agent: (n) => t("agent.library.agents", { n }), persona: (n) => t("agent.library.personas", { n }), ...units };
  const offers = Object.entries(s.offers).flatMap(([kind, n]) => (kind !== "skill" && n > 0 && said[kind] ? [said[kind](n)] : []));
  return [`${s.source} · @${s.commit}`, ...offers].join(" · ");
}

export type LibraryTab = "catalogue" | "sources" | "updates";
const TABS: readonly LibraryTab[] = ["catalogue", "sources", "updates"];
/** The tab of the page its address shows (the catalogue by default), and the address of a tab. */
export const libraryTab = (query: Record<string, unknown>): LibraryTab => TABS.find((t) => t === query.tab) ?? "catalogue";
export const libraryTabQuery = (tab: LibraryTab): Record<string, string> => (tab === "catalogue" ? {} : { tab });
/** The avatars pulled whose source holds another image: their choice, replace or keep, is the tab Updates'. */
export const avatarUpdates = (avatars: readonly AvatarView[]): AvatarView[] => avatars.filter((a) => a.state === "pulled" && !!a.update);

/** The personas pulled whose source holds another file: their choice, replace or keep, is the tab Updates' too. */
export const personaUpdates = (personas: readonly PersonaView[]): PersonaView[] => personas.filter((p) => p.state === "pulled" && !!p.update);

/** The tabs with their counts (the updates: the skills, the avatars and the personas moved in their source). */
export const libraryTabs = (catalogue: readonly LibrarySkill[], sources: readonly SkillSource[], avatars: readonly AvatarView[], personas: readonly PersonaView[], { t }: Tongue) => [
  { id: "catalogue" as const, label: t("agent.libraryPage.tabCatalogue", { n: catalogue.length }) },
  { id: "sources" as const, label: t("agent.libraryPage.tabSources", { n: sources.length }) },
  { id: "updates" as const, label: t("agent.libraryPage.tabUpdates", { n: skillUpdates(catalogue).length + avatarUpdates(avatars).length + personaUpdates(personas).length }) },
];

/** Where an old address of the page Skills leads: `/skills` and `/skills/<name>` to `/library` and `/library/skills/<name>`, the query and the
 * hash kept, but for the tab « libraries », which is « sources » now. */
export function libraryRedirect<Q extends Record<string, unknown>>(params: { name?: unknown }, query: Q, hash: string): { path: string; query: Q; hash: string } {
  const name = params.name ? String(params.name) : "";
  return {
    path: name ? `/library/skills/${encodeURIComponent(name)}` : "/library",
    query: query.tab === "libraries" ? ({ ...query, tab: "sources" } as Q) : query,
    hash,
  };
}

export type LibraryKind = "skills" | "avatars" | "agents" | "personas";
const KINDS: readonly LibraryKind[] = ["skills", "avatars", "agents", "personas"];
/** The kind of the catalogue its address shows (the skills by default), and the address of a kind. */
export const libraryKind = (query: Record<string, unknown>): LibraryKind => KINDS.find((k) => k === query.kind) ?? "skills";
export const libraryKindQuery = (kind: LibraryKind): Record<string, string> => (kind === "skills" ? {} : { kind });
/** The options of the selector, each with its count: the three kinds of this page, then each kind another page declares (its id the page's
 * address, which choosing it leads to), counted from what the sources offer of the kinds it declares. */
export const libraryKinds = (catalogue: readonly LibrarySkill[], avatars: readonly AvatarView[], templates: readonly TemplateView[], personas: readonly PersonaView[],
  links: readonly LibraryKindLink[], sources: readonly Pick<SkillSource, "offers">[], { t }: Tongue): { id: string; label: string }[] => [
  { id: "skills" satisfies LibraryKind, label: t("agent.libraryPage.kindSkills", { n: catalogue.length }) },
  { id: "avatars" satisfies LibraryKind, label: t("agent.libraryPage.kindAvatars", { n: avatars.length }) },
  { id: "agents" satisfies LibraryKind, label: t("agent.libraryPage.kindAgents", { n: agentsOffered(templates).length }) },
  { id: "personas" satisfies LibraryKind, label: t("agent.libraryPage.kindPersonas", { n: personas.length }) },
  ...links.map(({ to, label, kinds }) => ({
    id: to,
    label: t("agent.libraryPage.kindOther", { label, n: sources.reduce((n, s) => n + Object.keys(kinds).reduce((m, k) => m + (s.offers[k] ?? 0), 0), 0) }),
  })),
];
/** Where an avatar's image is served: the instance's once pulled, its source's while offered (the gateway reads it in the source's copy). */
export const avatarImage = (a: Pick<AvatarView, "name" | "state">): string =>
  `/api/avatars/${encodeURIComponent(a.name)}${a.state === "pulled" ? "" : "/upstream"}`;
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
