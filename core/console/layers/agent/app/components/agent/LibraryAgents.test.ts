import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { TemplateView } from "../../utils/library.ts";
import LibraryAgents from "./LibraryAgents.vue";

const templates = [
  { id: "ravel", state: "to_pull", agent: "", source: "acme/s", update: "" },
  { id: "liszt", state: "pulled", agent: "a1b2c3", source: "acme/s", update: "" },
  { id: "chopin", state: "pulled", agent: "d4e5f6", source: "other/s", update: "def5678" },
  { id: "hr", state: "to_pull", agent: "", source: "", update: "" },
] as TemplateView[];

test("each agent a source offers shows its word, its source and its state; the package's templates are not here", async () => {
  const { findAll } = await mount(LibraryAgents, { templates });
  const rows = findAll("[data-test=library-agent]");
  assert.equal(rows.length, 3);
  assert.match(rows[0]!.textContent!, /ravel[\s\S]*À tirer[\s\S]*acme\/s/);
  assert.match(rows[1]!.textContent!, /liszt[\s\S]*Tiré[\s\S]*acme\/s/);
});

test("a pulled agent leads to its page; an offered one is seen then pulled; a moved source is a pill, nothing to choose", async () => {
  const { findAll, emitted } = await mount(LibraryAgents, { templates });
  const rows = findAll("[data-test=library-agent]");
  assert.equal(rows[1]!.querySelector("a")!.getAttribute("href"), "/agents/a1b2c3");
  assert.equal(rows[0]!.querySelector("a"), null);
  assert.ok(rows[2]!.querySelector("[data-test=library-agent-update]"));
  assert.equal(rows[1]!.querySelector("[data-test=library-agent-update]"), null);
  assert.equal(findAll("[data-test=library-agent-open]").length, 1);
  (findAll("[data-test=library-agent-open]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["ravel", "acme/s"]]);
});

test("no agent says how to get some", async () => {
  const { find } = await mount(LibraryAgents, { templates: [] });
  assert.match(find("[data-test=library-agents]")!.textContent!, /Aucun agent/);
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibraryAgents, { templates });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/s"]]);
});

test("a template an agent of the instance already serves names that agent, and is compared, never pulled", async () => {
  const held = [{ id: "ravel", state: "held", agent: "a1b2c3", agent_name: "Maurice", source: "acme/s", update: "" }] as TemplateView[];
  const { find, emitted } = await mount(LibraryAgents, { templates: held });
  assert.match(find("[data-test=library-agent-held]")!.textContent!, /Déjà dans l'instance :\s*Maurice/);
  assert.equal(find("[data-test=library-agent-link]")!.getAttribute("href"), "/agents/a1b2c3");
  assert.equal(find("[data-test=library-agent-open]"), null);
  assert.doesNotMatch(find("[data-test=library-agent]")!.textContent!, /a1b2c3|À tirer/);
  (find("[data-test=library-agent-compare]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["ravel", "acme/s"]]);
});
