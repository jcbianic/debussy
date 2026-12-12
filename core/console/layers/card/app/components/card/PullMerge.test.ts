import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import PullMerge from "./PullMerge.vue";
import type { CardMergeView } from "../../utils/cards.ts";

const MERGE: CardMergeView = { artifact: 5, number: 18, title: "Bouton Fusionner", base: "main", recipe: "fusion", label: "Fusion", command: ["gh", "pr", "merge", "https://github.com/acme/app/pull/18", "--squash"], state: "ready", blocked: "", by: "", by_name: "", at: "", code: null, outcome: "", tail: "" };
const button = (find: (s: string) => Element | null) => find("[data-test=card-merge]") as HTMLButtonElement;

test("the button is there only when the repository has a merge to offer", async () => {
  const { find, set } = await mount(PullMerge, { merge: MERGE });
  assert.match(button(find).textContent!, /Fusionner/);
  await set({ merge: null });
  assert.equal(find("[data-test=card-merge]"), null);
});

// The popover is the stand-in of test/stubs.mjs: its content always drawn, `data-open` its state, a pointer entering it the request to open. Esc and the focus on the first
// button are reka-ui's own (the real popover); here the confirmation's content and what each of its buttons emits are proved.
const popover = (find: (s: string) => Element | null) => find("[data-popover]")!;
const ask = async (find: (s: string) => Element | null) => { popover(find).dispatchEvent(new MouseEvent("mouseenter")); await nextTick(); };

test("the confirmation says #N · title, the base and the command of the board in mono; « Fusionner #N » merges and closes", async () => {
  const { find, emitted } = await mount(PullMerge, { merge: MERGE });
  assert.equal(popover(find).hasAttribute("data-open"), false);
  await ask(find);
  assert.equal(popover(find).hasAttribute("data-open"), true);
  const pop = find("[data-test=card-merge-pop]")!;
  assert.match(pop.textContent!, /#18/);
  assert.match(pop.textContent!, /Bouton Fusionner/);
  assert.match(pop.textContent!, /Vers main/);
  assert.match(pop.querySelector("code")!.textContent!, /gh pr merge https:\/\/github\.com\/acme\/app\/pull\/18 --squash/);
  assert.equal(pop.querySelector("button")!.getAttribute("data-test"), "card-merge-go");   // the first thing to focus
  (find("[data-test=card-merge-go]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(emitted.merge, [[]]);
  assert.equal(popover(find).hasAttribute("data-open"), false);
});

test("« Annuler » closes the confirmation and launches nothing", async () => {
  const { find, emitted } = await mount(PullMerge, { merge: MERGE });
  await ask(find);
  (find("[data-test=card-merge-cancel]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(emitted.merge, undefined);
  assert.equal(popover(find).hasAttribute("data-open"), false);
});

test("a merge that waits for an agent is dimmed with its reason and opens nothing (aria-disabled, never disabled: it keeps the focus)", async () => {
  const { find } = await mount(PullMerge, { merge: { ...MERGE, blocked: "WORKING" } });
  const b = button(find);
  assert.equal(b.getAttribute("aria-disabled"), "true");
  assert.equal(b.hasAttribute("disabled"), false);
  assert.match(b.getAttribute("title")!, /agent travaille/);
  assert.match(find("[data-test=card-merge-why]")!.textContent!, /agent actif/);
  await ask(find);
  assert.equal(popover(find).hasAttribute("data-open"), false);
});

test("while a merge runs the button says « Fusion… » with a fixed icon, and opens nothing", async () => {
  for (const props of [{ merge: { ...MERGE, state: "running" as const } }, { merge: MERGE, merging: true }]) {
    const { find } = await mount(PullMerge, props);
    const b = button(find);
    assert.match(b.textContent!, /Fusion…/);
    assert.equal(b.getAttribute("aria-busy"), "true");
    assert.equal(b.getAttribute("aria-disabled"), "true");
    assert.equal(b.querySelector(".animate-spin"), null);
    await ask(find);
    assert.equal(popover(find).hasAttribute("data-open"), false);
  }
});
