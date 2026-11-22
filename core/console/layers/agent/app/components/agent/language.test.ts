// The agent layer's presenters in English: the words are the catalogue's, the plurals agree, the data stays as the instance wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { AgentPost, AgentView } from "../../utils/assignments.ts";
import type { LibrarySkill, SkillUsage } from "../../utils/agentSkills.ts";
import Rail from "./Rail.vue";
import Skills from "./Skills.vue";
import SkillsCatalogue from "./SkillsCatalogue.vue";
import SkillsLibraries from "./SkillsLibraries.vue";
import SkillsUpdates from "./SkillsUpdates.vue";
import Roster from "./Roster.vue";
import { agentRoster } from "../../utils/roster.ts";
import Evolve from "./Evolve.vue";
import Discussions from "./Discussions.vue";

const agent = { id: "lead", declared_by: ["core", "instance"], name: "Ravel", shown: "Ravel", face: "", personality: "Précis, sobre.", instructions: "", model: "opus", effort: "high", skills: ["tdd"], allowed_tools: [], disallowed_tools: [], error: "", assignments: 2, cost_usd: 0.5, department: "" } as unknown as AgentView;
const post = { agent: "lead", on_duty: false, scope: "ticket:7", scope_name: "Le ticket 7", post: "Chef du ticket", function: "handler", weight: 3, share: 75, requests: "" } as unknown as AgentPost;

test("an agent's rail speaks English, and keeps what the instance wrote: its personality, its posts' names", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Rail, { agent, face: null, posts: [post] });
    assert.match(find("[data-test=agent-permissions]")!.textContent!, /Declared by[\s\S]*the core \+ the instance[\s\S]*Model[\s\S]*Tools[\s\S]*all[\s\S]*Never[\s\S]*none/);
    assert.match(find("[data-test=agent-persona]")!.textContent!, /Ravel[\s\S]*Précis, sobre\./);
    assert.match(find("[data-test=agent-posts]")!.textContent!, /Chef du ticket[\s\S]*Le ticket 7 · weight 3 · 75 %/);
  });
});

test("the skills say their use, with its plural, and their empty states, in English", async () => {
  const usage = [3, 1, 0].map((calls, i) => ({ name: `s${i}`, installed: true, in_catalogue: true, calls, last_used: "2026-11-16T10:00:00Z", never_used: !calls })) as SkillUsage[];
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Skills, { usage, catalogue: [] as LibrarySkill[], detail: null, open: "" });
    const rows = findAll("[data-test=agent-skill-use]").map((r) => r.textContent);
    assert.deepEqual(rows, ["3 calls · last 2026-11-16", "1 call · last 2026-11-16", "never used"]);
    assert.match(find("[data-test=agent-skills]")!.textContent!, /Installed[\s\S]*Catalogue[\s\S]*No skill: plug a library in on the Skills page\./);
  });
});

test("the roster says its columns, its flags and its folded entries in English, with their plurals", async () => {
  const bad = { ...agent, id: "b2", shown: "Ravel", error: "line 9" } as AgentView;
  const ghost = { ...agent, id: "g", declared_by: [], shown: "g", assignments: 1, cost_usd: 1 } as AgentView;
  const places = [{ scope: "b:1", scope_name: "One", agents: [{ agent: "lead", posts: [], recruit: true }] }];
  await inLanguage("en", async () => {
    const roster = agentRoster({ agents: [agent, bad, ghost], departments: [], places, posts: [] } as never, "");
    const { find, findAll } = await mount(Roster, { roster });
    assert.deepEqual([...find("[data-test=agents] thead")!.querySelectorAll("th")].map((h) => h.textContent!.trim()), ["Agent", "One", "Cumulative cost"]);
    assert.match(find("[data-test=agents-department]")!.textContent!, /No department[\s\S]*2 agents/);
    const [other, lead] = findAll("[data-test=agent-row]");
    assert.match(lead!.textContent!, /Same name as b2[\s\S]*Team/);
    assert.match(other!.textContent!, /On no place[\s\S]*Same name as lead/);
    assert.match(find("[data-test=agents-unreadable]")!.textContent!, /An agent file does not read[\s\S]*agents\/b2\.toml : line 9/);
    assert.match(find("[data-test=agents-registry]")!.textContent!, /1 registry entry[\s\S]*no agent file, no post · \$1\.00/);
  });
});

test("the page Skills' views say their words in English", async () => {
  const skill = (o: Record<string, unknown>) => ({ name: "relecture", description: "Relire", source: "acme/s", state: "library", version: "", origin: "", update: "", agents: [] as string[], path: "", ...o }) as never;
  await inLanguage("en", async () => {
    const cat = await mount(SkillsCatalogue, { catalogue: [skill({}), skill({ name: "tri", state: "pulled", version: "v1", update: "v2", agents: ["scribe"] })], busy: false });
    assert.match(cat.find("[data-test=skills-row]")!.textContent!, /to pull/);
    assert.match(cat.findAll("[data-test=skills-row]")[1]!.textContent!, /pulled · v1.*v1 → v2.*on scribe/);
    assert.equal(cat.find("[data-test=skills-pull]")!.textContent!.trim(), "Pull");
    assert.equal((await mount(SkillsCatalogue, { catalogue: [], busy: false })).find("[data-test=skills-catalogue]")!.textContent!.trim().endsWith("No skill: plug in a library, or write one."), true);
    assert.match((await mount(SkillsLibraries, { sources: [], busy: false })).find("[data-test=skills-libraries]")!.textContent!, /Plugging in a library gives agents nothing[\s\S]*No library plugged in\./);
    assert.match((await mount(SkillsUpdates, { updates: [], busy: false })).find("[data-test=skills-updates]")!.textContent!, /Everything is up to date\./);
    const updates = await mount(SkillsUpdates, { updates: [skill({ name: "tri", state: "pulled", version: "v1", update: "v2", agents: [] })], busy: false });
    assert.equal(updates.find("[data-test=skills-upgrade-all]")!.textContent!.trim(), "Update all (1)");
  });
});

test("the menu Evolve speaks English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Evolve);
    assert.match(find("[data-test=agent-evolve]")!.textContent!, /Evolve/);
    assert.match(find("[data-test=agent-evolve-discuss]")!.textContent!, /Discuss with the steward[\s\S]*Nothing is changed; a decision becomes a request followed apart\./);
    assert.match(find("[data-test=agent-evolve-learn]")!.textContent!, /Learn from its missions[\s\S]*The HR agent reads its missions again and proposes a change\./);
  });
});

test("the table of discussions with the steward speaks English", async () => {
  const thread = { id: 1, key: "assignment:1", name: "agent-air", owner: "director", archived: false, current: { id: "id-1", name: "agent-air", status: "done", awaits: true } } as never;
  await inLanguage("en", async () => {
    const { find } = await mount(Discussions, { discussions: [thread] });
    assert.match(find("[data-test=discussions]")!.textContent!, /Discussion[\s\S]*Current session/);
    assert.equal(find("[data-test=discussion-awaits]")!.textContent, "waits for you");
  });
});
