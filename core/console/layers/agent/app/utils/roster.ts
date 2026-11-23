// The Agents page in the console, without Vue or Nuxt (ADR 0091): the roster, a row per agent under its department and a cell per place (the
// instance, then each other place: its first post, or « Équipe » for a recruit, ADR 0079), computed from the brick's listing. The anomalies are
// said apart from the table: the files that do not read, the agents who serve no place, the registry's entries that have neither file nor post.
import type { AgentListing, AgentView } from "./assignments.ts";

type Place = AgentListing["places"][number];
type Query = Record<string, string | (string | null)[] | null | undefined>;

/** What an agent holds in a place: its first post (the brick gives them by priority), « Équipe » when it is only a recruit, else nothing. */
export type RosterCell = { post: string } | { team: true } | null;
export type RosterRow = { agent: AgentView; cells: RosterCell[]; noPlace: boolean; sameName: string[]; line: string; hint: string };   // `hint`: the role's description, the line's tooltip (none for the fallback « model · effort »)
export type RosterGroup = { department: string; rows: RosterRow[]; cost: number };
export type Roster = {
  places: { scope: string; name: string }[];
  groups: RosterGroup[];
  counts: { agents: number; departments: number; noPlace: number };
  unreadable: { id: string; shown: string; file: string; error: string }[];
  registry: { entries: { id: string; shown: string; assignments: number; cost: number }[]; cost: number };
  place: string;   // the place the table is restricted to, "" for all of them
};

const first = (v: Query[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));
const cell = (place: Place, id: string): RosterCell => {
  const h = place.agents.find((x) => x.agent === id);
  return h?.posts.length ? { post: h.posts[0]!.post } : h?.recruit ? { team: true } : null;
};
const byName = (a: AgentView, b: AgentView) => a.shown.localeCompare(b.shown) || a.id.localeCompare(b.id);

/** The roster of a listing, restricted to the agents who hold something in `place` (none, or one the listing does not know: all of them). */
export function agentRoster(listing: AgentListing, place: string): Roster {
  const places = listing.places;
  const held = (id: string) => places.some((p) => cell(p, id));
  const team = listing.agents.filter((a) => a.declared_by.length || held(a.id)).sort(byName);
  const shownPlace = places.some((p) => p.scope === place) ? place : "";
  const column = places.findIndex((p) => p.scope === shownPlace);
  const rows: RosterRow[] = team.map((agent) => {
    const cells = places.map((p) => cell(p, agent.id));
    return {
      agent, cells, noPlace: !cells.some(Boolean), line: agent.title || [agent.model, agent.effort].filter(Boolean).join(" · "), hint: agent.title ? (agent.description ?? "") : "",
      sameName: team.filter((o) => o.id !== agent.id && o.shown === agent.shown).map((o) => o.id),
    };
  });
  const departments = [...new Set(rows.map((r) => r.agent.department))].sort((a, b) => (a && !b ? -1 : !a && b ? 1 : a.localeCompare(b)));
  const groups = departments.map((department) => {
    const members = rows.filter((r) => r.agent.department === department && (column < 0 || r.cells[column]));
    return { department, rows: members, cost: members.reduce((sum, r) => sum + r.agent.cost_usd, 0) };
  }).filter((g) => g.rows.length);
  const registry = listing.agents.filter((a) => !team.includes(a)).map((a) => ({ id: a.id, shown: a.shown, assignments: a.assignments, cost: a.cost_usd }));
  return {
    places: places.map((p) => ({ scope: p.scope, name: p.scope_name })), groups,
    counts: { agents: rows.length, departments: departments.filter(Boolean).length, noPlace: rows.filter((r) => r.noPlace).length },
    unreadable: listing.agents.filter((a) => a.error).map((a) => ({ id: a.id, shown: a.shown, file: `agents/${a.id}.toml`, error: a.error })),
    registry: { entries: registry, cost: registry.reduce((sum, e) => sum + e.cost, 0) }, place: shownPlace,
  };
}

/** The place the URL asks for ("" for all of them: the Agents page's only state, kept in its address, shared with it). */
export const rosterPlace = (query: Query): string => first(query.place);

/** The query once `place` is chosen: nothing for all the places, and no `view` (the former views' address leads to the one view). */
export const rosterQuery = (query: Query, place: string): Record<string, string> => {
  const { view: _view, place: _place, ...rest } = query;
  return { ...Object.fromEntries(Object.entries(rest).map(([k, v]) => [k, first(v)])), ...(place ? { place } : {}) };
};
