import type { Tongue } from "./format.ts";
import { countsByLabel } from "./observability.ts";

export type Tally = Readonly<Record<string, number>>;

export function tallyBy<T>(items: readonly T[], sourceOf: (item: T) => string): Tally {
  const out: Record<string, number> = {};
  for (const item of items) out[sourceOf(item)] = (out[sourceOf(item)] ?? 0) + 1;
  return out;
}

export const tallyTotal = (tally: Tally | null | undefined, source = ""): number | null =>
  !tally ? null : source ? (tally[source] ?? 0) : Object.values(tally).reduce((sum, n) => sum + n, 0);

export function tallyAdd(a: Tally, b: Tally): Tally {
  const out: Record<string, number> = { ...a };
  for (const [source, n] of Object.entries(b)) out[source] = (out[source] ?? 0) + n;
  return out;
}

export function tabCounts(tallies: Readonly<Record<string, Tally | null | undefined>>, tongue: Tongue, source = ""): Record<string, number | null> {
  return countsByLabel(Object.fromEntries(Object.entries(tallies).map(([key, tally]) => [key, tallyTotal(tally, source)])), tongue);
}

export interface LibraryFilter { source: string; q?: string }

const first = (value: unknown): string => { const v = [value].flat()[0]; return typeof v === "string" ? v : ""; };

export const libraryFilterOf = (query: Readonly<Record<string, unknown>>): { source: string; q: string } => ({ source: first(query.source), q: first(query.q) });

export function libraryFilterQuery<Q extends Readonly<Record<string, unknown>>>(query: Q, { source, q }: LibraryFilter): Record<string, unknown> {
  const { source: _source, q: _q, ...rest } = query;
  return { ...rest, ...(source ? { source } : {}), ...(q ? { q } : {}) };
}

/** `n`: what all the shelves hold from it, null until each is read. */
export function librarySourceOptions(tallies: Readonly<Record<string, Tally | null | undefined>>, apart: readonly string[], sources: readonly string[]): { source: string; n: number | null }[] {
  const shelves = Object.entries(tallies).filter(([label]) => !apart.includes(label)).map(([, tally]) => tally), read = shelves.filter((tally) => !!tally);
  return sources.map((source) => ({ source, n: read.length < shelves.length ? null : read.reduce((sum, tally) => sum + (tally[source] ?? 0), 0) }));
}

export const libraryFrom = (source: string, filter: LibraryFilter): boolean => !filter.source || source === filter.source;

export function libraryLink(to: string, { source, q }: LibraryFilter): string {
  const parts = [source ? `source=${encodeURIComponent(source)}` : "", q ? `q=${encodeURIComponent(q)}` : ""].filter(Boolean);
  return parts.length ? `${to}?${parts.join("&")}` : to;
}

const fold = (text: string): string => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

export function libraryMatches(q: string | undefined, ...fields: readonly (string | undefined)[]): boolean {
  const words = fold(q ?? "").split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const text = fields.map((f) => fold(f ?? "")).join("\n");
  return words.every((w) => text.includes(w));
}

export const libraryFits = (filter: LibraryFilter, source: string, ...fields: readonly (string | undefined)[]): boolean =>
  libraryFrom(source, filter) && libraryMatches(filter.q, ...fields);

export const libraryElsewhere = (counts: Readonly<Record<string, number | null>>, tabs: readonly { to: string; label: string }[], current: string): { to: string; label: string; n: number }[] =>
  tabs.filter((t) => t.to.split("?")[0] !== current && (counts[t.label] ?? 0) > 0).map((t) => ({ to: t.to, label: t.label, n: counts[t.label]! }));

/** What answers in all the tabs: null while nothing read does and one of them is not read yet, which may. */
export function libraryFound(counts: Readonly<Record<string, number | null>>): number | null {
  const all = Object.values(counts), found = all.reduce<number>((sum, n) => sum + (n ?? 0), 0);
  return found || !all.includes(null) ? found : null;
}
