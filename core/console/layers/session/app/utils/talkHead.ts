export interface TalkHeadRow {
  title: string; current?: { title: string } | null; cost_usd: number; archived: boolean; outcome: string; working: boolean; due: boolean;
}

export type TalkHeadKind = "new" | "live" | "archived" | "done" | "dropped";

export interface TalkHeadView {
  kind: TalkHeadKind;
  title: string;
  cost: number | null;
  working: boolean;
  full: boolean;
}

export function sessionTalkHead(row: TalkHeadRow | null | undefined, session: { title: string } | null | undefined, fresh: boolean): TalkHeadView {
  if (fresh || (!row && !session)) return { kind: "new", title: "", cost: null, working: false, full: false };
  if (!row) return { kind: "live", title: session!.title, cost: null, working: false, full: false };
  const kind: TalkHeadKind = !row.archived ? "live" : row.outcome === "done" ? "done" : row.outcome === "dropped" ? "dropped" : "archived";
  return { kind, title: row.current?.title || row.title, cost: row.cost_usd, working: row.working, full: row.due };
}
