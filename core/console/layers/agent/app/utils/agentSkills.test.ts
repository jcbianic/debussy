import { test } from "node:test";
import assert from "node:assert/strict";
import {
  installable, skillAgents, skillBody, skillCandidates, skillPath, skillProblem, skillState, skillUpdate, skillUpdates, skillUse, skillsFiltered,
  skillsHeld, skillsLibraryRows, skillsOffered, skillsTab, skillsTabQuery, skillsTabs, sourceLine, toNewSkill, toSourceRequest, type LibrarySkill, type SkillSource,
} from "./agentSkills.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const skill = (name: string, state: LibrarySkill["state"], more: Partial<LibrarySkill> = {}) =>
  ({ name, description: `${name} skill`, source: "acme/s", path: name, state, version: "", update: "", origin: "", agents: [], installed: false, ...more }) as LibrarySkill;

test("a skill's use says never used, or its calls and the day of the last one", () => {
  assert.equal(skillUse({ calls: 0, never_used: true, last_used: "" }, "UTC", FR_TONGUE), "jamais utilisé");
  assert.equal(skillUse({ calls: 1, never_used: false, last_used: "2026-11-16T21:00:00Z" }, "UTC", FR_TONGUE), "1 appel · dernier 2026-11-16");
  assert.equal(skillUse({ calls: 1, never_used: false, last_used: "2026-11-16T23:30:00Z" }, "Europe/Paris", FR_TONGUE), "1 appel · dernier 2026-11-17");
  assert.equal(skillUse({ calls: 3, never_used: false, last_used: "" }, "UTC", FR_TONGUE), "3 appels · dernier —");
});

test("an installed skill neither pulled nor the instance's is a problem; the others are not", () => {
  assert.match(skillProblem({ installed: true, in_catalogue: false }, FR_TONGUE), /ni tiré/);
  assert.equal(skillProblem({ installed: true, in_catalogue: true }, FR_TONGUE), "");
  assert.equal(skillProblem({ installed: false, in_catalogue: false }, FR_TONGUE), "");   // called without being installed: nothing to fix
});

test("only the skills not installed yet may be installed, and a source is trimmed and said in a line, or its problem", () => {
  assert.deepEqual(installable([skill("a", "pulled", { installed: true }), skill("b", "library")]).map((s) => s.name), ["b"]);
  assert.equal(toSourceRequest("  acme/skills \n"), "acme/skills");
  assert.equal(sourceLine({ source: "acme/skills", commit: "abc1234", problem: "" }, FR_TONGUE), "acme/skills · @abc1234");
  assert.equal(sourceLine({ source: "/lib", commit: "", problem: "un dossier" }, FR_TONGUE), "/lib · un dossier");
});

test("a skill's state, its update and its agents are said", () => {
  assert.deepEqual(skillState(skill("a", "own"), FR_TONGUE), { label: "de l'instance", tone: "active" });
  assert.deepEqual(skillState(skill("a", "own", { origin: "acme/s@abc1234" }), FR_TONGUE), { label: "fait sien · depuis acme/s@abc1234", tone: "active" });
  assert.deepEqual(skillState(skill("a", "pulled", { version: "abc1234" }), FR_TONGUE), { label: "tiré · abc1234", tone: "ok" });
  assert.deepEqual(skillState(skill("a", "library"), FR_TONGUE), { label: "à tirer", tone: "neutral" });
  assert.equal(skillUpdate(skill("a", "pulled", { version: "abc1234", update: "def5678" }), FR_TONGUE), "abc1234 → def5678");
  assert.equal(skillUpdate(skill("a", "own", { update: "def5678" }), FR_TONGUE), "sa bibliothèque a bougé : def5678");
  assert.equal(skillUpdate(skill("a", "pulled"), FR_TONGUE), "");
  assert.equal(skillAgents(skill("a", "pulled", { agents: ["lead", "dev"] }), FR_TONGUE), "sur lead, dev");
  assert.equal(skillAgents(skill("a", "pulled"), FR_TONGUE), "sur aucun agent");
});

test("the catalogue is narrowed by a word and by what the instance has; its updates and what a library offers are picked", () => {
  const all = [skill("tdd", "pulled", { update: "x" }), skill("pr", "library", { source: "acme/t" }), skill("mine", "own", { update: "y" })];
  assert.deepEqual(skillsFiltered(all, "", "all").map((s) => s.name), ["tdd", "pr", "mine"]);
  assert.deepEqual(skillsFiltered(all, "", "mine").map((s) => s.name), ["tdd", "mine"]);
  assert.deepEqual(skillsFiltered(all, "", "library").map((s) => s.name), ["pr"]);
  assert.deepEqual(skillsFiltered(all, " PR ", "all").map((s) => s.name), ["pr"]);
  assert.deepEqual(skillsFiltered(all, "mine skill", "all").map((s) => s.name), ["mine"]);   // its description is read too
  assert.deepEqual(skillUpdates(all).map((s) => s.name), ["tdd"]);
  assert.deepEqual(skillsHeld(all).map((s) => s.name), ["tdd", "mine"]);   // one of the instance's is applied by no one
  assert.deepEqual(skillsOffered(all, "acme/t").map((s) => s.name), ["pr"]);
  assert.deepEqual(skillsOffered(all, "acme/s"), []);
});

test("the page's tabs are read from the URL, written into it, and counted", () => {
  assert.equal(skillsTab({}), "catalogue");
  assert.equal(skillsTab({ tab: "updates" }), "updates");
  assert.equal(skillsTab({ tab: "odd" }), "catalogue");
  assert.deepEqual(skillsTabQuery("catalogue"), {});
  assert.deepEqual(skillsTabQuery("libraries"), { tab: "libraries" });
  const tabs = skillsTabs([skill("a", "pulled", { update: "x" }), skill("b", "library")], [{ source: "acme/s" } as SkillSource], FR_TONGUE);
  assert.deepEqual(tabs.map((t) => t.label), ["Catalogue (2)", "Bibliothèques (1)", "Mises à jour (1)"]);
});

test("a skill's page, its body without its head, the agents it may go on and a new skill as typed", () => {
  assert.equal(skillPath("a b"), "/skills/a%20b");
  assert.equal(skillBody("---\nname: a\ndescription: x\n---\n# A\n\nBody"), "# A\n\nBody");
  assert.equal(skillBody("# no head"), "# no head");
  const listing = { agents: [{ id: "k7m2qx", shown: "Ravel", declared_by: ["instance"] }, { id: "lead", shown: "lead", declared_by: ["instance"] }, { id: "played", shown: "played", declared_by: [] }] };
  assert.deepEqual(skillCandidates(listing), [{ id: "k7m2qx", name: "Ravel" }, { id: "lead", name: "lead" }]);
  assert.deepEqual(skillCandidates(null), []);
  assert.deepEqual(toNewSkill("  review ", " Check a diff "), { name: "review", description: "Check a diff" });
});

test("the rows of the libraries are those of the usage when it is fresh, else the plain ones, with « Utilisés » left unread", () => {
  const plain = [{ source: "a", used: null, adopted: 1 }] as SkillSource[];
  const usage = [{ source: "a", used: 1, adopted: 1 }] as SkillSource[];
  assert.equal(skillsLibraryRows(plain, usage, false), usage);
  assert.equal(skillsLibraryRows(plain, usage, true), plain); // read again after an act: the fresh plain figures at once
  assert.equal(skillsLibraryRows(plain, null, false), plain); // not read, or failed
  assert.equal(skillsLibraryRows(plain, undefined, true), plain);
});
