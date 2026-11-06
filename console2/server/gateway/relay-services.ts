// Le relais BFF des commits des services (GET /api/services, extension Guildery, passerelle versions_view.py) : logique pure, sans Nitro, pour être testée.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne la sert pas répond 404 lui-même ; s'il ne répond pas, 502. Le commit du build de la console, que seule
// elle connaît, part en `?console=` s'il est un SHA (7 à 40 hexa) : « dev » ou tout autre texte n'est pas transmis.
import { relayUrl, type Relayed } from "./relay.ts";

const SHA = /^[0-9a-f]{7,40}$/;

export function relayServices(coreUrl: string, build: string | undefined, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: "Cette console n'a pas de commits réels à montrer (données simulées)" });
  const query = build && SHA.test(build) ? `?console=${build}` : "";
  return relayUrl(coreUrl, `/api/services${query}`, doFetch, "Ce cœur ne sert pas les commits des services");
}
