// Les relais BFF des post-mortems des superviseurs (SUP-16 sur le contrat de SUP-17, contract-guildery/postmortems.ts) : logique pure,
// sans Nitro. `relayPostmortems` : GET /api/postmortems, seuls kind, instance, cause et since passent ; `relayPostmortem` :
// GET /api/postmortems/{id}, un id de rapport seulement (sinon 400 sans appeler le cœur). Le corps passe tel quel. Sans cœur (démo)
// 404 ; un filtre que le cœur refuse (400) et un rapport qu'il n'a pas (404) gardent son message ; un 404 sans message, un cœur d'avant
// SUP-17 ; s'il ne répond pas, 502. Rien n'est simulé.
import { relayUrl, type Relayed } from "./relay.ts";

const DEMO = "Cette console n'a pas de post-mortems réels (données simulées)";
const BEFORE = "Ce cœur ne sert pas les post-mortems (avant SUP-17)";
export const POSTMORTEM_PARAMS = ["kind", "instance", "cause", "since"] as const;
export const POSTMORTEM_ID = /^(tm-[a-z0-9]+-[1-9][0-9]*|bm-[1-9][0-9]*)$/;

// Le refus du cœur ({ok: false, error: {message}}) sur un 400 ou un 404 : son message, gardé ; le reste suit relayUrl.
async function refusedOr(coreUrl: string, path: string, doFetch: typeof fetch, notFound: string): Promise<Relayed> {
  let said: { status: 400 | 404; message: string } | null = null;
  const peek = (async (url: string, init?: RequestInit) => {
    const response = await doFetch(url, init);
    if (response.status !== 400 && response.status !== 404) return response;
    const body = (await response.json().catch(() => null)) as { error?: { message?: unknown } } | null;
    const message = typeof body?.error?.message === "string" ? body.error.message : null;
    if (response.status === 400) said = { status: 400, message: message ?? "filtre refusé" };
    else if (message) said = { status: 404, message };
    return new Response(null, { status: response.status });
  }) as typeof fetch;
  const out = await relayUrl(coreUrl, path, peek, notFound);
  return said ?? out;
}

export function relayPostmortems(coreUrl: string, query: Record<string, unknown>, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: DEMO });
  const params = new URLSearchParams();
  for (const k of POSTMORTEM_PARAMS) if (typeof query[k] === "string" && query[k]) params.set(k, query[k] as string);
  return refusedOr(coreUrl, `/api/postmortems${params.size ? `?${params}` : ""}`, doFetch, BEFORE);
}

export function relayPostmortem(coreUrl: string, id: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!POSTMORTEM_ID.test(id)) return Promise.resolve({ status: 400, message: "id : un rapport (tm-<board>-<n> ou bm-<n>)" });
  if (!coreUrl) return Promise.resolve({ status: 404, message: DEMO });
  return refusedOr(coreUrl, `/api/postmortems/${id}`, doFetch, `${id} : aucun post-mortem de ce nom (ou un cœur d'avant SUP-17)`);
}
