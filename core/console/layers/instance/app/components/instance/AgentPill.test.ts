import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import AgentPill from "./AgentPill.vue";

const debussy = { id: "debussy", name: "Debussy", function: "Steward de l'instance", has_face: false };

test("the agent that manages the extensions is shown by its name and its post once it is known", async () => {
  const { find } = await mount(AgentPill, { persona: debussy, post: "instance-steward" });
  assert.equal(find("[data-test=agent-name]")!.textContent, "Debussy");
  assert.equal(find("[data-test=agent-post]")!.textContent, "instance-steward");
});

test("its role is beside its name and the post stays; nothing when it has none", async () => {
  const { find } = await mount(AgentPill, { persona: { ...debussy, title: "Steward", description: "x" }, post: "instance-steward" });
  assert.equal(find("[data-test=role]")!.textContent, "Steward");
  assert.equal(find("[data-test=agent-post]")!.textContent, "instance-steward");
  const bare = await mount(AgentPill, { persona: debussy, post: "instance-steward" });
  assert.equal(bare.find("[data-test=role]"), null);
});

test("before a first subject, only its post is known: its name is the post's", async () => {
  const { find } = await mount(AgentPill, { persona: null, post: "instance-steward" });
  assert.equal(find("[data-test=agent-name]")!.textContent, "instance-steward");
  assert.equal(find("[data-test=agent-post]"), null);
});
