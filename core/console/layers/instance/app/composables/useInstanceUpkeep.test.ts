import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, ledOnceGone, mountComposable, nuxt, settle, tick, startEach } from "../../../../test/composable.ts";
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
  gateway.on("GET /api/instance/upkeep", () => { throw gateway.failure(502, "passerelle arrêtée"); });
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
  const taken = { ...upkeep("going", "update"), update: { step: "preparing", target: "0.4.0", running: "0.3.0", asked_at: "a", pr: "", url: "", others: 0, reason: "", why: "", held: false } };
  gateway.on("GET /api/instance/upkeep", taken);
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "update", phase: "going" });
  assert.deepEqual(result.upkeep.value, taken);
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

test("who left while the session was being started stays where they went", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  const { result, unmount } = await open();
  assert.deepEqual(await ledOnceGone("POST /api/instance/sessions", { session: "s 7" }, result.start), []);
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

test("567:C1 a restart refused NO_TAKER says it in the console's words, opens no follow-up and reads the state again", async () => {
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  gateway.on("POST /api/instance/restart", () => { throw gateway.failure(409, "no taker", "NO_TAKER"); });
  const { result, unmount } = await open();
  nuxt.refreshed.length = 0;
  assert.equal(await result.restart(), false);
  assert.match(result.restartFailure.value, /^Redémarrage refusé : rien ne prend les demandes\./);
  assert.equal(result.transition.value, null);
  assert.deepEqual(nuxt.refreshed, [["instance-upkeep"]]);
  await unmount();
});

test("an update is followed by the field the gateway composes, not by the phase of a former cycle", async () => {
  const step = (s: string, extra: object = {}) => ({ ...upkeep("done", "update"), update: { step: s, target: "0.4.0", running: "0.3.0", asked_at: "a", pr: "", url: "", others: 0, reason: "", why: "", held: false, ...extra } });
  gateway.on("GET /api/instance/upkeep", step("done"));
  const { result, unmount } = await open();
  assert.equal(result.transition.value, null, "an update done before the page opened is not followed");

  gateway.on("GET /api/instance/upkeep", step("asked"));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "update", phase: "asked" }, "the phase says done, the update says asked");

  gateway.on("GET /api/instance/upkeep", step("aligning", { pr: "42", held: true }));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "update", phase: "going" }, "held is followed");
  assert.equal(result.upkeep.value?.update?.pr, "42");

  gateway.on("GET /api/instance/upkeep", step("publishing", { reason: "conflict" }));
  await tick(2000);
  assert.deepEqual(result.transition.value, { kind: "update", phase: "back" });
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

const reads = () => gateway.to("GET /api/instance/upkeep").length;
/** Seconds during which the ledger moves every second. */
async function busy(seconds: number) {
  for (let i = 0; i < seconds; i++) { LEDGER.said(`busy:${reads()}:${i}`); await tick(1000); }
}
async function on(path: string) {
  nuxt.route.path = path;
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  return open();
}

test("638:C4 away from Home, a busy ledger has the upkeep read 31 times at most in 5 min, the first read included", async () => {
  const { unmount } = await on("/boards/b1");
  try {
    await busy(300);
    assert.ok(reads() <= 31, `${reads()} reads`);
    assert.ok(reads() >= 30, "and still every 10 s");
  } finally { LEDGER.lost(); await unmount(); }
});

test("638:C8 on Home, a busy ledger still has the upkeep read every 2 s", async () => {
  const { unmount } = await on("/");
  try {
    await busy(2);
    const before = reads();
    await busy(10);
    assert.equal(reads() - before, 5);
  } finally { LEDGER.lost(); await unmount(); }
});

for (const kind of ["restart", "update"]) {
  test(`638:C8 away from Home, a ${kind} is followed every 2 s until back, then every 10 s`, async () => {
    const { result, unmount } = await on("/boards/b1");
    const step = (s: string) => ({ ...upkeep(s, kind), ...(kind === "update" ? { update: { step: s, target: "0.4.0", running: "0.3.0", asked_at: "a", pr: "", url: "", others: 0, reason: "", why: "", held: false } } : {}) });
    gateway.on("GET /api/instance/upkeep", step("going"));
    await tick(10_000);   // seen at the slow pace
    assert.deepEqual(result.transition.value, { kind, phase: "going" });
    let before = reads();
    await tick(2000);
    await tick(2000);
    assert.equal(reads() - before, 2);
    gateway.on("GET /api/instance/upkeep", step("done"));
    await tick(2000);
    assert.equal(result.transition.value?.phase, "back");
    before = reads();
    await tick(2000);
    await tick(2000);
    await tick(2000);
    await tick(2000);
    await tick(2000);
    assert.equal(reads() - before, 1);
    await unmount();
  });
}

test("leaving Home reads nothing at once; coming back to it reads at once", async () => {
  const { unmount } = await on("/");
  let before = reads();
  nuxt.route.path = "/boards/b1";
  await settle();
  assert.equal(reads(), before);
  before = reads();
  nuxt.route.path = "/";
  await settle();
  assert.equal(reads(), before + 1);
  await unmount();
});

test("an upkeep never read says why it is not, until a turn reads it; one read once is not taken back by a turn that fails", async () => {
  gateway.on("GET /api/instance/upkeep", () => { throw gateway.failure(422, "library.toml ne se lit pas"); });
  const { result, unmount } = await open();
  assert.match(result.unreadable.value, /library\.toml ne se lit pas/);
  gateway.on("GET /api/instance/upkeep", upkeep("idle"));
  await tick(10_000);
  assert.equal(result.unreadable.value, "");
  gateway.on("GET /api/instance/upkeep", () => { throw gateway.failure(502, "passerelle arrêtée"); });
  await tick(10_000);
  assert.equal(result.unreadable.value, "");
  await unmount();
});
