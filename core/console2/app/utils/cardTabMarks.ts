// Ce que le rail des onglets d'une carte montre à côté de chaque onglet : son nombre, s'il est vide (atténué) et ses marques (point, anneau, brouillons…).
// Sans Vue, sans passerelle : la page (composables/useCardPageOrchestrator) rassemble les faits, le rail (components/card/TabRail.vue) affiche le résultat.
import type { CardDetail } from "../data/types.ts";
import type { CardTabId, TabState } from "./cardTabs.ts";
import { L } from "./labels.ts";

export type MarkFacts = {
  detail: CardDetail;
  openQuestions: number;
  openAsks: number;                       // questions d'Échanges ouvertes
  proto: number; deliverables: number;
  nodeCount: number;                      // sessions du graphe, hors planifiées
  runningCount: number;                   // runs que la démo fait avancer
  drafts: number;                         // brouillons de retours (diff + artefacts)
  design: { conception: { count: number; state: TabState }; echanges: TabState };
};

export type TabMarks = {
  counts: Partial<Record<CardTabId, number>>;
  states: Partial<Record<CardTabId, TabState>>;
  empty: (id: string) => boolean;
};

export function tabMarks(f: MarkFacts): TabMarks {
  const d = f.detail;
  const keys = d.proofs?.keys ?? d.visual?.keys ?? [];
  const runs = d.runs ?? [];
  const metricsAlert = (d.metrics ?? []).filter((m) => m.state !== "ok").length;
  // Les runs vont du plus récent au plus ancien.
  const lastFail = runs.length > 0 && runs[0]!.state === "fail";
  const running = f.runningCount > 0 || runs.some((r) => r.state === "running");
  const staleKeys = d.proofs ? d.proofs.keys.some((k) => k.freshness === "stale") : (d.visual?.keys ?? []).some((k) => k.commit !== d.visual?.head);
  const hasPistes = !!d.pistes?.pistes.length;
  return {
    counts: {
      echanges: f.openAsks, questions: f.openQuestions, pistes: d.pistes?.pistes.length ?? 0, prototype: f.proto, conception: f.design.conception.count,
      tests: runs.length, ecrans: keys.length, metriques: metricsAlert, diff: d.diff?.files.length ?? 0, sessions: f.nodeCount,
      livraison: d.core?.delivery?.iterations.length ?? 0, livrables: f.deliverables, journal: d.journal.length,
    },
    states: {
      echanges: f.design.echanges,
      conception: f.design.conception.state,
      questions: { dot: f.openQuestions ? L.card.marks.todo : undefined },
      pistes: { dot: d.pistes && !d.pistes.chosen ? L.card.marks.pickPiste : undefined },
      ecrans: { warn: staleKeys ? L.card.marks.stale : undefined },
      tests: { running, fail: lastFail },
      metriques: { countWarn: true },
      diff: { draft: f.drafts },
    },
    // Entrées sans contenu : visibles mais atténuées.
    empty: (id) => (id === "pistes" && !hasPistes) || (id === "ecrans" && !keys.length) || (id === "metriques" && !d.metrics?.length) || (id === "tests" && !runs.length),
  };
}
