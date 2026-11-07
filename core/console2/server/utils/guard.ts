import type { H3Event } from "h3";
import { SESSION_COOKIE } from "../gateway/login";
import { createGuard, type Decision } from "../gateway/guard";

// Tout ce que la console reçoit passe ici d'abord (pages, ressources, /api/*, flux) : voir server/gateway/guard.ts.
let guard: ReturnType<typeof createGuard> | undefined;

export async function guardCheck(event: H3Event): Promise<Decision> {
  const coreUrl = useRuntimeConfig(event).coreUrl as string;
  // Sans cœur (données simulées) il n'y a personne à qui demander : la boucle locale seule est servie.
  guard ??= createGuard(coreUrl || "http://127.0.0.1:1");
  // Appel interne de Nitro (le rendu serveur qui lit /api/state) : son socket est le faux socket d'unenv (adresse vide, propriété __unenv__) ;
  // la requête de la page qui l'a déclenché a déjà été contrôlée ici. Une connexion réseau réelle a toujours une adresse et n'a pas __unenv__.
  const socket = event.node.req.socket as (typeof event.node.req.socket & { __unenv__?: unknown }) | undefined;
  if (socket && socket.remoteAddress === "" && "__unenv__" in socket) return { allow: true, login: "ok" };
  const ip = socket?.remoteAddress;
  // L'adresse du socket, jamais un en-tête du client.
  return guard.check(ip, event.node.req.headers.host, getCookie(event, SESSION_COOKIE));
}

