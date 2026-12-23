import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { useState } from "../../../../test/nuxt.ts";
import { useBoardSteward } from "./useBoardSteward.ts";

startEach(import.meta.url);

const reads = () => gateway.calls.filter((c) => c.path !== "/api/director/persona");

const talk = (name: string, id: string, archived = false) => ({ name, key: `k-${id}`, archived, current: { id, name, status: "done" } });
type Detail = Parameters<typeof useBoardSteward>[0];
const board = (conversations: ReturnType<typeof talk>[], steward = conversations.find((c) => !c.archived)?.current ?? null): Detail => {
  gateway.on("GET /api/boards/flux/steward", conversations);
  const open = conversations.filter((c) => !c.archived);
  return ref({ board: { id: "flux" }, steward, tally: { open: open.length, yours: open.filter((c) => (c.current as { awaits?: boolean } | null)?.awaits).length } } as never) as Detail;
};
const steward = () => gateway.calls.filter((c) => c.path === "/api/boards/flux/steward");
const noop = async () => undefined;

test("the default is the board's steward; picking a conversation shows it and aims a message at it; begin aims at a new one", async () => {
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]), noop));
  result.open.value = true;
  await settle();
  assert.equal(result.selected.value, "k-s2");
  assert.equal(result.target.value, undefined);
  result.pick("k-s1");
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value?.id, result.shown.value], ["k-s1", { conversation: "steward-flux" }, "s1", "s1"]);
  result.begin();
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value, result.shown.value], ["", { new: true }, null, ""]);
  assert.equal(gateway.calls.filter((c) => c.path.startsWith("/api/sessions")).length, 0);
  await unmount();
});

test("a new conversation told is the one shown once born", async () => {
  const detail = board([talk("steward-flux", "s1")]);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop));
  result.open.value = true;
  await settle();
  result.begin();
  gateway.on("GET /api/boards/flux/steward", [talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]);
  await result.told();
  assert.equal(result.fresh.value, false);
  assert.equal(result.selected.value, "k-s2");
  await unmount();
});

test("closing a conversation posts its outcome by its key, leaves the one shown, then reads the board again; an unknown key asks nothing", async () => {
  gateway.on("POST /api/assignments/assignment%3A7/close", { archived: true, outcome: "dropped" });
  let reloaded = 0;
  const detail = board([{ ...talk("steward-flux", "s1"), key: "assignment:7" } as never]);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, async () => { reloaded++; }, true));
  await settle();
  result.pick("assignment:7");
  assert.equal(await result.close("assignment:7", "dropped"), true);
  assert.deepEqual(gateway.to("POST /api/assignments/assignment%3A7/close").map((c) => c.body), [{ outcome: "dropped" }]);
  assert.deepEqual([reloaded, result.target.value], [1, undefined]);
  assert.equal(await result.close("assignment:99", "done"), true);
  assert.equal(gateway.to("POST /api/assignments/assignment%3A99/close").length, 0);
  await unmount();
});

test("the conversations are walked in the order they are drawn: [ goes to the one above, ] to the one below, and stops at the ends", async () => {
  const detail = board([talk("steward-flux.3", "s3"), talk("steward-flux.2", "s2", true), talk("steward-flux", "s1")], null);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop, true));
  await settle();
  assert.deepEqual(result.walkable.value.map((c) => c.name), ["steward-flux.3", "steward-flux"]);   // the archived ones are left out unless asked
  result.step(1);   // nothing is shown yet: the first one
  assert.equal(result.selected.value, "k-s3");
  result.step(-1);
  assert.equal(result.selected.value, "k-s3");
  result.step(1);
  assert.equal(result.selected.value, "k-s1");
  result.step(1);
  assert.equal(result.selected.value, "k-s1");
  result.archived.value = true;
  result.step(-1);
  assert.equal(result.selected.value, "k-s2");
  assert.equal(result.target.value?.conversation, "steward-flux.2");
  await unmount();
});

test("walking from a new conversation leaves it and shows the first conversation", async () => {
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]), noop, true));
  await settle();
  result.begin();
  result.step(1);
  assert.deepEqual([result.fresh.value, result.selected.value], [false, "k-s2"]);
  await unmount();
});

test("the tally is the detail's, whatever the panel does, and follows the board's next read", async () => {
  const detail = board([]);
  detail.value = { board: { id: "flux" }, steward: null, tally: { open: 4, yours: 2 } } as never;
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop));
  assert.deepEqual(result.tally.value, { open: 4, yours: 2 });
  detail.value = { board: { id: "flux" }, steward: null, tally: { open: 4, yours: 1 } } as never;
  assert.deepEqual(result.tally.value, { open: 4, yours: 1 });
  assert.equal(steward().length, 0);
  await unmount();
});

test("586:C6 the conversations are read when the panel opens, not before and not while it is closed; always reads them at once", async () => {
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  await settle();
  assert.equal(steward().length, 0);
  result.open.value = true;
  await settle();
  assert.equal(steward().length, 1);
  assert.deepEqual(result.conversations.value.map((c) => c.name), ["steward-flux"]);
  await unmount();

  gateway.calls.length = 0;
  const kept = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop, true));
  await settle();
  assert.equal(steward().length, 1);
  assert.equal(kept.result.conversations.value.length, 1);
  await kept.unmount();
});

test("the default steward's persona is read without opening the panel, and is null with no steward or when the read fails", async () => {
  const owned = ref({ board: { id: "flux" }, steward: { id: "s1", name: "steward-flux", status: "done", owner: "assignment:7" }, tally: { open: 0, yours: 0 } } as never) as Detail;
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
  useState("evolution-board", () => "").value = "Medicis";   // the instance has a board of its own, as the shell says it
  gateway.on("GET /api/cards", { cards: [{ id: 212 }], total: 1, activity: { 212: { handler: "s-212" } }, board_name: "", state_label: "" });
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  result.open.value = true;
  await settle();
  assert.equal(result.shown.value, "s1");
  result.evolution.pick(result.evolution.requests.value[0]!);
  await settle();
  assert.equal(result.shown.value, "s-212");
  result.pick("k-s1");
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

test("635:C4 an archived conversation whose name is used again is shown by its key; what is said goes to the open one of that name, which is then shown", async () => {
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s2"), talk("steward-flux", "s1", true)]), noop, true));
  await settle();
  result.pick("k-s1");
  assert.deepEqual([result.selected.value, result.session.value?.id, result.target.value], ["k-s1", "s1", { conversation: "steward-flux" }]);
  await result.told();
  assert.deepEqual([result.selected.value, result.session.value?.id], ["k-s2", "s2"]);
  await unmount();
});
