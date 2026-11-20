import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { directorVoice } from "../../../../app/utils/persona.ts";
import { useCardTalk } from "./useCardTalk.ts";

startEach(import.meta.url);

/** What was read of the conversation: the Director's persona is read once beside it, and is not the conversation. */
const reads = () => gateway.calls.filter((c) => c.path !== "/api/director/persona");

const session = (status: string) => ({ session: { id: "s1", name: "card-42", status }, runs: [], messages: [], steps: [] });

test("the orchestrator's conversation is read only while the talk tab is open, and once the card has one", async () => {
  gateway.on("GET /api/sessions/s1", session("done"));
  const id = ref("");
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardTalk(() => id.value, () => open.value));
  id.value = "s1";
  await tick(0);
  assert.equal(result.chat.value, null);
  assert.equal(reads().length, 0, "another tab is open");
  open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.notEqual(result.chat.value, null);
  await unmount();
});

test("a card with no orchestrator reads nothing; its trace is read while a run goes, and the conversation again on demand", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const id = ref("");
  const { result, unmount } = await mountComposable(() => useCardTalk(() => id.value, () => true));
  await tick(0);
  assert.equal(reads().length, 0);
  id.value = "s1";
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);
  await result.refresh();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 2);
  await unmount();
});

test("the family's tree is read with the conversation, and again when a run starts or ends", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("GET /api/cards/1/tree", { sessions: [{ id: "s1", status: "running" }], messages: [], links: [] });
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardTalk(() => "s1", () => open.value, () => "1"));
  await tick(0);
  assert.equal(result.tree.value, null);
  assert.equal(gateway.to("GET /api/cards/1/tree").length, 0, "another tab is open");
  open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/cards/1/tree").length, 1, "the card's tree, its delegations drawn in it");
  assert.equal(gateway.to("GET /api/sessions/s1/tree").length, 0);
  assert.notEqual(result.tree.value, null);
  await unmount();
});

test("without a card, no tree is read: a session that is not an orchestrator has none to draw", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useCardTalk(() => "s1", () => true));
  await tick(0);
  assert.equal(result.tree.value, null);
  assert.equal(gateway.calls.filter((c) => c.path.endsWith("/tree")).length, 0);
  await unmount();
});

test("its conversation carries the persona of the orchestrator's agent", async () => {
  const ravel = { id: "lead", name: "Ravel", has_face: false, function: "orchestrator" };
  gateway.on("GET /api/sessions/s1", { ...session("done"), session: { id: "s1", name: "card-42", status: "done", owner: "assignment:4" } });
  gateway.on("GET /api/assignments/assignment%3A4/persona", ravel);
  const { result, unmount } = await mountComposable(() => useCardTalk(() => "s1", () => true));
  await tick(0);
  assert.deepEqual(result.chat.value?.persona, ravel);
  await unmount();
});

const director = { name: "jc", has_avatar: true };
const detail = { session: { id: "s1", owner: "assignment:1", status: "done" }, runs: [], messages: [{ id: null, at: "2026-11-08T01:00:00Z", sender: "director", sender_name: "director", body: "salut", state: "delivered", run: "", files: [] }], steps: [] };

test("the Director is drawn with their name and image in the orchestrator's conversation", async () => {
  gateway.on("GET /api/director/persona", director);
  gateway.on("GET /api/sessions/s1", detail);
  const { result, unmount } = await mountComposable(() => useCardTalk(() => "s1", () => true));
  await settle();
  const chat = result.chat.value;
  assert.deepEqual(chat?.who?.director, director);
  const voice = directorVoice(chat?.who?.director);
  assert.equal(voice.face, "/api/director/avatar");
  assert.equal(voice.name, "jc");
  await unmount();
});
