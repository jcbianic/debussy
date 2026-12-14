// What asks an artifact, as the marks of its row: the core serves the gates of its type's path that ask it (`gates`); this only groups them
// by what asks (a deposit, a decision taken on it, the Director's demand), in the order of the path, and leads with « optional ». Without Vue or Nuxt.
import type { BoardView } from "./boards";

type Artifact = Pick<BoardView["types"][number]["artifacts"][number], "gates" | "optional">;

export type ArtifactMark =
  | { kind: "none" | "optional" }
  | { kind: "required" | "demandable"; states: string[] }
  /** `verdict`: its decision is already worded « Verdict … » and is shown as is; `ifDeposited`: an optional artifact is judged only once deposited. */
  | { kind: "decision"; states: string[]; label: string; verdict: boolean; ifDeposited: boolean };

export function artifactMarks(a: Artifact): ArtifactMark[] {
  const marks: ArtifactMark[] = a.optional ? [{ kind: "optional" }] : [];
  const seen = new Map<string, string[]>();
  for (const g of a.gates) {
    const key = g.by === "verdict" ? `verdict:${g.decision}` : g.by;
    const states = seen.get(key);
    if (states) { states.push(g.label); continue; }
    const fresh = [g.label];
    seen.set(key, fresh);
    marks.push(g.by === "verdict" ? { kind: "decision", states: fresh, label: g.decision_label, verdict: g.decision_label.startsWith("Verdict"), ifDeposited: a.optional }
      : { kind: g.by === "demand" ? "demandable" : "required", states: fresh });
  }
  return marks.length ? marks : [{ kind: "none" }];
}
