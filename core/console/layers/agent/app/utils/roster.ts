// The Agents page in the console, without Vue or Nuxt (ADR 0091): the roster, a row per agent under its department and a cell per place (the
// instance, then each other place: its first post, or « Équipe » for a recruit, ADR 0079), computed from the brick's listing. The anomalies are
// said apart from the table: the files that do not read, the agents who serve no place, the registry's entries that have neither file nor post.
// The table sorts by column (Agent, a place, Cost) inside each department; the order is the page's address, with the place (`?sort=<key>&asc=1`, ADR 0091).
import type { TableSort } from "../../../../app/utils/table.ts";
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
  sort: TableSort;   // the order in effect (an unknown key is the default), the one the arrows show
};
/** What the Agents page's address keeps: the place ("" for all of them) and the order, read as they are. */
export type RosterState = { place: string; sort: TableSort };

const DEFAULT_SORT: TableSort = { key: "agent", asc: true };

const first = (v: Query[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));
const cell = (place: Place, id: string): RosterCell => {
  const h = place.agents.find((x) => x.agent === id);
  return h?.posts.length ? { post: h.posts[0]!.post } : h?.recruit ? { team: true } : null;
};
const byName = (a: AgentView, b: AgentView) => a.shown.localeCompare(b.shown) || a.id.localeCompare(b.id);

/** The roster of a listing, restricted to the agents who hold something in the state's place (none, or one the listing does not know: all of them),
 *  in the state's order (an unknown key: the default, name then id). */
export function agentRoster(listing: AgentListing, state: RosterState): Roster {
  const places = listing.places;
  const held = (id: string) => places.some((p) => cell(p, id));
  const team = listing.agents.filter((a) => a.declared_by.length || held(a.id)).sort(byName);
  const shownPlace = places.some((p) => p.scope === state.place) ? state.place : "";
  const sortColumn = places.findIndex((p) => p.scope === state.sort.key);
  const sort = state.sort.key === "agent" || state.sort.key === "cost" || sortColumn >= 0 ? state.sort : DEFAULT_SORT;
  const dir = sort.asc ? 1 : -1;
  const column = places.findIndex((p) => p.scope === shownPlace);
  const rows: RosterRow[] = team.map((agent) => {
    const cells = places.map((p) => cell(p, agent.id));
    return {
      agent, cells, noPlace: !cells.some(Boolean), line: agent.title || [agent.model, agent.effort].filter(Boolean).join(" · "), hint: agent.title ? (agent.description ?? "") : "",
      sameName: team.filter((o) => o.id !== agent.id && o.shown === agent.shown).map((o) => o.id),
    };
  });
  // a place's cells: the post's name, then « Équipe » after any post; an empty cell is last whichever the direction
  const byCell = (a: RosterCell, b: RosterCell) => (!a || !b ? Number(!a) - Number(!b) : dir * ("post" in a && "post" in b ? a.post.localeCompare(b.post) : Number("team" in a) - Number("team" in b)));
  // the direction applies to the key only: the ties stay by name then id, ascending
  rows.sort((a, b) => (sort.key === "cost" ? dir * (a.agent.cost_usd - b.agent.cost_usd) : sort.key === "agent" ? dir * byName(a.agent, b.agent) : byCell(a.cells[sortColumn]!, b.cells[sortColumn]!)) || byName(a.agent, b.agent));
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
    registry: { entries: registry, cost: registry.reduce((sum, e) => sum + e.cost, 0) }, place: shownPlace, sort,
  };
}

/** The state the URL asks for: `?place=`, and `?sort=<key>&asc=1` (no `sort`: the default, whatever `asc` says; `asc` absent: descending). */
export const rosterState = (query: Query): RosterState => {
  const key = first(query.sort);
  return { place: first(query.place), sort: key ? { key, asc: ["1", "true"].includes(first(query.asc)) } : DEFAULT_SORT };
};

/** The order a click on a column asks for: the same column reverses, another starts ascending (the cost, descending: the dearest first). */
export const nextRosterSort = (sort: TableSort, key: string): TableSort => (sort.key === key ? { key, asc: !sort.asc } : { key, asc: key !== "cost" });

/** The query once the state is chosen: only what is not the default, and no `view` (the former views' address leads to the one view). */
export const rosterQuery = (query: Query, state: RosterState): Record<string, string> => {
  const { view: _view, place: _place, sort: _sort, asc: _asc, ...rest } = query;
  const { key, asc } = state.sort;
  const custom = key !== DEFAULT_SORT.key || asc !== DEFAULT_SORT.asc;
  return { ...Object.fromEntries(Object.entries(rest).map(([k, v]) => [k, first(v)])), ...(state.place ? { place: state.place } : {}), ...(custom ? { sort: key, ...(asc ? { asc: "1" } : {}) } : {}) };
};
