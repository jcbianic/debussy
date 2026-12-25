import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import DayFacts from "./DayFacts.vue";

test("the counts of the day are said with their words, one and several", async () => {
  const { findAll } = await mount(DayFacts, { facts: { lines: 3, cards: 1, agents: 2, artifacts: 0, prs: 1 } });
  assert.deepEqual(findAll("[data-test=day-fact]").map((e) => e.textContent!.replace(/\s+/g, " ").trim()), ["3 lignes", "1 carte", "2 agents", "0 artefact", "1 PR"]);
});
