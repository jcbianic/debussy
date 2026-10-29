// L'état de la livraison d'une carte, pour la tête de fiche, la barre du bas, le résumé d'étape et la tuile du board.
// Fonction pure : le cœur journalise `delivery.stopped { reason }` et ne relance rien seul ; une carte arrêtée doit donc se voir arrêtée.
import type { DeliveryDetailView } from "@contract";

export type DeliveryKind =
  | "stopped"   // arrêtée, rien n'a suivi : bloquée jusqu'à un nouveau go
  | "resumed"   // un arrêt a eu lieu, puis une itération ou un atterrissage a repris : l'arrêt est de l'histoire
  | "closed"    // carte livrée ou rejetée : un ancien arrêt ne compte plus
  | "normal";   // aucun arrêt
export type DeliveryStatus = { kind: DeliveryKind; reason?: string; cause?: string; at?: string; sinceMin?: number };

const CAUSES: Record<string, string> = {
  "main-moved": "la branche principale a avancé pendant la construction",
  "max-iterations": "nombre maximal d'itérations atteint",
  "branch-in-use": "la branche est déjà utilisée",
  "branch-switched": "la branche a changé en cours de route",
  "no-commit": "le builder n'a produit aucun commit 5 fois de suite",
  aborted: "interrompue par l'arrêt du cœur",
  "test-timeout": "la suite de tests a dépassé le délai deux fois",
};

// La cause d'un arrêt, en français ; une raison inconnue reste du texte brut sobre.
export function stopCause(reason: string): string {
  const known = CAUSES[reason];
  if (known) return known;
  const m = /^session-error:?\s*(.*)$/s.exec(reason);
  if (m) return m[1]!.trim() ? `une session a échoué : ${m[1]!.trim()}` : "une session a échoué";
  return reason.trim() || "raison inconnue";
}

const time = (iso: string): number => Date.parse(iso);

export function deliveryStatus(step: string, delivery: DeliveryDetailView | undefined, nowMs?: number): DeliveryStatus {
  const stopped = delivery?.stopped;
  if (!stopped) return { kind: "normal" };
  if (step === "delivered" || step === "rejected") return { kind: "closed" };
  const t = time(stopped.at);
  // Reprise : une itération ou une tentative d'atterrissage commencée après l'arrêt.
  const later = !Number.isNaN(t) && ((delivery!.iterations ?? []).some((i) => time(i.startedAt) > t) || (delivery!.landings ?? []).some((l) => time(l.at) > t));
  const kind: DeliveryKind = later ? "resumed" : "stopped";
  return {
    kind, reason: stopped.reason, cause: stopCause(stopped.reason), at: stopped.at,
    ...(nowMs === undefined || Number.isNaN(t) ? {} : { sinceMin: Math.max(0, (nowMs - t) / 60_000) }),
  };
}

// L'arrêt porté par la carte : celui du snapshot du cœur (`CardView.stopped`), sinon celui de la démo mock (sans cœur).
export function cardStopped(view: { stopped?: { reason: string; at: string } }, demo?: { reason: string }): { reason: string; at?: string } | undefined {
  return view.stopped ?? demo;
}

// Pour une carte : l'arrêt du détail du cœur, ou celui que porte la carte elle-même (démo mock, sans détail du cœur).
export function cardDeliveryStatus(card: { step: string; stopped?: { reason: string; at?: string } }, delivery: DeliveryDetailView | undefined, nowMs?: number): DeliveryStatus {
  if (!delivery && card.stopped) return card.step === "delivered" || card.step === "rejected" ? { kind: "closed" } : { kind: "stopped", reason: card.stopped.reason, cause: stopCause(card.stopped.reason), ...(card.stopped.at ? { at: card.stopped.at } : {}) };
  return deliveryStatus(card.step, delivery, nowMs);
}
