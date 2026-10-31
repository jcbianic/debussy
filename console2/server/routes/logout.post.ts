import { clearedCookie } from "../gateway/login";

// La déconnexion : en POST (la v1 la fait en GET ; ici un site tiers ne peut pas déconnecter). Origin vérifiée par le garde CSRF.
export default defineEventHandler((event) => {
  setResponseHeader(event, "cache-control", "no-store");
  setResponseHeader(event, "set-cookie", clearedCookie(!!process.env.NITRO_SSL_CERT));
  return sendRedirect(event, "/", 303);
});
