// Ce que l'Accueil retient d'une visite à l'autre, dans le navigateur : pures, sans stockage ni horloge (l'instant est passé).
import { inContext } from "./home.ts";

export const LAST_CARD_KEY = "debussy-last-card";
export type LastCard = { task: string; at: number };

// La valeur lue dans le stockage : tout ce qui n'a pas la forme attendue est ignoré, jamais une erreur.
export function parseLastCard(raw: string | null | undefined): LastCard | undefined {
  if (!raw) return undefined;
  try {
    const v: unknown = JSON.parse(raw);
    if (typeof v !== "object" || v === null) return undefined;
    const { task, at } = v as Record<string, unknown>;
    return typeof task === "string" && task && typeof at === "number" && Number.isFinite(at) ? { task, at } : undefined;
  } catch {
    return undefined;
  }
}

// « Reprendre » : la dernière fiche ouverte, tant que sa carte existe et appartient au contexte choisi.
export function resumeOf(last: LastCard | undefined, cards: { task: string; context: string; title: string }[], ctx: string, nowMs: number): { task: string; title: string; context: string; agoMin: number } | undefined {
  const c = last && cards.find((x) => x.task === last.task);
  return last && c && inContext(c, ctx) ? { task: c.task, title: c.title, context: c.context, agoMin: Math.max(0, (nowMs - last.at) / 60_000) } : undefined;
}

// « Nouveau » : une attente apparue depuis la dernière ouverture de l'Accueil. On retient les clés (voir `waitKeys`) déjà vues, 200 au plus.
export const SEEN_KEY = "debussy-home-seen";
export const MAX_SEEN = 200;

// Les clés vues à la visite précédente. `undefined` = pas de visite précédente (rien d'enregistré, ou illisible) ; une liste vide est une vraie visite.
export function parseSeen(raw: string | null | undefined): string[] | undefined {
  if (!raw) return undefined;
  try {
    const v: unknown = JSON.parse(raw);
    return Array.isArray(v) ? v.filter((k): k is string => typeof k === "string" && k !== "").slice(0, MAX_SEEN) : undefined;
  } catch {
    return undefined;
  }
}

// Ce qui est apparu depuis la visite précédente. Sans visite précédente, rien n'est « nouveau » : tout l'est, donc rien ne l'est.
export const freshKeys = (current: string[], seen: string[] | undefined): Set<string> => {
  const before = new Set(seen);
  return new Set(seen ? current.filter((k) => !before.has(k)) : []);
};

// Ce qu'on enregistre : les clés d'aujourd'hui d'abord, puis les plus récemment vues ; les plus anciennes sortent au-delà de 200.
export const nextSeen = (seen: string[] | undefined, current: string[]): string[] => [...new Set([...current, ...(seen ?? [])])].slice(0, MAX_SEEN);
