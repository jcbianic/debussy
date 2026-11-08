import { test } from "node:test";
import assert from "node:assert/strict";
import { relayExtensions } from "./relay-extensions.ts";

const answer = (status: number, body: unknown = {}): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test("sans cœur (démo), 404 : rien n'est simulé", async () => {
  assert.equal((await relayExtensions("")).status, 404);
});

test("les extensions sont relayées telles quelles, depuis /api/extensions", async () => {
  const urls: string[] = [];
  const spy = (async (u: string) => { urls.push(u); return new Response(JSON.stringify({ rev: "a" })); }) as unknown as typeof fetch;
  assert.deepEqual(await relayExtensions("http://127.0.0.1:8911/", spy), { status: 200, body: { rev: "a" } });
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/extensions"]);
});

test("un cœur qui ne les sert pas : 404 ; une panne : 502", async () => {
  assert.equal((await relayExtensions("http://x", answer(404))).status, 404);
  assert.equal((await relayExtensions("http://x", answer(500))).status, 502);
});
