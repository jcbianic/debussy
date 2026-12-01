import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { usePlanTriage } from "./usePlanTriage.ts";

startEach(import.meta.url);

const idea = (n: number, title: string, more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "", group: "", type: "", triage: "raw", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-12-01T10:00:00Z", created_by: "director", created_by_name: "director", ...more });
const board = (id: string, name: string, types: string[], more: Record<string, unknown> = {}) => ({ id, name, problem: "", post: false, types: types.map((t) => ({ id: t, label: t })), ...more });

/** A plan whose raw intakes are `raw`, and a gateway that keeps the decisions it is sent, answering each with the change that undoes it. */
function serve(raw: ReturnType<typeof idea>[]) {
  const live = [...raw];
  const view = () => ({ cut: { columns: "horizon", rows: "none", scope: "all" }, columns: [], triage: live });
  gateway.on("GET /api/plan", view);
  gateway.on("GET /api/boards", { boards: [board("b1", "Debussy", ["feature", "bug"]), board("b2", "Site", ["page"]), board("b3", "Cassé", ["x"], { problem: "illisible" })], total: 3, pending: [], unloaded: [] });
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => {
    const { key, change } = call.body as { key: string; change: { kind: string } };
    const at = live.findIndex((i) => i.key === key);
    live.splice(at, 1);
    return { key, before: { kind: "triaged", triage: "raw" }, after: change };
  });
  return live;
}

test("it reads the intakes still raw, the first being the one in front, and the boards that can take a card", async () => {
  serve([idea(1, "Premier"), idea(2, "Second")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  assert.deepEqual(result.intakes.value.map((i) => i.title), ["Premier", "Second"]);
  assert.equal(result.current.value?.title, "Premier");
  assert.deepEqual(result.boards.value.map((b) => b.name), ["Debussy", "Site"]);
  await unmount();
});

test("j and k move the choice and stop at the ends", async () => {
  serve([idea(1, "A"), idea(2, "B")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  result.move(1); result.move(1);
  assert.equal(result.current.value?.title, "B");
  result.move(-1); result.move(-1);
  assert.equal(result.current.value?.title, "A");
  await unmount();
});

test("the form starts on the first board and its first type, with the brief of the idea", async () => {
  serve([idea(1, "A", { brief: "Pour le tri" })]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  assert.deepEqual({ ...result.form.value }, { board: "b1", type: "feature", brief: "Pour le tri" });
  result.form.value = { ...result.form.value, board: "b2" };
  await settle();
  assert.equal(result.form.value.type, "page");   // the types are the board's
  await unmount();
});

test("ranking sends the board, the type and the brief as a ready triage, reads again, and makes no card", async () => {
  const live = serve([idea(1, "A", { brief: "b" }), idea(2, "B")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await result.rank();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "intake:1", change: { kind: "triaged", triage: "ready", board: "b1", type: "feature", brief: "b" } });
  assert.equal(live.length, 1);
  assert.equal(result.current.value?.title, "B");
  assert.equal(gateway.calls.some((c) => c.path.startsWith("/api/cards")), false);
  await unmount();
});

test("making it precise sends triaged unclear; dropping needs a motive; merging names the intake it joins", async () => {
  serve([idea(1, "A"), idea(2, "B"), idea(3, "C"), idea(4, "D")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await result.clarify();
  assert.deepEqual((gateway.to("POST /api/plan/changes")[0]!.body as { change: unknown }).change, { kind: "triaged", triage: "unclear" });
  result.dropping.value = true;
  await result.drop();   // no motive: nothing is sent
  assert.equal(gateway.to("POST /api/plan/changes").length, 1);
  result.motive.value = { id: "scope", note: "pas de calendrier" };
  await result.drop();
  assert.deepEqual((gateway.to("POST /api/plan/changes")[1]!.body as { change: unknown }).change, { kind: "dropped", reason: "Hors périmètre : pas de calendrier" });
  assert.equal(result.dropping.value, false);
  await result.merge("intake:4");
  assert.deepEqual(gateway.to("POST /api/plan/changes")[2]!.body, { key: "intake:3", change: { kind: "merged", into: "intake:4" } });
  await unmount();
});

test("undo sends the change that undoes the last decision, and each decision tells it in a toast", async () => {
  serve([idea(1, "A")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await result.clarify();
  assert.match(nuxt.toasts.at(-1)!.title, /à préciser/);
  await result.undo();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[1]!.body, { key: "intake:1", change: { kind: "triaged", triage: "raw" } });
  await result.undo();   // nothing left to undo: nothing is sent
  assert.deepEqual(gateway.to("POST /api/plan/changes").map((c) => (c.body as { key: string }).key), ["intake:1", "intake:1"]);
  await unmount();
});

test("an idea noted is sent as such, and becomes the one in front", async () => {
  const live = serve([idea(1, "A")]);
  gateway.on("POST /api/plan/ideas", (call: { body?: unknown }) => { const made = idea(9, (call.body as { title: string }).title); live.unshift(made); return made; });
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  result.move(0);
  assert.equal(await result.capture({ title: "Neuve", brief: "" }), true);
  assert.deepEqual(gateway.to("POST /api/plan/ideas")[0]!.body, { title: "Neuve", brief: "" });
  assert.equal(result.current.value?.title, "Neuve");
  await unmount();
});

test("a refusal of the gateway is told, and nothing is undone", async () => {
  serve([idea(1, "A")]);
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(422, "une entrée prête a un board, un type et un brief", "NOT_READY"); });
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await result.rank();
  assert.equal(result.failure.value, "une entrée prête a un board, un type et un brief");
  await result.undo();
  assert.equal(gateway.to("POST /api/plan/changes").length, 1);
  await unmount();
});

test("a plan whose intakes are all sorted, here, is not a first use", async () => {
  serve([idea(1, "A")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  assert.equal(result.first.value, false);
  await result.clarify();
  assert.equal(result.intakes.value.length, 0);
  assert.equal(result.first.value, false);   // decided here: it is « all sorted »
  await unmount();
});

test("an empty plan where nothing was decided is a first use", async () => {
  serve([]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  assert.equal(result.first.value, true);
  await unmount();
});
