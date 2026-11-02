// Le garde CSRF : les règles de la v1 (Origin = SCHEME://Host sur tout POST, X-Guildery: 1 et JSON sur ceux de l'API).
import assert from "node:assert/strict";
import { test } from "node:test";
import { csrfCheck, sameOrigin } from "./csrf.ts";

const base = { method: "POST", path: "/api/command", host: "nas.local:3150", origin: "http://nas.local:3150", contentType: "application/json", marker: "1" };

test("csrf : le cas nominal passe (Origin de la console, marqueur, JSON)", () => {
  assert.deepEqual(csrfCheck(base), { ok: true });
  assert.deepEqual(csrfCheck({ ...base, contentType: "application/json; charset=utf-8" }), { ok: true });
  assert.deepEqual(csrfCheck({ ...base, origin: "HTTP://NAS.local:3150" }), { ok: true }, "insensible à la casse, comme la v1");
});

test("csrf : le formulaire d'un site tiers (urlencoded, text/plain, multipart) est refusé", () => {
  for (const contentType of ["application/x-www-form-urlencoded", "text/plain", "multipart/form-data; boundary=x", undefined]) {
    const d = csrfCheck({ ...base, origin: "http://evil.example", marker: undefined, contentType });
    assert.equal(d.ok, false);
    assert.equal((d as { status: number }).status, 403);
  }
});

test("csrf : Origin étrangère, absente, ou d'un autre schéma/port -> 403 même avec le marqueur", () => {
  for (const origin of ["http://evil.example", undefined, "", "null", "https://nas.local:3150", "http://nas.local:3151"]) {
    const d = csrfCheck({ ...base, origin });
    assert.equal(d.ok, false, String(origin));
    assert.equal((d as { status: number }).status, 403);
  }
  assert.equal(csrfCheck({ ...base, host: undefined, origin: "http://" }).ok, false, "Host absent : refus");
});

test("csrf : le marqueur X-Guildery: 1 est exigé sur l'API", () => {
  for (const marker of [undefined, "", "0", "true"]) {
    const d = csrfCheck({ ...base, marker });
    assert.equal(d.ok, false);
    assert.equal((d as { status: number }).status, 403);
  }
});

test("csrf : l'API n'accepte que du JSON (415), même avec Origin et marqueur", () => {
  for (const contentType of ["text/plain", "application/x-www-form-urlencoded", "application/jsonx", undefined]) {
    const d = csrfCheck({ ...base, contentType });
    assert.equal(d.ok, false);
    assert.equal((d as { status: number }).status, 415);
  }
});

test("csrf : un POST hors API (/login) demande l'Origin seulement, comme la v1", () => {
  const login = { method: "POST", path: "/login", host: "nas.local:3150", origin: "http://nas.local:3150", contentType: "application/x-www-form-urlencoded" };
  assert.deepEqual(csrfCheck(login), { ok: true });
  assert.equal(csrfCheck({ ...login, origin: "http://evil.example" }).ok, false);
  assert.equal(csrfCheck({ ...login, origin: undefined }).ok, false);
});

test("csrf : les lectures passent sans rien (GET, HEAD, OPTIONS) ; PUT/DELETE/PATCH sont contrôlés comme un POST", () => {
  for (const method of ["GET", "HEAD", "OPTIONS", "get"]) assert.deepEqual(csrfCheck({ method, path: "/api/state" }), { ok: true });
  for (const method of ["PUT", "DELETE", "PATCH"]) assert.equal(csrfCheck({ method, path: "/api/command", host: "h" }).ok, false);
});

test("csrf : le schéma suit le service (https quand Nitro porte un certificat)", () => {
  assert.equal(sameOrigin("https://h:1", "h:1", "https"), true);
  assert.equal(sameOrigin("http://h:1", "h:1", "https"), false);
  assert.equal(csrfCheck({ ...base, scheme: "https" }).ok, false);
});

test("csrf : /apix n'est pas l'API", () => {
  assert.deepEqual(csrfCheck({ method: "POST", path: "/apix", host: "h", origin: "http://h" }), { ok: true });
});

test("csrf : la dictée envoie de l'audio (audio/*), jamais du JSON ni autre chose ; Origin et marqueur restent exigés", () => {
  const voice = { ...base, path: "/api/voice/transcribe", contentType: "audio/webm;codecs=opus" };
  assert.deepEqual(csrfCheck(voice), { ok: true });
  for (const contentType of ["application/json", "text/plain", "multipart/form-data; boundary=x", undefined, "audio/"]) assert.equal(csrfCheck({ ...voice, contentType }).ok, false, String(contentType));
  assert.equal(csrfCheck({ ...voice, marker: undefined }).ok, false);
  assert.equal(csrfCheck({ ...voice, origin: "http://evil.example" }).ok, false);
  assert.equal(csrfCheck({ ...base, path: "/api/voice/speak", contentType: "audio/webm" }).ok, false, "le reste de l'API reste JSON seulement");
});
