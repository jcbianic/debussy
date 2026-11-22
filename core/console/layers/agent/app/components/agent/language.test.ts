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
import LibrarySources from "./LibrarySources.vue";
import LibraryUpdates from "./LibraryUpdates.vue";
import Posts from "./Posts.vue";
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
    assert.match(find("[data-test=agent-skills]")!.textContent!, /Installed[\s\S]*Catalogue[\s\S]*No skill: plug a source in on the Library page\./);
  });
});

test("the posts' boxes say who is on duty and the empty state, in English", async () => {
  await inLanguage("en", async () => {
    const box = { scope: "flux:1", scope_name: "Flux", post: "Steward", function: "steward", function_name: "Steward", agents: [{ id: "lead", name: "Ravel", on_duty: true, weight: 1, share: 100 }], requests: "" };
    const full = await mount(Posts, { posts: [box], agents: [] });
    assert.match(full.find("[data-test=org-post-duty]")!.textContent!, /on duty/);
    assert.match(full.find("[data-test=org-post-agent]")!.textContent!, /weight 1 · 100 %/);
    assert.match((await mount(Posts, { posts: [], agents: [] })).find(".empty, [class*=empty]")!.textContent!, /No post takes an agent yet/);
  });
});

test("the page Skills' views say their words in English", async () => {
  const skill = (o: Record<string, unknown>) => ({ name: "relecture", description: "Relire", source: "acme/s", state: "library", version: "", origin: "", update: "", agents: [] as string[], path: "", ...o }) as never;
  await inLanguage("en", async () => {
    const cat = await mount(SkillsCatalogue, { catalogue: [skill({}), skill({ name: "tri", state: "pulled", version: "v1", update: "v2", agents: ["scribe"] })], sources: [{ source: "acme/s", commit: "abc1234", path: "", available: 2, problem: "" }], busy: false });
    assert.match(cat.findAll("[data-test=skills-section] .fold__meta").map((m) => m.textContent).join("|"), /0 skill.*1 pulled · 1 to pull/);
    assert.match(cat.find("[data-test=skills-row]")!.textContent!, /to pull/);
    assert.match(cat.findAll("[data-test=skills-row]")[1]!.textContent!, /pulled · v1.*v1 → v2/);
    assert.equal(cat.findAll("[data-test=holders-trigger]")[0]!.getAttribute("aria-label"), "installed on 1 agent");
    assert.equal(cat.findAll("[data-test=holders-manage]")[0]!.textContent!.trim(), "Manage");
    assert.match(cat.findAll("[data-test=skills-row]")[0]!.textContent!, /no agent/);
    assert.equal(cat.find("[data-test=skills-pull]")!.textContent!.trim(), "Pull");
    assert.equal((await mount(SkillsCatalogue, { catalogue: [], sources: [], busy: false })).find("[data-test=skills-catalogue]")!.textContent!.trim().endsWith("No skill: plug in a source, or write one."), true);
    assert.match((await mount(LibrarySources, { sources: [], busy: false })).find("[data-test=library-sources]")!.textContent!, /Plugging in a source gives agents nothing[\s\S]*No source plugged in\./);
    assert.match((await mount(LibraryUpdates, { skills: [], avatars: [], busy: false })).find("[data-test=library-updates]")!.textContent!, /Everything is up to date\./);
    const updates = await mount(LibraryUpdates, { avatars: [], skills: [skill({ name: "tri", state: "pulled", version: "v1", update: "v2", agents: [] })], busy: false });
    assert.equal(updates.find("[data-test=skills-upgrade-all]")!.textContent!.trim(), "Update the skill");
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
