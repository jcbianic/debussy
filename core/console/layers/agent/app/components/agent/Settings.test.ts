import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import type { AgentSettings } from "../../utils/agentSettings.ts";
import Settings from "./Settings.vue";

const agent = (o: Partial<AgentView> = {}): AgentView => ({ id: "lead", harness: "claude", model: "", effort: "", declared_by: ["instance"], error: "", ...o }) as AgentView;
const settings = (o: Partial<AgentSettings> = {}): AgentSettings => ({ model: "sonnet", model_from: "instance", effort: "", effort_from: "harness", ...o });
const props = (o: Record<string, unknown> = {}) => ({ agent: agent(), settings: settings(), busy: false, failure: "", ...o });
const group = (el: Element | null) => [...el!.querySelectorAll("button")];
const pressedOf = (el: Element | null) => group(el).filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.getAttribute("data-value") ?? b.textContent!.trim());

test("an agent that writes no harness is shown on Claude Code, with its logo, and nothing there is clickable", async () => {
  const { find } = await mount(Settings, props());
  const row = find("[data-test=agent-harness]")!;
  assert.match(row.textContent!, /Claude Code/);
  assert.equal(row.querySelector("img")!.getAttribute("src"), "/providers/claude.svg");
  assert.equal(row.querySelector("button"), null);
});

test("an agent that runs on Vibe is shown on Mistral Vibe, with the Mistral logo", async () => {
  const { find } = await mount(Settings, props({ agent: agent({ harness: "vibe" }), settings: settings({ model: "", model_from: "harness" }) }));
  const row = find("[data-test=agent-harness]")!;
  assert.match(row.textContent!, /Mistral Vibe/);
  assert.equal(row.querySelector("img")!.getAttribute("src"), "/providers/mistral.svg");
});

test("the model group lists Default and the four models; the default is pressed and its line says the instance's model", async () => {
  const { find } = await mount(Settings, props());
  const models = find("[data-test=agent-model]");
  assert.deepEqual(group(models).map((b) => b.textContent!.trim()), ["Défaut", "Fable", "Opus", "Sonnet", "Haiku"]);
  assert.deepEqual(pressedOf(models), ["Défaut"]);
  assert.match(find("[data-test=agent-model-source]")!.textContent!, /sonnet\s*·\s*défaut de l'instance/);
});

test("the effort group is Default then five gauges, named for screen readers, its line reading « Haut · high »", async () => {
  const { find } = await mount(Settings, props({ settings: settings({ effort: "high", effort_from: "agent" }) }));
  const efforts = find("[data-test=agent-effort]");
  const buttons = group(efforts);
  assert.equal(buttons.length, 6);
  assert.deepEqual(buttons.slice(1).map((b) => b.querySelectorAll(".segmented__gauge i[data-on]").length), [1, 2, 3, 4, 5]);
  assert.equal(buttons[3]!.getAttribute("aria-pressed"), "true");
  assert.equal(buttons[3]!.querySelector(".sr-only")!.textContent, "Haut");
  assert.match(find("[data-test=agent-effort-source]")!.textContent!, /Haut\s*·\s*high/);
});

test("a model set for the agent says so; the effort of none says Claude Code's default", async () => {
  const { find } = await mount(Settings, props({ settings: settings({ model: "opus", model_from: "agent" }) }));
  assert.deepEqual(pressedOf(find("[data-test=agent-model]")), ["Opus"]);
  assert.match(find("[data-test=agent-model-source]")!.textContent!, /fixé pour l'agent/);
  assert.match(find("[data-test=agent-effort-source]")!.textContent!, /défaut de Claude Code/);
});

test("a click emits the one field changed: a model, « Default » as the empty value, an effort", async () => {
  const { find, emitted } = await mount(Settings, props());
  group(find("[data-test=agent-model]"))[2]!.click();
  group(find("[data-test=agent-effort]"))[3]!.click();
  assert.deepEqual(emitted.edit, [[{ model: "opus" }], [{ effort: "high" }]]);
});

test("while the write is under way its group is disabled and the one chosen beats; the other group is not", async () => {
  const { find, set } = await mount(Settings, props());
  group(find("[data-test=agent-model]"))[2]!.click();
  await set({ busy: true, fields: { model: { state: "saving", value: "opus", why: "" } } });
  const buttons = group(find("[data-test=agent-model]"));
  assert.equal(buttons.every((b) => b.hasAttribute("disabled")), true);
  assert.equal(buttons[2]!.getAttribute("aria-pressed"), "true");
  assert.equal(buttons[2]!.hasAttribute("data-busy"), true);
  assert.equal(group(find("[data-test=agent-effort]")).some((b) => b.hasAttribute("disabled")), false);
});

test("on a refusal the notice says the brick's words and the segment is back on the file's value", async () => {
  const { find, set } = await mount(Settings, props());
  group(find("[data-test=agent-model]"))[2]!.click();
  await set({ busy: true });
  await set({ busy: false, failure: "éditez-le à la main" });
  assert.match(find("[data-test=agent-settings-failure]")!.textContent!, /éditez-le à la main/);
  assert.equal(find("[data-test=agent-settings-failure]")!.getAttribute("role"), "alert");
  assert.deepEqual(pressedOf(find("[data-test=agent-model]")), ["Défaut"]);
});

test("a model the list does not hold is a sixth segment named as a person says it, its id in the tooltip, and it stays after another choice", async () => {
  const { find, set } = await mount(Settings, props({ settings: settings({ model: "claude-opus-5-5", model_from: "agent" }) }));
  let buttons = group(find("[data-test=agent-model]"));
  assert.equal(buttons.length, 6);
  assert.equal(buttons[5]!.textContent!.trim(), "Opus 5.5");
  assert.equal(buttons[5]!.getAttribute("title"), "claude-opus-5-5");
  assert.equal(buttons[5]!.getAttribute("aria-pressed"), "true");
  assert.match(find("[data-test=agent-model-source]")!.textContent!, /claude-opus-5-5\s*·\s*écrit à la main, hors liste/);
  await set({ settings: settings({ model: "haiku", model_from: "agent" }) });
  buttons = group(find("[data-test=agent-model]"));
  assert.equal(buttons.length, 6);
  assert.deepEqual(pressedOf(find("[data-test=agent-model]")), ["Haiku"]);
});

test("the note under the groups says it holds for the next sessions", async () => {
  const { find } = await mount(Settings, props());
  assert.match(find("[data-test=agent-settings-note]")!.textContent!, /Vaut pour ses prochaines sessions\./);
  assert.equal(find("[data-test=agent-settings-saved]"), null);
});

test("an agent on Vibe reads Vibe's defaults as facts, with the lock line, and has no control", async () => {
  const { find } = await mount(Settings, props({ agent: agent({ harness: "vibe" }), settings: settings({ model: "", model_from: "harness" }) }));
  const text = find("[data-test=agent-settings]")!.textContent!;
  assert.match(text, /Modèle[\s\S]*défaut de Mistral Vibe[\s\S]*Effort[\s\S]*défaut de Mistral Vibe/);
  assert.match(text, /viendra avec la liste de ses modèles/);
  assert.match(find("[data-test=agent-rail-settings]")!.textContent!, /Réglages\s*défauts de Vibe/);
  assert.equal(find("[data-test=agent-model]"), null);
  assert.equal(find("[data-test=agent-effort]"), null);
});

test("an agent with no file is read-only, with its reason", async () => {
  const { find } = await mount(Settings, props({ agent: agent({ declared_by: [] }) }));
  assert.match(find("[data-test=agent-settings-readonly]")!.textContent!, /n'a pas de fichier/);
  assert.equal(find("[data-test=agent-model]"), null);
});

test("an agent whose file does not read is read-only, with the reason the brick gave", async () => {
  const { find } = await mount(Settings, props({ agent: agent({ error: "ligne 3 : clé inconnue" }) }));
  assert.match(find("[data-test=agent-settings-readonly]")!.textContent!, /ligne 3 : clé inconnue/);
  assert.equal(find("[data-test=agent-effort]"), null);
});

test("a field being saved is said beside its label, its chosen segment pressed, and the other group stays clickable", async () => {
  const { find } = await mount(Settings, props({ busy: true, fields: { model: { state: "saving", value: "opus", why: "" } } }));
  assert.match(find("[data-test=agent-model-status]")!.textContent!, /Écriture en cours/);
  assert.deepEqual(pressedOf(find("[data-test=agent-model]")), ["Opus"]);
  assert.equal(find("[data-test=agent-effort-status]"), null);
  assert.ok(group(find("[data-test=agent-effort]")).every((b) => !b.disabled));
});

test("a taken field says it is taken and that it applies to the next sessions", async () => {
  const { find } = await mount(Settings, props({ fields: { effort: { state: "taken", value: "high", why: "" } } }));
  const status = find("[data-test=agent-effort-status]")!;
  assert.equal(status.getAttribute("data-state"), "taken");
  assert.match(status.textContent!, /Pris en compte/);
  assert.match(status.textContent!, /prochaines sessions/);
});

test("a taken field says the publication still to come while the draft waits, as it is under way, or stuck", async () => {
  const said = async (publication: string) => (await mount(Settings, props({ publication, fields: { model: { state: "taken", value: "opus", why: "" } } }))).find("[data-test=agent-model-status]")!.textContent!;
  assert.match(await said("pending"), /publication/i);
  assert.doesNotMatch(await said("pending"), /prochaines sessions/);
  assert.match(await said("pending"), /publication/i);
  assert.match(await said("publishing"), /publication en cours/i);
  assert.match(await said("stuck"), /bloquée/i);
});

test("a refused field says why", async () => {
  const { find } = await mount(Settings, props({ fields: { model: { state: "refused", value: "opus", why: "éditez-le à la main" } } }));
  const status = find("[data-test=agent-model-status]")!;
  assert.equal(status.getAttribute("data-state"), "refused");
  assert.match(status.textContent!, /Refusé.*éditez-le à la main/);
});
