import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Talk from "./Talk.vue";

const session = { id: "s1", name: "talk-air" };
const talk = (name: string, archived = false) => ({ name, archived });
const base = { title: "Conversation · Air", chat: null, now: 0, busy: false, failure: "", open: true, message: "", files: [] as File[], conversations: [] as { name: string; archived: boolean }[], selected: "", fresh: false };

test("without a conversation, the panel says the first message makes it born, in the instance's repository, and sends it", async () => {
  const { find, emitted } = await mount(Talk, { ...base, session: null, message: "Crée un agent" });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Conversation · Air");
  assert.equal(find("[data-description]")!.textContent, "pas encore commencée");
  assert.equal(find("[data-test=talk-page]"), null);
  assert.equal(find("[data-test=talks]"), null);
  assert.match(find("[data-test=talk-start]")!.textContent!, /le premier message la fait naître/);
  find("[data-test=talk-start] form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});

test("a conversation leads to its session page by its id, while it is read", async () => {
  const { find } = await mount(Talk, { ...base, session });
  assert.equal(find("[data-description]")!.textContent, "talk-air");
  assert.equal(find("[data-test=talk-page]")!.getAttribute("href"), "/observability/sessions/s1");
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
  const words = { speech: "Dire au master", placeholder: "Que voulez-vous changer ?", start: "On parle au master, à propos de l'agent.", freshLabel: "+ Nouvelle discussion", bar: "Discussions à propos de l'agent" };
  const { find, findAll } = await mount(Talk, { ...base, session: null, conversations: [talk("agent-air")], selected: "agent-air", ...words });
  assert.match(find("[data-test=talk-start]")!.textContent!, /On parle au master, à propos de l'agent/);
  assert.equal(find("[data-test=talk-start] textarea")!.getAttribute("placeholder"), "Que voulez-vous changer ?");
  assert.deepEqual((findAll("[data-test=talk-pick] button") as HTMLElement[]).map((b) => b.textContent), ["agent-air", "+ Nouvelle discussion"]);
});

test("a panel that has something to say of the one spoken to (its rights) says it in one line above the conversations, and none otherwise", async () => {
  const said = await mount(Talk, { ...base, session, context: "Voit les cartes · lecture seule déclarée" });
  assert.equal(said.find("[data-test=talk-context]")!.textContent, "Voit les cartes · lecture seule déclarée");
  const none = await mount(Talk, { ...base, session });
  assert.equal(none.find("[data-test=talk-context]"), null);
});
