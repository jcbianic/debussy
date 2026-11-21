import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill, SkillDetail, SkillUsage } from "../../utils/agentSkills.ts";
import Skills from "./Skills.vue";

const usage = [
  { name: "tdd", installed: true, in_catalogue: true, calls: 3, last_used: "2026-11-16T10:00:00Z", never_used: false },
  { name: "pr", installed: true, in_catalogue: false, calls: 0, last_used: "", never_used: true },
  { name: "verify", installed: false, in_catalogue: false, calls: 1, last_used: "2026-11-15T10:00:00Z", never_used: false },
] as SkillUsage[];
const catalogue = [
  { name: "tdd", description: "Test first", source: "acme/s", path: "tdd", state: "pulled", version: "abc1234", update: "", origin: "", agents: ["lead"], installed: true },
  { name: "review", description: "Review a diff", source: "acme/s", path: "review", state: "library", version: "", update: "", origin: "", agents: [], installed: false },
] as LibrarySkill[];
const props = { usage, catalogue, detail: null, open: "" };

test("the installed skills say their use, never used when it is, and a skill the catalogue lacks", async () => {
  const { findAll, find } = await mount(Skills, props);
  const [tdd, pr, verify] = findAll("[data-test=agent-skill]");
  assert.match(tdd!.textContent!, /tdd[\s\S]*3 appels · dernier 2026-11-16/);
  assert.match(pr!.textContent!, /pr[\s\S]*ni tiré[\s\S]*jamais utilisé/);
  assert.match(verify!.textContent!, /appelé sans être installé/);
  assert.equal(verify!.querySelector("[data-test=agent-skill-remove]"), null);   // nothing installed to remove
  assert.equal(find("[data-test=agent-skills-page]")!.getAttribute("href"), "/skills");   // the libraries are the page Skills'
});

test("a skill is uninstalled, one of the catalogue installed (only those not yet, with its state), a skill explored", async () => {
  const { find, findAll, emitted } = await mount(Skills, props);
  (findAll("[data-test=agent-skill-remove]")[0] as HTMLButtonElement).click();
  const entries = findAll("[data-test=agent-skill-entry]");
  assert.equal(entries.length, 1);   // tdd is installed already
  assert.match(entries[0]!.textContent!, /review[\s\S]*à tirer/);
  (entries[0]!.querySelector("[data-test=agent-skill-install]") as HTMLButtonElement).click();
  (entries[0]!.querySelector("[data-test=agent-skill-explore]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.uninstall, [[["tdd"]]]);
  assert.deepEqual(emitted.install, [[["review"]]]);
  assert.deepEqual(emitted.explore, [["review"]]);
  assert.ok(find("[data-test=agent-skills-catalogue]"));
});

test("the skill explored shows its SKILL.md without its head and its files, and is closed", async () => {
  const detail = { skill: catalogue[1], text: "---\nname: review\n---\n# Review\n\nRead the diff.", files: ["notes.md"], diff: [] } as SkillDetail;
  const { find, emitted } = await mount(Skills, { ...props, detail });
  const shown = find("[data-test=agent-skill-detail]")!.textContent!;
  assert.match(shown, /Read the diff\.[\s\S]*Fichiers : notes\.md/);
  assert.doesNotMatch(shown, /name: review/);
  (find("[data-test=agent-skill-close]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.explore, [[""]]);
});

test("an empty catalogue says where libraries are plugged; a refusal is shown", async () => {
  const { find } = await mount(Skills, { ...props, catalogue: [], error: "ghost : aucun skill de ce nom" });
  assert.match(find("[data-test=agent-skills-error]")!.textContent!, /aucun skill de ce nom/);
  assert.match(find("[data-test=agent-skills]")!.textContent!, /branchez une bibliothèque sur la page Skills/);
});
