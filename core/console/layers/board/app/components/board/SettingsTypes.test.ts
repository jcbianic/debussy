import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsTypes from "./SettingsTypes.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const artifact = (id: string, more = {}) => ({ id, label: id.toUpperCase(), group: "", form: "", optional: false, interactive: "", recipe: "", skill: "", axes: {}, default: {}, description: "", ...more });
const type = (id: string, more = {}) => ({ id, label: id.toUpperCase(), birth: "", handler: null, sources: { idea: [], build: ["idea"] }, artifacts: [], decisions: [], journal: [], ...more });
const FEATURE = type("feature", {
  label: "Fonctionnalité", handler: { function: "handler", agent: "ravel", agent_name: "Ravel" },
  artifacts: [artifact("spec", { label: "Spécification", group: "Cadrage" }), artifact("demo", { label: "Démo", form: "server", recipe: "console" }), artifact("shots", { label: "Captures", form: "captures", axes: { device: ["desktop", "phone"] } }), artifact("note", { label: "Note", optional: true, interactive: "optional" })],
  decisions: [{ id: "go", label: "Livrer ?", on: ["landing"], options: [{ id: "yes", label: "Livrer", green: true, note: false }, { id: "no", label: "Reprendre", green: false, note: false }] }],
  journal: [{ id: "question", label: "Question au Directeur", by: "session", answers: "" }],
});
const BUG = type("bug", { sources: { idea: [] } });
const board = { id: "b", states: [{ id: "idea" }, { id: "build" }, { id: "done" }], types: [FEATURE, BUG] };
const PLACES = { "types[0]": 16, "types[1]": 36 };
const mounted = (props = {}) => mount(SettingsTypes, { board, places: PLACES, linked: true, ...props });
const row = (find: (s: string) => Element | null, id: string) => find(`[data-test=board-type-${id}]`)!;

test("a row per type, in the file's order, with its label and its id", async () => {
  const { findAll, find } = await mounted();
  assert.deepEqual(findAll("tr[data-test^=board-type-]").map((r) => r.getAttribute("data-test")), ["board-type-feature", "board-type-bug"]);
  assert.match(text(find("[data-key='types.label']")!), /Fonctionnalité/);
  assert.equal(text(row(find, "feature").querySelector("[data-key='types.id']")!), "feature");
});

test("its path is the states it passes through over the board's, and its handler an agent that leads to its page", async () => {
  const { find } = await mounted();
  assert.match(text(row(find, "feature").querySelector("[data-key='types.states']")!), /2 \/ 3 états/);
  assert.equal(row(find, "feature").querySelector("[data-key='types.handler'] a")!.getAttribute("href"), "/agents/ravel");
  assert.equal(row(find, "bug").querySelector("[data-key='types.handler'] a"), null);
});

test("its artifacts are listed with the marks of their form: server, captures and their axes, optional, interactive, recipe, group", async () => {
  const { find } = await mounted();
  const r = row(find, "feature");
  assert.deepEqual([...r.querySelectorAll("[data-key='types.artifacts.label']")].map(text), ["Spécification", "Démo", "Captures", "Note"]);
  assert.match(text(r.querySelector("[data-key='types.artifacts.form']")!), /serveur/);
  assert.match(text(r.querySelectorAll("[data-key='types.artifacts.form']")[1]!), /captures/);
  assert.match(text(r.querySelector("[data-key='types.artifacts.axes']")!), /1 axe/);
  assert.match(text(r.querySelector("[data-key='types.artifacts.optional']")!), /facultatif/);
  assert.match(text(r.querySelector("[data-key='types.artifacts.interactive']")!), /interactif/);
  assert.match(text(r.querySelector("[data-key='types.artifacts.recipe']")!), /console/);
  assert.match(text(r.querySelector("[data-key='types.artifacts.group']")!), /Cadrage/);
  assert.equal(text(r.querySelector("[data-key='types.artifacts.id']")!), "spec");
});

test("its decisions say where they are taken and their options; its journal kinds, who writes them", async () => {
  const { find } = await mounted();
  const r = row(find, "feature");
  assert.match(text(r.querySelector("[data-key='types.decisions.label']")!), /Livrer \?/);
  assert.equal(text(r.querySelector("[data-key='types.decisions.id']")!), "go");
  assert.match(text(r.querySelector("[data-key='types.decisions.on']")!), /landing/);
  assert.match(text(r.querySelector("[data-key='types.decisions.options']")!), /Livrer.*Reprendre/);
  assert.match(text(r.querySelector("[data-key='types.journal.label']")!), /Question au Directeur/);
  assert.equal(text(r.querySelector("[data-key='types.journal.id']")!), "question");
  assert.match(text(r.querySelector("[data-key='types.journal.by']")!), /session/);
});

test("the line chip of a type reveals it while the editor shows this file", async () => {
  const { find, emitted } = await mounted();
  (row(find, "bug").querySelector("[data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[36]]);
});

test("each cell is one block and carries its column's label, for the stacked rows of a narrow screen", async () => {
  const { find, findAll } = await mounted();
  assert.deepEqual(findAll("thead th").map((th) => th.textContent), ["Type", "Chemin", "Handler", "Artefacts", "Décisions · journal", "Ligne"]);
  const cells = [...row(find, "feature").querySelectorAll("td")];
  assert.ok(cells.every((td) => td.children.length === 1 && td.children[0]!.tagName === "DIV"));
  assert.equal(cells[3]!.getAttribute("data-l"), "Artefacts");
});
