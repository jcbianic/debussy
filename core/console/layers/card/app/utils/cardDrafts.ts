// What the Director has begun on a card and not sent, without Vue or Nuxt: the answers of a questionnaire and of a dag's boxes, kept in
// the browser. Tested by `pnpm test`.


/** What a queue or a draft is kept as in the browser: JSON, the files of its comments left out (a browser keeps none: they live as long as the page). */
export const cardKept = (x: unknown): string => JSON.stringify(x, (key, value) => (key === "files" ? undefined : value));

/** What the Director has begun and not sent on a card, kept in the browser (`sessionStorage`) so that going between the card's tab and an artifact's page loses nothing. */
export type CardAnswerDraft = { option: string; other: boolean; note: string };
/** A text typed in a question's draft: with no option chosen (or after « Autre… ») it is the free answer, after an option it stays that option's note. */
export const cardDraftTyped = (d: CardAnswerDraft, note: string): CardAnswerDraft => (d.option && !d.other ? { ...d, note } : { option: "", other: true, note });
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

/** The drafts read back from what was kept: the sound ones, none if it is not what was written. */
export function cardDraftsRead(raw: string | null): CardDrafts {
  const none: CardDrafts = { answers: {}, boxes: {} };
  try {
    const kept: unknown = raw ? JSON.parse(raw) : null;
    if (!cardIsRecord(kept)) return none;
    const answers = cardIsRecord(kept.answers) ? Object.entries(kept.answers).flatMap(([deposit, qs]) => (cardIsRecord(qs) ? [[deposit, Object.fromEntries(Object.entries(qs).filter(([, d]) => cardIsRecord(d) && typeof d.option === "string" && typeof d.other === "boolean" && typeof d.note === "string"))]] : [])) : [];
    const sound = (d: unknown) => cardIsRecord(d) && typeof d.option === "string" && typeof d.other === "boolean" && typeof d.note === "string";
    const boxes = cardIsRecord(kept.boxes) ? Object.entries(kept.boxes).filter(([, b]) => cardIsRecord(b) && cardIsRecord(b.drafts) && cardIsRecord(b.prints) && Object.values(b.drafts).every(sound) && Object.values(b.prints).every((p) => typeof p === "string")) : [];
    return { answers: Object.fromEntries(answers) as CardAnswerDrafts, boxes: Object.fromEntries(boxes) as CardBoxDrafts };
  } catch {
    return none;
  }
}
