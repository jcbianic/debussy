// What the page Planification's address says, without Vue or Nuxt: its view (`?vue=`). Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** The views of the page: the intakes to sort, or the road by horizons. */
export type PlanTab = "tri" | "route";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

export const planPath = (): string => "/plan";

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
export interface PlanCut { columns: string; rows: string; scope: string }
const PLAIN: PlanCut = { columns: "horizon", rows: "none", scope: "all" };

/** The cut the URL asks (`?coupe=colonnes:lignes[:périmètre]`); anything odd is the plain cut, by horizons and without rows. */
export function planCut(query: RouteQuery): PlanCut {
  const v = Array.isArray(query.coupe) ? query.coupe[0] : query.coupe;
  const [columns, rows, ...scope] = (v ?? "").split(":");
  if (!columns || !rows || !/^[a-z]+$/.test(columns) || !/^[a-z]+$/.test(rows)) return PLAIN;
  return { columns, rows, scope: scope.join(":") || "all" };
}

/** What goes into the URL for a cut: nothing for the plain one. */
export const planCutQuery = (cut: PlanCut): Record<string, string> =>
  cut.columns === PLAIN.columns && cut.rows === PLAIN.rows && cut.scope === PLAIN.scope ? {} : { coupe: [cut.columns, cut.rows, cut.scope].join(":") };

/** The views as the tabs draw them: a link each, in the reader's language; the road keeps the cut it is shown at. */
export const planTabs = ({ label }: Tongue, cut: PlanCut = PLAIN): { id: PlanTab; to: string; label: string }[] =>
  TABS.map((t) => {
    const q = new URLSearchParams({ ...planTabQuery(t.id), ...(t.id === "route" ? planCutQuery(cut) : {}) }).toString();
    return { id: t.id, to: q ? `${planPath()}?${q}` : planPath(), label: label(t.label) };
  });
