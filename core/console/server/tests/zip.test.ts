import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer, get, type IncomingHttpHeaders, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { Readable } from "node:stream";
import { randomBytes } from "node:crypto";
import { brotliDecompressSync, gunzipSync } from "node:zlib";
import { compressAnswer, encodingOf, worthCompressing, type Encoding } from "../utils/zip.ts";

test("the encoding is brotli when the browser takes it, gzip otherwise, none when it takes neither", () => {
  assert.equal(encodingOf("gzip, deflate, br, zstd"), "br");
  assert.equal(encodingOf("GZIP, deflate"), "gzip");
  assert.equal(encodingOf("br;q=0, gzip;q=0.8"), "gzip");
  assert.equal(encodingOf("br;q=0.5"), "br");
  for (const accept of ["identity", "deflate", "gzip;q=0", "", undefined]) assert.equal(encodingOf(accept), undefined, String(accept));
});

test("text of a size that pays is worth compressing; what is small, encoded, bodiless, streamed as events or not text is not", () => {
  for (const type of ["text/html;charset=utf-8", "application/json", "text/plain", "application/javascript", "image/svg+xml", "text/css"]) {
    assert.ok(worthCompressing({ status: 200, type, length: 4096 }), type);
  }
  assert.ok(worthCompressing({ status: 200, type: "application/json" }), "a length unknown: it streams");
  assert.ok(!worthCompressing({ status: 200, type: "application/json", length: 1023 }));
  assert.ok(!worthCompressing({ status: 200, type: "text/event-stream" }), "/api/changes: each event leaves when it is said");
  assert.ok(!worthCompressing({ status: 200, type: "text/css", encoding: "br", length: 4096 }), "an asset compressed at the build");
  assert.ok(!worthCompressing({ status: 200, type: "image/png", length: 4096 }));
  for (const status of [204, 304]) assert.ok(!worthCompressing({ status, type: "text/html", length: 4096 }), String(status));
});

/** What a browser accepting `encoding` receives of an answer `send` writes through `compressAnswer`: its headers, its body decoded. */
async function answered(encoding: Encoding, send: (res: ServerResponse) => void): Promise<{ headers: IncomingHttpHeaders; body: string }> {
  const server = createServer((_, res) => { compressAnswer(res, encoding); send(res); });
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  try {
    return await new Promise((ok, ko) => get({ host: "127.0.0.1", port: (server.address() as AddressInfo).port, path: "/" }, (res) => {
      const chunks: Buffer[] = [];
      res.on("data", (c: Buffer) => chunks.push(c));
      res.on("end", () => {
        const raw = Buffer.concat(chunks);
        const coded = res.headers["content-encoding"];
        ok({ headers: res.headers, body: (coded === "br" ? brotliDecompressSync(raw) : coded === "gzip" ? gunzipSync(raw) : raw).toString() });
      });
    }).on("error", ko));
  } finally {
    server.close();
  }
}

const page = `<!doctype html>${"<p>Le tableau a bougé.</p>".repeat(400)}`;

test("a page sent whole travels compressed: its encoding said, its length dropped, a cache told it varies", async () => {
  const { headers, body } = await answered("br", (res) => { res.setHeader("content-type", "text/html;charset=utf-8"); res.setHeader("content-length", Buffer.byteLength(page)); res.end(page); });
  assert.equal(headers["content-encoding"], "br");
  assert.equal(headers["content-length"], undefined);
  assert.match(headers.vary ?? "", /Accept-Encoding/);
  assert.equal(body, page);
});

test("an answer relayed in chunks travels compressed whole, and the end's callback is called", async () => {
  let ended = false;
  const { headers, body } = await answered("gzip", (res) => {
    res.setHeader("content-type", "application/json");
    res.write('{"cards":[');
    res.write(Buffer.from(Array.from({ length: 300 }, (_, i) => `{"id":${i}}`).join(",")));
    res.end("]}", () => { ended = true; });
  });
  assert.equal(headers["content-encoding"], "gzip");
  assert.equal(JSON.parse(body).cards.length, 300);
  assert.ok(ended);
});

test("a stream piped into the answer travels compressed whole: the answer says when it can take more", async () => {
  const text = Buffer.alloc(4 * 1024 * 1024, "Le tableau a bougé. ");
  const { headers, body } = await answered("br", (res) => {
    res.setHeader("content-type", "text/plain");
    Readable.from((function* () { for (let i = 0; i < text.length; i += 65536) yield text.subarray(i, i + 65536); })()).pipe(res);
  });
  assert.equal(headers["content-encoding"], "br");
  assert.equal(body, text.toString());
});

test("a browser that does not read holds the source back: nothing piles up in the console", async () => {
  // Text of little redundancy (base64 of random bytes), so that what is compressed is about as big as what is read from the source; it ends once a last part is asked for, after the wait.
  let read = 0, last = 512;
  const server = createServer((_, res) => {
    compressAnswer(res, "gzip");
    res.setHeader("content-type", "text/plain");
    Readable.from((function* () { for (let i = 0; i < last; i++) { read += 65536; yield randomBytes(49152).toString("base64"); } })()).pipe(res);
  });
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  try {
    const answer = await new Promise<import("node:http").IncomingMessage>((ok, ko) => get({ host: "127.0.0.1", port: (server.address() as AddressInfo).port, path: "/" }, ok).on("error", ko));
    answer.pause();
    for (let before = -1; read !== before;) { before = read; await new Promise((ok) => setTimeout(ok, 150)); }   // until the source waits
    assert.ok(read < 32 * 1024 * 1024, `the whole source read (${read} bytes) while the browser read nothing`);
    last = read / 65536 + 16;
    const chunks: Buffer[] = [];
    answer.on("data", (c: Buffer) => chunks.push(c));
    answer.resume();
    await new Promise((ok) => answer.on("end", ok));
    assert.equal(gunzipSync(Buffer.concat(chunks)).length, last * 65536);
  } finally {
    server.closeAllConnections();
    server.close();
  }
});

test("what is not worth it travels as it was written", async () => {
  const sent: [string, (res: ServerResponse) => void][] = [
    ["small", (res) => { res.setHeader("content-type", "application/json"); res.end('{"ok":true}'); }],
    ["events", (res) => { res.setHeader("content-type", "text/event-stream"); res.write(`data: ${"x".repeat(2000)}\n\n`); res.end(); }],
    ["encoded", (res) => { res.setHeader("content-type", "text/css"); res.setHeader("content-encoding", "identity"); res.end("a{}".repeat(1000)); }],
  ];
  for (const [what, send] of sent) {
    const { headers, body } = await answered("br", send);
    assert.notEqual(headers["content-encoding"], "br", what);
    assert.ok(body.length > 0, what);
  }
});
