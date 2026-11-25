import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Evolve from "./Evolve.vue";

const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
const opened = async (find: (s: string) => Element | null) => {
  const popover = find("[data-popover]") as HTMLElement & { __vueParentComponent: { emit: (e: string, v: boolean) => void } };
  popover.__vueParentComponent.emit("update:open", true);
  await new Promise((r) => setTimeout(r, 0));
  return popover;
};

test("the menu says each way to make an agent evolve, its label then its help, always visible", async () => {
  const { find } = await mount(Evolve);
  assert.match(text(find("[data-test=agent-evolve]")), /Faire évoluer/);
  const entry = (sel: string) => [text(find(`${sel} b`)), text(find(`${sel} small`))];
  assert.deepEqual(entry("[data-test=agent-evolve-discuss]"), ["En discuter avec le steward", "Rien n'est modifié ; une décision devient une demande suivie à part."]);
  assert.deepEqual(entry("[data-test=agent-evolve-learn]"), ["Apprendre de ses missions", "Ouvre un suivi dans l'instance : un agent y relit ses missions et propose un changement."]);
});

test("an entry emits its choice and closes the menu, so that the panel or dialog opened over it is not under it", async () => {
  const { find, emitted } = await mount(Evolve);
  const popover = await opened(find);
  assert.notEqual(popover.getAttribute("data-open"), null);
  (find("[data-test=agent-evolve-discuss]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(popover.getAttribute("data-open"), null);
  await opened(find);
  (find("[data-test=agent-evolve-learn]") as HTMLElement).click();
  assert.deepEqual(Object.keys(emitted), ["discuss", "learn"]);
});

test("the steward's entry wears the crown, not a speech bubble; learning, the sparkles", async () => {
  const { find } = await mount(Evolve);
  const icon = (sel: string) => find(`${sel} [data-icon]`)?.getAttribute("data-icon") ?? "";
  assert.match(icon("[data-test=agent-evolve-discuss]"), /crown/);
  assert.doesNotMatch(icon("[data-test=agent-evolve-discuss]"), /message/);
  assert.match(icon("[data-test=agent-evolve-learn]"), /sparkles/);
});
