// Le relais BFF du DAG de session d'une carte orchestrée (passerelle `GET /api/card/{task}/dag`) : logique pure, sans Nitro.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui répond 404 (carte classique ou inconnue) est relayé ; s'il ne répond pas, 502.
import { relayUrl as relay, type Relayed } from "./relay.ts";

export const DAG_TASK = /^[\w-]{1,64}$/;
const NO_DAG = "Cette console n'a pas de DAG réel (données simulées)";

export function relayCardDag(coreUrl: string, task: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!DAG_TASK.test(task)) return Promise.resolve({ status: 400, message: "Identifiant de carte invalide" });
  return coreUrl ? relay(coreUrl, `/api/card/${encodeURIComponent(task)}/dag`, doFetch, "DAG introuvable") : Promise.resolve({ status: 404, message: NO_DAG });
}

// Le fil d'un sous-agent (`GET /api/card/{task}/agent/{agent}/thread`) : mêmes règles, les deux identifiants suivent DAG_TASK.
export function relayAgentThread(coreUrl: string, task: string, agent: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!DAG_TASK.test(task) || !DAG_TASK.test(agent)) return Promise.resolve({ status: 400, message: "Identifiant de carte ou d'agent invalide" });
  return coreUrl
    ? relay(coreUrl, `/api/card/${encodeURIComponent(task)}/agent/${encodeURIComponent(agent)}/thread`, doFetch, "Fil de l'agent introuvable")
    : Promise.resolve({ status: 404, message: NO_DAG });
}
