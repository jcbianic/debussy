// Without Vue or Nuxt.


/** The files of its comments are left out: a browser keeps none, they live as long as the page. */
export const cardKept = (x: unknown): string => JSON.stringify(x, (key, value) => (key === "files" ? undefined : value));

/** Three places, never shared: the free text of « Autre » (`free`) and a note for each option (`notes`). Choosing an option or « Autre » moves none of them. */
export type CardAnswerDraft = { option: string; other: boolean; free: string; notes: Record<string, string> };
export type CardDraftState = "none" | "todo" | "done";
export const cardDraftFrom = (answer?: { option: string; note: string } | null): CardAnswerDraft =>
  !answer ? { option: "", other: false, free: "", notes: {} }
    : answer.option ? { option: answer.option, other: false, free: "", notes: answer.note ? { [answer.option]: answer.note } : {} }
      : { option: "", other: true, free: answer.note, notes: {} };
/** « Autre » is an answer once its text is written (before, it is to complete), else an option is. */
export const cardDraftState = (d: CardAnswerDraft): CardDraftState => (d.other ? (d.free.trim() ? "done" : "todo") : d.option ? "done" : "none");
export const cardDraftSent = (d: CardAnswerDraft): { option: string; note: string } =>
  d.other ? { option: "", note: d.free.trim() } : { option: d.option, note: (d.notes[d.option] ?? "").trim() };
/** Whether the draft says what the card already carries: nothing of it waits to be sent. */
export function cardDraftIsAnswer(d: CardAnswerDraft, answer?: { option: string; note: string } | null): boolean {
  const sent = cardDraftSent(d);
  return !!answer && sent.option === answer.option && sent.note === answer.note.trim();
}
export type CardAnswerDrafts = Record<string, Record<string, CardAnswerDraft>>;
/** A question rewritten since loses its draft: each question keeps the print it had when it was drafted. */
export type CardBoxDraft = { drafts: Record<string, CardAnswerDraft>; prints: Record<string, string> };
export type CardBoxDrafts = Record<string, CardBoxDraft>;
export type CardDrafts = { answers: CardAnswerDrafts; boxes: CardBoxDrafts };

export const cardDraftsStore = (card: string) => `debussy:card:${card}:drafts`;
export const cardProposalStore = (card: string) => `debussy:card:${card}:proposal`;

export const cardIsRecord = (x: unknown): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x);

const soundDraft = (d: unknown) => cardIsRecord(d) && typeof d.option === "string" && typeof d.other === "boolean" && typeof d.free === "string" && cardIsRecord(d.notes) && Object.values(d.notes).every((n) => typeof n === "string");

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
