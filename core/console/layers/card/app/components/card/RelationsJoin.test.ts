import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import RelationsJoin from "./RelationsJoin.vue";

startEach(import.meta.url);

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
  const said = async (session: object) => {
    const { find, unmount } = await open({}, session);
    const drawn = { archived: !!find("[data-test=join-archived]"), help: find("textarea")?.getAttribute("placeholder") };
    unmount();
    return drawn;
  };
  assert.ok((await said({ archived: true })).archived);
  assert.notEqual((await said({})).help, (await said({ status: "running" })).help);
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

test("341:C4 the star's panel unfolds the same call whole, through the same region", async () => {
  const content = Array.from({ length: 60 }, (_, i) => `row ${i}`).join("\n");
  serve();
  gateway.on("GET /api/sessions/s2", { session: { id: "s2", name: "d1", status: "idle", owner: "director" }, runs: [{ id: "r1", n: 1, status: "done", started_at: "2026-01-01T00:00:00Z", ended_at: "2026-01-01T00:01:00Z", cost_usd: 0, models: [], turns: 1 }], messages: [] });
  gateway.on("GET /api/sessions/s2/trace", { runs: [{ n: 1, id: "r1", steps: [
    { say: "", say_size: 0, say_cut: false, tool: { name: "Write", arg: "/w/a.py", output: "ok", ok: true, input_size: content.length + 30, input_cut: true, output_size: 2, output_cut: false } },
  ] }] });
  gateway.on("GET /api/sessions/s2/verbatim", { session: "s2", runs: [{ n: 1, id: "r1", read: true, told: [], result: "", steps: [{ i: 0, say: "", tool: { name: "Write", input: { file_path: "/w/a.py", content }, output: "ok", ok: true, at: "" } }] }] });
  const { find } = await mount(RelationsJoin, props());
  await settle();
  (find(".work__line") as HTMLElement).click();
  await settle();
  (find(".call__line") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("GET /api/sessions/s2/verbatim").map((c) => c.query), [{ run: 1, step: 0 }]);
  assert.equal(find("[data-test=input-block] pre")?.textContent, content);
});
