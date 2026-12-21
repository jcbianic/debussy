// Without Vue or the DOM. An anchor designates, it never copies: its rows are cut from the diff here, and one the brick says moved since the deposit (`CardDiff.outdated`) has none, so that the step is told outdated and keeps its why. The rule that an anchor is outdated is the brick's.
import { cardRangeEdges, cardReviewOnFile, cardSpotRange, type CardRangeEdge } from "./cardReview.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardArtifact, CardChange, CardDiff, CardDiffComment, CardDiffRow, CardShelf } from "./cards.ts";

export type CardWalkthroughDeposit = Pick<CardArtifact, "id" | "steps"> & Partial<Pick<CardArtifact, "preamble" | "commit">>;
type Anchor = CardArtifact["steps"][number]["anchors"][number];
/** The brick says its lines moved (`outdated`), or the diff read does not hold them (`missing`: the diff is not read yet; the brick says a file that left the diff is `outdated`). */
export type CardWalkthroughAnchor = Anchor & { state: "rows" | "outdated" | "missing"; rows: CardDiffRow[]; added: number; removed: number; hunk: CardDiffRow[]; parts: CardWalkPart[]; comments: CardDiffComment[] };
export type CardWalkPart = { row: number; edge: CardRangeEdge | null } | { fold: [from: number, to: number]; unchanged: boolean } | { gap: number };
export type CardWalkFile = { path: string; rank: number; added: number; removed: number; anchors: number[]; legends: string[] };
export type CardWalkStep = Omit<CardArtifact["steps"][number], "anchors"> & { anchors: CardWalkthroughAnchor[]; files: CardWalkFile[]; added: number; removed: number; outdated: boolean; validated: boolean };
export type CardWalk = { preamble: string; commit: string; files: number; added: number; removed: number; validated: number; steps: CardWalkStep[] };

export const cardWalkStepId = (i: number) => `etape-${i + 1}`;
export const cardWalkAnchorId = (i: number, j: number) => `etape-${i + 1}-ancre-${j + 1}`;

/** The rows of the other side caught between the two are included, like a range of the Diff tab; `null` when the file is not in `files` or a line is not whole there. */
function rowsOf(files: readonly CardChange[], a: Pick<Anchor, "path" | "side" | "line" | "end">): CardDiffRow[] | null {
  const file = files.find((f) => f.path === a.path);
  if (!file || !cardSpotRange(file.rows, { line: a.line, side: a.side }, { line: a.end, side: a.side })) return null;
  const side = a.side as "new" | "old";
  const from = file.rows.findIndex((r) => r[side] === a.line);
  const to = file.rows.findIndex((r) => r[side] === a.end);
  return file.rows.slice(from, to + 1).filter((r) => r.kind !== "hunk");
}

const KEPT = 3;   // rows of the hunk that stay drawn on each side of the anchor
const FOLD_LEAST = 3;   // a run beyond them folds from this length

const lineOf = (r: CardDiffRow, side: "new" | "old") => r[side];

/** Nothing after the last hunk: the file's length is not read. */
function hunkOf(files: readonly CardChange[], a: Anchor, rows: CardDiffRow[]): { hunk: CardDiffRow[]; parts: CardWalkPart[] } {
  const all = files.find((f) => f.path === a.path)!.rows;
  const side = a.side as "new" | "old";
  const at = all.findIndex((r) => r === rows[0]);
  const heads = all.flatMap((r, i) => (r.kind === "hunk" ? [i] : []));
  const start = heads.filter((h) => h < at).at(-1) ?? -1;
  const next = heads.find((h) => h > at) ?? all.length;
  const hunk = all.slice(start + 1, next);
  const edges = cardRangeEdges(hunk, { line: a.line, end_line: a.end, side });
  const first = edges.findIndex((e) => e);
  const last = edges.length - 1 - [...edges].reverse().findIndex((e) => e);
  const run = (from: number, to: number): CardWalkPart[] => {
    if (to - from + 1 < FOLD_LEAST) return Array.from({ length: Math.max(to - from + 1, 0) }, (_, k) => ({ row: from + k, edge: null }));
    return [{ fold: [from, to], unchanged: hunk.slice(from, to + 1).every((r) => r.kind === "ctx") }];
  };
  const drawn = (from: number, to: number): CardWalkPart[] => Array.from({ length: to - from + 1 }, (_, k) => ({ row: from + k, edge: edges[from + k] ?? null }));
  const lines = (fs: readonly CardDiffRow[]) => fs.map((r) => lineOf(r, side)).filter((n): n is number => n != null);
  const mine = lines(hunk);
  const before = start > 0 ? lines(all.slice(0, start)).at(-1) ?? 0 : 0;
  const after = next < all.length ? lines(all.slice(next + 1)).at(0) : undefined;
  const gapUp = (mine[0] ?? 0) - before - 1;
  const gapDown = after == null ? 0 : after - (mine.at(-1) ?? 0) - 1;
  const top = Math.max(first - KEPT, 0), bottom = Math.min(last + KEPT, hunk.length - 1);
  return {
    hunk,
    parts: [...(gapUp > 0 ? [{ gap: gapUp }] : []), ...run(0, top - 1), ...drawn(top, bottom), ...run(bottom + 1, hunk.length - 1), ...(gapDown > 0 ? [{ gap: gapDown }] : [])],
  };
}

export function cardWalkthrough(deposit: CardWalkthroughDeposit, diff: CardDiff | null, walked: readonly string[] = []): CardWalk {
  const moved = new Set((diff?.outdated ?? []).filter((o) => o.artifact === deposit.id).map((o) => `${o.step}:${o.anchor}`));
  const count = (rows: CardDiffRow[], kind: CardDiffRow["kind"]) => rows.filter((r) => r.kind === kind).length;
  const steps = deposit.steps.map((s, i) => {
    const anchors = s.anchors.map((a, j): CardWalkthroughAnchor => {
      const rows = moved.has(`${i + 1}:${j + 1}`) || !diff ? null : rowsOf(diff.files, a);
      const state = moved.has(`${i + 1}:${j + 1}`) ? "outdated" : rows ? "rows" : "missing";
      return { ...a, state, rows: rows ?? [], added: count(rows ?? [], "add"), removed: count(rows ?? [], "del"), comments: diff?.files.find((f) => f.path === a.path)?.comments.filter((c) => !cardReviewOnFile(c)) ?? [], ...(rows?.length && diff ? hunkOf(diff.files, a, rows) : { hunk: [], parts: [] }) };
    });
    const outdated = anchors.some((a) => a.state === "outdated");
    const files: CardWalkFile[] = [];
    anchors.forEach((a, j) => {
      const f = files.find((x) => x.path === a.path) ?? files[files.push({ path: a.path, rank: files.length + 1, added: 0, removed: 0, anchors: [], legends: [] }) - 1]!;
      f.added += a.added; f.removed += a.removed; f.anchors.push(j);
      if (a.legend) f.legends.push(a.legend);
    });
    return { ...s, anchors, files, added: files.reduce((n, f) => n + f.added, 0), removed: files.reduce((n, f) => n + f.removed, 0), outdated, validated: !outdated && walked.includes(s.print) };
  });
  const anchors = steps.flatMap((s) => s.anchors);
  return {
    preamble: deposit.preamble ?? "", commit: (deposit.commit ?? "").slice(0, 7), steps,
    files: new Set(anchors.map((a) => a.path)).size, added: anchors.reduce((n, a) => n + a.added, 0), removed: anchors.reduce((n, a) => n + a.removed, 0), validated: steps.filter((s) => s.validated).length,
  };
}

export const cardIsWalkthrough = (shelf: Pick<CardShelf, "versions"> | undefined) => !!shelf?.versions.at(-1)?.deposits.some((d) => d.steps?.length);

/** No act at a bound (the key is then left to the DAG's); `j` and `k` are the Diff tab's, which is never mounted with the walkthrough, and have no act at a bound. */
export const cardWalkthroughActs = (at: number, count: number, go: (to: number) => void, seen?: () => void, file?: { at: number; of: number; go: (to: number) => void }) => ({
  "card.diff.next": file && file.at < file.of - 1 ? () => file.go(file.at + 1) : undefined,
  "card.diff.previous": file && file.at > 0 ? () => file.go(file.at - 1) : undefined,
  "card.walkthrough.previous": at > 0 ? () => go(at - 1) : undefined,
  "card.walkthrough.next": at < count - 1 ? () => go(at + 1) : undefined,
  "card.walkthrough.seen": count > 0 ? seen : undefined,
});

type CardWalkPlace = { at: number; of: number; title: string };
export type CardWalkTarget = (CardWalkPlace & { on: "step" | "why" }) | (CardWalkPlace & { on: "lines"; path: string; line: number; end: number; side: string });

export function cardWalkAddress(target: CardWalkTarget, { t }: Tongue): string {
  const named = { at: target.at + 1, of: target.of, title: target.title };
  if (target.on === "why") return t("card.walkthrough.ask.addressWhy", named);
  const step = t("card.walkthrough.ask.address", named);
  if (target.on !== "lines") return step;
  return `${step} · ${target.path}:${target.end > target.line ? `${target.line}–${target.end}` : target.line}${target.side === "old" ? ` ${t("card.walkthrough.ask.before")}` : ""}`;
}

export function cardWalkQuestion(text: string, { t }: Tongue): string {
  const rule = t("card.walkthrough.ask.rule");
  const body = text.trim();
  return body.endsWith(rule) ? body : `${body}\n\n${rule}`;
}

/** The first whose role says « architect », else the first. */
export function cardWalkAskAgent(agents: readonly { id: string; title: string }[], chosen: string): string {
  return (agents.find((a) => a.id === chosen) ?? agents.find((a) => /archit/i.test(a.title)) ?? agents[0])?.id ?? "";
}
