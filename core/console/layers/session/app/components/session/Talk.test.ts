import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Talk from "./Talk.vue";

const session = { id: "s1", name: "talk-air" };
const talk = (name: string, archived = false, outcome = "") => ({ name, archived, outcome, title: `Titre ${name}`, current: null, cost_usd: 0.5, working: false, due: false });
const persona = { id: "air", name: "Air", has_face: false };
const base = { title: "Conversation · Air", chat: null, now: 0, busy: false, failure: "", open: true, message: "", files: [] as File[], conversations: [] as ReturnType<typeof talk>[], selected: "", fresh: false, persona, agentTo: "/agents/air", retitleFailure: "" };

test("without a conversation, the panel says the first message makes it born, in the instance's repository, and sends it", async () => {
  const { find, emitted } = await mount(Talk, { ...base, session: null, message: "Crée un agent" });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Conversation · Air");
  assert.equal(find("[data-description]"), null);
  assert.equal(find("[data-test=talk-head-fresh]")!.textContent, "Nouvelle conversation");
  assert.equal(find("[data-test=talk-page]"), null);
  assert.equal(find("[data-test=talks]"), null);
  assert.match(find("[data-test=talk-start]")!.textContent!, /le premier message la fait naître/);
  find("[data-test=talk-start] form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});

test("a conversation leads to its session page by its id, while it is read", async () => {
  const { find } = await mount(Talk, { ...base, session });
  assert.equal(find("[data-description]"), null);
  assert.equal(find("[data-test=talk-page]")!.getAttribute("href"), "/observability/sessions/s1");
  assert.equal(find("[data-test=talk-page]")!.textContent!.trim(), "Session");
  assert.match(find("[data-test=talk-start]")!.textContent!, /La conversation se lit/);
});

test("the conversations are chosen side by side, the archived marked, and a new one begun", async () => {
  const conversations = [talk("talk-air.2"), talk("talk-air", true)];
  const { findAll, emitted } = await mount(Talk, { ...base, session, conversations, selected: "talk-air.2" });
  const buttons = () => findAll("[data-test=talk-pick] button") as HTMLElement[];
  assert.deepEqual(buttons().map((b) => b.textContent), ["talk-air.2", "talk-air (archivée)", "+ Nouvelle conversation"]);
  buttons()[1]!.click();
  assert.deepEqual(emitted.pick, [["talk-air"]]);
  buttons()[2]!.click();
  assert.deepEqual(emitted.begin, [[]]);
});

test("a panel with its own words says who is spoken to and what the first message does, the defaults kept for the others", async () => {
  const words = { speech: "Dire au steward", placeholder: "Que voulez-vous changer ?", start: "On parle au steward, à propos de l'agent.", freshLabel: "+ Nouvelle discussion", bar: "Discussions à propos de l'agent" };
  const { find, findAll } = await mount(Talk, { ...base, session: null, conversations: [talk("agent-air")], selected: "agent-air", ...words });
  assert.match(find("[data-test=talk-start]")!.textContent!, /On parle au steward, à propos de l'agent/);
  assert.equal(find("[data-test=talk-start] textarea")!.getAttribute("placeholder"), "Que voulez-vous changer ?");
  assert.deepEqual((findAll("[data-test=talk-pick] button") as HTMLElement[]).map((b) => b.textContent), ["agent-air", "+ Nouvelle discussion"]);
});

test("a panel that has something to say of the one spoken to (its rights) says it in one line above the conversations, and none otherwise", async () => {
  const said = await mount(Talk, { ...base, session, context: "Voit le dépôt · lecture seule déclarée" });
  assert.equal(said.find("[data-test=talk-context]")!.textContent, "Voit le dépôt · lecture seule déclarée");
  const none = await mount(Talk, { ...base, session });
  assert.equal(none.find("[data-test=talk-context]"), null);
});

test("the head's name leads to the agent's page, whose address the page gives", async () => {
  const { find } = await mount(Talk, { ...base, session });
  assert.equal(find("[data-test=talk-head-agent]")!.getAttribute("href"), "/agents/air");
  assert.match(find("[data-test=talk-head-agent]")!.textContent!, /Air/);
});

test("an ended conversation says so in the head", async () => {
  const { find } = await mount(Talk, { ...base, session, conversations: [talk("talk-air", true)], selected: "talk-air" });
  assert.equal(find("[data-test=talk-head-end]")!.textContent, "Archivée");
});

test("a title renamed in the head is emitted, and the error of the renaming shows under it", async () => {
  const { find, emitted } = await mount(Talk, { ...base, session, conversations: [talk("talk-air")], selected: "talk-air", retitleFailure: "Refusé" });
  assert.match(find("[data-test=talk-head]")!.textContent!, /Titre talk-air/);
  assert.match(find("[data-test=talk-head]")!.textContent!, /Refusé/);
  (find("[data-test=title-text]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const input = find("[data-test=title-input]") as HTMLInputElement;
  input.value = "Mon titre";
  input.dispatchEvent(new Event("input"));
  find(".sess-title__form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.retitle, [["Mon titre"]]);
});
