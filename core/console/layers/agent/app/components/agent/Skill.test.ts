import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill, SkillDetail } from "../../utils/agentSkills.ts";
import Skill from "./Skill.vue";

const line = (more: Partial<LibrarySkill>) =>
  ({ name: "tdd", description: "Test first", source: "acme/s", path: "tdd", state: "pulled", version: "abc1234", update: "", origin: "", agents: ["lead"], installed: false, form: "skill", brings: {}, ...more }) as LibrarySkill;
const detail = (more: Partial<LibrarySkill> = {}, diff: string[] = []) =>
  ({ skill: line(more), text: "---\nname: tdd\n---\n# TDD\n\nTest first.", files: ["notes.md"], diff }) as SkillDetail;

test("a pulled skill shows its SKILL.md without its head and its files, and cannot be edited", async () => {
  const { find } = await mount(Skill, { detail: detail(), agents: [{ id: "lead", name: "lead" }, { id: "dev", name: "dev" }] });
  const text = find("[data-test=skill-text]")!.textContent!;
  assert.match(text, /Test first\./);
  assert.doesNotMatch(text, /name: tdd/);
  assert.match(find("[data-test=skill-files]")!.textContent!, /notes\.md/);
  assert.equal(find("[data-test=skill-edit]"), null);
  assert.equal(find("[data-test=skill-update]"), null);
});

test("its update shows the diff and the agents it reaches; what a library did to one made its own applies nothing", async () => {
  const pulled = await mount(Skill, { detail: detail({ update: "def5678" }, ["-old", "+new"]), agents: [] });
  assert.match(pulled.find("[data-test=skill-update]")!.textContent!, /abc1234 → def5678[\s\S]*Installé sur lead[\s\S]*\+new/);
  await pulled.set({ detail: detail({ update: "def5678", agents: [] }, ["+new"]) });
  assert.match(pulled.find("[data-test=skill-update]")!.textContent!, /Installé sur aucun agent/);
  const own = await mount(Skill, { detail: detail({ state: "own", origin: "acme/s@abc1234", update: "def5678" }, ["+new"]), agents: [] });
  assert.match(own.find("[data-test=skill-update]")!.textContent!, /Ce que acme\/s a changé depuis[\s\S]*Rien n'est appliqué/);
});

test("a skill of the instance is edited and its text saved", async () => {
  const { find, emitted } = await mount(Skill, { detail: detail({ state: "own" }), agents: [] });
  (find("[data-test=skill-edit]") as HTMLButtonElement).click();
  await nextTick();
  const draft = find("[data-test=skill-draft]") as HTMLTextAreaElement;
  assert.match(draft.value, /^---\nname: tdd/);
  draft.value = "---\nname: tdd\n---\nOurs";
  draft.dispatchEvent(new Event("input"));
  await nextTick();
  (find("[data-test=skill-save]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.save, [["---\nname: tdd\n---\nOurs"]]);
});

test("the agents it is on are ticked: ticking installs, unticking uninstalls; a refusal is shown", async () => {
  const { find, findAll, emitted } = await mount(Skill, { detail: detail(), agents: [{ id: "lead", name: "Ravel" }, { id: "dev", name: "dev" }], error: "tdd est installé sur lead" });
  assert.match(find("[data-test=skill-error]")!.textContent!, /installé sur lead/);
  assert.deepEqual(findAll("[data-test=skill-agent]").map((a) => a.textContent), ["Ravel", "dev"]);
  const [lead, dev] = findAll("[data-test=skill-agent] input") as HTMLInputElement[];
  assert.equal(lead!.checked, true);
  lead!.click();
  dev!.click();
  await nextTick();
  assert.deepEqual(emitted.uninstall, [["lead"]]);
  assert.deepEqual(emitted.install, [["dev"]]);
});

test("with no agent of the instance, it says so; one to pull says it is pulled first", async () => {
  const { find } = await mount(Skill, { detail: detail({ state: "library", agents: [] }), agents: [] });
  assert.match(find("[data-test=skill-agents]")!.textContent!, /Aucun agent n'a de fichier[\s\S]*le skill tiré d'abord/);
});

test("until the agents are read, it says neither that there is none nor the id of one", async () => {
  const { find } = await mount(Skill, { detail: detail({ update: "def5678", agents: ["k7m2qx"] }, ["+new"]), agents: undefined });
  assert.doesNotMatch(find("[data-test=skill]")!.textContent!, /Aucun agent|k7m2qx/);
  assert.match(find("[data-test=skill-update]")!.textContent!, /Installé sur …/);
});
