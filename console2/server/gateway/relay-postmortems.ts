// Les relais BFF des post-mortems des superviseurs (SUP-16, d'après le contrat de SUP-17 ; contract-guildery/postmortem-view.ts) : logique
// pure, sans Nitro. `relayPostmortems` : GET /api/postmortems, seuls kind, instance, cause et since passent ; `relayPostmortem` :
// GET /api/postmortems/{id}, un id de rapport seulement (sinon 400 sans appeler le cœur). Sans cœur (démo) 404 ; un cœur qui ne les sert
// pas encore répond 404 lui-même, la console le dit ; s'il ne répond pas, 502. Rien n'est simulé.
import { relayUrl, type Relayed } from "./relay.ts";

const DEMO = "Cette console n'a pas de post-mortems réels (données simulées)";
const MISSING = "Ce cœur ne sert pas encore les post-mortems";
export const POSTMORTEM_PARAMS = ["kind", "instance", "cause", "since"] as const;
export const POSTMORTEM_ID = /^(tm-[a-z0-9]+-[1-9][0-9]*|bm-[1-9][0-9]*)$/;

export function relayPostmortems(coreUrl: string, query: Record<string, unknown>, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: DEMO });
  const params = new URLSearchParams();
  for (const k of POSTMORTEM_PARAMS) if (typeof query[k] === "string" && query[k]) params.set(k, query[k] as string);
  return relayUrl(coreUrl, `/api/postmortems${params.size ? `?${params}` : ""}`, doFetch, MISSING);
}

export function relayPostmortem(coreUrl: string, id: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!POSTMORTEM_ID.test(id)) return Promise.resolve({ status: 400, message: "id : un rapport (tm-<board>-<n> ou bm-<n>)" });
  if (!coreUrl) return Promise.resolve({ status: 404, message: DEMO });
  return relayUrl(coreUrl, `/api/postmortems/${id}`, doFetch, `${id} : aucun post-mortem de ce nom, ou ${MISSING.toLowerCase()}`);
}
