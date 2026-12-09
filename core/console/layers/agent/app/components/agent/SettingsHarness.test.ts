import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView, AgentDetail } from "../../utils/assignments.ts";
import SettingsHarness from "./SettingsHarness.vue";

type Harness = AgentDetail["harnesses"][number];
const agent = (o: Partial<AgentView> = {}): AgentView => ({ id: "lead", shown: "Léa", harness: "claude", ...o }) as AgentView;
const claude: Harness = { harness: "claude", why: "", drops: [], unheld: [] };
const vibe = (o: Partial<Harness> = {}): Harness => ({ harness: "vibe", why: "", drops: [{ key: "model", value: "opus" }, { key: "effort", value: "xhigh" }], unheld: [{ kind: "pattern", name: "Bash(rm *)" }, { kind: "connector", name: "github" }, { kind: "connector", name: "linear" }, { kind: "plugin", name: "impeccable" }, { kind: "relief", name: "" }], ...o });
const props = (o: Record<string, unknown> = {}) => ({ agent: agent(), harnesses: [claude, vibe()], busy: false, refused: "", dropped: [], ...o });
const buttons = (el: Element | null) => [...el!.querySelectorAll<HTMLButtonElement>("[data-test=agent-harness] button")];

test("the harness group has two halves, each with its logo, the current one pressed", async () => {
  const { find } = await mount(SettingsHarness, props());
  const [c, v] = buttons(find("[data-test=agent-harness]"));
  assert.match(c!.textContent!, /Claude Code/);
  assert.equal(c!.querySelector("img")!.getAttribute("src"), "/providers/claude.svg");
  assert.equal(v!.querySelector("img")!.getAttribute("src"), "/providers/mistral.svg");
  assert.equal(c!.getAttribute("aria-pressed"), "true");
  assert.equal(v!.getAttribute("aria-pressed"), "false");
});

test("Vibe is disabled with its reason and the link to the account, and clicking it opens nothing", async () => {
  const why = "Mistral Vibe n'est pas connecté : sa clé manque.";
  const { find, emitted } = await mount(SettingsHarness, props({ harnesses: [claude, vibe({ why })] }));
  const v = buttons(find("[data-test=agent-harness]"))[1]!;
  assert.equal(v.disabled, true);
  assert.equal(v.getAttribute("title"), why);
  assert.match(v.textContent!, new RegExp(why.slice(0, 20)));   // said to screen readers
  const line = find("[data-test=agent-harness-why]")!;
  assert.match(line.textContent!, /sa clé manque/);
  assert.equal(line.querySelector("a")!.getAttribute("href"), "/account");
  v.click();
  assert.equal(find("[data-test=agent-harness-confirm]"), null);
  assert.equal(emitted.edit, undefined);
});

test("clicking the other harness opens the confirmation, with what is dropped and what Vibe does not hold", async () => {
  const { find } = await mount(SettingsHarness, props());
  buttons(find("[data-test=agent-harness]"))[1]!.click();
  await new Promise((r) => setTimeout(r, 5));
  const box = find("[data-test=agent-harness-confirm]")!;
  assert.match(box.textContent!, /Passer Léa sur Mistral Vibe ?/);
  assert.match(box.textContent!, /modèle\s*opus/);
  assert.match(box.textContent!, /effort\s*xhigh/);
  assert.match(box.textContent!, /Bash\(rm \*\)/);
  assert.match(box.textContent!, /github/);
  assert.match(box.textContent!, /linear/);
  assert.match(box.textContent!, /le plugin\s*impeccable/);
  assert.match(box.textContent!, /seuil/);
  assert.equal(document.activeElement, find("[data-test=agent-harness-go]"));
});

test("with nothing to drop and nothing unheld, the confirmation says « Rien »", async () => {
  const { find } = await mount(SettingsHarness, props({ harnesses: [claude, vibe({ drops: [], unheld: [] })] }));
  buttons(find("[data-test=agent-harness]"))[1]!.click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(find("[data-test=agent-harness-confirm]")!.textContent!.match(/Rien/g)!.length, 2);
});

test("« Annuler » and Escape close the confirmation and give the focus back to the current harness", async () => {
  const { find } = await mount(SettingsHarness, props());
  const open = async () => { buttons(find("[data-test=agent-harness]"))[1]!.click(); await new Promise((r) => setTimeout(r, 5)); };
  await open();
  (find("[data-test=agent-harness-cancel]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(find("[data-test=agent-harness-confirm]"), null);
  assert.equal(document.activeElement, buttons(find("[data-test=agent-harness]"))[0]);
  await open();
  find("[data-test=agent-harness-confirm]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(find("[data-test=agent-harness-confirm]"), null);
  assert.equal(document.activeElement, buttons(find("[data-test=agent-harness]"))[0]);
});

test("confirming emits the edit of the harness and closes", async () => {
  const { find, emitted } = await mount(SettingsHarness, props());
  buttons(find("[data-test=agent-harness]"))[1]!.click();
  await new Promise((r) => setTimeout(r, 5));
  (find("[data-test=agent-harness-go]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.edit, [[{ harness: "vibe" }]]);
});

test("a success says what was dropped; a refusal says why, and that the agent stays on Claude Code", async () => {
  const { find, set } = await mount(SettingsHarness, props({ dropped: [{ key: "model", value: "opus" }, { key: "effort", value: "xhigh" }], agent: agent({ harness: "vibe" }) }));
  assert.match(find("[data-test=agent-harness-dropped]")!.textContent!, /modèle\s*opus\s*et effort\s*xhigh retirés/);
  await set({ dropped: [], agent: agent(), refused: "Mistral Vibe n'est pas connecté." });
  const bad = find("[data-test=agent-harness-refused]")!;
  assert.match(bad.textContent!, /Refusé : Mistral Vibe n'est pas connecté\. Léa reste sur Claude Code\./);
  assert.equal(bad.querySelector("a")!.getAttribute("href"), "/account");
});
