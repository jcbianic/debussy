import { test } from "node:test";
import assert from "node:assert/strict";
import { relayMail, relayMailThread } from "./relay-mail.ts";

const answer = (status: number, body: unknown = {}): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test("sans cœur (démo), 404 : rien n'est simulé", async () => {
  assert.equal((await relayMail("")).status, 404);
  assert.equal((await relayMailThread("", "dept-tech-20261001-101500")).status, 404);
});

test("le courrier et un fil sont relayés tels quels, l'identifiant encodé", async () => {
  const urls: string[] = [];
  const spy = (async (u: string) => { urls.push(u); return new Response(JSON.stringify({ ok: 1 })); }) as unknown as typeof fetch;
  assert.deepEqual(await relayMail("http://127.0.0.1:8911/", spy), { status: 200, body: { ok: 1 } });
  assert.equal((await relayMailThread("http://127.0.0.1:8911", "ask-13bd15dea3-20261031-122027", spy)).status, 200);
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/mail", "http://127.0.0.1:8911/api/mail/thread/ask-13bd15dea3-20261031-122027"]);
});

test("404 du cœur, panne en 502, identifiant douteux en 400 sans appel", async () => {
  assert.equal((await relayMail("http://x", answer(404))).status, 404);
  assert.equal((await relayMail("http://x", answer(500))).status, 502);
  let called = false;
  const never = (async () => { called = true; return new Response("{}"); }) as typeof fetch;
  for (const id of ["../etc/passwd", "x", "Dept-a", "a/b-cd"]) assert.equal((await relayMailThread("http://x", id, never)).status, 400);
  assert.equal(called, false);
});
