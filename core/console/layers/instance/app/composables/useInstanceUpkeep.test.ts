import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, tick, startEach } from "../../../../test/composable.ts";
import { LEDGER } from "../../../../app/utils/polling.ts";
import { useInstanceUpkeep } from "./useInstanceUpkeep.ts";

startEach(import.meta.url);

const upkeep = (state: string, kind: string | null = null) => ({ phase: { state, kind }, sessions: [] });
const open = () => mountComposable(() => useInstanceUpkeep());

test("a restart asked is followed: asked, going, down while the gateway is silent, back once done", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  gateway.on("POST /api/instance/restart", { asked_at: "now" });
  const { result, unmount } = await open();
  assert.equal(result.transition.value, null);

  gateway.on("GET /api/instance/upkeep", upkeep("asked", "restart"));
  assert.equal(await result.restart(), true);
  assert.deepEqual(result.transition.value, { kind: "restart", phase: "asked" });

  gateway.on("GET /api/instance/upkeep", upkeep("going", "restart"));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "restart", phase: "going" });

  gateway.on("GET /api/instance/upkeep", () => { throw gateway.failure(502, "passerelle arrêtée"); });
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "restart", phase: "down" });

  gateway.on("GET /api/instance/upkeep", upkeep("going", "restart"));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "restart", phase: "down" }, "going again does not take back what the console saw down");

  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "restart", phase: "back" });
  assert.deepEqual(nuxt.refreshed, [["instance", "instance-update", "instance-extensions"]], "what runs, and how the extensions loaded, is read again, once");
  await tick(2000);
  assert.equal(nuxt.refreshed.length, 1);

  result.dismiss();
  assert.equal(result.transition.value, null);
  await unmount();
});

test("a restart whose gateway is already down when the page reads again is followed all the same", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  gateway.on("POST /api/instance/restart", { asked_at: "now" });
  const { result, unmount } = await open();
  gateway.on("GET /api/instance/upkeep", () => { throw gateway.failure(502, "passerelle arrêtée"); });   // `debussy start` took it at once
  assert.equal(await result.restart(), true);
  assert.deepEqual(result.transition.value, { kind: "restart", phase: "down" });
  gateway.on("GET /api/instance/upkeep", upkeep("done", "restart"));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "restart", phase: "back" });
  await unmount();
});

test("an update asked by another page is followed here too: the transition is shared", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  const { result, unmount } = await open();
  gateway.on("GET /api/instance/upkeep", upkeep("going", "update"));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "update", phase: "going" });
  assert.deepEqual(result.upkeep.value, upkeep("going", "update"));
  await unmount();
});

test("a restart the gateway refuses says why under the restart alone", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  gateway.on("POST /api/instance/restart", () => { throw gateway.failure(409, "déjà en cours"); });
  const { result, unmount } = await open();
  assert.equal(await result.restart(), false);
  assert.equal(result.restartFailure.value, "déjà en cours");
  assert.equal(result.startFailure.value, "");
  assert.equal(result.transition.value, null);
  await unmount();
});

test("a session started opens its page, and the draft is cleared", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  gateway.on("POST /api/instance/sessions", { session: "s 7" });
  const { result, unmount } = await open();
  result.draft.value = "regarde le dépôt";
  await result.start();
  await settle();
  assert.deepEqual(gateway.to("POST /api/instance/sessions")[0]!.body, { text: "regarde le dépôt" });
  assert.equal(result.draft.value, "");
  assert.deepEqual(nuxt.navigations, ["/observability/sessions/s%207"]);
  await unmount();
});

test("the files of a new subject go in base64 with the text, and are forgotten once it is started", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  gateway.on("POST /api/instance/sessions", { session: "s 7" });
  const { result, unmount } = await open();
  result.files.value = [new File(["bonjour"], "n.txt")];
  await result.start();
  await settle();
  assert.deepEqual(gateway.to("POST /api/instance/sessions")[0]!.body, { text: "", files: [{ name: "n.txt", data: "Ym9uam91cg==" }] });
  assert.deepEqual(result.files.value, []);
  await unmount();
});

test("with the stream open, the upkeep is read again when the gateway's mark moves (its files are in it), not every 2 s", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  const { result, unmount } = await open();
  try {
    LEDGER.said("g:1");
    await tick(5000);
    const read = gateway.to("GET /api/instance/upkeep").length;
    await tick(10000);
    assert.equal(gateway.to("GET /api/instance/upkeep").length, read, "nothing moved: no read on a timer");
    gateway.on("GET /api/instance/upkeep", upkeep("asked", "restart"));
    LEDGER.said("g:2");   // a restart asked: its file moved the mark
    await tick(2000);
    assert.equal(result.upkeep.value?.phase.state, "asked");
  } finally {
    LEDGER.lost();
    await unmount();
  }
});
