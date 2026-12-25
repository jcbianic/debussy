import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer, get, type RequestListener, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { createRequire } from "node:module";

// The route as Nitro runs it: h3 is Nuxt's own, and what the route names without importing it is Nitro's to give.
const h3 = createRequire(createRequire(import.meta.url).resolve("nuxt/package.json"))("h3");

const listen = async (handler: RequestListener): Promise<[Server, string]> => {
  const server = createServer((req, res) => { res.shouldKeepAlive = false; handler(req, res); });   // or `fetch` keeps a timer past the test, into the next one's clock
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  return [server, `http://127.0.0.1:${(server.address() as AddressInfo).port}`];
};
const until = async (what: () => boolean) => { for (let i = 0; i < 200 && !what(); i++) await new Promise((r) => setTimeout(r, 10)); return what(); };

test("a stream left at one end is left at the other, the browser's or the gateway's; an answer read to its end, a refusal and an act come through", async () => {
  let open = 0;
  const [gateway, at] = await listen((req, res) => {
    if (req.url === "/cut") {
      res.writeHead(200, { "content-type": "text/event-stream" });
      res.write("data: 1\n\n", () => setTimeout(() => res.destroy(), 20));   // the gateway stops
      return;
    }
    if (req.url === "/changes") {
      open += 1;
      res.on("close", () => { open -= 1; });
      res.writeHead(200, { "content-type": "text/event-stream" });
      const beat = setInterval(() => res.write(": \n\n"), 10);
      res.on("close", () => clearInterval(beat));
      return;
    }
    res.writeHead(req.url === "/no" ? 409 : 200, { "content-type": "application/json" });
    res.end(JSON.stringify({ method: req.method }));
  });
  const given = { defineEventHandler: h3.defineEventHandler, proxyRequest: h3.proxyRequest, useRuntimeConfig: () => ({ coreUrl: at }) };
  Object.assign(globalThis, given);
  const route = (await import(new URL("../api/[...path].ts", import.meta.url).href)).default;
  const [console_, url] = await listen(h3.toNodeListener(h3.createApp().use(route)));
  try {
    const reads = await Promise.all(Array.from({ length: 5 }, () => new Promise<ReturnType<typeof get>>((ok) => { const r = get(`${url}/api/changes`, (res) => { res.once("data", () => ok(r)); }); r.on("error", () => { /* the test leaves it */ }); })));
    assert.equal(open, 5);
    for (const r of reads) r.destroy();
    assert.ok(await until(() => open === 0), `${open} streams still open at the gateway`);
    const read = await fetch(`${url}/api/cards`), refused = await fetch(`${url}/api/no`), act = await fetch(`${url}/api/cards`, { method: "POST", body: "{}" });
    assert.deepEqual([read.status, await read.json(), refused.status, await act.json()], [200, { method: "GET" }, 409, { method: "POST" }]);
    const said = await new Promise<string>((ok) => { get(`${url}/api/cut`, (res) => { let text = ""; res.on("data", (d) => { text += d; }); res.on("error", () => { /* cut */ }); res.on("close", () => ok(text)); }); });
    assert.equal(said, "data: 1\n\n", "a stream the gateway cuts is cut for the browser too, which asks for it again");
  } finally {
    for (const s of [console_, gateway]) { s.closeAllConnections(); s.close(); }
    for (const name of Object.keys(given)) Reflect.deleteProperty(globalThis, name);
  }
});
