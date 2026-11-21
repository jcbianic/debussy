import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useBoardStewards } from "./useBoardStewards.ts";

startEach(import.meta.url);

const seat = (id: string) => ({ id: 1, name: `task-flux-${id}`, sessions: 1, current: { id, name: `task-flux-${id}`, status: "running", started_at: "2026-11-19T09:00:00Z", ended_at: null } });
const keeper = (id: string, status = "idle", more = {}) => ({ name: `task-flux-${id}`, session: id, status, cost_usd: 1, last_said: "", last_card: 0, cards: [], ...more });
const entry = (id: string, more = {}) => ({ id, kind: id === "watch" ? "task" : "stage", state: "", post: { function: "x", agents: [] }, brief: "", after: 0, archiving: false, stalled: 15, pool: 5, agents: [seat("s1")], keepers: [keeper("s1", "running")], status: "running", in_charge: 0, cards: [], next_card: 0, next_at: "", handled: [], ...more });
const stewards = { board: "flux", stewards: [entry("watch"), entry("stage:landing", { state: "landing", status: "unborn", agents: [], keepers: [] })] };
const session = (id: string) => ({ session: { id, name: "talk", status: "done" }, runs: [], messages: [], steps: [] });
const two = { ...stewards, stewards: [entry("watch", { agents: [seat("s1"), seat("s2")], keepers: [keeper("s1", "running"), keeper("s2", "idle")] }), stewards.stewards[1]] };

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

test("the watch of the board comes from the same read: each card it keeps with its keeper, none while the board is not read", async () => {
  const kept = { ...stewards, stewards: [entry("watch", { keepers: [keeper("s1", "running", { cards: [{ id: 12, told_at: "2026-11-19T09:00:00Z", n: 1, tries: 3 }] })], cards: [{ card: 12, told: true }, { card: 13, told: false }] }), stewards.stewards[1]] };
  gateway.on("GET /api/boards/flux/stewards", kept);
  const problem = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => problem.value));
  const watch = () => result.watch.value;   // read again: an assertion would narrow it
  await tick(0);
  assert.equal(watch(), null);
  problem.value = false;
  await tick(2000);
  assert.deepEqual(watch()?.unsaid, [13]);
  assert.deepEqual(result.watchedByCard.value, { 12: { keeper: "task-flux-s1", told_at: "2026-11-19T09:00:00Z", n: 1, tries: 3 } });
  await unmount();
});

test("showing an entry opens the panel on its activity; closing it forgets the view and the keeper chosen", async () => {
  gateway.on("GET /api/boards/flux/stewards", two);
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  assert.equal(result.open.value, false);
  result.show("watch", "task-flux-s2");
  assert.equal(result.open.value, true);
  assert.equal(result.current.value?.id, "watch");
  assert.equal(result.keeperName.value, "task-flux-s2");
  result.talk();
  assert.equal(result.view.value, "talk");
  result.open.value = false;
  assert.equal(result.shown.value, "");
  assert.equal(result.keeperName.value, "");
  result.show("stage:landing");
  assert.equal(result.view.value, "activity");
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

test("choosing a keeper filters the queue and picks who is talked to; choosing it again lets the filter go", async () => {
  gateway.on("GET /api/boards/flux/stewards", two);
  gateway.on("GET /api/sessions/s2", session("s2"));
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  assert.equal(result.target.value?.name, "task-flux-s1");   // the one at work, by default
  result.choose("task-flux-s2");
  assert.equal(result.keeperName.value, "task-flux-s2");
  assert.equal(result.target.value?.name, "task-flux-s2");
  assert.equal(result.session.value?.id, "s2");
  result.choose("task-flux-s2");
  assert.equal(result.keeperName.value, "");
  await unmount();
});

test("the conversation is read while it is shown, and the message is said to the session of the keeper by its id", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on("POST /api/sessions/s1/messages", {});
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  assert.equal(gateway.to("GET /api/sessions/s1").filter((c) => !c.query?.steps).length, 0);   // the activity is not the conversation
  result.talk();
  await tick(0);
  assert.notEqual(result.chat.value, null);
  result.message.value = "Où en es-tu ?";
  assert.equal(await result.say(), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages").map((c) => c.body), [{ text: "Où en es-tu ?" }]);
  assert.equal(result.message.value, "");
  result.open.value = false;
  await unmount();
});

test("a message being typed is kept for its keeper when the view goes back to the activity, and from one keeper to another", async () => {
  gateway.on("GET /api/boards/flux/stewards", two);
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on("GET /api/sessions/s2", session("s2"));
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  result.talk();
  result.message.value = "Pour le premier";
  result.view.value = "activity";
  assert.equal(result.message.value, "Pour le premier");
  result.choose("task-flux-s2");
  assert.equal(result.message.value, "");
  result.message.value = "Pour le second";
  result.choose("task-flux-s1");
  assert.equal(result.message.value, "Pour le premier");
  result.open.value = false;
  assert.equal(result.message.value, "");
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
  assert.equal(result.view.value, "activity");   // nobody to talk to: the view does not move
  assert.equal(gateway.calls.filter((c) => c.method === "POST").length, 0);
  await unmount();
});

test("the run of the keeper at work is read with its last step, and again only when its runs change", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  gateway.on("GET /api/sessions/s1", { ...session("s1"), runs: [{ id: "r1", n: 1, status: "running", started_at: "2026-11-19T09:57:00Z" }], steps: [{ kind: "Read", text: "a.py" }] });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  await tick(0);
  const reads = () => gateway.to("GET /api/sessions/s1").filter((c) => String(c.query?.steps) === "1").length;
  assert.equal(reads(), 1);
  assert.deepEqual(result.run.value?.steps, [{ kind: "Read", text: "a.py" }]);
  await tick(20_000);   // time passes, the stewards are read again, nothing changed
  assert.equal(reads(), 1);
  result.open.value = false;
  await unmount();
});

test("a keeper at rest has no run to read", async () => {
  gateway.on("GET /api/boards/flux/stewards", { ...stewards, stewards: [entry("watch", { status: "idle", keepers: [keeper("s1", "idle")] })] });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  await tick(0);
  assert.equal(gateway.calls.filter((c) => c.path.startsWith("/api/sessions/")).length, 0);
  assert.equal(result.run.value, null);
  result.open.value = false;
  await unmount();
});

test("opening on the keeper of a card handed to its stage steward shows that steward's panel, not the task steward's", async () => {
  const landing = entry("stage:landing", { state: "landing", agents: [{ id: 2, name: "stage-flux-landing", current: { id: "s3", name: "stage-flux-landing", status: "running" } }], keepers: [keeper("s3", "running", { name: "stage-flux-landing" })] });
  gateway.on("GET /api/boards/flux/stewards", { ...stewards, stewards: [stewards.stewards[0], landing] });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(2000);
  result.keeper(58, "stage-flux-landing");
  assert.equal(result.current.value?.id, "stage:landing");
  assert.equal(result.view.value, "activity");
  assert.equal(result.keeperName.value, "stage-flux-landing");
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

test("a relief asks the brick for the keeper chosen with its reason, then reads the post again: the new session replaces the former one and the confirmation closes", async () => {
  let reborn = false;
  gateway.on("GET /api/boards/flux/stewards", () => (reborn ? { ...two, stewards: [entry("watch", { agents: [seat("s1"), { ...seat("s2"), current: { ...seat("s2").current, id: "s3", name: "task-flux-s2.2" } }], keepers: [keeper("s1", "running"), keeper("s2", "idle", { session: "s3" })] }), two.stewards[1]] } : two));
  gateway.on("POST /api/boards/flux/stewards/watch/relieve", () => { reborn = true; return { outcome: "told", name: "task-flux-s2", n: 3, why: "" }; });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch", "task-flux-s2");
  result.ask("relieve");
  assert.equal(result.asking.value, "relieve");
  assert.equal(result.relieveName.value, "task-flux-s2");
  assert.equal(await result.relieve(), false);   // no reason, nothing asked
  assert.equal(gateway.to("POST /api/boards/flux/stewards/watch/relieve").length, 0);
  result.reason.value = "  son contexte est plein  ";
  assert.equal(await result.relieve(), true);
  assert.deepEqual(gateway.to("POST /api/boards/flux/stewards/watch/relieve").map((c) => c.body), [{ reason: "son contexte est plein", name: "task-flux-s2" }]);
  assert.equal(result.session.value?.id, "s3");
  assert.equal(result.asking.value, "");
  assert.equal(result.keeperName.value, "task-flux-s2");
  assert.deepEqual([result.relieved.value?.keeper, result.relieved.value?.from, result.relieved.value?.reason], ["task-flux-s2", "task-flux-s2", "son contexte est plein"]);
  result.open.value = false;
  assert.equal(result.relieved.value, null);
  await unmount();
});

test("a relief the brick refuses shows its reason and keeps the confirmation open, with what was typed", async () => {
  gateway.on("GET /api/boards/flux/stewards", two);
  gateway.on("POST /api/boards/flux/stewards/watch/relieve", () => { throw gateway.failure(409, "Il travaille : réessayez à son repos."); });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  result.ask("relieve");
  result.reason.value = "tourne en rond";
  assert.equal(await result.relieve(), false);
  assert.equal(result.relieving.failure.value, "Il travaille : réessayez à son repos.");
  assert.equal(result.asking.value, "relieve");
  assert.equal(result.reason.value, "tourne en rond");
  assert.equal(result.relieved.value, null);
  result.ask("relieve");   // asked again: the old refusal is not kept
  assert.equal(result.relieving.failure.value, "");
  await unmount();
});

test("switching a post closes its confirmation when it goes through and keeps it open with the failure when it does not", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  gateway.on("PUT /api/boards/flux/stewards/watch", () => { throw gateway.failure(422, "poste inconnu"); });
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  result.ask("suspend");
  assert.equal(await result.switchSteward("watch", false), false);
  assert.equal(result.asking.value, "suspend");
  assert.equal(result.switching.failure.value, "poste inconnu");
  gateway.on("PUT /api/boards/flux/stewards/watch", stewards);
  assert.equal(await result.switchSteward("watch", false), true);
  assert.equal(result.asking.value, "");
  await unmount();
});

test("the files go with the message, by keeper, in base64, and are forgotten once said; files alone are a message", async () => {
  gateway.on("GET /api/boards/flux/stewards", stewards);
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on("POST /api/sessions/s1/messages", {});
  const { result, unmount } = await mountComposable(() => useBoardStewards("flux", () => false));
  await tick(0);
  result.show("watch");
  result.talk();
  await tick(0);
  result.files.value = [new File(["bonjour"], "n.txt")];
  assert.equal(await result.say(), true);   // no text: the file is the message
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages").at(-1)!.body, { text: "", files: [{ name: "n.txt", data: "Ym9uam91cg==" }] });
  assert.deepEqual(result.files.value, []);
  result.open.value = false;
  await unmount();
});
