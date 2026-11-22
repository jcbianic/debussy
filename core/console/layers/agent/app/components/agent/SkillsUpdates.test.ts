import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import type { AgentListing } from "../../utils/assignments.ts";
import SkillsUpdates from "./SkillsUpdates.vue";

const updates = [
  { name: "tdd", description: "", source: "acme/s", path: "tdd", state: "pulled", version: "abc1234", update: "def5678", origin: "", agents: ["lead"], installed: false },
] as LibrarySkill[];

const agents = { agents: [{ id: "lead", name: "Ravel", department: "", face: "" }] } as unknown as AgentListing;

test("each update says from which to which version and its agents; one or all are applied", async () => {
  const { find, emitted } = await mount(SkillsUpdates, { updates, agents });
  assert.match(find("[data-test=skills-pending]")!.textContent!, /tdd[\s\S]*acme\/s · abc1234 → def5678 · sur Ravel/);
  (find("[data-test=skills-upgrade]") as HTMLButtonElement).click();
  (find("[data-test=skills-upgrade-all]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.upgrade, [[["tdd"]], [[]]]);
});

test("no update says that everything is up to date", async () => {
  const { find } = await mount(SkillsUpdates, { updates: [] });
  assert.match(find("[data-test=skills-updates]")!.textContent!, /Tout est à jour/);
});
