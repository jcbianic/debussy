import { SESSION_COOKIE } from "../gateway/login";
import { relayPresence } from "../gateway/relay-presence";

// Le battement de présence du Directeur (usePresence.ts) : relayé vers la passerelle, 204 ; un refus garde le reçu du cœur ({ok, error}).
export default defineEventHandler(async (event) => {
  const r = await relayPresence(useRuntimeConfig().coreUrl as string, { body: (await readRawBody(event, "utf8")) ?? "", clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) });
  setResponseHeader(event, "cache-control", "no-store");
  setResponseStatus(event, r.status);
  if ("message" in r) return { ok: false, error: { code: r.status === 413 ? "invalid" : "unavailable", message: r.message } };
  if (r.status === 204) return null;
  setResponseHeader(event, "content-type", "application/json");
  return r.body;
});
