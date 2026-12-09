import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Tuning from "./Tuning.vue";

const harnesses = (vibe = "") => [
  { harness: "claude", name: "Claude Code", default: true, models: true, why: "" },
  { harness: "vibe", name: "Mistral Vibe", default: false, models: false, why: vibe },
];
const shown = (more: Record<string, unknown> = {}) => ({
  harness: "claude", model: "opus", effort: "high", count: 0, locked: false, from: "agent",
  origin: { harness: "agent", model: "agent", effort: "agent" }, ...more,
});
const props = (more: Record<string, unknown> = {}) => ({ shown: shown(), harnesses: harnesses(), unheld: [], ...more });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("353:C1 the fold is closed, last, and its head sums up the agent's defaults", async () => {
  const { find } = await mount(Tuning, props());
  assert.equal(find("[data-test=board-new-card-tuning] [aria-expanded]")!.getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=board-tuning-model]"), null);
  assert.equal(text(find("[data-test=board-tuning-summary]")), "Claude Code · Opus · Haut — défauts de l'agent");
});

test("353:C3 open, a model is pressed and a click on another says it; a choice has its origin line and a way back", async () => {
  const { find, findAll, set, emitted } = await mount(Tuning, props());
  (find("[aria-expanded]") as HTMLElement).click();
  await set({});
  assert.deepEqual(findAll("[data-test=board-tuning-model] button").map((b) => b.textContent), ["Défaut", "Fable", "Opus", "Sonnet", "Haiku"]);
  assert.match(text(find("[data-test=board-tuning-model-source]"))!, /défaut de l'agent · opus/);
  (findAll("[data-test=board-tuning-model] button")[3] as HTMLElement).click();
  assert.deepEqual(emitted.pick, [["model", "sonnet"]]);
  await set({ shown: shown({ model: "sonnet", count: 1, origin: { harness: "agent", model: "chosen", effort: "agent" } }) });
  assert.equal(text(find("[data-test=board-tuning-summary]")), "Claude Code · Sonnet · Haut — 1 choisi pour cette carte");
  assert.match(text(find("[data-test=board-tuning-model-source]"))!, /choisi pour cette carte/);
  (find("[data-test=board-tuning-model-reset]") as HTMLElement).click();
  assert.deepEqual(emitted.pick![1], ["model", ""]);
  assert.equal(findAll("[data-test=board-tuning-effort] button").length, 6);
  assert.equal(findAll("[data-test=board-tuning-effort] .segmented__gauge").length, 5);
});

test("353:C4 a harness that holds no model locks the two others and warns of what it does not hold; the card is posted all the same", async () => {
  const { find, set, emitted } = await mount(Tuning, props({ shown: shown({ harness: "vibe", model: "", effort: "", count: 1, locked: true, origin: { harness: "chosen", model: "harness", effort: "harness" } }), unheld: [{ kind: "pattern", name: "Bash(rm *)" }, { kind: "connector", name: "github" }, { kind: "plugin", name: "impeccable" }, { kind: "relief", name: "" }] }));
  (find("[aria-expanded]") as HTMLElement).click();
  await set({});
  assert.equal(find("[data-test=board-tuning-model]"), null);
  assert.match(text(find("[data-test=board-tuning-lock]"))!, /Modèle et effort : défauts de Mistral Vibe/);
  assert.match(text(find("[data-test=board-tuning-unheld]"))!, /Mistral Vibe ne tiendra pas.*l'interdit Bash\(rm \*\).*le connecteur github.*le plugin impeccable.*la relève au seuil de contexte.*La carte se pose quand même/);
  assert.equal(text(find("[data-test=board-tuning-summary]")), "Mistral Vibe · défauts de Mistral Vibe — 1 choisi pour cette carte");
  (find("[data-test=board-tuning-harness] button:first-child") as HTMLElement).click();
  assert.deepEqual(emitted.pick, [["harness", "claude"]]);
});

test("353:C5 a harness that cannot launch is greyed, with its reason and the way to the account", async () => {
  const { find, findAll, set } = await mount(Tuning, props({ harnesses: harnesses("Mistral Vibe : aucun compte connecté.") }));
  (find("[aria-expanded]") as HTMLElement).click();
  await set({});
  const vibe = findAll("[data-test=board-tuning-harness] button")[1] as HTMLButtonElement;
  assert.equal(vibe.disabled, true);
  assert.match(text(find("[data-test=board-tuning-why]"))!, /aucun compte connecté.*Connecter le compte/);
  assert.equal(find("[data-test=board-tuning-why] a")!.getAttribute("href"), "/account");
});

test("an agent with no file says the instance's defaults, and a help line says it is fixed at creation", async () => {
  const { find, set } = await mount(Tuning, props({ shown: shown({ from: "instance", effort: "", origin: { harness: "instance", model: "instance", effort: "harness" } }) }));
  assert.match(text(find("[data-test=board-tuning-summary]"))!, /défauts de l'instance$/);
  (find("[aria-expanded]") as HTMLElement).click();
  await set({});
  assert.match(text(find("[data-test=board-tuning-effort-source]"))!, /le harnais choisit/);
  assert.match(text(find("[data-test=board-tuning-help]"))!, /Fixé à la création : ne se change plus ensuite\./);
});
