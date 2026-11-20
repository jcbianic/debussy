import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useBoardRecruits } from "./useBoardRecruits.ts";

startEach(import.meta.url);

const recruit = (agent: string) => ({ agent, agent_name: agent.toUpperCase(), posts: ["P"], working: false, has_face: false, missions: 0, reliefs: 0 });
const talk = (name: string, id: string) => ({ name, archived: false, current: { id, name, status: "done" } });
const agent = (conversations: ReturnType<typeof talk>[]) => ({ agent: { id: "satie", name: "Satie" }, conversations, conversation: conversations[0] ?? null });
const session = (id: string) => ({ session: { id, name: "talk", status: "done" }, runs: [], messages: [], steps: [] });
const told = { session: "talk-satie" };

test("the recruits are read once, from the board's own route, and again when its definition changes", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("ravel"), recruit("satie")]);
  const stamp = ref("t1");
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", stamp));
  await result.ready;
  assert.deepEqual(result.recruits.value.map((r) => r.agent), ["ravel", "satie"]);
  assert.equal(result.open.value, false);
  assert.equal(gateway.to("GET /api/agents/satie").length, 0);   // no panel: no agent read
  stamp.value = "t2";
  await tick(0);
  assert.equal(gateway.to("GET /api/boards/flux/recruits").length, 2);
  await unmount();
});

test("showing a recruit opens its panel on its default conversation, read through the session's routes", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on("GET /api/agents/satie", agent([talk("talk-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", session("s1"));
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  result.show("satie");
  await tick(0);
  assert.equal(result.open.value, true);
  assert.equal(result.title.value, "Conversation · Satie");
  assert.equal(result.selected.value, "talk-satie");
  assert.notEqual(result.chat.value, null);
  result.open.value = false;
  assert.equal(result.agent.value, "");
  await unmount();
});

test("a message goes to the conversation aimed at: the default, a picked one, a new one; the agent is read again once told", async () => {
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on("GET /api/agents/satie", agent([talk("talk-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", session("s1"));
  gateway.on("POST /api/agents/satie/conversations", told);
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  assert.equal(await result.tell(), false);   // nobody is shown yet
  result.show("satie");
  await tick(0);
  assert.equal(await result.tell(), false);   // nothing written
  result.message.value = "Bonjour";
  assert.equal(await result.tell(), true);
  assert.deepEqual(gateway.to("POST /api/agents/satie/conversations")[0]!.body, { text: "Bonjour" });
  assert.equal(result.message.value, "");
  result.pick("talk-satie");
  result.message.value = "Encore";
  await result.tell();
  assert.deepEqual(gateway.to("POST /api/agents/satie/conversations")[1]!.body, { text: "Encore", conversation: "talk-satie" });
  result.begin();
  assert.equal(result.fresh.value, true);
  assert.equal(result.session.value, null);
  result.message.value = "Autre sujet";
  await result.tell();
  assert.deepEqual(gateway.to("POST /api/agents/satie/conversations")[2]!.body, { text: "Autre sujet", new: true });
  assert.equal(result.fresh.value, false);   // the one it made born is shown
  await unmount();
});

test("a run that ended before the conversation was first read still has its trace read", async () => {
  // under load the run ends between two reads: the first read already says « done », and no run is « live » for the trace to follow
  gateway.on("GET /api/boards/flux/recruits", [recruit("satie")]);
  gateway.on("GET /api/agents/satie", agent([talk("talk-satie", "s1")]));
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "talk", status: "done" }, runs: [{ id: "r1", status: "done" }], messages: [], steps: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useBoardRecruits("flux", "t1"));
  result.show("satie");
  await tick(0);
  await tick(0);
  assert.ok(gateway.to("GET /api/sessions/s1/trace").length >= 2, "the trace was read before the run's end only, and never again");
  await unmount();
});

const option = (agent: string) => ({ agent, agent_name: agent.toUpperCase(), has_face: false });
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
