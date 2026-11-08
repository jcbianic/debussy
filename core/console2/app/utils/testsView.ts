// L'onglet Tests d'une carte tel qu'il se montre : le résumé, ce qui a changé d'un run à l'autre, ce que l'on peut relancer, ce que lit un lecteur d'écran.
// Sans Vue, sans passerelle : l'orchestrateur (composables/useTestsOrchestrator) donne les faits, le présentateur (components/card/TestsView.vue) affiche.
import type { Capture, TestFailure, TestRun } from "../data/types.ts";

export const testsPlural = (n: number, s: string, p = s + "s") => `${n} ${n > 1 ? p : s}`;
const reds = (n: number) => (n === 0 ? "0 rouge" : testsPlural(n, "rouge"));
export const runPct = (n: number, t: number) => (t ? Math.min(100, Math.round((n / t) * 100)) : 0);
export const runDur = (s?: number) => (s == null ? "" : s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, "0")} s`);
// Les 6 dernières lignes de la sortie d'un run.
export const runTail = (r: TestRun) => (r.log ?? []).slice(-6);

// Attendu / obtenu : une ligne par ligne, avec celles qui diffèrent marquées.
export const sideBySide = (f: TestFailure) => {
  const e = (f.expected ?? "").split("\n"), a = (f.actual ?? "").split("\n");
  const n = Math.max(e.length, a.length);
  return Array.from({ length: n }, (_, i) => ({ e: e[i] ?? "", a: a[i] ?? "", diff: (e[i] ?? "") !== (a[i] ?? "") }));
};

export type TestsFacts = {
  runs: TestRun[];                       // du plus récent au plus ancien
  captures: Capture[];
  real: boolean;                         // détail réel du cœur : un résumé par itération de build, sans relance possible
  summaryOnly: boolean;                  // le cœur ne produit pas le détail des échecs
};

export type TestsVM = {
  runs: TestRun[];
  summary: string;
  bad: boolean;                          // le dernier run a échoué
  summaryOnlyNote: boolean;
  canRelaunch: boolean;                  // la démo relance un run (un cœur non)
  relaunchAllTarget?: string;            // « Tout relancer » : le plus récent run terminé
  relaunchAllEnabled: boolean;
  deltas: Record<string, { text: string; tone: "ok" | "bad" }>;
  results: Capture[];                    // sorties de terminal
  firstOpen?: string;                    // le plus récent s'ouvre d'emblée
};

export function presentTests(f: TestsFacts): TestsVM {
  const runs = f.runs;
  const running = runs.filter((r) => r.state === "running");
  const lastDone = runs.find((r) => r.state !== "running");
  const deltas: TestsVM["deltas"] = {};
  runs.forEach((r, i) => {
    // Delta avec le run terminé précédent.
    const prev = runs.slice(i + 1).find((x) => x.state !== "running");
    if (!prev || r.state === "running" || prev.failed === r.failed) return;
    deltas[r.id] = { text: `${reds(prev.failed)} → ${r.failed}`, tone: r.failed < prev.failed ? "ok" : "bad" };
  });
  let summary: string;
  if (!runs.length) summary = "Aucun test n'a encore tourné pour cette tâche. Ils démarrent à la construction.";
  else {
    const parts: string[] = [];
    if (running.length) parts.push(testsPlural(running.length, "run en cours", "runs en cours"));
    if (lastDone) {
      const lead = running.length ? "dernier" : "Dernier";
      parts.push(lastDone.state === "pass" ? `${lead} run : tout vert (${lastDone.total} tests)` : `${lead} run : ${testsPlural(lastDone.failed, "rouge")}${lastDone.total ? ` sur ${lastDone.total}` : ""}`);
    }
    summary = parts.join(" · ");
  }
  return {
    runs, summary, bad: runs[0]?.state === "fail", summaryOnlyNote: f.summaryOnly && runs.length > 0,
    canRelaunch: !f.real, relaunchAllTarget: runs.find((r) => r.state !== "running")?.id, relaunchAllEnabled: runs.some((r) => r.state !== "running"),
    deltas, results: f.captures.filter((c) => c.kind === "result"), firstOpen: runs[0]?.id,
  };
}

// Ce qu'annonce un lecteur d'écran : un changement d'état ou une fin de run, pas chaque tick. `before` : l'état de chaque run à l'annonce précédente.
export const runStates = (runs: TestRun[]): Record<string, string> => Object.fromEntries(runs.map((r) => [r.id, r.state]));
export function announceRuns(before: Record<string, string>, runs: TestRun[]): string {
  let said = "";
  for (const r of runs) {
    if (before[r.id] === r.state) continue;
    said = r.state === "running" ? `Run ${r.label} démarré.` : r.state === "pass" ? `Run ${r.label} terminé : tout vert.` : `Run ${r.label} terminé : ${testsPlural(r.failed, "échec")}.`;
  }
  return said;
}
