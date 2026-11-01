// Le login côté Nitro : la garde appliquée à une requête, le relais du formulaire, les cookies posés et effacés.
import assert from "node:assert/strict";
import { test } from "node:test";
import { clearedCookie, gate, loginPage, relayLogin, sessionCookie } from "./login.ts";

const required = { allow: true, login: "required" } as const;
const ok = { allow: true, login: "ok" } as const;

test("garde : sans session (cookie absent ou invalide), une page va au login, l'API répond 401, le flux ne s'ouvre pas", () => {
  assert.deepEqual(gate(required, "/"), { kind: "redirect", location: "/login" });
  assert.deepEqual(gate(required, "/board/x?y=1"), { kind: "redirect", location: "/login" });
  for (const p of ["/api/state", "/api/command", "/api/stream", "/api/health"])
    assert.deepEqual(gate(required, p), { kind: "refuse", status: 401, message: "login required", api: true }, p);
});

test("garde : session valide -> on passe ; /login et /logout sont les seules routes servies sans session", () => {
  for (const p of ["/", "/api/state", "/api/stream"]) assert.deepEqual(gate(ok, p), { kind: "pass" });
  assert.deepEqual(gate(required, "/login"), { kind: "pass" });
  assert.deepEqual(gate(required, "/logout"), { kind: "pass" });
  assert.equal(gate(required, "/login/../api/state").kind, "redirect");
  assert.equal(gate(required, "/api/login").kind, "refuse", "pas de contournement par un faux chemin public");
});

test("garde : un refus d'accès (403) prime sur le login", () => {
  assert.deepEqual(gate({ allow: false, status: 403, message: "Appareil non autorisé" }, "/"), { kind: "refuse", status: 403, message: "Appareil non autorisé", api: false });
  assert.equal((gate({ allow: false, status: 403, message: "x" }, "/api/state") as { api: boolean }).api, true);
  assert.equal(gate({ allow: false, status: 403, message: "x" }, "/login").kind, "refuse", "même /login est refusé à un appareil inconnu");
});

function core(status: number, body: unknown) {
  const calls: { url: string; init: RequestInit }[] = [];
  const fetch = (async (url: string, init: RequestInit) => { calls.push({ url, init }); return new Response(JSON.stringify(body), { status }); }) as unknown as typeof globalThis.fetch;
  return { fetch, calls };
}
const form = "user=jc&password=p%40ss+word%26";

test("relais : identifiants en JSON vers /api/login (IP du socket, sans Origin), cookie HttpOnly SameSite posé, 303 vers /", async () => {
  const c = core(200, { ok: true, cookie: "jc.1800000000.abcdef", maxAge: 7776000 });
  const r = await relayLogin({ coreUrl: "http://127.0.0.1:8911/", body: form, ip: "192.168.1.42", secure: false, fetch: c.fetch });
  assert.deepEqual(r, { status: 303, location: "/", setCookie: "guildery_console2=jc.1800000000.abcdef; HttpOnly; SameSite=Lax; Path=/; Max-Age=7776000" });
  assert.equal(c.calls[0]!.url, "http://127.0.0.1:8911/api/login");
  const headers = new Headers(c.calls[0]!.init.headers);
  assert.equal(headers.get("content-type"), "application/json");
  assert.equal(headers.get("origin"), null);
  assert.deepEqual(JSON.parse(c.calls[0]!.init.body as string), { user: "jc", password: "p@ss word&", ip: "192.168.1.42" });
});

test("relais : Secure seulement en HTTPS", async () => {
  const c = core(200, { ok: true, cookie: "jc.1.a", maxAge: 60 });
  assert.ok(!(await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: c.fetch }) as { setCookie: string }).setCookie.includes("Secure"));
  assert.ok((await relayLogin({ coreUrl: "http://x", body: form, secure: true, fetch: c.fetch }) as { setCookie: string }).setCookie.endsWith("; Secure"));
  assert.ok(sessionCookie("v", 5, true).endsWith("; Secure") && clearedCookie(true).endsWith("; Secure"));
});

test("relais : mauvais mot de passe -> 401 avec la page de login et le message de la v1, aucun cookie", async () => {
  const c = core(401, { ok: false, error: { code: "invalid", message: "Identifiant ou mot de passe incorrect." } });
  const r = await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: c.fetch });
  assert.equal(r.status, 401);
  assert.ok(!("setCookie" in r));
  assert.match((r as { page: string }).page, /Identifiant ou mot de passe incorrect\./);
});

test("relais : aucun identifiant enregistré -> 409 et le message de la passerelle", async () => {
  const r = await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: core(409, { ok: false, error: { code: "conflict", message: "Aucun identifiant enregistré : lance bin/console passwd." } }).fetch });
  assert.equal(r.status, 409);
  assert.match((r as { page: string }).page, /bin\/console passwd/);
});

test("relais : adresse bloquée (5 logins ratés en 15 min) -> 429 et le message de la passerelle, ni cookie ni « le cœur ne répond pas »", async () => {
  const message = "Trop d'essais ratés depuis cette adresse (5 en 15 min) : réessaie dans 12 min.";
  const r = await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: core(429, { ok: false, error: { code: "invalid", message } }).fetch });
  assert.equal(r.status, 429);
  assert.ok(!("setCookie" in r));
  assert.match((r as { page: string }).page, /réessaie dans 12 min\./);
  assert.doesNotMatch((r as { page: string }).page, /Le cœur ne répond pas/);
  const bare = await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: core(429, {}).fetch });
  assert.equal(bare.status, 429);
  assert.match((bare as { page: string }).page, /Trop d&#39;essais ratés/);
});

test("relais : passerelle absente, en panne, ou cookie douteux -> 502, jamais de cookie posé", async () => {
  const down = (async () => { throw new Error("ECONNREFUSED"); }) as unknown as typeof fetch;
  assert.equal((await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: down })).status, 502);
  assert.equal((await relayLogin({ coreUrl: "", body: form, secure: false })).status, 502);
  for (const cookie of ["a; Domain=evil", "a b", "", 12, "x\r\nSet-Cookie: y=1"])
    assert.equal((await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: core(200, { ok: true, cookie, maxAge: 60 }).fetch })).status, 502, String(cookie));
  assert.equal((await relayLogin({ coreUrl: "http://x", body: form, secure: false, fetch: core(200, { ok: true, cookie: "a.1.b", maxAge: -1 }).fetch })).status, 502);
});

test("déconnexion : le cookie est vidé (Max-Age=0) avec les mêmes attributs ; la page de login échappe le message", () => {
  assert.equal(clearedCookie(false), "guildery_console2=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0");
  assert.ok(!loginPage("<script>x</script>").includes("<script>x"));
  assert.match(loginPage(), /<form method="post" action="\/login">/);
});
