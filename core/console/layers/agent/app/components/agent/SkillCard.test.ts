import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import SkillCard from "./SkillCard.vue";

const skill = { name: "tdd", description: "Test first", source: "acme/s", path: "tdd", folder: "dev", state: "pulled", version: "abc1234", update: "", origin: "", agents: [], installed: false } as LibrarySkill;

test("a card says its name, description, source with folder, and state", async () => {
  const { find } = await mount(SkillCard, { name: "tdd", skill, folder: "dev" });
  const text = find("[data-test=skill-card]")!.textContent!;
  assert.match(text, /tdd/);
  assert.match(text, /Test first/);
  assert.match(text, /acme\/s \/ dev/);
  assert.match(text, /tiré · abc1234/);
});

test("without a folder the source stands alone", async () => {
  const { find } = await mount(SkillCard, { name: "tdd", skill });
  assert.doesNotMatch(find("[data-test=skill-card]")!.textContent!, /acme\/s \//);
});

test("the name is the button that opens: a dialog opener, which emits open", async () => {
  const { find, emitted } = await mount(SkillCard, { name: "tdd", skill });
  const open = find("[data-skill=tdd]") as HTMLButtonElement;
  assert.equal(open.tagName, "BUTTON");
  assert.equal(open.getAttribute("type"), "button");
  assert.equal(open.getAttribute("aria-haspopup"), "dialog");
  open.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("the meta and act slots are drawn", async () => {
  const { find } = await mount(SkillCard, { name: "tdd", skill }, { meta: () => "3 appels", act: () => "ACT" });
  assert.match(find("[data-test=skill-card-meta]")!.textContent!, /3 appels/);
  assert.match(find("[data-test=skill-card-act]")!.textContent!, /ACT/);
});

test("with no skill line the card has no opener, description nor source", async () => {
  const { find } = await mount(SkillCard, { name: "verify", skill: null });
  assert.equal(find("button"), null);
  assert.match(find("[data-test=skill-card]")!.textContent!, /verify/);
  assert.equal(find("[data-test=skill-card-source]"), null);
});

test("data-tone follows the tone", async () => {
  const { find, set } = await mount(SkillCard, { name: "tdd", skill, tone: "warn" });
  assert.equal(find("[data-test=skill-card]")!.getAttribute("data-tone"), "warn");
  await set({ tone: undefined });
  assert.equal(find("[data-test=skill-card]")!.hasAttribute("data-tone"), false);
});
