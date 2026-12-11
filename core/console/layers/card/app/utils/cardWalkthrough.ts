// A walkthrough as the console reads it, without Vue or the DOM (card 457): its steps (what the brick parsed, `ArtifactView.steps`) each anchor set against the diff
// the card reads under `card-diff-<n>`. An anchor designates, it never copies: its rows are cut from the diff here, and one the brick says moved since the deposit
// (`CardDiff.outdated`) has none, so that the step is told outdated and keeps its why. The rule that an anchor is outdated is the brick's, not this file's. Tested by `pnpm test`.
import { cardSpotRange } from "./cardReview.ts";
import type { CardArtifact, CardChange, CardDiff, CardDiffRow, CardGroup, CardShelf } from "./cards.ts";

export type CardWalkthroughDeposit = Pick<CardArtifact, "id" | "steps"> & Partial<Pick<CardArtifact, "preamble" | "commit">>;
type Anchor = CardArtifact["steps"][number]["anchors"][number];
/** What an anchor shows: its `rows`, or why not: the brick says its lines moved (`outdated`), or the diff read does not hold them (`missing`: the diff is not read yet; the brick says a file that left the diff is `outdated`). */
export type CardWalkthroughAnchor = Anchor & { state: "rows" | "outdated" | "missing"; rows: CardDiffRow[]; added: number; removed: number };
export type CardWalkStep = Omit<CardArtifact["steps"][number], "anchors"> & { anchors: CardWalkthroughAnchor[]; outdated: boolean };
/** A walkthrough as the page draws it: its header (the preamble, the short commit, the files and the lines its anchors designate, not the whole diff's) and its steps. */
export type CardWalk = { preamble: string; commit: string; files: number; added: number; removed: number; steps: CardWalkStep[] };

/** The id of the step at `i` (from 0) in the page, and of its anchor `j`: the targets of the links of the story and of the menu. */
export const cardWalkStepId = (i: number) => `etape-${i + 1}`;
export const cardWalkAnchorId = (i: number, j: number) => `etape-${i + 1}-ancre-${j + 1}`;

/** The rows from the first line anchored to the last, those of the other side caught between the two included, like a range of the Diff tab; `null` when the file is not in `files` or a line is not whole there. */
function rowsOf(files: readonly CardChange[], a: Pick<Anchor, "path" | "side" | "line" | "end">): CardDiffRow[] | null {
  const file = files.find((f) => f.path === a.path);
  if (!file || !cardSpotRange(file.rows, { line: a.line, side: a.side }, { line: a.end, side: a.side })) return null;
  const side = a.side as "new" | "old";
  const from = file.rows.findIndex((r) => r[side] === a.line);
  const to = file.rows.findIndex((r) => r[side] === a.end);
  return file.rows.slice(from, to + 1).filter((r) => r.kind !== "hunk");
}

/** A deposit read against the diff (`null`: not read yet): each anchor resolved and counted, and the header's figures summed over them. */
export function cardWalkthrough(deposit: CardWalkthroughDeposit, diff: CardDiff | null): CardWalk {
  const moved = new Set((diff?.outdated ?? []).filter((o) => o.artifact === deposit.id).map((o) => `${o.step}:${o.anchor}`));
  const count = (rows: CardDiffRow[], kind: CardDiffRow["kind"]) => rows.filter((r) => r.kind === kind).length;
  const steps = deposit.steps.map((s, i) => {
    const anchors = s.anchors.map((a, j): CardWalkthroughAnchor => {
      const rows = moved.has(`${i + 1}:${j + 1}`) || !diff ? null : rowsOf(diff.files, a);
      const state = moved.has(`${i + 1}:${j + 1}`) ? "outdated" : rows ? "rows" : "missing";
      return { ...a, state, rows: rows ?? [], added: count(rows ?? [], "add"), removed: count(rows ?? [], "del") };
    });
    return { ...s, anchors, outdated: anchors.some((a) => a.state === "outdated") };
  });
  const anchors = steps.flatMap((s) => s.anchors);
  return {
    preamble: deposit.preamble ?? "", commit: (deposit.commit ?? "").slice(0, 7), steps,
    files: new Set(anchors.map((a) => a.path)).size, added: anchors.reduce((n, a) => n + a.added, 0), removed: anchors.reduce((n, a) => n + a.removed, 0),
  };
}

/** Whether the shelf's last version holds a walkthrough: it is the one the card's page reads. */
export const cardIsWalkthrough = (shelf: Pick<CardShelf, "versions"> | undefined) => !!shelf?.versions.at(-1)?.deposits.some((d) => d.steps?.length);

/** The acts of the walkthrough's `←` and `→`: `go` takes the step wanted; no act at a bound (the key is then left to the DAG's). */
export const cardWalkthroughActs = (at: number, count: number, go: (to: number) => void) => ({
  "card.walkthrough.previous": at > 0 ? () => go(at - 1) : undefined,
  "card.walkthrough.next": at < count - 1 ? () => go(at + 1) : undefined,
});

/** The width the page of a walkthrough's tab needs, so that the shell folds the rail for room (the frieze, two columns of 950px and the gutters; tuned on the demo); `undefined` on any other tab. */
export const CARD_WALKTHROUGH_NEEDS = 1200;
export const cardWalkthroughNeeds = (groups: readonly CardGroup[], tab: string): number | undefined =>
  cardIsWalkthrough(groups.flatMap((g) => g.types).find((s) => s.type === tab)) ? CARD_WALKTHROUGH_NEEDS : undefined;
