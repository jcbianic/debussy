import { sendStream, type H3Event } from "h3";
import type { VoiceRelay } from "../gateway/relay-voice";

// Le relais voix rendu en réponse HTTP : refus du BFF en `{error}` (la forme des refus de la passerelle), sinon statut, type et flux du cœur.
export function respondVoice(event: H3Event, r: VoiceRelay) {
  setResponseHeader(event, "cache-control", "no-store");
  if ("message" in r) { setResponseStatus(event, r.status); return { error: r.message }; }
  setResponseStatus(event, r.status);
  setResponseHeader(event, "content-type", r.contentType);
  setResponseHeader(event, "x-content-type-options", "nosniff");
  return r.body ? sendStream(event, r.body) : "";
}
