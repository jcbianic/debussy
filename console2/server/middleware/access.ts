import { refusalPage } from "../gateway/guard";
import { gate } from "../gateway/login";

// Tout ce que la console reçoit passe ici d'abord (pages, ressources, /api/*, flux) : voir server/gateway/guard.ts et server/utils/guard.ts.
// 1. l'accès (hôte, appareil) : 403 ; 2. le login : sans session valide, une page va à /login et l'API répond 401 (le flux ne s'ouvre pas).
export default defineEventHandler(async (event) => {
  const decision = await guardCheck(event);
  const verdict = gate(decision, event.path);
  if (verdict.kind === "pass") return;
  if (verdict.kind === "redirect") {
    setResponseHeader(event, "cache-control", "no-store");
    return sendRedirect(event, verdict.location, 303);
  }
  setResponseStatus(event, verdict.status);
  if (verdict.api) return { ok: false, error: { code: "conflict", message: verdict.message } };
  setResponseHeader(event, "content-type", "text/html; charset=utf-8");
  setResponseHeader(event, "cache-control", "no-store");
  return refusalPage(verdict.message);
});
