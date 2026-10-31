// Le relais BFF des interrupteurs (extension Guildery, contract-guildery/releases.ts `SwitchesView`) : logique pure, sans Nitro, pour être testée.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne les sert pas répond 404 lui-même ; s'il ne répond pas, 502.
import type { Relayed } from "./relay-releases.ts";

export async function relaySwitches(coreUrl: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return { status: 404, message: "Cette console n'a pas d'interrupteurs réels (données simulées)" };
  try {
    const response = await doFetch(`${coreUrl.replace(/\/+$/, "")}/api/switches`, { headers: { accept: "application/json" } });
    if (response.status === 404) { await response.body?.cancel(); return { status: 404, message: "Ce cœur ne sert pas les interrupteurs" }; }
    if (!response.ok) { await response.body?.cancel(); return { status: 502, message: `Le cœur répond ${response.status} sur /api/switches` }; }
    return { status: 200, body: await response.json() };
  } catch (error) {
    const e = error as Error & { cause?: { code?: string } };
    return { status: 502, message: `Le cœur ne répond pas : ${e.message}${e.cause?.code ? ` (${e.cause.code})` : ""}` };
  }
}
