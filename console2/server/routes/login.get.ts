import { loginPage } from "../gateway/login";

// La page de connexion. Déjà connecté (session valide, ou client exempté) : on rentre. Referrer same-origin, pas no-referrer : un formulaire
// posté depuis une page sans Referer porte `Origin: null`, et le garde CSRF exige l'Origin (même raison que la v1).
export default defineEventHandler(async (event) => {
  const decision = await guardCheck(event);
  if (decision.allow && decision.login === "ok") return sendRedirect(event, "/", 303);
  setResponseHeader(event, "content-type", "text/html; charset=utf-8");
  setResponseHeader(event, "cache-control", "no-store");
  setResponseHeader(event, "referrer-policy", "same-origin");
  return loginPage();
});
