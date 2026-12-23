import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill, SkillDetail, SkillUsage } from "../../utils/agentSkills.ts";
import Skills from "./Skills.vue";

const usage = [
  { name: "tdd", installed: true, in_catalogue: true, calls: 3, last_used: "2026-11-16T10:00:00Z", never_used: false, uncallable: "" },
  { name: "pr", installed: true, in_catalogue: false, calls: 0, last_used: "", never_used: true, uncallable: "no_tool" },
  { name: "verify", installed: false, in_catalogue: false, calls: 1, last_used: "2026-11-15T10:00:00Z", never_used: false, uncallable: "" },
] as SkillUsage[];
const catalogue = [
  { name: "tdd", description: "Test first", source: "acme/s", path: "tdd", folder: "", state: "pulled", version: "abc1234", update: "", origin: "", agents: ["lead"], installed: true },
  { name: "review", description: "Review a diff", source: "acme/s", path: "review", folder: "", state: "library", version: "", update: "", origin: "", agents: [], installed: false, form: "skill", brings: {} },
] as LibrarySkill[];
const props = { usage, catalogue, detail: null, open: "" };
const names = (root: Element | null) => [...root!.querySelectorAll("[data-test=skill-tile]")].map((c) => c.querySelector(".agent-skill-name")!.textContent!.trim());

test("two groups, installed then to install, each with its tiles", async () => {
  const { find, findAll } = await mount(Skills, props);
  assert.deepEqual(findAll("h3").map((h) => h.textContent!.replace(/\s+/g, " ").trim()), ["Installés 2", "À installer 2"]);
  assert.deepEqual(names(find("[data-test=agent-skills-installed]")), ["pr", "tdd"]);
  assert.deepEqual(names(find("[data-test=agent-skills-available]")), ["review", "verify"]);
  assert.equal(find("table"), null);
});

test("an installed skill the agent cannot call says why; one it can says nothing", async () => {
  await mount(Skills, props);
  const tile = (n: string) => [...document.querySelectorAll("[data-test=skill-tile]")].find((c) => c.querySelector(".agent-skill-name")?.textContent?.trim() === n)!;
  assert.equal(tile("tdd").querySelector("[data-test=agent-skill-uncallable]"), null);
  assert.match(tile("pr").querySelector("[data-test=agent-skill-uncallable]")!.textContent!, /non appelable : outil Skill absent/);
});

test("a pulled skill reserved to the human offers « Rendre appelable », which emits its name; no other uncallable one does", async () => {
  const human = [{ ...usage[0], uncallable: "human_only" }, { ...usage[1], uncallable: "human_only" }] as SkillUsage[];
  const { findAll, emitted } = await mount(Skills, { ...props, usage: human });
  const tile = (n: string) => findAll("[data-test=skill-tile]").find((c) => c.querySelector(".agent-skill-name")?.textContent?.trim() === n)!;
  assert.match(tile("tdd").textContent!, /réservé à l'humain.*rendez-le appelable/);
  (tile("tdd").querySelector("[data-test=agent-skill-unlock]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.unlock, [["tdd"]]);
  assert.equal(tile("pr").querySelector("[data-test=agent-skill-unlock]"), null);
  const none = await mount(Skills, props);
  assert.equal(none.find("[data-test=agent-skill-unlock]"), null);
});

test("the uncallable messages say the remedy", async () => {
  const { find } = await mount(Skills, props);
  const pr = find("[data-test=agent-skill-uncallable]")!.textContent!;
  assert.match(pr, /ajoutez Skill aux outils autorisés/);
});

test("a skill says its use, never used when it is; pr is no longer in the catalogue, with no opener", async () => {
  const { find, findAll } = await mount(Skills, props);
  const tile = (n: string) => find(`[data-test=agent-skills-installed] [data-skill=${n}]`)?.closest("[data-test=skill-tile]") ?? findAll("[data-test=skill-tile]").find((c) => c.textContent!.includes(n))!;   // this mount's tiles alone: another test's, left in the document, are not its
  assert.match(tile("tdd").textContent!, /3 appels · dernier 2026-11-16/);
  assert.match(tile("pr").textContent!, /absent du catalogue : ses sessions ne l'ont pas/);
  const remove = tile("pr").querySelector("[data-test=agent-skill-remove]")!;
  assert.deepEqual([remove.textContent!.trim(), remove.getAttribute("aria-label")], ["Retirer", "Retirer pr"]);
  assert.equal(find("button[data-skill=pr]"), null);
  assert.match(tile("verify").textContent!, /appelé, pas installé/);
  assert.equal(tile("verify").querySelector("button"), null);
});

test("a skill installed and never used says so", async () => {
  const { find } = await mount(Skills, { ...props, usage: [{ ...usage[0], never_used: true, calls: 0 }] as SkillUsage[] });
  assert.match(find("[data-skill=tdd]")!.closest("[data-test=skill-tile]")!.textContent!, /jamais utilisé/);
});

test("install and uninstall emit with the name and do not open; the name opens", async () => {
  const { find, emitted } = await mount(Skills, props);
  (find("[data-skill=tdd]")!.closest("[data-test=skill-tile]")!.querySelector("[data-test=agent-skill-remove]") as HTMLButtonElement).click();
  const review = find("[data-skill=review]")!.closest("[data-test=skill-tile]")!;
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

const detail = { skill: { ...catalogue[1], installed: false }, text: "---\nname: tdd\n---\n# Tdd\n\nRead the diff.", files: ["notes.md"], diff: [] } as SkillDetail;

test("a refusal outside a dialog is at the top, with the link to the Library; the detail fold is gone", async () => {
  const { find } = await mount(Skills, { ...props, error: "ghost : aucun skill de ce nom" });
  assert.match(find("[data-test=agent-skills-error]")!.textContent!, /aucun skill de ce nom/);
  assert.equal(find("[data-test=agent-skills-page]")!.getAttribute("href"), "/library");
  assert.equal(find("[data-test=agent-skill-detail]"), null);
  assert.equal(find("[data-test=skill-screen]"), null);
});

test("open on an installed skill shows its dialog with Uninstall; the error goes in it, and back to the top once it is closed", async () => {
  const { find, set } = await mount(Skills, { ...props, open: "tdd", detail: { ...detail, skill: catalogue[0] }, error: "refusé" });
  const screen = find("[data-test=skill-screen]")!;
  assert.match(screen.textContent!, /Read the diff\./);
  assert.ok(screen.querySelector("[data-test=agent-skill-remove]"));
  assert.match(screen.textContent!, /3 appels/);
  assert.match(find("[data-test=skill-screen-error]")!.textContent!, /refusé/);
  assert.equal(find("[data-test=agent-skills-error]"), null);
  await set({ open: "" });
  assert.equal(find("[data-test=skill-screen]"), null);
  assert.match(find("[data-test=agent-skills-error]")!.textContent!, /refusé/);
});

test("the dialog's own button acts on the skill and emits install, the dialog staying the page's to keep open", async () => {
  const { find, emitted } = await mount(Skills, { ...props, open: "review", detail });
  (find("[data-test=skill-screen] [data-test=agent-skill-install]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.install, [[["review"]]]);
  assert.equal(emitted.explore, undefined);
});

test("a reading that failed is told in the dialog, and Réessayer asks the same skill again", async () => {
  const { find, emitted } = await mount(Skills, { ...props, open: "review", readError: "panne" });
  (find("[data-test=skill-screen-retry]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.explore, [["review"]]);
});

test("closing the dialog gives the focus back to the tile, even when the skill changed group", async () => {
  document.body.replaceChildren();   // the earlier tests' mounts stay in the document, and the focus looks the tile up there
  const { find, set } = await mount(Skills, { ...props, open: "review", detail });
  assert.equal(find("[data-skill=review]")!.closest("[data-test=agent-skills-available]") !== null, true);
  await set({ open: "", usage: [...usage, { name: "review", installed: true, in_catalogue: true, calls: 0, last_used: "", never_used: true }], catalogue: [catalogue[0], { ...catalogue[1], installed: true }] });
  await new Promise((r) => setTimeout(r, 0));
  const button = find("[data-skill=review]")!;
  assert.ok(button.closest("[data-test=agent-skills-installed]"));
  assert.equal(document.activeElement, button);
});

const type = (el: Element, value: string) => { (el as HTMLInputElement).value = value; el.dispatchEvent(new Event("input", { bubbles: true })); };
const shown = (root: Element | null) => [...root!.querySelectorAll("[data-skill]")].map((b) => b.getAttribute("data-skill"));

test("the search field carries data-search; typing narrows both groups", async () => {
  const { find } = await mount(Skills, { ...props, usage: [usage[0]] as SkillUsage[], catalogue: [{ ...catalogue[0], description: "Test first" }, { ...catalogue[1], description: "Review a TEST diff" }] as LibrarySkill[] });
  const field = find("input[data-search]")!;
  assert.ok(field);
  type(field, "TEST");
  await nextTick();
  assert.deepEqual(shown(find("[data-test=agent-skills-installed]")), ["tdd"]);
  assert.deepEqual(shown(find("[data-test=agent-skills-available]")), ["review"]);
  type(field, "tdd");
  await nextTick();
  assert.equal(find("[data-test=agent-skills-available]"), null);
});

const many = [...catalogue, ...["b/one", "c/two", "d/three", "e/four"].map((source, i) => ({ ...catalogue[1], name: `s${i}`, source, state: "library" })) ] as LibrarySkill[];

test("a source filters, combines with the search; six sources make a native select", async () => {
  const few = await mount(Skills, props);
  assert.ok(few.find("[data-test=agent-skills-source] button"));
  const { find, findAll } = await mount(Skills, { ...props, catalogue: many });
  const select = find("select[data-test=agent-skills-source]") as HTMLSelectElement;
  assert.deepEqual([...select.options].map((o) => o.value), ["all", "skills/", "acme/s", "b/one", "c/two", "d/three", "e/four"]);
  select.value = "b/one";
  select.dispatchEvent(new Event("change", { bubbles: true }));
  await nextTick();
  assert.deepEqual(findAll("[data-skill]").map((b) => b.getAttribute("data-skill")), ["s0"]);
  type(find("input[data-search]")!, "zzz");
  await nextTick();
  assert.match(find("[data-test=agent-skills]")!.textContent!, /Aucun skill ne correspond/);
});

test("nothing matches: one message and « Effacer » gives everything back", async () => {
  const { find } = await mount(Skills, props);
  type(find("input[data-search]")!, "zzz");
  await nextTick();
  assert.equal(find("[data-test=agent-skills-none]")!.textContent!.includes("Aucun skill ne correspond"), true);
  (find("[data-test=agent-skills-clear]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(find("[data-test=agent-skills-none]"), null);
  assert.deepEqual(shown(find("[data-test=agent-skills-installed]")), ["tdd"]);
});

test("one group empty under a filter says no match in that group, not the plain empty", async () => {
  const { find } = await mount(Skills, props);
  type(find("input[data-search]")!, "tdd");
  await nextTick();
  assert.match(find("[data-test=agent-skills-available-none]")!.textContent!, /Aucun skill ne correspond/);
  assert.equal(find("[data-test=agent-skills-none]"), null);
});
