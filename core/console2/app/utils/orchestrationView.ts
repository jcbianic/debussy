// L'onglet Orchestration d'une carte : en démo, la conversation simulée avec l'orchestrateur (dock) ; sur un cœur, le fil de la tâche, journalisé (ADR 0005).
// Sans Vue ni passerelle (composables/useOrchestrationOrchestrator donne les faits, components/card/OrchestrationView.vue affiche).
import type { CardMode } from "./cardMode.ts";
import type { Message, Thread } from "../data/types.ts";

export const THREAD_MAX_LENGTH = 2000;

type Entry = Pick<Message, "from" | "kind" | "consumedIteration" | "label" | "author">;

// Un message ou un retour humain que le moteur n'a pas encore lu : c'est dit, sobrement.
export const awaitsRead = (m: Entry, canMessage: boolean): boolean =>
  canMessage && m.from === "human" && m.consumedIteration === undefined && (m.kind === "text" || m.label === "retour sur le diff");

// Un message du même auteur que le précédent (hors événement) se range sous lui, sans répéter l'en-tête.
export const groupedWithPrevious = (entries: Entry[], i: number): boolean => i > 0 && entries[i - 1]!.author === entries[i]!.author && entries[i - 1]!.kind !== "event";

export type OrchestrationFacts = {
  mode: CardMode;
  thread: Thread | undefined;             // la conversation simulée (démo)
  entries: Message[];                     // le fil de la tâche (cœur)
  canMessage: boolean;
  canAsk: boolean;
  closed: boolean;
  sending: boolean;                       // un message part
  asking: boolean;                        // « où en est-on ? » part
  err: string;
};
export type OrchestrationVM = {
  simulated: boolean;
  thread: Thread | undefined;
  entries: Message[];
  canMessage: boolean;
  canAsk: boolean;                        // « Où en est-on ? » : permis et la carte n'est pas close
  closed: boolean;
  sending: boolean;
  asking: boolean;
  err: string;
  // Le fil est ouvert à l'écriture : permis et la carte n'est pas close.
  composerOpen: boolean;
  // Pourquoi il ne l'est pas : une carte close n'a plus d'itération pour lire un message ; sinon le cœur ne reçoit pas de messages.
  closedNote: string;
};
export function presentOrchestration(f: OrchestrationFacts): OrchestrationVM {
  return {
    simulated: f.mode.simulatedConversation, thread: f.thread, entries: f.entries, canMessage: f.canMessage, canAsk: f.canAsk && !f.closed, closed: f.closed,
    sending: f.sending, asking: f.asking, err: f.err, composerOpen: f.canMessage && !f.closed,
    closedNote: f.closed ? "Carte close : plus d'itération pour lire un message." : "Ce cœur ne reçoit pas de messages sur une tâche.",
  };
}
