// The region on the fake gateway: it reads the plan, draws the intakes to sort and the one in front, decides through its composable, and
// reads again. No card is born: nothing is asked of /api/cards.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import TriageRegion from "./TriageRegion.vue";

startEach(import.meta.url);

const idea = (n: number, title: string, brief = "") =>
  ({ key: `intake:${n}`, source: "idea", title, brief, board: "", group: "", type: "", triage: "raw", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director" });
const BOARDS = { boards: [{ id: "b1", name: "Debussy", problem: "", post: false, types: [{ id: "feature", label: "feature" }] }] };

function serve(raw: ReturnType<typeof idea>[]) {
  const live = [...raw];
  gateway.on("GET /api/plan", () => ({ cut: {}, columns: [{ key: "", tiles: live.map((intake) => ({ kind: "intake", intake })) }], triage: live }));
  gateway.on("GET /api/boards", BOARDS);
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => { live.splice(live.findIndex((i) => i.key === (call.body as { key: string }).key), 1); return { key: "x", before: { kind: "triaged", triage: "raw" }, after: {} }; });
  return live;
}
const region = async (props: Record<string, unknown> = { capturing: false }) => { const m = await mount(TriageRegion, props); await settle(); return m; };

test("with nothing at all, it welcomes a first use and offers to note an idea", async () => {
  serve([]);
  const { find, emitted } = await region();
  assert.match(find("[data-test=plan-empty-first]")!.textContent ?? "", /Rien n'arrive encore ici/);
  (find("[data-test=plan-empty-capture]") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:capturing"], [[true]]);
});

test("the intakes to sort are listed, the first in front with its title and its brief", async () => {
  serve([idea(1, "Premier", "Le brief du premier"), idea(2, "Second")]);
  const { find, findAll } = await region();
  assert.equal(findAll("[data-test=plan-intake]").length, 2);
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Premier/);
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Le brief du premier/);
});

test("choosing another row brings it in front", async () => {
  serve([idea(1, "Premier"), idea(2, "Second")]);
  const { find, findAll } = await region();
  (findAll("[data-test=plan-intake]")[1] as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Second/);
});

test("ranking sends the form as a ready triage, the intake leaves the list, and no card is asked for", async () => {
  serve([idea(1, "Premier", "Un brief"), idea(2, "Second")]);
  const { find, findAll } = await region();
  (find("[data-test=plan-rank]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "intake:1", change: { kind: "triaged", triage: "ready", board: "b1", type: "feature", brief: "Un brief" } });
  assert.equal(findAll("[data-test=plan-intake]").length, 1);
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Second/);
  assert.equal(gateway.calls.some((c) => c.path.startsWith("/api/cards")), false);
});

test("dropping asks for a motive first, then sends it", async () => {
  serve([idea(1, "Premier")]);
  const { find } = await region();
  (find("[data-test=plan-drop]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/plan/changes").length, 0);
  (find("[data-test=plan-motive-scope]") as HTMLButtonElement).click();
  await settle();
  (find("[data-test=plan-drop-submit]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual((gateway.to("POST /api/plan/changes")[0]!.body as { change: unknown }).change, { kind: "dropped", reason: "Hors périmètre" });
});

test("once every intake is sorted, it says so and leads to the road", async () => {
  serve([idea(1, "Seule")]);
  const { find } = await region();
  (find("[data-test=plan-clarify]") as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=plan-empty-done]")!.textContent ?? "", /Tout est trié/);
  assert.equal((find("[data-test=plan-empty-road]") as HTMLAnchorElement).getAttribute("href"), "/plan?vue=route");
});

test("a refusal of the plan is told, and the intake stays", async () => {
  serve([idea(1, "Premier")]);
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(422, "une entrée prête a un board, un type et un brief"); });
  const { find, findAll } = await region();
  (find("[data-test=plan-rank]") as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=plan-failure]")!.textContent ?? "", /un board, un type et un brief/);
  assert.equal(findAll("[data-test=plan-intake]").length, 1);
});
