import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Settings from "./Settings.vue";

const agent = (o: Partial<AgentView>): AgentView => ({ id: "lead", harness: "claude", model: "", effort: "", ...o }) as AgentView;

test("an agent that writes no harness is shown on Claude Code, with its logo", async () => {
  const { find } = await mount(Settings, { agent: agent({}) });
  const row = find("[data-test=agent-harness]")!;
  assert.match(row.textContent!, /Claude Code/);
  assert.equal(row.querySelector("img")!.getAttribute("src"), "/providers/claude.svg");
  assert.equal(row.querySelector("button"), null);   // nothing there is clickable yet
});

test("an agent that runs on Vibe is shown on Mistral Vibe, with the Mistral logo", async () => {
  const { find } = await mount(Settings, { agent: agent({ harness: "vibe" }) });
  const row = find("[data-test=agent-harness]")!;
  assert.match(row.textContent!, /Mistral Vibe/);
  assert.equal(row.querySelector("img")!.getAttribute("src"), "/providers/mistral.svg");
});

test("its model and its effort are read in the fold, as its file writes them", async () => {
  const { find } = await mount(Settings, { agent: agent({ model: "opus", effort: "high" }) });
  assert.match(find("[data-test=agent-settings]")!.textContent!, /Modèle[\s\S]*opus[\s\S]*Effort[\s\S]*high/);
});
