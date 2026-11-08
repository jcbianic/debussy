import { test } from "node:test";
import assert from "node:assert/strict";
import { DEBUSSY_BODY_MAX, NO_DEBUSSY, debussyListQuery, relayDebussyCreate, relayDebussyGet, relayDebussyList, relayDebussyMessage, relayDebussyStop } from "./relay-debussy.ts";

type Call = { url: string; init: RequestInit };
const spy = (answer: () => Response = () => new Response('{"sessions":[],"capacity":{"workers":0,"cap":4,"waiting":0,"saturation":0}}', { status: 200 })) => {
  const calls: Call[] = [];
  const doFetch = (async (url: string, init: RequestInit) => { calls.push({ url, init }); return answer(); }) as unknown as typeof fetch;
  return { calls, doFetch };
};
const CORE = "http://127.0.0.1:8910/";
const WHO = { clientIp: "192.168.1.9", session: "abc" };

test("sans cœur (démo), 404 avec le message des sessions simulées : aucun appel, pour chaque route", async () => {
  const { calls, doFetch } = spy();
  for (const r of [
    await relayDebussyList("", {}, {}, doFetch),
    await relayDebussyGet("", "build-1903", undefined, {}, doFetch),
    await relayDebussyCreate("", '{"role":"build","prompt":"x"}', {}, doFetch),
    await relayDebussyMessage("", "build-1903", '{"text":"x"}', {}, doFetch),
    await relayDebussyStop("", "build-1903", "", {}, doFetch),
  ]) assert.deepEqual(r, { status: 404, message: NO_DEBUSSY });
  assert.equal(calls.length, 0);
});

test("la liste : filtres connus seulement, all=1, limit borné ; le login et l'adresse suivent ; le corps du cœur tel quel", async () => {
  const { calls, doFetch } = spy();
  const r = await relayDebussyList(CORE, { all: "1", role: "build", status: "running", limit: "20", evil: "x", cwd: "" }, WHO, doFetch);
  assert.equal(r.status, 200);
  assert.ok("body" in r && JSON.parse(r.body).capacity.cap === 4);
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/debussy/sessions?all=1&status=running&role=build&limit=20");
  assert.equal(calls[0]!.init.method, "GET");
  const h = calls[0]!.init.headers as Record<string, string>;
  assert.deepEqual([h["x-guildery-client-ip"], h["x-guildery-session"]], ["192.168.1.9", "abc"]);
  await relayDebussyList(CORE, { all: "0" }, {}, doFetch);
  assert.equal(calls[1]!.url, "http://127.0.0.1:8910/api/debussy/sessions", "all=0 : les actives, sans paramètre");
});

test("la liste : un filtre illisible est refusé avant tout appel (400)", async () => {
  const { calls, doFetch } = spy();
  for (const q of [{ all: "oui" }, { limit: "0" }, { limit: "5000" }, { limit: "-1" }, { role: "x".repeat(201) }, { role: "a\nb" }, { role: { $ne: 1 } }]) {
    assert.equal((await relayDebussyList(CORE, q as Record<string, unknown>, {}, doFetch)).status, 400, JSON.stringify(q));
  }
  assert.equal(calls.length, 0);
  assert.equal(String(debussyListQuery({ role: ["build", "review"] })), "role=build", "un paramètre répété : le premier");
});

test("le détail : nom encodé, steps borné ; un nom illisible ou des steps invalides : 400 sans appel ; un 404 du cœur revient tel quel", async () => {
  const { calls, doFetch } = spy(() => new Response('{"detail":"no session zzzz"}', { status: 404 }));
  const r = await relayDebussyGet(CORE, "card-12", "60", WHO, doFetch);
  assert.ok("body" in r && r.status === 404 && r.body.includes("zzzz"));
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/debussy/sessions/card-12?steps=60");
  for (const [name, steps] of [["../etc", undefined], ["", undefined], ["a b", undefined], ["card-12", "abc"], ["card-12", "9999"]] as const) {
    assert.equal((await relayDebussyGet(CORE, name, steps, {}, doFetch)).status, 400, `${name} ${steps}`);
  }
  assert.equal(calls.length, 1);
});

test("créer : le corps JSON passe tel quel en POST ; le Told et les refus du cœur (403 {cause, reason}, 409) reviennent sans réécriture", async () => {
  const told = '{"outcome":"held","session":"s-1","run":null,"n":0,"cause":"pace","reason":"trop tôt"}';
  const { calls, doFetch } = spy(() => new Response(told, { status: 200 }));
  const body = '{"role":"build","prompt":"Fais X","name":"build-1","items":["a"]}';
  const r = await relayDebussyCreate(CORE, body, WHO, doFetch);
  assert.deepEqual(r, { status: 200, body: told });
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/debussy/sessions");
  assert.equal(calls[0]!.init.method, "POST");
  assert.equal(calls[0]!.init.body, body);
  assert.equal((calls[0]!.init.headers as Record<string, string>)["content-type"], "application/json");
  for (const status of [400, 403, 409, 502]) {
    const refused = await relayDebussyCreate(CORE, body, {}, spy(() => new Response('{"cause":"pause","reason":"PAUSE"}', { status })).doFetch);
    assert.ok("body" in refused && refused.status === status && refused.body.includes("PAUSE"));
  }
});

test("un corps illisible, non objet ou trop grand est refusé avant tout appel ; un corps vide vaut {}", async () => {
  const { calls, doFetch } = spy(() => new Response('{"session":{}}', { status: 200 }));
  assert.equal((await relayDebussyCreate(CORE, "pas du json", {}, doFetch)).status, 400);
  assert.equal((await relayDebussyCreate(CORE, "[1]", {}, doFetch)).status, 400);
  assert.equal((await relayDebussyMessage(CORE, "s", '"texte"', {}, doFetch)).status, 400);
  assert.equal((await relayDebussyCreate(CORE, JSON.stringify({ prompt: "x".repeat(DEBUSSY_BODY_MAX) }), {}, doFetch)).status, 413);
  assert.equal(calls.length, 0);
  await relayDebussyStop(CORE, "build-1903", "", {}, doFetch);
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/debussy/sessions/build-1903/stop");
  assert.equal(calls[0]!.init.body, "{}");
});

test("message et arrêt : le nom est validé et encodé ; un cœur muet : 502", async () => {
  const { calls, doFetch } = spy(() => new Response('{"outcome":"queued","session":"s","run":"r","n":2,"cause":null,"reason":null}', { status: 200 }));
  await relayDebussyMessage(CORE, "build:1903", '{"text":"Où en es-tu ?"}', WHO, doFetch);
  assert.equal(calls[0]!.url, "http://127.0.0.1:8910/api/debussy/sessions/build%3A1903/message");
  assert.equal((await relayDebussyStop(CORE, "../x", "{}", {}, doFetch)).status, 400);
  const down = (async () => { throw new Error("ECONNREFUSED"); }) as unknown as typeof fetch;
  assert.equal((await relayDebussyMessage(CORE, "s-1", '{"text":"x"}', {}, down)).status, 502);
  assert.equal((await relayDebussyList(CORE, {}, {}, down)).status, 502);
});
