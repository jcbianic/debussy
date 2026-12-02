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

test("a conversation at work offers the thread, its page and Clore (done, dropped); no Trancher, no Relancer, no PR", async () => {
  const m = await opened({ thread: thread() });
  assert.deepEqual(entries(m), ["open", "page", "close-done", "close-dropped"]);
});

test("a failed conversation offers Relancer, a closed one no Clore, a thread with no session or card no page", async () => {
  assert.deepEqual(entries(await opened({ thread: thread({ state: "failed" }) })), ["open", "page", "relaunch", "close-done", "close-dropped"]);
  assert.deepEqual(entries(await opened({ thread: thread({ state: "closed" }) })), ["open", "page"]);
  assert.deepEqual(entries(await opened({ thread: thread({ session: "" }) })), ["open", "close-done", "close-dropped"]);
});

test("a card is never closed from here: it is decided (Trancher, at the Director's hand), and a learning with a pull request opens it", async () => {
  const card = { type: "learning" as const, session: "", card: 7 };
  assert.deepEqual(entries(await opened({ thread: thread({ ...card, state: "director" }), pull: "https://github.com/o/r/pull/9" })), ["open", "page", "pull", "decide"]);
  assert.deepEqual(entries(await opened({ thread: thread({ ...card, state: "agent" }), pull: "" })), ["open", "page"]);
  assert.deepEqual(entries(await opened({ thread: thread({ ...card, type: "request", state: "failed" }), pull: "https://github.com/o/r/pull/9" })), ["open", "page", "relaunch"], "only a learning shows its PR");
});

test("each entry says its gesture and closes the menu; Clore says its outcome", async () => {
  const m = await opened({ thread: thread({ state: "failed" }) });
  for (const act of ["open", "page", "relaunch"]) { click(m.find(`[data-act=${act}]`)); await m.set({}); click(m.find("[data-test=thread-menu]")); await m.set({}); }
  click(m.find("[data-act=close-dropped]"));
  await m.set({});
  assert.equal(m.find("[role=menu]"), null, "closed by the choice");
  assert.deepEqual([m.emitted.open!.length, m.emitted.page!.length, m.emitted.relaunch!.length], [1, 1, 1]);
  assert.deepEqual(m.emitted.close![0], ["dropped"]);
});

test("Échap closes the menu", async () => {
  const m = await opened({ thread: thread() });
  m.find("[role=menu]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await m.set({});
  assert.equal(m.find("[role=menu]"), null);
});

test("Clore offers Terminer and Abandonner, verbs and not participles", async () => {
  const m = await opened({ thread: thread() });
  assert.equal(m.find("[data-act=close-done]")!.textContent!.trim(), "Terminer");
  assert.equal(m.find("[data-act=close-dropped]")!.textContent!.trim(), "Abandonner");
});
