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

/** The views as the tabs draw them: a link each, in the reader's language. */
export const planTabs = ({ label }: Tongue): { id: PlanTab; to: string; label: string }[] =>
  TABS.map((t) => {
    const q = new URLSearchParams(planTabQuery(t.id)).toString();
    return { id: t.id, to: q ? `${planPath()}?${q}` : planPath(), label: label(t.label) };
  });
