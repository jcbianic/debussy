import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { useBoardSteward } from "./useBoardSteward.ts";

startEach(import.meta.url);

/** What was read of the conversation: the Director's persona is read once beside it, and is not the conversation. */
const reads = () => gateway.calls.filter((c) => c.path !== "/api/director/persona" && c.path !== "/api/boards");

const talk = (name: string, id: string, archived = false) => ({ name, archived, current: { id, name, status: "done" } });
type Detail = Parameters<typeof useBoardSteward>[0];
const board = (conversations: ReturnType<typeof talk>[], steward = conversations.find((c) => !c.archived)?.current ?? null): Detail =>
  ref({ board: { id: "flux" }, steward, conversations } as never) as Detail;
const noop = async () => undefined;

test("the default is the board's steward; picking a conversation shows it and aims a message at it; begin aims at a new one", async () => {
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]), noop));
  assert.equal(result.selected.value, "steward-flux.2");
  assert.equal(result.target.value, undefined);
  result.open.value = true;
  result.pick("steward-flux");
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value?.id, result.shown.value], ["steward-flux", { conversation: "steward-flux" }, "s1", "s1"]);
  result.begin();
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value, result.shown.value], ["", { new: true }, null, ""]);
  assert.equal(gateway.calls.filter((c) => c.path.startsWith("/api/sessions")).length, 0);   // the conversation is the Session layer's region's to read
  await unmount();
});

test("a new conversation told is the one shown once born", async () => {
  const detail = board([talk("steward-flux", "s1")]);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop));
  result.begin();
  detail.value = board([talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]).value;
  result.open.value = true;
  result.told();
  assert.equal(result.fresh.value, false);
  assert.equal(result.selected.value, "steward-flux.2");
  await unmount();
});

test("closing a conversation posts its outcome by its key, leaves the one shown, then reads the board again; an unknown key asks nothing", async () => {
  gateway.on("POST /api/assignments/assignment%3A7/close", { archived: true, outcome: "dropped" });
  let reloaded = 0;
  const detail = board([{ ...talk("steward-flux", "s1"), key: "assignment:7" } as never]);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, async () => { reloaded++; }));
  result.pick("steward-flux");
  assert.equal(await result.close("assignment:7", "dropped"), true);
  assert.deepEqual(gateway.to("POST /api/assignments/assignment%3A7/close").map((c) => c.body), [{ outcome: "dropped" }]);
  assert.deepEqual([reloaded, result.target.value], [1, undefined]);
  assert.equal(await result.close("assignment:99", "done"), true);   // no such conversation: nothing is asked
  assert.equal(gateway.to("POST /api/assignments/assignment%3A99/close").length, 0);
  await unmount();
});

test("the conversations are walked in the order they are drawn: [ goes to the one above, ] to the one below, and stops at the ends", async () => {
  const detail = board([talk("steward-flux.3", "s3"), talk("steward-flux.2", "s2", true), talk("steward-flux", "s1")], null);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop));
  assert.deepEqual(result.walkable.value.map((c) => c.name), ["steward-flux.3", "steward-flux"]);   // the archived ones are left out unless asked
  result.step(1);   // nothing is shown yet: the first one
  assert.equal(result.selected.value, "steward-flux.3");
  result.step(-1);
  assert.equal(result.selected.value, "steward-flux.3");
  result.step(1);
  assert.equal(result.selected.value, "steward-flux");
  result.step(1);
  assert.equal(result.selected.value, "steward-flux");
  result.archived.value = true;
  result.step(-1);
  assert.equal(result.selected.value, "steward-flux.2");
  assert.equal(result.target.value?.conversation, "steward-flux.2");
  await unmount();
});

test("walking from a new conversation leaves it and shows the first conversation", async () => {
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]), noop));
  result.begin();
  result.step(1);
  assert.deepEqual([result.fresh.value, result.selected.value], [false, "steward-flux.2"]);
  await unmount();
});

test("it tallies the open conversations and those for the Director, and follows the board's next read", async () => {
  const mk = (name: string, awaits: boolean, pending = 0, archived = false) => ({ name, archived, current: { id: name, name, status: "done", awaits, pending } });
  const detail = board([mk("a", true), mk("b", true), mk("c", false), mk("d", true, 0, true), { name: "e", archived: false, current: null }] as never);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop));
  assert.deepEqual(result.tally.value, { open: 4, yours: 2 });
  detail.value = { ...detail.value, conversations: [mk("a", false, 1), mk("b", true), mk("c", false), mk("d", true, 0, true), { name: "e", archived: false, current: null }] } as never;
  assert.deepEqual(result.tally.value, { open: 4, yours: 1 });
  await unmount();
});

test("the default steward's persona is read without opening the panel, and is null with no steward or when the read fails", async () => {
  const owned = ref({ board: { id: "flux" }, steward: { id: "s1", name: "steward-flux", status: "done", owner: "assignment:7" }, conversations: [] } as never) as Detail;
  gateway.on("GET /api/assignments/assignment%3A7/persona", { id: "lead", name: "Ravel", has_face: true, function: "handler" });
  const one = await mountComposable(() => useBoardSteward(owned, noop));
  await tick(0);
  assert.equal(one.result.open.value, false);
  assert.equal(one.result.stewardPersona.value?.name, "Ravel");
  await one.unmount();

  gateway.calls.length = 0;
  const none = await mountComposable(() => useBoardSteward(board([]), noop));
  await tick(0);
  assert.equal(none.result.stewardPersona.value, null);
  assert.equal(reads().length, 0);
  await none.unmount();
});

test("a request's handler is the conversation shown in place of the steward's, and picking a conversation brings the steward's back", async () => {
  gateway.on("GET /api/boards", { boards: [{ id: "sep3ey", is_self: true }], total: 1 });
  gateway.on("GET /api/cards", { cards: [{ id: 212 }], total: 1, activity: { 212: { handler: "s-212" } }, board_name: "", state_label: "" });
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  result.open.value = true;
  await settle();
  assert.equal(result.shown.value, "s1");
  result.evolution.pick(result.evolution.requests.value[0]!);
  await settle();
  assert.equal(result.shown.value, "s-212");
  result.pick("steward-flux");
  await settle();
  assert.deepEqual([result.evolution.mode.value, result.shown.value], ["talk", "s1"]);
  await unmount();
});

test("a field started for the steward (the guard asked from the Veille) opens the panel once: closed, the start is let go and no reopening brings it back", async () => {
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  result.start("Demande une garde.");
  await tick(0);
  assert.deepEqual([result.open.value, result.prefill.value], [true, "Demande une garde."]);
  result.open.value = false;
  await tick(0);
  assert.equal(result.prefill.value, "");
  result.open.value = true;
  await tick(0);
  assert.equal(result.prefill.value, "");
  await unmount();
});
