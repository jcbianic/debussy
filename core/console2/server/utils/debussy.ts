import type { H3Event } from "h3";
import { SESSION_COOKIE } from "../gateway/login";
import type { DebussyRelay, DebussyRequest } from "../gateway/relay-debussy";

// Les sessions Debussy (server/gateway/relay-debussy.ts) : qui parle (login, adresse du socket, jamais un en-tête du client) et la réponse.
export const debussyWho = (event: H3Event): DebussyRequest => ({ clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) });

// Un refus du BFF (démo, requête illisible, cœur muet) : l'erreur au format des autres lectures ; sinon le statut et le corps du cœur tels quels.
export function respondDebussy(event: H3Event, r: DebussyRelay) {
  setResponseHeader(event, "cache-control", "no-store");
  if ("message" in r) throw createError({ statusCode: r.status, statusMessage: r.message, message: r.message });
  setResponseStatus(event, r.status);
  if (r.status === 204 || !r.body) return null;
  setResponseHeader(event, "content-type", "application/json");
  return r.body;
}
