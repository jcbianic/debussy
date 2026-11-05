// Le battement de présence (usePresence.ts, SUP-4) relayé par le BFF vers POST /api/presence de la passerelle : logique pure, sans Nitro.
// Le corps ({route, active}) passe tel quel ; la passerelle refuse tout autre champ. Le login et l'adresse du navigateur suivent, comme pour
// une commande. Rien n'est gardé ni journalisé ici. Sans cœur (démo), 404 : rien n'est simulé.
import { CLIENT_IP_HEADER, SESSION_HEADER } from "./http-gateway.ts";

export const PRESENCE_MAX = 512;   // presence.MAX_BODY de la passerelle
export type PresenceRequest = { body?: string; clientIp?: string; session?: string };
export type PresenceRelay = { status: number; body: string } | { status: 404 | 413 | 502; message: string };

export async function relayPresence(coreUrl: string, request: PresenceRequest = {}, doFetch: typeof fetch = fetch): Promise<PresenceRelay> {
  if (!coreUrl) return { status: 404, message: "Cette console n'a pas de cœur réel (données simulées)" };
  const body = request.body ?? "";
  if (new TextEncoder().encode(body).length > PRESENCE_MAX) return { status: 413, message: "présence trop grande" };
  const headers: Record<string, string> = { "content-type": "application/json" };
  if (request.clientIp) headers[CLIENT_IP_HEADER] = request.clientIp;
  if (request.session) headers[SESSION_HEADER] = request.session;
  try {
    const response = await doFetch(`${coreUrl.replace(/\/+$/, "")}/api/presence`, { method: "POST", headers, body, redirect: "error" });
    return { status: response.status, body: response.status === 204 ? "" : await response.text() };
  } catch (error) {
    return { status: 502, message: `Le cœur ne répond pas : ${(error as Error).message}` };
  }
}
