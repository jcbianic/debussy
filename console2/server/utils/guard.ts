import type { H3Event } from "h3";
import { createGuard, type Decision } from "../gateway/guard";

// Tout ce que la console reçoit passe ici d'abord (pages, ressources, /api/*, flux) : voir server/gateway/guard.ts.
let guard: ReturnType<typeof createGuard> | undefined;

export async function guardCheck(event: H3Event): Promise<Decision> {
  const coreUrl = useRuntimeConfig(event).coreUrl as string;
  // Sans cœur (données simulées) il n'y a personne à qui demander : la boucle locale seule est servie.
  guard ??= createGuard(coreUrl || "http://127.0.0.1:1");
  // L'adresse du socket, jamais un en-tête du client.
  return guard.check(event.node.req.socket.remoteAddress, event.node.req.headers.host);
}

