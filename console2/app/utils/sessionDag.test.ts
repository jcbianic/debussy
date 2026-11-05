import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardDagView, DagLane } from "../../contract-guildery/orchestrated.ts";
import { dagFixture as FIX } from "./sessionDag.fixture.ts";
import { L as LABELS } from "./labels.ts";
import { agentBudget, agentThreadTarget, edgeKind, layout, nextIndex, readable, sheetKey, stats, stepAt, subSession, H, LH, TOP, W, X0 } from "./sessionDag.ts";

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

const AGENTS = ["po", "ar", "pl", "im1", "rv1", "im2", "rv2", "pr"];
const withReturned = (id: string, returned: string): CardDagView => ({ ...FIX, nodes: FIX.nodes.map((n) => (n.id === id ? { ...n, returned } : n)) });

test("subSession : un agent a son rang parmi les sous-agents, ses voisins ◀ ▶ et ce que l'orchestrateur en retire par l'arête de retour", () => {
  const s = subSession(FIX, "im1")!;
  assert.equal(s.node.id, "im1");
  assert.deepEqual([s.rank, s.total, s.prev, s.next], [4, 8, "pl", "rv1"]);
  assert.equal(s.kept, "Garde le hash du commit et la liste des fichiers. Ne garde pas le détail des 63 appels : ils restent dans le transcript de l’agent.");
  assert.equal(s.kept, FIX.nodes.find((n) => n.id === "o7")!.kept);
  assert.equal(s.brief, FIX.nodes.find((n) => n.id === "im1")!.brief);
  assert.equal(subSession(FIX, "po")!.kept, FIX.nodes.find((n) => n.id === "o2")!.kept);
});

test("subSession : un nœud qui n'est pas un agent n'a pas de rang, vise l'agent d'avant et celui d'après, et dit sa note et sa commande", () => {
  const s = subSession(FIX, "fr")!;
  assert.deepEqual([s.rank, s.total, s.prev, s.next], [undefined, 8, "ar", "pl"]);
  assert.deepEqual([s.brief, s.returned, s.kept], [undefined, undefined, undefined]);
  assert.deepEqual(s.artifacts, { files: [], commits: [], partial: false });
  assert.equal(s.note, FIX.nodes.find((n) => n.id === "fr")!.note);
  assert.equal(s.command, "bin/guildery card d3 frame --file cadrage.json");
  // un nœud « retire » (digest) porte lui-même ce que l'orchestrateur retient : le sheet doit le montrer.
  const o7 = FIX.nodes.find((n) => n.id === "o7")!;
  assert.ok(o7.kept);
  assert.equal(subSession(FIX, "o7")!.kept, o7.kept);
  // avant le premier agent : pas de précédent ; après le dernier : pas de suivant.
  assert.deepEqual([subSession(FIX, "go")!.prev, subSession(FIX, "go")!.next], [undefined, "po"]);
  assert.deepEqual([subSession(FIX, "l2")!.prev, subSession(FIX, "l2")!.next], ["pr", undefined]);
});

test("subSession : le premier agent n'a pas de précédent, le dernier pas de suivant ; les agents se reconnaissent à kind, pas au couloir", () => {
  assert.deepEqual([subSession(FIX, "po")!.rank, subSession(FIX, "po")!.prev, subSession(FIX, "po")!.next], [1, undefined, "ar"]);
  assert.deepEqual([subSession(FIX, "pr")!.rank, subSession(FIX, "pr")!.prev, subSession(FIX, "pr")!.next], [8, "rv2", undefined]);
  // un agent de couloir « orchestrator » compte quand même ; un nœud « po » qui n'est pas un agent, non.
  const odd: CardDagView = { ...FIX, nodes: FIX.nodes.map((n) => (n.id === "ar" ? { ...n, lane: "orchestrator" as const } : n.id === "o2" ? { ...n, lane: "po" as const } : n)) };
  assert.equal(subSession(odd, "ar")!.rank, 2);
  assert.equal(subSession(odd, "o2")!.rank, undefined);
  assert.equal(subSession(odd, "o2")!.total, 8);
  assert.equal(subSession({ ...FIX, nodes: [], edges: [] }, "po"), undefined);
});

test("subSession : un livrable dans un bloc json devient des champs, commits d'abord, et ses commits sont ceux des artefacts", () => {
  const s = subSession(FIX, "pr")!;
  assert.equal(s.returned!.text, FIX.nodes.find((n) => n.id === "pr")!.returned);
  assert.deepEqual(s.returned!.fields, [
    { key: "status", kind: "text", text: "ok" },
    { key: "commits", kind: "list", items: ["a3f9c1e"] },
    { key: "livrables", kind: "list", items: ["improve-d3-avant.png", "improve-d3-apres.png", "improve-d3.md"] },
  ]);
  assert.deepEqual(s.artifacts.commits, ["a3f9c1e"]);
  const bare = subSession(withReturned("pr", '```\n{"commits":["b1"],"status":"ok"}\n```'), "pr")!;
  assert.deepEqual(bare.returned!.fields!.map((f) => f.key), ["status", "commits"]);
  assert.deepEqual(bare.artifacts.commits, ["b1"]);
  const naked = subSession(withReturned("pr", '{"commits":["c2"]}'), "pr")!;
  assert.deepEqual(naked.artifacts.commits, ["c2"]);
});

test("subSession : un bloc non refermé, un texte simple ou un json cassé gardent le texte, sans champs ni commits", () => {
  for (const t of ['```json\n{"status":"ok","commits":["a3f9c1e"]}', "Commit a3f9c1e : tout est vert.", '```json\n{"status":"ok",\n```', "```json\n[1,2]\n```"]) {
    const s = subSession(withReturned("pr", t), "pr")!;
    assert.deepEqual(s.returned, { text: t, fields: null }, t);
    assert.deepEqual(s.artifacts.commits, [], t);
  }
  assert.deepEqual(subSession(FIX, "im1")!.returned, { text: FIX.nodes.find((n) => n.id === "im1")!.returned!, fields: null });
});

test("subSession : un chemin d'artefact se dit depuis son worktree, sinon tel quel ; partial vient du nœud", () => {
  const im1 = subSession(FIX, "im1")!;
  assert.deepEqual(im1.artifacts.files, [
    { path: "/Users/jean-christophebianic/Projects/Libon/guildery/.worktrees/improve-d3/guildery/models.py", short: "guildery/models.py" },
    { path: "/Users/jean-christophebianic/Projects/Libon/guildery/.worktrees/improve-d3/console2/app/components/board/BoardHeader.vue", short: "console2/app/components/board/BoardHeader.vue" },
    { path: "/tmp/scratch-d3.txt", short: "/tmp/scratch-d3.txt" },
  ]);
  assert.equal(im1.artifacts.partial, false);
  assert.equal(subSession(FIX, "pr")!.artifacts.partial, true);
  assert.deepEqual(subSession(FIX, "pr")!.artifacts.files.map((f) => f.short), ["bridge/review/improve-d3.md", "bridge/review/improve-d3-avant.png", "bridge/review/improve-d3-apres.png"]);
  assert.deepEqual(subSession(FIX, "po")!.artifacts, { files: [], commits: [], partial: false });
});

test("subSession : un id inconnu ne donne rien", () => {
  assert.equal(subSession(FIX, "nulle-part"), undefined);
});

// Le bottom sheet ne porte aucun texte en dur : chaque clé de L.card.dag.sheet que SubSessionSheet.vue lit existe et dit quelque chose.
test("labels : le bottom sheet de sous-session a toutes ses clés (sections, aria ◀ ▶ et fermer, vides, rang « agent i / n »)", () => {
  const S = LABELS.card.dag.sheet as unknown as Record<string, unknown>;
  assert.ok(S, "L.card.dag.sheet");
  const text = (path: string) => path.split(".").reduce<unknown>((o, k) => (o as Record<string, unknown> | undefined)?.[k], S);
  for (const k of [
    "title", "description", "prevAria", "nextAria", "closeAria", "prev", "next", "running", "partial", "files", "commits",
    "sections.brief", "sections.returned", "sections.artifacts", "sections.kept", "sections.budget", "sections.tools", "sections.thread", "sections.node",
    "empty.brief", "empty.returned", "empty.artifacts", "empty.kept", "empty.thread",
  ]) {
    const v = text(k);
    assert.equal(typeof v, "string", k);
    assert.ok((v as string).length > 0, k);
  }
  assert.equal((S.rank as (i: number, n: number) => string)(2, 5), "agent 2 / 5");
  // Une seule source pour les noms de champs d'un livrable : le panneau d'avant.
  assert.equal(LABELS.card.dag.panel.fields.status, "Statut");
});

// Les touches du sheet : ←/→ passent d'un sous-agent à l'autre, rien d'autre n'est pris (Échap reste à la primitive, qui ferme et rend le focus).
const key = (over: Partial<Parameters<typeof sheetKey>[0]>) => sheetKey({ key: "ArrowLeft", altKey: false, ctrlKey: false, metaKey: false, shiftKey: false, targetTag: "DIV", editable: false, ...over });

test("sheetKey : ← va au précédent, → au suivant", () => {
  assert.equal(key({ key: "ArrowLeft" }), "prev");
  assert.equal(key({ key: "ArrowRight" }), "next");
});

test("sheetKey : Échap ferme, y compris depuis un bouton (le sheet le prend lui-même : les raccourcis globaux du dock et du menu l'avaient rendu inopérant)", () => {
  assert.equal(key({ key: "Escape" }), "close");
  assert.equal(key({ key: "Escape", targetTag: "BUTTON" }), "close");
});

test("sheetKey : avec un modificateur, rien (Alt+←, Ctrl+→, Cmd+←, Maj+→, Maj+Échap sont au navigateur)", () => {
  for (const m of ["altKey", "ctrlKey", "metaKey", "shiftKey"] as const) {
    assert.equal(key({ key: "ArrowLeft", [m]: true }), undefined, m);
    assert.equal(key({ key: "ArrowRight", [m]: true }), undefined, m);
    assert.equal(key({ key: "Escape", [m]: true }), undefined, m);
  }
});

test("sheetKey : dans un champ de saisie ou un contenteditable, rien (le curseur garde ses flèches)", () => {
  for (const tag of ["INPUT", "TEXTAREA", "SELECT"]) assert.equal(key({ targetTag: tag }), undefined, tag);
  assert.equal(key({ key: "ArrowRight", targetTag: "DIV", editable: true }), undefined);
  assert.equal(key({ targetTag: "BUTTON" }), "prev");
});

test("sheetKey : Échap dans un champ de saisie ou un contenteditable, rien (le champ le garde)", () => {
  for (const tag of ["INPUT", "TEXTAREA", "SELECT"]) assert.equal(key({ key: "Escape", targetTag: tag }), undefined, tag);
  assert.equal(key({ key: "Escape", targetTag: "DIV", editable: true }), undefined);
});

test("sheetKey : toute autre touche donne rien", () => {
  for (const k of ["Enter", " ", "ArrowUp", "ArrowDown", "Tab", "a"]) assert.equal(key({ key: k }), undefined, k);
});

test("digest : la case de l'orchestrateur porte l'étape (≤ 9 caractères, plus « Retire ») et « Retenu du retour … » ; l'étiquette de la feuille est « retour »", () => {
  const digests = FIX.nodes.filter((n) => n.digest);
  assert.ok(digests.length > 0);
  for (const n of digests) {
    assert.ok(n.label.length <= 9, `${n.id} : « ${n.label} » dépasse 9 caractères`);
    assert.notEqual(n.label, "Retire", n.id);
    assert.ok(n.title.startsWith("Retenu du retour"), `${n.id} : ${n.title}`);
  }
  const label = (id: string) => FIX.nodes.find((n) => n.id === id)!;
  assert.deepEqual(["o2", "o3", "o6", "o7", "o8", "o9", "o10"].map((id) => label(id).label), ["Cadrage", "Cadrage", "Plan", "Dév.", "Revue", "Revue", "Preuves"]);
  assert.equal(LABELS.card.dag.digest, "retour");
});
