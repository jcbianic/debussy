import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import SkillsCatalogue from "./SkillsCatalogue.vue";

const skill = (name: string, state: LibrarySkill["state"], more: Partial<LibrarySkill> = {}) =>
  ({ name, description: `${name} skill`, source: "acme/s", path: name, state, version: "", update: "", origin: "", agents: [], installed: false, ...more }) as LibrarySkill;
const catalogue = [
  skill("mine", "own", { source: "skills/" }),
  skill("tdd", "pulled", { version: "abc1234", update: "def5678", agents: ["lead"] }),
  skill("pr", "library"),
];

test("each skill says its state, its update, where it comes from and its agents, and leads to its page", async () => {
  const { findAll } = await mount(SkillsCatalogue, { catalogue });
  const [mine, tdd, pr] = findAll("[data-test=skills-row]");
  assert.match(mine!.textContent!, /mine[\s\S]*de l'instance[\s\S]*skills\/[\s\S]*sur aucun agent/);
  assert.match(tdd!.textContent!, /tiré · abc1234[\s\S]*abc1234 → def5678[\s\S]*sur lead/);
  assert.doesNotMatch(pr!.textContent!, /sur aucun agent/);   // a skill to pull is on no agent by nature
  assert.equal(tdd!.querySelector("[data-test=skills-open]")!.getAttribute("href"), "/library/skills/tdd");
  assert.equal(findAll("[data-test=skills-update]").length, 1);
});

test("a skill a library offers is pulled from here, the others are not", async () => {
  const { findAll, emitted } = await mount(SkillsCatalogue, { catalogue });
  const pulls = findAll("[data-test=skills-pull]") as HTMLButtonElement[];
  assert.equal(pulls.length, 1);
  pulls[0]!.click();
  assert.deepEqual(emitted.pull, [["pr"]]);
});

test("the catalogue is narrowed by a word and by what the instance has, and says when nothing is left", async () => {
  const { find, findAll } = await mount(SkillsCatalogue, { catalogue });
  const search = find("[data-test=skills-search]") as HTMLInputElement;
  search.value = "td";
  search.dispatchEvent(new Event("input"));
  await nextTick();
  assert.equal(findAll("[data-test=skills-row]").length, 1);
  search.value = "";
  search.dispatchEvent(new Event("input"));
  await nextTick();
  (findAll("[data-test=skills-filter] button")[2] as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(findAll("[data-test=skills-row]").map((r) => r.querySelector("[data-test=skills-open]")!.textContent), ["pr"]);
  search.value = "ghost";
  search.dispatchEvent(new Event("input"));
  await nextTick();
  assert.match(find("[data-test=skills-catalogue]")!.textContent!, /Aucun skill ne correspond/);
});

test("an empty catalogue says how to fill it", async () => {
  const { find } = await mount(SkillsCatalogue, { catalogue: [] });
  assert.match(find("[data-test=skills-catalogue]")!.textContent!, /branchez une source, ou écrivez-en un/);
});
