// Les démos d'une PR (bridge/review/..., chemins relatifs au HOME du Guildery), relayées en lecture seule depuis la passerelle
// (`GET /api/review/media?path=`). Logique pure, sans Nitro. Liste blanche stricte AVANT tout appel (la passerelle la refait) : préfixe
// bridge/review/, segments sûrs sans point initial, extensions de média fixes ; types de médias fixes à la sortie, quoi que réponde le cœur.
import { isMediaPath, mediaTypeOf } from "../../contract-guildery/media.ts";
export { isMediaPath, mediaTypeOf };

export type MediaRelay = { status: 200 | 206 | 304; headers: Record<string, string>; body: ReadableStream<Uint8Array> | null } | { status: 400 | 404 | 416 | 502; message: string };
const PASS = ["etag", "accept-ranges", "content-range", "content-length"];

export async function relayReleaseMedia(coreUrl: string, path: string, request: { range?: string; ifNoneMatch?: string } = {}, doFetch: typeof fetch = fetch): Promise<MediaRelay> {
  if (!isMediaPath(path)) return { status: 400, message: "Chemin de démo refusé" };
  if (!coreUrl) return { status: 404, message: "Cette console n'a pas de démos réelles (données simulées)" };
  const headers: Record<string, string> = {};
  if (request.range && /^bytes=\d*-\d*$/.test(request.range)) headers.range = request.range;
  if (request.ifNoneMatch && request.ifNoneMatch.length < 200) headers["if-none-match"] = request.ifNoneMatch;
  try {
    const response = await doFetch(`${coreUrl.replace(/\/+$/, "")}/api/review/media?path=${encodeURIComponent(path)}`, { headers, redirect: "error" });
    if (response.status === 404) { await response.body?.cancel(); return { status: 404, message: "Démo introuvable" }; }
    if (response.status === 416) { await response.body?.cancel(); return { status: 416, message: "Intervalle refusé" }; }
    if (response.status !== 200 && response.status !== 206 && response.status !== 304) { await response.body?.cancel(); return { status: 502, message: `Le cœur répond ${response.status} sur la démo` }; }
    const out: Record<string, string> = { "content-type": mediaTypeOf(path)!, "x-content-type-options": "nosniff", "content-security-policy": "sandbox", "content-disposition": "inline", "cache-control": "private, no-cache" };
    for (const h of PASS) { const v = response.headers.get(h); if (v) out[h] = v; }
    return { status: response.status, headers: out, body: response.status === 304 ? null : response.body };
  } catch (error) {
    return { status: 502, message: `Le cœur ne répond pas : ${(error as Error).message}` };
  }
}
