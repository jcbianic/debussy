import test from "node:test";
import assert from "node:assert/strict";
import { isMediaPath, relayReleaseMedia } from "./relay-media.ts";

const core = (status: number, headers: Record<string, string> = {}, body = "x"): typeof fetch => (async () => new Response(status === 304 ? null : body, { status, headers })) as typeof fetch;

test("la liste blanche : bridge/review/ + média, rien d'autre", () => {
  for (const ok of ["bridge/review/pr-7.png", "bridge/review/promo/pr-7-avant.MP4", "bridge/review/a.b-c_d/x.webm"]) assert.equal(isMediaPath(ok), true, ok);
  for (const bad of ["", "../x.png", "bridge/review/../x.png", "bridge/review/%2e%2e/x.png", "bridge/review/a/../x.png", "/etc/passwd", "bridge/review/.h.png", "bridge/review//x.png",
    "bridge/review/x.html", "bridge/review/x.md", "bridge/review/x", "bridge/review/x.png?y=1", "bridge/review/x.png#z", "bridge\\review\\x.png", "memory/journal/x.png", "bridge/review/x.png\0", "http://evil/x.png", "bridge/review/" + "a".repeat(300) + ".png"])
    assert.equal(isMediaPath(bad), false, JSON.stringify(bad));
  assert.equal(isMediaPath(undefined), false);
});

test("refus avant tout appel, relais borné, type de média fixé par la console", async () => {
  let called = 0; const urls: string[] = []; const sent: unknown[] = [];
  const spy = (async (u: string, init: RequestInit) => { called++; urls.push(u); sent.push(init.headers); return new Response("img", { status: 200, headers: { "content-type": "text/html", etag: '"a"' } }); }) as unknown as typeof fetch;
  assert.equal((await relayReleaseMedia("http://x", "../etc/passwd", {}, spy)).status, 400);
  assert.equal((await relayReleaseMedia("http://x", "bridge/review/a/../../b.png", {}, spy)).status, 400);
  assert.equal(called, 0);
  const r = await relayReleaseMedia("http://x/", "bridge/review/pr-7.png", { range: "bytes=0-9", ifNoneMatch: '"a"' }, spy);
  assert.equal(r.status, 200);
  if ("headers" in r) { assert.equal(r.headers["content-type"], "image/png"); assert.equal(r.headers["x-content-type-options"], "nosniff"); assert.equal(r.headers.etag, '"a"'); }
  assert.deepEqual(urls, ["http://x/api/review/media?path=bridge%2Freview%2Fpr-7.png"]);
  assert.deepEqual(sent[0], { range: "bytes=0-9", "if-none-match": '"a"' });
  await relayReleaseMedia("http://x", "bridge/review/pr-7.png", { range: "bytes=0-9,20-30" }, spy);
  assert.deepEqual(sent[1], {});
});

test("404 transmis, 206 et 304 relayés, panne ou statut inattendu en 502, sans cœur 404", async () => {
  assert.equal((await relayReleaseMedia("http://x", "bridge/review/p.webm", {}, core(404))).status, 404);
  assert.equal((await relayReleaseMedia("http://x", "bridge/review/p.webm", { range: "bytes=0-1" }, core(206, { "content-range": "bytes 0-1/9" }))).status, 206);
  const nm = await relayReleaseMedia("http://x", "bridge/review/p.webm", { ifNoneMatch: '"a"' }, core(304));
  assert.equal(nm.status, 304); if ("body" in nm) assert.equal(nm.body, null);
  assert.equal((await relayReleaseMedia("http://x", "bridge/review/p.webm", {}, core(500))).status, 502);
  assert.equal((await relayReleaseMedia("http://x", "bridge/review/p.webm", {}, core(302))).status, 502);
  assert.equal((await relayReleaseMedia("http://x", "bridge/review/p.webm", {}, (async () => { throw new Error("refus"); }) as typeof fetch)).status, 502);
  assert.equal((await relayReleaseMedia("", "bridge/review/p.webm")).status, 404);
});
