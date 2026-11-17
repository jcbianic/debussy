import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill, SkillDetail, SkillSource, SkillUsage } from "../../utils/agentSkills.ts";
import Skills from "./Skills.vue";

const usage = [
  { name: "tdd", installed: true, in_catalogue: true, calls: 3, last_used: "2026-11-16T10:00:00Z", never_used: false },
  { name: "pr", installed: true, in_catalogue: false, calls: 0, last_used: "", never_used: true },
  { name: "verify", installed: false, in_catalogue: false, calls: 1, last_used: "2026-11-15T10:00:00Z", never_used: false },
] as SkillUsage[];
const catalogue = [
  { name: "tdd", description: "Test first", source: "acme/s", installed: true },
  { name: "review", description: "Review a diff", source: "acme/s", installed: false },
] as LibrarySkill[];
const sources = [{ source: "acme/s", kind: "remote", skills: 2, path: "/rt" }] as SkillSource[];
const props = { usage, catalogue, sources, detail: null, open: "" };

test("the installed skills say their use, never used when it is, and a skill no library holds any more", async () => {
  const { findAll } = await mount(Skills, props);
  const [tdd, pr, verify] = findAll("[data-test=agent-skill]");
  assert.match(tdd!.textContent!, /tdd[\s\S]*3 appels · dernier 2026-11-16/);
  assert.match(pr!.textContent!, /pr[\s\S]*aucune bibliothèque[\s\S]*jamais utilisé/);
  assert.match(verify!.textContent!, /appelé sans être installé/);
  assert.equal(verify!.querySelector("[data-test=agent-skill-remove]"), null);   // nothing installed to remove
});

test("a skill is uninstalled, one of the catalogue installed (only those not yet), a skill explored", async () => {
  const { find, findAll, emitted } = await mount(Skills, props);
  (findAll("[data-test=agent-skill-remove]")[0] as HTMLButtonElement).click();
  const entries = findAll("[data-test=agent-skill-entry]");
  assert.equal(entries.length, 1);   // tdd is installed already
  (entries[0]!.querySelector("[data-test=agent-skill-install]") as HTMLButtonElement).click();
  (entries[0]!.querySelector("[data-test=agent-skill-explore]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.uninstall, [[["tdd"]]]);
  assert.deepEqual(emitted.install, [[["review"]]]);
  assert.deepEqual(emitted.explore, [["review"]]);
  assert.ok(find("[data-test=agent-skills-catalogue]"));
});

test("the skill explored shows its SKILL.md and its files, and is closed", async () => {
  const detail = { name: "review", description: "Review a diff", source: "acme/s", text: "# Review\n\nRead the diff.", files: ["notes.md"] } as SkillDetail;
  const { find, emitted } = await mount(Skills, { ...props, detail });
  assert.match(find("[data-test=agent-skill-detail]")!.textContent!, /Read the diff\.[\s\S]*Fichiers : notes\.md/);
  (find("[data-test=agent-skill-close]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.explore, [[""]]);
});

test("a library is plugged from what the Director wrote, unplugged, updated; a refusal is shown", async () => {
  const { find, findAll, emitted, set } = await mount(Skills, { ...props, error: "une source vide est refusée", source: "  acme/other " });
  assert.match(find("[data-test=agent-skills-error]")!.textContent!, /source vide/);
  assert.match(find("[data-test=agent-skill-source]")!.textContent!, /acme\/s · dépôt Git · 2 skills/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  (find("[data-test=agent-source-remove]") as HTMLButtonElement).click();
  (find("[data-test=agent-source-update]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.plug, [["acme/other"]]);
  assert.deepEqual(emitted.unplug, [["acme/s"]]);
  assert.deepEqual(emitted.update, [[]]);
  await set({ source: "  " });
  assert.equal((find("[data-test=agent-source-add]") as HTMLButtonElement).disabled, true);   // nothing to plug
  assert.equal(findAll("[data-test=agent-skill-source]").length, 1);
});
