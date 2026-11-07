// Le relais BFF du courrier du Directeur (lot F1, passerelle `GET /api/mail` et `/api/mail/thread/{id}`) : logique pure, sans Nitro.
// Rien n'est simulé : sans cœur (démo), 404 ; un cœur qui ne sert pas le courrier répond 404 lui-même ; s'il ne répond pas, 502.
import { relayUrl as relay, type Relayed } from "./relay.ts";

export const MAIL_THREAD_ID = /^[a-z][a-z0-9]*-[\w.-]{1,70}$/;
const NO_MAIL = "Cette console n'a pas de courrier réel (données simulées)";
const NOT_SERVED = "Ce cœur ne sert pas le courrier";

export const relayMail = (coreUrl: string, doFetch: typeof fetch = fetch): Promise<Relayed> =>
  coreUrl ? relay(coreUrl, "/api/mail", doFetch, NOT_SERVED) : Promise.resolve({ status: 404, message: NO_MAIL });

export function relayMailThread(coreUrl: string, id: string, doFetch: typeof fetch = fetch): Promise<Relayed> {
  if (!MAIL_THREAD_ID.test(id)) return Promise.resolve({ status: 400, message: "Identifiant de conversation invalide" });
  return coreUrl ? relay(coreUrl, `/api/mail/thread/${encodeURIComponent(id)}`, doFetch, "Conversation introuvable") : Promise.resolve({ status: 404, message: NO_MAIL });
}
