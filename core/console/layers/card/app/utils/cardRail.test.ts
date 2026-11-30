import { test } from "node:test";
import assert from "node:assert/strict";
import { cardPulls, cardRailAction, cardRailCourse, cardRailCost, cardCostPartLabel, cardRailTargets, cardRailMetrics, cardQualityRows } from "./cardRail.ts";
import type { CardDetail, CardGroup } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const linkType = { type: "pr", label: "La PR", form: "link", count: 1, versions: [{ n: 1, deposits: [{ id: 7, type: "pr", name: "https://x/pull/7", url: "https://x/pull/7", at: "" }] }] };

const fileType = { type: "framing", label: "Le cadrage", form: "file", count: 2, versions: [{ n: 1, deposits: [{ id: 3, at: "2026-11-14T10:00:00Z" }] }, { n: 2, deposits: [{ id: 5, at: "2026-11-14T11:00:00Z" }] }] };

const railGroups = [{ label: "", types: [fileType, linkType] }] as unknown as CardGroup[];

test("a pull request is a link the domain says is one, with its title from GitHub", () => {
  assert.deepEqual(cardPulls(railGroups, {}), []);
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, kind: "pull", state: "open", title: "Le rail" } }), [{ id: 7, title: "Le rail", url: "https://x/pull/7", state: "open" }]);
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, kind: "link", state: "", title: "" } }), []);   // a link that is no pull request
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, kind: "notion", state: "", title: "" } }), []);   // nor a page of Notion
});

test("a pull request address deposited twice is one pull, read by its last deposit; the open one is the first open, not the latest", () => {
  const dep = (id: number, url: string) => ({ id, type: "pr", name: url, url, at: "" });
  const type = { type: "pr", label: "La PR", form: "link", count: 3, versions: [{ n: 1, deposits: [dep(1, "https://x/pull/1"), dep(2, "https://x/pull/1")] }, { n: 2, deposits: [dep(3, "https://x/pull/3")] }] };
  const groups = [{ label: "", types: [type] }] as unknown as CardGroup[];
  const read = { 1: { id: 1, kind: "pull", state: "closed", title: "" }, 2: { id: 2, kind: "pull", state: "open", title: "Un" }, 3: { id: 3, kind: "pull", state: "merged", title: "Trois" } };
  assert.deepEqual(cardPulls(groups, read).map((p) => [p.id, p.state]), [[2, "open"], [3, "merged"]]);
  const card = { card: { archived_at: null }, activity: { word: "running" }, awaited: [], groups } as Record<string, unknown> as never;
  assert.deepEqual(cardRailAction(card, read, FR_TONGUE), { label: "Ouvrir la PR", href: "https://x/pull/1" });
});

test("the rail offers the gesture that is waited for: answer, decide, else open the pull request; none for an archived card", () => {
  const open = { 7: { id: 7, kind: "pull", state: "open", title: "" } };
  const card = (word: string, archived_at: string | null = null) => ({ card: { archived_at }, activity: { word }, awaited: [], groups: railGroups }) as Record<string, unknown> as never;
  assert.equal(cardRailAction(card("running"), {}, FR_TONGUE), null);
  assert.deepEqual(cardRailAction(card("running"), open, FR_TONGUE), { label: "Ouvrir la PR", href: "https://x/pull/7" });
  assert.equal(cardRailAction(card("running", "2026-11-14T10:00:00Z"), open, FR_TONGUE), null);
  const asked = [{ label: "", types: [{ ...fileType, open: 2 }] }] as unknown as CardGroup[];
  assert.deepEqual(cardRailAction({ ...(card("asks") as Record<string, unknown>), groups: asked } as never, open, FR_TONGUE), { label: "Répondre", tab: "framing" });
  assert.equal(cardRailAction(card("asks"), open, FR_TONGUE), null);   // nothing to open: no gesture
  const verdict = { ...(card("awaits") as Record<string, unknown>), awaited: [{ deposits: [{ type: "framing" }] }] };
  assert.deepEqual(cardRailAction(verdict as never, open, FR_TONGUE), { label: "Décider", tab: "framing", decide: true });
});

test("the course says where the card is among its states", () => {
  const stage = (statuses: string[]) => ({ steps: statuses.map((status, i) => ({ state: `s${i}`, label: `S${i}`, status })) }) as never;
  assert.deepEqual(cardRailCourse([stage(["visited", "current"]), stage(["never", "never", "never"])]), { at: 2, of: 5, label: "S1" });
  assert.equal(cardRailCourse([stage(["never"])]), null);
});

test("the cost splits in a bar by part, the models in a line", () => {
  const cost = { total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 6 }, { part: "delegation", agent: "a", count: 1, cost_usd: 1 }, { part: "delegation", agent: "b", count: 1, cost_usd: 3 }],
    families: [{ family: "sonnet", cost_usd: 8, estimated: false }, { family: "opus", cost_usd: 2, estimated: true }] } as unknown as Parameters<typeof cardRailCost>[0];
  const r = cardRailCost(cost, FR_TONGUE);
  assert.deepEqual(r.parts.map((p) => [p.part, p.cost_usd, p.pct]), [["handler", 6, 60], ["delegation", 4, 40]]);
  assert.equal(r.models, "Sonnet 80 % · Opus (estimé) 20 %");
  assert.deepEqual(cardRailCost({ total_usd: 0, parts: [], families: [] } as never, FR_TONGUE), { parts: [], models: "" });
});

test("a parent card's sub-cards are a part of its cost, in the bar and in the split by who worked", () => {
  const cost = { total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 6 }, { part: "sub-cards", agent: "", count: 2, cost_usd: 4 }], families: [] } as unknown as Parameters<typeof cardRailCost>[0];
  assert.deepEqual(cardRailCost(cost, FR_TONGUE).parts.map((p) => [p.part, p.label, p.pct]), [["handler", "Handler", 60], ["sub-cards", "Sous-cartes", 40]]);
  assert.equal(cardCostPartLabel(cost.parts[1]!, FR_TONGUE), "Sous-cartes · ×2");
});

test("the metrics are the timeline's figures", () => {
  const m = cardRailMetrics({ split: { work_s: 3600, job_run_s: 300, job_queued_s: 120, wait_s: 600, system_s: 60 }, runs: 9, sessions: 3, interventions: 4 } as never, FR_TONGUE);
  assert.deepEqual(m.map((x) => x.label), ["Temps de travail", "Exécution des jobs", "File des jobs", "Attente du Directeur", "Système", "Runs", "Sessions", "Interventions du Directeur"]);
  assert.deepEqual(m.slice(0, 5).map((x) => x.value), ["1 h 00", "5 min", "2 min", "10 min", "1 min"]);
  assert.deepEqual(m.slice(5).map((x) => x.value), ["9", "3", "4"]);
});

test("the quality rows say a delta against the reference with its sign, and the hot spots a card touches", () => {
  const r = cardQualityRows([
    { metric: "hotspots", card: [{ name: "touched", value: 2 }], repo: [{ name: "top5_share", value: 0.93 }], files: ["core/a.py", "core/c.py"] },
    { metric: "coverage", card: [{ name: "total_delta", value: 0.2 }], repo: [{ name: "total", value: 98.4 }], files: [] },
    { metric: "complexity", card: [{ name: "python_delta", value: -1 }, { name: "console_delta", value: 0 }], repo: [{ name: "python", value: 22 }], files: [] },
    { metric: "tests", card: [{ name: "time.total_delta", value: 20 }], repo: [{ name: "time.total", value: 150 }], files: [] },
  ], FR_TONGUE);
  assert.equal(r[0]!.card, "points chauds touchés 2 (core/a.py, core/c.py)");
  assert.equal(r[0]!.repo, "part des 5 premiers 93 %");
  assert.equal(r[1]!.card, "Δ globale +0,2 pt");
  assert.equal(r[2]!.card, "Δ Python −1 · Δ console 0");
  assert.equal(r[3]!.card, "Δ durée totale +20 s");
});

test("the quality rows say each reading in words, an absent one « absente », never 0", () => {
  const r = cardQualityRows([
    { metric: "lines", card: [{ name: "source_added", value: 120 }, { name: "source_removed", value: 0 }, { name: "test_added", value: 80 }], repo: [{ name: "source", value: 49010 }, { name: "ratio", value: 1.15 }], files: [] },
    { metric: "concentration", card: [{ name: "source_grown", value: 1 }], repo: [{ name: "source_p95", value: 340 }, { name: "test_top5", value: 0.35 }], files: ["core/a.py"] },
    { metric: "coverage", card: [{ name: "patch_covered", value: 9 }, { name: "patch_total", value: 10 }], repo: [{ name: "total", value: 98.4 }, { name: "lines", value: 98.8 }, { name: "branches", value: 96.4 }], files: [] },
    { metric: "complexity", card: null, repo: [{ name: "python", value: 22 }, { name: "console", value: 15 }], files: [] },
    { metric: "debts", card: null, repo: [{ name: "lists", value: 92 }, { name: "escapes", value: 30 }], files: [] },
    { metric: "tests", card: null, repo: [{ name: "pytest", value: 2985 }, { name: "slow", value: 12 }, { name: "time.total", value: 412.5 }, { name: "time.e2e", value: 323 }], files: [] },
  ], FR_TONGUE);
  assert.deepEqual(r[0], { metric: "lines", label: "Lignes", card: "source +120 · source −0 · test +80", repo: "source 49010 · ratio 1,15" });
  assert.deepEqual(r[1], {
    metric: "concentration",
    label: "Concentration",
    card: "source grossit au-dessus du p95 1 (core/a.py)",
    repo: "source p95 340 · test top 5 % 35 %",
  });
  assert.deepEqual(r[2], {
    metric: "coverage",
    label: "Couverture",
    card: "lignes du patch couvertes 9 · lignes du patch 10",
    repo: "globale 98,4 % · lignes 98,8 % · branches 96,4 %",
  });
  assert.deepEqual(r[3], { metric: "complexity", label: "Complexité", card: "absente", repo: "Python 22 · console 15" });
  assert.deepEqual(r[4], { metric: "debts", label: "Dettes", card: "absente", repo: "listes 92 · échappatoires 30" });
  assert.deepEqual(r[5], {
    metric: "tests",
    label: "Tests",
    card: "absente",
    repo: "pytest 2985 · de plus d'1 s 12 · durée totale 412,5 s · durée e2e 323 s",
  });
});

test("a repository that counts its tests and its complexity once says each total in words", () => {
  const r = cardQualityRows([
    { metric: "tests", card: null, repo: [{ name: "total", value: 10 }, { name: "slow", value: 0 }], files: [] },
    { metric: "complexity", card: null, repo: [{ name: "total", value: 4 }], files: [] },
  ], FR_TONGUE);
  assert.equal(r[0]!.repo, "au total 10 · de plus d'1 s 0");
  assert.equal(r[1]!.repo, "globale 4");
});

test("the structure row says what moved with its sign, « inchangée » when nothing did and « absente » without a report", () => {
  const r = cardQualityRows([
    { metric: "structure", card: [{ name: "deps", value: -1 }, { name: "edges", value: 1 }, { name: "interface.card", value: 2 }], repo: null, files: [] },
    { metric: "structure", card: [], repo: null, files: [] },
    { metric: "structure", card: null, repo: null, files: [] },
  ], FR_TONGUE);
  assert.deepEqual(r[0], { metric: "structure", label: "Structure", card: "dépendances −1 · liens d'import +1 · interface card +2", repo: "absente" });
  assert.equal(r[1]!.card, "inchangée");
  assert.equal(r[2]!.card, "absente");
});

test("the rail's targets are worded one row each: its value, its target, its signed gap or « dans la cible »", () => {
  const gap = (g: Partial<CardDetail["targets"][number]>): CardDetail["targets"][number] => ({ measure: "cost", state: "", state_label: "", value: 1, target: 2, over: false, delta: -1, ...g });
  assert.deepEqual(cardRailTargets([], FR_TONGUE), { rows: [], over: 0 });
  const t = cardRailTargets([
    gap({ measure: "cost", value: 3.2, target: 2, over: true, delta: 1.2 }),
    gap({ measure: "lead", value: 3600, target: 3000, over: true, delta: 600 }),
    gap({ measure: "stay", state: "landing", state_label: "Atterrissage", value: 600, target: 900, over: false, delta: -300 }),
  ], FR_TONGUE);
  assert.equal(t.over, 2);
  assert.deepEqual(t.rows.map((r) => [r.label, r.value, r.target, r.gap, r.over]), [
    ["Coût", "$3.20", "$2.00", "+$1.20", true],
    ["Délai", "1 h 00", "50 min", "+10 min", true],
    ["Séjour · Atterrissage", "10 min", "15 min", "dans la cible", false],
  ]);
});

test("a gap of exactly nothing over is in its target, and a measure read at zero is worded, never hidden", () => {
  const t = cardRailTargets([{ measure: "cost", state: "", state_label: "", value: 0, target: 2, over: false, delta: -2 }], FR_TONGUE);
  assert.deepEqual([t.rows[0]!.value, t.rows[0]!.gap, t.over], ["$0.00", "dans la cible", 0]);
});
