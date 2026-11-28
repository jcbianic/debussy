import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill, SkillSource } from "../../utils/agentSkills.ts";
import type { AgentListing } from "../../utils/assignments.ts";
import SkillsCatalogue from "./SkillsCatalogue.vue";

const skill = (name: string, state: LibrarySkill["state"], more: Partial<LibrarySkill> = {}) =>
  ({ name, description: `${name} skill`, source: "acme/s", path: name, folder: "", state, version: "", update: "", origin: "", agents: [], installed: false, ...more }) as LibrarySkill;
const catalogue = [
  skill("mine", "own", { source: "skills/" }),
  skill("tdd", "pulled", { version: "abc1234", update: "def5678", agents: ["lead"] }),
  skill("pr", "library", { agents: ["dev"] }),
];
const sources = [{ source: "acme/s", commit: "abc1234", path: "", available: 2, problem: "" }] as SkillSource[];
const agents = { agents: [{ id: "lead", name: "Ravel", shown: "Ravel", department: "Direction", face: "", declared_by: ["instance"] }] } as unknown as AgentListing;
const press = async (el: Element | null | undefined, type = "click") => { el!.dispatchEvent(new Event(type)); await nextTick(); };
// A head as read: the title, then each part of its meta.
const heads = (findAll: (s: string) => Element[]) => findAll("[data-test=skills-section] > .fold__bar .fold__head")
  .map((h) => [h.querySelector(".fold__title")!, ...h.querySelectorAll(".fold__meta > *")].map((e) => e.textContent).join(" "));

test("the catalogue is in sections, each saying what it holds in its head, with the source on no row", async () => {
  const { findAll } = await mount(SkillsCatalogue, { catalogue, sources });
  assert.deepEqual(heads(findAll), ["skills/ 1 skill", "acme/s 1 tiré · 1 à tirer @abc1234"]);
  const rows = findAll("[data-test=skills-row]");
  assert.equal(rows.length, 3);
  for (const r of rows) assert.doesNotMatch(r.textContent!, /acme\/s|skills\//);
  assert.match(findAll("[data-test=skills-section]")[0]!.querySelector("[data-test=skills-row]")!.textContent!, /mine[\s\S]*de l'instance/);
});

test("a library with a problem says it, and one whose skills are stored elsewhere says how many", async () => {
  const broken = [{ ...sources[0]!, problem: "injoignable" }];
  const { findAll } = await mount(SkillsCatalogue, { catalogue, sources: broken });
  assert.match(heads(findAll)[1]!, /injoignable/);
  assert.equal(findAll("[data-test=skills-problem]")[0]!.getAttribute("data-tone"), "bad");
  const more = await mount(SkillsCatalogue, { catalogue, sources: [{ ...sources[0]!, available: 5 }] });
  assert.match(heads(more.findAll)[1]!, /3 homonymes rangés ailleurs/);
});

test("a skill whose library is unplugged has a section of its own, said unplugged", async () => {
  const { findAll } = await mount(SkillsCatalogue, { catalogue: [skill("old", "pulled", { source: "gone/lib" })], sources: [] });
  assert.deepEqual(heads(findAll), ["skills/ 0 skill", "gone/lib · débranchée 1 tiré"]);
});

test("each skill says its state, its update and its agents, and leads to its page", async () => {
  const { findAll } = await mount(SkillsCatalogue, { catalogue, sources, agents });
  const [mine, pr, tdd] = findAll("[data-test=skills-row]");
  assert.match(mine!.textContent!, /mine[\s\S]*de l'instance[\s\S]*aucun agent/);
  assert.match(tdd!.textContent!, /tiré · abc1234[\s\S]*abc1234 → def5678/);
  assert.match(tdd!.querySelector("[data-test=holders-trigger]")!.getAttribute("aria-label")!, /installé sur 1 agent/);
  assert.equal(tdd!.querySelector("[data-test=holders-agent]")!.textContent!.includes("Ravel"), true);
  assert.doesNotMatch(tdd!.textContent!, /\blead\b/);   // no raw id
  assert.ok(pr!.querySelector("[data-test=holders-trigger]"));   // a skill to pull shows its agents too
  assert.equal(pr!.querySelector("[data-test=holders-unknown]")!.textContent!.trim(), "dev");   // unknown: its id, mono, no link
  assert.equal(tdd!.querySelector("[data-test=skills-open]")!.getAttribute("href"), "/library/skills/tdd");
  assert.equal(findAll("[data-test=skills-update]").length, 1);
});

test("a skill a library offers is pulled from here, the others are not", async () => {
  const { findAll, emitted } = await mount(SkillsCatalogue, { catalogue, sources });
  const pulls = findAll("[data-test=skills-pull]") as HTMLButtonElement[];
  assert.equal(pulls.length, 1);
  pulls[0]!.click();
  assert.deepEqual(emitted.pull, [["pr"]]);
});

test("a term (the bar's) crosses the sections and opens them all, the filter narrows them, and the catalogue says when nothing is left", async () => {
  const { find, findAll, set } = await mount(SkillsCatalogue, { catalogue, sources });
  const open = () => findAll("[data-test=skills-section] > .fold__bar .fold__head").map((h) => h.getAttribute("aria-expanded"));
  await press(findAll("[data-test=skills-section] > .fold__bar .fold__head")[1]!);
  assert.deepEqual(open(), ["true", "false"]);
  await set({ q: "td" });
  assert.equal(findAll("[data-test=skills-row]").length, 1);
  assert.deepEqual(open(), ["true"]);   // only acme/s is left, open though folded before
  await set({ q: "" });
  assert.deepEqual(open(), ["true", "false"]);   // the Director's folding is kept
  await press(findAll("[data-test=skills-filter] button")[2]);
  assert.deepEqual(findAll("[data-test=skills-row]").map((r) => r.querySelector("[data-test=skills-open]")!.textContent), ["pr"]);
  assert.deepEqual(heads(findAll), ["acme/s 1 à tirer @abc1234"]);   // the counts are the result's; skills/ is not empty-stated under a filter
  await set({ q: "ghost" });
  assert.match(find("[data-test=skills-catalogue]")!.textContent!, /Aucun skill ne correspond/);
  assert.equal(findAll("[data-test=skills-section]").length, 0);
});

test("an instance with no skill of its own offers to write one, from skills/", async () => {
  const { find, findAll, emitted, set } = await mount(SkillsCatalogue, { catalogue: catalogue.slice(1), sources });
  const own = findAll("[data-test=skills-section]")[0]!;
  assert.match(own.textContent!, /Aucun skill de l'instance/);
  await press(own.querySelector("[data-test=skills-write]"));
  assert.equal(emitted.write!.length, 1);
  await set({ q: "td" });
  assert.doesNotMatch(find("[data-test=skills-catalogue]")!.textContent!, /Aucun skill de l'instance/);
});

test("an empty catalogue says how to fill it", async () => {
  const { find } = await mount(SkillsCatalogue, { catalogue: [], sources: [] });
  assert.match(find("[data-test=skills-catalogue]")!.textContent!, /branchez une source, ou écrivez-en un/);
});

test("a library of several folders folds them, closed, each with its counts; the root stays above", async () => {
  const folded = [
    skill("root", "library", { folder: "" }), skill("tdd", "pulled", { folder: "skills/engineering", version: "v1", update: "v2" }),
    skill("lint", "pulled", { folder: "skills/engineering", version: "v1" }), skill("pr", "library", { folder: "skills/misc" }),
  ];
  const { findAll, find, set } = await mount(SkillsCatalogue, { catalogue: folded, sources: [{ ...sources[0]!, available: 4 }] });
  const heads = () => findAll("[data-test=skills-folder] > .fold__bar .fold__head");
  const said = () => heads().map((h) => [h.querySelector(".fold__title")!, h.querySelector(".fold__meta")!].map((e) => e.textContent).join(" "));
  assert.deepEqual(said(), ["engineering 2 skills · 2 tirés · 1 mise à jour", "misc 1 skill"]);
  assert.deepEqual(heads().map((e) => e.getAttribute("aria-expanded")), ["false", "false"]);
  const shown = () => findAll("[data-test=skills-row]").filter((e) => !e.closest("[style*='display: none']")).length;
  assert.equal(shown(), 1);   // the root alone: the folded folders hide their rows
  await press(heads()[0]);
  assert.equal(heads()[0]!.getAttribute("aria-expanded"), "true");
  assert.equal(shown(), 3);
  await press(heads()[0]);
  assert.equal(heads()[0]!.getAttribute("aria-expanded"), "false");
  await set({ q: "lint" });
  assert.equal(heads()[0]!.getAttribute("aria-expanded"), "true");   // a search opens what holds a result
  assert.deepEqual(said(), ["engineering 1 skill · 1 tiré"]);
  await set({ q: "" });
  assert.equal(heads()[0]!.getAttribute("aria-expanded"), "false");   // and the chosen fold comes back
});

test("a library of a single folder shows no label", async () => {
  const one = [skill("a", "library", { folder: "skills" }), skill("b", "library", { folder: "skills" })];
  const { findAll } = await mount(SkillsCatalogue, { catalogue: one, sources });
  assert.equal(findAll("[data-test=skills-folder]").length, 0);
  assert.equal(findAll("[data-test=skills-row]").length, 2);
});

const many = { agents: Array.from({ length: 9 }, (_, i) => ({ id: `a${i}`, name: `Agent ${i}`, shown: `Agent ${i}`, department: "", face: "", declared_by: ["instance"] })) } as unknown as AgentListing;

test("every row has an « Installer sur… » icon that lists the agents, ticked where the skill is installed", async () => {
  const { findAll } = await mount(SkillsCatalogue, { catalogue, sources, agents });
  const rows = findAll("[data-test=skills-row]");
  assert.equal(rows.length, 3);
  for (const r of rows) assert.equal(r.querySelector("[data-test=install-trigger]")!.getAttribute("aria-label"), "Installer sur…");
  const [, pr, tdd] = rows;
  const box = (r: Element | undefined) => r!.querySelector("[data-test=install-agent] input") as HTMLInputElement;
  assert.equal(box(tdd).checked, true);   // tdd is installed on lead
  assert.equal(box(pr).checked, false);
  assert.match(tdd!.querySelector("[data-test=install-agent]")!.textContent!, /Ravel/);
  assert.doesNotMatch(tdd!.querySelector("[data-test=install-pop]")!.textContent!, /\blead\b/);
});

test("ticking installs, unticking uninstalls: the agent and the skill are emitted", async () => {
  const { findAll, emitted } = await mount(SkillsCatalogue, { catalogue, sources, agents });
  const [, pr, tdd] = findAll("[data-test=skills-row]");
  const box = (r: Element | undefined) => r!.querySelector("[data-test=install-agent] input") as HTMLInputElement;
  box(pr).checked = true;
  await press(box(pr), "change");
  box(tdd).checked = false;
  await press(box(tdd), "change");
  assert.deepEqual(emitted.install, [["lead", "pr"]]);
  assert.deepEqual(emitted.uninstall, [["lead", "tdd"]]);
});

test("the popover says the effect comes at the next session, and that a skill to pull is pulled first", async () => {
  const { findAll } = await mount(SkillsCatalogue, { catalogue, sources, agents });
  const [, pr, tdd] = findAll("[data-test=skills-row]");
  assert.match(tdd!.querySelector("[data-test=install-note]")!.textContent!, /à committer[\s\S]*gardent leurs skills/);
  assert.doesNotMatch(tdd!.querySelector("[data-test=install-note]")!.textContent!, /tiré d'abord/);
  assert.match(pr!.querySelector("[data-test=install-note]")!.textContent!, /tiré d'abord/);
});

test("with no agent that has a file, the icon stays and the popover says so", async () => {
  const none = { agents: [{ id: "played", name: "p", shown: "p", department: "", face: "", declared_by: [] }] } as unknown as AgentListing;
  for (const listing of [none, null]) {
    const { findAll } = await mount(SkillsCatalogue, { catalogue, sources, agents: listing });
    const row = findAll("[data-test=skills-row]")[0]!;
    assert.ok(row.querySelector("[data-test=install-trigger]"));
    assert.equal(row.querySelectorAll("[data-test=install-agent]").length, 0);
    assert.match(row.querySelector("[data-test=install-pop]")!.textContent!, /Aucun agent n'a de fichier dans l'instance/);
  }
});

test("past eight agents the popover offers a search by name; up to eight it does not", async () => {
  const few = await mount(SkillsCatalogue, { catalogue, sources, agents });
  assert.equal(few.findAll("[data-test=install-search]").length, 0);
  const { findAll } = await mount(SkillsCatalogue, { catalogue, sources, agents: many });
  const row = findAll("[data-test=skills-row]")[0]!;
  const search = row.querySelector("[data-test=install-search]") as HTMLInputElement;
  assert.equal(row.querySelectorAll("[data-test=install-agent]").length, 9);
  search.value = "agent 7";
  await press(search, "input");
  assert.deepEqual([...row.querySelectorAll("[data-test=install-agent]")].map((e) => e.textContent!.trim()), ["Agent 7"]);
});

test("the agents' boxes are disabled while busy, the icon never", async () => {
  const { findAll } = await mount(SkillsCatalogue, { catalogue, sources, agents, busy: true });
  const row = findAll("[data-test=skills-row]")[0]!;
  assert.equal((row.querySelector("[data-test=install-agent] input") as HTMLInputElement).disabled, true);
  assert.equal((row.querySelector("[data-test=install-trigger]") as HTMLButtonElement).disabled, false);
});

test("a section of a library asks to filter by its source; none does once the catalogue is filtered, and then it holds that source alone", async () => {
  const { findAll, emitted, set } = await mount(SkillsCatalogue, { catalogue, sources, agents });
  const by = findAll("[data-test=library-by]");
  assert.equal(by.length, 1, "skills/ is no source to filter by");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/s"]]);
  await set({ source: "acme/s" });
  assert.equal(findAll("[data-test=library-by]").length, 0);
  assert.deepEqual(findAll("[data-test=skills-section]").map((s) => s.querySelector(".fold__title")!.textContent), ["acme/s"]);
});

test("the catalogue has no search field of its own: the bar's term is its `q`", async () => {
  const { find } = await mount(SkillsCatalogue, { catalogue, sources });
  assert.equal(find("[data-test=skills-search]"), null);
  assert.ok(find("[data-test=skills-filter]"), "the filter of state stays");
});

test("a term in `q` opens every section, though the Director folded one, and gives them back when it goes", async () => {
  const { findAll, set } = await mount(SkillsCatalogue, { catalogue, sources });
  const open = () => findAll("[data-test=skills-section] > .fold__bar .fold__head").map((h) => h.getAttribute("aria-expanded"));
  await press(findAll("[data-test=skills-section] > .fold__bar .fold__head")[1]!);
  assert.deepEqual(open(), ["true", "false"]);
  await set({ q: "skill" });
  assert.deepEqual(open(), ["true", "true"]);
  await set({ q: "" });
  assert.deepEqual(open(), ["true", "false"]);
});
