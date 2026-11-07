// Une carte orchestrée qui attend le Director (`waitingDirector`, patch n° 13, SUP-5) : ce que la tuile et le bandeau du board en disent.
// Fonctions pures : l'instant est passé (l'âge se calcule ici, de `since` : le cœur ne le sert pas, il changerait la rev chaque minute).
// Rien ici n'agit : le bandeau et le bouton ne font que mener au geste ; aucune relance, aucun « silence vaut Go ».
import type { WaitingDirector } from "../data/types.ts";
import { L } from "./labels.ts";

const MIN = 60_000;
type Waits = { task: string; title: string; waitingDirector?: WaitingDirector };

// Les minutes depuis l'ouverture de l'attente (0 si la date est illisible ou dans le futur).
export const waitMin = (w: Pick<WaitingDirector, "since">, nowMs: number): number => {
  const t = Date.parse(w.since);
  return Number.isNaN(t) ? 0 : Math.max(0, Math.floor((nowMs - t) / MIN));
};
// Une durée courte, comme sur la tuile : « 41 min », « 2 h », « 3 j ».
export const shortDur = (min: number): string => (min < 60 ? `${Math.max(1, min)} min` : min < 1440 ? `${Math.floor(min / 60)} h` : `${Math.floor(min / 1440)} j`);

// La ligne de la tuile : « T'attend depuis N min », en alerte quand le cœur la dit en retard (`overdue`) ; null sans attente.
export function waitLine(card: Pick<Waits, "waitingDirector">, nowMs: number): { text: string; overdue: boolean } | null {
  const w = card.waitingDirector;
  return w ? { text: L.waiting.since(shortDur(waitMin(w, nowMs))), overdue: !!w.overdue } : null;
}

// Le bandeau du board : les cartes en retard, comptées, et la plus ancienne (celle où mène le lien) ; null quand aucune ne l'est.
export function overdueBanner(cards: Waits[], nowMs: number): { n: number; first: { task: string; title: string; min: number }; text: string } | null {
  const late = cards
    .filter((c) => c.waitingDirector?.overdue)
    .map((c) => ({ task: c.task, title: c.title, min: waitMin(c.waitingDirector!, nowMs) }))
    .sort((a, b) => b.min - a.min || a.task.localeCompare(b.task));
  const first = late[0];
  return first ? { n: late.length, first, text: L.waiting.banner(late.length, first.title, shortDur(first.min)) } : null;
}

// Le bouton de la fiche : une question se répond dans l'onglet Échanges (l'action y mène) ; un Go ou une validation se donnent dans
// la barre de verdict, qui est déjà là : `verdict` ne fait naître aucun second bouton. null sans attente.
export function ctaOf(card: Pick<Waits, "waitingDirector">): { text: string; action: "tab:echanges" | "verdict" } | null {
  const w = card.waitingDirector;
  return w ? { text: w.cta, action: w.gesture === "answer" ? "tab:echanges" : "verdict" } : null;
}
