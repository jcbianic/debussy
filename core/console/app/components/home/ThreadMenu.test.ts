import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { HomeThread } from "../../utils/home.ts";
import ThreadMenu from "./ThreadMenu.vue";

const thread = (o: Partial<HomeThread> = {}): HomeThread => ({ key: "assignment:a1", type: "conversation", state: "agent", agent: "Ravel", title: "T", place: "", since: "2026-11-27T10:00:00Z", minutes: 5, session: "s1", ...o });
const click = (el: Element | null) => (el as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true }));
const opened = async (props: Record<string, unknown>) => { const m = await mount(ThreadMenu, props); click(m.find("[data-test=thread-menu]")); await m.set({}); return m; };
const entries = (m: { findAll: (s: string) => Element[] }) => m.findAll("[role=menuitem]").map((e) => e.getAttribute("data-act"));

test("the menu is closed until its button is pressed, which says it opened (the Home reads the links then) and names the thread", async () => {
  const m = await mount(ThreadMenu, { thread: thread({ title: "Découper" }) });
  assert.equal(m.find("[role=menu]"), null);
  assert.equal(m.find("[data-test=thread-menu]")!.getAttribute("aria-expanded"), "false");
  assert.match(m.find("[data-test=thread-menu]")!.getAttribute("aria-label")!, /Découper/);
  click(m.find("[data-test=thread-menu]"));
  await m.set({});
  assert.ok(m.find("[role=menu]"));
  assert.equal(m.emitted.opened!.length, 1);
});

test("631:C6 the menu keeps its gestures and no longer closes: the row does", async () => {
  assert.deepEqual(entries(await opened({ thread: thread() })), ["open", "page"]);
  assert.deepEqual(entries(await opened({ thread: thread({ state: "failed" }) })), ["open", "page", "relaunch"]);
  assert.deepEqual(entries(await opened({ thread: thread({ session: "" }) })), ["open"]);
});

test("a card is never closed from here: it is decided (Trancher, at the Director's hand), and a learning with a pull request opens it", async () => {
  const card = { type: "learning" as const, session: "", card: 7 };
  assert.deepEqual(entries(await opened({ thread: thread({ ...card, state: "director" }), pull: "https://github.com/o/r/pull/9" })), ["open", "page", "pull", "decide"]);
  assert.deepEqual(entries(await opened({ thread: thread({ ...card, state: "agent" }), pull: "" })), ["open", "page"]);
  assert.deepEqual(entries(await opened({ thread: thread({ ...card, type: "request", state: "failed" }), pull: "https://github.com/o/r/pull/9" })), ["open", "page", "relaunch"], "only a learning shows its PR");
});

test("each entry says its gesture and closes the menu", async () => {
  const m = await opened({ thread: thread({ state: "failed" }) });
  for (const act of ["open", "page", "relaunch"]) { click(m.find(`[data-act=${act}]`)); await m.set({}); assert.equal(m.find("[role=menu]"), null); click(m.find("[data-test=thread-menu]")); await m.set({}); }
  assert.deepEqual([m.emitted.open!.length, m.emitted.page!.length, m.emitted.relaunch!.length], [1, 1, 1]);
});

test("Échap closes the menu", async () => {
  const m = await opened({ thread: thread() });
  m.find("[role=menu]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await m.set({});
  assert.equal(m.find("[role=menu]"), null);
});


test("631:C16 Échap on an open menu is the menu's: it does not reach the page; closed, it goes through", async () => {
  const m = await opened({ thread: thread() });
  const seen: boolean[] = [];
  const page = (e: KeyboardEvent) => seen.push(e.defaultPrevented);
  window.addEventListener("keydown", page);
  const press = async () => { m.find("[data-test=thread-menu]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true })); await m.set({}); };
  try {
    await press();
    assert.deepEqual(seen, []);
    await press();
    assert.deepEqual(seen, [false]);
  } finally { window.removeEventListener("keydown", page); }
});
