// Les sessions Debussy (ADR 0013 : `tell`, `get`, `list`, `stop`) relayées par le BFF vers la passerelle (`/api/debussy/sessions*`) : logique
// pure, sans Nitro. Isolé du reste de la console : ni le contrat vendu, ni le seam `ConsoleGateway`, une URL du cœur seulement.
// Le BFF ne décide rien : il borne ce qu'il transmet (nom, filtres, taille du corps, JSON objet), puis rend le statut et le corps du cœur
// tels quels (un refus 403 {cause, reason}, un 409, un 404 « inconnue » arrivent à la page sans être réécrits). Le login et l'adresse du
// navigateur suivent, comme pour une commande : la passerelle en dérive l'expéditeur (`director`). Sans cœur (démo), 404 : rien n'est simulé.
import { CLIENT_IP_HEADER, SESSION_HEADER } from "./http-gateway.ts";

export const DEBUSSY_BASE = "/api/debussy/sessions";
export const NO_DEBUSSY = "Cette console n'a pas de sessions réelles (données simulées)";
// Un nom, un uuid, un préfixe de 4 caractères ou plus, un id de run : la passerelle résout, le BFF ne refuse que l'illisible.
export const DEBUSSY_NAME = /^[A-Za-z0-9][A-Za-z0-9_.:@-]{0,127}$/;
export const DEBUSSY_BODY_MAX = 256 * 1024;   // un prompt peut être long ; au-delà, 413 avant tout appel
export const DEBUSSY_LIST_FILTERS = ["status", "role", "kind", "requester", "context", "cwd"] as const;
export const DEBUSSY_MAX_LIMIT = 1000;
export const DEBUSSY_MAX_STEPS = 500;

export type DebussyRequest = { clientIp?: string; session?: string };
export type DebussyRelay = { status: number; body: string } | { status: 400 | 404 | 413 | 502; message: string };

const bad = (message: string): DebussyRelay => ({ status: 400, message });
const intIn = (raw: unknown, max: number): number | undefined => {
  const s = Array.isArray(raw) ? raw[0] : raw;
  if (typeof s !== "string" && typeof s !== "number") return undefined;
  const t = String(s);
  if (!/^\d{1,6}$/.test(t)) return undefined;
  const n = Number(t);
  return n <= max ? n : undefined;
};

// La requête de liste : `all=1` (toutes les sessions), les filtres connus (texte, 200 caractères au plus), `limit` (1..1000). Le reste est ignoré.
export function debussyListQuery(query: Record<string, unknown>): URLSearchParams | string {
  const out = new URLSearchParams();
  const all = Array.isArray(query.all) ? query.all[0] : query.all;
  if (all !== undefined && all !== "" && all !== "0" && all !== "false") {
    if (all !== "1" && all !== "true" && all !== true) return "all : 1 ou absent";
    out.set("all", "1");
  }
  for (const key of DEBUSSY_LIST_FILTERS) {
    const raw = Array.isArray(query[key]) ? (query[key] as unknown[])[0] : query[key];
    if (raw === undefined || raw === "") continue;
    if (typeof raw !== "string" || raw.length > 200 || /[\u0000-\u001f]/.test(raw)) return `${key} illisible`;
    out.set(key, raw);
  }
  if (query.limit !== undefined && query.limit !== "") {
    const n = intIn(query.limit, DEBUSSY_MAX_LIMIT);
    if (n === undefined || n < 1) return `limit : entier entre 1 et ${DEBUSSY_MAX_LIMIT}`;
    out.set("limit", String(n));
  }
  return out;
}

// Un corps d'écriture : du JSON, un objet, pas plus de DEBUSSY_BODY_MAX octets. Un corps vide vaut `{}` (stop sans raison).
export function debussyBody(raw: string | undefined): { body: string } | { status: 400 | 413; message: string } {
  const text = raw ?? "";
  if (new TextEncoder().encode(text).length > DEBUSSY_BODY_MAX) return { status: 413, message: "requête trop grande" };
  if (!text.trim()) return { body: "{}" };
  let parsed: unknown;
  try { parsed = JSON.parse(text); } catch { return { status: 400, message: "corps JSON illisible" }; }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return { status: 400, message: "le corps doit être un objet JSON" };
  return { body: text };
}

async function call(coreUrl: string, path: string, method: "GET" | "POST", request: DebussyRequest, doFetch: typeof fetch, body?: string): Promise<DebussyRelay> {
  const headers: Record<string, string> = { accept: "application/json" };
  if (method === "POST") headers["content-type"] = "application/json";
  if (request.clientIp) headers[CLIENT_IP_HEADER] = request.clientIp;
  if (request.session) headers[SESSION_HEADER] = request.session;
  try {
    const response = await doFetch(`${coreUrl.replace(/\/+$/, "")}${path}`, { method, headers, body, redirect: "error" });
    return { status: response.status, body: response.status === 204 ? "" : await response.text() };
  } catch (error) {
    const e = error as Error & { cause?: { code?: string } };
    return { status: 502, message: `Le cœur ne répond pas : ${e.message}${e.cause?.code ? ` (${e.cause.code})` : ""}` };
  }
}

const sessionPath = (name: string, tail = "") => `${DEBUSSY_BASE}/${encodeURIComponent(name)}${tail}`;

export function relayDebussyList(coreUrl: string, query: Record<string, unknown> = {}, request: DebussyRequest = {}, doFetch: typeof fetch = fetch): Promise<DebussyRelay> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: NO_DEBUSSY });
  const q = debussyListQuery(query);
  if (typeof q === "string") return Promise.resolve(bad(q));
  return call(coreUrl, `${DEBUSSY_BASE}${q.size ? `?${q}` : ""}`, "GET", request, doFetch);
}

export function relayDebussyGet(coreUrl: string, name: string, steps: unknown, request: DebussyRequest = {}, doFetch: typeof fetch = fetch): Promise<DebussyRelay> {
  if (!DEBUSSY_NAME.test(name)) return Promise.resolve(bad("Nom de session invalide"));
  let tail = "";
  if (steps !== undefined && steps !== "") {
    const n = intIn(steps, DEBUSSY_MAX_STEPS);
    if (n === undefined) return Promise.resolve(bad(`steps : entier entre 0 et ${DEBUSSY_MAX_STEPS}`));
    tail = `?steps=${n}`;
  }
  if (!coreUrl) return Promise.resolve({ status: 404, message: NO_DEBUSSY });
  return call(coreUrl, sessionPath(name, tail), "GET", request, doFetch);
}

export function relayDebussyCreate(coreUrl: string, raw: string | undefined, request: DebussyRequest = {}, doFetch: typeof fetch = fetch): Promise<DebussyRelay> {
  if (!coreUrl) return Promise.resolve({ status: 404, message: NO_DEBUSSY });
  const b = debussyBody(raw);
  if ("message" in b) return Promise.resolve(b);
  return call(coreUrl, DEBUSSY_BASE, "POST", request, doFetch, b.body);
}

function write(verb: "message" | "stop") {
  return (coreUrl: string, name: string, raw: string | undefined, request: DebussyRequest = {}, doFetch: typeof fetch = fetch): Promise<DebussyRelay> => {
    if (!DEBUSSY_NAME.test(name)) return Promise.resolve(bad("Nom de session invalide"));
    if (!coreUrl) return Promise.resolve({ status: 404, message: NO_DEBUSSY });
    const b = debussyBody(raw);
    if ("message" in b) return Promise.resolve(b);
    return call(coreUrl, sessionPath(name, `/${verb}`), "POST", request, doFetch, b.body);
  };
}

export const relayDebussyMessage = write("message");
export const relayDebussyStop = write("stop");
