// Les relais BFF de la supervision (SUP-12, extension Guildery, contract-guildery/supervision.ts) : logique pure, sans Nitro, pour être testée.
//  - `relaySupervision` : GET /api/supervision tel quel ;
//  - `relaySupervisorDetail` : GET /api/supervision/instances/{id} (SUP-16), un id de superviseur seulement (sinon 400, sans appeler le cœur) ;
//  - `relayIncidents` : GET /api/incidents, seuls days, cause, card, board et instance (SUP-16) passent ; un refus 400 du cœur garde son message ;
//  - `relaySupervisionMessage` : POST /api/supervision/message, le corps tel quel avec le login et l'adresse du navigateur (comme une
//    commande) ; le reçu du cœur revient tel quel, un refus aussi. Rien n'est gardé ni journalisé ici.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne les sert pas répond 404 lui-même ; s'il ne répond pas, 502.
import { CLIENT_IP_HEADER, SESSION_HEADER } from "./http-gateway.ts";
import { relayUrl, type Relayed } from "./relay.ts";

const DEMO = "Cette console n'a pas de supervision réelle (données simulées)";
export const INCIDENT_PARAMS = ["days", "cause", "card", "board", "instance"] as const;
export const MESSAGE_MAX_BYTES = 16 * 1024;   // supervision.MESSAGE_BODY de la passerelle

export function relaySupervision(coreUrl: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: DEMO });
  return relayUrl(coreUrl, "/api/supervision", doFetch, "Ce cœur ne sert pas la supervision");
}

export const SUPERVISOR_ID = /^(tm-[a-z0-9]+-[1-9][0-9]*|boardmaster)$/;

export function relaySupervisorDetail(coreUrl: string, id: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!SUPERVISOR_ID.test(id)) return Promise.resolve({ status: 400, message: "id : un task-master (tm-<board>-<n>) ou boardmaster" });
  if (!coreUrl) return Promise.resolve({ status: 404, message: DEMO });
  return relayUrl(coreUrl, `/api/supervision/instances/${id}`, doFetch, `${id} : aucun superviseur de ce nom, ou ce cœur ne sert pas le détail`);
}

export async function relayIncidents(coreUrl: string, query: Record<string, unknown>, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!coreUrl) return { status: 404, message: DEMO };
  const params = new URLSearchParams();
  for (const k of INCIDENT_PARAMS) if (typeof query[k] === "string") params.set(k, query[k] as string);
  const path = `/api/incidents${params.size ? `?${params}` : ""}`;
  // Un 400 du cœur (un filtre refusé) n'est pas une panne : son message est gardé, le reste suit relayUrl.
  let refused: string | null = null;
  const peek = (async (url: string, init?: RequestInit) => {
    const response = await doFetch(url, init);
    if (response.status !== 400) return response;
    const body = (await response.json().catch(() => null)) as { error?: { message?: string } } | null;
    refused = body?.error?.message ?? "filtre refusé";
    return new Response(null, { status: 400 });
  }) as typeof fetch;
  const out = await relayUrl(coreUrl, path, peek, "Ce cœur ne sert pas les incidents");
  return refused !== null ? { status: 400, message: refused } : out;
}

export type MessageRequest = { body?: string; clientIp?: string; session?: string };
export type MessageRelay = { status: number; body: string } | { status: 404 | 413 | 502; message: string };

export async function relaySupervisionMessage(coreUrl: string, request: MessageRequest = {}, doFetch: typeof fetch = fetch): Promise<MessageRelay> {
  if (!coreUrl) return { status: 404, message: DEMO };
  const body = request.body ?? "";
  if (new TextEncoder().encode(body).length > MESSAGE_MAX_BYTES) return { status: 413, message: "message trop grand" };
  const headers: Record<string, string> = { "content-type": "application/json" };
  if (request.clientIp) headers[CLIENT_IP_HEADER] = request.clientIp;
  if (request.session) headers[SESSION_HEADER] = request.session;
  try {
    const response = await doFetch(`${coreUrl.replace(/\/+$/, "")}/api/supervision/message`, { method: "POST", headers, body, redirect: "error" });
    return { status: response.status, body: await response.text() };
  } catch (error) {
    return { status: 502, message: `Le cœur ne répond pas : ${(error as Error).message}` };
  }
}
