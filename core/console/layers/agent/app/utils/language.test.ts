// What the agent layer's utils write, in the reader's language: French is the reference (the tests of each util say it), English is here.
// Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { COST_WINDOWS, agentProposalDecision, agentProposalMakes, agentTabs, comparedOutcomes, costBars, costDays, costWindows, learningAmong, runBars } from "./assignments.ts";
import { askLabel, documentSize, lastEdit, modeHint, modeLabel } from "./agentDocuments.ts";
import { skillAgents, skillProblem, skillState, skillUpdate, skillUse } from "./agentSkills.ts";
import { libraryTabs, sourceLine } from "./library.ts";
import { ORGANISATION_VIEWS, organisationViews } from "./organisation.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

test("a skill's use counts its calls, each word agreeing with its number, at 0, 1 and 2", () => {
  const use = (tongue: typeof fr, calls: number) => skillUse({ calls, never_used: false, last_used: "2026-11-16T21:00:00Z" }, "UTC", tongue);
  assert.deepEqual([0, 1, 2].map((n) => use(fr, n)), ["0 appel · dernier 2026-11-16", "1 appel · dernier 2026-11-16", "2 appels · dernier 2026-11-16"]);
  assert.deepEqual([0, 1, 2].map((n) => use(en, n)), ["0 calls · last 2026-11-16", "1 call · last 2026-11-16", "2 calls · last 2026-11-16"]);
  assert.equal(skillUse({ calls: 0, never_used: true, last_used: "" }, "UTC", en), "never used");
  assert.match(skillProblem({ installed: true, in_catalogue: false }, en), /^neither pulled nor one of the instance's skills/);
});

test("a source says its version and what it offers by kind, each word agreeing with its number, none at zero", () => {
  const line = (tongue: typeof fr, n: { skills: number; avatars: number; agents: number }) => sourceLine({ source: "acme/s", commit: "a1b2c3d", ...n, problem: "" }, tongue);
  const counts = [[1, 1, 1], [2, 2, 2], [0, 1, 0]].map(([skills, avatars, agents]) => ({ skills: skills!, avatars: avatars!, agents: agents! }));
  assert.deepEqual(counts.map((n) => line(fr, n)), ["acme/s · @a1b2c3d · 1 skill · 1 avatar · 1 agent", "acme/s · @a1b2c3d · 2 skills · 2 avatars · 2 agents", "acme/s · @a1b2c3d · 1 avatar"]);
  assert.deepEqual(counts.map((n) => line(en, n)), ["acme/s · @a1b2c3d · 1 skill · 1 avatar · 1 agent", "acme/s · @a1b2c3d · 2 skills · 2 avatars · 2 agents", "acme/s · @a1b2c3d · 1 avatar"]);
  assert.equal(line(en, { skills: 0, avatars: 0, agents: 0 }), "acme/s · @a1b2c3d · 0 skills");
  assert.equal(sourceLine({ source: "acme/s", commit: "", skills: 0, avatars: 0, agents: 0, problem: "unreachable" }, en), "acme/s · unreachable");
});

test("a skill's state, its update, its agents are said in English, and in French", () => {
  assert.equal(skillState({ state: "own", version: "", origin: "acme/s@1" }, en).label, "made its own · from acme/s@1");
  assert.equal(skillState({ state: "own", version: "", origin: "" }, fr).label, "de l'instance");
  assert.equal(skillState({ state: "pulled", version: "v2", origin: "" }, en).label, "pulled · v2");
  assert.equal(skillState({ state: "library", version: "", origin: "" }, en).label, "to pull");
  assert.equal(skillUpdate({ state: "pulled", version: "v1", update: "v2" }, en), "v1 → v2");
  assert.equal(skillUpdate({ state: "own", version: "", update: "v2" }, en), "its library has moved: v2");
  assert.equal(skillAgents({ agents: ["a", "b"] }, en), "on a, b");
  assert.equal(skillAgents({ agents: [] }, fr), "sur aucun agent");
});

test("the tabs of the page Library are said in English, and in French", () => {
  assert.deepEqual(libraryTabs([], [], [], en).map((t) => t.label), ["Catalogue (0)", "Sources (0)", "Updates (0)"]);
  assert.deepEqual(libraryTabs([], [], [], fr).map((t) => t.label), ["Catalogue (0)", "Sources (0)", "Mises à jour (0)"]);
});

test("how the assignments ended agrees with each number, at 0, 1 and 2; an outcome the console does not know is said as it comes", () => {
  const ended = (tongue: typeof fr, n: number) => comparedOutcomes({ success: n, failure: n }, tongue);
  assert.deepEqual([0, 1, 2].map((n) => ended(fr, n)), ["0 réussie · 0 échouée", "1 réussie · 1 échouée", "2 réussies · 2 échouées"]);
  assert.deepEqual([0, 1, 2].map((n) => ended(en, n)), ["0 succeeded · 0 failed", "1 succeeded · 1 failed", "2 succeeded · 2 failed"]);
  assert.equal(comparedOutcomes({ abandon: 2 }, en), "2 abandon");
  assert.equal(comparedOutcomes({}, en), "—");
});

test("the tabs, the views, the choices and the windows are said in the reader's language, from their keys", () => {
  assert.deepEqual(agentTabs(3, 2, 1, 4, 5, 6, 7, en).map((t) => t.label), ["Missions · 3", "Delegations · 5", "Versions · 2", "Skills · 6", "Documents · 7", "Costs", "Comparison · 1", "Instructions", "Learning · 4"]);
  assert.match(agentTabs(0, 0, 0, 0, 0, 0, 0, en)[0]!.hint, /^each with the version of the agent/);
  assert.deepEqual(organisationViews(en).map((v) => v.label), ["Posts", "Departments", "List"]);
  assert.deepEqual(organisationViews(fr).map((v) => v.label), ["Postes", "Départements", "Liste"]);
  assert.equal(organisationViews(en).length, ORGANISATION_VIEWS.length);
  assert.deepEqual(learningAmong(en).map((a) => a.label), ["Since its version", "The latest", "All"]);
  assert.deepEqual(learningAmong(fr).map((a) => a.label), ["Depuis sa version", "Les dernières", "Toutes"]);
  assert.deepEqual(costWindows(en).map((w) => w.label), ["7 days", "30 days", "90 days", "All"]);
  assert.deepEqual(costWindows(fr).map((w) => w.label), ["7 jours", "30 jours", "90 jours", "Tout"]);
  assert.equal(costWindows(en).length, COST_WINDOWS.length);
});

test("a proposal says what it makes and what the Director decided, in the reader's language", () => {
  assert.equal(agentProposalMakes({ version: true, changes: ["instructions", "disallowed_tools", "other"] }, en), "New version: instructions, disallowed tools, other");
  assert.match(agentProposalMakes({ version: false, changes: [] }, en), /^Same version/);
  assert.deepEqual(agentProposalDecision("", en), { label: "waiting for the Director", tone: "warn" });
  assert.equal(agentProposalDecision("accepted", en).label, "accepted");
  assert.equal(agentProposalDecision("refused", fr).label, "refusée");
});

test("a document's mode, size, last edit and question are said in the reader's language", () => {
  assert.deepEqual([modeLabel("shared", en), modeLabel("strict", en)], ["shared", "strict"]);
  assert.match(modeHint("strict", en), /neither read nor write it/);
  assert.deepEqual([documentSize(300, en), documentSize(2048, en), documentSize(1024, en)], ["300 B", "2 KB", "1 KB"]);
  assert.equal(lastEdit([{ at: "2026-11-18T09:30:00Z" }], "UTC", en), "edited by the Director on 2026-11-18 at 09:30");
  assert.equal(askLabel(null, en), "Ask the agent a question");
  assert.equal(askLabel({ name: "overview.md" }, en), "Ask a question about overview.md");
});

test("the cost bars say their range, their runs and their sessions, each agreeing with its number, at 0, 1 and 2", () => {
  const costs = (n: number) => ({
    sessions: { histogram: [{ low: 1, high: 2, count: n }] }, runs: { histogram: [{ runs: n, count: 1 }] }, series: [{ day: "2026-11-09", cost_usd: 2, sessions: n }],
  }) as unknown as Parameters<typeof costBars>[0];
  assert.equal(costBars(costs(1), en)[0]!.label, "$1.00 to $2.00");
  assert.equal(costBars(costs(1), fr)[0]!.label, "$1.00 à $2.00");
  assert.deepEqual([0, 1, 2].map((n) => runBars(costs(n), en)[0]!.label), ["0 run(s)", "1 run(s)", "2 run(s)"]);
  assert.deepEqual([0, 1, 2].map((n) => costDays(costs(n), en)[0]!.text), ["$2.00 · 0 session(s)", "$2.00 · 1 session(s)", "$2.00 · 2 session(s)"]);
});
