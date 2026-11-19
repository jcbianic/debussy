// The Organisation page in the console, without Vue or Nuxt (ADR 0042, D10): its views, kept in the URL and for the next visit, a command
// each (ADR 0031), and where the constellation draws each agent. The line and the departments are the brick's (`AgentListing.tree`,
// `.departments`): what is drawn here is only geometry.
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import { tk } from "../../../../app/utils/i18n.ts";

export type AgentPlaced = Schemas["Placed"];
export type AgentDepartment = Schemas["DepartmentView"];
export type AgentPostBox = Schemas["PostBox"];

export type OrganisationView = "posts" | "departments" | "tree" | "constellation" | "list";
export const ORGANISATION_VIEWS: { id: OrganisationView; label: string; hint: string }[] = [
  { id: "posts", label: "Postes", hint: "chaque poste et ses agents, avec leur part de ses affectations" },
  { id: "departments", label: "Départements", hint: "l'organigramme de la ligne des agents, un département par colonne" },
  { id: "tree", label: "Arbre", hint: "la ligne des agents, les chiffres de chacun et son aperçu" },
  { id: "constellation", label: "Constellation", hint: "en anneaux, un secteur par département" },
  { id: "list", label: "Liste", hint: "les agents par id, ce qui les déclare et ce qu'ils coûtent" },
];
type OrganisationQuery = Record<string, string | (string | null)[] | null | undefined>;
const first = (v: OrganisationQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));
const known = (v: string) => ORGANISATION_VIEWS.find((x) => x.id === v)?.id;

/** The view shown: the one the URL asks for, else the one kept from the last visit, else the posts. */
export const organisationView = (query: OrganisationQuery, kept: string): OrganisationView =>
  known(first(query.view)) ?? known(kept) ?? "posts";

/** What goes into the URL for a view: always said, so that an address shows the same view to whoever opens it. */
export const organisationViewQuery = (view: OrganisationView): Record<string, string> => ({ view });

/** The Organisation page's commands (ADR 0031): a view each. The page declares them in its meta and gives them their acts. */
const COMMANDS: PageCommands = { page: tk("agent.organisation"), list: [
  { id: "organisation.posts", label: tk("agent.commands.posts"), icon: "i-lucide-briefcase", keys: ["p"] },
  { id: "organisation.departments", label: tk("agent.commands.departments"), icon: "i-lucide-network", keys: ["d"] },
  { id: "organisation.tree", label: tk("agent.commands.tree"), icon: "i-lucide-list-tree", keys: ["a"] },
  { id: "organisation.constellation", label: tk("agent.commands.constellation"), icon: "i-lucide-orbit", keys: ["c"] },
  { id: "organisation.list", label: tk("agent.commands.list"), icon: "i-lucide-list", keys: ["l"] },
] };
export const ORGANISATION_COMMANDS = COMMANDS;

export const organisationActs = (show: (v: OrganisationView) => void) =>
  Object.fromEntries(ORGANISATION_VIEWS.map((v) => [`organisation.${v.id}`, () => show(v.id)]));

export type Star = { id: string; x: number; y: number; ring: number; sector: number };
export type Sector = { department: string; index: number; from: number; to: number; path: string; label: { x: number; y: number } };

/** The constellation (D10): a ring per depth of the line, 0 in the centre ring, a sector per department, as wide as its agents are
 *  many; each agent a star in its department's sector on its ring, spread evenly. `size`: the square's side, the centre in its middle. */
export function agentConstellation(departments: AgentDepartment[], tree: AgentPlaced[], size: number): { stars: Star[]; sectors: Sector[]; rings: number[] } {
  const depth = new Map(tree.map((p) => [p.id, p.depth]));
  const deepest = Math.max(0, ...tree.map((p) => p.depth));
  const c = size / 2, step = (c - 24) / (deepest + 1.5);
  const radius = (ring: number) => step * (ring + 1);
  const rings = Array.from({ length: deepest + 1 }, (_, n) => radius(n));
  const total = Math.max(1, departments.reduce((n, d) => n + d.agents.length, 0));
  const at = (angle: number, r: number) => ({ x: c + r * Math.sin(angle), y: c - r * Math.cos(angle) });
  const stars: Star[] = [], sectors: Sector[] = [];
  let from = 0;
  departments.forEach((d, index) => {
    const to = from + (2 * Math.PI * d.agents.length) / total;
    const outer = radius(deepest) + step / 2, a = at(from, outer), b = at(to, outer);
    const large = to - from > Math.PI ? 1 : 0;
    const path = departments.length === 1
      ? `M ${c} ${c - outer} A ${outer} ${outer} 0 1 1 ${c - 0.01} ${c - outer} Z`
      : `M ${c} ${c} L ${a.x} ${a.y} A ${outer} ${outer} 0 ${large} 1 ${b.x} ${b.y} Z`;
    const byRing = new Map<number, string[]>();
    for (const p of d.agents) byRing.set(depth.get(p.id) ?? 0, [...(byRing.get(depth.get(p.id) ?? 0) ?? []), p.id]);
    for (const [ring, ids] of byRing) {
      ids.forEach((id, n) => stars.push({ id, ring, sector: index, ...at(from + ((to - from) * (n + 1)) / (ids.length + 1), radius(ring)) }));
    }
    sectors.push({ department: d.department, index, from, to, path, label: at((from + to) / 2, outer + 12) });
    from = to;
  });
  return { stars, sectors, rings };
}
