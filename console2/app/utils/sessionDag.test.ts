import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardDagView, DagLane } from "../../contract-guildery/orchestrated.ts";
import { dagFixture as FIX } from "./sessionDag.fixture.ts";
import { agentBudget, agentThreadTarget, edgeKind, layout, nextIndex, readable, stats, stepAt, H, LH, TOP, W, X0 } from "./sessionDag.ts";

const at = (id: string) => layout(FIX).nodes.find((n) => n.node.id === id)!;
const idx = (id: string) => FIX.nodes.findIndex((n) => n.id === id);

test("layout : x croît de STEP, et d'un gap borné à [30, 140] avant un nœud du Directeur qui a attendu", () => {
  const L = layout(FIX);
  assert.equal(L.nodes[0]!.x, X0);
  assert.equal(at("o1").x, 52 + 78);
  assert.equal(at("po").x, at("o1").x + 78);
  // 26 min d'attente × 0,6 = 16 : relevé à 30 ; 74 min × 0,6 = 44 ; un orage de 10 h : plafonné à 140.
  assert.equal(at("re1").x, at("fr").x + 78 + 30);
  assert.equal(at("re3").x, at("ask").x + 78 + 44);
  const slow: CardDagView = { ...FIX, nodes: FIX.nodes.map((n) => (n.id === "re1" ? { ...n, at: "2026-11-06T04:00:00Z" } : n)) };
  const x = (v: CardDagView, id: string) => layout(v).nodes.find((n) => n.node.id === id)!.x;
  assert.equal(x(slow, "re1"), x(slow, "fr") + 78 + 140);
  const xs = L.nodes.map((n) => n.x);
  assert.deepEqual(xs, [...xs].sort((a, b) => a - b));
});

test("layout : y = TOP + rang du couloir × LH + LH/2, un couloir sans nœud n'est pas dessiné", () => {
  const L = layout(FIX);
  assert.deepEqual(L.lanes.map((l) => l.lane), ["director", "orchestrator", "po", "architect", "planner", "implementer", "reviewer", "prover", "land"]);
  assert.equal(at("go").y, TOP + 0 * LH + LH / 2);
  assert.equal(at("o1").y, TOP + 1 * LH + LH / 2);
  assert.equal(at("l2").y, TOP + 8 * LH + LH / 2);
  assert.equal(L.height, TOP + 9 * LH + 8);
  const noPo: CardDagView = { ...FIX, nodes: FIX.nodes.filter((n) => n.lane !== "po"), edges: [] };
  const L2 = layout(noPo);
  assert.equal(L2.lanes.some((l) => l.lane === "po"), false);
  assert.equal(L2.nodes.find((n) => n.node.id === "ar")!.y, TOP + 2 * LH + LH / 2);
  assert.equal(L2.height, TOP + 8 * LH + 8);
});

test("layout : largeur = dernier nœud + demi-nœud + marge ; un couloir inconnu va sous les autres", () => {
  const L = layout(FIX);
  assert.equal(L.width, L.nodes.at(-1)!.x + W / 2 + 30);
  const odd: CardDagView = { ...FIX, nodes: [...FIX.nodes, { ...FIX.nodes[2]!, id: "zz", lane: "other", at: "2026-11-05T19:00:00Z" }] };
  assert.equal(layout(odd).lanes.at(-1)!.lane, "other");
});

test("layout : arêtes, trajet coudé d'un couloir à l'autre, droit dans le même, marqueur par sorte", () => {
  const L = layout(FIX);
  const e = (a: string, b: string) => L.edges.find((x) => x.from === a && x.to === b)!;
  // o1 (x 130, couloir 1) vers po (x 208, couloir 2) : départ sous le nœud, descente, arrondi, entrée par la gauche.
  assert.deepEqual(e("o1", "po"), { from: "o1", to: "po", kind: "dispatch", marker: "a", d: "M130 159V202Q130 210 138 210H177" });
  // po vers o2 : on remonte, l'arrondi se prend par le haut ; c'est un retour.
  assert.equal(e("po", "o2").kind, "return");
  assert.equal(e("po", "o2").marker, "g");
  assert.equal(e("po", "o2").d, "M208 193V150Q208 142 216 142H255");
  // même couloir : trait droit ; Directeur : human.
  assert.equal(e("o3", "fr").kind, "flow");
  assert.equal(e("o3", "fr").d, "M473 142H489");
  assert.equal(e("fr", "re1").kind, "human");
  assert.equal(e("fr", "re1").marker, "h");
  assert.equal(L.edges.length, FIX.edges.length);
});

test("layout : une arête vers un nœud absent (tronqué) est écartée", () => {
  const cut: CardDagView = { ...FIX, edges: [...FIX.edges, { from: "o1", to: "nulle-part", kind: "flow" }] };
  assert.equal(layout(cut).edges.length, FIX.edges.length);
});

test("layout : bandes de run, reprises en pointillés au début des runs suivants, attentes du Directeur", () => {
  const L = layout(FIX);
  assert.equal(L.runs.length, 5);
  assert.deepEqual(L.runs[0], { n: 1, x1: at("o1").x - W / 2 - 6, x2: at("fr").x + W / 2 + 6, label: "run 1 · 19 min" });
  assert.equal(L.runs[1]!.x1, at("o4").x - W / 2 - 6);
  assert.equal(L.runs[1]!.label, "run 2 · 3 min");
  assert.deepEqual(L.resumes, L.runs.slice(1).map((r) => r.x1));
  const w = L.waits[0]!;
  assert.deepEqual(w, { x1: at("fr").x + W / 2 - 10, x2: at("re1").x - W / 2 - 4, y: at("re1").y, label: "attend 26 min", id: "re1" });
  assert.deepEqual(L.waits.map((x) => x.label), ["attend 26 min", "attend 52 min", "attend 1 h 14"]);
});

test("layout : un run en cours dit « en cours » et une carte sans run ne dessine pas de bande", () => {
  const live: CardDagView = { ...FIX, live: true, runs: FIX.runs.map((r) => (r.n === 5 ? { ...r, endedAt: undefined, state: "running" as const } : r)) };
  assert.equal(layout(live).runs[4]!.label, "run 5 · en cours");
  const journalOnly: CardDagView = { ...FIX, runs: [], nodes: FIX.nodes.filter((n) => n.lane === "director").map((n) => ({ ...n, run: undefined })), edges: [] };
  const L = layout(journalOnly);
  assert.deepEqual([L.runs, L.resumes], [[], []]);
  assert.equal(layout({ ...FIX, runs: [], nodes: [], edges: [] }).nodes.length, 0);
});

test("edgeKind : la règle de la maquette", () => {
  const k = (a: DagLane, b: DagLane) => edgeKind(a, b);
  assert.equal(k("implementer", "implementer"), "flow");
  assert.equal(k("orchestrator", "planner"), "dispatch");
  assert.equal(k("reviewer", "orchestrator"), "return");
  assert.equal(k("orchestrator", "director"), "human");
  assert.equal(k("director", "orchestrator"), "human");
  assert.equal(k("orchestrator", "land"), "flow");
  assert.equal(k("land", "orchestrator"), "flow");
  assert.equal(k("po", "architect"), "flow");
});

test("stepAt : remonte au dernier stade et à la dernière phase posés", () => {
  assert.deepEqual(stepAt(FIX.nodes, idx("im1")), { step: "building", phase: "implémentation" });
  assert.deepEqual(stepAt(FIX.nodes, idx("o4")), { step: "framing", phase: "cadrage" });
  assert.deepEqual(stepAt(FIX.nodes, idx("fr")), { step: "awaiting-verdict", phase: "cadrage" });
  assert.deepEqual(stepAt(FIX.nodes, idx("l2")), { step: "delivered", phase: "atterrissage" });
  assert.deepEqual(stepAt(FIX.nodes, 0), { step: "framing", phase: undefined });
  assert.deepEqual(stepAt([], 3), {});
});

test("nextIndex : borné à [0, n-1]", () => {
  assert.equal(nextIndex(3, 1, 10), 4);
  assert.equal(nextIndex(3, -1, 10), 2);
  assert.equal(nextIndex(0, -1, 10), 0);
  assert.equal(nextIndex(9, 1, 10), 9);
  assert.equal(nextIndex(0, 1, 0), 0);
});

test("stats : durée, agents, attente, runs, outils, coût dits comme la maquette", () => {
  assert.deepEqual(stats(FIX), [
    { key: "duration", value: "4 h 27" }, { key: "agents", value: "8 · 1 h 33" }, { key: "wait", value: "2 h 32" },
    { key: "runs", value: "5 (dont 4 reprises)" }, { key: "tools", value: "195" }, { key: "cost", value: "$8.04" },
  ]);
  const one = { ...FIX, stats: { durationMs: 90_000, agents: 0, agentMs: 0, waitMs: 0, runs: 1, tools: 0 } };
  assert.deepEqual(stats(one).map((s) => s.value), ["2 min", "0", "< 1 min", "1", "0"]);
  assert.equal(H, 34);
});

test("readable : un objet JSON devient des champs, statut, commits, tests d'abord, puis les autres clés dans l'ordre", () => {
  const raw = '{"note":"x","tests":{"cardTabs":"Red first: …"},"status":"done","commits":["2b9f4b2 console2 TabRail: …"]}';
  assert.deepEqual(readable(raw), [
    { key: "status", kind: "text", text: "done" },
    { key: "commits", kind: "list", items: ["2b9f4b2 console2 TabRail: …"] },
    { key: "tests", kind: "pairs", pairs: [["cardTabs", "Red first: …"]] },
    { key: "note", kind: "text", text: "x" },
  ]);
  assert.deepEqual(readable('{"n":3,"ok":true,"l":[1,{"a":1}],"p":{"a":2,"b":{"c":3}},"o":{"x":[1]}}'), [
    { key: "n", kind: "text", text: "3" },
    { key: "ok", kind: "text", text: "true" },
    { key: "l", kind: "list", items: ["1", '{"a":1}'] },
    { key: "p", kind: "pairs", pairs: [["a", "2"], ["b", '{"c":3}']] },
    { key: "o", kind: "pairs", pairs: [["x", "[1]"]] },
  ]);
});

test("readable : texte simple, JSON tronqué, tableau, scalaire, objet vide → null (le panneau garde le texte brut)", () => {
  for (const t of ["Garde le besoin…", '{"status":"done","commits":["2b9', '["a"]', '"done"', "42", "{}"]) assert.equal(readable(t), null, t);
  assert.deepEqual(readable(' {"status":"done"}\n'), [{ key: "status", kind: "text", text: "done" }]);
});

test("agentBudget : le coût d'un sous-agent est une estimation (« ≈ »), puis ses jetons en k à virgule", () => {
  const po = FIX.nodes.find((n) => n.id === "po")!;
  assert.deepEqual(agentBudget(po), ["≈ 0,42 $", "1,2 k entrée · 400 sortie · 11 k cache lu"]);
});

test("agentBudget : un fichier lu en partie dit que le coût est un minimum, l'écriture du cache n'apparaît que si elle est non nulle", () => {
  const pr = FIX.nodes.find((n) => n.id === "pr")!;
  assert.deepEqual(agentBudget(pr), ["≈ 0,31 $ (minimum)", "950 entrée · 2,1 k sortie · 48 k cache lu · 3,4 k cache écrit"]);
});

test("agentBudget : sans coût ni jetons, rien ; l'un sans l'autre, seulement l'un", () => {
  assert.deepEqual(agentBudget(FIX.nodes.find((n) => n.id === "ar")!), []);
  assert.deepEqual(agentBudget(FIX.nodes.find((n) => n.id === "o1")!), []);
  const po = FIX.nodes.find((n) => n.id === "po")!;
  assert.deepEqual(agentBudget({ ...po, tokens: undefined }), ["≈ 0,42 $"]);
  assert.deepEqual(agentBudget({ ...po, costUsd: undefined }), ["1,2 k entrée · 400 sortie · 11 k cache lu"]);
  assert.deepEqual(agentBudget({ ...po, costUsd: 0, tokens: undefined }), ["≈ 0,00 $"]);
});

test("stats : les coûts par agent ne s'ajoutent jamais au total, qui reste celui des runs", () => {
  assert.equal(stats(FIX).find((s) => s.key === "cost")!.value, "$8.04");
});

test("agentThreadTarget : un nœud d'agent qui a un agentId se lit ; live = l'agent tourne", () => {
  const po = FIX.nodes.find((n) => n.id === "po")!;
  assert.deepEqual(agentThreadTarget(po), { agentId: "a3268586e44bfefbd", live: false });
  assert.deepEqual(agentThreadTarget({ ...po, running: true }), { agentId: "a3268586e44bfefbd", live: true });
});

test("agentThreadTarget : ni un nœud qui n'est pas un agent, ni un agent sans agentId (ancien transcript), ni rien", () => {
  assert.equal(agentThreadTarget(FIX.nodes.find((n) => n.id === "o1")!), undefined);
  assert.equal(agentThreadTarget({ ...FIX.nodes.find((n) => n.id === "o1")!, agentId: "x1" }), undefined);
  assert.equal(agentThreadTarget(FIX.nodes.find((n) => n.id === "ar")!), undefined);
  assert.equal(agentThreadTarget(undefined), undefined);
});
