import type { InjectionKey } from "vue";
import type { Tongue } from "./format.ts";
import { matchRank } from "./fuzzy.ts";
import { nameAndTitle } from "./persona.ts";

export type MentionTrigger = "@" | "#";
export type Mention = { id: string; label: string; insert: string };
export type MentionSource = (trigger: MentionTrigger, query: string) => Promise<Mention[]>;
export const MENTIONS: InjectionKey<MentionSource> = Symbol("mentions");

export function mentionAt(text: string, caret: number): { trigger: MentionTrigger; query: string; start: number } | null {
  const found = /(^|\s)([@#])([^\s@#]*)$/.exec(text.slice(0, caret));
  if (!found) return null;
  const query = found[3]!;
  return { trigger: found[2] as MentionTrigger, query, start: caret - query.length - 1 };
}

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

export function mentioned(text: string, start: number, caret: number, insert: string): { text: string; caret: number } {
  const after = text.slice(caret);
  const gap = after.startsWith(" ") ? "" : " ";
  return { text: `${text.slice(0, start)}${insert}${gap}${after}`, caret: start + insert.length + 1 };
}

export function agentMentions(agents: { id: string; name: string; title?: string }[], query: string, tongue: Pick<Tongue, "t">, max = 8): Mention[] {
  const rank = (a: { id: string; name: string; title?: string }) => {
    const ranks = [a.id, a.name, a.title ?? ""].map((t) => matchRank(t, query)).filter((r) => r !== null);
    return ranks.length ? Math.min(...ranks) : null;
  };
  return agents
    .map((a, i) => ({ a, i, r: rank(a) }))
    .filter((x) => x.r !== null)
    .sort((x, y) => x.r! - y.r! || x.i - y.i)
    .map((x) => x.a)
    .slice(0, max)
    .map((a) => ({ id: a.id, label: a.name ? nameAndTitle(a, "option", tongue) : "agent sans nom", insert: a.name ? `agent ${a.name} (id: ${a.id})` : `agent ${a.id}` }));
}

export function cardMentions(cards: { id: number; title: string }[]): Mention[] {
  return cards.map((c) => ({ id: String(c.id), label: `${c.title} · carte ${c.id}`, insert: `carte ${c.title} (id: ${c.id})` }));
}
