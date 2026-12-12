// What a composer suggests when the Director types `@` (an agent) or `#` (a card), without Vue or Nuxt. The two signs only open the
// list: choosing replaces the sign and what followed it with the precise id, which is what the agent reads (it gives the sign no
// meaning). Tested by `pnpm test`.
import type { InjectionKey } from "vue";
import type { Tongue } from "./format.ts";
import { matchRank } from "./fuzzy.ts";
import { nameAndTitle } from "./persona.ts";

export type MentionTrigger = "@" | "#";
/** A suggestion: what the Director reads (`label`), and what the message gets (`insert`). */
export type Mention = { id: string; label: string; insert: string };
/** Where a composer finds its suggestions: the shell provides it (`useMentions`); without one, a composer suggests nothing. */
export type MentionSource = (trigger: MentionTrigger, query: string) => Promise<Mention[]>;
export const MENTIONS: InjectionKey<MentionSource> = Symbol("mentions");

/** The sign being typed just before the caret, at the start of a word, and what follows it; null when there is none. */
export function mentionAt(text: string, caret: number): { trigger: MentionTrigger; query: string; start: number } | null {
  const found = /(^|\s)([@#])([^\s@#]*)$/.exec(text.slice(0, caret));
  if (!found) return null;
  const query = found[3]!;
  return { trigger: found[2] as MentionTrigger, query, start: caret - query.length - 1 };
}

/** Where a composer's list goes: above its card, `gap` away, when it fits there or there is more room above; else below. Held in the
 *  window by `margin`; it scrolls alone past `maxHeight`; no wider than the card less 16. Exactly one of `top` / `bottom` is given. */
export function mentionsPlace(
  card: { left: number; top: number; bottom: number; width: number },
  list: { width: number; height: number },
  win: { width: number; height: number }, gap = 4, margin = 8,
): { left: number; top?: number; bottom?: number; maxHeight: number; maxWidth: number } {
  const above = card.top - gap - margin;
  const below = win.height - card.bottom - gap - margin;
  const up = list.height <= above || above >= below;
  return {
    left: Math.max(margin, Math.min(card.left + 8, win.width - margin - list.width)),
    ...(up ? { bottom: win.height - card.top + gap } : { top: card.bottom + gap }),
    maxHeight: Math.max(0, up ? above : below),
    maxWidth: Math.max(0, card.width - 16),
  };
}

/** The text with the sign and its query (from `start` to `caret`) replaced by `insert` and a space, and where the caret goes. */
export function mentioned(text: string, start: number, caret: number, insert: string): { text: string; caret: number } {
  const after = text.slice(caret);
  const gap = after.startsWith(" ") ? "" : " ";
  return { text: `${text.slice(0, start)}${insert}${gap}${after}`, caret: start + insert.length + 1 };
}

/** The agents that match what was typed (by id, name or title; case and accents ignored, a small typo forgiven, the exact ones first), each shown as « name — title » (the name alone without a title); the message gets
 * « agent Name (id: id) », or « agent id » for one with no name. */
export function agentMentions(agents: { id: string; name: string; title?: string }[], query: string, tongue: Pick<Tongue, "t">, max = 8): Mention[] {
  const rank = (a: { id: string; name: string; title?: string }) => {
    const ranks = [a.id, a.name, a.title ?? ""].map((t) => matchRank(t, query)).filter((r) => r !== null);
    return ranks.length ? Math.min(...ranks) : null;
  };
  return agents
    .map((a, i) => ({ a, i, r: rank(a) }))
    .filter((x) => x.r !== null)
    .sort((x, y) => x.r! - y.r! || x.i - y.i) // exact (accents and case ignored) before approached
    .map((x) => x.a)
    .slice(0, max)
    .map((a) => ({ id: a.id, label: a.name ? nameAndTitle(a, "option", tongue) : "agent sans nom", insert: a.name ? `agent ${a.name} (id: ${a.id})` : `agent ${a.id}` }));
}

/** The cards, each as « Title · carte 7 »; the message gets « carte Title (id: 7) », as an agent is cited. */
export function cardMentions(cards: { id: number; title: string }[]): Mention[] {
  return cards.map((c) => ({ id: String(c.id), label: `${c.title} · carte ${c.id}`, insert: `carte ${c.title} (id: ${c.id})` }));
}
