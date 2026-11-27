import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { directorVoice } from "../../../../app/utils/persona.ts";
import { useBoardSteward } from "./useBoardSteward.ts";

startEach(import.meta.url);

/** What was read of the conversation: the Director's persona is read once beside it, and is not the conversation. */
const reads = () => gateway.calls.filter((c) => c.path !== "/api/director/persona" && c.path !== "/api/boards");

const session = (status: string, id = "s1") => ({ session: { id, name: "steward-flux", status }, runs: [], messages: [], steps: [] });
const talk = (name: string, id: string, archived = false) => ({ name, archived, current: { id, name, status: "done" } });
type Detail = Parameters<typeof useBoardSteward>[0];
const board = (conversations: ReturnType<typeof talk>[], steward = conversations.find((c) => !c.archived)?.current ?? null): Detail =>
  ref({ board: { id: "flux" }, steward, conversations } as never) as Detail;
const noop = async () => undefined;

test("the steward's conversation is read only while its panel is open", async () => {
  gateway.on("GET /api/sessions/s1", session("done"));
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  assert.equal(result.open.value, false);
  assert.equal(result.chat.value, null);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.notEqual(result.chat.value, null);
  await unmount();
});

test("a board with no steward yet reads nothing, whatever the panel; its steward, once born, is read when it is shown", async () => {
  gateway.on("GET /api/sessions/s1", session("starting"));
  const detail = board([]);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop));
  result.open.value = true;
  await tick(0);
  assert.equal(reads().length, 0);
  detail.value = board([talk("steward-flux", "s1")]).value;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  await unmount();
});

test("its trace is read while a run goes, and the conversation is read again on demand", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);
  await result.refresh();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 2);
  await unmount();
});

test("the default is the board's steward; picking a conversation shows it and aims a message at it; begin aims at a new one", async () => {
  gateway.on("GET /api/sessions/s2", session("done", "s2"));
  gateway.on("GET /api/sessions/s1", session("done", "s1"));
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]), noop));
  assert.equal(result.selected.value, "steward-flux.2");
  assert.equal(result.target.value, undefined);
  result.open.value = true;
  result.pick("steward-flux");
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value?.id], ["steward-flux", { conversation: "steward-flux" }, "s1"]);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  result.begin();
  await tick(0);
  assert.deepEqual([result.selected.value, result.target.value, result.session.value, result.chat.value], ["", { new: true }, null, null]);
  await unmount();
});

test("a new conversation told is the one shown once born", async () => {
  const detail = board([talk("steward-flux", "s1")]);
  const { result, unmount } = await mountComposable(() => useBoardSteward(detail, noop));
  result.begin();
  detail.value = board([talk("steward-flux.2", "s2"), talk("steward-flux", "s1")]).value;
  gateway.on("GET /api/sessions/s2", session("starting", "s2"));
  result.open.value = true;
  await result.told();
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

test("its conversation carries the persona of the steward's agent", async () => {
  const ravel = { id: "board-steward", name: "Ravel", has_face: true, function: "board-steward" };
  gateway.on("GET /api/sessions/s1", { ...session("done"), session: { id: "s1", name: "steward-flux", status: "done", owner: "assignment:2" } });
  gateway.on("GET /api/assignments/assignment%3A2/persona", ravel);
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  result.open.value = true;
  await tick(0);
  assert.deepEqual(result.chat.value?.persona, ravel);
  await unmount();
});

test("the conversations are walked in the order they are drawn: [ goes to the one above, ] to the one below, and stops at the ends", async () => {
  gateway.on("GET /api/sessions/s1", session("done", "s1"));
  gateway.on("GET /api/sessions/s2", session("done", "s2"));
  gateway.on("GET /api/sessions/s3", session("done", "s3"));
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

const director = { name: "jc", has_avatar: true };
const detail = { session: { id: "s1", owner: "assignment:1", status: "done" }, runs: [], messages: [{ id: null, at: "2026-11-08T01:00:00Z", sender: "director", sender_name: "director", body: "salut", state: "delivered", run: "", files: [] }], steps: [] };

test("the Director is drawn with their name and image in the steward's conversation", async () => {
  gateway.on("GET /api/director/persona", director);
  gateway.on("GET /api/sessions/s1", detail);
  const detailed = ref({ board: { id: "flux" }, steward: { id: "s1", owner: "assignment:1" }, conversations: [] }) as never;
  const { result, unmount } = await mountComposable(() => useBoardSteward(detailed, async () => undefined));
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
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), async () => { reloaded++; }));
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
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([]), noop));
  assert.equal(await result.retitle("x"), true);
  assert.equal(gateway.calls.filter((c) => c.path.endsWith("/annotate")).length, 0);
  await unmount();
});

test("a request's handler is shown in the panel's chat in place of the steward's conversation, and picking a conversation brings the steward's back", async () => {
  gateway.on("GET /api/boards", { boards: [{ id: "sep3ey", is_self: true }], total: 1 });
  gateway.on("GET /api/cards", { cards: [{ id: 212 }], total: 1, activity: { 212: { handler: "s-212" } }, board_name: "", state_label: "" });
  gateway.on("GET /api/sessions/s1", session("done"));
  gateway.on("GET /api/sessions/s-212", session("running", "s-212"));
  gateway.on("GET /api/sessions/s-212/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useBoardSteward(board([talk("steward-flux", "s1")]), noop));
  result.open.value = true;
  await settle();
  result.evolution.pick(result.evolution.requests.value[0]!);
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s-212").length, 1);
  result.pick("steward-flux");
  await settle();
  assert.equal(result.evolution.mode.value, "talk");
  assert.equal(gateway.to("GET /api/sessions/s1").length >= 2, true);
  await unmount();
});
