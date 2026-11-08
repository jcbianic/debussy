// Le relais BFF des extensions (extension Guildery, contract-guildery/extensions.ts) : logique pure, sans Nitro, pour être testée.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne les sert pas répond 404 lui-même ; s'il ne répond pas, 502.
import { relayUrl, type Relayed } from "./relay.ts";

export function relayExtensions(coreUrl: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: "Cette console n'a pas d'extensions réelles (données simulées)" });
  return relayUrl(coreUrl, "/api/extensions", doFetch, "Ce cœur ne sert pas les extensions");
}
