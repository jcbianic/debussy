import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach, tick } from "../../test/composable.ts";
import { LEDGER, SHELL_MS } from "../utils/polling.ts";
import { useAct } from "./useAct.ts";
import { useGateway } from "./useGateway.ts";
import { usePolledRead } from "./usePolledRead.ts";

startEach(import.meta.url);

/** A page that reads a card and its column, in a shell that counts the cards; `act` renames the card and reads it again, `behind`: once the act is over. */
const page = () => {
  const api = useGateway();
  usePolledRead("count", () => api("/api/count"), { ms: SHELL_MS });
  usePolledRead("column", () => api("/api/column"));
  const card = usePolledRead("card", () => api("/api/card"));
  const { run, busy, failure } = useAct();
  const write = () => api("/api/card/title", { method: "POST" });
  return { act: () => run(async () => { await write(); await card.refresh(); }), behind: async () => { if (await run(write)) await card.refresh(); }, busy, failure };
};
const paths = () => gateway.calls.splice(0).map((c) => c.path.replace("/api/", ""));

test("an act reads what it did before it wakes the others, and nothing twice: not what it read itself, nor when the stream says the mark it left", async () => {
  for (const path of ["count", "column", "card"]) gateway.on(`GET /api/${path}`, { path });
  LEDGER.said("m0");
  const { result, unmount } = await mountComposable(page);
  await tick(3000);
  paths();
  gateway.on("POST /api/card/title", () => { gateway.mark = "m1"; LEDGER.said("m1"); return {}; });   // the stream may be the first to say it
  assert.equal(await result.act(), true);
  await tick(0);
  assert.deepEqual(paths(), ["card/title", "card", "column", "count"]);
  LEDGER.said("m1");
  await tick(1000);
  assert.deepEqual(paths(), []);
  gateway.on("POST /api/card/title", () => { gateway.mark = "m2"; return {}; });
  await tick(3000);
  await result.behind();
  await tick(0);
  assert.deepEqual(paths(), ["card/title", "card", "column", "count"]);
  await unmount();
});

test("an act refused says why, and what moved meanwhile is read once it is over; one that read badly is read again", async () => {
  for (const path of ["count", "column", "card"]) gateway.on(`GET /api/${path}`, { path });
  LEDGER.said("m0");
  const { result, unmount } = await mountComposable(page);
  await tick(3000);
  paths();
  gateway.on("POST /api/card/title", () => { LEDGER.said("m1"); throw gateway.failure(409, "la carte est archivée"); });
  assert.equal(await result.act(), false);
  assert.deepEqual([result.failure.value, result.busy.value], ["la carte est archivée", false]);
  await tick(0);
  assert.deepEqual(paths(), ["card/title", "column", "card"], "another's move: the shell reads it at its own pace");
  gateway.on("POST /api/card/title", () => { gateway.mark = "m2"; return {}; });
  gateway.on("GET /api/card", () => { throw gateway.failure(502, ""); });
  await tick(3000);
  await result.act();
  await tick(0);
  assert.equal(paths().filter((x) => x === "card").length, 2);
  await unmount();
});
