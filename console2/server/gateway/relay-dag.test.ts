import { test } from "node:test";
import assert from "node:assert/strict";
import { relayAgentThread, relayCardDag } from "./relay-dag.ts";

const answer = (status: number, body: unknown = {}): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test("tâche invalide : 400 sans appel", async () => {
  let called = false;
  const never = (async () => { called = true; return new Response("{}"); }) as typeof fetch;
  for (const t of ["", "../etc", "a/b", "a b", "x".repeat(65)]) assert.equal((await relayCardDag("http://x", t, never)).status, 400);
  assert.equal(called, false);
});

test("sans cœur (démo), 404 : rien n'est simulé", async () => {
  assert.equal((await relayCardDag("", "2026-11-05-d3")).status, 404);
});

test("le DAG est relayé tel quel, la tâche encodée", async () => {
  const urls: string[] = [];
  const spy = (async (u: string) => { urls.push(u); return new Response(JSON.stringify({ task: "2026-11-05-d3" })); }) as unknown as typeof fetch;
  assert.deepEqual(await relayCardDag("http://127.0.0.1:8911/", "2026-11-05-d3", spy), { status: 200, body: { task: "2026-11-05-d3" } });
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/card/2026-11-05-d3/dag"]);
});

test("404 du cœur relayé, panne en 502", async () => {
  assert.equal((await relayCardDag("http://x", "d3", answer(404))).status, 404);
  assert.equal((await relayCardDag("http://x", "d3", answer(500))).status, 502);
});

test("fil d'un agent : tâche ou agent invalide, 400 sans appel", async () => {
  let called = false;
  const never = (async () => { called = true; return new Response("{}"); }) as typeof fetch;
  for (const bad of ["", "../etc", "a/b", "a b", "x".repeat(65)]) {
    assert.equal((await relayAgentThread("http://x", bad, "a1", never)).status, 400);
    assert.equal((await relayAgentThread("http://x", "d3", bad, never)).status, 400);
  }
  assert.equal(called, false);
});

test("fil d'un agent : sans cœur (démo), 404", async () => {
  assert.equal((await relayAgentThread("", "2026-11-05-d3", "a1")).status, 404);
});

test("fil d'un agent : relayé tel quel, les deux identifiants encodés dans l'URL", async () => {
  const urls: string[] = [];
  const body = { live: true, steps: [{ at: "2026-11-05T10:00:00Z", kind: "tool", text: "Read x" }] };
  const spy = (async (u: string) => { urls.push(u); return new Response(JSON.stringify(body)); }) as unknown as typeof fetch;
  assert.deepEqual(await relayAgentThread("http://127.0.0.1:8911/", "2026-11-05-d3", "a1", spy), { status: 200, body });
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/card/2026-11-05-d3/agent/a1/thread"]);
});

test("fil d'un agent : 404 du cœur relayé, panne en 502", async () => {
  assert.equal((await relayAgentThread("http://x", "d3", "a1", answer(404))).status, 404);
  assert.equal((await relayAgentThread("http://x", "d3", "a1", answer(500))).status, 502);
});
