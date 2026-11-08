import { test } from "node:test";
import assert from "node:assert/strict";
import { conditionsOf, kanbanOf, workflowOf } from "./boardFlow.ts";
import type { BoardFlow } from "./boardFlow.ts";
import { L } from "./labels.ts";

// Le board self à 8 étapes, écrit à la main (pas lu de core/etc/board-self.yaml : c'est le test de la passerelle qui les compare).
const FLOW: BoardFlow = {
  kind: "self",
  mode: "orchestrated",
  columns: [
    { id: "frame", label: "Cadrage", steps: ["framing", "awaiting-verdict"] },
    { id: "build", label: "Construction", steps: ["go-sent", "building"] },
    { id: "ship", label: "Livraison", steps: ["validation", "delivering", "delivered", "closed"] },
  ],
  steps: [
    { id: "framing", label: "Cadrage", column: "frame", optional: false,
      enters: [{ from: "start", when: "Une idée est déposée, AIOps la cadre." }, { from: "awaiting-verdict", when: "Le Directeur demande d'ajuster, AIOps recadre." }],
      exits: [{ to: "awaiting-verdict", when: "Le cadrage est écrit." }, { to: "closed", verdict: "close", when: "Le Directeur rejette l'idée." }] },
    { id: "awaiting-verdict", label: "Attente du verdict", column: "frame", optional: false,
      enters: [{ from: "framing", when: "Le cadrage est écrit." }],
      exits: [{ to: "go-sent", verdict: "go", when: "Le Directeur donne le Go." }, { to: "framing", verdict: "reframe", when: "Le Directeur demande d'ajuster." }, { to: "closed", verdict: "close", when: "Le Directeur rejette la carte." }] },
    { id: "go-sent", label: "Go transmis", column: "build", optional: true,
      enters: [{ from: "awaiting-verdict", when: "Le Go est donné." }, { from: "building", when: "La session s'est arrêtée avant la fin." }, { from: "validation", when: "Le Directeur refuse la validation." }],
      exits: [{ to: "building", when: "La session de l'orchestrateur tourne." }, { to: "delivering", when: "L'orchestrateur déclare le changement prêt." }, { to: "closed", verdict: "close", when: "Le Directeur ferme la carte." }] },
    { id: "building", label: "Construction", column: "build", optional: false,
      enters: [{ from: "go-sent", when: "La session de l'orchestrateur tourne." }],
      exits: [{ to: "go-sent", when: "La session s'arrête avant la fin." }, { to: "validation", when: "L'orchestrateur demande au Directeur de valider." }, { to: "delivering", when: "L'orchestrateur déclare le changement prêt, sans validation." }, { to: "closed", verdict: "close", when: "Le Directeur ferme la carte." }] },
    { id: "validation", label: "À valider", column: "ship", optional: true,
      enters: [{ from: "building", when: "L'orchestrateur attend le Directeur." }],
      exits: [{ to: "delivering", verdict: "go", when: "Le Directeur valide." }, { to: "go-sent", verdict: "reframe", when: "Le Directeur refuse, une note dit pourquoi." }, { to: "closed", verdict: "close", when: "Le Directeur rejette le changement." }] },
    { id: "delivering", label: "En livraison", column: "ship", optional: false,
      enters: [{ from: "go-sent", when: "Le changement est prêt." }, { from: "building", when: "Le changement est prêt, sans validation." }, { from: "validation", when: "Le Directeur a validé." }],
      exits: [{ to: "delivered", when: "bin/land fusionne la branche dans main." }, { to: "closed", verdict: "close", when: "Le Directeur ferme la carte avant la fusion." }] },
    { id: "delivered", label: "Livrée", column: "ship", optional: false,
      enters: [{ from: "delivering", when: "La branche est fusionnée dans main." }], exits: [] },
    { id: "closed", label: "Fermée", column: "ship", optional: false,
      enters: [{ from: "framing", when: "Le Directeur rejette l'idée." }, { from: "delivering", when: "Le Directeur ferme la carte avant la fusion." }], exits: [] },
  ],
};

test("kanbanOf : les colonnes dans l'ordre, chacune avec ses étapes dans l'ordre", () => {
  const k = kanbanOf(FLOW);
  assert.deepEqual(k.map((c) => [c.id, c.label]), [["frame", "Cadrage"], ["build", "Construction"], ["ship", "Livraison"]]);
  assert.deepEqual(k.map((c) => c.steps.map((s) => s.id)), [["framing", "awaiting-verdict"], ["go-sent", "building"], ["validation", "delivering", "delivered", "closed"]]);
  assert.deepEqual(k[1]!.steps.map((s) => s.label), ["Go transmis", "Construction"]);
});

test("kanbanOf : l'ordre d'une colonne est celui de sa liste, pas celui des étapes ; une étape inconnue est ignorée", () => {
  const swapped: BoardFlow = { ...FLOW, columns: [{ id: "frame", label: "Cadrage", steps: ["awaiting-verdict", "nope", "framing"] }] };
  assert.deepEqual(kanbanOf(swapped)[0]!.steps.map((s) => s.id), ["awaiting-verdict", "framing"]);
});

test("kanbanOf : chaque étape porte optional, ses conditions d'entrée et de sortie", () => {
  const steps = kanbanOf(FLOW).flatMap((c) => c.steps);
  assert.deepEqual(steps.filter((s) => s.optional).map((s) => s.id), ["go-sent", "validation"]);
  const awaiting = steps.find((s) => s.id === "awaiting-verdict")!;
  assert.equal(awaiting.optional, false);
  assert.deepEqual(awaiting.enters, [{ from: "framing", when: "Le cadrage est écrit." }]);
  assert.deepEqual(awaiting.exits, [
    { to: "go-sent", verdict: "go", when: "Le Directeur donne le Go." },
    { to: "framing", verdict: "reframe", when: "Le Directeur demande d'ajuster." },
    { to: "closed", verdict: "close", when: "Le Directeur rejette la carte." },
  ]);
  assert.deepEqual(steps.find((s) => s.id === "delivered")!.exits, []);
});

test("workflowOf : path = les étapes obligatoires dans l'ordre, la ligne principale", () => {
  const w = workflowOf(FLOW);
  assert.deepEqual(w.path.map((s) => s.id), ["framing", "awaiting-verdict", "building", "delivering", "delivered", "closed"]);
  assert.deepEqual(w.path.map((s) => s.label), ["Cadrage", "Attente du verdict", "Construction", "En livraison", "Livrée", "Fermée"]);
});

test("workflowOf : asides = les étapes optionnelles, chacune ancrée à l'étape obligatoire d'où elle part", () => {
  const w = workflowOf(FLOW);
  // go-sent naît du verdict (Go) ; validation naît de la construction. L'ancre est la première entrée qui vient de la ligne principale.
  assert.deepEqual(w.asides.map((a) => [a.step.id, a.anchor]), [["go-sent", "awaiting-verdict"], ["validation", "building"]]);
  assert.equal(w.asides[1]!.step.label, "À valider");
});

test("workflowOf : une étape optionnelle qui n'entre que d'une autre optionnelle est ancrée à l'étape obligatoire qui la précède ; sans précédente, null", () => {
  const chain: BoardFlow = { ...FLOW, steps: FLOW.steps.map((s) => (s.id === "validation" ? { ...s, enters: [{ from: "go-sent", when: "x" }] } : s)) };
  assert.equal(workflowOf(chain).asides[1]!.anchor, "building");
  const first: BoardFlow = { ...FLOW, steps: FLOW.steps.map((s) => (s.id === "framing" ? { ...s, optional: true, enters: [{ from: "start", when: "x" }] } : s)) };
  assert.equal(workflowOf(first).asides[0]!.anchor, null);
});

test("workflowOf : une arête par sortie, avec sa sorte (close = aside, le recadrage = back, une étape optionnelle = aside)", () => {
  const e = workflowOf(FLOW).edges;
  const k = (from: string, to: string) => e.find((x) => x.from === from && x.to === to)!.kind;
  assert.deepEqual(e.map((x) => `${x.from}>${x.to}`), [
    "framing>awaiting-verdict", "framing>closed",
    "awaiting-verdict>go-sent", "awaiting-verdict>framing", "awaiting-verdict>closed",
    "go-sent>building", "go-sent>delivering", "go-sent>closed",
    "building>go-sent", "building>validation", "building>delivering", "building>closed",
    "validation>delivering", "validation>go-sent", "validation>closed",
    "delivering>delivered", "delivering>closed",
  ]);
  assert.equal(k("framing", "awaiting-verdict"), "forward");
  assert.equal(k("building", "delivering"), "forward");
  assert.equal(k("delivering", "delivered"), "forward");
  assert.equal(k("awaiting-verdict", "framing"), "back");   // la boucle de recadrage
  assert.equal(k("validation", "go-sent"), "back");         // le refus de la validation renvoie à la session
  for (const [from, to] of [["framing", "closed"], ["awaiting-verdict", "closed"], ["go-sent", "closed"], ["building", "closed"], ["validation", "closed"], ["delivering", "closed"]] as const) assert.equal(k(from, to), "aside");
  assert.equal(k("awaiting-verdict", "go-sent"), "aside");  // vers une étape optionnelle
  assert.equal(k("go-sent", "building"), "aside");          // depuis une étape optionnelle
  assert.equal(k("validation", "delivering"), "aside");
});

test("workflowOf : une arête garde sa condition et son verdict (null quand c'est le moteur)", () => {
  const e = workflowOf(FLOW).edges;
  assert.deepEqual(e[0], { from: "framing", to: "awaiting-verdict", when: "Le cadrage est écrit.", verdict: null, kind: "forward" });
  assert.deepEqual(e[3], { from: "awaiting-verdict", to: "framing", when: "Le Directeur demande d'ajuster.", verdict: "reframe", kind: "back" });
});

test("workflowOf : sans étape, un modèle vide", () => {
  const empty: BoardFlow = { kind: "self", mode: "orchestrated", columns: [], steps: [] };
  assert.deepEqual(workflowOf(empty), { path: [], asides: [], edges: [] });
  assert.deepEqual(kanbanOf(empty), []);
});

test("conditionsOf : « Entre quand … » et « Sort vers X quand … », le verdict nommé Go, Ajuster, Rejeter", () => {
  const awaiting = FLOW.steps.find((s) => s.id === "awaiting-verdict")!;
  assert.deepEqual(conditionsOf(awaiting), {
    enters: ["Entre quand le cadrage est écrit."],
    exits: [
      "Sort vers Go transmis (Go) quand le Directeur donne le Go.",
      "Sort vers Cadrage (Ajuster) quand le Directeur demande d'ajuster.",
      "Sort vers Fermée (Rejeter) quand le Directeur rejette la carte.",
    ],
  });
});

test("conditionsOf : sans verdict, le moteur ; une majuscule de nom propre reste ; sans condition, des listes vides", () => {
  const framing = FLOW.steps.find((s) => s.id === "framing")!;
  assert.deepEqual(conditionsOf(framing).enters, ["Entre quand une idée est déposée, AIOps la cadre.", "Entre quand le Directeur demande d'ajuster, AIOps recadre."]);
  assert.equal(conditionsOf(framing).exits[0], "Sort vers Attente du verdict quand le cadrage est écrit.");
  const delivering = FLOW.steps.find((s) => s.id === "delivering")!;
  assert.equal(conditionsOf(delivering).exits[0], "Sort vers Livrée quand bin/land fusionne la branche dans main.");
  assert.deepEqual(conditionsOf(FLOW.steps.find((s) => s.id === "delivered")!).exits, []);
  const proper = { ...delivering, enters: [{ from: "x", when: "AIOps relance." }, { from: "y", when: "L'orchestrateur finit." }] };
  assert.deepEqual(conditionsOf(proper).enters, ["Entre quand AIOps relance.", "Entre quand l'orchestrateur finit."]);
});

test("conditionsOf : l'étiquette de la destination vient de labelOf quand on la donne, sinon du libellé connu de l'étape, sinon de l'identifiant", () => {
  const step = { ...FLOW.steps[0]!, exits: [{ to: "building", when: "Ça avance." }, { to: "mystery", when: "Autre." }] };
  assert.deepEqual(conditionsOf(step).exits, ["Sort vers Construction quand ça avance.", "Sort vers mystery quand autre."]);
  assert.equal(conditionsOf(step, (id) => id.toUpperCase()).exits[0], "Sort vers BUILDING quand ça avance.");
});

test("labels : L.boardDef porte le titre de la feuille, les onglets, la bascule, les mots des étapes et l'état vide", () => {
  const d = L.boardDef;
  assert.equal(d.title, "Définition du board");
  assert.deepEqual(d.tabs, { steps: "Étapes", files: "Fichiers" });
  assert.deepEqual(d.view, { kanban: "Kanban", workflow: "Workflow" });
  assert.equal(d.optional, "Optionnelle");
  assert.equal(d.enters, "Entre quand");
  assert.equal(d.exits, "Sort quand");
  assert.deepEqual(d.verdicts, { go: "Go", reframe: "Ajuster", close: "Rejeter" });
  assert.ok(d.empty.length > 0);
});
