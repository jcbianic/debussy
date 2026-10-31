// Le relais BFF des releases (extension Guildery, contract-guildery/releases.ts) : logique pure, sans Nitro, pour être testée.
// Les routes `server/api/releases.get.ts` et `release/[id].get.ts` n'en sont que la peau. Rien n'est simulé : sans cœur (démo), 404 ;
// un cœur qui ne sert pas les releases répond 404 lui-même ; s'il ne répond pas, 502.
export type Relayed = { status: 200; body: unknown } | { status: 400 | 404 | 502; message: string };

export const RELEASE_ID = /^[a-z0-9][a-z0-9._-]{0,63}$/i;

export async function relay(base: string, path: string, doFetch: typeof fetch, notFound = "Ce cœur ne sert pas cette release"): Promise<Relayed> {
  try {
    const response = await doFetch(`${base.replace(/\/+$/, "")}${path}`, { headers: { accept: "application/json" } });
    if (response.status === 404) { await response.body?.cancel(); return { status: 404, message: notFound }; }
    if (!response.ok) { await response.body?.cancel(); return { status: 502, message: `Le cœur répond ${response.status} sur ${path}` }; }
    return { status: 200, body: await response.json() };
  } catch (error) {
    const e = error as Error & { cause?: { code?: string } };
    return { status: 502, message: `Le cœur ne répond pas : ${e.message}${e.cause?.code ? ` (${e.cause.code})` : ""}` };
  }
}

export const relayReleases = (coreUrl: string, doFetch: typeof fetch = fetch): Promise<Relayed> =>
  coreUrl ? relay(coreUrl, "/api/releases", doFetch) : Promise.resolve({ status: 404, message: "Cette console n'a pas de releases réelles (données simulées)" });

export function relayRelease(coreUrl: string, id: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!RELEASE_ID.test(id)) return Promise.resolve({ status: 400, message: "Identifiant de release invalide" });
  return coreUrl ? relay(coreUrl, `/api/release/${encodeURIComponent(id)}`, doFetch) : Promise.resolve({ status: 404, message: "Cette console n'a pas de releases réelles (données simulées)" });
}

export const PR_NUMBER = /^\d{1,6}$/;
export const DIFF_CTX = ["3", "fn", "all"] as const;
const NO_RELEASES = "Cette console n'a pas de releases réelles (données simulées)";

// La fiche d'une PR de la release (`GET /api/release/{id}/pr/{n}`) : id et n validés avant tout appel.
export function relayReleasePull(coreUrl: string, id: string, n: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!RELEASE_ID.test(id)) return Promise.resolve({ status: 400, message: "Identifiant de release invalide" });
  if (!PR_NUMBER.test(n)) return Promise.resolve({ status: 400, message: "Numéro de PR invalide" });
  return coreUrl ? relay(coreUrl, `/api/release/${encodeURIComponent(id)}/pr/${n}`, doFetch) : Promise.resolve({ status: 404, message: NO_RELEASES });
}

// Son diff (`…/diff?ctx=3|fn|all`, 3 par défaut) : lu par la passerelle dans le checkout local, jamais construit d'après un chemin du navigateur.
export function relayReleasePullDiff(coreUrl: string, id: string, n: string, ctx: string | undefined, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!RELEASE_ID.test(id)) return Promise.resolve({ status: 400, message: "Identifiant de release invalide" });
  if (!PR_NUMBER.test(n)) return Promise.resolve({ status: 400, message: "Numéro de PR invalide" });
  const c = ctx ?? "3";
  if (!(DIFF_CTX as readonly string[]).includes(c)) return Promise.resolve({ status: 400, message: "ctx : 3, fn ou all" });
  return coreUrl ? relay(coreUrl, `/api/release/${encodeURIComponent(id)}/pr/${n}/diff?ctx=${c}`, doFetch) : Promise.resolve({ status: 404, message: NO_RELEASES });
}
