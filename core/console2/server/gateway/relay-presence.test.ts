import { test } from "node:test";
import assert from "node:assert/strict";
import { PRESENCE_MAX, relayPresence } from "./relay-presence.ts";

type Call = { url: string; init: RequestInit };
const spy = (answer: () => Response = () => new Response(null, { status: 204 })) => {
  const calls: Call[] = [];
  const doFetch = (async (url: string, init: RequestInit) => { calls.push({ url, init }); return answer(); }) as unknown as typeof fetch;
  return { calls, doFetch };
};

test("sans cœur (démo), 404 : aucun appel, rien n'est gardé", async () => {
  const { calls, doFetch } = spy();
  assert.equal((await relayPresence("", { body: '{"route":"index","active":true}' }, doFetch)).status, 404);
  assert.equal(calls.length, 0);
});

test("le battement relayé tel quel vers /api/presence, avec le login et l'adresse du navigateur ; 204 du cœur", async () => {
  const { calls, doFetch } = spy();
  const r = await relayPresence("http://127.0.0.1:8910/", { body: '{"route":"board-kind","active":true}', clientIp: "192.168.1.9", session: "abc" }, doFetch);
  assert.equal(r.status, 204);
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/presence");
  assert.equal(calls[0]!.init.body, '{"route":"board-kind","active":true}');
  const h = calls[0]!.init.headers as Record<string, string>;
  assert.deepEqual([h["content-type"], h["x-guildery-client-ip"], h["x-guildery-session"]], ["application/json", "192.168.1.9", "abc"]);
});

test("un corps trop grand est refusé avant tout appel ; un refus du cœur revient tel quel ; un cœur muet : 502", async () => {
  const { calls, doFetch } = spy();
  assert.equal((await relayPresence("http://x", { body: "x".repeat(PRESENCE_MAX + 1) }, doFetch)).status, 413);
  assert.equal(calls.length, 0);
  const refused = await relayPresence("http://x", { body: "{}" }, spy(() => new Response('{"ok":false,"error":{"code":"invalid","message":"non"}}', { status: 400 })).doFetch);
  assert.ok("body" in refused && refused.status === 400 && refused.body.includes("invalid"));
  const down = (async () => { throw new Error("ECONNREFUSED"); }) as unknown as typeof fetch;
  assert.equal((await relayPresence("http://x", { body: "{}" }, down)).status, 502);
});
