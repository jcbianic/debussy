import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import ThreadPileEnd from "./ThreadPileEnd.vue";

const tally = { done: 2, dropped: 1, replied: ["a", "b", "c"] };
const click = (el: Element | null) => (el as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true }));

test("with nothing left it says so, gives the tally and only a way home", async () => {
  const m = await mount(ThreadPileEnd, { left: 0, tally });
  assert.equal(m.find("[data-test=pile-end-title]")!.textContent, "Plus rien dans cette liste");
  assert.match(m.find("[data-test=pile-tally]")!.textContent!, /2.*1.*3/s);
  assert.equal(m.find("[data-act=pile-back]"), null);
  click(m.find("[data-act=pile-home]"));
  assert.deepEqual(m.emitted.home, [[]]);
});

test("with threads left it ends the list and offers to see them again", async () => {
  const m = await mount(ThreadPileEnd, { left: 2, tally });
  assert.equal(m.find("[data-test=pile-end-title]")!.textContent, "Fin de la liste");
  const back = m.find("[data-act=pile-back]")!;
  assert.match(back.textContent!, /Revoir les 2 fils laissés/);
  click(back);
  assert.deepEqual(m.emitted.back, [[]]);
});
