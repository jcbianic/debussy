// The Director's answer, as its receipt is drawn (pure): which of its three steps (sent, read, resumed) are reached, whether it is lost, whether it is
// past showing. The domain computed all of it (`model.receipt`: the step, `lost_at`, `until`); this only reads the clock against it.
import type { Schemas } from "./gateway.gen.ts";

type Receipt = Schemas["AnswerReceipt"];
export type ReceiptStep = Receipt["step"];
const STEPS: ReceiptStep[] = ["sent", "read", "resumed"];

/** `reached`: the steps done, in order; `lost`: `lost_at` has come (the domain leaves it empty while the recipient runs or once it resumed); `hidden`: resumed and `until` has come. */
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

/** A reply given in place to a question that waits: the kind it answers by, the line it answers, the text (what `BaseQuestion` emits, what the page writes). */
export interface AskReply { kind: string; to: number; text: string }
