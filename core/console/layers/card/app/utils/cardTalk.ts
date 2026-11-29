// The questions of a card's handler as the conversation shows them, without Vue or Nuxt: the asks of the tail (a line of the journal that
// waits for an answer, or one answered and not yet carried by a run), and the target of the field (what it answers). Tested by `pnpm test`.
import type { CardDetail, CardWaitingLine } from "./cards.ts";

/** What answered an ask: its text, the kind of line that wrote it (and its label), and when. */
export interface CardTalkAnswer { text: string; kind: string; label: string; at: string }
/** An ask of the tail: a question the handler wrote, by its place in the journal. `line` is set while it waits (what its board says of it:
 *  who may answer and with which kinds); once answered, `answer` is. */
export interface CardTalkAsk {
  id: number; state: "pending" | "done"; text: string; label: string; who: string; at: string;
  line: CardWaitingLine | null; answer: CardTalkAnswer | null;
}
/** What the field answers: an ask that waits and that the Director may answer. */
export type CardTalkTarget = CardTalkAsk & { line: CardWaitingLine };

/** The asks to show at the end of the thread, by place: the lines that wait, and the lines answered until a run has begun after their
 *  answer (`lastRunStart`: from then on the run carries the answer, said to whoever asked, and a line from before the runs would show
 *  after newer ones). */
export function cardTalkAsks(d: Pick<CardDetail, "waiting" | "journal">, lastRunStart: string | null): CardTalkAsk[] {
  const pending = d.waiting.map((w): CardTalkAsk => ({ id: w.id, state: "pending", text: w.text, label: w.label, who: w.actor_name, at: w.at, line: w, answer: null }));
  const waiting = new Set(pending.map((a) => a.id));
  const done = d.journal.flatMap((l): CardTalkAsk[] => {
    const a = d.journal.find((x) => x.to === l.id);
    if (!a || waiting.has(l.id) || (lastRunStart && Date.parse(lastRunStart) > Date.parse(a.at))) return [];
    return [{ id: l.id, state: "done", text: l.text, label: l.label, who: l.actor_name, at: l.at, line: null, answer: { text: a.text, kind: a.kind, label: a.label, at: a.at } }];
  });
  return [...pending, ...done].sort((a, b) => a.id - b.id);
}

/** The target of the field: the ask chosen while it still waits and the Director may answer it, else the last such ask; none after ✕ (`dismissed`). */
export function cardTalkTarget(asks: readonly CardTalkAsk[], chosen: number | null, dismissed: boolean): CardTalkTarget | null {
  if (dismissed) return null;
  const targets = asks.filter((a): a is CardTalkTarget => !!a.line?.answerable.length);
  return targets.find((a) => a.id === chosen) ?? targets.at(-1) ?? null;
}
