import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsArtifacts from "./SettingsArtifacts.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const artifact = (id: string, index: number, more = {}) => ({ id, label: id.toUpperCase(), group: "", form: "", optional: false, interactive: "never", recipe: "", skill: "", axes: {}, default: {}, description: "", index, gates: [], ...more });
const type = (id: string, more = {}) => ({ id, label: id.toUpperCase(), birth: "", handler: null, states: ["idea", "build"], artifacts: [], decisions: [], journal: [], ...more });
const LONG = "Un artefact qui dit ce qu'il contient. ".repeat(4);
// The served order is not the file's: `shots` is declared first (index 0) and served last, so a place read by position would be wrong.
const g = (by: string, state: string, label: string, more = {}) => ({ by, state, label, decision: "", decision_label: "", ...more });
const FEATURE = type("feature", {
  label: "Fonctionnalité",
  artifacts: [artifact("spec", 1, { label: "Spécification", group: "Cadrage", description: LONG, gates: [g("deposit", "idea", "Idée"), g("verdict", "build", "Réalisation", { decision: "cadrage", decision_label: "Verdict de cadrage" })] }), artifact("plan", 2, { group: "Cadrage", description: "Court." }), artifact("demo", 3, { gates: [g("demand", "build", "Réalisation")], form: "server", recipe: "console", optional: true, interactive: "optional" }), artifact("shots", 0, { form: "captures", axes: { device: ["desktop", "phone"] }, interactive: "always" })],
});
const BUG = type("bug", { states: ["idea"] });
const board = { artifacts_first: [], states: [{ id: "idea", label: "Idée" }, { id: "build", label: "Réalisation" }], types: [FEATURE, BUG] };
const PLACES = { "types[0].artifacts[0]": 20, "types[0].artifacts[1]": 26, "types[0].artifacts[2]": 31, "types[0].artifacts[3]": 40 };
const mounted = (props = {}) => mount(SettingsArtifacts, { board, places: PLACES, linked: true, ...props });

test("533:C9 a tab a type in the file's order with its count, the first chosen, and its path under the tabs", async () => {
  const { findAll, find } = await mounted();
  assert.deepEqual(findAll(".segmented button").map(text), ["Fonctionnalité4", "BUG0"]);
  assert.equal(findAll(".segmented button")[0]!.getAttribute("aria-pressed"), "true");
  assert.equal(text(find("[data-test=board-artifacts-feature] [data-test=board-artifacts-path]")!), "Idée → Réalisation");
  assert.match(text(find("[data-test=board-artifacts-feature] [data-test=board-artifacts-counts]")!), /4 artefacts · 2 sans description/);
});

test("533:C9 the tab is the v-model's: a type it names is chosen, and a click on another says so", async () => {
  const { findAll, emitted } = await mounted({ tab: "bug" });
  assert.equal(findAll(".segmented button")[1]!.getAttribute("aria-pressed"), "true");
  (findAll(".segmented button")[0] as HTMLElement).click();
  assert.deepEqual(emitted["update:tab"], [["feature"]]);
});

test("533:C9 every tab is drawn: the others are hidden until found, and finding one chooses it", async () => {
  const { find, emitted } = await mounted();
  assert.equal(find("[data-test=board-artifacts-feature]")!.getAttribute("hidden"), null);
  const other = find("[data-test=board-artifacts-bug]")!;
  assert.equal(other.getAttribute("hidden"), "until-found");
  other.dispatchEvent(new Event("beforematch"));
  assert.deepEqual(emitted["update:tab"], [["bug"]]);
});

test("533:C9 the rows are grouped by group in the served order, the ungrouped artifacts under « Autres artefacts »", async () => {
  const { find, findAll } = await mounted();
  const body = find("[data-test=board-artifacts-feature]")!;
  assert.deepEqual([...body.querySelectorAll("tr")].slice(1).map((r) => r.getAttribute("data-test") ?? text(r)), ["Cadrage", "board-artifact-feature-spec", "board-artifact-feature-plan", "Autres artefacts", "board-artifact-feature-demo", "board-artifact-feature-shots"]);
  assert.equal(findAll("[data-key='types.artifacts.group']").length, 2);
});

const headings = async (artifacts: ReturnType<typeof artifact>[]) => {
  const { find } = await mounted({ board: { ...board, types: [type("feature", { artifacts })] } });
  return [...find("[data-test=board-artifacts-feature]")!.querySelectorAll("[data-key='types.artifacts.group']")].map(text);
};

test("533:C9 650:C11 the group with no name is titled beside a named one, never alone", async () => {
  assert.deepEqual(await headings([artifact("spec", 0, { group: "Cadrage" }), artifact("demo", 1)]), ["Cadrage", "Autres artefacts"]);
  assert.deepEqual(await headings([artifact("demo", 0), artifact("plan", 1)]), []);
});

test("533:C9 a long description has its button, a missing one is said", async () => {
  const { find } = await mounted();
  assert.ok(find("[data-test=board-artifact-feature-spec] [data-test=board-description-toggle]"));
  assert.equal(find("[data-test=board-artifact-feature-plan] [data-test=board-description-toggle]"), null);
  assert.match(text(find("[data-test=board-artifact-feature-demo] [data-key='types.artifacts.description']")!), /Aucune description : rien n'est dit à qui le dépose/);
});

test("533:C9 the line chip reads the artifact's rank in the file, not its position in the served table", async () => {
  const { findAll, emitted } = await mounted();
  const chips = findAll("[data-test=board-artifacts-feature] tbody tr[data-test]").map((r) => text(r.querySelector(".board-reveal")!));
  assert.deepEqual(chips, ["L26", "L31", "L40", "L20"]);
  (findAll("[data-test=board-artifact-feature-shots] [data-test=board-setting-reveal]")[0] as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[20]]);
});

test("533:C9 a type with no artifact says so", async () => {
  const { find } = await mounted();
  assert.match(text(find("[data-test=board-artifacts-bug] [data-test=board-artifacts-none]")!), /Aucun artefact déclaré/);
});

test("533:C9 the marks of the form: interactive only when it is not `never`", async () => {
  const { find } = await mounted();
  const marks = (id: string, key: string) => find(`[data-test=board-artifact-feature-${id}] [data-key='types.artifacts.${key}']`);
  assert.equal(marks("spec", "interactive"), null);
  assert.match(text(marks("shots", "interactive")!), /^interactif$/);
  assert.match(text(marks("demo", "interactive")!), /au choix/);
  assert.match(text(marks("demo", "form")!), /serveur/);
  assert.match(text(marks("shots", "form")!), /captures/);
  assert.match(text(marks("shots", "axes")!), /1 axe/);
  assert.match(text(marks("demo", "optional")!), /facultatif/);
  assert.match(text(marks("demo", "recipe")!), /console/);
});

test("533:C3 the requirement column: the marks in the path's order, a tone for Requis and the decision only, Sans exigence when nothing asks", async () => {
  const { find, findAll } = await mounted();
  const marks = (id: string) => findAll(`[data-test=board-artifact-feature-${id}] .board-marks .board-tag`);
  assert.deepEqual(marks("spec").map(text), ["Requis · Idée", "Verdict de cadrage · Réalisation"]);
  assert.deepEqual(marks("spec").map((m) => m.getAttribute("data-tone")), ["ok", "warn"]);
  assert.deepEqual(marks("demo").map(text), ["Facultatif", "Demandable · Réalisation"]);
  assert.deepEqual(marks("demo").map((m) => m.getAttribute("data-tone")), [null, null]);
  assert.deepEqual(marks("plan").map(text), ["Sans exigence"]);
  assert.equal(find("[data-test=board-artifact-feature-plan] .board-tag[data-mark=none]")!.getAttribute("data-tone"), null);
});

test("533:C4 the legend is on the page, not behind a hover, and defines Facultatif and Sans exigence", async () => {
  const { find } = await mounted();
  assert.match(text(find("[data-test=board-artifacts-legend]")!), /Facultatif : peut ne pas être déposé.*Sans exigence : rien ne l'exige ni ne le demande/);
});

const ranks = (first: { type: string; origin: "board" | "instance" }[]) => mounted({ board: { ...board, artifacts_first: first } });
const cell = (el: Element, id: string) => text(el.querySelector(`[data-test=board-artifact-feature-${id}] [data-key='artifacts.first']`)!);

test("556:C6 each artifact says its rank and its origin, the unranked '— · parcours'", async () => {
  const { find } = await ranks([{ type: "demo", origin: "board" }, { type: "spec", origin: "instance" }]);
  const body = find("[data-test=board-artifacts-feature]")!;
  assert.deepEqual(["demo", "spec", "plan", "shots"].map((id) => cell(body, id)), ["1 · board", "2 · instance", "— · parcours", "— · parcours"]);
});

test("556:C6 the rank counts the types of the tab: a ranked type it does not declare leaves no gap", async () => {
  const { find } = await ranks([{ type: "elsewhere", origin: "board" }, { type: "shots", origin: "board" }, { type: "plan", origin: "instance" }]);
  const body = find("[data-test=board-artifacts-feature]")!;
  assert.deepEqual(["shots", "plan"].map((id) => cell(body, id)), ["1 · board", "2 · instance"]);
});

test("556:C6 the section says what the rank does", async () => {
  const { find } = await mounted();
  assert.match(text(find("[data-test=board-artifacts-rank-legend]")!), /passent en tête/);
});
