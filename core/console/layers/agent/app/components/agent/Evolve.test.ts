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
  const { find } = await mount(Evolve, { ask: true });
  assert.match(text(find("[data-test=agent-evolve]")), /Faire évoluer/);
  const entry = (sel: string) => [text(find(`${sel} b`)), text(find(`${sel} small`))];
  assert.deepEqual(entry("[data-test=agent-evolve-ask]"), ["Demander une évolution", "Ouvre une carte sur le board de l'instance, avec son handler, où vous êtes mené."]);
  assert.deepEqual(entry("[data-test=agent-evolve-learn]"), ["Apprendre de ses missions", "Ouvre un suivi dans l'instance : un agent y relit ses missions et propose un changement."]);
});

test("an entry emits its choice and closes the menu, so that the panel or dialog opened over it is not under it", async () => {
  const { find, emitted } = await mount(Evolve, { ask: true });
  const popover = await opened(find);
  assert.notEqual(popover.getAttribute("data-open"), null);
  (find("[data-test=agent-evolve-ask]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(popover.getAttribute("data-open"), null);
  await opened(find);
  (find("[data-test=agent-evolve-learn]") as HTMLElement).click();
  assert.deepEqual(Object.keys(emitted), ["ask", "learn"]);
});

test("asking for an evolution wears the sprout, not the steward's crown nor a speech bubble; learning, the sparkles", async () => {
  const { find } = await mount(Evolve, { ask: true });
  const icon = (sel: string) => find(`${sel} [data-icon]`)?.getAttribute("data-icon") ?? "";
  assert.match(icon("[data-test=agent-evolve-ask]"), /sprout/);
  assert.doesNotMatch(icon("[data-test=agent-evolve-ask]"), /crown|message/);
  assert.match(icon("[data-test=agent-evolve-learn]"), /sparkles/);
});

test("without a board of the instance's own to receive it, the request is not offered; learning stays", async () => {
  const { find } = await mount(Evolve, { ask: false });
  assert.equal(find("[data-test=agent-evolve-ask]"), null);
  assert.notEqual(find("[data-test=agent-evolve-learn]"), null);
});
