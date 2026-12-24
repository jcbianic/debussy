import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach, tick } from "../../../../test/composable.ts";
import { usePlanIntake } from "./usePlanIntake.ts";
import { PLAN_NEW_FEATURE } from "../utils/plan.ts";
import { usePlanTriage } from "./usePlanTriage.ts";

startEach(import.meta.url);

const idea = (n: number, title: string, more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "", group: "", type: "", triage: "raw", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-12-01T10:00:00Z", created_by: "director", created_by_name: "director", ...more });
const CHOSEN = { board: "b1", type: "feature" };
const board = (id: string, name: string, types: string[], more: Record<string, unknown> = {}) => ({ id, name, problem: "", post: false, types: types.map((t) => ({ id: t, label: t })), ...more });

function serve(raw: ReturnType<typeof idea>[]) {
  const live = [...raw];
  const view = () => ({ cut: { columns: "horizon", rows: "none", scope: "all" }, columns: [], triage: live });
  gateway.on("GET /api/plan", view);
  gateway.on("GET /api/plan/issues", { issues: [], failure: "" });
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

test("the form of an idea without a board chooses none, and `rank` (the key R) sends nothing until a board and a type are; a board's only type is taken", async () => {
  serve([idea(1, "A", { brief: "Pour le tri" })]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  assert.deepEqual({ ...result.form.value }, { board: "", type: "", brief: "Pour le tri" });
  assert.equal(await result.rank(), false);
  result.form.value = { ...result.form.value, board: "b1" };
  await settle();
  assert.equal(result.form.value.type, "", "two types: the Director chooses");
  assert.equal(await result.rank(), false);
  assert.equal(gateway.to("POST /api/plan/changes").length, 0);
  result.form.value = { ...result.form.value, board: "b2" };
  await settle();
  assert.equal(result.form.value.type, "page");
  await unmount();
});

test("ranking sends the board, the type and the brief as a ready triage, reads again, and makes no card", async () => {
  const live = serve([idea(1, "A", { ...CHOSEN, brief: "b" }), idea(2, "B")]);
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
  await result.drop();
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
  await result.undo();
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
  serve([idea(1, "A", CHOSEN)]);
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
  assert.equal(result.first.value, false);
  await unmount();
});

test("an empty plan where nothing was decided is a first use", async () => {
  serve([]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  assert.equal(result.first.value, true);
  await unmount();
});

const issue = (n: number, title: string) => ({ source: `acme/produit#${n}`, number: n, title, body: "", url: "", board: "b1", group: "backlog", card: null });

test("the issues are read once on opening, never on a tick of the ledger, and again only when asked, then GitHub is asked anew", async () => {
  serve([idea(1, "A")]);
  gateway.on("GET /api/plan/issues", () => ({ issues: [issue(12, "Le tableau")], failure: "" }));
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await settle();
  assert.equal(gateway.to("GET /api/plan/issues").length, 1);
  assert.deepEqual(gateway.to("GET /api/plan/issues")[0]!.query ?? {}, { fresh: false });
  assert.deepEqual(result.issues.value?.map((i) => i.title), ["Le tableau"]);
  await tick(60_000);
  assert.equal(gateway.to("GET /api/plan/issues").length, 1);
  await result.reread();
  assert.equal(gateway.to("GET /api/plan/issues").length, 2);
  assert.deepEqual(gateway.to("GET /api/plan/issues")[1]!.query, { fresh: true });
  await unmount();
});

test("taking an issue makes it a raw intake in front, and the issues are read again without asking GitHub anew", async () => {
  const live = serve([idea(1, "A")]);
  let offered = [issue(12, "Le tableau")];
  gateway.on("GET /api/plan/issues", () => ({ issues: offered, failure: "" }));
  gateway.on("POST /api/plan/issues", () => { offered = []; live.push(idea(2, "Le tableau", { source: "issue:acme/produit#12" })); return live[1]; });
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await settle();
  await result.take(result.issues.value![0]!);
  assert.deepEqual(gateway.to("POST /api/plan/issues")[0]!.body, { board: "b1", group: "backlog", number: 12 });
  assert.equal(result.current.value?.title, "Le tableau");
  assert.deepEqual(result.issues.value, []);
  assert.equal(gateway.to("GET /api/plan/issues").every((c) => (c.query as { fresh: boolean }).fresh === false), true);
  await unmount();
});

test("when GitHub fails, the failure is kept and the ideas are still there", async () => {
  serve([idea(1, "A")]);
  gateway.on("GET /api/plan/issues", { issues: [], failure: "gh auth login" });
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await settle();
  assert.equal(result.issuesFailure.value, "gh auth login");
  assert.deepEqual(result.intakes.value.map((i) => i.title), ["A"]);
  await unmount();
});

test("z does not undo an arming, and an armed intake is not a target of a merge", async () => {
  const live = serve([idea(1, "A")]);
  const armed = idea(5, "Armée", { triage: "ready", card: 12, progress: { card: 12, phase: "working", state: "framing", column: "", word: "", sub_done: 0, sub_failed: 0, sub_total: 0 } });
  const free = idea(6, "Libre", { triage: "ready" });
  gateway.on("GET /api/plan", () => ({ cut: { columns: "horizon", rows: "none", scope: "all" }, triage: live, columns: [{ key: "live", live: true, tiles: [{ kind: "intake", intake: armed }] }, { key: "", tiles: [{ kind: "intake", intake: free }] }] }));
  gateway.on("GET /api/plan/intakes/6/arming", { key: "intake:6", board: "b1", board_name: "Debussy", capacity: 0, running: 0, queued: 0, full: false, paused: false, addressee: "", addressee_name: "", runner_name: "", absent: "", received: [] });
  gateway.on("POST /api/plan/intakes/6/arm", { id: 13, title: "Libre", board: "b1" });
  const { result, unmount } = await mountComposable(() => ({ triage: usePlanTriage(), intake: usePlanIntake() }));
  await result.triage.ready;
  assert.deepEqual(result.triage.targets.value.map((i) => i.title), ["Libre"]);
  await result.intake.open("intake:6");
  await result.intake.confirm();
  await result.triage.undo();
  assert.equal(gateway.to("POST /api/plan/changes").length, 0);
  await unmount();
});

const FEATURES = [{ key: "feature:1", title: "Planifier", destination: "x", horizon: "now", intakes: [], progress: { total: 0, done: 0, failed: 0, working: 0, to_arm: 0 } }];

test("ranking into a feature sends the triage, then the attachment, and one undo gives back both, the attachment first", async () => {
  const live = serve([idea(1, "A", { ...CHOSEN, brief: "b" })]);
  gateway.on("GET /api/plan", () => ({ cut: {}, columns: [{ key: "now", tiles: FEATURES.map((feature) => ({ kind: "feature", feature })) }], triage: live }));
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => {
    const { key, change } = call.body as { key: string; change: { kind: string } };
    if (change.kind === "triaged") live.splice(0, 1);
    return { key, before: change.kind === "attached" ? { kind: "attached", feature: "" } : { kind: "triaged", triage: "raw" }, after: change };
  });
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  assert.deepEqual(result.features.value.map((f) => f.title), ["Planifier"]);
  result.feature.value = { feature: "feature:1", title: "", destination: "" };
  await result.rank();
  assert.deepEqual(gateway.to("POST /api/plan/changes").map((c) => (c.body as { change: { kind: string } }).change.kind), ["triaged", "attached"]);
  assert.deepEqual((gateway.to("POST /api/plan/changes")[1]!.body as { change: unknown }).change, { kind: "attached", feature: "feature:1" });
  await result.undo();
  assert.deepEqual(gateway.to("POST /api/plan/changes").slice(2).map((c) => (c.body as { change: unknown }).change), [{ kind: "attached", feature: "" }, { kind: "triaged", triage: "raw" }]);
  await unmount();
});

test("ranking into a new feature makes it first, with its destination, and attaches the intake to it", async () => {
  serve([idea(1, "A", { ...CHOSEN, brief: "b" })]);
  gateway.on("POST /api/plan/features", () => ({ ...FEATURES[0]!, key: "feature:7", title: "Neuve" }));
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  result.feature.value = { feature: PLAN_NEW_FEATURE, title: "Neuve", destination: "Là où ça mène" };
  await result.rank();
  assert.deepEqual(gateway.to("POST /api/plan/features")[0]!.body, { title: "Neuve", destination: "Là où ça mène" });
  assert.deepEqual((gateway.to("POST /api/plan/changes")[1]!.body as { change: unknown }).change, { kind: "attached", feature: "feature:7" });
  await unmount();
});

test("ranking with no feature sends the triage alone", async () => {
  serve([idea(1, "A", { ...CHOSEN, brief: "b" })]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await result.rank();
  assert.equal(gateway.to("POST /api/plan/changes").length, 1);
  assert.equal(gateway.to("POST /api/plan/features").length, 0);
  await unmount();
});

test("424:C4 ranking to a Director sends the addressee after the triage, and one undo gives back the former one first", async () => {
  const live = serve([idea(1, "A", { ...CHOSEN, brief: "b", addressee: "alma" })]);
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => {
    const { key, change } = call.body as { key: string; change: { kind: string } };
    if (change.kind === "triaged") live.splice(0, 1);
    return { key, before: change.kind === "addressed" ? { kind: "addressed", addressee: "alma" } : { kind: "triaged", triage: "raw" }, after: change };
  });
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  result.addressee.value = "boris";
  await result.rank();
  await result.undo();
  assert.deepEqual(gateway.to("POST /api/plan/changes").map((c) => (c.body as { change: unknown }).change).slice(1), [
    { kind: "addressed", addressee: "boris" }, { kind: "addressed", addressee: "alma" }, { kind: "triaged", triage: "raw" },
  ]);
  await unmount();
});

test("491:C6 an idea noted in a scope of one board is sent with it; in a wider one, without; the form proposes the board of the scope", async () => {
  serve([idea(1, "A")]);
  gateway.on("POST /api/plan/ideas", (call: { body?: unknown }) => idea(9, "Nouvelle", { board: (call.body as { board?: string }).board ?? "" }));
  const { result, unmount } = await mountComposable(() => usePlanTriage({ columns: "horizon", rows: "none", scope: "all", boards: ["b2"] }));
  await result.ready;
  assert.equal(result.form.value.board, "b2");
  await result.capture({ title: "Nouvelle", brief: "" });
  assert.deepEqual(gateway.to("POST /api/plan/ideas")[0]!.body, { title: "Nouvelle", brief: "", board: "b2" });
  assert.equal(gateway.to("GET /api/plan")[0]!.query?.board, "b2");
  await unmount();
  const wide = await mountComposable(() => usePlanTriage({ columns: "horizon", rows: "none", scope: "all", boards: ["b1", "b2"] }));
  await wide.result.ready;
  await wide.result.capture({ title: "Autre", brief: "" });
  assert.deepEqual(gateway.to("POST /api/plan/ideas")[1]!.body, { title: "Autre", brief: "" });
  await wide.unmount();
});

test("491:C6 an address that changes without changing the scope leaves the form as typed", async () => {
  serve([idea(1, "A")]);
  const address = ref(0);
  const { result, unmount } = await mountComposable(() => usePlanTriage(() => ({ columns: "horizon", rows: "none", scope: "all", boards: address.value >= 0 ? ["b2"] : [] })));
  await result.ready;
  result.form.value = { ...result.form.value, brief: "en cours de saisie" };
  address.value++;
  await settle();
  assert.equal(result.form.value.brief, "en cours de saisie");
  await unmount();
});

/** An intake as an agent made it precise since the form was filled with it. */
const PRECISE = { board: "b1", type: "bug", brief: "le brief précisé", feature: "feature:2", addressee: "alma" };
const written = (result: ReturnType<typeof usePlanTriage>) => ({ ...result.form.value, feature: result.feature.value.feature, addressee: result.addressee.value });

test("an intake that says something else while it is in front is followed by the form, and ranked as it is now", async () => {
  const live = serve([idea(1, "A", { ...CHOSEN, brief: "le brief d'avant" })]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  live[0] = idea(1, "A", PRECISE);
  await result.refresh();
  assert.deepEqual(written(result), PRECISE);
  await result.rank();
  assert.deepEqual(gateway.to("POST /api/plan/changes").map((c) => c.body), [{ key: "intake:1", change: { kind: "triaged", triage: "ready", board: "b1", type: "bug", brief: "le brief précisé" } }], "neither its addressee nor its feature are given back what they were");
  await unmount();
});

for (const [what, wrote] of Object.entries({
  "its brief": { brief: "en cours de saisie" }, "its type": { type: "feature" }, "its board": { board: "b2", type: "page" }, "its feature": { feature: PLAN_NEW_FEATURE }, "its addressee": { addressee: "jo" },
})) test(`what the Director wrote of an intake, ${what}, is kept when it says something else, and the rest follows`, async () => {
  const live = serve([idea(1, "A", { board: "b1", type: "", brief: "le brief d'avant" })]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  const { feature, addressee, ...form } = { ...written(result), ...wrote };
  result.form.value = form;
  result.feature.value = { ...result.feature.value, feature };
  result.addressee.value = addressee;
  result.dropping.value = true;
  live[0] = idea(1, "A", PRECISE);
  await result.refresh();
  assert.deepEqual(written(result), { ...PRECISE, ...wrote });
  assert.equal(result.dropping.value, true, "what is open stays open");
  await unmount();
});

const offered = () => nuxt.toasts.filter((t) => t.open !== false);

test("633:C8 after two decisions a single « Annuler » is open, and it undoes the second; `z` takes it off", async () => {
  serve([idea(1, "A"), idea(2, "B")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await result.clarify();
  await result.clarify();
  assert.deepEqual(offered().map((t) => t.actions?.[0]?.label), ["Annuler"]);
  offered()[0]!.actions![0]!.onClick!();
  await settle();
  assert.equal((gateway.to("POST /api/plan/changes")[2]!.body as { key: string }).key, "intake:2");
  await result.undo();
  assert.deepEqual(offered().map((t) => t.actions), [undefined]);
  await unmount();
});

test("633:C7 an undo is confirmed, one that failed is not", async () => {
  serve([idea(1, "A")]);
  const { result, unmount } = await mountComposable(() => usePlanTriage());
  await result.ready;
  await result.clarify();
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(409, "trop tard"); });
  await result.undo();
  assert.deepEqual(offered().map((t) => t.actions?.length), [1]);
  gateway.on("POST /api/plan/changes", { key: "intake:1", before: {}, after: {} });
  await result.undo();
  assert.deepEqual(offered().map((t) => t.title), ["Décision annulée."]);
  await unmount();
});
