import { SESSION_COOKIE } from "../../gateway/login";
import { relaySupervisionMessage } from "../../gateway/relay-supervision";

// Un message du Directeur à un superviseur (SUP-12) : relayé vers la passerelle avec le login et l'adresse du navigateur ; le reçu du cœur
// revient tel quel ({ok, to, file, at} ou {ok: false, error}), avec son statut.
export default defineEventHandler(async (event) => {
  const r = await relaySupervisionMessage(useRuntimeConfig().coreUrl as string, { body: (await readRawBody(event, "utf8")) ?? "", clientIp: getRequestIP(event), session: getCookie(event, SESSION_COOKIE) });
  setResponseHeader(event, "cache-control", "no-store");
  setResponseStatus(event, r.status);
  if ("message" in r) return { ok: false, error: { code: r.status === 413 ? "invalid" : "unavailable", message: r.message } };
  setResponseHeader(event, "content-type", "application/json");
  return r.body;
});
