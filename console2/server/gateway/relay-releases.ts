// Le relais BFF des releases (extension Guildery, contract-guildery/releases.ts) : logique pure, sans Nitro, pour être testée.
// Les routes `server/api/releases.get.ts` et `release/[id].get.ts` n'en sont que la peau. Rien n'est simulé : sans cœur (démo), 404 ;
// un cœur qui ne sert pas les releases répond 404 lui-même ; s'il ne répond pas, 502.
export type Relayed = { status: 200; body: unknown } | { status: 400 | 404 | 502; message: string };

export const RELEASE_ID = /^[a-z0-9][a-z0-9._-]{0,63}$/i;

async function relay(base: string, path: string, doFetch: typeof fetch): Promise<Relayed> {
  try {
    const response = await doFetch(`${base.replace(/\/+$/, "")}${path}`, { headers: { accept: "application/json" } });
    if (response.status === 404) { await response.body?.cancel(); return { status: 404, message: "Ce cœur ne sert pas cette release" }; }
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
