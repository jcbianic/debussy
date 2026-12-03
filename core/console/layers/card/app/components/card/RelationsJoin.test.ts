import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import RelationsJoin from "./RelationsJoin.vue";

startEach(import.meta.url);

// The panel reads its party's session through the Session layer's region, on the fake gateway.
const serve = (session: Record<string, unknown> = {}) => {
  gateway.on("GET /api/sessions/s2", { session: { id: "s2", name: "d1", status: "idle", owner: "director", ...session }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s2/trace", { runs: [] });
  gateway.on("POST /api/sessions/s2/messages", { ok: true });
};
const props = (more = {}) => ({ name: "d1", session: "s2", replay: false, ...more });
const open = async (more = {}, session = {}) => { serve(session); const m = await mount(RelationsJoin, props(more)); await settle(); return m; };

test("the panel says whose conversation it is, links to its session's page, reads the session, draws its composer", async () => {
  const { find } = await open();
  assert.equal(find("[data-test=join-name]")!.textContent, "d1");
  assert.equal(find("[data-test=join-page]")!.getAttribute("href"), "/observability/sessions/s2");
  assert.equal(gateway.to("GET /api/sessions/s2").length, 1);
  assert.ok(find("textarea[data-test=message]"), "the composer");
  assert.equal(find("[data-test=join-archived]"), null);
  assert.equal(find("[data-test=join-reading]"), null);
});

test("what is written goes to the session's messages", async () => {
  const { find } = await open();
  const f = find("textarea") as HTMLTextAreaElement;
  f.value = "salut";
  f.dispatchEvent(new Event("input"));
  await nextTick();
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(gateway.to("POST /api/sessions/s2/messages")[0]!.body, { text: "salut", files: [] });
});

test("an archived session says that a message wakes it; a run under way changes the composer's help", async () => {
  assert.ok((await open({}, { archived: true })).find("[data-test=join-archived]"));
  const idle = (await open()).find("textarea")!.getAttribute("placeholder");
  const live = (await open({}, { status: "running" })).find("textarea")!.getAttribute("placeholder");
  assert.notEqual(idle, live);
});

test("× asks to close", async () => {
  const { find, emitted } = await open();
  find("[data-test=join-close]")!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.equal(emitted.close!.length, 1);
});

test("Escape closes the panel and goes no further, unless a field already took it", async () => {
  const { find, emitted } = await open();
  let reached = 0;
  document.body.addEventListener("keydown", () => { reached += 1; });
  find("textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  assert.equal(emitted.close!.length, 1);
  assert.equal(reached, 0);
  const taken = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
  taken.preventDefault();
  find("textarea")!.dispatchEvent(taken);
  assert.equal(emitted.close!.length, 1);
});

test("the composer takes the focus on opening, but not on a touch screen", async () => {
  const first = await open();
  assert.equal(document.activeElement, first.find("textarea"));
  first.unmount();
  const was = globalThis.matchMedia;
  globalThis.matchMedia = ((q: string) => ({ matches: q.includes("coarse"), addEventListener() {}, removeEventListener() {} })) as never;
  try {
    const touch = await open();
    assert.notEqual(document.activeElement, touch.find("textarea"));
  } finally { globalThis.matchMedia = was; }
});

test("it says now only in a replay", async () => {
  assert.equal((await open()).find("[data-test=join-now]"), null);
  assert.ok((await open({ replay: true })).find("[data-test=join-now]"));
});
