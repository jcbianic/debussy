import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView, AssignmentView } from "../../utils/assignments.ts";
import Conversation from "./Conversation.vue";

const agent = { id: "air", name: "Air" } as AgentView;
const session = { id: "s1", name: "talk-air", status: "done", pending: 0 } as AssignmentView["current"];
const talk = (name: string, archived = false) => ({ name, archived }) as AssignmentView;
const base = { agent, chat: null, now: 0, busy: false, failure: "", open: true, message: "", conversations: [] as AssignmentView[], selected: "", fresh: false };

test("without a conversation, the panel says the first message makes it born, in the instance's repository, and sends it", async () => {
  const { find, emitted } = await mount(Conversation, { ...base, session: null, message: "Crée un agent" });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Conversation · Air");
  assert.equal(find("[data-description]")!.textContent, "pas encore commencée");
  assert.equal(find("[data-test=agent-talk-page]"), null);
  assert.equal(find("[data-test=agent-talks]"), null);
  assert.match(find("[data-test=agent-talk-start]")!.textContent!, /le premier message la fait naître/);
  find("[data-test=agent-talk-start] form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});

test("a conversation leads to its session page by its id, while it is read", async () => {
  const { find } = await mount(Conversation, { ...base, session });
  assert.equal(find("[data-description]")!.textContent, "talk-air");
  assert.equal(find("[data-test=agent-talk-page]")!.getAttribute("href"), "/observability/sessions/s1");
  assert.match(find("[data-test=agent-talk-start]")!.textContent!, /La conversation se lit/);
});

test("the conversations are chosen side by side, the archived marked, and a new one begun", async () => {
  const conversations = [talk("talk-air.2"), talk("talk-air", true)];
  const { findAll, emitted } = await mount(Conversation, { ...base, session, conversations, selected: "talk-air.2" });
  const buttons = () => findAll("[data-test=agent-talk-pick] button") as HTMLElement[];
  assert.deepEqual(buttons().map((b) => b.textContent), ["talk-air.2", "talk-air (archivée)", "+ Nouvelle conversation"]);
  buttons()[1]!.click();
  assert.deepEqual(emitted.pick, [["talk-air"]]);
  buttons()[2]!.click();
  assert.deepEqual(emitted.begin, [[]]);
});
