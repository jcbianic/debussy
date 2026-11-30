import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardConversation } from "../../utils/boardTeam.ts";
import Talks from "./Talks.vue";

const talk = (name: string, o: Record<string, unknown> = {}, session: Record<string, unknown> | null = {}) =>
  ({ name, title: "Steward du board Le flux", archived: false, due: false, cost_usd: 0, current: session && { status: "done", pending: 0, title: "", ...session }, ...o }) as unknown as BoardConversation;
const base = { conversations: [] as BoardConversation[], selected: "", fresh: false, archived: false, tally: { open: 0, yours: 0 } };
const rows = (r: { findAll: (s: string) => Element[] }) => r.findAll("[data-test=board-talk-row]");

test("a conversation is a row: its title, its name in small, its status, what waits, its cost", async () => {
  const conversations = [talk("steward-flux.2", { cost_usd: 1.5 }, { title: "Les cartes bloquées", status: "running", pending: 2 }), talk("steward-flux", {}, { title: "" })];
  const r = await mount(Talks, { ...base, conversations, selected: "steward-flux.2" });
  const [first, second] = rows(r);
  assert.equal(rows(r).length, 2);
  assert.equal(first!.querySelector(".board-talks__title")!.textContent, "Les cartes bloquées");
  assert.equal(first!.querySelector("small")!.textContent, "steward-flux.2");
  assert.equal(first!.querySelector("[data-test=status]")!.textContent, "running");
  assert.match(first!.textContent!, /\+2/);
  assert.match(first!.textContent!, /\$1\.50/);
  assert.equal(first!.getAttribute("aria-current"), "true");
  assert.equal(second!.querySelector(".board-talks__title")!.textContent, "Steward du board Le flux");   // untitled: the default title
  assert.equal(second!.getAttribute("aria-current"), null);
});

test("a conversation that reached its threshold says it is full", async () => {
  const r = await mount(Talks, { ...base, conversations: [talk("a", { due: true }), talk("b")] });
  const [full, other] = rows(r);
  assert.ok(full!.querySelector("[data-test=board-talk-full]"));
  assert.equal(other!.querySelector("[data-test=board-talk-full]"), null);
});

test("choosing a row emits pick, « + Nouvelle conversation » begin", async () => {
  const r = await mount(Talks, { ...base, conversations: [talk("a"), talk("b")], selected: "a" });
  (rows(r)[1]!.querySelector("[data-test=board-talk-pick]") as HTMLElement).click();
  assert.deepEqual(r.emitted.pick, [["b"]]);
  (r.find("[data-test=board-talk-new]") as HTMLElement).click();
  assert.deepEqual(r.emitted.begin, [[]]);
});

test("a new conversation being begun is the one marked, none of the rows", async () => {
  const r = await mount(Talks, { ...base, conversations: [talk("a")], selected: "", fresh: true });
  assert.equal(r.find("[data-test=board-talk-new]")!.getAttribute("aria-current"), "true");
  assert.equal(rows(r)[0]!.getAttribute("aria-current"), null);
});

test("a live row carries « C'est fait » and « Abandonnée », each emitting close with the key and the outcome; both are off while it works; an archived one carries none and says Faite, Abandonnée or Archivée", async () => {
  const conversations = [
    talk("a", { key: "assignment:1", working: false }), talk("w", { key: "assignment:2", working: true }),
    talk("b", { archived: true, outcome: "done" }), talk("c", { archived: true, outcome: "dropped" }), talk("d", { archived: true, outcome: "" }),
  ];
  const hidden = await mount(Talks, { ...base, conversations, selected: "a" });
  assert.equal(rows(hidden).length, 2);
  assert.equal(hidden.find("[data-test=board-talk-archive]"), null);
  const [done, dropped] = ["done", "dropped"].map((k) => rows(hidden)[0]!.querySelector(`[data-test=board-talk-${k}]`) as HTMLButtonElement);
  assert.deepEqual([done!.disabled, dropped!.disabled], [false, false]);
  done!.click();
  dropped!.click();
  assert.deepEqual(hidden.emitted.close, [["assignment:1", "done"], ["assignment:1", "dropped"]]);
  for (const k of ["done", "dropped"]) {
    const off = rows(hidden)[1]!.querySelector(`[data-test=board-talk-${k}]`) as HTMLButtonElement;
    assert.equal(off.disabled, true);
    assert.ok(off.title);
  }
  const shown = await mount(Talks, { ...base, conversations, selected: "a", archived: true });
  assert.equal(rows(shown).length, 5);
  assert.equal(rows(shown)[2]!.getAttribute("data-archived"), "");
  assert.equal(rows(shown)[2]!.querySelector("[data-test=board-talk-done]"), null);
  assert.deepEqual([2, 3, 4].map((i) => rows(shown)[i]!.querySelector(".board-talks__tag")!.textContent!.trim()), ["Faite", "Abandonnée", "Archivée"]);
  assert.equal((shown.find("[data-test=board-talk-archived]") as HTMLInputElement).checked, true);
});

test("a conversation not yet read from a session still has a row", async () => {
  const r = await mount(Talks, { ...base, conversations: [talk("a", {}, null)] });
  assert.equal(rows(r).length, 1);
  assert.equal(rows(r)[0]!.querySelector("[data-test=status]"), null);
});

test("the head carries both numbers as icon and figure, zeros included; the words are in the tooltip and for the screen reader", async () => {
  const some = await mount(Talks, { ...base, tally: { open: 3, yours: 2 } });
  const [open, yours] = ["open", "yours"].map((k) => some.find(`[data-test=board-talks-${k}]`)!) as [Element, Element];
  assert.equal(open.querySelector("[data-icon=i-lucide-message-square]") !== null, true);
  assert.equal(yours.querySelector("[data-icon=i-lucide-message-circle-reply]") !== null, true);
  assert.equal(open.querySelector("[aria-hidden=true]")!.textContent, "3");
  assert.equal(yours.querySelector("[aria-hidden=true]")!.textContent, "2");
  assert.equal(open.getAttribute("title"), "3 conversations ouvertes");
  assert.equal(open.querySelector(".sr-only")!.textContent, "3 conversations ouvertes");
  assert.equal(yours.getAttribute("title"), "2 conversations à vous");
  assert.equal(yours.getAttribute("data-zero"), null);
  assert.equal(some.find("[data-test=board-talks-tally]")!.parentElement!.className, "board-talks__head");
  const zero = await mount(Talks, base);
  assert.equal(zero.find("[data-test=board-talks-open]")!.querySelector("[aria-hidden=true]")!.textContent, "0");
  assert.equal(zero.find("[data-test=board-talks-open]")!.getAttribute("title"), "0 conversation ouverte");
  assert.equal(zero.find("[data-test=board-talks-yours]")!.getAttribute("data-zero"), "");
});

test("the closing buttons and the archived tags are icons whose words stay in the tooltip and for the screen reader", async () => {
  const conversations = [talk("a", { key: "k", working: false }), talk("w", { key: "w", working: true }), talk("b", { archived: true, outcome: "done" }), talk("c", { archived: true, outcome: "dropped" }), talk("d", { archived: true, outcome: "" })];
  const r = await mount(Talks, { ...base, conversations, archived: true });
  const [live, working] = rows(r);
  const done = live!.querySelector("[data-test=board-talk-done]")!, dropped = live!.querySelector("[data-test=board-talk-dropped]")!;
  assert.equal(done.getAttribute("data-icon"), "i-lucide-circle-check");
  assert.equal(dropped.getAttribute("data-icon"), "i-lucide-circle-x");
  assert.equal(done.textContent!.trim(), "");
  assert.equal(done.getAttribute("title"), "C'est fait");
  assert.equal(dropped.getAttribute("title"), "Abandonnée");
  assert.equal(done.getAttribute("aria-label"), "C'est fait a");
  assert.equal(working!.querySelector(".board-talks__close")!.getAttribute("title"), "Elle travaille : attendez la fin de son run");
  const tags = [2, 3, 4].map((i) => rows(r)[i]!.querySelector(".board-talks__tag")!);
  assert.deepEqual(tags.map((t) => t.getAttribute("title")), ["Faite", "Abandonnée", "Archivée"]);
  assert.deepEqual(tags.map((t) => t.querySelector(".sr-only")!.textContent), ["Faite", "Abandonnée", "Archivée"]);
  assert.deepEqual(tags.map((t) => t.querySelector("[data-icon]")!.getAttribute("data-icon")), ["i-lucide-circle-check", "i-lucide-circle-x", "i-lucide-archive"]);
});

test("folded, the list has no rows but its head stays: « Conversations (n) », « Nouvelle », the counters, « Archivées »; the button asks to unfold", async () => {
  const r = await mount(Talks, { ...base, conversations: [talk("a"), talk("b", { archived: true })], unfolded: false });
  assert.equal(rows(r).length, 0);
  const toggle = r.find("[data-test=board-talks-toggle]")!;
  assert.match(toggle.textContent!, /Conversations \(1\)/);
  assert.equal(toggle.getAttribute("aria-expanded"), "false");
  for (const kept of ["board-talk-new", "board-talks-tally", "board-talk-archived"]) assert.ok(r.find(`[data-test=${kept}]`), kept);
  (toggle as HTMLElement).click();
  assert.deepEqual(r.emitted["update:unfolded"], [[true]]);
});

test("unfolded by default, the button says so and the rows are drawn", async () => {
  const r = await mount(Talks, { ...base, conversations: [talk("a")] });
  assert.equal(rows(r).length, 1);
  assert.equal(r.find("[data-test=board-talks-toggle]")!.getAttribute("aria-expanded"), "true");
});
