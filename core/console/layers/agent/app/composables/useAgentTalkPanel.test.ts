import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useAgentTalkPanel } from "./useAgentTalkPanel.ts";

startEach(import.meta.url);

const detail = (id: string, name = "") => ({ agent: { id, name }, conversations: [], conversation: null });

test("showing an agent opens its panel on it: its detail is read once, and its title says who is spoken to", async () => {
  gateway.on("GET /api/agents/ravel", detail("ravel", "Maurice Ravel"));
  const { result, unmount } = await mountComposable(() => useAgentTalkPanel());
  assert.equal(result.open.value, false);
  assert.equal(gateway.to("GET /api/agents/ravel").length, 0);   // nothing is read before an agent is chosen
  result.show("ravel");
  await tick(0);
  assert.equal(result.open.value, true);
  assert.equal(gateway.to("GET /api/agents/ravel").length, 1);
  assert.equal(result.title.value, "Conversation · Maurice Ravel");
  await unmount();
});

test("choosing another agent shows it, not the previous one, and forgets the message written", async () => {
  gateway.on("GET /api/agents/ravel", detail("ravel", "Ravel"));
  gateway.on("GET /api/agents/satie", detail("satie"));
  const { result, unmount } = await mountComposable(() => useAgentTalkPanel());
  result.show("ravel");
  await tick(0);
  result.message.value = "à moitié écrit";
  result.show("satie");
  assert.equal(result.detail.value, null);   // satie is being read: ravel's is not shown as hers
  assert.equal(result.message.value, "");
  await tick(0);
  assert.equal(result.title.value, "Conversation · satie");
  await unmount();
});

test("a message goes to the agent shown; the first one makes a conversation born, and the panel reads the agent again", async () => {
  gateway.on("GET /api/agents/ravel", detail("ravel"));
  gateway.on("POST /api/agents/ravel/conversations", () => ({ outcome: "started", session: "s1", name: "talk-ravel" }));
  const { result, unmount } = await mountComposable(() => useAgentTalkPanel());
  result.show("ravel");
  await tick(0);
  result.message.value = "Bonjour";
  assert.equal(await result.tell(), true);
  assert.deepEqual(gateway.to("POST /api/agents/ravel/conversations")[0]?.body, { text: "Bonjour", files: [] });
  assert.equal(gateway.to("GET /api/agents/ravel").length >= 2, true);
  await unmount();
});

test("an agent whose file does not allow a conversation, or Debussy paused: the panel says why, in the brick's words, and keeps the message", async () => {
  gateway.on("GET /api/agents/ravel", detail("ravel"));
  gateway.on("POST /api/agents/ravel/conversations", () => { throw gateway.failure(409, "l'agent 'ravel' ne se converse pas : son fichier n'écrit pas conversation = true (ADR 0050)"); });
  const { result, unmount } = await mountComposable(() => useAgentTalkPanel());
  result.show("ravel");
  await tick(0);
  result.message.value = "Bonjour";
  assert.equal(await result.tell(), false);
  assert.match(result.telling.failure.value, /ne se converse pas/);
  assert.equal(result.message.value, "Bonjour");
  gateway.on("POST /api/agents/ravel/conversations", () => { throw gateway.failure(409, "Debussy est en pause : la conversation reprendra avec lui"); });
  assert.equal(await result.tell(), false);
  assert.match(result.telling.failure.value, /en pause/);
  await unmount();
});
