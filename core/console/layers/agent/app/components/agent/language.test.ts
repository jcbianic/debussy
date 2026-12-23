import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage, tongueOf } from "../../../../../test/i18n.ts";
import type { AgentPost, AgentView } from "../../utils/assignments.ts";
import type { LibrarySkill, SkillUsage } from "../../utils/agentSkills.ts";
import Rail from "./Rail.vue";
import Skills from "./Skills.vue";
import SkillsCatalogue from "./SkillsCatalogue.vue";
import LibrarySources from "./LibrarySources.vue";
import LibraryUpdates from "./LibraryUpdates.vue";
import Roster from "./Roster.vue";
import { agentRoster, rosterState } from "../../utils/roster.ts";
import Evolve from "./Evolve.vue";
import Discussions from "./Discussions.vue";
import Costs from "./Costs.vue";

const agent = { id: "lead", declared_by: ["core", "instance"], name: "Ravel", shown: "Ravel", face: "", personality: "Précis, sobre.", instructions: "", model: "opus", effort: "high", skills: ["tdd"], allowed_tools: [], disallowed_tools: [], error: "", assignments: 2, cost_usd: 0.5, department: "" } as unknown as AgentView;
const post = { agent: "lead", on_duty: false, scope: "ticket:7", scope_name: "Le ticket 7", post: "Chef du ticket", function: "handler", requests: "" } as unknown as AgentPost;

const settings = { model: "claude-opus-5-5", model_from: "agent", effort: "high", effort_from: "agent" };

test("an agent's rail speaks English, and keeps what the instance wrote: its personality, its posts' names", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Rail, { agent, settings, face: null, posts: [post] });
    assert.match(find("[data-test=agent-permissions]")!.textContent!, /Declared by[\s\S]*the core \+ the instance[\s\S]*Tools[\s\S]*all[\s\S]*Never[\s\S]*none/);
    assert.match(find("[data-test=agent-persona]")!.textContent!, /Ravel[\s\S]*Précis, sobre\./);
    assert.match(find("[data-test=agent-posts]")!.textContent!, /Chef du ticket[\s\S]*Le ticket 7/);
    assert.match(find("[data-test=agent-rail-settings]")!.textContent!, /Settings\s*Opus 5\.5 · high/);
    assert.deepEqual([...find("[data-test=agent-model]")!.querySelectorAll("button")].map((b) => b.textContent!.trim()), ["Default", "Fable", "Opus", "Sonnet", "Haiku", "Opus 5.5"]);
    assert.match(find("[data-test=agent-model-source]")!.textContent!, /claude-opus-5-5\s*·\s*written by hand, not in the list/);
    assert.match(find("[data-test=agent-effort-source]")!.textContent!, /High\s*·\s*high/);
    assert.match(find("[data-test=agent-settings-note]")!.textContent!, /Applies to its next sessions\./);
  });
});

test("the skills say their use, with its plural, and their empty states, in English", async () => {
  const usage = [3, 1, 0].map((calls, i) => ({ name: `s${i}`, installed: true, in_catalogue: true, calls, last_used: "2026-11-16T10:00:00Z", never_used: !calls })) as SkillUsage[];
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Skills, { usage, catalogue: [] as LibrarySkill[], detail: null, open: "" });
    const rows = findAll("[data-test=agent-skill-use]").map((r) => r.textContent);
    assert.deepEqual(rows, ["3 calls · last 2026-11-16", "1 call · last 2026-11-16", "never used"]);
    assert.match(find("[data-test=agent-skills]")!.textContent!, /Installed[\s\S]*To install[\s\S]*Every skill of the catalogue is installed\./);
    const none = await mount(Skills, { usage: [], catalogue: [] as LibrarySkill[], detail: null, open: "" });
    assert.match(none.find("[data-test=agent-skills]")!.textContent!, /No skill: plug a source in on the Library page\./);
  });
});

test("the roster says its columns, its flags and its folded entries in English, with their plurals", async () => {
  const bad = { ...agent, id: "b2", shown: "Ravel", error: "line 9" } as AgentView;
  const ghost = { ...agent, id: "g", declared_by: [], shown: "g", assignments: 1, cost_usd: 1 } as AgentView;
  const places = [{ scope: "b:1", scope_name: "One", agents: [{ agent: "lead", posts: [], recruit: true }] }];
  await inLanguage("en", async () => {
    const roster = agentRoster({ agents: [agent, bad, ghost], departments: [], places, posts: [] } as never, rosterState({}), tongueOf("en"));
    const { find, findAll } = await mount(Roster, { roster });
    assert.deepEqual([...find("[data-test=agents] thead")!.querySelectorAll("th")].map((h) => h.textContent!.trim()), ["Agent", "One", "Own cost (whole history)"]);
    assert.match(find("[data-test=agents-department]")!.textContent!, /No department[\s\S]*2 agents/);
    const [other, lead] = findAll("[data-test=agent-row]");
    assert.match(lead!.textContent!, /Same name as another agent[\s\S]*Team/);
    assert.match(other!.textContent!, /No post: receives delegations[\s\S]*Same name as another agent/);
    assert.match(find("[data-test=agents-unreadable]")!.textContent!, /An agent file does not read[\s\S]*agents\/b2\.toml : line 9/);
    assert.match(find("[data-test=agents-registry]")!.textContent!, /1 registry entry[\s\S]*no agent file, no post · \$1\.00/);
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
    const reread = await mount(LibrarySources, { sources: [{ source: "acme/skills", commit: "abc1234", offers: {}, path: "", problem: "" }], updates: { "acme/skills": 2 }, said: [{ source: "acme/skills", outcome: "moved" }] });
    assert.equal(reread.find("[data-test=sources-reread]")!.getAttribute("aria-label"), "Reread acme/skills");
    assert.equal(reread.find("[data-test=sources-live]")!.textContent!.trim(), "acme/skills: 2 updates");
    assert.match((await mount(LibraryUpdates, { skills: [], avatars: [], busy: false })).find("[data-test=library-updates]")!.textContent!, /Everything is up to date\./);
    const updates = await mount(LibraryUpdates, { avatars: [], skills: [skill({ name: "tri", state: "pulled", version: "v1", update: "v2", agents: [] })], busy: false });
    assert.equal(updates.find("[data-test=skills-upgrade]")!.textContent!.trim(), "Update");
    assert.equal(updates.find("[data-test=library-updates-skills] .fold__title")!.textContent!.trim(), "Skills");
  });
});

test("the menu Evolve speaks English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Evolve, { ask: true });
    assert.match(find("[data-test=agent-evolve]")!.textContent!, /Evolve/);
    assert.match(find("[data-test=agent-evolve-ask]")!.textContent!, /Ask for an evolution[\s\S]*Opens a tracked request, with its handler, where you are led\./);
    assert.match(find("[data-test=agent-evolve-learn]")!.textContent!, /Learn from its missions[\s\S]*Opens a follow-up in the instance: an agent reads its missions again and proposes a change there\./);
  });
});

test("the table of discussions with the steward speaks English", async () => {
  const thread = { id: 1, key: "assignment:1", name: "agent-air", owner: "director", archived: false, current: { id: "id-1", name: "agent-air", status: "done", awaits: true }, hand: { who: "director", since: "2026-11-09T10:00:00Z", said: "" } } as never;
  await inLanguage("en", async () => {
    const { find } = await mount(Discussions, { discussions: [thread] });
    assert.match(find("[data-test=discussions]")!.textContent!, /Discussion[\s\S]*Current session/);
    assert.equal(find("[data-test=discussion-awaits]")!.textContent, "waits for you");
  });
});

test("the costs tab speaks English: its figures, its table and its fold", async () => {
  const costs = {
    agent: "lead", version: null, since: "2026-11-01", until: "2026-11-12",
    sessions: { count: 2, mean_usd: 2, median_usd: 2, p90_usd: 3, histogram: [], usual: { low: null, high: null, n: 2, need: 8 } },
    points: [{ session: "s-1", at: "2026-11-02T10:00:00Z", cost_usd: 1 }, { session: "s-2", at: "2026-11-03T10:00:00Z", cost_usd: 3 }],
    own_usd: 3, delegated_usd: 1, delegations: [], series: [],
    runs: { resolved: 0, mean: 0, median: 0, histogram: [], unresolved: 0, under_way: 0 },
  } as never;
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs });
    assert.deepEqual(findAll("[data-test=agent-cost-figures] small").map((f) => f.textContent), ["of which $1.00 delegated · 12 d", "median per session · 2 sessions", "handed to other agents"]);
    assert.equal(find("[data-test=agent-cost-figures] span:nth-child(3) b")!.textContent, "25%");
    assert.match(find("[data-test=agent-cost-table] caption")!.textContent!, /Cost of each session in the window/);
    assert.deepEqual(findAll("[data-test=agent-cost-table] th").map((h) => h.textContent), ["Started", "Cost"]);
    assert.match(find("[data-test=agent-cost-table] tbody tr")!.textContent!, /Nov 2, \d\d:\d\d\$1\.00/);
    assert.equal(find("[data-test=agent-costs-detail] .fold__title")!.textContent!.trim(), "Detail");
    assert.equal(find(".line-chart svg")!.getAttribute("aria-label"), "Cost of each session, the oldest on the left");
    assert.equal(find("[data-test=agent-cost-usual]")!.textContent!.trim(), "insufficient history (2/8) over 12 days");
  });
});
