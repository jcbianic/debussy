// Le relais BFF de l'historique de la machine (extension Guildery, contract-guildery/host-history.ts) : logique pure, sans Nitro, pour être testée.
// La période est vérifiée ici, avant tout appel au cœur (400). Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne le sert pas répond 404 lui-même ; s'il ne répond pas, 502.
import { HOST_HISTORY_PERIODS } from "../../contract-guildery/host-history.ts";
import { relayUrl, type Relayed } from "./relay.ts";

export function relayHostHistory(coreUrl: string, period: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!(HOST_HISTORY_PERIODS as readonly string[]).includes(period)) return Promise.resolve({ status: 400, message: "period : 24h, 7d ou 30d" });
  if (!coreUrl) return Promise.resolve({ status: 404, message: "Cette console n'a pas d'historique de la machine réel (données simulées)" });
  return relayUrl(coreUrl, `/api/host/history?period=${period}`, doFetch, "Ce cœur ne sert pas l'historique de la machine");
}
