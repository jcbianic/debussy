import { test } from "node:test";
import assert from "node:assert/strict";
import {
  agentSkillTiles, agentSkillGroups, agentSkillSources, candidatesMatching, skillAgents, skillBody, skillCandidates, skillHolders, skillPath, skillState, skillUncallable, skillUpdate, skillUpdates, skillUse, skillsFiltered,
  skillMatch, skillsCounts, skillsGrouped, skillsLibraryRows, skillsOffered, skillsTally, sourceMatch, sourcesTally, toNewSkill, type LibrarySkill, type SkillSource,
  skillBrings,
} from "./agentSkills.ts";
import type { AgentListing } from "./assignments.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const skill = (name: string, state: LibrarySkill["state"], more: Partial<LibrarySkill> = {}) =>
  ({ name, description: `${name} skill`, source: "acme/s", path: name, folder: "", state, version: "", update: "", origin: "", agents: [], installed: false, form: "skill", brings: {}, ...more }) as LibrarySkill;

const LISTING = { agents: [
  { id: "lead", name: "Lea", shown: "Lea", title: "Cheffe", description: "Mène.", department: "Direction", face: "lead.png" }, { id: "dev", name: "Dora", shown: "Dora", title: "", description: "", department: "Atelier", face: "" },
] } as unknown as AgentListing;

test("the holders of a skill are the agents by name, sorted, with their department and face; an unknown id comes last", () => {
  assert.deepEqual(skillHolders(["lead", "ghost", "dev"], LISTING), [
    { id: "dev", name: "Dora", title: "", description: "", persona: { id: "dev", name: "Dora", has_face: false }, known: true },
    { id: "lead", name: "Lea", title: "Cheffe", description: "Mène.", persona: { id: "lead", name: "Lea", has_face: true }, known: true },
    { id: "ghost", name: "ghost", title: "", description: "", persona: { id: "ghost", name: "ghost", has_face: false }, known: false },
  ]);
});

test("while the agents are not read, every id is unknown, in the order given", () => {
  assert.deepEqual(skillHolders(["b", "a"], null).map((h) => [h.id, h.known]), [["b", false], ["a", false]]);
  assert.deepEqual(skillHolders(["a"], undefined).map((h) => h.known), [false]);
  assert.deepEqual(skillHolders([], LISTING), []);
});

test("a skill's use says never used, or its calls and the day of the last one", () => {
  assert.equal(skillUse({ calls: 0, never_used: true, last_used: "" }, "UTC", FR_TONGUE), "jamais utilisé");
  assert.equal(skillUse({ calls: 1, never_used: false, last_used: "2026-11-16T21:00:00Z" }, "UTC", FR_TONGUE), "1 appel · dernier 2026-11-16");
  assert.equal(skillUse({ calls: 1, never_used: false, last_used: "2026-11-16T23:30:00Z" }, "Europe/Paris", FR_TONGUE), "1 appel · dernier 2026-11-17");
  assert.equal(skillUse({ calls: 3, never_used: false, last_used: "" }, "UTC", FR_TONGUE), "3 appels · dernier —");
});

const use = (name: string, more: Partial<SkillUsage> = {}) =>
  ({ name, installed: false, in_catalogue: false, calls: 0, last_used: "", never_used: true, ...more }) as SkillUsage;

test("an installed skill of the catalogue is one tile with its use, in the installed group", () => {
  const tiles = agentSkillTiles([skill("tdd", "pulled", { installed: true })], [use("tdd", { installed: true, in_catalogue: true, calls: 3, never_used: false })]);
  assert.equal(tiles.length, 1);
  assert.deepEqual([tiles[0]!.name, tiles[0]!.installed, tiles[0]!.problem, tiles[0]!.use?.calls], ["tdd", true, "", 3]);
  assert.deepEqual(agentSkillGroups(tiles).installed.map((c) => c.name), ["tdd"]);
});

test("an installed skill no source holds has no skill line and is gone, still installed", () => {
  const [c] = agentSkillTiles([], [use("pr", { installed: true })]);
  assert.deepEqual([c!.skill, c!.problem, c!.installed], [null, "gone", true]);
  assert.deepEqual(agentSkillGroups([c!]).installed.map((x) => x.name), ["pr"]);
});

test("a skill called without being installed is available, called, and keeps its use; the catalogue line decides, not in_catalogue", () => {
  const [c] = agentSkillTiles([skill("review", "library")], [use("review", { calls: 2, never_used: false, in_catalogue: false })]);
  assert.deepEqual([c!.problem, c!.use?.calls, c!.skill?.name], ["called", 2, "review"]);
  assert.deepEqual(agentSkillGroups([c!]).available.map((x) => x.name), ["review"]);
  const [lone] = agentSkillTiles([], [use("verify", { calls: 1, never_used: false })]);
  assert.deepEqual([lone!.skill, lone!.problem], [null, "called"]);
  assert.deepEqual(agentSkillGroups([lone!]).available.map((x) => x.name), ["verify"]);
});

test("a skill never called and not installed has no use; a name in both the usage and the catalogue is one tile; tiles are sorted by name", () => {
  const tiles = agentSkillTiles([skill("zed", "library"), skill("tdd", "pulled", { installed: true })], [use("zed"), use("tdd", { installed: true }), use("alpha", { installed: true })]);
  assert.deepEqual(tiles.map((c) => c.name), ["alpha", "tdd", "zed"]);
  assert.equal(tiles[2]!.use, null);
});

test("the folder is said only when the source holds two folders or more", () => {
  const one = agentSkillTiles([skill("a", "library", { folder: "x" }), skill("b", "library", { folder: "x" })], []);
  assert.deepEqual(one.map((c) => c.folder), ["", ""]);
  const two = agentSkillTiles([skill("a", "library", { folder: "x" }), skill("b", "library", { folder: "y" }), skill("c", "library", { source: "other", folder: "z" })], []);
  assert.deepEqual(two.map((c) => c.folder), ["x", "y", ""]);
});

test("a skill the agent cannot call says why, in each language, and says nothing when it can", () => {
  assert.equal(skillUncallable({ uncallable: "no_tool" }, FR_TONGUE), "non appelable : outil Skill absent — ajoutez Skill aux outils autorisés de l'agent (ou levez l'interdiction qui le retire)");
  assert.equal(skillUncallable({ uncallable: "no_tool" }, tongueOf("en")), "not callable: no Skill tool — add Skill to the agent's allowed tools (or lift the ban that removes it)");
  assert.equal(skillUncallable({ uncallable: "human_only" }, FR_TONGUE), "non appelable : réservé à l'humain (disable-model-invocation) — rendez-le appelable pour que l'agent s'en serve");
  assert.equal(skillUncallable({ uncallable: "human_only" }, tongueOf("en")), "not callable: human only (disable-model-invocation) — make it callable so the agent can use it");
  assert.equal(skillUncallable({ uncallable: "" }, FR_TONGUE), "");
});

test("a skill's state, its update and its agents are said", () => {
  assert.deepEqual(skillState(skill("a", "own"), FR_TONGUE), { label: "de l'instance", tone: "active" });
  assert.deepEqual(skillState(skill("a", "own", { origin: "acme/s@abc1234" }), FR_TONGUE), { label: "fait sien · depuis acme/s@abc1234", tone: "active" });
  assert.deepEqual(skillState(skill("a", "pulled", { version: "abc1234" }), FR_TONGUE), { label: "tiré · abc1234", tone: "ok" });
  assert.deepEqual(skillState(skill("a", "library"), FR_TONGUE), { label: "à tirer", tone: "neutral" });
  assert.equal(skillUpdate(skill("a", "pulled", { version: "abc1234", update: "def5678" }), FR_TONGUE), "abc1234 → def5678");
  assert.equal(skillUpdate(skill("a", "own", { update: "def5678" }), FR_TONGUE), "sa bibliothèque a bougé : def5678");
  assert.equal(skillUpdate(skill("a", "pulled"), FR_TONGUE), "");
  assert.equal(skillAgents(skill("a", "pulled", { agents: ["lead", "dev"] }), LISTING, FR_TONGUE), "sur Dora, Lea");
  assert.equal(skillAgents(skill("a", "pulled", { agents: ["ghost"] }), LISTING, FR_TONGUE), "sur ghost");
  assert.equal(skillAgents(skill("a", "pulled", { agents: ["lead"] }), null, FR_TONGUE), "sur …");   // the agents not read yet
  assert.equal(skillAgents(skill("a", "pulled"), LISTING, FR_TONGUE), "sur aucun agent");
});

test("the catalogue is narrowed by a word and by what the instance has; its updates and what a library offers are picked", () => {
  const all = [skill("tdd", "pulled", { update: "x" }), skill("pr", "library", { source: "acme/t" }), skill("mine", "own", { update: "y" })];
  assert.deepEqual(skillsFiltered(all, "", "all").map((s) => s.name), ["tdd", "pr", "mine"]);
  assert.deepEqual(skillsFiltered(all, "", "mine").map((s) => s.name), ["tdd", "mine"]);
  assert.deepEqual(skillsFiltered(all, "", "library").map((s) => s.name), ["pr"]);
  assert.deepEqual(skillsFiltered(all, " PR ", "all").map((s) => s.name), ["pr"]);
  assert.deepEqual(skillsFiltered(all, "mine skill", "all").map((s) => s.name), ["mine"]);
  assert.deepEqual(skillUpdates(all).map((s) => s.name), ["tdd"]);
  assert.deepEqual(skillsOffered(all, "acme/t").map((s) => s.name), ["pr"]);
  assert.deepEqual(skillsOffered(all, "acme/s"), []);
});

test("a skill's page, its body without its head, the agents it may go on and a new skill as typed", () => {
  assert.equal(skillPath("a b"), "/library/skills/a%20b");
  assert.equal(skillBody("---\nname: a\ndescription: x\n---\n# A\n\nBody"), "# A\n\nBody");
  assert.equal(skillBody("# no head"), "# no head");
  const listing = { agents: [{ id: "k7m2qx", shown: "Ravel", declared_by: ["instance"] }, { id: "lead", shown: "lead", declared_by: ["instance"] }, { id: "played", shown: "played", declared_by: [] }] };
  assert.deepEqual(skillCandidates(listing), [{ id: "k7m2qx", name: "Ravel" }, { id: "lead", name: "lead" }]);
  assert.equal(skillCandidates(undefined), undefined, "not read is not none");
  assert.deepEqual(toNewSkill("  review ", " Check a diff "), { name: "review", description: "Check a diff" });
});

const lib = (source: string, more: Partial<SkillSource> = {}) => ({ source, commit: "abc1234", path: "", available: 0, problem: "", ...more }) as SkillSource;
const from = (source: string, name: string, state: LibrarySkill["state"] = "library", more: Partial<LibrarySkill> = {}) => skill(name, state, { source, ...more });
const view = (sections: ReturnType<typeof skillsGrouped>) => sections.map((s) => [s.source, s.kind, s.skills.map((k) => k.name)]);

test("the sections are skills/ first, then the libraries as plugged, then the unplugged ones by source", () => {
  const all = [from("b/lib", "b1"), from("a/lib", "a1"), from("z/gone", "z1", "pulled"), from("m/gone", "m1", "pulled"), from("skills/", "mine", "own"), from("a/lib", "a0")];
  const sections = skillsGrouped(all, [lib("b/lib", { available: 1 }), lib("a/lib", { available: 2 })], "", "all");
  assert.deepEqual(view(sections), [
    ["skills/", "instance", ["mine"]], ["b/lib", "library", ["b1"]], ["a/lib", "library", ["a0", "a1"]],
    ["m/gone", "unplugged", ["m1"]], ["z/gone", "unplugged", ["z1"]],
  ]);
  assert.deepEqual([sections[0]!.library, sections[1]!.library?.source, sections[3]!.library], [null, "b/lib", null]);
});

test("a skill made its own sits under skills/, and a name taken stays in the first section of its source", () => {
  const all = [from("skills/", "tdd", "own", { origin: "a/lib" }), from("a/lib", "pr")];
  const [mine, a] = skillsGrouped(all, [lib("a/lib", { available: 2 })], "", "all");
  assert.deepEqual([mine!.skills[0]!.origin, a!.skills.map((k) => k.name)], ["a/lib", ["pr"]]);
  const twice = skillsGrouped([from("a/lib", "pr")], [lib("a/lib", { available: 1 }), lib("a/lib", { available: 1 })], "", "all");
  assert.deepEqual(view(twice), [["skills/", "instance", []], ["a/lib", "library", ["pr"]]]);
});

test("a section counts what it shows: pulled, to pull, its own", () => {
  const all = [from("a/lib", "p", "pulled"), from("a/lib", "q", "pulled"), from("a/lib", "o"), from("skills/", "m", "own")];
  const [mine, a] = skillsGrouped(all, [lib("a/lib", { available: 3 })], "", "all");
  assert.deepEqual([mine!.own, mine!.pulled, a!.pulled, a!.offered, a!.own], [1, 0, 2, 1, 0]);
  const [narrowed] = skillsGrouped(all, [lib("a/lib", { available: 3 })], "", "library");
  assert.deepEqual([narrowed!.pulled, narrowed!.offered], [0, 1]);
});

test("the homonyms stored elsewhere are the library's skills the catalogue does not show under it", () => {
  const all = [from("skills/", "tdd", "own", { origin: "a/lib" }), from("a/lib", "pr"), from("c/lib", "x"), from("b/lib", "k")];
  const sources = [lib("a/lib", { available: 3 }), lib("b/lib", { available: 5, problem: "unreachable" }), lib("c/lib", { available: 1 })];
  const elsewhere = (text: string) => Object.fromEntries(skillsGrouped(all, sources, text, "all").map((s) => [s.source, s.elsewhere]));
  assert.deepEqual(elsewhere(""), { "skills/": 0, "a/lib": 2, "b/lib": 0, "c/lib": 0 });
  assert.equal(elsewhere("pr")["a/lib"], 2);
});

test("the search and the filter apply before the grouping: a section left empty is hidden", () => {
  const all = [from("a/lib", "tdd", "pulled"), from("b/lib", "review"), from("skills/", "mine", "own")];
  const sources = [lib("a/lib", { available: 1 }), lib("b/lib", { available: 1 })];
  assert.deepEqual(view(skillsGrouped(all, sources, "rev", "all")), [["b/lib", "library", ["review"]]]);
  assert.deepEqual(view(skillsGrouped(all, sources, "", "library")), [["b/lib", "library", ["review"]]]);
  assert.deepEqual(view(skillsGrouped(all, sources, "nothing", "all")), []);
});

test("skills/ stays, empty, only when the instance has no skill of its own, with no filter and no word", () => {
  const all = [from("a/lib", "tdd", "pulled")];
  const sources = [lib("a/lib", { available: 1 })];
  assert.deepEqual(view(skillsGrouped(all, sources, "", "all")), [["skills/", "instance", []], ["a/lib", "library", ["tdd"]]]);
  assert.deepEqual(view(skillsGrouped(all, sources, "", "library")), []);
  assert.deepEqual(view(skillsGrouped(all, sources, "", "mine")), [["a/lib", "library", ["tdd"]]]);
  assert.deepEqual(view(skillsGrouped(all, sources, "td", "all")), [["a/lib", "library", ["tdd"]]]);
  assert.deepEqual(view(skillsGrouped([...all, from("skills/", "mine", "own")], sources, "zzz", "all")), []);
  assert.deepEqual(view(skillsGrouped([], [], "", "all")), [["skills/", "instance", []]]);
});

const folders = (sections: ReturnType<typeof skillsGrouped>, source = "a/lib") =>
  sections.find((s) => s.source === source)!.folders.map((f) => [f.label, f.skills.map((k) => k.name)]);
const at = (folder: string, name: string, more: Partial<LibrarySkill> = {}) => from("a/lib", name, "library", { folder, ...more });
const A = [lib("a/lib", { available: 9 })];

test("the folders of a section are the root first, without a label, then the folders by name, their skills by name", () => {
  const all = [at("zed", "z1"), at("", "root-b"), at("alpha", "b"), at("alpha", "a"), at("", "root-a")];
  assert.deepEqual(folders(skillsGrouped(all, A, "", "all")), [["", ["root-a", "root-b"]], ["alpha", ["a", "b"]], ["zed", ["z1"]]]);
});

test("the prefix every folder shares is cut by segment, never by character", () => {
  const cut = (...of: string[]) => folders(skillsGrouped(of.map((f, i) => at(f, `s${i}`)), A, "", "all")).map(([label]) => label);
  assert.deepEqual(cut("skills/engineering", "skills/productivity", "skills/misc", "skills/in-progress"), ["engineering", "in-progress", "misc", "productivity"]);
  assert.deepEqual(cut("eng", "engineering"), ["eng", "engineering"]);
  assert.deepEqual(cut("skills", "skills/engineering"), ["skills", "engineering"]);
  assert.deepEqual(cut("", "skills/a", "skills/b"), ["", "a", "b"]);
  assert.deepEqual(cut("skills/engineering", "other/x", "skills/nested/y"), ["other/x", "engineering", "nested/y"]);
});

test("a library with a single folder, the root or not, says no folder", () => {
  assert.deepEqual(folders(skillsGrouped([at("", "x"), at("", "y")], A, "", "all")), [["", ["x", "y"]]]);
  assert.deepEqual(folders(skillsGrouped([at("skills/a", "x"), at("skills/a", "y")], A, "", "all")), [["", ["x", "y"]]]);
});

test("a nested folder is one label", () => {
  assert.deepEqual(folders(skillsGrouped([at("engineering/backend", "x"), at("misc", "y")], A, "", "all")), [["engineering/backend", ["x"]], ["misc", ["y"]]]);
});

test("the labels are decided on the whole library: a search hides a folder but moves no label, nor counts what it hid", () => {
  const all = [at("skills/engineering", "tdd"), at("skills/misc", "pr"), at("skills/misc", "lint")];
  assert.deepEqual(folders(skillsGrouped(all, A, "", "all")), [["engineering", ["tdd"]], ["misc", ["lint", "pr"]]]);
  assert.deepEqual(folders(skillsGrouped(all, A, "tdd", "all")), [["engineering", ["tdd"]]]);
  assert.deepEqual(folders(skillsGrouped(all, A, "lint", "all")), [["misc", ["lint"]]]);
});

test("the folders of skills/ and of an unplugged library follow the same rule", () => {
  const all = [from("skills/", "m1", "own", { folder: "g" }), from("skills/", "m2", "own"), from("gone/x", "p1", "pulled", { folder: "d/a" }), from("gone/x", "p2", "pulled", { folder: "d/b" })];
  const sections = skillsGrouped(all, [], "", "all");
  assert.deepEqual([folders(sections, "skills/"), folders(sections, "gone/x")], [[["", ["m2"]], ["g", ["m1"]]], [["a", ["p1"]], ["b", ["p2"]]]]);
});

test("the rows of the libraries are those of the usage when it is fresh, else the plain ones, with « Utilisés » left unread", () => {
  const plain = [{ source: "a", used: null, adopted: 1 }] as SkillSource[];
  const usage = [{ source: "a", used: 1, adopted: 1 }] as SkillSource[];
  assert.equal(skillsLibraryRows(plain, usage, false), usage);
  assert.equal(skillsLibraryRows(plain, usage, true), plain);
  assert.equal(skillsLibraryRows(plain, null, false), plain);
  assert.equal(skillsLibraryRows(plain, undefined, true), plain);
});

test("a folder says its whole path, and how many of its shown skills are pulled and have an update", () => {
  const all = [at("skills/a", "x", { state: "pulled", update: "v2" }), at("skills/a", "y", { state: "pulled" }), at("skills/b", "z")];
  const found = skillsGrouped(all, A, "", "all").find((s) => s.source === "a/lib")!.folders;
  assert.deepEqual(found.map((f) => [f.folder, f.label, f.pulled, f.updates]), [["skills/a", "a", 2, 1], ["skills/b", "b", 0, 0]]);
});

test("the agents to install on are narrowed by a word of their name, never of their id", () => {
  const all = [{ id: "k7m2qx", name: "Ravel" }, { id: "lead", name: "Debussy" }, { id: "x1", name: "ravenne" }];
  assert.deepEqual(candidatesMatching(all, "  RAV ").map((c) => c.name), ["Ravel", "ravenne"]);
  assert.deepEqual(candidatesMatching(all, "k7m"), []);
  assert.equal(candidatesMatching(all, " "), all);
});

const own = (name: string, more: Partial<LibrarySkill> = {}) => skill(name, "own", { source: "skills/", ...more });
const FIND = agentSkillTiles(
  [own("tdd", { description: "Test first", installed: true }), skill("review", "library", { description: "Review a TEST diff" }), skill("plan", "library", { source: "zed/lib", description: "Plan" }), skill("idle", "library", { source: "ann/lib", description: "Nothing" })],
  [use("pr", { installed: true }), use("verify", { calls: 1, never_used: false })],
);
const found = (text: string, source: string) => { const g = agentSkillGroups(FIND, text, source); return [g.installed.map((c) => c.name), g.available.map((c) => c.name)]; };

test("the search matches a word of the name or the description, case and surrounding spaces aside, in both groups", () => {
  assert.deepEqual(found("  TeSt ", "all"), [["tdd"], ["review"]]);
  assert.deepEqual(found("plan", "all"), [[], ["plan"]]);
  assert.deepEqual(found("", "all"), [["pr", "tdd"], ["idle", "plan", "review", "verify"]]);
});

test("a source keeps the lines of that exact source, and combines with the text", () => {
  assert.deepEqual(found("", "zed/lib"), [[], ["plan"]]);
  assert.deepEqual(found("", "skills/"), [["tdd"], []]);
  assert.deepEqual(found("test", "zed/lib"), [[], []]);
  assert.deepEqual(found("test", "acme/s"), [[], ["review"]]);
});

test("a tile with no catalogue line passes with all alone, its name searchable", () => {
  assert.deepEqual(found("verify", "all"), [[], ["verify"]]);
  assert.deepEqual(found("", "skills/"), [["tdd"], []]);
  assert.deepEqual(found("pr", "acme/s"), [[], []]);
});

test("the sources: all, the instance's (always), then each library by name; the counts follow the search", () => {
  const ids = (text: string) => agentSkillSources(FIND, text).map((o) => [o.id, o.count]);
  assert.deepEqual(ids(""), [["all", 6], ["skills/", 1], ["acme/s", 1], ["ann/lib", 1], ["zed/lib", 1]]);
  assert.deepEqual(ids("test"), [["all", 2], ["skills/", 1], ["acme/s", 1], ["ann/lib", 0], ["zed/lib", 0]]);
  assert.deepEqual(agentSkillSources([], "").map((o) => [o.id, o.count]), [["all", 0], ["skills/", 0]]);
});

test("the view Skills tallies the catalogue by source, the view Sources one per source", () => {
  assert.deepEqual(skillsTally([{ source: "a" }, { source: "a" }, { source: "" }] as LibrarySkill[]), { a: 2, "": 1 });
  assert.deepEqual(sourcesTally([{ source: "a" }, { source: "b" }] as SkillSource[]), { a: 1, b: 1 });
});

test("a skill and a source show under the source chosen alone, and the tally of each view says as many", () => {
  const catalogue = [{ name: "a", source: "x/s" }, { name: "b", source: "x/s" }, { name: "c", source: "y/t" }, { name: "mine", source: "" }] as LibrarySkill[];
  const sources = [{ source: "x/s" }, { source: "y/t" }] as SkillSource[];
  for (const source of ["x/s", "y/t", "z/u"]) {
    assert.equal(skillsTally(catalogue)[source] ?? 0, catalogue.filter((s) => skillMatch(s, { source })).length);
    assert.equal(sourcesTally(sources)[source] ?? 0, sources.filter((s) => sourceMatch(s, { source })).length);
  }
  assert.equal(catalogue.filter((s) => skillMatch(s, { source: "" })).length, 4);
});

test("grouped for a source, the catalogue holds its section alone, and no empty skills/ to write in", () => {
  const catalogue = [{ name: "a", source: "x/s", state: "library" }, { name: "c", source: "y/t", state: "library" }] as LibrarySkill[];
  const sources = [{ source: "x/s" }, { source: "y/t" }] as SkillSource[];
  assert.deepEqual(skillsGrouped(catalogue, sources, "", "all", "x/s").map((s) => s.source), ["x/s"]);
  assert.deepEqual(skillsGrouped(catalogue, sources, "", "all").map((s) => s.source), ["skills/", "x/s", "y/t"]);
});

test("a skill answers a term in its name, description, path and source, and a source plugged in its name; each tally says as many", () => {
  const catalogue = [{ name: "tdd", description: "Écrire le test d'abord", path: "skills/tdd", source: "x/s" }, { name: "pr", description: "", path: "flow/pr", source: "y/t" }] as LibrarySkill[];
  const sources = [{ source: "x/s" }, { source: "y/t" }] as SkillSource[];
  assert.deepEqual(skillsTally(catalogue, "ECRIRE"), { "x/s": 1 }, "accents and case aside");
  assert.deepEqual(skillsTally(catalogue, "flow"), { "y/t": 1 }, "its path");
  assert.deepEqual(skillsTally(catalogue, "y/t"), { "y/t": 1 }, "its source");
  assert.deepEqual(sourcesTally(sources, "x/s"), { "x/s": 1 });
  for (const q of ["", "ecrire", "flow", "y/t", "zzz"]) for (const source of ["x/s", "y/t", "z/u"]) {
    assert.equal(skillsTally(catalogue, q)[source] ?? 0, catalogue.filter((s) => skillMatch(s, { source, q })).length);
    assert.equal(sourcesTally(sources, q)[source] ?? 0, sources.filter((s) => sourceMatch(s, { source, q })).length);
  }
});

test("the search of an agent's skills and of the catalogue no longer tells é from e", () => {
  const entries = agentSkillTiles([{ name: "tdd", description: "Écrire le test d'abord", source: "x/s", state: "pulled", installed: true } as LibrarySkill], []);
  assert.deepEqual(agentSkillGroups(entries, "ECRIRE").installed.map((c) => c.name), ["tdd"]);
  assert.deepEqual(agentSkillSources(entries, "ecrire")[0]!.count, 1);
  assert.deepEqual(skillsFiltered([{ name: "tdd", description: "Écrire", source: "x/s", state: "pulled", path: "p" }] as LibrarySkill[], "ecrire", "all").length, 1);
});

test("a term opens nothing by itself in the sections' data: it narrows them as the filter does, by name, description and path", () => {
  const catalogue = [{ name: "a", description: "justesse", source: "x/s", state: "library", folder: "", path: "a" }, { name: "c", description: "", source: "y/t", state: "library", folder: "", path: "c" }] as LibrarySkill[];
  const sources = [{ source: "x/s" }, { source: "y/t" }] as SkillSource[];
  assert.deepEqual(skillsGrouped(catalogue, sources, "JUSTESSE", "all").map((s) => s.source), ["x/s"]);
});

test("427:C2 la ligne d'un plugin dit « 1 skill, 3 hooks, 5 agents » et celle d'un skill reste vide", () => {
  const plugin = skill("impeccable", "pulled", { form: "plugin", brings: { skills: 1, hooks: 3, agents: 5 } });
  assert.equal(skillBrings(plugin, FR_TONGUE), "1 skill, 3 hooks, 5 agents");
  assert.equal(skillBrings(plugin, tongueOf("en")), "1 skill, 3 hooks, 5 agents");
  assert.equal(skillBrings(skill("tdd", "pulled"), FR_TONGUE), "");
  assert.equal(skillBrings({ form: "plugin", brings: { commands: 2, servers: 1, others: 1 } }, FR_TONGUE), "2 commandes, 1 serveur, 1 autre");
});

test("the page's one count splits the catalogue under the filter, and its total is the tab's", () => {
  const all = [skill("tdd", "pulled", { source: "acme/s" }), skill("pr", "library", { source: "acme/t" }), skill("mine", "own", { source: "" }), skill("ci", "library", { source: "acme/s" })];
  const none = { source: "", q: "" };
  assert.equal(skillsCounts(all, none, FR_TONGUE), "4 skills · 2 en service · 2 à tirer");
  const tally = Object.values(skillsTally(all)).reduce((a, b) => a + b, 0);
  assert.equal(skillsCounts(all, none, FR_TONGUE).startsWith(`${tally} `), true);
  const byS = skillsCounts(all, { source: "acme/s", q: "" }, FR_TONGUE);
  assert.equal(byS.startsWith(`${skillsTally(all)["acme/s"]} skills`), true);
});
