import { test } from "node:test";
import assert from "node:assert/strict";
import { CARD_GROUPS, defaultTabFor, groupOpen, groupSummary, keyTarget, navTabs, resolveTab, visibleGroups } from "./cardTabs.ts";
import { L } from "./labels.ts";

const ids = (gs: readonly { tabs: readonly { id: string }[] }[]) => gs.map((g) => g.tabs.map((t) => t.id));

test("les groupes de la carte : quatre, aucun d'un seul onglet, Échanges en tête de Cadrage", () => {
  assert.deepEqual(ids(CARD_GROUPS), [
    ["echanges", "cadrage", "pistes", "questions", "prototype"],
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
  assert.equal(defaultTabFor("framing", ["echanges", "cadrage"]), "echanges");
  assert.equal(defaultTabFor("awaiting-verdict", ["cadrage", "questions"]), "questions");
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

test("groupOpen : Observabilité est repliée par défaut, ouverte si l'onglet actif y est ou après un clic, les autres toujours ouvertes", () => {
  assert.equal(groupOpen(obs(), "cadrage", false), false);
  assert.equal(groupOpen(obs(), "journal", false), true);
  assert.equal(groupOpen(obs(), "dag", false), true);
  assert.equal(groupOpen(obs(), "cadrage", true), true);
  assert.equal(groupOpen(obs(), "journal", true), true);
  for (const g of all().slice(0, 3)) {
    assert.equal(groupOpen(g, "journal", false), true);
    assert.equal(groupOpen(g, g.tabs[0]!.id, false), true);
  }
});

test("navTabs : les onglets joignables au clavier, sans ceux d'un groupe replié", () => {
  assert.deepEqual(navTabs(all(), "cadrage", false), ["echanges", "cadrage", "pistes", "questions", "prototype", "diff", "tests", "ecrans", "metriques", "livraison", "livrables", "postmortem"]);
  assert.deepEqual(navTabs(all(), "cadrage", true).slice(-4), ["dag", "sessions", "orchestration", "journal"]);
  assert.deepEqual(navTabs(all(), "sessions", false).slice(-4), ["dag", "sessions", "orchestration", "journal"]);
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
