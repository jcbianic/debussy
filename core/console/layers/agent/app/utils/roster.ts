import type { TableSort } from "../../../../app/utils/table.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import { postSaid } from "../../../../app/utils/post.ts";
import type { AgentListing, AgentView } from "./assignments.ts";

type Place = AgentListing["places"][number];
type Query = Record<string, string | (string | null)[] | null | undefined>;

/** What an agent holds in a place: its first post (the brick gives them by priority) as the reader reads it, « Équipe » when it is only a recruit, else nothing. */
export type RosterCell = { post: string } | { team: true } | null;
/** `free`: an agent that holds nothing anywhere: `delegated` when missions came to it all the same, what is normal, `idle` when none ever did. `missing`: how
 * many of its skills the instance does not hold. */
export type RosterRow = { agent: AgentView; cells: RosterCell[]; free: "delegated" | "idle" | ""; missing: number; sameName: string[]; line: string; hint: string };
export type RosterGroup = { department: string; rows: RosterRow[]; cost: number };
export type Roster = {
  places: { scope: string; name: string }[];
  groups: RosterGroup[];
  cost: number;
  counts: { agents: number; departments: number; idle: number };
  unreadable: { id: string; shown: string; file: string; error: string }[];
  registry: { entries: { id: string; shown: string; assignments: number; cost: number }[]; cost: number };
  place: string;
  sort: TableSort;
};
export type RosterState = { place: string; sort: TableSort };

const DEFAULT_SORT: TableSort = { key: "agent", asc: true };

const first = (v: Query[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));
const cell = (place: Place, id: string, tongue: Tongue): RosterCell => {
  const h = place.agents.find((x) => x.agent === id);
  return h?.posts.length ? { post: postSaid(h.posts[0]!, tongue) } : h?.recruit ? { team: true } : null;
};
const byName = (a: AgentView, b: AgentView) => a.shown.localeCompare(b.shown) || a.id.localeCompare(b.id);

export function agentRoster(listing: AgentListing, state: RosterState, tongue: Tongue): Roster {
  const places = listing.places;
  const held = (id: string) => places.some((p) => p.agents.some((x) => x.agent === id && (x.posts.length || x.recruit)));
  const team = listing.agents.filter((a) => a.declared_by.length || held(a.id)).sort(byName);
  const shownPlace = places.some((p) => p.scope === state.place) ? state.place : "";
  const sortColumn = places.findIndex((p) => p.scope === state.sort.key);
  const sort = state.sort.key === "agent" || state.sort.key === "cost" || sortColumn >= 0 ? state.sort : DEFAULT_SORT;
  const dir = sort.asc ? 1 : -1;
  const column = places.findIndex((p) => p.scope === shownPlace);
  const rows: RosterRow[] = team.map((agent) => {
    const cells = places.map((p) => cell(p, agent.id, tongue));
    return {
      agent, cells, free: cells.some(Boolean) ? "" : agent.assignments ? "delegated" : "idle", missing: agent.skills_missing?.length ?? 0, line: agent.title || [agent.model, agent.effort].filter(Boolean).join(" · "), hint: agent.title ? (agent.description ?? "") : "",
      sameName: team.filter((o) => o.id !== agent.id && o.shown === agent.shown).map((o) => o.id),
    };
  });
  const byCell = (a: RosterCell, b: RosterCell) => (!a || !b ? Number(!a) - Number(!b) : dir * ("post" in a && "post" in b ? a.post.localeCompare(b.post) : Number("team" in a) - Number("team" in b)));
  rows.sort((a, b) => (sort.key === "cost" ? dir * (a.agent.cost_usd - b.agent.cost_usd) : sort.key === "agent" ? dir * byName(a.agent, b.agent) : byCell(a.cells[sortColumn]!, b.cells[sortColumn]!)) || byName(a.agent, b.agent));
  const departments = [...new Set(rows.map((r) => r.agent.department))].sort((a, b) => (a && !b ? -1 : !a && b ? 1 : a.localeCompare(b)));
  const groups = departments.map((department) => {
    const members = rows.filter((r) => r.agent.department === department && (column < 0 || r.cells[column]));
    return { department, rows: members, cost: members.reduce((sum, r) => sum + r.agent.cost_usd, 0) };
  }).filter((g) => g.rows.length);
  const registry = listing.agents.filter((a) => !team.includes(a)).map((a) => ({ id: a.id, shown: a.shown, assignments: a.assignments, cost: a.cost_usd }));
  return {
    places: places.map((p) => ({ scope: p.scope, name: p.scope_name })), groups, cost: groups.reduce((sum, g) => sum + g.cost, 0),
    counts: { agents: rows.length, departments: departments.filter(Boolean).length, idle: rows.filter((r) => r.free === "idle").length },
    unreadable: listing.agents.filter((a) => a.error).map((a) => ({ id: a.id, shown: a.shown, file: `agents/${a.id}.toml`, error: a.error })),
    registry: { entries: registry, cost: registry.reduce((sum, e) => sum + e.cost, 0) }, place: shownPlace, sort,
  };
}

/** The page's one line: how many agents, in how many departments, and those that do nothing (no post, no mission), when there are some. */
export const rosterCounts = ({ agents, departments, idle }: Roster["counts"], { t }: Tongue): string =>
  [t("agent.roster.agents", { n: agents }), t("agent.roster.departments", { n: departments }), ...(idle ? [t("agent.roster.idleCount", { n: idle })] : [])].join(" · ");

/** The state the URL asks for: `?place=`, and `?sort=<key>&asc=1` (no `sort`: the default, whatever `asc` says; `asc` absent: descending). */
export const rosterState = (query: Query): RosterState => {
  const key = first(query.sort);
  return { place: first(query.place), sort: key ? { key, asc: ["1", "true"].includes(first(query.asc)) } : DEFAULT_SORT };
};

export const nextRosterSort = (sort: TableSort, key: string): TableSort => (sort.key === key ? { key, asc: !sort.asc } : { key, asc: key !== "cost" });

export const rosterQuery = (query: Query, state: RosterState): Record<string, string> => {
  const { view: _view, place: _place, sort: _sort, asc: _asc, ...rest } = query;
  const { key, asc } = state.sort;
  const custom = key !== DEFAULT_SORT.key || asc !== DEFAULT_SORT.asc;
  return { ...Object.fromEntries(Object.entries(rest).map(([k, v]) => [k, first(v)])), ...(state.place ? { place: state.place } : {}), ...(custom ? { sort: key, ...(asc ? { asc: "1" } : {}) } : {}) };
};
