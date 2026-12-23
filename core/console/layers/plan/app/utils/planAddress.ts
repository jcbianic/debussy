// What the page Planification's address says, without Vue or Nuxt: its view (`?vue=`). Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type PlanTab = "tri" | "route";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

export const planPath = (): string => "/plan";

export function planRecruit(query: RouteQuery): string {
  const v = Array.isArray(query.recrue) ? query.recrue[0] : query.recrue;
  return v ?? "";
}

export const planRecruitQuery = (recruit: string): Record<string, string> => (recruit ? { recrue: recruit } : {});

const TABS: readonly { id: PlanTab; label: MessageKey }[] = [
  { id: "tri", label: tk("plan.tabs.triage") },
  { id: "route", label: tk("plan.tabs.road") },
];

export function planTab(query: RouteQuery): PlanTab {
  const v = Array.isArray(query.vue) ? query.vue[0] : query.vue;
  return v === "route" ? "route" : "tri";
}

/** What goes into the URL: nothing for the triage, so that the page has a plain address. */
export const planTabQuery = (tab: PlanTab): Record<string, string> => (tab === "route" ? { vue: "route" } : {});

/** How the road is cut (what its columns, its rows and its scope are). The core says which cuts it admits; the address only carries one. */
export interface PlanCut { columns: string; rows: string; scope: string; boards: string[] }
export const PLAN_PLAIN_CUT: PlanCut = { columns: "horizon", rows: "none", scope: "all", boards: [] };

function planBoardIds(query: RouteQuery): string[] {
  const v = Array.isArray(query.board) ? query.board[0] : query.board;
  return [...new Set((v ?? "").split(",").filter((id) => /^[\w-]+$/.test(id)))];
}

export const planBoardPath = (board: string): string => `${planPath()}?${new URLSearchParams({ board })}`;

export const planTriageCut = (cut: PlanCut): PlanCut => ({ ...PLAN_PLAIN_CUT, boards: cut.boards });

/** The cut the URL asks (`?coupe=colonnes:lignes[:périmètre]`); anything odd is the plain cut, by horizons and without rows. */
export function planCut(query: RouteQuery): PlanCut {
  const v = Array.isArray(query.coupe) ? query.coupe[0] : query.coupe;
  const boards = planBoardIds(query);
  const [columns, rows, ...scope] = (v ?? "").split(":");
  if (!columns || !rows || !/^[a-z]+$/.test(columns) || !/^[a-z]+$/.test(rows)) return { ...PLAN_PLAIN_CUT, boards };
  return { columns, rows, scope: scope.join(":") || "all", boards };
}

/** What tells two cuts apart, the one an answer carries from the one the address asks. */
export const planCutKey = (cut: { columns: string; rows: string; scope: string; boards?: readonly string[] }): string => [cut.columns, cut.rows, cut.scope, (cut.boards ?? []).join(",")].join(":");

/** The key a read of the plan at `cut` is kept under: `plan` for the plain cut (shared with the sidebar, whose badge counts the whole instance), else `plan:` and the cut's query. The one place that says it. */
export const planReadKey = (cut: PlanCut): string => {
  const q = new URLSearchParams(planCutQuery(cut)).toString();
  return q ? `plan:${q}` : "plan";
};

export const planCutQuery = (cut: PlanCut): Record<string, string> => ({
  ...(cut.columns === PLAN_PLAIN_CUT.columns && cut.rows === PLAN_PLAIN_CUT.rows && cut.scope === PLAN_PLAIN_CUT.scope ? {} : { coupe: [cut.columns, cut.rows, cut.scope].join(":") }),
  ...(cut.boards.length ? { board: cut.boards.join(",") } : {}),
});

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

export const planRows = ({ label }: Tongue, cut: PlanCut): { id: string; to: string; label: string; active: boolean }[] =>
  ROWS.map((r) => {
    const q = new URLSearchParams({ vue: "route", ...planCutQuery({ ...cut, rows: r.rows, scope: "all" }) }).toString();
    return { id: r.rows, to: `${planPath()}?${q}`, label: label(r.label), active: cut.rows === r.rows };
  });

const COLUMNS: readonly { columns: string; label: MessageKey }[] = [
  { columns: "horizon", label: tk("plan.road.columns.horizon") },
  { columns: "release", label: tk("plan.road.columns.release") },
];

export const planColumns = ({ label }: Tongue, cut: PlanCut): { id: string; to: string; label: string; active: boolean }[] =>
  COLUMNS.map((c) => {
    const q = new URLSearchParams({ vue: "route", ...planCutQuery({ ...cut, columns: c.columns, scope: "all" }) }).toString();
    return { id: c.columns, to: `${planPath()}?${q}`, label: label(c.label), active: cut.columns === c.columns };
  });
