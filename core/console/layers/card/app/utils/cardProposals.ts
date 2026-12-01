// The proposals of a markdown text (`[Pn]` bullets, ADR 0113) as the page draws them, without Vue or Nuxt: each proposal with the mark the deposit holds on
// its line and the one waiting in the card's buffer, and the count the head of the text says. The brick decides what a proposal is and which mark settles it;
// here only what waits in the buffer is merged. Tested by `pnpm test`.
import type { CardFeedbackItem } from "./cardFeedback.ts";

type Mark = "conform" | "adjust";
type Proposal = { id: string; line: number; text: string; mark?: Mark | null };
type Waiting = Pick<CardFeedbackItem, "artifact" | "line" | "mark"> & { index: number };

/** A proposal, the mark the deposit holds on it (`mark`), the one waiting in the buffer (`pending`, at its place `queued`), and whether either settles it. */
export type CardProposalState = { id: string; line: number; text: string; mark: Mark | null; pending: Mark | null; queued: number | null; settled: boolean };

/** The proposals of the artifact `artifact`, each with what waits for it among `waiting` (the buffer's items with their place): the last mark on its line. */
export function cardProposalsStanding(proposals: readonly Proposal[], waiting: readonly Waiting[], artifact: number): CardProposalState[] {
  return proposals.map((p) => {
    const last = waiting.filter((w) => w.artifact === artifact && w.line === p.line && w.mark).at(-1);
    const mark = p.mark ?? null;
    return { id: p.id, line: p.line, text: p.text, mark, pending: last?.mark ?? null, queued: last ? last.index : null, settled: !!mark || !!last };
  });
}

/** How many proposals there are and how many are still to settle: a mark waiting settles one. */
export function cardProposalsTally(states: readonly CardProposalState[]): { total: number; open: number } {
  return { total: states.length, open: states.filter((s) => !s.settled).length };
}
