// What the head of a conversation's panel says (SessionTalkHead): which kind of conversation it is, its title, its cost, whether it works and
// whether it is full. Pure. The row is a conversation as an agent's brick gives it (an `AssignmentView`), read structurally: this layer names no Agent.

/** The conversation, as far as the head reads it. */
export interface TalkHeadRow {
  title: string; current?: { title: string } | null; cost_usd: number; archived: boolean; outcome: string; working: boolean; due: boolean;
}

/** A conversation's kind: `new` (its first message makes it born), `live`, or ended: `archived`, `done`, `dropped`. */
export type TalkHeadKind = "new" | "live" | "archived" | "done" | "dropped";

export interface TalkHeadView {
  kind: TalkHeadKind;
  /** Its title; empty for a new conversation (the head says « Nouvelle conversation »). */
  title: string;
  /** What it cost; null where the head shows none (a new conversation, or a session with no row). */
  cost: number | null;
  /** Its current session is in a run or has a message waiting. */
  working: boolean;
  /** Its context reached the threshold. */
  full: boolean;
}

/** The head of `row`, the conversation shown, whose session is `session` (null: none yet); `fresh`: a new conversation is being begun. */
export function sessionTalkHead(row: TalkHeadRow | null | undefined, session: { title: string } | null | undefined, fresh: boolean): TalkHeadView {
  if (fresh || (!row && !session)) return { kind: "new", title: "", cost: null, working: false, full: false };
  if (!row) return { kind: "live", title: session!.title, cost: null, working: false, full: false };
  const kind: TalkHeadKind = !row.archived ? "live" : row.outcome === "done" ? "done" : row.outcome === "dropped" ? "dropped" : "archived";
  return { kind, title: row.current?.title || row.title, cost: row.cost_usd, working: row.working, full: row.due };
}
