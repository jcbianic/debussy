import { test } from "node:test";
import assert from "node:assert/strict";
import { relayRelease, relayReleases } from "./relay-releases.ts";

const answer = (status: number, body: unknown = {}): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test("sans cœur (démo), 404 : rien n'est simulé", async () => {
  assert.deepEqual(await relayReleases(""), { status: 404, message: "Cette console n'a pas de releases réelles (données simulées)" });
  assert.equal((await relayRelease("", "1.6.0")).status, 404);
});

test("la liste et le détail sont relayés tels quels", async () => {
  const urls: string[] = [];
  const spy = (async (u: string) => { urls.push(u); return new Response(JSON.stringify({ ok: 1 })); }) as unknown as typeof fetch;
  assert.deepEqual(await relayReleases("http://127.0.0.1:8911/", spy), { status: 200, body: { ok: 1 } });
  assert.equal((await relayRelease("http://127.0.0.1:8911", "auto-2026-10-26", spy)).status, 200);
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/releases", "http://127.0.0.1:8911/api/release/auto-2026-10-26"]);
});

test("un cœur qui ne les sert pas : 404 ; une panne : 502 ; un identifiant douteux : 400 sans appel", async () => {
  assert.equal((await relayReleases("http://x", answer(404))).status, 404);
  assert.equal((await relayReleases("http://x", answer(500))).status, 502);
  assert.equal((await relayReleases("http://x", (async () => { throw Object.assign(new Error("refus"), { cause: { code: "ECONNREFUSED" } }); }) as typeof fetch)).status, 502);
  let called = false;
  const never = (async () => { called = true; return new Response("{}"); }) as typeof fetch;
  assert.equal((await relayRelease("http://x", "../etc/passwd", never)).status, 400);
  assert.equal(called, false);
});
