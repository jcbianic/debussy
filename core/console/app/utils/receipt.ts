import type { Schemas } from "./gateway.gen.ts";

type Receipt = Schemas["AnswerReceipt"];
export type ReceiptStep = Receipt["step"];
const STEPS: ReceiptStep[] = ["sent", "read", "resumed"];

export function receiptView(r: Receipt, now: number): { reached: ReceiptStep[]; lost: boolean; hidden: boolean } {
  const past = (iso: string) => !!iso && Date.parse(iso) <= now;
  return { reached: STEPS.slice(0, STEPS.indexOf(r.step) + 1), lost: past(r.lost_at), hidden: r.step === "resumed" && past(r.until) };
}

/** The instant since which these receipts read as they read at `now`: the last of their `lost_at` and `until` that has come (0 while none has). A
 * receipt read at it reads as at `now`, and it moves only when one of them comes: a list words its receipts from it, not from each tick. */
export function receiptAt(receipts: readonly Receipt[], now: number): number {
  let at = 0;
  for (const r of receipts) for (const iso of [r.lost_at, r.until]) { const t = iso ? Date.parse(iso) : NaN; if (t <= now && t > at) at = t; }
  return at;
}

export interface AskReply { kind: string; to: number; text: string }
