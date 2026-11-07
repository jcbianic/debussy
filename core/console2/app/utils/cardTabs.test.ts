import { test } from "node:test";
import assert from "node:assert/strict";
import { CARD_GROUPS, type CardTabGroup, defaultTabFor, designTabs, groupOpen, groupSummary, keyTarget, marksOf, navTabs, resolveTab, stripScrollLeft, tabAvailable, type TabFacts, tabTitle, toggleLocked, unitFor, visibleGroups } from "./cardTabs.ts";
import { L } from "./labels.ts";
import { cardMode } from "./cardMode.ts";
import type { ExchangeAskView, ExchangesView, ExchangeView } from "@contract";
import { awaitsYou, rowsOf } from "./exchanges.ts";

const ids = (gs: readonly { tabs: readonly { id: string }[] }[]) => gs.map((g) => g.tabs.map((t) => t.id));

test("les groupes de la carte : quatre, aucun d'un seul onglet, Échanges en tête de Cadrage", () => {
  assert.deepEqual(ids(CARD_GROUPS), [
    ["echanges", "cadrage", "pistes", "questions", "prototype", "conception"],
    ["diff", "tests", "ecrans", "metriques"],
    ["livraison", "livrables", "postmortem"],
    ["dag", "sessions", "orchestration", "journal"],
  ]);
  assert.deepEqual(CARD_GROUPS.map((g) => g.name), ["Cadrage", "Revue", "Livraison", "Observabilité"]);
  assert.ok(CARD_GROUPS.every((g) => g.tabs.length > 1));
  assert.equal(CARD_GROUPS[0]!.tabs[0]!.label, L.card.tabs.echanges);
  assert.equal(L.card.groups.review, "Revue");
});

test("visibleGroups : ne garde que les onglets que la donnée justifie, et retire les groupes vides", () => {
  const only = new Set(["cadrage", "tests", "journal"]);
  const gs = visibleGroups((id) => only.has(id));
  assert.deepEqual(ids(gs), [["cadrage"], ["tests"], ["journal"]]);
  assert.deepEqual(gs.map((g) => g.name), ["Cadrage", "Revue", "Observabilité"]);
  assert.deepEqual(visibleGroups(() => false), []);
  assert.equal(visibleGroups(() => true).length, 4);
});

test("defaultTabFor : le premier onglet de la liste de préférence de l'étape qui existe, sinon sessions puis cadrage", () => {
  assert.equal(defaultTabFor("framing", ["cadrage", "tests"]), "cadrage");
  assert.equal(defaultTabFor("framing", ["echanges", "cadrage"]), "cadrage");
  assert.equal(defaultTabFor("awaiting-verdict", ["cadrage", "questions"]), "cadrage");
  assert.equal(defaultTabFor("awaiting-verdict", ["echanges", "questions", "cadrage"]), "cadrage");
  assert.equal(defaultTabFor("building", ["cadrage", "journal", "livraison"]), "livraison");
  assert.equal(defaultTabFor("review", ["tests", "sessions", "diff"]), "diff");
  assert.equal(defaultTabFor("delivered", ["livraison", "tests", "postmortem"]), "postmortem");
  assert.equal(defaultTabFor("validation", ["cadrage", "metriques", "tests"]), "tests");
  // étape inconnue : « sessions » si elle existe ; rien de préféré n'existe : « cadrage ».
  assert.equal(defaultTabFor("inconnue", ["cadrage", "sessions"]), "sessions");
  assert.equal(defaultTabFor("review", ["cadrage", "journal"]), "cadrage");
  assert.equal(defaultTabFor("closed", []), "cadrage");
});

test("defaultTabFor : une livraison arrêtée s'ouvre sur Livraison, si l'onglet existe", () => {
  assert.equal(defaultTabFor("review", ["diff", "livraison"], { stopped: true }), "livraison");
  assert.equal(defaultTabFor("review", ["diff"], { stopped: true }), "diff");
  assert.equal(defaultTabFor("review", ["diff", "livraison"], { stopped: false }), "diff");
  assert.equal(defaultTabFor("review", ["diff", "livraison"]), "diff");
});

test("resolveTab : ?vue= valide, alias preuves → tests, inconnu ou masqué → repli", () => {
  const vis = ["cadrage", "tests", "journal"];
  assert.equal(resolveTab("journal", vis, "cadrage"), "journal");
  assert.equal(resolveTab("preuves", vis, "cadrage"), "tests");
  assert.equal(resolveTab("preuves", ["cadrage"], "cadrage"), "cadrage");
  assert.equal(resolveTab("nimporte", vis, "journal"), "journal");
  assert.equal(resolveTab("diff", vis, "journal"), "journal");
  assert.equal(resolveTab("", vis, "tests"), "tests");
});

const all = () => visibleGroups(() => true);
const obs = () => all()[3]!;

// Le mécanisme de repli reste générique : un groupe synthétique `collapsible` (aucun groupe de la carte n'en use aujourd'hui).
const col = { name: "x", collapsible: true, tabs: [{ id: "a" }, { id: "b" }] };

test("Observabilité n'est pas repliable : ses quatre onglets sont toujours listés, sans clic", () => {
  assert.equal("collapsible" in CARD_GROUPS[3], false);
  assert.equal(groupOpen(obs(), "cadrage", false), true);
  assert.equal(groupOpen(obs(), "cadrage", true), true);
  assert.equal(groupOpen(obs(), "journal", false), true);
  assert.equal(toggleLocked(obs(), "dag"), false);
  assert.ok(CARD_GROUPS.every((g) => !("collapsible" in g)));
});

test("groupOpen : un groupe repliable est replié par défaut, ouvert si l'onglet actif y est ou après un clic, les autres toujours ouverts", () => {
  assert.equal(groupOpen(col, "z", false), false);
  assert.equal(groupOpen(col, "a", false), true);
  assert.equal(groupOpen(col, "b", false), true);
  assert.equal(groupOpen(col, "z", true), true);
  assert.equal(groupOpen(col, "a", true), true);
  for (const g of all()) {
    assert.equal(groupOpen(g, "journal", false), true);
    assert.equal(groupOpen(g, g.tabs[0]!.id, false), true);
  }
});

test("navTabs : tous les onglets sont joignables au clavier, Observabilité en dernier ; ceux d'un groupe repliable replié n'y sont pas", () => {
  assert.deepEqual(navTabs(all(), "cadrage", false), ["echanges", "cadrage", "pistes", "questions", "prototype", "conception", "diff", "tests", "ecrans", "metriques", "livraison", "livrables", "postmortem", "dag", "sessions", "orchestration", "journal"]);
  assert.deepEqual(navTabs(all(), "cadrage", false).slice(-4), ["dag", "sessions", "orchestration", "journal"]);
  const gs = [...all().slice(0, 1), col as unknown as CardTabGroup];
  assert.deepEqual(navTabs(gs, "cadrage", false).slice(-2), ["prototype", "conception"]);
  assert.deepEqual(navTabs(gs, "cadrage", true).slice(-2), ["a", "b"]);
  assert.deepEqual(navTabs(gs, "a", false).slice(-2), ["a", "b"]);
  assert.deepEqual(navTabs([], "cadrage", false), []);
});

test("keyTarget : flèches avec bouclage, Début, Fin, autre touche rien", () => {
  assert.equal(keyTarget("ArrowDown", 1, 4), 2);
  assert.equal(keyTarget("ArrowRight", 3, 4), 0);
  assert.equal(keyTarget("ArrowUp", 2, 4), 1);
  assert.equal(keyTarget("ArrowLeft", 0, 4), 3);
  assert.equal(keyTarget("Home", 2, 4), 0);
  assert.equal(keyTarget("End", 1, 4), 3);
  assert.equal(keyTarget("Tab", 1, 4), undefined);
  assert.equal(keyTarget("a", 1, 4), undefined);
  assert.equal(keyTarget("toString", 1, 4), undefined);
});

test("groupSummary : « 1 vue » ou « N vues »", () => {
  assert.equal(groupSummary(1), "1 vue");
  assert.equal(groupSummary(2), "2 vues");
  assert.equal(groupSummary(4), "4 vues");
});

test("marksOf : brouillon, anneau, échec, point, alerte, dans cet ordre, chacun avec son texte", () => {
  const all = marksOf({ draft: 2, running: true, dot: "à traiter", warn: "captures périmées" });
  assert.deepEqual(all, [
    { kind: "draft", label: "2 brouillons de commentaire" },
    { kind: "ring", label: "en cours" },
    { kind: "dot", label: "à traiter" },
    { kind: "warn", label: "captures périmées" },
  ]);
  assert.deepEqual(marksOf({ draft: 1 }), [{ kind: "draft", label: "1 brouillon de commentaire" }]);
  assert.deepEqual(marksOf({ fail: true, dot: "piste à choisir" }), [{ kind: "fail", label: "dernier run en échec" }, { kind: "dot", label: "piste à choisir" }]);
});

test("marksOf : l'anneau (en cours) l'emporte sur l'échec ; rien à signaler, rien", () => {
  assert.deepEqual(marksOf({ running: true, fail: true }).map((m) => m.kind), ["ring"]);
  assert.deepEqual(marksOf({}), []);
  assert.deepEqual(marksOf({ draft: 0, running: false, fail: false }), []);
  assert.deepEqual(marksOf({ countWarn: true }), []);
});

test("tabTitle : libellé, nombre et unité, puis les marques", () => {
  assert.equal(tabTitle("Tests", 7, "runs", marksOf({ running: true })), "Tests · 7 runs · en cours");
  assert.equal(tabTitle("Tests", 7, "runs", marksOf({ fail: true })), "Tests · 7 runs · dernier run en échec");
  assert.equal(tabTitle("Diff", 12, "fichiers", marksOf({ draft: 2 })), "Diff · 12 fichiers · 2 brouillons de commentaire");
  assert.equal(tabTitle("Écrans", "5", "captures", []), "Écrans · 5 captures");
});

test("tabTitle : sans nombre, le libellé nu ; sans nombre mais avec une marque, la marque suit", () => {
  assert.equal(tabTitle("Cadrage", undefined, "", []), "Cadrage");
  assert.equal(tabTitle("Cadrage", 0, "fichiers", []), "Cadrage");
  assert.equal(tabTitle("Pistes", 0, "pistes", marksOf({ dot: "piste à choisir" })), "Pistes · piste à choisir");
});

test("unitFor : le mot du nombre de chaque onglet qui en affiche un, au singulier pour 1", () => {
  assert.equal(unitFor("tests", 7), "runs");
  assert.equal(unitFor("tests", 1), "run");
  assert.equal(unitFor("metriques", 2), "métriques hors seuil");
  assert.equal(unitFor("metriques", "1"), "métrique hors seuil");
  for (const id of ["echanges", "questions", "pistes", "prototype", "conception", "diff", "tests", "ecrans", "metriques", "sessions", "livraison", "livrables", "journal"] as const) {
    assert.ok(unitFor(id, 2) && unitFor(id, 2) === unitFor(id, 2).toLowerCase(), id);
  }
  assert.equal(unitFor("cadrage", 3), "");
});

test("stripScrollLeft : la bande ne bouge pas si l'onglet y tient, sinon on le ramène au plus près, marge comprise", () => {
  // bande de 300 px défilée de 100 ; marge 16 : la zone sûre va de 116 à 384
  assert.equal(stripScrollLeft(100, 300, 150, 80, 16), 100);   // dedans
  assert.equal(stripScrollLeft(100, 300, 110, 80, 16), 94);    // dépasse à gauche : son bord gauche à 16 du bord
  assert.equal(stripScrollLeft(100, 300, 350, 80, 16), 146);   // dépasse à droite : son bord droit à 16 du bord
  assert.equal(stripScrollLeft(100, 300, 0, 80, 16), 0);       // jamais négatif
  assert.equal(stripScrollLeft(0, 300, 40, 400, 16), 24);      // plus large que la bande : son début d'abord
});

test("toggleLocked : l'en-tête d'un groupe repliable est inerte tant que l'onglet actif est dedans (le groupe reste ouvert quoi qu'on demande)", () => {
  assert.equal(toggleLocked(col, "a"), true);
  assert.equal(toggleLocked(col, "b"), true);
  assert.equal(toggleLocked(col, "z"), false);
  assert.equal(toggleLocked(CARD_GROUPS[0], "echanges"), false);   // groupe non repliable : jamais verrouillé
  assert.equal(toggleLocked(CARD_GROUPS[1], "diff"), false);
});

test("Conception : un onglet de Cadrage, après Prototype (Prototype reste)", () => {
  const cadrage = CARD_GROUPS[0].tabs.map((t) => t.id);
  assert.equal(cadrage.indexOf("conception"), cadrage.indexOf("prototype") + 1);
  assert.equal(CARD_GROUPS[0].tabs.find((t) => t.id === "conception")!.label, "Conception");
  const gs = visibleGroups((id) => id === "prototype" || id === "conception");
  assert.deepEqual(ids(gs), [["prototype", "conception"]]);
});

// Un journal orchestré : une question de conception (ouverte ou répondue) et, au choix, un cadrage ou une question ordinaire.
const T = "2026-11-05-x1";
const base = { awaiting: true, validating: false, ready: false, openQuestions: [] };
const ask = (id: string, status: "open" | "answered", topic?: "conception"): ExchangeAskView => ({ id, text: `Question ${id} ?`, options: [{ id: "a", label: "A" }], validate: false, status, ...(topic ? { topic } : {}) });
const e = (n: number, kind: ExchangeView["kind"], rest: Partial<ExchangeView> = {}): ExchangeView => ({ id: `t:${n}`, at: `2026-11-05T10:0${n}:00+01:00`, from: "orchestrator", kind, ...rest });
const designOnly = (status: "open" | "answered"): ExchangesView => ({ ...base, awaiting: status === "open", entries: [e(0, "ask", { ask: ask("c1", status, "conception") })] });
const withFrame: ExchangesView = { ...base, entries: [e(0, "ask", { ask: ask("c1", "open", "conception") }), e(1, "frame", { title: "Cadrage", asks: [ask("f1", "open")] })] };

test("designTabs : une question de conception ouverte donne l'onglet, le nombre 1 et le point « à toi », sans allumer Échanges", () => {
  const t = designTabs(designOnly("open"), T);
  assert.equal(t.present, true);
  assert.equal(t.open, true);
  assert.equal(t.conception.count, 1);
  assert.deepEqual(marksOf(t.conception.state), [{ kind: "dot", label: "à toi" }]);
  assert.equal(unitFor("conception", t.conception.count), "question ouverte");
  assert.deepEqual(marksOf(t.echanges), []);   // l'attente de la seule conception n'est pas celle d'Échanges
});

test("designTabs : une conception répondue garde l'onglet (historique) sans nombre ni point ; sans conception, pas d'onglet", () => {
  const t = designTabs(designOnly("answered"), T);
  assert.equal(t.present, true);
  assert.equal(t.open, false);
  assert.equal(t.conception.count, 0);
  assert.deepEqual(marksOf(t.conception.state), []);
  for (const x of [undefined, { ...base, entries: [e(0, "ask", { ask: ask("q", "open") })] } as ExchangesView]) {
    const n = designTabs(x, T);
    assert.equal(n.present, false);
    assert.equal(n.conception.count, 0);
  }
});

test("designTabs : un cadrage ou une question ordinaire à trancher allume Échanges, la conception ouverte allume son propre point", () => {
  const t = designTabs(withFrame, T);
  assert.deepEqual(marksOf(t.echanges).map((m) => m.kind), ["dot"]);
  assert.equal(t.conception.count, 1);
  assert.equal(marksOf(t.conception.state).length, 1);
  assert.deepEqual(marksOf(designTabs({ ...base, entries: [e(0, "ask", { ask: ask("q", "open") })] }, T).echanges).map((m) => m.kind), ["dot"]);
});

test("defaultTabFor : tant qu'une question de conception est ouverte, Conception s'ouvre en premier, avant la préférence de l'étape", () => {
  assert.equal(defaultTabFor("building", ["echanges", "conception", "dag"], { design: true }), "conception");
  assert.equal(defaultTabFor("framing", ["echanges", "cadrage", "conception"], { design: true }), "conception");
  assert.equal(defaultTabFor("building", ["echanges", "conception", "questions"], { design: true, questions: true }), "conception");
  assert.equal(defaultTabFor("building", ["echanges", "conception", "dag"], { design: false }), "echanges");
  assert.equal(defaultTabFor("building", ["echanges", "conception", "dag"]), "echanges");
  // l'onglet absent : la préférence de l'étape reprend ; une livraison arrêtée garde la main.
  assert.equal(defaultTabFor("building", ["echanges", "dag"], { design: true }), "echanges");
  assert.equal(defaultTabFor("building", ["conception", "livraison"], { design: true, stopped: true }), "livraison");
});

test("defaultTabFor : tant qu'une question est ouverte, Questions s'ouvre en premier", () => {
  assert.equal(defaultTabFor("framing", ["echanges", "cadrage", "questions"], { questions: true }), "questions");
  assert.equal(defaultTabFor("building", ["echanges", "questions", "dag"], { questions: true }), "questions");
  assert.equal(defaultTabFor("framing", ["echanges", "cadrage"], { questions: true }), "cadrage");
  assert.equal(defaultTabFor("review", ["diff", "questions", "livraison"], { questions: true, stopped: true }), "livraison");
  assert.equal(defaultTabFor("building", ["echanges", "questions", "dag"], { questions: false }), "echanges");
});

test("defaultTabFor : à l'étape Validation, l'onglet de preuve disponible (Écrans, sinon Tests) s'ouvre avant la préférence de l'étape", () => {
  assert.equal(defaultTabFor("validation", ["echanges", "ecrans", "tests"], { proofs: "ecrans" }), "ecrans");
  assert.equal(defaultTabFor("validation", ["echanges", "ecrans", "tests"], { proofs: "tests" }), "tests");
  assert.equal(defaultTabFor("validation", ["echanges", "ecrans", "tests"], {}), "echanges");
  assert.equal(defaultTabFor("validation", ["echanges", "diff"], { proofs: "ecrans" }), "echanges");
  assert.equal(defaultTabFor("review", ["diff", "tests", "ecrans"], { proofs: "ecrans" }), "diff");
  assert.equal(defaultTabFor("building", ["echanges", "ecrans"], { proofs: "ecrans" }), "echanges");
  // une question ouverte, une conception ouverte et une livraison arrêtée gardent la main.
  assert.equal(defaultTabFor("validation", ["echanges", "questions", "ecrans"], { proofs: "ecrans", questions: true }), "questions");
  assert.equal(defaultTabFor("validation", ["conception", "ecrans"], { proofs: "ecrans", design: true }), "conception");
  assert.equal(defaultTabFor("validation", ["ecrans", "livraison"], { proofs: "ecrans", stopped: true }), "livraison");
});

test("l'attente de la seule conception n'allume pas Échanges (awaitsYou), mais une attente sans conception le fait", () => {
  const x = designOnly("open");
  assert.equal(awaitsYou(x, rowsOf(x, T)), false);
  const blocked: ExchangesView = { ...base, entries: [e(0, "blocked", { from: "engine", text: "bloqué" })] };
  assert.deepEqual(marksOf(designTabs(blocked, T).echanges).map((m) => m.kind), ["dot"]);
});

// ─── tabAvailable : quels onglets existent, selon ce que la démo ou le cœur sert ───
const facts = (over: Partial<TabFacts> = {}): TabFacts => ({
  mode: cardMode(false), has: () => false, can: { message: false, ask: false }, exchanges: false, design: false,
  pistes: false, questions: 0, diff: false, metrics: false, postmortem: false, delivery: false,
  runs: 0, thread: false, journal: 0, coreJournal: false, graphNodes: 0, proto: 0, deliverables: 0, ...over,
});
const has = (...on: string[]) => (f: string) => on.includes(f);

test("tabAvailable : Cadrage existe toujours", () => {
  assert.equal(tabAvailable("cadrage", facts()), true);
});

test("tabAvailable : sur un vrai cœur, un onglet n'existe que si le cœur a produit sa section", () => {
  const f = facts({ has: has("card-diff", "card-metrics", "card-questions", "card-pistes", "card-postmortem") });
  for (const id of ["diff", "metriques", "questions", "pistes", "postmortem"] as const) assert.equal(tabAvailable(id, f), false, id);
  const served = facts({ ...f, diff: true, metrics: true, questions: 1, pistes: true, postmortem: true });
  for (const id of ["diff", "metriques", "questions", "pistes", "postmortem"] as const) assert.equal(tabAvailable(id, served), true, id);
});

test("tabAvailable : en démo, l'onglet existe dès que la fonctionnalité est servie", () => {
  const f = facts({ mode: cardMode(true), has: has("card-diff", "card-postmortem", "card-thread") });
  assert.deepEqual([tabAvailable("diff", f), tabAvailable("postmortem", f), tabAvailable("orchestration", f)], [true, true, true]);
  assert.equal(tabAvailable("metriques", f), false);
});

test("tabAvailable : Échanges, DAG et Conception ne sont que pour une carte orchestrée ; l'Orchestration la quitte", () => {
  const plain = facts({ has: has("card-exchanges"), can: { message: true, ask: false } });
  assert.deepEqual(["echanges", "dag", "conception"].map((id) => tabAvailable(id as never, plain)), [false, false, false]);
  assert.equal(tabAvailable("orchestration", plain), true);
  const orch = facts({ has: has("card-exchanges"), exchanges: true, design: true, can: { message: true, ask: true } });
  assert.deepEqual(["echanges", "dag", "conception"].map((id) => tabAvailable(id as never, orch)), [true, true, true]);
  assert.equal(tabAvailable("orchestration", orch), false);
  assert.equal(tabAvailable("conception", { ...orch, design: false }), false);
});

test("tabAvailable : le fil de la tâche existe après un message, ou si le cœur permet d'écrire ou de demander", () => {
  assert.equal(tabAvailable("orchestration", facts()), false);
  assert.equal(tabAvailable("orchestration", facts({ thread: true })), true);
  assert.equal(tabAvailable("orchestration", facts({ can: { message: false, ask: true } })), true);
});

test("tabAvailable : prototype et livrables jamais simulés ; Tests dès un run ou la fonctionnalité ; Journal, Sessions, Livraison sur leurs données", () => {
  assert.equal(tabAvailable("prototype", facts({ mode: cardMode(true), has: has("card-proto") })), false);
  assert.equal(tabAvailable("prototype", facts({ has: has("card-proto"), proto: 2 })), true);
  assert.equal(tabAvailable("livrables", facts({ has: has("card-deliverables"), deliverables: 1 })), true);
  assert.equal(tabAvailable("livrables", facts({ deliverables: 1 })), false);
  assert.deepEqual([tabAvailable("tests", facts()), tabAvailable("tests", facts({ runs: 1 })), tabAvailable("tests", facts({ has: has("card-runs") }))], [false, true, true]);
  assert.deepEqual([tabAvailable("journal", facts()), tabAvailable("journal", facts({ journal: 1 })), tabAvailable("journal", facts({ coreJournal: true }))], [false, true, true]);
  assert.deepEqual([tabAvailable("sessions", facts()), tabAvailable("sessions", facts({ graphNodes: 3 })), tabAvailable("livraison", facts({ delivery: true })), tabAvailable("ecrans", facts({ has: has("card-visual") }))], [false, true, true, true]);
});
