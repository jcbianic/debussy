import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import ThreadPile from "./ThreadPile.vue";

const place = (at: number, of: number) => ({ at, of, prev: at > 1 ? "p" : null, next: at < of ? "n" : null });
const click = (el: Element | null) => (el as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true }));

test("the place is « 2 / 4 », announced politely with the thread's title", async () => {
  const m = await mount(ThreadPile, { place: place(2, 4), title: "Découper les PR" });
  assert.equal(m.find("[data-test=pile-at]")!.textContent!.replace(/\s+/g, ""), "2/4");
  assert.equal(m.find("[role=group]")!.getAttribute("aria-label"), "Fils de la liste");
  const live = m.find("[aria-live=polite]")!;
  assert.equal(live.textContent, "Fil 2 sur 4 : Découper les PR");
});

test("the buttons step by one either way; each is disabled at its end of the suite", async () => {
  const m = await mount(ThreadPile, { place: place(2, 4), title: "T" });
  click(m.find("[data-act=pile-prev]"));
  click(m.find("[data-act=pile-next]"));
  assert.deepEqual(m.emitted.step, [[-1], [1]]);
  const first = await mount(ThreadPile, { place: place(1, 4), title: "T" });
  assert.equal((first.find("[data-act=pile-prev]") as HTMLButtonElement).disabled, true);
  assert.equal((first.find("[data-act=pile-next]") as HTMLButtonElement).disabled, false);
  const last = await mount(ThreadPile, { place: place(4, 4), title: "T" });
  assert.equal((last.find("[data-act=pile-next]") as HTMLButtonElement).disabled, true);
});

test("the buttons are named for a screen reader", async () => {
  const m = await mount(ThreadPile, { place: place(2, 4), title: "T" });
  assert.equal(m.find("[data-act=pile-prev]")!.getAttribute("aria-label"), "Fil précédent");
  assert.equal(m.find("[data-act=pile-next]")!.getAttribute("aria-label"), "Fil suivant");
});

test("when the button that has the focus is disabled by a step, the focus goes to the other", async () => {
  const m = await mount(ThreadPile, { place: place(3, 4), title: "T" });
  const next = m.find("[data-act=pile-next]") as HTMLButtonElement;
  next.focus();
  await m.set({ place: place(4, 4) });
  assert.equal(document.activeElement, m.find("[data-act=pile-prev]"));
});

test("the arrows' tooltips show the keys that are bound, not letters written in; without a key, no tooltip", async () => {
  const m = await mount(ThreadPile, { place: place(2, 4), title: "T", keys: { prev: ["n"], next: ["j"] } });
  const tips = m.findAll("[data-kbds]");
  assert.deepEqual(tips.map((t) => [t.getAttribute("data-kbds"), t.getAttribute("data-disabled")]), [["N", null], ["J", null]]);
  const none = await mount(ThreadPile, { place: place(2, 4), title: "T", keys: { prev: [], next: [] } });
  assert.deepEqual(none.findAll("[data-kbds]").map((t) => t.getAttribute("data-disabled")), ["", ""]);
  const unset = await mount(ThreadPile, { place: place(2, 4), title: "T" });
  assert.deepEqual(unset.findAll("[data-kbds]").map((t) => t.getAttribute("data-disabled")), ["", ""]);
});

test("when N grows, the count is flagged for a moment; it is not at the start, nor when N shrinks", async () => {
  const m = await mount(ThreadPile, { place: place(2, 4), title: "T" });
  const at = () => m.find("[data-test=pile-at]")!;
  assert.equal(at().classList.contains("pile__at--grew"), false);
  await m.set({ place: place(2, 5) });
  assert.equal(at().classList.contains("pile__at--grew"), true);
  await m.set({ place: place(2, 4) });
  assert.equal(at().classList.contains("pile__at--grew"), false);
});

test("a conversation apart from the list has no number in it", async () => {
  const m = await mount(ThreadPile, { place: { at: 0, of: 2, prev: null, next: "n" }, title: "T" });
  assert.equal(m.find("[data-test=pile-at]")!.textContent!.replace(/\s+/g, ""), "–/2");
});
