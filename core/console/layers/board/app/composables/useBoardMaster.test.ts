import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { directorVoice } from "../../../../app/utils/persona.ts";
import { useBoardMaster } from "./useBoardMaster.ts";

startEach(import.meta.url);

/** What was read of the conversation: the Director's persona is read once beside it, and is not the conversation. */
const reads = () => gateway.calls.filter((c) => c.path !== "/api/director/persona");

const session = (status: string, id = "s1") => ({ session: { id, name: "master-flux", status }, runs: [], messages: [], steps: [] });
const talk = (name: string, id: string, archived = false) => ({ name, archived, current: { id, name, status: "done" } });
type Detail = Parameters<typeof useBoardMaster>[0];
const board = (conversations: ReturnType<typeof talk>[], master = conversations.find((c) => !c.archived)?.current ?? null): Detail =>
  ref({ board: { id: "flux" }, master, conversations } as never) as Detail;
const noop = async () => undefined;

test("the master's conversation is read only while its panel is open", async () => {
  gateway.on("GET /api/sessions/s1", session("done"));
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([talk("master-flux", "s1")]), noop));
  assert.equal(result.open.value, false);
  assert.equal(result.chat.value, null);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.notEqual(result.chat.value, null);
  await unmount();
});

test("a board with no master yet reads nothing, whatever the panel; its master, once born, is read when it is shown", async () => {
  gateway.on("GET /api/sessions/s1", session("starting"));
  const detail = board([]);
  const { result, unmount } = await mountComposable(() => useBoardMaster(detail, noop));
  result.open.value = true;
  await tick(0);
  assert.equal(reads().length, 0);
  detail.value = board([talk("master-flux", "s1")]).value;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  await unmount();
});

test("its trace is read while a run goes, and the conversation is read again on demand", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([talk("master-flux", "s1")]), noop));
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);
  await result.refresh();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 2);
  await unmount();
});

test("the default is the board's master; picking a conversation shows it and aims a message at it; begin aims at a new one", async () => {
  gateway.on("GET /api/sessions/s2", session("done", "s2"));
  gateway.on("GET /api/sessions/s1", session("done", "s1"));
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([talk("master-flux.2", "s2"), talk("master-flux", "s1")]), noop));
  assert.equal(result.selected.value, "master-flux.2");
  assert.equal(result.target.value, undefined);
  result.open.value = true;
  result.pick("master-flux");
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value?.id], ["master-flux", { conversation: "master-flux" }, "s1"]);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  result.begin();
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value, result.chat.value], ["", { new: true }, null, null]);
  await unmount();
});

test("a new conversation told is the one shown once born", async () => {
  const detail = board([talk("master-flux", "s1")]);
  const { result, unmount } = await mountComposable(() => useBoardMaster(detail, noop));
  result.begin();
  detail.value = board([talk("master-flux.2", "s2"), talk("master-flux", "s1")]).value;
  gateway.on("GET /api/sessions/s2", session("starting", "s2"));
  result.open.value = true;
  await result.told();
  assert.equal(result.fresh.value, false);
  assert.equal(result.selected.value, "master-flux.2");
  await unmount();
});

test("archiving a conversation archives its session, then reads the board again, and leaves the one shown", async () => {
  gateway.on("POST /api/sessions/s1/archive", { archived: true });
  let reloaded = 0;
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([talk("master-flux", "s1")]), async () => { reloaded++; }));
  result.pick("master-flux");
  assert.equal(await result.archive("master-flux"), true);
  assert.equal(gateway.to("POST /api/sessions/s1/archive").length, 1);
  assert.deepEqual([reloaded, result.target.value], [1, undefined]);
  assert.equal(await result.archive("absent"), true);   // nothing to archive: nothing is asked
  assert.equal(gateway.to("POST /api/sessions/s1/archive").length, 1);
  await unmount();
});

test("its conversation carries the persona of the master's agent", async () => {
  const ravel = { id: "board-master", name: "Ravel", has_face: true, function: "board-master" };
  gateway.on("GET /api/sessions/s1", { ...session("done"), session: { id: "s1", name: "master-flux", status: "done", owner: "assignment:2" } });
  gateway.on("GET /api/assignments/assignment%3A2/persona", ravel);
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([talk("master-flux", "s1")]), noop));
  result.open.value = true;
  await tick(0);
  assert.deepEqual(result.chat.value?.persona, ravel);
  await unmount();
});

test("the conversations are walked in the order they are drawn: [ goes to the one above, ] to the one below, and stops at the ends", async () => {
  gateway.on("GET /api/sessions/s1", session("done", "s1"));
  gateway.on("GET /api/sessions/s2", session("done", "s2"));
  gateway.on("GET /api/sessions/s3", session("done", "s3"));
  const detail = board([talk("master-flux.3", "s3"), talk("master-flux.2", "s2", true), talk("master-flux", "s1")], null);
  const { result, unmount } = await mountComposable(() => useBoardMaster(detail, noop));
  assert.deepEqual(result.walkable.value.map((c) => c.name), ["master-flux.3", "master-flux"]);   // the archived ones are left out unless asked
  result.step(1);   // nothing is shown yet: the first one
  assert.equal(result.selected.value, "master-flux.3");
  result.step(-1);
  assert.equal(result.selected.value, "master-flux.3");
  result.step(1);
  assert.equal(result.selected.value, "master-flux");
  result.step(1);
  assert.equal(result.selected.value, "master-flux");
  result.archived.value = true;
  result.step(-1);
  assert.equal(result.selected.value, "master-flux.2");
  assert.equal(result.target.value?.conversation, "master-flux.2");
  await unmount();
});

test("walking from a new conversation leaves it and shows the first conversation", async () => {
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([talk("master-flux.2", "s2"), talk("master-flux", "s1")]), noop));
  result.begin();
  result.step(1);
  assert.deepEqual([result.fresh.value, result.selected.value], [false, "master-flux.2"]);
  await unmount();
});

test("it counts the conversations that wait: messages told to a live one, or a session held for a place; the archived ones never", async () => {
  const waiting = (name: string, status: string, pending: number, archived = false) => ({ name, archived, current: { id: name, name, status, pending } });
  const detail = board([waiting("a", "running", 2), waiting("b", "held", 0), waiting("c", "done", 0), waiting("d", "running", 3, true), { name: "e", archived: false, current: null }] as never);
  const { result, unmount } = await mountComposable(() => useBoardMaster(detail, noop));
  assert.equal(result.waiting.value, 2);
  await unmount();
});

test("the default master's persona is read without opening the panel, and is null with no master or when the read fails", async () => {
  const owned = ref({ board: { id: "flux" }, master: { id: "s1", name: "master-flux", status: "done", owner: "assignment:7" }, conversations: [] } as never) as Detail;
  gateway.on("GET /api/assignments/assignment%3A7/persona", { id: "lead", name: "Ravel", has_face: true, function: "orchestrator" });
  const one = await mountComposable(() => useBoardMaster(owned, noop));
  await tick(0);
  assert.equal(one.result.open.value, false);
  assert.equal(one.result.masterPersona.value?.name, "Ravel");
  await one.unmount();

  gateway.calls.length = 0;
  const none = await mountComposable(() => useBoardMaster(board([]), noop));
  await tick(0);
  assert.equal(none.result.masterPersona.value, null);
  assert.equal(reads().length, 0);
  await none.unmount();
});

const director = { name: "jc", has_avatar: true };
const detail = { session: { id: "s1", owner: "assignment:1", status: "done" }, runs: [], messages: [{ id: null, at: "2026-11-08T01:00:00Z", sender: "director", sender_name: "director", body: "salut", state: "delivered", run: "", files: [] }], steps: [] };

test("the Director is drawn with their name and image in the master's conversation", async () => {
  gateway.on("GET /api/director/persona", director);
  gateway.on("GET /api/sessions/s1", detail);
  const detailed = ref({ master: { id: "s1", owner: "assignment:1" }, conversations: [] }) as never;
  const { result, unmount } = await mountComposable(() => useBoardMaster(detailed, async () => undefined));
  result.open.value = true;
  await settle();
  const chat = result.chat.value;
  assert.deepEqual(chat?.who?.director, director);
  assert.equal(directorVoice(chat?.who?.director).face, "/api/director/avatar");
  await unmount();
});

test("retitling annotates the session shown, then reads the board and the conversation again", async () => {
  gateway.on("GET /api/sessions/s1", session("done"));
  gateway.on("POST /api/sessions/s1/annotate", { id: "s1" });
  let reloaded = 0;
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([talk("master-flux", "s1")]), async () => { reloaded++; }));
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
  const { result, unmount } = await mountComposable(() => useBoardMaster(board([]), noop));
  assert.equal(await result.retitle("x"), true);
  assert.equal(gateway.calls.filter((c) => c.path.endsWith("/annotate")).length, 0);
  await unmount();
});
