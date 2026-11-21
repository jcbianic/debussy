import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useBoardStewards } from "./useBoardStewards.ts";

startEach(import.meta.url);

const seat = (id: string) => ({ id: 1, name: `task-flux-${id}`, current: { id, name: `task-flux-${id}`, status: "running" } });
const entry = (id: string, more = {}) => ({ id, kind: id === "watch" ? "task" : "stage", state: "", post: { function: "x", agents: [] }, brief: "", after: 0, archiving: false, stalled: 15, pool: 5, agents: [seat("s1")], status: "running", in_charge: 0, cards: [], next_card: 0, next_at: "", ...more });
const stewards = { board: "flux", stewards: [entry("watch"), entry("stage:landing", { state: "landing", status: "unborn", agents: [] })] };
const session = (id: string) => ({ session: { id, name: "talk", status: "done" }, runs: [], messages: [], steps: [] });

test("the stewards are read from the board's own route, and not at all while its definition is unreadable", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  const problem = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => problem.value));
  await tick(0);
  assert.equal(gateway.to("GET /api/boards/flux/stewards").length, 0);
  assert.equal(result.stewards.value.length, 0);
  problem.value = false;
  await tick(2000);
  assert.deepEqual(result.stewards.value.map((m) => m.id), ["watch", "stage:landing"]);
  await unmount();
});

test("who is at work comes from the board's own read, and is none while the board is not read", async () => {
  gateway.on("GET /api/boards/flux/stewards", { ...stewards, at_work: ["ravel", "bizet"] });
  const problem = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => problem.value));
  await tick(0);
  assert.equal(result.atWork.value, null);   // unreadable: the board cannot say
  problem.value = false;
  await tick(2000);
  assert.deepEqual(result.atWork.value, ["ravel", "bizet"]);
  await unmount();
});

test("showing an entry opens the panel on it, at the tab and the card asked; closing it forgets them", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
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
  gateway.on("GET /api/boards/flux/stewards", stewards);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("routine:hygiene");
  assert.equal(result.open.value, true);
  assert.equal(result.current.value, undefined);
  assert.equal(result.routine.value, "hygiene");
  await unmount();
});

test("talking reads the conversation of the session of the post, and says the message to that session by its id", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on("POST /api/sessions/s1/messages", { session: "task-flux-s1" });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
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

test("a steward not yet born has no session to talk to: nothing is said", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("stage:landing");
  result.talk();
  result.message.value = "Bonjour";
  assert.equal(result.session.value, null);
  assert.equal(await result.say(), false);
  assert.equal(gateway.calls.filter((c) => c.method === "POST").length, 0);
  await unmount();
});

test("opening on a card's keeper shows the task steward on its Cartes tab, the card lit, and Converser reaches the keeper's session", async () => {
  const two = { ...stewards, stewards: [entry("watch", { agents: [seat("s1"), seat("s2")] }), stewards[ "stewards" ][1]] };
  gateway.on("GET /api/boards/flux/stewards", two);
  gateway.on("GET /api/sessions/s2", session("s2"));
  gateway.on("GET /api/sessions/s2/runs", []);
  gateway.on("POST /api/sessions/s2/messages", {});
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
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

test("opening on the keeper of a card handed to its stage steward shows that steward's panel, not the task steward's", async () => {
  const landing = entry("stage:landing", { state: "landing", agents: [{ id: 2, name: "stage-flux-landing", current: { id: "s3", name: "stage-flux-landing", status: "running" } }] });
  gateway.on("GET /api/boards/flux/stewards", { ...stewards, stewards: [stewards.stewards[0], landing] });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(2000);
  result.keeper(58, "stage-flux-landing");
  assert.equal(result.current.value?.id, "stage:landing");
  assert.equal(result.tab.value, "cards");
  assert.equal(result.highlight.value, 58);
  assert.equal(result.session.value?.id, "s3");
  await unmount();
});

test("switching a post puts the answer in place of what was read, without reading again", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  const off = { ...stewards, stewards: [entry("watch", { status: "off", off_since: "2026-11-19T09:05:00Z" }), stewards.stewards[1]] };
  gateway.on("PUT /api/boards/flux/stewards/watch", off);
  gateway.on("PUT /api/boards/flux/stewards/stage%3Alanding", off);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  const reads = gateway.to("GET /api/boards/flux/stewards").length;
  assert.equal(await result.switchSteward("watch", false), true);
  assert.deepEqual(gateway.to("PUT /api/boards/flux/stewards/watch").map((c) => c.body), [{ on: false }]);
  assert.equal(result.stewards.value[0]!.status, "off");
  assert.equal(gateway.to("GET /api/boards/flux/stewards").length, reads);
  await result.switchSteward("stage:landing", false);   // the key is encoded
  assert.equal(gateway.to("PUT /api/boards/flux/stewards/stage%3Alanding").length, 1);
  await unmount();
});
