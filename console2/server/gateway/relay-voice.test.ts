import { test } from "node:test";
import assert from "node:assert/strict";
import { relayVoice, VOICE_MAX_BYTES } from "./relay-voice.ts";

type Call = { url: string; init: RequestInit };
const spy = (answer: () => Response = () => new Response(JSON.stringify({ text: "bonjour" }), { headers: { "content-type": "application/json" } })) => {
  const calls: Call[] = [];
  const doFetch = (async (url: string, init: RequestInit) => { calls.push({ url, init }); return answer(); }) as unknown as typeof fetch;
  return { calls, doFetch };
};

test("sans cœur (démo), 404 : rien n'est simulé, aucun appel", async () => {
  const { calls, doFetch } = spy();
  assert.equal((await relayVoice("", "speak", {}, doFetch)).status, 404);
  assert.equal(calls.length, 0);
});

test("la dictée : l'audio en octets, ?partial=1&from relayés, le login et l'adresse du navigateur transmis", async () => {
  const { calls, doFetch } = spy();
  const r = await relayVoice("http://127.0.0.1:8910/", "transcribe", { query: { partial: "1", from: "2.5" }, body: new Uint8Array([1, 2]), clientIp: "192.168.1.9", session: "abc" }, doFetch);
  assert.equal(r.status, 200);
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/voice/transcribe?partial=1&from=2.5");
  const h = calls[0]!.init.headers as Record<string, string>;
  assert.deepEqual([h["content-type"], h["x-guildery-client-ip"], h["x-guildery-session"]], ["application/octet-stream", "192.168.1.9", "abc"]);
});

test("une requête douteuse est refusée avant tout appel", async () => {
  const { calls, doFetch } = spy();
  for (const query of [{ partial: "0" }, { partial: "1", from: "../x" }, { partial: "1", from: "1e9" }, { partial: "1", from: ["1"] }]) assert.equal((await relayVoice("http://x", "transcribe", { query, body: new Uint8Array(1) }, doFetch)).status, 400, JSON.stringify(query));
  assert.equal((await relayVoice("http://x", "transcribe", { body: new Uint8Array(VOICE_MAX_BYTES + 1) }, doFetch)).status, 413);
  assert.equal((await relayVoice("http://x", "speak", { body: "x".repeat(4001) }, doFetch)).status, 413);
  assert.equal(calls.length, 0);
});

test("la lecture et le réveil : JSON en corps, statut et flux du cœur tels quels, 204 sans corps", async () => {
  const wav = spy(() => new Response(new Uint8Array([82, 73, 70, 70]), { headers: { "content-type": "audio/wav" } }));
  const r = await relayVoice("http://x", "speak", { body: '{"sample":true}' }, wav.doFetch);
  assert.ok("body" in r && r.status === 200 && r.contentType === "audio/wav" && r.body !== null);
  assert.equal((wav.calls[0]!.init.headers as Record<string, string>)["content-type"], "application/json");
  const warm = await relayVoice("http://x", "warm", { body: "{}" }, spy(() => new Response(null, { status: 204 })).doFetch);
  assert.ok("body" in warm && warm.status === 204 && warm.body === null);
  const refused = await relayVoice("http://x", "speak", { body: "{}" }, spy(() => new Response('{"error":"voix inconnue : x"}', { status: 400, headers: { "content-type": "application/json" } })).doFetch);
  assert.ok("body" in refused && refused.status === 400);
});

test("l'installation : JSON en corps, vers /api/voice/setup", async () => {
  const { calls, doFetch } = spy(() => new Response('{"ok":true}', { status: 202, headers: { "content-type": "application/json" } }));
  const r = await relayVoice("http://x", "setup", { body: "{}", session: "abc" }, doFetch);
  assert.ok("body" in r && r.status === 202);
  assert.equal(calls[0]!.url, "http://x/api/voice/setup");
});

test("couper et rallumer : {enabled} en JSON vers /api/voice/state, le 409 du cœur revient tel quel", async () => {
  const { calls, doFetch } = spy(() => new Response('{"ok":true,"enabled":false}', { headers: { "content-type": "application/json" } }));
  const r = await relayVoice("http://x/", "state", { body: '{"enabled":false}', session: "abc" }, doFetch);
  assert.ok("body" in r && r.status === 200);
  assert.equal(calls[0]!.url, "http://x/api/voice/state");
  assert.equal(calls[0]!.init.method, "POST");
  assert.equal(calls[0]!.init.body, '{"enabled":false}');
  assert.equal((calls[0]!.init.headers as Record<string, string>)["content-type"], "application/json");
  const already = spy(() => new Response('{"error":"la voix est déjà coupée"}', { status: 409, headers: { "content-type": "application/json" } }));
  const refused = await relayVoice("http://x", "state", { body: '{"enabled":false}' }, already.doFetch);
  assert.ok("body" in refused && refused.status === 409 && refused.contentType === "application/json");
  const none = spy();
  assert.equal((await relayVoice("", "state", { body: "{}" }, none.doFetch)).status, 404);
  assert.equal((await relayVoice("http://x", "state", { body: "x".repeat(4001) }, none.doFetch)).status, 413);
  assert.equal(none.calls.length, 0);
});

test("désinstaller : un POST JSON vers /api/voice/remove, le 409 du cœur revient tel quel", async () => {
  const { calls, doFetch } = spy(() => new Response('{"ok":true,"removed":["venv"]}', { headers: { "content-type": "application/json" } }));
  const r = await relayVoice("http://x/", "remove", { body: "{}", session: "abc" }, doFetch);
  assert.ok("body" in r && r.status === 200);
  assert.equal(calls[0]!.url, "http://x/api/voice/remove");
  assert.equal(calls[0]!.init.method, "POST");
  assert.equal((calls[0]!.init.headers as Record<string, string>)["content-type"], "application/json");
  const busy = spy(() => new Response('{"error":"l\'installation est en cours"}', { status: 409, headers: { "content-type": "application/json" } }));
  const refused = await relayVoice("http://x", "remove", { body: "{}" }, busy.doFetch);
  assert.ok("body" in refused && refused.status === 409);
  assert.equal((await relayVoice("", "remove", { body: "{}" }, spy().doFetch)).status, 404);
});

test("un cœur muet : 502", async () => {
  const down = (async () => { throw new Error("ECONNREFUSED"); }) as unknown as typeof fetch;
  const r = await relayVoice("http://x", "speak", { body: "{}" }, down);
  assert.equal(r.status, 502);
});
