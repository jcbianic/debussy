import { test } from "node:test";
import assert from "node:assert/strict";
import { relayHostHistory } from "./relay-host-history.ts";

const answer = (status: number, body: unknown = {}): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;
const spy = (urls: string[]): typeof fetch => (async (u: string) => { urls.push(u); return new Response(JSON.stringify({ period: "7d", points: [] })); }) as unknown as typeof fetch;

test("sans cœur (démo), 404 : rien n'est simulé", async () => {
  assert.equal((await relayHostHistory("", "24h")).status, 404);
});

test("l'historique est relayé tel quel, depuis /api/host/history?period=", async () => {
  const urls: string[] = [];
  assert.deepEqual(await relayHostHistory("http://127.0.0.1:8911/", "7d", spy(urls)), { status: 200, body: { period: "7d", points: [] } });
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/host/history?period=7d"]);
});

test("une période inconnue : 400, le cœur n'est pas appelé", async () => {
  const urls: string[] = [];
  assert.equal((await relayHostHistory("http://x", "1y", spy(urls))).status, 400);
  assert.deepEqual(urls, []);
});

test("un cœur qui ne le sert pas : 404 ; une panne : 502", async () => {
  assert.equal((await relayHostHistory("http://x", "24h", answer(404))).status, 404);
  assert.equal((await relayHostHistory("http://x", "24h", answer(500))).status, 502);
});
