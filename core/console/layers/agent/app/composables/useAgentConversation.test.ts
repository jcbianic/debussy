import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useAgentConversation } from "./useAgentConversation.ts";

startEach(import.meta.url);

const session = (status: string, id = "s1") => ({ session: { id, name: "talk-air", status }, runs: [], messages: [], steps: [] });
const talk = (name: string, id: string, archived = false) => ({ name, archived, current: { id, name, status: "done" } });
type Detail = Parameters<typeof useAgentConversation>[0];
const agent = (conversations: ReturnType<typeof talk>[]): Detail =>
  ref({ agent: { id: "air" }, conversations, conversation: conversations.find((c) => !c.archived) ?? null } as never) as Detail;
const noop = async () => undefined;

test("the conversation is read only while its panel is open, and its trace while a run goes", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([talk("talk-air", "s1")]), noop));
  assert.equal(result.chat.value, null);
  assert.equal(gateway.calls.length, 0);
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);
  assert.notEqual(result.chat.value, null);
  await unmount();
});

test("an agent with no conversation yet reads nothing; a message makes one born and shows it", async () => {
  const detail = agent([]);
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "started", session: "s1", name: "talk-air" }));
  gateway.on("GET /api/sessions/s1", session("starting"));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { detail.value = agent([talk("talk-air", "s1")]).value; }));
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.calls.length, 0);
  result.message.value = "  ";
  assert.equal(await result.tell("air"), false);   // nothing to say: nothing is asked
  result.message.value = "Crée un agent";
  assert.equal(await result.tell("air"), true);
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "Crée un agent" });
  assert.equal(result.message.value, "");
  assert.equal(result.selected.value, "talk-air");
  assert.equal(gateway.to("GET /api/sessions/s1").length > 0, true);
  await unmount();
});

test("picking a conversation aims a message at it; begin aims at a new one, whose born name is then the one shown", async () => {
  const detail = agent([talk("talk-air.2", "s2"), talk("talk-air", "s1")]);
  gateway.on("GET /api/sessions/s1", session("done", "s1"));
  gateway.on("GET /api/sessions/s2", session("done", "s2"));
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "started", session: "s3", name: "talk-air.3" }));
  gateway.on("GET /api/sessions/s3", session("done", "s3"));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => {
    detail.value = agent([talk("talk-air.3", "s3"), talk("talk-air.2", "s2"), talk("talk-air", "s1")]).value;
  }));
  result.open.value = true;
  assert.deepEqual([result.selected.value, result.target.value], ["talk-air.2", {}]);
  result.pick("talk-air");
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value?.id], ["talk-air", { conversation: "talk-air" }, "s1"]);
  result.begin();
  assert.deepEqual([result.selected.value, result.target.value, result.session.value, result.fresh.value], ["", { new: true }, null, true]);
  result.message.value = "autre";
  await result.tell("air");
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "autre", new: true });
  assert.deepEqual([result.fresh.value, result.selected.value], [false, "talk-air.3"]);
  await unmount();
});

test("a message the brick refuses stays written and says why", async () => {
  gateway.on("POST /api/agents/air/conversations", () => { throw gateway.failure(409, "Debussy est en pause"); });
  let reloaded = 0;
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([]), async () => { reloaded++; }));
  result.message.value = "x";
  assert.equal(await result.tell("air"), false);
  assert.deepEqual([result.message.value, reloaded], ["x", 0]);
  assert.match(result.telling.failure.value, /en pause/);
  await unmount();
});
