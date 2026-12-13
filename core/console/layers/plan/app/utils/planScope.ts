// The scope selector's model, without Vue or Nuxt: what the page can be limited to (every board, a group of the instance's boards, or one board)
// and which option the address says. The plan only knows a list of boards: a group is translated into one here. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { PlanCut } from "./planAddress.ts";

/** An option of the selector: `all` (no board), a `group` (its boards, by `name`), or one `board`; `boards` is what goes into the address. */
export interface PlanScope { id: string; kind: "all" | "group" | "board"; name: string; boards: string[] }

type Listed = Pick<Schemas["BoardListing"]["boards"][number], "id" | "name" | "group" | "group_rank" | "post" | "problem">;

/** The options the listing offers: every board, then each named group (its boards in the listing's order), then each board that is not a post. */
export function planScopes(listing: { boards: readonly Listed[] } | undefined): PlanScope[] {
  const own = (listing?.boards ?? []).filter((b) => !b.post);
  const named = [...new Set(own.filter((b) => b.group).sort((a, b) => a.group_rank - b.group_rank).map((b) => b.group))];
  return [
    { id: "all", kind: "all", name: "", boards: [] },
    ...named.map((g): PlanScope => ({ id: `group:${g}`, kind: "group", name: g, boards: own.filter((b) => b.group === g).map((b) => b.id) })),
    ...own.map((b): PlanScope => ({ id: `board:${b.id}`, kind: "board", name: b.name, boards: [b.id] })),
  ];
}

const same = (a: readonly string[], b: readonly string[]) => a.length === b.length && [...a].sort().join() === [...b].sort().join();

/** The option in force: the one whose boards are those of the cut (a group, a board, or all). None when the cut's boards are a mix: the selector then says how many. */
export const planScopeOf = (cut: Pick<PlanCut, "boards">, scopes: readonly PlanScope[]): PlanScope | undefined =>
  scopes.find((s) => same(s.boards, cut.boards));

/** The board an idea noted in this scope is born on: the cut's board when it has exactly one, else none. */
export const planCaptureBoard = (cut: Pick<PlanCut, "boards">): string => (cut.boards.length === 1 ? cut.boards[0]! : "");
