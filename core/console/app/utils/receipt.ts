import type { Schemas } from "./gateway.gen.ts";

type Receipt = Schemas["AnswerReceipt"];
export type ReceiptStep = Receipt["step"];
const STEPS: ReceiptStep[] = ["sent", "read", "resumed"];

export function receiptView(r: Receipt, now: number): { reached: ReceiptStep[]; lost: boolean; hidden: boolean } {
  const past = (iso: string) => !!iso && Date.parse(iso) <= now;
  return { reached: STEPS.slice(0, STEPS.indexOf(r.step) + 1), lost: past(r.lost_at), hidden: r.step === "resumed" && past(r.until) };
}

export interface AskReply { kind: string; to: number; text: string }
