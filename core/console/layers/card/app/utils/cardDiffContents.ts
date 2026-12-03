// What the Diff's summary shows of a card's changed files (card 201): their groups under a method, in the order the Director reads, and the two orders
// the keyboard walks. Pure: it is handed the files, the repositories they were read in and the reader's choices, and gives everything back at once.
// The rule of a file's nature is the brick's (`CardChange.nature`); the module of a file, the folder, the sorts, the filter and the folding of the
// generated are this file's alone.
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { cardSamePull, type CardChange, type CardDiffSource, type CardReviewComment } from "./cards.ts";

/** How the summary groups the files. `module` is a part of the repository's tree, not the glossary's Module. */
export type CardDiffBy = "module" | "nature" | "folder";
/** The selector's order, the default first. */
export const CARD_DIFF_BY: readonly CardDiffBy[] = ["module", "nature", "folder"];
export type CardDiffEntry = { change: CardChange; parent: string; sent: number; queued: readonly CardReviewComment[]; seen: boolean };
export type CardDiffGroup = {
  key: string; fold: string; kind: "module" | "root" | "nature" | "folder" | "generated"; name: string; label: MessageKey | null; title: string;
  entries: CardDiffEntry[]; added: number; removed: number; seen: number; folded: boolean;
};
export type CardDiffSection = { source: CardDiffSource; groups: CardDiffGroup[] };
/** `order`: what `j`/`k` walk (the filter applied, the folded groups skipped). `every`: all, filters and folds apart. Both in the order shown. */
export type CardDiffContents = { sections: CardDiffSection[]; files: number; added: number; removed: number; seen: number; order: readonly CardDiffEntry[]; every: readonly CardDiffEntry[]; queue: readonly CardReviewComment[] };
export type CardDiffView = { by: CardDiffBy; filter: string; toggled: ReadonlySet<string>; queue: readonly CardReviewComment[]; seen: (c: CardChange) => boolean };

const NATURES: readonly CardChange["nature"][] = ["source", "test", "config", "docs", "generated"];
const NATURE_LABEL: Record<CardChange["nature"], MessageKey> = {
  source: tk("card.changes.nature.source"), test: tk("card.changes.nature.test"), config: tk("card.changes.nature.config"), docs: tk("card.changes.nature.docs"), generated: tk("card.changes.generated"),
};
const dirOf = (path: string) => path.split("/").slice(0, -1);
const byPath = (a: CardChange, b: CardChange) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0);
const natureRank = (c: CardChange) => NATURES.indexOf(c.nature);
const ROOT = "";

/** The segments every code file (source and tests) shares at the head of its folder; with no code, none. */
function prefixOf(files: readonly CardChange[]): string[] {
  const dirs = files.filter((c) => c.nature === "source" || c.nature === "test").map((c) => dirOf(c.path));
  if (!dirs.length) return [];
  const [first = [], ...rest] = dirs;
  let n = first.length;
  for (const d of rest) { let i = 0; while (i < n && d[i] === first[i]) i += 1; n = i; }
  return first.slice(0, n);
}

/** A file's module: the segment after the prefix; one directly in the prefix's folder takes its last segment; one outside it, its first segment. */
function moduleOf(c: CardChange, prefix: readonly string[]): { name: string; rank: number } {
  const dir = dirOf(c.path);
  const inside = prefix.every((s, i) => dir[i] === s);
  if (inside && dir.length > prefix.length) return { name: dir[prefix.length]!, rank: 0 };
  if (inside && prefix.length) return { name: prefix.at(-1)!, rank: 0 };
  return dir.length ? { name: dir[0]!, rank: 1 } : { name: ROOT, rank: 2 };
}

type Placed = { key: string; kind: CardDiffGroup["kind"]; name: string; label: MessageKey | null; title: string; rank: string; sort: (a: CardChange, b: CardChange) => number };

/** The groups of one repository's files, filtered, in order. */
function sectionGroups(files: readonly CardChange[], by: CardDiffBy, keep: (c: CardChange) => boolean, fold: (key: string) => string, toggled: ReadonlySet<string>, entry: (c: CardChange) => CardDiffEntry): CardDiffGroup[] {
  const prefix = prefixOf(files.filter((c) => c.nature !== "generated"));
  const moduleRank = (c: CardChange) => { const m = moduleOf(c, prefix); return `${m.rank}${m.name}`; };
  const place = (c: CardChange): Placed => {
    if (c.nature === "generated") return { key: "generated", kind: "generated", name: "", label: tk("card.changes.generated"), title: "", rank: "9", sort: byPath };
    if (by === "nature") return { key: c.nature, kind: "nature", name: "", label: NATURE_LABEL[c.nature], title: "", rank: String(natureRank(c)), sort: (a, b) => (moduleRank(a) < moduleRank(b) ? -1 : moduleRank(a) > moduleRank(b) ? 1 : byPath(a, b)) };
    if (by === "folder") { const d = dirOf(c.path).join("/"); return { key: d, kind: "folder", name: d || "/", label: null, title: d, rank: d ? `0${d}` : "1", sort: (a, b) => { const [x, y] = [a.path.split("/").at(-1)!, b.path.split("/").at(-1)!]; return x < y ? -1 : x > y ? 1 : 0; } }; }
    const m = moduleOf(c, prefix);
    const root = m.rank === 2;
    return { key: `${m.rank}:${m.name}`, kind: root ? "root" : "module", name: m.name, label: root ? tk("card.changes.root") : null, title: m.rank === 0 ? prefix.join("/") : "", rank: `${m.rank}${m.name}`, sort: (a, b) => natureRank(a) - natureRank(b) || byPath(a, b) };
  };
  const map = new Map<string, { p: Placed; files: CardChange[] }>();
  for (const c of files.filter(keep)) {
    const p = place(c);
    const g = map.get(p.key) ?? { p, files: [] };
    g.files.push(c);
    map.set(p.key, g);
  }
  return [...map.values()].sort((a, b) => (a.p.rank < b.p.rank ? -1 : a.p.rank > b.p.rank ? 1 : 0)).map(({ p, files: fs }) => {
    const entries = fs.sort(p.sort).map(entry);
    const f = fold(p.key);
    return {
      key: p.key, fold: f, kind: p.kind, name: p.name, label: p.label, title: p.title, entries,
      added: fs.reduce((n, c) => n + c.added, 0), removed: fs.reduce((n, c) => n + c.removed, 0), seen: entries.filter((e) => e.seen).length, folded: (p.kind === "generated") !== toggled.has(f),
    };
  });
}

/** A repository's block is drawn when the card did something there (files, a pull request), or when a fault stops its reading (card 306): a
 *  clone or base missing, or a head missing that the card declared (only the default's absent `card-N` is no fault). */
const touched = (s: CardDiffSource, own: readonly CardChange[]) =>
  own.length > 0 || s.pull > 0 || s.missing === "clone" || s.missing === "base" || (s.missing === "head" && s.missing_from !== "default");

export function cardDiffContents(files: readonly CardChange[], sources: readonly CardDiffSource[], view: CardDiffView): CardDiffContents {
  const q = view.filter.trim().toLowerCase();
  const entry = (c: CardChange): CardDiffEntry => ({ change: c, parent: dirOf(c.path).join("/"), sent: c.comments.filter((x) => !x.outdated).length, queued: view.queue.filter((x) => x.path === c.path && cardSamePull(x, c)), seen: view.seen(c) });
  const shown = (c: CardChange) => !q || c.path.toLowerCase().includes(q);
  const sections = sources.map((source) => {
    const own = files.filter((c) => c.repository === source.repository);
    const fold = (key: string) => `${view.by}:${source.repository}:${key}`;
    return { source, own, groups: sectionGroups(own, view.by, shown, fold, view.toggled, entry) };
  });
  const everyone = sources.flatMap((source, i) => sectionGroups(sections[i]!.own, view.by, () => true, (k) => k, new Set(), entry).flatMap((g) => g.entries));
  const kept = sections.filter((x) => touched(x.source, x.own));  // out only: `everyone` reads `sections` by the index of the source
  return {
    sections: (kept.length ? kept : sections.slice(0, 1)).map(({ source, groups }) => ({ source, groups })),
    files: files.length, added: files.reduce((n, c) => n + c.added, 0), removed: files.reduce((n, c) => n + c.removed, 0),
    seen: everyone.filter((e) => e.seen).length,
    order: sections.flatMap((s) => s.groups.filter((g) => !g.folded).flatMap((g) => g.entries)),
    every: everyone,
    queue: view.queue,
  };
}
