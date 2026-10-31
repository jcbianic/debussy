import { LOGIN_BODY_LIMIT, relayLogin } from "../gateway/login";
import { tlsOn } from "../gateway/tls";

// Le formulaire de connexion (urlencoded). L'Origin a été vérifiée par le garde CSRF avant d'arriver ici. Le relais vers la passerelle se fait en
// loopback, avec l'IP du socket (jamais un en-tête du client) ; le cookie est posé ici, jamais lisible par le navigateur (HttpOnly).
export default defineEventHandler(async (event) => {
  const length = Number(event.node.req.headers["content-length"] ?? 0);
  if (!(length >= 0 && length <= LOGIN_BODY_LIMIT)) {
    event.node.res.shouldKeepAlive = false;
    setResponseHeader(event, "connection", "close");
    setResponseStatus(event, length > LOGIN_BODY_LIMIT ? 413 : 400);
    return { error: length > LOGIN_BODY_LIMIT ? "corps trop gros" : "Content-Length illisible" };
  }
  const body = (await readRawBody(event, "utf8")) ?? "";
  const result = await relayLogin({
    coreUrl: useRuntimeConfig(event).coreUrl as string,
    body,
    ip: event.node.req.socket?.remoteAddress,
    secure: tlsOn(),
  });
  setResponseHeader(event, "cache-control", "no-store");
  if ("location" in result) {
    setResponseHeader(event, "set-cookie", result.setCookie);
    return sendRedirect(event, result.location, 303);
  }
  setResponseStatus(event, result.status);
  setResponseHeader(event, "content-type", "text/html; charset=utf-8");
  setResponseHeader(event, "referrer-policy", "same-origin");
  return result.page;
});
