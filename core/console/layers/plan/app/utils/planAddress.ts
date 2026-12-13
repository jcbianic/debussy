// What the page Planification's address says, without Vue or Nuxt: its view (`?vue=`). Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** The views of the page: the intakes to sort, or the road by horizons. */
export type PlanTab = "tri" | "route";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

export const planPath = (): string => "/plan";

/** The recruit whose conversation the URL opens (`?recrue=<id>`); none is "". Whether the id is of the team is the region's to say. */
export function planRecruit(query: RouteQuery): string {
  const v = Array.isArray(query.recrue) ? query.recrue[0] : query.recrue;
  return v ?? "";
}

/** What goes into the URL for the open conversation: nothing when none is open. */
export const planRecruitQuery = (recruit: string): Record<string, string> => (recruit ? { recrue: recruit } : {});

const TABS: readonly { id: PlanTab; label: MessageKey }[] = [
  { id: "tri", label: tk("plan.tabs.triage") },
  { id: "route", label: tk("plan.tabs.road") },
];

/** What the URL asks the page to show; an odd value is the triage. */
export function planTab(query: RouteQuery): PlanTab {
  const v = Array.isArray(query.vue) ? query.vue[0] : query.vue;
  return v === "route" ? "route" : "tri";
}

/** What goes into the URL: nothing for the triage, so that the page has a plain address. */
export const planTabQuery = (tab: PlanTab): Record<string, string> => (tab === "route" ? { vue: "route" } : {});

/** How the road is cut (what its columns, its rows and its scope are). The core says which cuts it admits; the address only carries one. */
export interface PlanCut { columns: string; rows: string; scope: string; boards: string[] }
export const PLAN_PLAIN_CUT: PlanCut = { columns: "horizon", rows: "none", scope: "all", boards: [] };

/** The boards the URL limits the page to (`?board=a,b`): the ids, once each; an odd id is not one, none is every board. */
function planBoardIds(query: RouteQuery): string[] {
  const v = Array.isArray(query.board) ? query.board[0] : query.board;
  return [...new Set((v ?? "").split(",").filter((id) => /^[\w-]+$/.test(id)))];
}

/** The address of the page limited to `board`: how a board's page opens the plan. */
export const planBoardPath = (board: string): string => `${planPath()}?${new URLSearchParams({ board })}`;

/** The cut of the triage: the plain one, limited to the boards of `cut` (the road's axes mean nothing to it). */
export const planTriageCut = (cut: PlanCut): PlanCut => ({ ...PLAN_PLAIN_CUT, boards: cut.boards });

/** The cut the URL asks (`?coupe=colonnes:lignes[:périmètre]`); anything odd is the plain cut, by horizons and without rows. */
export function planCut(query: RouteQuery): PlanCut {
  const v = Array.isArray(query.coupe) ? query.coupe[0] : query.coupe;
  const boards = planBoardIds(query);
  const [columns, rows, ...scope] = (v ?? "").split(":");
  if (!columns || !rows || !/^[a-z]+$/.test(columns) || !/^[a-z]+$/.test(rows)) return { ...PLAN_PLAIN_CUT, boards };
  return { columns, rows, scope: scope.join(":") || "all", boards };
}

/** The key a read of the plan at `cut` is kept under: `plan` for the plain cut (shared with the sidebar, whose badge counts the whole instance), else `plan:` and the cut's query. The one place that says it. */
export const planReadKey = (cut: PlanCut): string => {
  const q = new URLSearchParams(planCutQuery(cut)).toString();
  return q ? `plan:${q}` : "plan";
};

/** What goes into the URL for a cut: nothing for the plain one, `coupe` for its axes and `board` for the boards it is limited to. */
export const planCutQuery = (cut: PlanCut): Record<string, string> => ({
  ...(cut.columns === PLAN_PLAIN_CUT.columns && cut.rows === PLAN_PLAIN_CUT.rows && cut.scope === PLAN_PLAIN_CUT.scope ? {} : { coupe: [cut.columns, cut.rows, cut.scope].join(":") }),
  ...(cut.boards.length ? { board: cut.boards.join(",") } : {}),
});

/** The views as the tabs draw them: a link each, in the reader's language; the road keeps the cut it is shown at, and each keeps the conversation open. */
export const planTabs = ({ label }: Tongue, cut: PlanCut = PLAN_PLAIN_CUT, recruit = ""): { id: PlanTab; to: string; label: string }[] =>
  TABS.map((t) => {
    const q = new URLSearchParams({ ...planTabQuery(t.id), ...(t.id === "route" ? planCutQuery(cut) : planCutQuery(planTriageCut(cut))), ...planRecruitQuery(recruit) }).toString();
    return { id: t.id, to: q ? `${planPath()}?${q}` : planPath(), label: label(t.label) };
  });

const ROWS: readonly { rows: string; label: MessageKey }[] = [
  { rows: "none", label: tk("plan.road.rows.none") },
  { rows: "feature", label: tk("plan.road.rows.feature") },
  { rows: "board", label: tk("plan.road.rows.board") },
];

/** How the road can be grouped, as links that keep its view and its columns: the one in force is marked. Grouping drops a feature's scope. */
export const planRows = ({ label }: Tongue, cut: PlanCut): { id: string; to: string; label: string; active: boolean }[] =>
  ROWS.map((r) => {
    const q = new URLSearchParams({ vue: "route", ...planCutQuery({ ...cut, rows: r.rows, scope: "all" }) }).toString();
    return { id: r.rows, to: `${planPath()}?${q}`, label: label(r.label), active: cut.rows === r.rows };
  });

const COLUMNS: readonly { columns: string; label: MessageKey }[] = [
  { columns: "horizon", label: tk("plan.road.columns.horizon") },
  { columns: "release", label: tk("plan.road.columns.release") },
];

/** The axes the road's columns can follow, as links that keep its view and its rows: the one in force is marked. Changing it drops a feature's scope. */
export const planColumns = ({ label }: Tongue, cut: PlanCut): { id: string; to: string; label: string; active: boolean }[] =>
  COLUMNS.map((c) => {
    const q = new URLSearchParams({ vue: "route", ...planCutQuery({ ...cut, columns: c.columns, scope: "all" }) }).toString();
    return { id: c.columns, to: `${planPath()}?${q}`, label: label(c.label), active: cut.columns === c.columns };
  });
