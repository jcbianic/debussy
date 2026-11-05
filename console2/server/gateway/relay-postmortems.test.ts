import { test } from "node:test";
import assert from "node:assert/strict";
import { relayPostmortem, relayPostmortems } from "./relay-postmortems.ts";

type Call = { url: string };
const spy = (answer: () => Response = () => new Response(JSON.stringify({ list: [] }))) => {
  const calls: Call[] = [];
  const doFetch = (async (url: string) => { calls.push({ url }); return answer(); }) as unknown as typeof fetch;
  return { calls, doFetch };
};

test("la liste des post-mortems : seuls kind, instance, cause et since passent ; sans cœur 404 ; un cœur qui ne les sert pas 404", async () => {
  const { calls, doFetch } = spy();
  await relayPostmortems("http://x", { kind: "tm", instance: "tm-self-3", evil: "1" }, doFetch);
  assert.equal(calls[0]!.url, "http://x/api/postmortems?kind=tm&instance=tm-self-3");
  assert.equal((await relayPostmortems("", {}, doFetch)).status, 404);
  assert.equal((await relayPostmortems("http://x", {}, spy(() => new Response("", { status: 404 })).doFetch)).status, 404);
});

test("un post-mortem : son id seul part au cœur (tm-<board>-<n> ou bm-<n>), un id invalide est refusé avant", async () => {
  const { calls, doFetch } = spy();
  await relayPostmortem("http://x", "bm-1", doFetch);
  assert.equal(calls[0]!.url, "http://x/api/postmortems/bm-1");
  assert.equal((await relayPostmortem("http://x", "../x", doFetch)).status, 400);
  assert.equal(calls.length, 1);
});
