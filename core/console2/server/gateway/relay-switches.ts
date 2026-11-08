// Le relais BFF des interrupteurs (extension Guildery, contract-guildery/releases.ts `SwitchesView`) : logique pure, sans Nitro, pour être testée.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne les sert pas répond 404 lui-même ; s'il ne répond pas, 502.
import { relayUrl, type Relayed } from "./relay.ts";

export function relaySwitches(coreUrl: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: "Cette console n'a pas d'interrupteurs réels (données simulées)" });
  return relayUrl(coreUrl, "/api/switches", doFetch, "Ce cœur ne sert pas les interrupteurs");
}
