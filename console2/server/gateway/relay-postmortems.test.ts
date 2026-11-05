import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { relayPostmortem, relayPostmortems } from "./relay-postmortems.ts";

// Ce que la passerelle répond vraiment (SUP-17) : capturé par console2/gateway/tests/test_postmortems_wiring.py.
const SAMPLE = JSON.parse(readFileSync(new URL("../../app/utils/postmortems.sample.json", import.meta.url), "utf8"));
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

type Call = { url: string };
const spy = (answer: () => Response = () => json(SAMPLE.list)) => {
  const calls: Call[] = [];
  const doFetch = (async (url: string) => { calls.push({ url }); return answer(); }) as unknown as typeof fetch;
  return { calls, doFetch };
};

test("la liste des post-mortems : seuls kind, instance, cause et since passent, son corps tel quel ; sans cœur 404", async () => {
  const { calls, doFetch } = spy();
  const r = await relayPostmortems("http://x", { kind: "tm", instance: "tm-self-3", outcome: "landed", evil: "1" }, doFetch);
  assert.equal(calls[0]!.url, "http://x/api/postmortems?kind=tm&instance=tm-self-3");
  assert.deepEqual(r, { status: 200, body: SAMPLE.list });
  assert.equal((await relayPostmortems("", {}, doFetch)).status, 404);
});

test("la liste : un filtre que le cœur refuse (400) garde son message ; un cœur d'avant SUP-17 (404) le dit ; un cœur muet 502", async () => {
  const refused = { ok: false, error: { code: "invalid", message: "since : un jour AAAA-MM-JJ ou un instant ISO", field: "since" } };
  assert.deepEqual(await relayPostmortems("http://x", { since: "hier" }, spy(() => json(refused, 400)).doFetch),
                   { status: 400, message: "since : un jour AAAA-MM-JJ ou un instant ISO" });
  assert.deepEqual(await relayPostmortems("http://x", {}, spy(() => new Response("", { status: 404 })).doFetch),
                   { status: 404, message: "Ce cœur ne sert pas les post-mortems (avant SUP-17)" });
  assert.equal((await relayPostmortems("http://x", {}, spy(() => new Response("", { status: 500 })).doFetch)).status, 502);
});

test("un post-mortem : son id seul part au cœur (tm-<board>-<n> ou bm-<n>), un id invalide est refusé avant ; son corps tel quel", async () => {
  const { calls, doFetch } = spy(() => json(SAMPLE.detail["bm-1"]));
  assert.deepEqual(await relayPostmortem("http://x", "bm-1", doFetch), { status: 200, body: SAMPLE.detail["bm-1"] });
  assert.equal(calls[0]!.url, "http://x/api/postmortems/bm-1");
  assert.equal((await relayPostmortem("http://x", "../x", doFetch)).status, 400);
  assert.equal(calls.length, 1);
});

test("un post-mortem inconnu : le 404 du cœur et son message (aucun post-mortem <id>)", async () => {
  const r = await relayPostmortem("http://x", "tm-self-1", spy(() => json(SAMPLE.notFound.body, SAMPLE.notFound.status)).doFetch);
  assert.deepEqual(r, { status: 404, message: "aucun post-mortem tm-self-1" });
  assert.deepEqual(await relayPostmortem("http://x", "tm-self-1", spy(() => new Response("", { status: 404 })).doFetch),
                   { status: 404, message: "tm-self-1 : aucun post-mortem de ce nom (ou un cœur d'avant SUP-17)" });
});
