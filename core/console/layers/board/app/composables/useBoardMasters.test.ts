import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useBoardMasters } from "./useBoardMasters.ts";

startEach(import.meta.url);

const seat = (id: string) => ({ id: 1, name: `task-flux-${id}`, current: { id, name: `task-flux-${id}`, status: "running" } });
const entry = (id: string, more = {}) => ({ id, kind: id === "watch" ? "task" : "stage", state: "", post: { function: "x", agents: [] }, brief: "", after: 0, archiving: false, stalled: 15, pool: 5, agents: [seat("s1")], status: "running", in_charge: 0, cards: [], next_card: 0, next_at: "", ...more });
const masters = { board: "flux", masters: [entry("watch"), entry("stage:landing", { state: "landing", status: "unborn", agents: [] })] };
const session = (id: string) => ({ session: { id, name: "talk", status: "done" }, runs: [], messages: [], steps: [] });

test("the masters are read from the board's own route, and not at all while its definition is unreadable", async () => {
  gateway.on("GET /api/boards/flux/masters", masters);
  const problem = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardMasters("flux", () => problem.value));
  await tick(0);
  assert.equal(gateway.to("GET /api/boards/flux/masters").length, 0);
  assert.equal(result.masters.value.length, 0);
  problem.value = false;
  await tick(2000);
  assert.deepEqual(result.masters.value.map((m) => m.id), ["watch", "stage:landing"]);
  await unmount();
});

test("showing an entry opens the panel on it, at the tab and the card asked; closing it forgets them", async () => {
  gateway.on("GET /api/boards/flux/masters", masters);
  const { result, unmount } = await mountComposable(() => useBoardMasters("flux", () => false));
  await tick(0);
  assert.equal(result.open.value, false);
  result.show("watch", "cards", 53);
  assert.equal(result.open.value, true);
  assert.equal(result.current.value?.id, "watch");
  assert.equal(result.tab.value, "cards");
  assert.equal(result.highlight.value, 53);
  result.open.value = false;
  assert.equal(result.shown.value, "");
  assert.equal(result.highlight.value, 0);
  result.show("stage:landing");
  assert.equal(result.tab.value, "overview");
  await unmount();
});

test("a routine opens the same panel under its own key, which no entry carries", async () => {
  gateway.on("GET /api/boards/flux/masters", masters);
  const { result, unmount } = await mountComposable(() => useBoardMasters("flux", () => false));
  await tick(0);
  result.show("routine:hygiene");
  assert.equal(result.open.value, true);
  assert.equal(result.current.value, undefined);
  assert.equal(result.routine.value, "hygiene");
  await unmount();
});

test("talking reads the conversation of the session of the post, and says the message to that session by its id", async () => {
  gateway.on("GET /api/boards/flux/masters", masters);
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on("POST /api/sessions/s1/messages", { session: "task-flux-s1" });
  const { result, unmount } = await mountComposable(() => useBoardMasters("flux", () => false));
  await tick(0);
  result.show("watch");
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);   // the panel is not the conversation
  result.talk();
  await tick(0);
  assert.equal(result.talking.value, true);
  assert.equal(result.title.value, "Conversation · task-flux-s1");
  assert.notEqual(result.chat.value, null);
  result.message.value = "Où en es-tu ?";
  assert.equal(await result.say(), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages").map((c) => c.body), [{ text: "Où en es-tu ?" }]);
  assert.equal(result.message.value, "");
  result.talking.value = false;
  await unmount();
});

test("a master not yet born has no session to talk to: nothing is said", async () => {
  gateway.on("GET /api/boards/flux/masters", masters);
  const { result, unmount } = await mountComposable(() => useBoardMasters("flux", () => false));
  await tick(0);
  result.show("stage:landing");
  result.talk();
  result.message.value = "Bonjour";
  assert.equal(result.session.value, null);
  assert.equal(await result.say(), false);
  assert.equal(gateway.calls.filter((c) => c.method === "POST").length, 0);
  await unmount();
});

test("opening on a card's keeper shows the task master on its Cartes tab, the card lit, and Converser reaches the keeper's session", async () => {
  const two = { ...masters, masters: [entry("watch", { agents: [seat("s1"), seat("s2")] }), masters[ "masters" ][1]] };
  gateway.on("GET /api/boards/flux/masters", two);
  gateway.on("GET /api/sessions/s2", session("s2"));
  gateway.on("GET /api/sessions/s2/runs", []);
  gateway.on("POST /api/sessions/s2/messages", {});
  const { result, unmount } = await mountComposable(() => useBoardMasters("flux", () => false));
  await tick(2000);
  result.keeper(57, "task-flux-s2");
  assert.equal(result.current.value?.id, "watch");
  assert.equal(result.tab.value, "cards");
  assert.equal(result.highlight.value, 57);
  assert.equal(result.session.value?.id, "s2");   // the keeper's
  result.message.value = "Où en es-tu ?";
  await result.say();
  assert.equal(gateway.to("POST /api/sessions/s2/messages").length, 1);
  result.open.value = false;
  result.show("watch");
  assert.equal(result.session.value?.id, "s1");   // a plain opening forgets the keeper
  await unmount();
});

test("switching a post puts the answer in place of what was read, without reading again", async () => {
  gateway.on("GET /api/boards/flux/masters", masters);
  const off = { ...masters, masters: [entry("watch", { status: "off", off_since: "2026-11-19T09:05:00Z" }), masters.masters[1]] };
  gateway.on("PUT /api/boards/flux/masters/watch", off);
  gateway.on("PUT /api/boards/flux/masters/stage%3Alanding", off);
  const { result, unmount } = await mountComposable(() => useBoardMasters("flux", () => false));
  await tick(0);
  const reads = gateway.to("GET /api/boards/flux/masters").length;
  assert.equal(await result.switchMaster("watch", false), true);
  assert.deepEqual(gateway.to("PUT /api/boards/flux/masters/watch").map((c) => c.body), [{ on: false }]);
  assert.equal(result.masters.value[0]!.status, "off");
  assert.equal(gateway.to("GET /api/boards/flux/masters").length, reads);
  await result.switchMaster("stage:landing", false);   // the key is encoded
  assert.equal(gateway.to("PUT /api/boards/flux/masters/stage%3Alanding").length, 1);
  await unmount();
});
