// Le garde CSRF de la console : les règles de la console v1 (bin/console, same_origin et do_POST), reprises à l'identique.
//  - tout POST (et toute autre méthode qui écrit) : l'Origin, exigée, vaut SCHEME://<Host> ;
//  - POST de l'API (/api/*) : en plus l'en-tête X-Guildery: 1 (un en-tête propre force un préalable CORS que nous n'accordons jamais),
//    et un corps JSON seulement (un <form> ne sait envoyer que urlencoded, multipart ou text/plain).
// Pur : aucune lecture du corps (le garde passe avant), aucune E/S.
export type CsrfInput = {
  method: string;
  path: string;
  origin?: string;
  host?: string;
  contentType?: string;
  marker?: string;
  scheme?: "http" | "https";
};
export type CsrfDecision = { ok: true } | { ok: false; status: 403 | 415; message: string };

export const CSRF_HEADER = "x-guildery";
export const CSRF_MARKER = "1";
export const CSRF_REFUSAL = "cross-site request refused";

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

// L'Origin est cette console sous le Host admis (comparaison insensible à la casse, comme la v1).
export function sameOrigin(origin: string | undefined, host: string | undefined, scheme: "http" | "https" = "http"): boolean {
  if (!host) return false;   // sans Host il n'y a pas de console à qui comparer
  return (origin ?? "").toLowerCase() === `${scheme}://${(host ?? "").toLowerCase()}`;
}

export function csrfCheck(input: CsrfInput): CsrfDecision {
  if (SAFE.has(input.method.toUpperCase())) return { ok: true };
  if (!sameOrigin(input.origin, input.host, input.scheme)) return { ok: false, status: 403, message: CSRF_REFUSAL };
  if (input.path === "/api" || input.path.startsWith("/api/")) {
    if (input.marker !== CSRF_MARKER) return { ok: false, status: 403, message: CSRF_REFUSAL };
    if (!/^application\/json\s*(;|$)/i.test(input.contentType ?? "")) return { ok: false, status: 415, message: "application/json seulement" };
  }
  return { ok: true };
}
