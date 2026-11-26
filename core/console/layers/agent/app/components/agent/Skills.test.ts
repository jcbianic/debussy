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
  { name: "tdd", description: "Test first", source: "acme/s", path: "tdd", folder: "", state: "pulled", version: "abc1234", update: "", origin: "", agents: ["lead"], installed: true },
  { name: "review", description: "Review a diff", source: "acme/s", path: "review", folder: "", state: "library", version: "", update: "", origin: "", agents: [], installed: false },
] as LibrarySkill[];
const props = { usage, catalogue, detail: null, open: "" };
const names = (root: Element | null) => [...root!.querySelectorAll("[data-test=skill-card]")].map((c) => c.querySelector(".agent-skill-name")!.textContent!.trim());

test("two groups, installed then to install, each with its cards", async () => {
  const { find, findAll } = await mount(Skills, props);
  assert.deepEqual(findAll("h3").map((h) => h.textContent!.replace(/\s+/g, " ").trim()), ["Installés 2", "À installer 2"]);
  assert.deepEqual(names(find("[data-test=agent-skills-installed]")), ["pr", "tdd"]);
  assert.deepEqual(names(find("[data-test=agent-skills-available]")), ["review", "verify"]);
  assert.equal(find("table"), null);
});

test("a skill says its use, never used when it is; pr is no longer in the catalogue, with no opener", async () => {
  const { find } = await mount(Skills, props);
  const card = (n: string) => find(`[data-test=agent-skills-installed] [data-skill=${n}]`)?.closest("[data-test=skill-card]") ?? [...document.querySelectorAll("[data-test=skill-card]")].find((c) => c.textContent!.includes(n))!;
  assert.match(card("tdd").textContent!, /3 appels · dernier 2026-11-16/);
  assert.match(card("pr").textContent!, /plus au catalogue/);
  assert.equal(find("button[data-skill=pr]"), null);
  assert.match(card("verify").textContent!, /appelé, pas installé/);
  assert.equal(card("verify").querySelector("button"), null);
});

test("a skill installed and never used says so", async () => {
  const { find } = await mount(Skills, { ...props, usage: [{ ...usage[0], never_used: true, calls: 0 }] as SkillUsage[] });
  assert.match(find("[data-skill=tdd]")!.closest("[data-test=skill-card]")!.textContent!, /jamais utilisé/);
});

test("install and uninstall emit with the name and do not open; the name opens", async () => {
  const { find, emitted } = await mount(Skills, props);
  (find("[data-skill=tdd]")!.closest("[data-test=skill-card]")!.querySelector("[data-test=agent-skill-remove]") as HTMLButtonElement).click();
  const review = find("[data-skill=review]")!.closest("[data-test=skill-card]")!;
  const install = review.querySelector("[data-test=agent-skill-install]") as HTMLButtonElement;
  assert.match(install.getAttribute("aria-label")!, /Tirer et installer review/);
  install.click();
  assert.deepEqual(emitted.uninstall, [[["tdd"]]]);
  assert.deepEqual(emitted.install, [[["review"]]]);
  assert.equal(emitted.explore, undefined);
  (find("[data-skill=review]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.explore, [["review"]]);
});

test("the empties: nothing at all, nothing installed, everything installed", async () => {
  const none = await mount(Skills, { ...props, catalogue: [], usage: [] });
  assert.match(none.find("[data-test=agent-skills]")!.textContent!, /branchez une source sur la page Bibliothèque/);
  assert.match(none.find("[data-test=agent-skills]")!.textContent!, /Aucun skill installé/);
  const all = await mount(Skills, { ...props, catalogue: [catalogue[0]], usage: [usage[0]] });
  assert.match(all.find("[data-test=agent-skills]")!.textContent!, /Tous les skills du catalogue sont installés/);
});

test("a refusal and the link to the Library are shown; the detail fold remains", async () => {
  const detail = { skill: catalogue[1], text: "---\nname: review\n---\n# Review\n\nRead the diff.", files: ["notes.md"], diff: [] } as SkillDetail;
  const { find } = await mount(Skills, { ...props, detail, error: "ghost : aucun skill de ce nom" });
  assert.match(find("[data-test=agent-skills-error]")!.textContent!, /aucun skill de ce nom/);
  assert.equal(find("[data-test=agent-skills-page]")!.getAttribute("href"), "/library");
  assert.match(find("[data-test=agent-skill-detail]")!.textContent!, /Read the diff\./);
});
