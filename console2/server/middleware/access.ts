import { refusalPage } from "../gateway/guard";

// Tout ce que la console reçoit passe ici d'abord (pages, ressources, /api/*, flux) : voir server/gateway/guard.ts et server/utils/guard.ts.
export default defineEventHandler(async (event) => {
  const decision = await guardCheck(event);
  if (decision.allow) return;
  setResponseStatus(event, decision.status);
  if (event.path.startsWith("/api/")) return { ok: false, error: { code: "conflict", message: decision.message } };
  setResponseHeader(event, "content-type", "text/html; charset=utf-8");
  setResponseHeader(event, "cache-control", "no-store");
  return refusalPage(decision.message);
});
