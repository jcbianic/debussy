// Without Vue or Nuxt. How far the card is: its states in order, each decision just before the state it opens.
import type { CardDetail } from "./cards.ts";

export type CardProgressState = { kind: "state"; key: string; label: string; status: "current" | "visited" | "never"; seconds: number; visits: number };
export type CardProgressDecision = { kind: "decision"; key: string; decision: string; label: string; status: "awaited" | "held" | "taken" | "upcoming"; option: string };
export type CardProgress = { steps: (CardProgressState | CardProgressDecision)[]; current: CardProgressState | null; rank: number; total: number; ended: "" | "success" | "failure" };

/** The card's own state, never the name of the stage that holds it; at an end, the time since is not counted. A decision whose state the course does not hold closes its stage. */
export function cardProgress(d: Pick<CardDetail, "course" | "outcome">): CardProgress {
  const ended = d.outcome === "success" || d.outcome === "failure" ? d.outcome : "";
  const steps: CardProgress["steps"] = [];
  for (const g of d.course) {
    const diamond = (x: (typeof g.decisions)[number]): CardProgressDecision => ({ kind: "decision", key: `decision:${x.decision}`, decision: x.decision, label: x.label, status: x.status, option: x.option_label });
    for (const s of g.steps) {
      steps.push(...g.decisions.filter((x) => x.before === s.state).map(diamond));
      steps.push({ kind: "state", key: `state:${s.state}`, label: s.label, status: s.status, seconds: ended && s.status === "current" ? 0 : s.seconds, visits: s.visits.length });
    }
    steps.push(...g.decisions.filter((x) => !g.steps.some((s) => s.state === x.before)).map(diamond));
  }
  const states = steps.filter((s) => s.kind === "state");
  const current = states.find((s) => s.status === "current") ?? null;
  return { steps, current, rank: current ? states.indexOf(current) + 1 : 0, total: states.length, ended };
}
