// Le contrôle d'accès de la console : toute requête hors boucle locale (page, /api/*, flux) est soumise à la passerelle, qui applique les
// règles de la v1 (LAN, appareils autorisés hors coupure REMOTE_HOLD, noms d'hôte admis : `/api/access`). Logique pure (sans Nitro), testée.
// - L'IP est celle du SOCKET (jamais un en-tête X-Forwarded-* : la console est directe, sans proxy) ; le Host est celui de la requête.
// - Le cookie de session (guildery_console2) part à la passerelle dans X-Guildery-Session ; elle répond `login: ok|required` (l'allow ne dit rien
//   du login : c'est à l'appelant de rediriger / refuser). Une réponse sans `login` vaut `required` (fail closed).
// - Décision gardée quelques secondes (par IP, Host et empreinte du cookie : jamais le cookie en clair dans la clé) : la passerelle n'est pas interrogée à chaque fichier de la page.
// - Passerelle injoignable ou réponse illisible : REFUS (fail closed), sauf pour la boucle locale (la console de cette machine).
export type Decision = { allow: true; login: "ok" | "required" } | { allow: false; status: number; message: string };
import { createHash } from "node:crypto";

export type GuardOptions = { fetch?: typeof fetch; ttlMs?: number; failTtlMs?: number; timeoutMs?: number; now?: () => number };

const LOOPBACK = /^(127\.\d+\.\d+\.\d+|::1|::ffff:127\.\d+\.\d+\.\d+)$/;
export const isLoopback = (ip: string | undefined) => !!ip && LOOPBACK.test(ip);

export function createGuard(coreUrl: string, options: GuardOptions = {}) {
  const doFetch = options.fetch ?? fetch;
  const now = options.now ?? Date.now;
  const ttl = options.ttlMs ?? 5000;
  const failTtl = options.failTtlMs ?? 1000;
  const cache = new Map<string, { until: number; decision: Decision }>();
  const base = coreUrl.replace(/\/+$/, "");

  async function ask(ip: string, host: string, session: string | undefined): Promise<{ decision: Decision; ttl: number }> {
    try {
      const url = `${base}/api/access?ip=${encodeURIComponent(ip)}&host=${encodeURIComponent(host)}`;
      const response = await doFetch(url, { headers: { accept: "application/json", ...(session ? { "x-guildery-session": session } : {}) }, signal: AbortSignal.timeout(options.timeoutMs ?? 2000) });
      const body = (await response.json().catch(() => undefined)) as { allow?: unknown; login?: unknown; status?: unknown; message?: unknown } | undefined;
      if (body && body.allow === true) return { decision: { allow: true, login: body.login === "ok" ? "ok" : "required" }, ttl };
      if (body && body.allow === false) return { decision: { allow: false, status: 403, message: typeof body.message === "string" ? body.message : "Accès refusé." }, ttl };
    } catch { /* injoignable : refus ci-dessous */ }
    return { decision: { allow: false, status: 403, message: "Accès refusé : le cœur ne répond pas, la console ne peut pas vérifier ton appareil." }, ttl: failTtl };
  }

  return {
    async check(ip: string | undefined, host: string | undefined, session?: string): Promise<Decision> {
      const key = `${ip ?? ""}|${(host ?? "").toLowerCase()}|${session ? createHash("sha256").update(session).digest("hex").slice(0, 16) : ""}`;
      const hit = cache.get(key);
      if (hit && hit.until > now()) return hit.decision;
      const { decision, ttl: keep } = await ask(ip ?? "", host ?? "", session || undefined);
      // La boucle locale n'est refusée que par une décision explicite de la passerelle (nom d'hôte) : une panne ne la coupe pas.
      const final: Decision = !decision.allow && isLoopback(ip) && keep === failTtl ? { allow: true, login: "ok" } : decision;
      cache.set(key, { until: now() + keep, decision: final });
      if (cache.size > 500) for (const [k, v] of cache) if (v.until <= now()) cache.delete(k);
      return final;
    },
  };
}

export const refusalPage = (message: string) => `<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Accès refusé</title><body style="font:16px system-ui;max-width:34rem;margin:4rem auto;padding:0 1rem"><h1>Accès refusé</h1><p>${message.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!)}</p><p style="color:#666">Console Guildery v2 : l'accès depuis le réseau est filtré par appareil, comme la console v1.</p></body></html>`;
