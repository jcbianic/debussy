import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer, type RequestListener, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { createRequire } from "node:module";
import { drawsHome } from "../utils/warm.ts";

// The middleware as Nitro runs it, before a stand-in of Nuxt's renderer that says which of the two it was told to answer.
const h3 = createRequire(createRequire(import.meta.url).resolve("nuxt/package.json"))("h3");

const listen = async (handler: RequestListener): Promise<[Server, string]> => {
  const server = createServer((req, res) => { res.shouldKeepAlive = false; handler(req, res); });   // or `fetch` keeps a timer past the test, into the next one's clock
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  return [server, `http://127.0.0.1:${(server.address() as AddressInfo).port}`];
};

test("`/` is the curtain's until the server has drawn a page of its own, which it begins once the first is answered; then it is the server's, while the gateway answers in time", async () => {
  let health = (res: ServerResponse) => { res.end("{}"); };
  const [gateway, at] = await listen((_, res) => health(res));
  const drawings: { path: string; done: (failed?: boolean) => void }[] = [];
  const localFetch = (path: string) => new Promise((ok, no) => { drawings.push({ path, done: (failed) => (failed ? no(new Error("its reads failed")) : ok({})) }); });
  const given = { defineEventHandler: h3.defineEventHandler, useRuntimeConfig: () => ({ coreUrl: at }), useNitroApp: () => ({ localFetch }) };
  Object.assign(globalThis, given);
  const middleware = (await import(new URL("../middleware/warm.ts", import.meta.url).href)).default;
  const renderer = h3.defineEventHandler((event: { context: { nuxt?: { noSSR?: boolean } } }) => (event.context.nuxt?.noSSR ? "curtain" : "drawn"));
  const [console_, url] = await listen(h3.toNodeListener(h3.createApp().use(middleware).use(renderer)));
  const asks = async (path = "/") => (await fetch(`${url}${path}`)).text();
  try {
    assert.equal(await asks("/boards/a"), "drawn", "another page is the server's from the first");
    assert.equal(drawings.length, 0);
    assert.equal(await asks(), "curtain");
    assert.equal(await asks("/?from=door"), "curtain", "it is still drawing its own");
    assert.deepEqual(drawings.map((d) => d.path), ["/"], "one page of its own, whoever asks meanwhile");
    drawings[0]!.done(true);
    await new Promise((r) => setTimeout(r, 0));
    assert.deepEqual([await asks(), await asks("/?from=door")], ["drawn", "drawn"], "one that failed has loaded what it draws with");
    health = (res) => { res.writeHead(503).end(); };
    assert.equal(await asks(), "curtain");
    health = () => { /* it holds the call */ };
    assert.equal(await drawsHome(at, 50), false, "it does not wait for a gateway that is busy");
    health = (res) => { res.end("{}"); };
    assert.equal(await asks(), "drawn", "the gateway is back: nothing to warm again");
    gateway.closeAllConnections(); gateway.close();
    assert.equal(await asks(), "curtain");
    assert.equal(drawings.length, 1);
  } finally {
    for (const s of [console_, gateway]) { s.closeAllConnections(); s.close(); }
    for (const name of Object.keys(given)) Reflect.deleteProperty(globalThis, name);
  }
});

test("a page the console asks of itself is drawn: it is what warms it", async () => {
  const given = { defineEventHandler: h3.defineEventHandler };
  Object.assign(globalThis, given);
  try {
    const middleware = (await import(new URL("../middleware/warm.ts", import.meta.url).href)).default;
    const event = { path: "/", node: { req: { socket: {} } }, context: {} as { nuxt?: unknown } };
    await middleware(event);
    assert.equal(event.context.nuxt, undefined);
  } finally { for (const name of Object.keys(given)) Reflect.deleteProperty(globalThis, name); }
});
