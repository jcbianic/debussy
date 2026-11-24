import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { directorVoice } from "../../../../app/utils/persona.ts";
import { useAgentConversation } from "./useAgentConversation.ts";

startEach(import.meta.url);

/** What was read of the conversation: the Director's persona is read once beside it, and is not the conversation. */
const reads = () => gateway.calls.filter((c) => c.path !== "/api/director/persona");

const session = (status: string, id = "s1") => ({ session: { id, name: "talk-air", status }, runs: [], messages: [], steps: [] });
const talk = (name: string, id: string, archived = false, owner = "director") => ({ name, owner, archived, current: { id, name, status: "done" } });
type Detail = Parameters<typeof useAgentConversation>[0];
const agent = (conversations: ReturnType<typeof talk>[]): Detail =>
  ref({ agent: { id: "air" }, conversations, conversation: conversations.find((c) => !c.archived) ?? null } as never) as Detail;
const noop = async () => undefined;

test("the conversation is read only while its panel is open, and its trace while a run goes", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([talk("talk-air", "s1")]), noop));
  assert.equal(result.chat.value, null);
  assert.equal(reads().length, 0);
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);
  assert.notEqual(result.chat.value, null);
  await unmount();
});

test("a run that starts and ends between two reads has its answer read: the trace is read again once it ended", async () => {
  gateway.on("GET /api/sessions/s1", session("stopped"));   // stopped before its first run: no run, nothing goes
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([talk("talk-air", "s1")]), noop));
  result.open.value = true;
  await tick(0);
  const first = gateway.to("GET /api/sessions/s1/trace").length;
  const ended = { id: "r1", n: 1, status: "done", started_at: "t", ended_at: "t", cost_usd: 0, turns: 1 };
  gateway.on("GET /api/sessions/s1", { ...session("done"), runs: [ended] });   // woken: its run went and ended between two reads
  await tick(2000);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, first + 1, "the answer is in the trace: read again");
  await unmount();
});

test("an agent with no conversation yet reads nothing; a message makes one born and shows it", async () => {
  const detail = agent([]);
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "started", session: "s1", name: "talk-air" }));
  gateway.on("GET /api/sessions/s1", session("starting"));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { detail.value = agent([talk("talk-air", "s1")]).value; }));
  result.open.value = true;
  await tick(0);
  assert.equal(reads().length, 0);
  result.message.value = "  ";
  assert.equal(await result.tell("air"), false);   // nothing to say: nothing is asked
  result.message.value = "Crée un agent";
  assert.equal(await result.tell("air"), true);
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "Crée un agent", files: [] });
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
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "autre", files: [], new: true });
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

const director = { name: "jc", has_avatar: true };
const detail = { session: { id: "s1", owner: "assignment:1", status: "done" }, runs: [], messages: [{ id: null, at: "2026-11-08T01:00:00Z", sender: "director", sender_name: "director", body: "salut", state: "delivered", run: "", files: [] }], steps: [] };

test("the Director is drawn with their name and image in an agent's conversation", async () => {
  gateway.on("GET /api/director/persona", director);
  gateway.on("GET /api/sessions/s1", detail);
  const detailed = ref({ conversation: { name: "c", current: { id: "s1" } }, conversations: [] }) as never;
  const { result, unmount } = await mountComposable(() => useAgentConversation(detailed, async () => undefined));
  result.open.value = true;
  await settle();
  const chat = result.chat.value;
  assert.deepEqual(chat?.who?.director, director);
  assert.equal(directorVoice(chat?.who?.director).face, "/api/director/avatar");
  await unmount();
});

test("a file may be told alone, in a conversation, and is dropped once sent", async () => {
  const detail = agent([talk("talk-air", "s1")]);
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "resumed", session: "s1", name: "talk-air" }));
  gateway.on("GET /api/sessions/s1", session("idle"));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, noop));
  result.files.value = [new File(["notes"], "n.txt")];
  assert.equal(await result.tell("air"), true);
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "", files: [{ name: "n.txt", data: "bm90ZXM=" }] });
  assert.deepEqual(result.files.value, []);
  await unmount();
});

test("a question about a document names it, so that the agent is given its text", async () => {
  const detail = agent([]);
  gateway.on("POST /api/agents/air/conversations", () => ({ outcome: "started", session: "s1", name: "talk-air" }));
  gateway.on("GET /api/sessions/s1", session("starting"));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { detail.value = agent([talk("talk-air", "s1")]).value; }));
  result.message.value = "Pourquoi ?";
  assert.equal(await result.tell("air", "repo:docs/a.md"), true);
  assert.deepEqual(gateway.to("POST /api/agents/air/conversations")[0]?.body, { text: "Pourquoi ?", files: [], document: "repo:docs/a.md" });
  await unmount();
});

const about = (threads: ReturnType<typeof talk>[]): Detail =>
  ref({ agent: { id: "air" }, conversations: [talk("talk-air", "s9")], conversation: talk("talk-air", "s9"), discussions: threads, discussion: threads.find((t) => !t.archived) ?? null } as never) as Detail;

test("a discussion is about the agent, with the steward: its threads, not the agent's conversations, and its own route", async () => {
  const detail = about([talk("agent-air.2", "s2"), talk("agent-air", "s1")]);
  gateway.on("GET /api/sessions/s2", session("done", "s2"));
  gateway.on("POST /api/agents/air/discuss", () => ({ outcome: "resumed", session: "s2", name: "agent-air.2" }));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, noop, "steward"));
  result.open.value = true;
  await tick(0);
  assert.deepEqual(result.conversations.value.map((c) => c.name), ["agent-air.2", "agent-air"]);
  assert.equal(result.selected.value, "agent-air.2");
  assert.equal(gateway.to("GET /api/sessions/s9").length, 0, "the agent's own conversation is not read");
  result.message.value = "Que penses-tu d'elle ?";
  assert.equal(await result.tell("air"), true);
  assert.deepEqual(gateway.to("POST /api/agents/air/discuss")[0]?.body, { text: "Que penses-tu d'elle ?", files: [] });
  assert.equal(gateway.to("POST /api/agents/air/conversations").length, 0);
  await unmount();
});

test("a new discussion is begun with `new`, and its born name is then the one shown", async () => {
  const detail = about([]);
  gateway.on("POST /api/agents/air/discuss", () => ({ outcome: "started", session: "s1", name: "agent-air" }));
  gateway.on("GET /api/sessions/s1", session("starting"));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { detail.value = about([talk("agent-air", "s1")]).value; }, "steward"));
  result.open.value = true;
  result.begin();
  result.message.value = "bis";
  await result.tell("air");
  assert.deepEqual(gateway.to("POST /api/agents/air/discuss")[0]?.body, { text: "bis", files: [], new: true });
  assert.equal(result.selected.value, "agent-air");
  await unmount();
});

test("the panel holds the Director's own conversations only: a message by name reaches none of those held elsewhere, which the page lists apart", async () => {
  const detail = agent([talk("talk-b-air", "s9", false, "site:b"), talk("talk-air", "s1")]);
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, noop));
  assert.deepEqual(result.conversations.value.map((c) => c.name), ["talk-air"]);
  await unmount();
});

test("`show` opens the panel on a thread of the discussion and reads that thread's session, not the default one's", async () => {
  const detail = about([talk("agent-air.2", "s2"), talk("agent-air", "s1")]);
  gateway.on("GET /api/sessions/s1", session("done", "s1"));
  gateway.on("GET /api/sessions/s2", session("done", "s2"));
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, noop, "steward"));
  result.show("agent-air");
  await tick(0);
  assert.equal(result.open.value, true);
  assert.deepEqual([result.selected.value, result.session.value?.id, result.fresh.value], ["agent-air", "s1", false]);
  assert.equal(gateway.to("GET /api/sessions/s1").length > 0, true);
  assert.equal(gateway.to("GET /api/sessions/s2").length, 0, "the default thread is not read");
  await unmount();
});

test("retitling annotates the session shown, then reads the agent and the conversation again", async () => {
  const detail = agent([talk("talk-air", "s1")]);
  gateway.on("GET /api/sessions/s1", session("done"));
  gateway.on("POST /api/sessions/s1/annotate", { id: "s1" });
  let reloaded = 0;
  const { result, unmount } = await mountComposable(() => useAgentConversation(detail, async () => { reloaded++; }));
  result.open.value = true;
  await tick(0);
  const before = gateway.to("GET /api/sessions/s1").length;
  assert.equal(await result.retitle("Mon titre"), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/annotate")[0]!.body, { title: "Mon titre" });
  assert.equal(reloaded, 1);
  assert.equal(gateway.to("GET /api/sessions/s1").length, before + 1);
  await unmount();
});

test("nothing is asked to retitle when no conversation is shown", async () => {
  const { result, unmount } = await mountComposable(() => useAgentConversation(agent([]), noop));
  assert.equal(await result.retitle("x"), true);
  assert.equal(gateway.calls.filter((c) => c.path.endsWith("/annotate")).length, 0);
  await unmount();
});
