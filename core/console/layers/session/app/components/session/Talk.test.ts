// The drawer of an agent's conversation, on the fake gateway: the conversation inside is the region's (read, said to, renamed); the drawer's own work is the head, the bar
// of the conversations and the words.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount as mountTalk } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Talk from "./Talk.vue";

startEach(import.meta.url);

const session = { id: "s1", name: "talk-air" };
const talk = (name: string, archived = false, outcome = "") => ({ name, archived, outcome, title: `Titre ${name}`, current: null, cost_usd: 0.5, working: false, due: false });
const persona = { id: "air", name: "Air", has_face: false };
const base = { title: "Conversation · Air", open: true, conversations: [] as ReturnType<typeof talk>[], selected: "", fresh: false, persona, agentTo: "/agents/air" };
const mount = async (props: Record<string, unknown>) => {
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "talk-air", status: "done", owner: "director" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/annotate", { id: "s1" });
  const m = await mountTalk(Talk, props);
  await settle();
  return m;
};

test("without a conversation, the panel says the first message makes it born, in the instance's repository, and sends it through the agent's route", async () => {
  const told: string[] = [];
  const { find } = await mount({ ...base, session: null, send: async (text: string) => { told.push(text); } });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Conversation · Air");
  assert.equal(find("[data-test=talk-head-fresh]")!.textContent, "Nouvelle conversation");
  assert.equal(find("[data-test=talk-page]"), null);
  assert.equal(find("[data-test=talks]"), null);
  assert.match(find("[data-test=talk-start]")!.textContent!, /le premier message la fait naître/);
  const area = find("textarea[data-test=talk]") as HTMLTextAreaElement;
  area.value = "Crée un agent";
  area.dispatchEvent(new Event("input"));
  await settle();
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(told, ["Crée un agent"]);
});

test("a conversation leads to its session page by its id, and is said to the session's messages without a send", async () => {
  const { find } = await mount({ ...base, session });
  assert.equal(find("[data-test=talk-page]")!.getAttribute("href"), "/observability/sessions/s1");
  assert.equal(find("[data-test=talk-page]")!.textContent!.trim(), "Session");
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
});

test("while the conversation is read, it says so and offers the field", async () => {
  gateway.on("GET /api/sessions/s1", () => new Promise(() => {}));
  const { find } = await mountTalk(Talk, { ...base, session });
  await settle();
  assert.match(find("[data-test=talk-start]")!.textContent!, /La conversation se lit/);
  assert.ok(find("textarea[data-test=talk]"));
});

test("the conversations are chosen side by side, the archived marked, and a new one begun", async () => {
  const conversations = [talk("talk-air.2"), talk("talk-air", true)];
  const { findAll, emitted } = await mount({ ...base, session, conversations, selected: "talk-air.2" });
  const buttons = () => findAll("[data-test=talk-pick] button") as HTMLElement[];
  assert.deepEqual(buttons().map((b) => b.textContent), ["talk-air.2", "talk-air (archivée)", "+ Nouvelle conversation"]);
  buttons()[1]!.click();
  assert.deepEqual(emitted.pick, [["talk-air"]]);
  buttons()[2]!.click();
  assert.deepEqual(emitted.begin, [[]]);
});

test("a panel with its own words says who is spoken to and what the first message does, the defaults kept for the others", async () => {
  const words = { speech: "Dire au steward", placeholder: "Que voulez-vous changer ?", start: "On parle au steward, à propos de l'agent.", freshLabel: "+ Nouvelle discussion", bar: "Discussions à propos de l'agent" };
  const { find, findAll } = await mount({ ...base, session: null, conversations: [talk("agent-air")], selected: "agent-air", ...words });
  assert.match(find("[data-test=talk-start]")!.textContent!, /On parle au steward, à propos de l'agent/);
  assert.equal(find("[data-test=talk-start] textarea")!.getAttribute("placeholder"), "Que voulez-vous changer ?");
  assert.deepEqual((findAll("[data-test=talk-pick] button") as HTMLElement[]).map((b) => b.textContent), ["agent-air", "+ Nouvelle discussion"]);
});

test("a panel that has something to say of the one spoken to (its rights) says it in one line above the conversations, and none otherwise", async () => {
  const said = await mount({ ...base, session, context: "Voit le dépôt · lecture seule déclarée" });
  assert.equal(said.find("[data-test=talk-context]")!.textContent, "Voit le dépôt · lecture seule déclarée");
  said.unmount();
  const none = await mount({ ...base, session });
  assert.equal(none.find("[data-test=talk-context]"), null);
});

test("the head's name leads to the agent's page, whose address the page gives", async () => {
  const { find } = await mount({ ...base, session });
  assert.equal(find("[data-test=talk-head-agent]")!.getAttribute("href"), "/agents/air");
  assert.match(find("[data-test=talk-head-agent]")!.textContent!, /Air/);
});

test("an ended conversation says so in the head", async () => {
  const { find } = await mount({ ...base, session, conversations: [talk("talk-air", true)], selected: "talk-air" });
  assert.equal(find("[data-test=talk-head-end]")!.textContent, "Archivée");
});

test("a title renamed in the head is posted to the session and the owner is told to read its list again", async () => {
  const { find, emitted } = await mount({ ...base, session, conversations: [talk("talk-air")], selected: "talk-air" });
  assert.match(find("[data-test=talk-head]")!.textContent!, /Titre talk-air/);
  (find("[data-test=title-text]") as HTMLElement).click();
  await settle();
  const input = find("[data-test=title-input]") as HTMLInputElement;
  input.value = "Mon titre";
  input.dispatchEvent(new Event("input"));
  find(".sess-title__form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(gateway.to("POST /api/sessions/s1/annotate")[0]!.body, { title: "Mon titre" });
  assert.deepEqual(emitted.retitled, [[]]);
});
