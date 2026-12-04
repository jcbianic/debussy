// The conversation with a recruit, in the rail, on the fake gateway: a recruit opens the panel, a message goes to the plan's route, « Nouvelle » begins another thread, an id out of the team is told and nothing is sent.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import TalkRegion from "./TalkRegion.vue";

startEach(import.meta.url);

const recruit = (agent: string, name: string) => ({ agent, agent_name: name, has_face: false, working: false, awaits: false });
const talk = (name: string) => ({ name, archived: false, outcome: "", title: `Titre ${name}`, current: { id: `s-${name}`, name, status: "done" }, cost_usd: 0.5, working: false, due: false });
const AT = "GET /api/plan/recruits/satie/conversations";
const POST = "POST /api/plan/recruits/satie/conversations";

function serve(conversations: ReturnType<typeof talk>[] = [talk("talk-plan-satie")]) {
  gateway.on("GET /api/plan/recruits", [recruit("satie", "Satie")]);
  gateway.on(AT, { conversations, read_only: "declared" });
  gateway.on(POST, { session: "talk-plan-satie" });
  for (const c of conversations) {
    gateway.on(`GET /api/sessions/${c.current.id}`, { session: { id: c.current.id, name: c.name, status: "done", owner: "plan:plan" }, runs: [], messages: [] });
    gateway.on(`GET /api/sessions/${c.current.id}/trace`, { runs: [] });
  }
}
const region = async (props: { recruit: string }) => { const m = await mount(TalkRegion, props); await settle(); return m; };
const say = async (find: (s: string) => Element | null, text: string) => {
  const box = find("textarea[data-test=talk]") as HTMLTextAreaElement;
  box.value = text;
  box.dispatchEvent(new Event("input"));
  await settle();
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
};

test("346:C2 a recruit opens the panel: who is spoken to and where, the conversation, and the rights the brick declares", async () => {
  serve();
  const { find } = await region({ recruit: "satie" });
  assert.ok(find("[data-test=chat]"));
  assert.match(find("[data-test=talk-context]")!.textContent ?? "", /lecture seule déclarée/);
  assert.match(find("[data-test=talk-context]")!.textContent ?? "", /armer reste votre geste/);
});

test("346:C2 a message goes to the plan's route for this recruit", async () => {
  serve();
  const { find } = await region({ recruit: "satie" });
  await say(find, "Trie les idées brutes.");
  assert.equal(gateway.to(POST).length, 1);
  assert.equal((gateway.to(POST)[0]!.body as { text: string }).text, "Trie les idées brutes.");
});

test("346:C3 the conversations of the recruit are listed, « Nouvelle » begins another and the message says so", async () => {
  serve([talk("talk-plan-satie.2"), talk("talk-plan-satie")]);
  const { find, findAll } = await region({ recruit: "satie" });
  const buttons = findAll("[data-test=talk-pick] button") as HTMLElement[];
  assert.equal(buttons.length, 3);
  buttons[2]!.click();
  await settle();
  await say(find, "Autre chose.");
  assert.deepEqual(gateway.to(POST)[0]!.body, { text: "Autre chose.", new: true });
});

test("346:C2 an id out of the team is told, with the file to edit, and nothing is read or sent for it", async () => {
  serve();
  const { find } = await region({ recruit: "inconnu" });
  assert.match(find("[data-test=plan-talk-unknown]")!.textContent ?? "", /inconnu.*n'est pas dans l'équipe du plan/);
  assert.equal(find("[data-test=chat]"), null);
  assert.equal(gateway.to("GET /api/plan/recruits/inconnu/conversations").length, 0);
  assert.equal(gateway.to("POST /api/plan/recruits/inconnu/conversations").length, 0);
});

test("346:C2 closing the panel asks the page to forget the recruit", async () => {
  serve();
  const { find, emitted } = await region({ recruit: "satie" });
  (find("[data-test=talk-head-close]") as HTMLElement).click();
  assert.deepEqual(emitted["update:recruit"], [[""]]);
});
