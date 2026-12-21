// End to end, the guard of card 596: what the server reads to draw a page. The HTML of a card is fetched with the Director's cookie and no browser, so no hydration and no refresh
// runs: every read the gateway logs during the fetch comes from the server's render. Run alone: `node --test --test-force-exit e2e/ssr-reads.e2e.test.mjs` (through `debussy run`).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { onKilled } from "./env.mjs";
import { throwaway, LOGIN, PASSWORD } from "./instance.mjs";

const BOARD = "ssrread";   // an id of the emitted form, which a new ledger adopts (ADR 0076)
const TOML = `[board]
name = "Les lectures"
[[states]]
id = "a"
label = "Étape 1"
[[states]]
id = "b"
label = "Étape 2"
[[types]]
id = "work"
handler = "card-handler"
`;

let instance, cookie, first, second;
const stopAll = async () => { await instance?.stop(); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}
const create = async (title) => JSON.parse((await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", title, "--type", "work", "--json"))).stdout).id;

/** The gateway's access log of the throwaway (uvicorn's), the `GET` lines. */
const logPath = () => join(instance.instance, "..", "runtime", "logs", "gateway.log");
const size = () => statSync(logPath()).size;
const gets = (text) => [...text.matchAll(/"GET (\S+) HTTP\/1\.1"/g)].map((m) => m[1]);

/** The routes the gateway served while the console drew `path` (the HTML, by `fetch`). */
async function readsOf(path) {
  const before = size();
  const html = await fetch(`${instance.url}${path}`, { headers: { cookie } });
  assert.equal(html.status, 200, `${path} is not drawn`);
  await html.text();
  await new Promise((done) => setTimeout(done, 500));   // the access log is written as the gateway answers
  return gets(readFileSync(logPath()).subarray(before).toString("utf8"));
}

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0, "the board is not adopted");
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  first = await create("Une première carte");
  second = await create("Une seconde carte");
  const given = await fetch(`${instance.gatewayUrl}/director`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ login: LOGIN, password: PASSWORD }) });
  cookie = given.headers.getSetCookie()[0].split(";")[0];
}, { timeout: 900_000 });
after(stopAll);

test("596:T2 the server's render of a card reads no route twice", async () => {
  await readsOf(`/cards/${second}`);   // the first render warms what a build does once
  const reads = await readsOf(`/cards/${first}`);
  assert.ok(reads.some((r) => r.startsWith(`/cards/${first}`)), `the card itself is read: ${reads}`);
  const twice = reads.filter((r, i) => reads.indexOf(r) !== i);
  assert.deepEqual(twice, [], `routes read more than once in one render: ${reads.join(" ")}`);
});
