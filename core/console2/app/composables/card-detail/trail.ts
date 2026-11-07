// Ce que la démo laisse derrière un geste : un message au fil de la tâche et une ligne au journal. Un vrai cœur les produit lui-même ; seuls les adaptateurs
// de démo passent ici.
import type { CardDetail, JournalEvent, Message, Thread } from "~/data/types";
import type { CardCtx } from "./context";

export type CardTrail = ReturnType<typeof useCardTrail>;

export function useCardTrail(ctx: CardCtx) {
  const extra = useState<Record<string, JournalEvent[]>>("card-journal-extra", () => ({}));
  const threadOf = (): Thread | undefined => { const c = ctx.card.value; return ctx.threadFor(ctx.id.value) ?? (c?.session ? ctx.threadFor(c.session) : undefined); };
  // Un message du Director au fil de la tâche ; rend le fil (pour ce que le geste y change d'autre).
  function say(kind: NonNullable<Message["kind"]>, text: string, idPrefix: string): Thread | undefined {
    const t = threadOf();
    if (t) { t.messages.push({ id: `${idPrefix}${Date.now()}`, from: "human", author: "Jean-Christophe", atMin: 0, kind, text }); t.lastMin = 0; t.unread = 0; }
    return t;
  }
  function journal(kind: JournalEvent["kind"], text: string) {
    const step = ctx.card.value?.step ?? "building";
    extra.value = { ...extra.value, [ctx.id.value]: [{ id: `jx${Date.now()}`, atMin: 0, step, who: "Jean-Christophe", kind, text }, ...(extra.value[ctx.id.value] ?? [])] };
  }
  // Le détail avec ce que la démo a ajouté au journal.
  const patch = (d: CardDetail): CardDetail => { const x = extra.value[ctx.id.value]; return x?.length ? { ...d, journal: [...x, ...d.journal] } : d; };
  return { say, journal, patch };
}
