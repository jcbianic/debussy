import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit, BoardAgentWork } from "../../utils/boardTeam.ts";
import AgentPanel from "./AgentPanel.vue";

const recruit = { agent: "ravel", agent_name: "Ravel", posts: ["Board Steward"], working: true, has_face: false, cards: 0, reliefs: 0 } as BoardRecruit;
const work: BoardAgentWork = { board: "flux", agent: "ravel", cards: [], sessions: [], elsewhere: 0 };
const talk = { title: "Conversation · Ravel", conversations: [], session: null, selected: "", fresh: false, chat: null, now: 0, busy: false, failure: "", persona: null, agentTo: "/agents/ravel", retitleFailure: "", message: "" };
const base = { open: true, tab: "work", recruit, presence: "working", work, board: "flux", cardTo: () => "", sessionTo: () => "", ...talk };

test("it opens on the tab it is given: « En cours » draws the work, « Conversation » the conversation's pane", async () => {
  const { find, set } = await mount(AgentPanel, base);
  assert.ok(find("[data-test=work-empty]"));
  assert.equal(find("[data-test=talk-start]"), null);
  await set({ tab: "talk" });
  assert.ok(find("[data-test=talk-start]"));
  assert.equal(find("[data-test=work-empty]"), null);
});

test("choosing the other tab says so", async () => {
  const { findAll, emitted } = await mount(AgentPanel, base);
  const tabs = findAll("[data-test=agent-tabs] button") as HTMLElement[];
  assert.equal(tabs.length, 2);
  tabs[1]!.click();
  assert.deepEqual(emitted["update:tab"], [["talk"]]);
});

test("« Lui écrire » of the work passes to the conversation", async () => {
  const { find, emitted } = await mount(AgentPanel, base);
  (find("[data-test=work-write]") as HTMLElement).click();
  assert.deepEqual(emitted["update:tab"], [["talk"]]);
});
