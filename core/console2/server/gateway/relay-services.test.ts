import { test } from "node:test";
import assert from "node:assert/strict";
import { relayServices } from "./relay-services.ts";

const answer = (status: number, body: unknown = {}): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test("sans cœur (démo), 404 : rien n'est simulé", async () => {
  assert.equal((await relayServices("", "abc1234")).status, 404);
});

test("la vue est relayée telle quelle, depuis /api/services, avec le commit du build de la console", async () => {
  const urls: string[] = [];
  const spy = (async (u: string) => { urls.push(u); return new Response(JSON.stringify({ remote: { source: "none" } })); }) as unknown as typeof fetch;
  assert.deepEqual(await relayServices("http://127.0.0.1:8911/", "abc1234", spy), { status: 200, body: { remote: { source: "none" } } });
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/services?console=abc1234"]);
});

test("un build qui n'est pas un commit (dev, ou n'importe quoi) n'est pas transmis", async () => {
  const urls: string[] = [];
  const spy = (async (u: string) => { urls.push(u); return new Response("{}"); }) as unknown as typeof fetch;
  for (const build of ["dev", "", undefined, "abc1234&x=1", "../etc"]) await relayServices("http://x", build, spy);
  assert.deepEqual(urls, Array(5).fill("http://x/api/services"));
});

test("un cœur qui ne la sert pas : 404 ; une panne : 502", async () => {
  assert.equal((await relayServices("http://x", undefined, answer(404))).status, 404);
  assert.equal((await relayServices("http://x", undefined, answer(500))).status, 502);
});
