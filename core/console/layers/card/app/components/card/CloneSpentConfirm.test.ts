// The confirmation of a tidy (card 554, T2): what goes, what the card keeps, what stays whatever happens; Cancel has the focus.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CloneSpentConfirm from "./CloneSpentConfirm.vue";

const row = (name: string, card = 545) => ({ name, card, worktree: `/r/.worktrees/${name}`, stays: "" });
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

test("554:C4 it lists the worktrees that go and those the card keeps, and says what stays", async () => {
  const { find, findAll } = await mount(CloneSpentConfirm, { open: true, removable: [row("a"), row("b")], kept: [row("c", 546)] });
  assert.deepEqual(findAll("[data-test=clone-spent-confirm-removed] li").map((li) => text(li.querySelector("code"))), ["a", "b"]);
  assert.deepEqual(findAll("[data-test=clone-spent-confirm-kept] li").map((li) => text(li.querySelector("code"))), ["c"]);
  assert.match(text(find("[data-test=clone-spent-confirm-safety]")), /Les branches et leurs commits restent/);
  assert.match(text(find("[data-test=clone-spent-confirm-safety]")), /fichiers ignorés/);
});

test("554:C4 Cancel takes the focus, and each button says what it does", async () => {
  const { find, emitted } = await mount(CloneSpentConfirm, { open: true, removable: [row("a")], kept: [] });
  assert.equal((find("[data-test=clone-spent-confirm-cancel]") as HTMLButtonElement).hasAttribute("autofocus"), true);
  (find("[data-test=clone-spent-confirm-ok]") as HTMLButtonElement).click();
  (find("[data-test=clone-spent-confirm-cancel]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.confirm?.length, emitted.cancel?.length], [1, 1]);
});

test("554:C4 closed, it draws nothing", async () => {
  const { find } = await mount(CloneSpentConfirm, { open: false, removable: [row("a")], kept: [] });
  assert.equal(find("[data-modal]"), null);
});
