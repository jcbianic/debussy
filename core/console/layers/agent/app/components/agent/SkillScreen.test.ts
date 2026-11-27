import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill, SkillDetail } from "../../utils/agentSkills.ts";
import SkillScreen from "./SkillScreen.vue";

const skill = { name: "tdd", description: "Test first, always", source: "acme/s", path: "tdd", folder: "", state: "pulled", version: "abc1234", update: "", origin: "", agents: ["lead"], installed: true } as LibrarySkill;
const detail = { skill: { ...skill, installed: false, state: "library" }, text: "---\nname: tdd\n---\n# Tdd\n\nRed, green.", files: ["notes.md"], diff: [] } as SkillDetail;
const mounted = (more: Record<string, unknown> = {}, slots?: Record<string, () => unknown>) => mount(SkillScreen, { open: true, skill, detail, ...more }, slots);

test("the head says the name, the state, the source and the whole description", async () => {
  const { find } = await mounted();
  const text = find("[data-test=skill-screen]")!.textContent!;
  assert.equal(find("[data-modal]")!.getAttribute("data-modal"), "tdd");
  assert.match(text, /acme\/s/);
  assert.match(text, /Test first, always/);
});

test("while reading, an aria-busy indicator; nothing else of the body", async () => {
  const { find } = await mounted({ detail: null });
  assert.equal(find("[data-test=skill-screen-reading]")!.getAttribute("aria-busy"), "true");
  assert.equal(find("[data-test=skill-screen-body]"), null);
});

test("a failed reading is a bad notice with « Réessayer », which emits retry", async () => {
  const { find, emitted } = await mounted({ detail: null, readError: "panne" });
  assert.equal(find("[data-test=skill-screen-reading]"), null);
  assert.match(find("[data-test=skill-screen-read-error]")!.textContent!, /panne/);
  (find("[data-test=skill-screen-retry]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.retry, [[]]);
});

test("once read: the SKILL.md without its head, then the files", async () => {
  const { find } = await mounted();
  const body = find("[data-test=skill-screen-body]")!.textContent!;
  assert.match(body, /Red, green\./);
  assert.doesNotMatch(body, /name: tdd/);
  assert.match(find("[data-test=skill-screen-files]")!.textContent!, /notes\.md/);
});

test("what it shows follows the agent's line, never the detail's state (the detail says it is not installed, to pull)", async () => {
  const { find } = await mounted();
  assert.match(find("[data-test=skill-screen-head]")!.textContent!, /abc1234/);
  const other = await mounted({ skill: { ...skill, state: "library", version: "", installed: false }, detail: { ...detail, skill: { ...skill, state: "pulled", installed: true } } });
  assert.doesNotMatch(other.find("[data-test=skill-screen-head]")!.textContent!, /abc1234/);
});

test("a refusal is an alert above the body", async () => {
  const { find } = await mounted({ error: "refusé" });
  const alert = find("[data-test=skill-screen-error]")!;
  assert.equal(alert.getAttribute("role"), "alert");
  assert.match(alert.textContent!, /refusé/);
});

test("the footer links to the skill's page in the Library and carries the act slot", async () => {
  const { find } = await mounted({}, { act: () => "ACT-HERE", meta: () => "META-HERE" });
  assert.equal(find("[data-test=skill-screen-library]")!.getAttribute("href"), "/library/skills/tdd");
  assert.match(find("[data-test=skill-screen]")!.textContent!, /META-HERE/);
  assert.match(find("[data-test=skill-screen]")!.textContent!, /ACT-HERE/);
});
