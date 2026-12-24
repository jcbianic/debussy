import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import type { AddressInfo } from "node:net";
import { isUnreachable } from "./reachable.ts";
import { readNow, readsGateway, sayingMark } from "./serverRead.ts";

const { ofetch } = createRequire(createRequire(import.meta.url).resolve("nuxt/package.json"))("ofetch") as { ofetch: typeof $fetch };   // what `$fetch` is, Nuxt's own

/** A gateway that answers what it was asked, and where it listens: at the mark 7, but what it answered a moment ago (`/past`), of none. */
async function gateway() {
  const server = createServer((req, res) => {
    res.writeHead(req.url === "/no" ? 409 : 200, { "content-type": "application/json", ...(req.url === "/past" ? {} : { "x-debussy-mark": "7" }) });
    res.end(JSON.stringify(req.url === "/no" ? { detail: "déjà faite" } : { url: req.url, cookie: req.headers.cookie, atHub: req.headers["x-debussy-at-hub"], drawn: req.headers["x-debussy-render"], mine: req.headers["x-mine"] }));
  });
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  return { at: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, close: () => { server.closeAllConnections(); server.close(); } };
}

test("a read goes to the gateway itself, for who asked for the page, with the caller's own options, and says that a page is drawn with it", async () => {
  const { at, close } = await gateway();
  try {
    const read = readsGateway(ofetch, at, { cookie: "badge=b", "x-debussy-at-hub": "1" });
    const marks: (string | null)[] = [];
    assert.deepEqual(await read("/api/cards/board/b1", { query: { limit: 2 }, headers: { "x-mine": "m" }, onResponse: ({ response }: { response: Response }) => { marks.push(response.headers.get("x-debussy-mark")); } } as never),
      { url: "/cards/board/b1?limit=2", cookie: "badge=b", atHub: "1", drawn: "1", mine: "m" });
    assert.deepEqual(marks, ["7"]);
    await assert.rejects(read("/api/no"), (e: { statusCode?: number; data?: { detail?: string } }) => e.statusCode === 409 && e.data?.detail === "déjà faite");
  } finally { close(); }
});

test("a gateway that is not there is said as the relay says it, 502, and the caller's own hook hears it", async () => {
  const { at, close } = await gateway();
  close();
  let heard = 0;
  await assert.rejects(readsGateway(ofetch, at, {})("/api/cards", { retry: 0, onRequestError: () => { heard += 1; } } as never), (e: { statusCode?: number }) => e.statusCode === 502 && isUnreachable(e));
  assert.equal(heard, 1);
});

test("each answer tells the mark it was read at: none for one of a moment ago, nor for one that never came, a refusal its own; and one read now is known from the others, and from what a read made of it", async () => {
  const { at, close } = await gateway();
  const marks: string[] = [], heard: number[] = [];
  const read = sayingMark(readsGateway(ofetch, at, {}), (mark) => { marks.push(mark); });
  const cards = await read<object>("/api/cards", { onResponse: ({ response }: { response: Response }) => { heard.push(response.status); } } as never), past = await read<object>("/api/past");
  await assert.rejects(read("/api/no", { retry: 0 }));
  close();
  await assert.rejects(read("/api/cards", { retry: 0 }));
  assert.deepEqual([marks, heard], [["7", "", "7", ""], [200]]);
  assert.deepEqual([cards, past, { ...cards }, null, "7"].map(readNow), [true, false, false, false, false]);
});
