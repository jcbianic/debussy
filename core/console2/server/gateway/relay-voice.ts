// L'extension Voix (guildery_voice.service, servie par la passerelle sur /api/voice/*) relayée par le BFF : logique pure, sans Nitro. Six
// routes seulement, chemins et requête validés AVANT tout appel (la passerelle les revérifie) ; rien d'un enregistrement ni d'un texte n'est
// gardé ni journalisé. Le login et l'adresse du navigateur suivent, comme pour une commande. Sans cœur (démo), 404 : rien n'est simulé.
import { CLIENT_IP_HEADER, SESSION_HEADER } from "./http-gateway.ts";

export const VOICE_MAX_BYTES = 4 * 1024 * 1024;   // service.voice.MAX_BYTES : 3 min d'audio au plus
export const VOICE_JSON_MAX = 4000;
export const VOICE_PATHS = { transcribe: "/api/voice/transcribe", warm: "/api/voice/warm", speak: "/api/voice/speak", setup: "/api/voice/setup", state: "/api/voice/state", remove: "/api/voice/remove" } as const;
export type VoiceRoute = keyof typeof VOICE_PATHS;
export type VoiceRequest = { query?: { partial?: unknown; from?: unknown }; body?: Uint8Array | string; clientIp?: string; session?: string };
export type VoiceRelay = { status: number; contentType: string; body: ReadableStream<Uint8Array> | null } | { status: 400 | 404 | 413 | 502; message: string };

const NO_VOICE = "Cette console n'a pas de voix réelle (données simulées)";
const FROM = /^\d{1,3}(\.\d{1,3})?$/;

export async function relayVoice(coreUrl: string, route: VoiceRoute, request: VoiceRequest = {}, doFetch: typeof fetch = fetch): Promise<VoiceRelay> {
  if (!coreUrl) return { status: 404, message: NO_VOICE };
  const size = typeof request.body === "string" ? new TextEncoder().encode(request.body).length : request.body?.length ?? 0;
  if (size > (route === "transcribe" ? VOICE_MAX_BYTES : VOICE_JSON_MAX)) return { status: 413, message: route === "transcribe" ? "enregistrement trop gros (4 Mo au plus)" : "requête trop grande" };
  const query = new URLSearchParams();
  if (route === "transcribe" && request.query?.partial !== undefined) {
    if (request.query.partial !== "1") return { status: 400, message: "partial illisible" };
    query.set("partial", "1");
    if (request.query.from !== undefined) {
      if (typeof request.query.from !== "string" || !FROM.test(request.query.from)) return { status: 400, message: "from illisible" };
      query.set("from", request.query.from);
    }
  }
  const headers: Record<string, string> = { "content-type": route === "transcribe" ? "application/octet-stream" : "application/json" };
  if (request.clientIp) headers[CLIENT_IP_HEADER] = request.clientIp;
  if (request.session) headers[SESSION_HEADER] = request.session;
  try {
    const url = `${coreUrl.replace(/\/+$/, "")}${VOICE_PATHS[route]}${query.size ? `?${query}` : ""}`;
    const response = await doFetch(url, { method: "POST", headers, body: request.body as BodyInit | undefined, redirect: "error" });
    // Le statut et le corps du cœur tels quels (`{error}` d'un refus, le texte, le flux audio) : la passerelle porte déjà tous les refus.
    return { status: response.status, contentType: response.headers.get("content-type") ?? "application/json", body: response.status === 204 ? null : response.body };
  } catch (error) {
    return { status: 502, message: `Le cœur ne répond pas : ${(error as Error).message}` };
  }
}
