import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import type { AddressInfo } from "node:net";
import { isUnreachable } from "./reachable.ts";
import { askedBy, readsGateway, sayingMark } from "./serverRead.ts";

const { ofetch } = createRequire(createRequire(import.meta.url).resolve("nuxt/package.json"))("ofetch") as { ofetch: typeof $fetch };   // what `$fetch` is, Nuxt's own

/** A gateway that answers what it was asked, and where it listens: at the mark 7, `/past` with what it answered a moment ago to who draws a page, `/cut` once the connection was cut on who asked it first. */
async function gateway() {
  let cut = false;
  const server = createServer((req, res) => {
    if (req.url === "/cut" && !cut) { cut = true; return void req.socket.destroy(); }
    res.writeHead(req.url === "/no" ? 409 : 200, { "content-type": "application/json", "x-debussy-mark": "7", ...(req.url === "/past" && req.headers["x-debussy-render"] ? { "x-debussy-past": "1" } : {}) });
    res.end(JSON.stringify(req.url === "/no" ? { detail: "déjà faite" } : { url: req.url, cookie: req.headers.cookie, atHub: req.headers["x-debussy-at-hub"], drawn: req.headers["x-debussy-render"], mine: req.headers["x-mine"] }));
  });
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  return { at: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, close: () => { server.closeAllConnections(); server.close(); } };
}

test("a read goes to the gateway itself, for who asked for the page, with the caller's own options, and says that a page is drawn with it; not what no read is known to ask", async () => {
  const { at, close } = await gateway();
  try {
    const read = readsGateway(ofetch, at, { cookie: "badge=b", "x-debussy-at-hub": "1" });
    const marks: (string | null)[] = [];
    const board = () => read("/api/cards/board/b1", { query: { limit: 2 }, headers: { "x-mine": "m" }, onResponse: ({ response }: { response: Response }) => { marks.push(response.headers.get("x-debussy-mark")); } } as never);
    assert.deepEqual(await askedBy({}, board), { url: "/cards/board/b1?limit=2", cookie: "badge=b", atHub: "1", drawn: "1", mine: "m" });
    assert.deepEqual(marks, ["7"]);
    assert.equal((await board() as { drawn?: string }).drawn, undefined, "the page would not know what to read again");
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

test("each answer tells the mark it was read at, once, a refusal too: none for one that never came", async () => {
  const { at, close } = await gateway();
  const marks: string[] = [], heard: number[] = [];
  const read = sayingMark(readsGateway(ofetch, at, {}), (mark) => { marks.push(mark); });
  await read("/api/cards", { onResponse: ({ response }: { response: Response }) => { heard.push(response.status); } } as never);
  await read("/api/cut");
  await assert.rejects(read("/api/no", { retry: 0 }));
  close();
  await assert.rejects(read("/api/cards", { retry: 0 }));
  assert.deepEqual([marks, heard], [["7", "7", "7", ""], [200]]);
});

test("a read is told that one of the answers it asked is of a moment ago, whatever it makes of them; what leaves beside it is not its own, and what it sends after a wait is given the present", async () => {
  const { at, close } = await gateway();
  const read = sayingMark(readsGateway(ofetch, at, {}), () => undefined);
  const board = {}, both = {}, late = {}, failed = {};
  try {
    const asked = [
      askedBy(board, () => read("/api/board")),
      askedBy(both, () => { void askedBy(board, () => read("/api/cards")); return Promise.all([read("/api/cards"), read("/api/past")]).then(() => "one of them"); }),
      askedBy(late, async () => { await read("/api/cards"); assert.equal((await read("/api/past") as { drawn?: string }).drawn, undefined); }),
    ];
    assert.throws(() => askedBy(failed, () => { throw new Error("nothing left"); }));
    await Promise.all([...asked, read("/api/cards")]);
    assert.deepEqual([board, both, late, failed], [{}, { past: true }, {}, {}]);
  } finally { close(); }
});
