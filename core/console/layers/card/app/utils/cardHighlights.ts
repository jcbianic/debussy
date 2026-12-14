// The CSS Custom Highlight API has one registry per page, with one name per kind of words; a version holds several texts, each painting its own words.
// So each text leaves its ranges here, and what the registry holds is the union of all of them: a text that paints or leaves never wipes another's.
const KINDS = ["comment", "conform", "adjust", "strike", "draft", "sent"] as const;
const highlightOf = (k: string) => (k === "strike" ? "card-strike" : `card-excerpt-${k}`);
const held = new Map<symbol, Record<string, Range[]>>();

/** Sets what `owner` highlights (`null`: it leaves), then the registry to the union of every owner's ranges. A no-op without the highlight API. */
export function cardHighlightsPublish(owner: symbol, ranges: Record<string, Range[]> | null): void {
  if (ranges) held.set(owner, ranges); else held.delete(owner);
  const registry = globalThis.CSS?.highlights;
  if (!registry || typeof Highlight === "undefined") return;
  for (const k of KINDS) {
    const all = [...held.values()].flatMap((r) => r[k] ?? []);
    if (all.length) registry.set(highlightOf(k), new Highlight(...all)); else registry.delete(highlightOf(k));
  }
}
