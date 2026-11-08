import { CSRF_HEADER, csrfCheck } from "../gateway/csrf";
import { tlsOn } from "../gateway/tls";

// Après access.ts : un refus d'accès (hôte, appareil) prime. Le corps n'est pas lu ici, ni par personne si la requête est refusée.
export default defineEventHandler((event) => {
  const h = event.node.req.headers;
  const decision = csrfCheck({
    method: event.method,
    path: event.path.split("?")[0] ?? "",
    origin: h.origin,
    host: h.host,
    contentType: h["content-type"],
    marker: h[CSRF_HEADER] as string | undefined,
    scheme: tlsOn() ? "https" : "http",
  });
  if (decision.ok) return;
  event.node.res.shouldKeepAlive = false;   // le corps n'est pas lu : la connexion ne sert plus
  setResponseHeader(event, "connection", "close");
  setResponseStatus(event, decision.status);
  return { ok: false, error: { code: "conflict", message: decision.message } };
});
