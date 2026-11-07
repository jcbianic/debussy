// Le Go annulable de l'Accueil : ce qu'on offre, le temps restant, et la garde juste avant l'envoi. Fonctions pures : l'instant est passé.
import { toVerdict, type HCard } from "./home.ts";

export const GO_DELAY_MS = 5000;

export type GoOffer =
  | { kind: "go" }
  | { kind: "answer-first"; open: number } // des questions ouvertes : y répondre d'abord
  | { kind: "wait" } // le détail se charge : le nombre de questions n'est pas encore connu
  | { kind: "open"; reason: "error" | "no-right" } // pas de Go ici : la fiche s'ouvre à la place
  | { kind: "pending"; left: number }; // un Go est déjà armé (secondes restantes ; 0 = envoi en cours)

// `q` : le nombre de questions ouvertes, ou l'état du détail qui le donne. Sans droit de verdict ou sans détail lisible, aucun Go.
export function goOffer(q: "loading" | "error" | number, canVerdict: boolean, pendingLeft?: number): GoOffer {
  if (pendingLeft !== undefined) return { kind: "pending", left: pendingLeft };
  if (!canVerdict) return { kind: "open", reason: "no-right" };
  if (q === "error") return { kind: "open", reason: "error" };
  if (q === "loading") return { kind: "wait" };
  return q > 0 ? { kind: "answer-first", open: q } : { kind: "go" };
}

// Secondes restantes avant l'envoi, arrondies au-dessus (« 1 s » jusqu'au bout), jamais sous 0.
export const secondsLeft = (startedAt: number, nowMs: number, delayMs = GO_DELAY_MS): number =>
  Math.min(Math.ceil(delayMs / 1000), Math.max(0, Math.ceil((startedAt + delayMs - nowMs) / 1000)));

// Juste avant l'envoi : la carte attend-elle encore ce cadrage ? Le verdict ne porte pas la version : cette garde réduit la course sans la fermer.
export function goGuard(armed: { task: string; version?: number }, now: HCard | undefined): "send" | "gone" | "changed" {
  if (!now || !toVerdict(now)) return "gone";
  return now.framing?.version === armed.version ? "send" : "changed";
}
