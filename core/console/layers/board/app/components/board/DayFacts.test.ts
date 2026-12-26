import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import DayFacts from "./DayFacts.vue";

test("the counts of the day are said with their words, one and several", async () => {
  const { findAll } = await mount(DayFacts, { facts: { lines: 3, cards: 1, agents: 2, artifacts: 0, prs: 1, skills: 1, mcp: 0 } });
  assert.deepEqual(findAll("[data-test=day-fact]").map((e) => e.textContent!.replace(/\s+/g, " ").trim()), ["3 lignes", "1 carte", "2 agents", "1 skill", "0 artefact", "1 PR"]);
});

test("MCP calls are counted only once there is one", async () => {
  const { findAll } = await mount(DayFacts, { facts: { lines: 0, cards: 0, agents: 1, artifacts: 0, prs: 0, skills: 0, mcp: 2 } });
  assert.match(findAll("[data-test=day-fact]").at(-1)!.textContent!.replace(/\s+/g, " "), /2 appels MCP/);
});
