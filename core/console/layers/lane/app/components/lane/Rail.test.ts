import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LaneDetail } from "../../utils/lanes.ts";
import Rail from "./Rail.vue";

const moves = [{ state: "building", label: "En construction", refused: "" }, { state: "ready", label: "Prête", refused: "il faut toutes les lanes atterries" }];
const detail = (archived_at: string | null = null, more: Partial<LaneDetail> = {}): LaneDetail => ({
  lane: { id: "1.8.0", board: "flux", type: "release", title: "La 1.8.0", brief: "", state: "scope", state_label: "Scope", destination: "", branch: "release/1.8.0", created_at: "2026-11-10T09:30:00Z", archived_at },
  activity: { word: "manual", since: "", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, progress: "", progress_at: "" }, sessions: [], orchestrator: null, type: null, journal: [], cards: [], moves: archived_at ? [] : moves, ...more,
});
const props = (d = detail()) => ({ detail: d, busy: false, failure: "" });
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;
const tick = () => new Promise((r) => setTimeout(r));

test("a lane is offered the states its board offers, one it refuses greyed out with its reason, and asks for the one chosen", async () => {
  const { find, emitted } = await mount(Rail, props());
  const pick = find("[data-test=lane-move]") as HTMLSelectElement;
  assert.deepEqual([...pick.options].map((o) => [o.textContent, o.disabled]), [["déplacer vers…", false], ["En construction", false], ["Prête — il faut toutes les lanes atterries", true]]);
  pick.value = "building";
  pick.dispatchEvent(new Event("change"));
  await tick();
  button(find, "moves-submit")!.click();
  assert.deepEqual(emitted.state, [["building"]]);
});

test("a lane to which its board offers no move says so, and offers no menu", async () => {
  const { find } = await mount(Rail, props(detail(null, { moves: [] })));
  assert.equal(find("[data-test=lane-move]"), null);
  assert.equal(find("[data-test=lane-stuck]")!.textContent, "Aucun déplacement n'est proposé.");   // true whatever the reason: it says no more than the brick did
});

test("a lane is archived through BaseArchive, which asks the reason, and the reason goes with the archiving", async () => {
  const { find, set, emitted } = await mount(Rail, props());
  button(find, "archive")!.click();
  await set({});
  const why = find("[data-test=archive-reason]") as HTMLInputElement;
  assert.equal(why.getAttribute("placeholder"), "Pourquoi ? (facultatif)");
  why.value = "abandonnée";
  why.dispatchEvent(new Event("input"));
  await tick();
  button(find, "archive-confirm")!.click();
  assert.deepEqual(emitted.archive, [["abandonnée"]]);
});

test("an archived lane says that its state no longer changes, and can be neither moved nor archived again", async () => {
  const { find } = await mount(Rail, props(detail("2026-11-10T10:00:00Z")));
  assert.match(find("[data-test=lane-frozen]")!.textContent!, /son état ne change plus/);
  assert.equal(find("[data-test=lane-move]"), null);
  assert.equal(find("[data-test=lane-stuck]"), null);
  assert.equal(button(find, "archive"), null);
});

test("the brick's refusal is shown, and only when there is one", async () => {
  const { find, set } = await mount(Rail, props());
  assert.equal(find("[role=alert]"), null);
  await set({ failure: "la lane 1.8.0 est archivée : son état ne change plus" });
  assert.match(find("[role=alert]")!.textContent!, /la lane 1\.8\.0 est archivée/);
});

const orchestrator = { id: "s1", name: "lane-1.8.0", status: "idle" } as unknown as LaneDetail["orchestrator"];
const declared = { id: "release", label: "Release", states: [], birth: "scope", sources: {}, artifacts: [], decisions: [], journal: [], orchestrator: { function: "lane-master", agents: [] }, branch: "release", wake: [] } as unknown as LaneDetail["type"];

test("a lane whose type declares an orchestrator offers to start it with a first message, and says it costs nothing until then", async () => {
  const { find, emitted } = await mount(Rail, props(detail(null, { type: declared })));
  assert.match(find("[data-test=lane-unstarted]")!.textContent!, /le premier message le démarre/);
  assert.equal(find("[data-test=lane-orchestrator]"), null);
  assert.equal(find("[data-test=composer] button[type=submit]")!.textContent, "Le lancer");
  (find("[data-test=composer]") as HTMLFormElement).dispatchEvent(new Event("submit"));
  assert.equal(emitted.tell?.length, 1);
});

test("a started orchestrator leads to its session by its id, with its status, and is spoken to", async () => {
  const { find } = await mount(Rail, props(detail(null, { type: declared, orchestrator })));
  assert.equal(find("[data-test=lane-orchestrator] a")!.getAttribute("href"), "/observability/sessions/s1");   // by its id, never its name
  assert.equal(find("[data-test=lane-orchestrator] a")!.textContent, "lane-1.8.0");
  assert.equal(find("[data-test=lane-unstarted]"), null);
  assert.equal(find("[data-test=composer] button[type=submit]")!.textContent, "Lui parler");
});

test("a type that declares no orchestrator says the lane moves by hand, and offers no message", async () => {
  const { find } = await mount(Rail, props(detail(null, { type: null })));
  assert.match(find("[data-test=lane-no-orchestrator]")!.textContent!, /avance à la main/);
  assert.equal(find("[data-test=lane-tell]"), null);
});

test("what the lane is doing: its activity, its last progress and what its sessions cost; and the sessions it owns", async () => {
  const activity = { word: "idle", since: "", late: false, orchestrator: "s1", orchestrator_name: "lane-1.8.0", active: 0, cost_usd: 1.5, progress: "Le scope est posé", progress_at: "" } as LaneDetail["activity"];
  const sessions = [{ id: "s1", name: "lane-1.8.0", status: "idle" }] as unknown as LaneDetail["sessions"];
  const { find } = await mount(Rail, props(detail(null, { activity, sessions })));
  const facts = find("[data-test=lane-activity]")!.textContent!;
  assert.match(facts, /Avancement/);
  assert.match(facts, /Le scope est posé/);
  assert.match(facts, /\$1\.50/);
  assert.equal(find("[data-test=lane-sessions] a")!.getAttribute("href"), "/observability/sessions/s1");
});
