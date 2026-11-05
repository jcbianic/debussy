import { test } from "node:test";
import assert from "node:assert/strict";
import { MESSAGE_MAX_BYTES, relayIncidents, relaySupervision, relaySupervisionMessage, relaySupervisorDetail } from "./relay-supervision.ts";

type Call = { url: string; init?: RequestInit };
const spy = (answer: () => Response = () => new Response(JSON.stringify({ at: "x" }))) => {
  const calls: Call[] = [];
  const doFetch = (async (url: string, init?: RequestInit) => { calls.push({ url, init }); return answer(); }) as unknown as typeof fetch;
  return { calls, doFetch };
};
const down = (async () => { throw Object.assign(new Error("refus"), { cause: { code: "ECONNREFUSED" } }); }) as unknown as typeof fetch;

test("sans cœur (démo), 404 partout : aucun appel, rien n'est simulé", async () => {
  const { calls, doFetch } = spy();
  assert.equal((await relaySupervision("", doFetch)).status, 404);
  assert.equal((await relayIncidents("", {}, doFetch)).status, 404);
  assert.equal((await relaySupervisionMessage("", { body: "{}" }, doFetch)).status, 404);
  assert.equal(calls.length, 0);
});

test("la supervision relayée telle quelle ; un cœur qui ne la sert pas : 404 ; un cœur muet : 502", async () => {
  const { calls, doFetch } = spy();
  assert.deepEqual(await relaySupervision("http://127.0.0.1:8910/", doFetch), { status: 200, body: { at: "x" } });
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/supervision");
  assert.equal((await relaySupervision("http://x", spy(() => new Response("", { status: 404 })).doFetch)).status, 404);
  assert.equal((await relaySupervision("http://x", down)).status, 502);
});

test("le détail d'un superviseur : son id seul part au cœur, un id invalide est refusé avant ; sans cœur 404", async () => {
  const { calls, doFetch } = spy();
  await relaySupervisorDetail("http://x", "tm-self-1", doFetch);
  assert.equal(calls[0]!.url, "http://x/api/supervision/instances/tm-self-1");
  assert.equal((await relaySupervisorDetail("http://x", "../state", doFetch)).status, 400);
  assert.equal(calls.length, 1);
  assert.equal((await relaySupervisorDetail("", "tm-self-1", doFetch)).status, 404);
  assert.equal((await relaySupervisorDetail("http://x", "tm-self-9", spy(() => new Response("", { status: 404 })).doFetch)).status, 404);
});

test("les incidents : instance (la garde d'un task-master, SUP-16) passe aussi", async () => {
  const { calls, doFetch } = spy();
  await relayIncidents("http://x", { instance: "tm-self-1", days: "90" }, doFetch);
  assert.equal(calls[0]!.url, "http://x/api/incidents?days=90&instance=tm-self-1");
});

test("les incidents : seuls days, cause, card et board passent ; un refus 400 du cœur garde son message ; muet : 502", async () => {
  const { calls, doFetch } = spy();
  await relayIncidents("http://x", { days: "30", cause: "run-silent", card: "2026-11-05-a1", board: "self", evil: "1" }, doFetch);
  assert.equal(calls[0]!.url, "http://x/api/incidents?days=30&cause=run-silent&card=2026-11-05-a1&board=self");
  await relayIncidents("http://x", { days: undefined, cause: ["a", "b"] as unknown as string }, doFetch);
  assert.equal(calls[1]!.url, "http://x/api/incidents");
  const refused = await relayIncidents("http://x", { days: "0" }, spy(() => new Response(JSON.stringify({ ok: false, error: { code: "invalid", message: "days : entier entre 1 et 90", field: "days" } }), { status: 400 })).doFetch);
  assert.deepEqual(refused, { status: 400, message: "days : entier entre 1 et 90" });
  assert.equal((await relayIncidents("http://x", {}, spy(() => new Response("", { status: 404 })).doFetch)).status, 404);
  assert.equal((await relayIncidents("http://x", {}, down)).status, 502);
});

test("le message : relayé tel quel en POST avec le login et l'adresse du navigateur ; le reçu du cœur revient, un refus aussi", async () => {
  const { calls, doFetch } = spy(() => new Response('{"ok":true,"to":"tm-self-1"}', { status: 200 }));
  const r = await relaySupervisionMessage("http://127.0.0.1:8910/", { body: '{"to":"tm-self-1","text":"x"}', clientIp: "192.168.1.9", session: "abc" }, doFetch);
  assert.deepEqual(r, { status: 200, body: '{"ok":true,"to":"tm-self-1"}' });
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/supervision/message");
  assert.equal(calls[0]!.init!.method, "POST");
  assert.equal(calls[0]!.init!.body, '{"to":"tm-self-1","text":"x"}');
  const h = calls[0]!.init!.headers as Record<string, string>;
  assert.deepEqual([h["content-type"], h["x-guildery-client-ip"], h["x-guildery-session"]], ["application/json", "192.168.1.9", "abc"]);
  const receipt = '{"ok":false,"error":{"code":"conflict","message":"auto-amélioration en pause (operating/NO_IMPROVE) : aucun message"}}';
  assert.deepEqual(await relaySupervisionMessage("http://x", { body: "{}" }, spy(() => new Response(receipt, { status: 409 })).doFetch), { status: 409, body: receipt });
});

test("le message : un corps trop grand refusé avant tout appel ; un cœur muet : 502", async () => {
  const { calls, doFetch } = spy();
  assert.equal((await relaySupervisionMessage("http://x", { body: "x".repeat(MESSAGE_MAX_BYTES + 1) }, doFetch)).status, 413);
  assert.equal(calls.length, 0);
  assert.equal((await relaySupervisionMessage("http://x", { body: "{}" }, down)).status, 502);
});
