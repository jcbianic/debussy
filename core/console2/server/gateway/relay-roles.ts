// Le relais BFF des rôles et modèles (extension Guildery, contract-guildery/roles.ts) : logique pure, sans Nitro, pour être testée.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne les sert pas répond 404 lui-même ; s'il ne répond pas (ou ne peut pas lire sa politique : 503), 502.
import { relayUrl, type Relayed } from "./relay.ts";

export function relayRoles(coreUrl: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: "Cette console n'a pas de rôles réels (données simulées)" });
  return relayUrl(coreUrl, "/api/roles", doFetch, "Ce cœur ne sert pas les rôles et modèles");
}
