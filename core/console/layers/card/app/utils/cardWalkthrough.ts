// A walkthrough as the console reads it, without Vue or the DOM (card 457): its steps (what the brick parsed, `ArtifactView.steps`) each anchor set against the diff
// the card reads under `card-diff-<n>`. An anchor designates, it never copies: its rows are cut from the diff here, and one the brick says moved since the deposit
// (`CardDiff.outdated`) has none, so that the step is told outdated and keeps its why. The rule that an anchor is outdated is the brick's, not this file's. Tested by `pnpm test`.
import { cardSpotRange } from "./cardReview.ts";
import type { CardArtifact, CardChange, CardDiff, CardDiffRow, CardShelf } from "./cards.ts";

export type CardWalkthroughDeposit = Pick<CardArtifact, "id" | "steps">;
type Anchor = CardArtifact["steps"][number]["anchors"][number];
/** What an anchor shows: its `rows`, or why not: the brick says its lines moved (`outdated`), or the diff read does not hold them (`missing`: the diff is not read yet; the brick says a file that left the diff is `outdated`). */
export type CardWalkthroughAnchor = Anchor & { state: "rows" | "outdated" | "missing"; rows: CardDiffRow[] };
export type CardWalkStep = Omit<CardArtifact["steps"][number], "anchors"> & { anchors: CardWalkthroughAnchor[]; outdated: boolean };

/** The rows from the first line anchored to the last, those of the other side caught between the two included, like a range of the Diff tab; `null` when the file is not in `files` or a line is not whole there. */
function rowsOf(files: readonly CardChange[], a: Pick<Anchor, "path" | "side" | "line" | "end">): CardDiffRow[] | null {
  const file = files.find((f) => f.path === a.path);
  if (!file || !cardSpotRange(file.rows, { line: a.line, side: a.side }, { line: a.end, side: a.side })) return null;
  const side = a.side as "new" | "old";
  const from = file.rows.findIndex((r) => r[side] === a.line);
  const to = file.rows.findIndex((r) => r[side] === a.end);
  return file.rows.slice(from, to + 1).filter((r) => r.kind !== "hunk");
}

/** The steps of a deposit, each anchor resolved against the diff read (`null`: not read yet). */
export function cardWalkthroughSteps(deposit: CardWalkthroughDeposit, diff: CardDiff | null): CardWalkStep[] {
  const moved = new Set((diff?.outdated ?? []).filter((o) => o.artifact === deposit.id).map((o) => `${o.step}:${o.anchor}`));
  return deposit.steps.map((s, i) => {
    const anchors = s.anchors.map((a, j): CardWalkthroughAnchor => {
      if (moved.has(`${i + 1}:${j + 1}`)) return { ...a, state: "outdated", rows: [] };
      const rows = diff ? rowsOf(diff.files, a) : null;
      return rows ? { ...a, state: "rows", rows } : { ...a, state: "missing", rows: [] };
    });
    return { ...s, anchors, outdated: anchors.some((a) => a.state === "outdated") };
  });
}

/** Whether the shelf's last version holds a walkthrough: it is the one the card's page reads. */
export const cardIsWalkthrough = (shelf: Pick<CardShelf, "versions"> | undefined) => !!shelf?.versions.at(-1)?.deposits.some((d) => d.steps?.length);

/** The acts of the walkthrough's `←` and `→`: `go` takes the step wanted; no act at a bound (the key is then left to the DAG's). */
export const cardWalkthroughActs = (at: number, count: number, go: (to: number) => void) => ({
  "card.walkthrough.previous": at > 0 ? () => go(at - 1) : undefined,
  "card.walkthrough.next": at < count - 1 ? () => go(at + 1) : undefined,
});
