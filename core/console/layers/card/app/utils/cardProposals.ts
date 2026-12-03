// The proposals of a markdown text (`[Pn]` bullets, ADR 0113) as the page draws them, without Vue or Nuxt: each proposal with the mark the deposit holds on
// its line and the one waiting in the card's buffer, and the count the head of the text says. The brick decides what a proposal is and which mark settles it;
// here only what waits in the buffer is merged. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { cardFeedbackIsBare, type CardFeedbackItem } from "./cardFeedback.ts";

type Proposal = Schemas["ProposalView"];
type Mark = NonNullable<Proposal["mark"]>;
type Waiting = Pick<CardFeedbackItem, "artifact" | "line" | "mark"> & Partial<Pick<CardFeedbackItem, "text" | "files" | "attached">> & { index: number };
const lastWaiting = (waiting: readonly Waiting[], artifact: number, line: number) => waiting.filter((w) => w.artifact === artifact && w.line === line && w.mark).at(-1);

/** A proposal, the mark the deposit holds on it (`mark`), the one waiting in the buffer (`pending`, at its place `queued`), and whether either settles it. `version`: where a kept mark comes from; `was`, `note`: what a reworded proposal had; `rejudge`: it is to be judged again. */
export type CardProposalState = { id: string; line: number; text: string; mark: Mark | null; pending: Mark | null; queued: number | null; settled: boolean; version: number; was: Mark | null; note: string; rejudge: boolean };

/** The proposals of the artifact `artifact`, each with what waits for it among `waiting` (the buffer's items with their place): the last mark on its line. */
export function cardProposalsStanding(proposals: readonly Proposal[], waiting: readonly Waiting[], artifact: number): CardProposalState[] {
  return proposals.map((p) => {
    const last = lastWaiting(waiting, artifact, p.line);
    const mark = p.mark ?? null;
    const settled = !!mark || !!last;
    const was = p.was ?? null;
    return { id: p.id, line: p.line, text: p.text, mark, pending: last?.mark ?? null, queued: last ? last.index : null, settled, version: p.version ?? 0, was, note: p.note ?? "", rejudge: !!was && !settled };
  });
}

/** How many proposals there are and how many are still to settle: a mark waiting settles one. */
export function cardProposalsTally(states: readonly CardProposalState[]): { total: number; open: number } {
  return { total: states.length, open: states.filter((s) => !s.settled).length };
}

/** What stands on a line a mark starts on: the last mark sent (`mark`), the last one waiting (`pending`, at `queued` in the buffer; `bare` when it says nothing else, so that a second ✓ takes it out). */
export type CardLineMark = { mark: Mark | null; pending: Mark | null; queued: number | null; bare: boolean };

/** The marks of the artifact `artifact` by line: `sent` are the comments of that artifact's own deposit (they carry no artifact: the caller gives the deposit's, still on their line), `waiting` the buffer's items with their place. A line with no mark has no entry. */
export function cardLineMarks(sent: readonly { line: number; mark?: Mark | null }[], waiting: readonly Waiting[], artifact: number): Map<number, CardLineMark> {
  const out = new Map<number, CardLineMark>();
  const lines = new Set([...sent.filter((c) => c.mark).map((c) => c.line), ...waiting.filter((w) => w.artifact === artifact && w.mark).map((w) => w.line ?? 0)]);
  for (const line of lines) {
    const last = lastWaiting(waiting, artifact, line);
    const mark = sent.filter((c) => c.line === line && c.mark).at(-1)?.mark ?? null;
    out.set(line, { mark, pending: last?.mark ?? null, queued: last ? last.index : null, bare: !!last && cardFeedbackIsBare(last) });
  }
  return out;
}
