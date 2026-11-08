// Le login de la console v2, côté Nitro (logique pure, testée) : la décision de la garde appliquée à une requête (page -> /login, API -> 401),
// le relais du formulaire vers la passerelle (/api/login, loopback), et les cookies. Mêmes mots et mêmes messages que la console v1.
// Le mot de passe n'est ni journalisé ni gardé ici ; le cookie signé (<user>.<échéance>.<hmac>) est fabriqué par la passerelle, qui le revérifie.
import type { Decision } from "./guard.ts";

export const SESSION_COOKIE = "guildery_console2";
export const LOGIN_PATHS = new Set(["/login", "/logout"]);   // les seules routes servies sans session
export const LOGIN_BODY_LIMIT = 4000;                        // comme la v1
export const LOGIN_REQUIRED = "login required";

export type Gate = { kind: "pass" } | { kind: "redirect"; location: string } | { kind: "refuse"; status: number; message: string; api: boolean };

const isApi = (path: string) => path === "/api" || path.startsWith("/api/");

// Après la garde d'accès : refus d'accès (403) ; sinon, sans session valide, les pages vont au login et l'API (flux compris) reçoit 401.
export function gate(decision: Decision, rawPath: string): Gate {
  const path = rawPath.split("?")[0] ?? "";
  if (!decision.allow) return { kind: "refuse", status: decision.status, message: decision.message, api: isApi(path) };
  if (decision.login === "ok" || LOGIN_PATHS.has(path)) return { kind: "pass" };
  if (isApi(path)) return { kind: "refuse", status: 401, message: LOGIN_REQUIRED, api: true };
  return { kind: "redirect", location: "/login" };
}

const SAFE_VALUE = /^[^\s;,"\\\x00-\x1f\x7f]{1,512}$/;
const attrs = (secure: boolean, maxAge: number) => `HttpOnly; SameSite=Lax; Path=/; Max-Age=${maxAge}${secure ? "; Secure" : ""}`;
export const sessionCookie = (value: string, maxAge: number, secure: boolean) => `${SESSION_COOKIE}=${value}; ${attrs(secure, maxAge)}`;
export const clearedCookie = (secure: boolean) => `${SESSION_COOKIE}=; ${attrs(secure, 0)}`;

export type LoginResult =
  | { status: 303; location: "/"; setCookie: string }
  | { status: number; page: string };   // la page de login avec son message

export type RelayInput = { coreUrl: string; body: string; ip?: string; secure: boolean; fetch?: typeof fetch; timeoutMs?: number };

export async function relayLogin(input: RelayInput): Promise<LoginResult> {
  const form = new URLSearchParams(input.body);
  const user = (form.get("user") ?? "").trim();
  const password = form.get("password") ?? "";
  const fail = (status: number, message: string): LoginResult => ({ status, page: loginPage(message) });
  if (!input.coreUrl) return fail(502, "Le cœur ne répond pas : la connexion est impossible.");
  try {
    const response = await (input.fetch ?? fetch)(`${input.coreUrl.replace(/\/+$/, "")}/api/login`, {
      method: "POST",
      headers: { "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify({ user, password, ip: input.ip ?? "" }),
      signal: AbortSignal.timeout(input.timeoutMs ?? 8000),
    });
    const body = (await response.json().catch(() => undefined)) as { ok?: unknown; cookie?: unknown; maxAge?: unknown; error?: { message?: unknown } } | undefined;
    if (body?.ok === true) {
      const { cookie, maxAge } = body;
      if (typeof cookie === "string" && SAFE_VALUE.test(cookie) && typeof maxAge === "number" && Number.isInteger(maxAge) && maxAge > 0)
        return { status: 303, location: "/", setCookie: sessionCookie(cookie, maxAge, input.secure) };
      return fail(502, "Réponse illisible du cœur : la connexion est impossible.");
    }
    const message = typeof body?.error?.message === "string" ? body.error.message : "";
    if (response.status === 401 || response.status === 409) return fail(response.status, message || "Identifiant ou mot de passe incorrect.");
    // Trop d'essais ratés depuis cette adresse (proposition 2026-11-01-d7) : le message de la passerelle (l'attente), pas « le cœur ne répond pas ».
    if (response.status === 429) return fail(429, message || "Trop d'essais ratés depuis cette adresse : réessaie plus tard.");
  } catch { /* injoignable : ci-dessous */ }
  return fail(502, "Le cœur ne répond pas : la connexion est impossible.");
}

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);

// La page de la v1 (bin/console, login_page), sans logo (il vient de la passerelle, derrière le login). Le message est du texte, échappé.
export function loginPage(error = ""): string {
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1"><title>Guildery · connexion</title>
<style>:root{color-scheme:light;--bg:#f5f4f0;--panel:#fff;--ink:#1c1b19;--muted:#6b6862;--line:#e4e1da;--line2:#d3cfc6;--chip:#ecebe6;
--accent:#3b5bdb;--accent-ink:#2f4bc0;--on-accent:#fff;--bad:#c22b2b;--bad-soft:#fde8e8;--ring:0 0 0 3px rgba(59,91,219,.22);
--shadow:0 2px 4px rgba(28,27,25,.05),0 6px 18px rgba(28,27,25,.08)}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#121211;--panel:#1b1a19;--ink:#edebe7;--muted:#a19d95;
--line:#2f2d2a;--line2:#403d39;--chip:#2a2927;--accent:#8ea5ff;--accent-ink:#a9baff;--on-accent:#0e1430;--bad:#ff8080;--bad-soft:#3b1d1d;
--ring:0 0 0 3px rgba(142,165,255,.32);--shadow:0 6px 20px rgba(0,0,0,.45)}}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;display:grid;place-items:center;padding:16px;background:var(--bg);color:var(--ink);
font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue","Noto Sans",Arial,sans-serif;-webkit-font-smoothing:antialiased}
form{width:min(360px,100%);background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow);padding:28px 24px 24px;display:grid;gap:14px}
h1{margin:0;font-size:18px;font-weight:700;letter-spacing:-.01em}
.sub{margin:-8px 0 4px;color:var(--muted);font-size:13px}
label{display:grid;gap:5px;font-size:12px;font-weight:600;color:var(--muted)}
input{font:inherit;font-size:16px;color:var(--ink);background:var(--panel);border:1px solid var(--line2);border-radius:6px;padding:9px 11px}
input:focus{outline:none;border-color:var(--accent);box-shadow:var(--ring)}
button{font:inherit;font-weight:600;min-height:44px;margin-top:4px;border:0;border-radius:6px;background:var(--accent);color:var(--on-accent);cursor:pointer}
button:hover{background:var(--accent-ink)}button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.err{background:var(--bad-soft);color:var(--bad);font-size:13px;padding:9px 12px;border-radius:8px}</style></head>
<body><form method="post" action="/login"><h1>Guildery</h1>
<p class="sub">Console du Directeur</p>
${error ? `<div class="err" role="alert">${esc(error)}</div>` : ""}
<label>Identifiant<input name="user" autocomplete="username" autocapitalize="none" required></label>
<label>Mot de passe<input name="password" type="password" autocomplete="current-password" required></label>
<button>Se connecter</button></form></body></html>`;
}
