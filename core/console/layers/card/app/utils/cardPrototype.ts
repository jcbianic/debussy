// What a card's prototype says to its page, without Vue or Nuxt: the message it posts, checked, and how its proposal is said. Tested by
// `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardGroup } from "./cards.ts";

/** What a prototype's frame may say to the page: a choice among the options of a questionnaire (its line, the question, the option, a note
 *  with it), or a note on its own. The core checks them against the questionnaire, as it does an answer of the Director. */
export type CardPrototypeMessage =
  | { type: "choice"; artifact: number; question: string; option: string; note?: string }
  | { type: "note"; text: string };
/** The kind of journal line a note outside any question is written as: the type of the card's board declares it, the Director writes it.
 *  The word is also in the invite the Board brick gives a session that writes a prototype (`PROTOTYPE`, board/model.py): change both. */
export const CARD_PROTOTYPE_NOTE = "prototype-answer";
const PROTOTYPE_ID_MAX = 200;      // an option or a question is a word
const PROTOTYPE_TEXT_MAX = 4000;   // a note: the core refuses a longer one itself; this only keeps an absurd message from being sent

const protoString = (v: unknown, max: number): v is string => typeof v === "string" && v.length <= max;
/** The message a prototype's frame sent, if it is one of the two above: exactly their fields, each of its kind and at most so long;
 *  anything else (an unknown field, another type, a text too long) is none, so that the page ignores it. Nothing else is decided here. */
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

/** What a prototype proposes, said to the Director who confirms it: the answer with the question and the option as the questionnaire says
 *  them (by their ids when the questionnaire is not found), or the note. */
export function cardPrototypeProposal(m: CardPrototypeMessage, groups: readonly CardGroup[], { t }: Tongue): string {
  if (m.type === "note") return t("card.proposal.note", { text: m.text });
  const asked = groups.flatMap((g) => g.types).flatMap((t) => t.versions).flatMap((v) => v.deposits).find((d) => d.id === m.artifact)?.questions.find((q) => q.id === m.question);
  const option = asked?.options.find((o) => o.id === m.option)?.label ?? m.option;
  const question = asked?.text ?? m.question;
  return m.note ? t("card.proposal.answerNote", { option, question, note: m.note }) : t("card.proposal.answer", { option, question });
}
