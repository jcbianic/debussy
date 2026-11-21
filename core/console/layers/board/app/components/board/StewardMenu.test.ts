import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardMenu from "./StewardMenu.vue";

const keeper = { name: "task-flux-2", session: "s2", status: "idle", cost_usd: 1, last_said: "", last_card: 0, cards: [] };
const entry = (more: Partial<BoardStewardState> = {}) => ({ id: "watch", kind: "task", status: "idle", held: 0, keepers: [keeper], ...more }) as unknown as BoardStewardState;
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

test("the menu offers to relieve the keeper by name, to suspend and to ask for a rule; each asks the page, none acts", async () => {
  const { find, emitted } = await mount(StewardMenu, { entry: entry(), keeper, refusal: "" });
  assert.match(text(find("[data-test=steward-menu-relieve]")), /^Relever task-flux-2…Une session neuve du même agent ; un motif est demandé\.$/);
  assert.equal(find("[data-test=steward-menu-resume]"), null);
  (find("[data-test=steward-menu-relieve]") as HTMLElement).click();
  (find("[data-test=steward-menu-suspend]") as HTMLElement).click();
  (find("[data-test=steward-menu-ask]") as HTMLElement).click();
  assert.deepEqual(Object.keys(emitted), ["relieve", "suspend", "ask"]);
});

test("a stage steward's relief names no keeper", async () => {
  const { find } = await mount(StewardMenu, { entry: entry({ kind: "stage" } as never), keeper, refusal: "" });
  assert.match(text(find("[data-test=steward-menu-relieve]")), /^Relever…/);
});

test("a refused relief shows why, is announced disabled and asks nothing", async () => {
  const { find, emitted } = await mount(StewardMenu, { entry: entry(), keeper, refusal: "Refusé pendant qu'il travaille. Réessayez à son repos." });
  const item = find("[data-test=steward-menu-relieve]") as HTMLElement;
  assert.equal(item.getAttribute("aria-disabled"), "true");
  assert.equal(text(find("[data-test=steward-menu-refusal]")), "Refusé pendant qu'il travaille. Réessayez à son repos.");
  item.click();
  assert.equal(emitted.relieve, undefined);
});

test("a suspended post offers to resume, saying how many notices leave at once", async () => {
  const one = await mount(StewardMenu, { entry: entry({ status: "off", held: 1 } as never), keeper, refusal: "Refusé : le poste est suspendu." });
  assert.equal(one.find("[data-test=steward-menu-suspend]"), null);
  assert.match(text(one.find("[data-test=steward-menu-resume]")), /1 avis retenu partira d'un coup/);
  (one.find("[data-test=steward-menu-resume]") as HTMLElement).click();
  assert.equal(one.emitted.resume!.length, 1);
  const many = await mount(StewardMenu, { entry: entry({ status: "off", held: 3 } as never), keeper, refusal: "" });
  assert.match(text(many.find("[data-test=steward-menu-resume]")), /3 avis retenus partiront d'un coup/);
});

test("choosing an act closes the menu, so that its confirmation is not drawn under it", async () => {
  const { find } = await mount(StewardMenu, { entry: entry(), keeper, refusal: "" });
  const popover = find("[data-popover]") as HTMLElement & { __vueParentComponent: { emit: (e: string, v: boolean) => void } };
  popover.__vueParentComponent.emit("update:open", true);
  await new Promise((r) => setTimeout(r, 0));
  assert.notEqual(popover.getAttribute("data-open"), null);
  (find("[data-test=steward-menu-suspend]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(popover.getAttribute("data-open"), null);
});
