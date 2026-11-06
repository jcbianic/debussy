// Instance › Machine › Services : les gestes de redémarrage de la console v2 et de la passerelle (commande `services-restart`). Le calcul est ici, hors de Nuxt, pour être testé.
// La passerelle protège (409 pendant un atterrissage, 409 au second clic) ; le front n'explique que.
import type { ReleaseCommand, ServiceUnit } from "../../contract-guildery/releases.ts";
import { L } from "./labels.ts";

export const servicesCommand = (unit: ServiceUnit): ReleaseCommand => ({ kind: "services-restart", units: [unit] });

type Landing = { task: string; title?: string; landing?: { phase: "queued" | "running" } };

// Pourquoi le bouton est désactivé : une carte dont l'atterrissage tourne (`phase: running`). Une carte en file n'empêche rien : null.
export const landingBlock = (cards: readonly Landing[]): string | null => {
  const running = cards.find((c) => c.landing?.phase === "running");
  return running ? L.services.landing(running.title ?? running.task) : null;
};

// /api/health répond 200 même quand le cœur est tombé : `{ ok: false, core: false, reason }`. Pour waitBack, « ok:false » doit être un échec de la sonde, sinon
// une relance de la seule passerelle ne passerait jamais par « tombé » et la page ne se rechargerait pas. La requête est injectée.
export const healthProbe = <T extends { ok?: boolean; reason?: string } | null | undefined>(fetchHealth: () => Promise<T>) => async (): Promise<NonNullable<T>> => {
  const health = await fetchHealth();
  if (!health || !health.ok) throw new Error(health?.reason ?? "le service ne répond pas");
  return health;
};

export const WAIT_BACK_MS = 1000;
export const WAIT_BACK_TRIES = 60;

// Le service est « revenu » quand la sonde a échoué (il est tombé) puis répond de nouveau : tant qu'elle répond sans avoir échoué, la relance n'a pas commencé
// (elle part une seconde après le reçu). Faux après `tries` essais sans ce retour. La sonde et l'attente sont injectées : aucun minuteur ici.
export async function waitBack(probe: () => Promise<unknown>, sleep: (ms: number) => Promise<void>, tries: number = WAIT_BACK_TRIES): Promise<boolean> {
  let down = false;
  for (let i = 0; i < tries; i++) {
    try {
      await probe();
      if (down) return true;
    } catch {
      down = true;
    }
    if (i < tries - 1) await sleep(WAIT_BACK_MS);
  }
  return false;
}
