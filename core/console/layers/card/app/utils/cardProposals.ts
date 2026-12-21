// The brick decides what a proposal is and which mark settles it (ADR 0113); here only what waits in the buffer is merged. Without Vue or Nuxt.
import type { Schemas } from "~/utils/gateway.gen";
import { cardFeedbackIsBare, type CardFeedbackItem } from "./cardFeedback.ts";

type Proposal = Schemas["ProposalView"];
type Mark = NonNullable<Proposal["mark"]>;
type Waiting = Pick<CardFeedbackItem, "artifact" | "line" | "mark"> & Partial<Pick<CardFeedbackItem, "text" | "files" | "attached">> & { index: number };
const lastWaiting = (waiting: readonly Waiting[], artifact: number, line: number) => waiting.filter((w) => w.artifact === artifact && w.line === line && w.mark).at(-1);

export type CardProposalState = { id: string; line: number; text: string; mark: Mark | null; pending: Mark | null; queued: number | null; settled: boolean; version: number; was: Mark | null; note: string; rejudge: boolean };

export function cardProposalsStanding(proposals: readonly Proposal[], waiting: readonly Waiting[], artifact: number): CardProposalState[] {
  return proposals.map((p) => {
    const last = lastWaiting(waiting, artifact, p.line);
    const mark = p.mark ?? null;
    const settled = !!mark || !!last;
    const was = p.was ?? null;
    return { id: p.id, line: p.line, text: p.text, mark, pending: last?.mark ?? null, queued: last ? last.index : null, settled, version: p.version ?? 0, was, note: p.note ?? "", rejudge: !!was && !settled };
  });
}

export function cardProposalsTally(states: readonly CardProposalState[]): { total: number; open: number } {
  return { total: states.length, open: states.filter((s) => !s.settled).length };
}

/** `bare` when it says nothing else, so that a second ✓ takes it out. */
export type CardLineMark = { mark: Mark | null; pending: Mark | null; queued: number | null; bare: boolean };

/** `sent` are the comments of that artifact's own deposit (they carry no artifact: the caller gives the deposit's, still on their line); `waiting` the buffer's items with their place. */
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
