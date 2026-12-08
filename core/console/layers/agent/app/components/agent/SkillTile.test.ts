import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import SkillTile from "./SkillTile.vue";

const skill = { name: "tdd", description: "Test first", source: "acme/s", path: "tdd", folder: "dev", state: "pulled", version: "abc1234", update: "", origin: "", agents: [], installed: false, form: "skill", brings: {} } as LibrarySkill;

test("a tile says its name, description, source with folder, and state", async () => {
  const { find } = await mount(SkillTile, { name: "tdd", skill, folder: "dev" });
  const text = find("[data-test=skill-tile]")!.textContent!;
  assert.match(text, /tdd/);
  assert.match(text, /Test first/);
  assert.match(text, /acme\/s \/ dev/);
  assert.match(text, /tiré · abc1234/);
});

test("without a folder the source stands alone", async () => {
  const { find } = await mount(SkillTile, { name: "tdd", skill });
  assert.doesNotMatch(find("[data-test=skill-tile]")!.textContent!, /acme\/s \//);
});

test("the name is the button that opens: a dialog opener, which emits open", async () => {
  const { find, emitted } = await mount(SkillTile, { name: "tdd", skill });
  const open = find("[data-skill=tdd]") as HTMLButtonElement;
  assert.equal(open.tagName, "BUTTON");
  assert.equal(open.getAttribute("type"), "button");
  assert.equal(open.getAttribute("aria-haspopup"), "dialog");
  open.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("the meta and act slots are drawn", async () => {
  const { find } = await mount(SkillTile, { name: "tdd", skill }, { meta: () => "3 appels", act: () => "ACT" });
  assert.match(find("[data-test=skill-tile-meta]")!.textContent!, /3 appels/);
  assert.match(find("[data-test=skill-tile-act]")!.textContent!, /ACT/);
});

test("with no skill line the tile has no opener, description nor source", async () => {
  const { find } = await mount(SkillTile, { name: "verify", skill: null });
  assert.equal(find("button"), null);
  assert.match(find("[data-test=skill-tile]")!.textContent!, /verify/);
  assert.equal(find("[data-test=skill-tile-source]"), null);
});

test("data-tone follows the tone", async () => {
  const { find, set } = await mount(SkillTile, { name: "tdd", skill, tone: "warn" });
  assert.equal(find("[data-test=skill-tile]")!.getAttribute("data-tone"), "warn");
  await set({ tone: undefined });
  assert.equal(find("[data-test=skill-tile]")!.hasAttribute("data-tone"), false);
});

const plugin = { ...skill, name: "impeccable", form: "plugin", brings: { skills: 1, hooks: 3, agents: 5 } } as LibrarySkill;

test("427:C2 a plugin's tile carries its pill and says what it brings, a skill's tile neither", async () => {
  const on = await mount(SkillTile, { name: "impeccable", skill: plugin });
  assert.match(on.find("[data-test=skill-tile-plugin]")!.textContent!, /plugin/);
  assert.match(on.find("[data-test=skill-tile-brings]")!.textContent!, /1 skill, 3 hooks, 5 agents/);
  const off = await mount(SkillTile, { name: "tdd", skill });
  assert.equal(off.find("[data-test=skill-tile-plugin]"), null);
  assert.equal(off.find("[data-test=skill-tile-brings]"), null);
});
