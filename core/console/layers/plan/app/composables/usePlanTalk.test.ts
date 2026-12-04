// The conversation with a recruit of the plan: read when one is shown, aimed by useSessionChoice, told through the plan's own route, the team read again after a message.
import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { usePlanTalk } from "./usePlanTalk.ts";

startEach(import.meta.url);

const recruit = (agent: string, awaits = false) => ({ agent, agent_name: agent[0]!.toUpperCase() + agent.slice(1), has_face: false, working: false, awaits });
const talk = (name: string, archived = false) => ({ name, title: name, archived, current: { id: `s-${name}`, name, status: "done" } });
const AT = "GET /api/plan/recruits/satie/conversations";
const POST = "POST /api/plan/recruits/satie/conversations";

function serve(conversations = [talk("talk-plan-satie")]) {
  gateway.on("GET /api/plan/recruits", [recruit("satie"), recruit("ravel")]);
  gateway.on(AT, { conversations, read_only: "declared" });
  gateway.on(POST, { session: "talk-plan-satie" });
}

test("346:C2 a recruit shown has its conversations read, and says where it speaks and what it may do", async () => {
  serve();
  const shown = ref("satie");
  const { result, unmount } = await mountComposable(() => usePlanTalk(shown, "Planification"));
  await settle();
  assert.equal(result.title.value, "Satie · Planification");
  assert.equal(result.selected.value, "talk-plan-satie");
  assert.match(result.context.value, /lecture seule déclarée/);
  await unmount();
});

test("346:C2 nobody shown: no conversation is read", async () => {
  serve();
  const { unmount } = await mountComposable(() => usePlanTalk(ref(""), "Planification"));
  await settle();
  assert.equal(gateway.to(AT).length, 0);
  await unmount();
});

test("346:C2 a message goes to the plan's route, aimed at the conversation shown, and the team is read again", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => usePlanTalk(ref("satie"), "Planification"));
  await settle();
  const teamReads = gateway.to("GET /api/plan/recruits").length;
  await result.tell("Trie les idées.");
  assert.deepEqual(gateway.to(POST)[0]!.body, { text: "Trie les idées." });
  assert.equal(gateway.to("GET /api/plan/recruits").length, teamReads + 1);
  await unmount();
});

test("346:C3 « Nouvelle » sends new: true, then shows the conversation the message made born", async () => {
  serve([talk("talk-plan-satie")]);
  const { result, unmount } = await mountComposable(() => usePlanTalk(ref("satie"), "Planification"));
  await settle();
  result.begin();
  gateway.on(AT, { conversations: [talk("talk-plan-satie.2"), talk("talk-plan-satie")], read_only: "declared" });
  await result.tell("Autre chose.");
  assert.deepEqual(gateway.to(POST)[0]!.body, { text: "Autre chose.", new: true });
  assert.equal(result.fresh.value, false);
  assert.equal(result.selected.value, "talk-plan-satie.2");
  await unmount();
});

test("a refusal of the route is thrown to the sender, which keeps its draft", async () => {
  serve();
  gateway.on(POST, () => { throw gateway.failure(409, "Satie n'est pas de l'équipe du plan", "NOT_RECRUIT"); });
  const { result, unmount } = await mountComposable(() => usePlanTalk(ref("satie"), "Planification"));
  await settle();
  await assert.rejects(() => result.tell("Trie."), /équipe du plan/);
  await unmount();
});
