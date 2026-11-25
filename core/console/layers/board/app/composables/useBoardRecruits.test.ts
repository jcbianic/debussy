import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useBoardRecruits } from "./useBoardRecruits.ts";

startEach(import.meta.url);

const recruit = (agent: string) => ({ agent, agent_name: agent[0]!.toUpperCase() + agent.slice(1), posts: ["P"], working: false, has_face: false, cards: 0, reliefs: 0 });
const talk = (name: string, id: string, archived = false) => ({ name, archived, current: { id, name, status: "done" } });
const agent = (conversations: ReturnType<typeof talk>[], read_only = "declared") => ({ conversations, read_only });
const AT = "GET /api/boards/flux/recruits/satie/conversations";
const session = (id: string) => ({ session: { id, name: "talk", status: "done" }, runs: [], messages: [], steps: [] });
const told = { session: "talk-flux-satie" };
const POST = "POST /api/boards/flux/recruits/satie/conversations";

test("the recruits are read once, from the board's own route, and again when its definition changes", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel"), recruit("satie")]);
  const stamp = ref("t1");
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", stamp));
  await result.ready;
  assert.deepEqual(result.recruits.value.map((r) => r.agent), ["ravel", "satie"]);
  assert.equal(result.open.value, false);
  assert.equal(gateway.to(AT).length, 0);   // no panel: no conversation read
  stamp.value = "t2";
  await tick(0);
  assert.equal(gateway.to("GET /api/boards/flux/recruits").length, 2);
  await unmount();
});

test("the board's definition read for the first time is no change: the recruits are not read a second time", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel")]);
  const stamp = ref("");   // the board not read yet
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", stamp));
  await result.ready;
  stamp.value = "t1";   // the board read
  await tick(0);
  assert.equal(gateway.to("GET /api/boards/flux/recruits").length, 1);
  await unmount();
});

test("showing a recruit opens its panel on its default conversation, read through the session's routes", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on(AT, agent([talk("talk-flux-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", session("s1"));
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1", true, "debussy"));
  await result.ready;
  result.show("satie");
  await tick(0);
  assert.equal(result.open.value, true);
  assert.equal(result.title.value, "Satie · debussy");   // who, where: the recruit's name, the board's
  assert.equal(result.selected.value, "talk-flux-satie");
  assert.notEqual(result.chat.value, null);
  result.open.value = false;
  assert.equal(result.agent.value, "");
  await unmount();
});

test("the panel's conversations are the agent's on this board only, the newest not archived is shown, and the rights are the brick's word", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on(AT, agent([talk("talk-flux-satie.2", "s2", true), talk("talk-flux-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", session("s1"));
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1", true, "debussy"));
  assert.equal(result.context.value, "");   // no panel, no rights said
  result.show("satie");
  await tick(0);
  assert.deepEqual(result.conversations.value.map((c) => c.name), ["talk-flux-satie.2", "talk-flux-satie"]);
  assert.equal(result.selected.value, "talk-flux-satie");   // not the archived one, though it is the newest
  assert.equal(result.context.value, "Voit les cartes et l'équipe du board · lecture seule déclarée");
  assert.equal(gateway.to("GET /api/agents/satie").length, 0);   // the Agent brick's own route is no longer read
  await unmount();
});

test("a read-only the brick says real is said « lecture seule » and nothing more", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on(AT, agent([], "real"));
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  result.show("satie");
  await tick(0);
  assert.equal(result.context.value, "Voit les cartes et l'équipe du board · lecture seule");
  assert.equal(result.session.value, null);
  await unmount();
});

test("a message goes to the conversation aimed at: the default, a picked one, a new one; the agent is read again once told", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on(AT, agent([talk("talk-flux-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on(POST, told);
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  assert.equal(await result.tell(), false);   // nobody is shown yet
  result.show("satie");
  await tick(0);
  assert.equal(await result.tell(), false);   // nothing written
  result.message.value = "Bonjour";
  assert.equal(await result.tell(), true);
  assert.deepEqual(gateway.to(POST)[0]!.body, { text: "Bonjour" });
  assert.equal(result.message.value, "");
  result.pick("talk-flux-satie");
  result.message.value = "Encore";
  await result.tell();
  assert.deepEqual(gateway.to(POST)[1]!.body, { text: "Encore", conversation: "talk-flux-satie" });
  result.begin();
  assert.equal(result.fresh.value, true);
  assert.equal(result.session.value, null);
  result.message.value = "Autre sujet";
  await result.tell();
  assert.deepEqual(gateway.to(POST)[2]!.body, { text: "Autre sujet", new: true });
  assert.equal(result.fresh.value, false);   // the one it made born is shown
  await unmount();
});

test("a run that ended before the conversation was first read still has its trace read", async () => {
  // under load the run ends between two reads: the first read already says « done », and no run is « live » for the trace to follow
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on(AT, agent([talk("talk-flux-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "talk", status: "done" }, runs: [{ id: "r1", status: "done" }], messages: [], steps: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  result.show("satie");
  await tick(0);
  await tick(0);
  assert.ok(gateway.to("GET /api/sessions/s1/trace").length >= 2, "the trace was read before the run's end only, and never again");
  await unmount();
});

const option = (agent: string) => ({ agent, agent_name: agent[0]!.toUpperCase() + agent.slice(1), has_face: false });
const view = { id: "flux", file: "boards/flux.toml", bounded: true };

test("the + reads the agents the board could recruit; one click recruits into the team, no post, and the recruits are read again", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel")]);
  gateway.on("GET /api/boards/flux/recruitable", [option("farrenc")]);
  gateway.on("POST /api/boards/flux/recruits", view);
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  await result.ready;
  await result.toggle();
  assert.equal(result.adding.value, true);
  assert.deepEqual(result.options.value.map((o) => o.agent), ["farrenc"]);
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel"), recruit("farrenc")]);
  assert.equal(await result.recruit(result.options.value[0]!), true);
  assert.deepEqual(gateway.to("POST /api/boards/flux/recruits")[0]!.body, { agent: "farrenc" });
  assert.deepEqual(result.recruits.value.map((r) => r.agent), ["ravel", "farrenc"]);
  assert.equal(result.adding.value, false);
  assert.equal(result.added.value, "farrenc");
  assert.equal(result.written.value, "boards/flux.toml");   // the brick's path, not built here
  await unmount();
});

test("the first recruitment on a board whose file has no team warns that the team bounds; one on a bounded board does not", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel")]);
  gateway.on("GET /api/boards/flux/recruitable", [option("farrenc")]);
  gateway.on("POST /api/boards/flux/recruits", { ...view, bounded: true });
  const open = await mountComposable(() => useBoardRecruits("flux", "t1", false));
  await open.result.ready;
  await open.result.toggle();
  await open.result.recruit(open.result.options.value[0]!);
  assert.equal(open.result.warned.value, true);
  await open.unmount();
  const bounded = await mountComposable(() => useBoardRecruits("flux", "t1", true));
  await bounded.result.ready;
  await bounded.result.toggle();
  await bounded.result.recruit(bounded.result.options.value[0]!);
  assert.equal(bounded.result.warned.value, false);
  await bounded.unmount();
});

test("a refused recruitment is kept and nothing changes; the + again closes the list", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel")]);
  gateway.on("GET /api/boards/flux/recruitable", [option("chopin")]);
  gateway.on("POST /api/boards/flux/recruits", () => { throw gateway.failure(409, "déjà recruté"); });
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  await result.ready;
  await result.toggle();
  assert.equal(await result.recruit(result.options.value[0]!), false);
  assert.ok(result.recruiting.failure.value);
  assert.equal(result.adding.value, true);
  assert.equal(result.written.value, "");
  await result.toggle();
  assert.equal(result.adding.value, false);
  await unmount();
});

test("dismissing deletes the recruit's route, reads the team again and says where it wrote; a holder's refusal is kept", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel"), recruit("farrenc")]);
  gateway.on("DELETE /api/boards/flux/recruits/farrenc", view);
  gateway.on("DELETE /api/boards/flux/recruits/ravel", () => { throw gateway.failure(409, "ravel tient le poste Board Steward"); });
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  await result.ready;
  assert.equal(await result.dismiss("ravel"), false);
  assert.match(result.recruiting.failure.value, /tient le poste/);
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel")]);
  assert.equal(await result.dismiss("farrenc"), true);
  assert.deepEqual(result.recruits.value.map((r) => r.agent), ["ravel"]);
  assert.equal(result.written.value, "boards/flux.toml");
  await unmount();
});

test("retitling annotates the recruit's conversation shown, then reads its conversations and the chat again", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on(AT, agent([talk("talk-flux-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on("POST /api/sessions/s1/annotate", { id: "s1" });
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1", true, "debussy"));
  await result.ready;
  result.show("satie");
  await tick(0);
  const before = gateway.to(AT).length;
  assert.equal(await result.retitle("Mon titre"), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/annotate")[0]!.body, { title: "Mon titre" });
  assert.equal(gateway.to(AT).length, before + 1);
  await unmount();
});

test("showing a recruit opens « Conversation » when a conversation waits for the Director, « En cours » otherwise; talk forces « Conversation »", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel"), { ...recruit("satie"), awaits: true }]);
  gateway.on(AT, agent([]));
  gateway.on("GET /api/boards/flux/recruits/ravel/conversations", agent([]));
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  await result.ready;
  assert.equal(gateway.to(AT).length, 0);   // closed: nothing read
  result.show("ravel");
  assert.equal(result.tab.value, "work");
  result.show("satie");
  assert.equal(result.tab.value, "talk");
  result.show("ravel");
  result.talk("ravel");
  assert.equal(result.tab.value, "talk");
  assert.equal(result.agent.value, "ravel");
  await unmount();
});

test("closing the panel reads the recruits again, so that who waits for the Director is up to date at the next opening", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on(AT, agent([]));
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  await result.ready;
  result.show("satie");
  await tick(0);
  assert.equal(gateway.to("GET /api/boards/flux/recruits").length, 1);
  result.open.value = false;
  await tick(0);
  assert.equal(gateway.to("GET /api/boards/flux/recruits").length, 2);
  await unmount();
});
