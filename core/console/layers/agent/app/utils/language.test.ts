import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { COST_WINDOWS, agentTabs, costWindows, learningAmong, runBars } from "./assignments.ts";
import { askLabel, documentSize, lastEdit, modeHint, modeLabel } from "./agentDocuments.ts";
import { skillAgents, skillState, skillUpdate, skillUse } from "./agentSkills.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import { sourceKinds } from "./library.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const KEYS_WRITTEN = [tk("agent.libraryPage.sourcesNote"), tk("agent.skillPage.dropOwnNote"), tk("agent.skillPage.tickNote"), tk("agent.skills.info")];

test("a skill's use counts its calls, each word agreeing with its number, at 0, 1 and 2", () => {
  const use = (tongue: typeof fr, calls: number) => skillUse({ calls, never_used: false, last_used: "2026-11-16T21:00:00Z" }, "UTC", tongue);
  assert.deepEqual([0, 1, 2].map((n) => use(fr, n)), ["0 appel · dernier 2026-11-16", "1 appel · dernier 2026-11-16", "2 appels · dernier 2026-11-16"]);
  assert.deepEqual([0, 1, 2].map((n) => use(en, n)), ["0 calls · last 2026-11-16", "1 call · last 2026-11-16", "2 calls · last 2026-11-16"]);
  assert.equal(skillUse({ calls: 0, never_used: true, last_used: "" }, "UTC", en), "never used");
});

test("a source's column is headed by its plural noun, in each language", () => {
  const offers = [{ source: "acme/s", commit: "a1b2c3d", offers: { avatar: 1, agent: 2 }, problem: "" }];
  assert.deepEqual(sourceKinds(offers, fr).map((c) => c.label), ["avatars", "agents"]);
  assert.deepEqual(sourceKinds(offers, en).map((c) => c.label), ["avatars", "agents"]);
});

test("a skill's state, its update, its agents are said in English, and in French", () => {
  assert.equal(skillState({ state: "own", version: "", origin: "acme/s@1" }, en).label, "made its own · from acme/s@1");
  assert.equal(skillState({ state: "own", version: "", origin: "" }, fr).label, "de l'instance");
  assert.equal(skillState({ state: "pulled", version: "v2", origin: "" }, en).label, "pulled · v2");
  assert.equal(skillState({ state: "library", version: "", origin: "" }, en).label, "to pull");
  assert.equal(skillUpdate({ state: "pulled", version: "v1", update: "v2" }, en), "v1 → v2");
  assert.equal(skillUpdate({ state: "own", version: "", update: "v2" }, en), "its library has moved: v2");
  assert.equal(skillAgents({ agents: ["a", "b"] }, { agents: [] } as never, en), "on a, b");
  assert.equal(skillAgents({ agents: [] }, null, fr), "sur aucun agent");
});

test("the tabs, the views, the choices and the windows are said in the reader's language, from their keys", () => {
  assert.deepEqual(agentTabs({ missions: 3, versions: 2, given: 5, skills: 6, missing: 2, documents: 7, connectors: { count: "4", problems: 0 } }, "assignments", en).map((t) => t.label), ["Missions · 3", "Delegations · 5", "Costs", "Instructions", "Versions · 2", "Skills · 4 · 2 missing", "Connectors · 4", "Documents · 7"]);
  assert.match(agentTabs({ missions: 0, versions: 0, given: 0, skills: 0, missing: 0, documents: 0, connectors: { count: "0", problems: 0 } }, "assignments", en)[0]!.hint, /^each with the version of the agent/);
  assert.deepEqual(learningAmong(en).map((a) => a.label), ["Since its version", "The latest", "All"]);
  assert.deepEqual(learningAmong(fr).map((a) => a.label), ["Depuis sa version", "Les dernières", "Toutes"]);
  assert.deepEqual(costWindows(en).map((w) => w.label), ["7 days", "30 days", "90 days", "All"]);
  assert.deepEqual(costWindows(fr).map((w) => w.label), ["7 jours", "30 jours", "90 jours", "Tout"]);
  assert.equal(costWindows(en).length, COST_WINDOWS.length);
});

test("a document's mode, size, last edit and question are said in the reader's language", () => {
  assert.deepEqual([modeLabel("shared", en), modeLabel("strict", en)], ["shared", "strict"]);
  assert.match(modeHint("strict", en), /neither read nor write it/);
  assert.deepEqual([documentSize(300, en), documentSize(2048, en), documentSize(1024, en)], ["300 B", "2 KB", "1 KB"]);
  assert.equal(lastEdit([{ at: "2026-11-18T09:30:00Z" }], "UTC", en), "edited by the Director on 2026-11-18 at 09:30");
  assert.equal(askLabel(null, en), "Ask the agent a question");
  assert.equal(askLabel({ name: "overview.md" }, en), "Ask a question about overview.md");
});

test("the run bars say their runs, each agreeing with its number, at 0, 1 and 2", () => {
  const costs = (n: number) => ({ runs: { histogram: [{ runs: n, count: 1 }] } }) as unknown as Parameters<typeof runBars>[0];
  assert.deepEqual([0, 1, 2].map((n) => runBars(costs(n), en)[0]!.label), ["0 runs", "1 run", "2 runs"]);
});

test("no text on what is written asks the Director for a commit: it is in the draft, to publish", () => {
  for (const [tongue, said] of [[fr, /écrit dans le brouillon, à publier/i], [en, /written to the draft, to publish/i]] as const) {
    for (const key of KEYS_WRITTEN) {
      const text = tongue.label(key);
      assert.doesNotMatch(text, /commit/i, key);
      assert.match(text, said, key);
    }
  }
});
