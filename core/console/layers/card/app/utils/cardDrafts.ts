// What the Director has begun on a card and not sent, without Vue or Nuxt: the answers of a questionnaire and of a dag's boxes, kept in
// the browser. Tested by `pnpm test`.


/** What a queue or a draft is kept as in the browser: JSON, the files of its comments left out (a browser keeps none: they live as long as the page). */
export const cardKept = (x: unknown): string => JSON.stringify(x, (key, value) => (key === "files" ? undefined : value));

/** What the Director has begun and not sent on a question, kept in the browser (`sessionStorage`) so that going between the card's tab and an artifact's page loses nothing.
 *  Three places, never shared: the free text of « Autre » (`free`), and a note for each option (`notes`, by option). Choosing an option or « Autre » moves none of them. */
export type CardAnswerDraft = { option: string; other: boolean; free: string; notes: Record<string, string> };
export type CardDraftState = "none" | "todo" | "done";
/** The draft an answer already given starts from: an answer with no option is a free text, else the note belongs to its option. */
export const cardDraftFrom = (answer?: { option: string; note: string } | null): CardAnswerDraft =>
  !answer ? { option: "", other: false, free: "", notes: {} }
    : answer.option ? { option: answer.option, other: false, free: "", notes: answer.note ? { [answer.option]: answer.note } : {} }
      : { option: "", other: true, free: answer.note, notes: {} };
/** Whether a draft is an answer: « Autre » is one once its text is written (before, it is to complete), else an option is. */
export const cardDraftState = (d: CardAnswerDraft): CardDraftState => (d.other ? (d.free.trim() ? "done" : "todo") : d.option ? "done" : "none");
/** What leaves with a draft: the free text and no option, or the option and its own note, never another option's. */
export const cardDraftSent = (d: CardAnswerDraft): { option: string; note: string } =>
  d.other ? { option: "", note: d.free.trim() } : { option: d.option, note: (d.notes[d.option] ?? "").trim() };
/** The answers drafted to a questionnaire's questions, by question, for each deposit of it (its artifact id). */
export type CardAnswerDrafts = Record<string, Record<string, CardAnswerDraft>>;
/** What is begun in a box of a dag: its drafts by question, and the print each question had when it was drafted (a question rewritten since loses its draft). The boxes are by `<type>:<box>`. */
export type CardBoxDraft = { drafts: Record<string, CardAnswerDraft>; prints: Record<string, string> };
export type CardBoxDrafts = Record<string, CardBoxDraft>;
export type CardDrafts = { answers: CardAnswerDrafts; boxes: CardBoxDrafts };

/** Where a card's drafts (and, apart, the proposal of its prototype) are kept in the browser, one each per card. */
export const cardDraftsStore = (card: string) => `debussy:card:${card}:drafts`;
export const cardProposalStore = (card: string) => `debussy:card:${card}:proposal`;

export const cardIsRecord = (x: unknown): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x);

const soundDraft = (d: unknown) => cardIsRecord(d) && typeof d.option === "string" && typeof d.other === "boolean" && typeof d.free === "string" && cardIsRecord(d.notes) && Object.values(d.notes).every((n) => typeof n === "string");

/** The drafts read back from what was kept: the sound ones, none if it is not what was written. */
export function cardDraftsRead(raw: string | null): CardDrafts {
  const none: CardDrafts = { answers: {}, boxes: {} };
  try {
    const kept: unknown = raw ? JSON.parse(raw) : null;
    if (!cardIsRecord(kept)) return none;
    const answers = cardIsRecord(kept.answers) ? Object.entries(kept.answers).flatMap(([deposit, qs]) => (cardIsRecord(qs) ? [[deposit, Object.fromEntries(Object.entries(qs).filter(([, d]) => soundDraft(d)))]] : [])) : [];
    const boxes = cardIsRecord(kept.boxes) ? Object.entries(kept.boxes).filter(([, b]) => cardIsRecord(b) && cardIsRecord(b.drafts) && cardIsRecord(b.prints) && Object.values(b.drafts).every(soundDraft) && Object.values(b.prints).every((p) => typeof p === "string")) : [];
    return { answers: Object.fromEntries(answers) as CardAnswerDrafts, boxes: Object.fromEntries(boxes) as CardBoxDrafts };
  } catch {
    return none;
  }
}
