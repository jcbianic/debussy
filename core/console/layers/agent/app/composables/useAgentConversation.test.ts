import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentConversation } from "./useAgentConversation.ts";

startEach(import.meta.url);

const talk = (name: string, id: string, archived = false, owner = "director") => ({ name, owner, archived, current: { id, name, status: "done" } });
type Detail = Parameters<typeof useAgentConversation>[0];
const agent = (conversations: ReturnType<typeof talk>[]): Detail =>
  ref({ agent: { id: "air" }, conversations, conversation: conversations.find((c) => !c.archived) ?? null } as never) as Detail;
const noop = async () => undefined;
const file = (text: string) => new File([text], "n.txt");

test("the composable reads no session: the conversation is the region's, whatever the panel shows", async () => {
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([talk("talk-air", "s1")]), noop));
  result.open.value = true;
  assert.equal(result.session.value?.id, "s1");
  assert.deepEqual(gateway.calls, []);
  await unmount();
});

test("a message makes a conversation born and shows it", async () => {
  const detail = agent([]);
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "started", session: "s1", name: "talk-air" }));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { detail.value = agent([talk("talk-air", "s1")]).value; }));
  await result.tell("air", "Crée un agent", []);
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "Crée un agent", files: [] });
  assert.equal(result.selected.value, "talk-air");
  await unmount();
});

test("picking a conversation aims a message at it; begin aims at a new one, whose born name is then the one shown", async () => {
  const detail = agent([talk("talk-air.2", "s2"), talk("talk-air", "s1")]);
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "started", session: "s3", name: "talk-air.3" }));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => {
    detail.value = agent([talk("talk-air.3", "s3"), talk("talk-air.2", "s2"), talk("talk-air", "s1")]).value;
  }));
  result.open.value = true;
  assert.deepEqual([result.selected.value, result.target.value], ["talk-air.2", {}]);
  result.pick("talk-air");
  assert.deepEqual([result.selected.value, result.target.value, result.session.value?.id], ["talk-air", { conversation: "talk-air" }, "s1"]);
  result.begin();
  assert.deepEqual([result.selected.value, result.target.value, result.session.value, result.fresh.value], ["", { new: true }, null, true]);
  await result.tell("air", "autre", []);
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "autre", files: [], new: true });
  assert.deepEqual([result.fresh.value, result.selected.value], [false, "talk-air.3"]);
  await unmount();
});

test("a message the brick refuses is thrown to whoever sends it, and nothing is read again", async () => {
  gateway.on("POST /api/agents/air/conversations", () => { throw gateway.failure(409, "Debussy est en pause"); });
  let reloaded = 0;
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([]), async () => { reloaded++; }));
  await assert.rejects(result.tell("air", "x", []), /en pause/);
  assert.equal(reloaded, 0);
  await unmount();
});

test("a file may be told alone, in base64", async () => {
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "resumed", session: "s1", name: "talk-air" }));
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([talk("talk-air", "s1")]), noop));
  await result.tell("air", "", [file("notes")]);
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "", files: [{ name: "n.txt", data: "bm90ZXM=" }] });
  await unmount();
});

test("a question about a document names it, so that the agent is given its text", async () => {
  const detail = agent([]);
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "started", session: "s1", name: "talk-air" }));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { detail.value = agent([talk("talk-air", "s1")]).value; }));
  await result.tell("air", "Pourquoi ?", [], "repo:docs/a.md");
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "Pourquoi ?", files: [], document: "repo:docs/a.md" });
  await unmount();
});

const about = (threads: ReturnType<typeof talk>[]): Detail =>
  ref({ agent: { id: "air" }, conversations: [talk("talk-air", "s9")], conversation: talk("talk-air", "s9"), discussions: threads, discussion: threads.find((t) => !t.archived) ?? null } as never) as Detail;

test("a discussion is about the agent, with the steward: its threads, not the agent's conversations, and its own route", async () => {
  const detail = about([talk("agent-air.2", "s2"), talk("agent-air", "s1")]);
  gateway.on("POST /api/agents/air/discuss", () => ({ outcome: "resumed", session: "s2", name: "agent-air.2" }));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, noop, "steward"));
  assert.deepEqual(result.conversations.value.map((c) => c.name), ["agent-air.2", "agent-air"]);
  assert.equal(result.selected.value, "agent-air.2");
  await result.tell("air", "Que penses-tu d'elle ?", []);
  assert.deepEqual(gateway.to("POST /api/agents/air/discuss")[0]?.body, { text: "Que penses-tu d'elle ?", files: [] });
  assert.equal(gateway.to("POST /api/agents/air/conversations").length, 0);
  await unmount();
});

test("a new discussion is begun with `new`, and its born name is then the one shown", async () => {
  const detail = about([]);
  gateway.on("POST /api/agents/air/discuss", () => ({ outcome: "started", session: "s1", name: "agent-air" }));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { detail.value = about([talk("agent-air", "s1")]).value; }, "steward"));
  result.begin();
  await result.tell("air", "bis", []);
  assert.deepEqual(gateway.to("POST /api/agents/air/discuss")[0]?.body, { text: "bis", files: [], new: true });
  assert.equal(result.selected.value, "agent-air");
  await unmount();
});

test("the panel holds the Director's own conversations only: those held elsewhere are listed apart by the page", async () => {
  const detail = agent([talk("talk-b-air", "s9", false, "site:b"), talk("talk-air", "s1")]);
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, noop));
  assert.deepEqual(result.conversations.value.map((c) => c.name), ["talk-air"]);
  await unmount();
});

test("`show` opens the panel on a thread of the discussion, not on the default one", async () => {
  const detail = about([talk("agent-air.2", "s2"), talk("agent-air", "s1")]);
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, noop, "steward"));
  result.show("agent-air");
  assert.equal(result.open.value, true);
  assert.deepEqual([result.selected.value, result.session.value?.id, result.fresh.value], ["agent-air", "s1", false]);
  await unmount();
});
