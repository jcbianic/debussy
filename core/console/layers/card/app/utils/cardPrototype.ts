// Without Vue or Nuxt.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardGroup } from "./cards.ts";

/** The core checks them against the questionnaire, as it does an answer of the Director. */
export type CardPrototypeMessage =
  | { type: "choice"; artifact: number; question: string; option: string; note?: string }
  | { type: "note"; text: string };
/** The word is also in the invite the Board brick gives a session that writes a prototype (`PROTOTYPE`, board/model.py): change both. */
export const CARD_PROTOTYPE_NOTE = "prototype-answer";
const PROTOTYPE_ID_MAX = 200;
const PROTOTYPE_TEXT_MAX = 4000;   // a note: the core refuses a longer one itself; this only keeps an absurd message from being sent

const protoString = (v: unknown, max: number): v is string => typeof v === "string" && v.length <= max;
/** Exactly their fields, each of its kind and at most so long; anything else is none, so that the page ignores it. */
export function cardPrototypeMessage(data: unknown): CardPrototypeMessage | null {
  if (typeof data !== "object" || data === null || Array.isArray(data)) return null;
  const m = data as Record<string, unknown>;
  const only = (...keys: string[]) => Object.keys(m).every((k) => keys.includes(k));
  if (m.type === "note") return only("type", "text") && protoString(m.text, PROTOTYPE_TEXT_MAX) && m.text.trim() ? { type: "note", text: m.text } : null;
  if (m.type !== "choice" || !only("type", "artifact", "question", "option", "note")) return null;
  if (!Number.isSafeInteger(m.artifact) || (m.artifact as number) < 1) return null;
  if (!protoString(m.question, PROTOTYPE_ID_MAX) || !protoString(m.option, PROTOTYPE_ID_MAX) || !m.question || !m.option) return null;
  if (m.note !== undefined && !protoString(m.note, PROTOTYPE_TEXT_MAX)) return null;
  return { type: "choice", artifact: m.artifact as number, question: m.question, option: m.option, ...(m.note !== undefined && { note: m.note }) };
}

export function cardPrototypeProposal(m: CardPrototypeMessage, groups: readonly CardGroup[], { t }: Tongue): string {
  if (m.type === "note") return t("card.proposal.note", { text: m.text });
  const asked = groups.flatMap((g) => g.types).flatMap((t) => t.versions).flatMap((v) => v.deposits).find((d) => d.id === m.artifact)?.questions.find((q) => q.id === m.question);
  const option = asked?.options.find((o) => o.id === m.option)?.label ?? m.option;
  const question = asked?.text ?? m.question;
  return m.note ? t("card.proposal.answerNote", { option, question, note: m.note }) : t("card.proposal.answer", { option, question });
}
