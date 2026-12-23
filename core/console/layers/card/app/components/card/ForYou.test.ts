import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardForYouEntry } from "../../utils/cardForYou.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import ForYou from "./ForYou.vue";

const item = (key: string, kind: CardForYouEntry["kind"], tab: string, more: Partial<CardForYouEntry> = {}): CardForYouEntry => ({ key, kind, tab, label: `L ${key}`, sub: `S ${key}`, done: false, ...more });
const LIST = [item("decision:v", "decision", "demo"), item("answer:q", "answer", "questions"), item("piece:pr", "piece", "pr")];
const text = (el: Element) => [...el.children].map((c) => c.textContent!.trim()).filter(Boolean).join(" ");

test("« Non lu » lists its entries, numbered, each with what it is and why it waits; the head counts them", async () => {
  const { find, findAll } = await mount(ForYou, { items: LIST, active: "demo" });
  assert.deepEqual(findAll("[data-test=card-foryou-item]").map(text), ["1 L decision:v S decision:v", "2 L answer:q S answer:q", "3 L piece:pr S piece:pr"]);
  assert.equal(text(find("[data-test=card-foryou-head]")!), "3", "the head: its title, then the count");
  assert.equal(find("[data-test=card-foryou-head]")!.textContent!.replace(/\s+/g, " ").trim(), "Non lu · 3", "« À vous » is for what asks for a gesture (UX 37)");
  assert.equal(find("[data-test=card-foryou-tidy]"), null, "nothing to tidy");
});

test("in English the head reads « Unread · 3 » (UX 37)", () => inLanguage("en", async () => {
  const { find } = await mount(ForYou, { items: LIST, active: "demo" });
  assert.equal(find("[data-test=card-foryou-head]")!.textContent!.replace(/\s+/g, " ").trim(), "Unread · 3");
}));

test("a click asks for the view of the entry; the one open is marked as the current", async () => {
  const { findAll, emitted } = await mount(ForYou, { items: LIST, active: "questions" });
  const items = findAll("[data-test=card-foryou-item]");
  assert.equal(items[1]!.getAttribute("aria-current"), "true");
  assert.equal(items[0]!.getAttribute("aria-current"), "false");
  (items[2] as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["pr"]]);
});

test("an entry dealt with stays where it is, ticked, with what became of it in place of why it waited; « Ranger » sends it away", async () => {
  const list = [item("a", "piece", "pr", { done: true }), item("b", "answer", "questions", { done: true }), item("c", "decision", "demo")];
  const { find, findAll, emitted } = await mount(ForYou, { items: list, active: "pr" });
  const rows = findAll("[data-test=card-foryou-item]");
  assert.equal(rows.length, 3, "no entry left the list");
  assert.deepEqual(rows.map((r) => r.hasAttribute("data-done")), [true, true, false]);
  assert.match(text(rows[0]!), /L a ouverte$/);
  assert.match(text(rows[1]!), /L b répondu$/);
  assert.doesNotMatch(text(rows[0]!), /\b1\b/, "a tick in place of the number");
  assert.equal(text(find("[data-test=card-foryou-head]")!).split(" ")[0], "1", "the head counts what waits");
  (find("[data-test=card-foryou-tidy]") as HTMLButtonElement).click();
  assert.equal(emitted.tidy?.length, 1);
});

test("with no entry, nothing is drawn", async () => {
  const { find } = await mount(ForYou, { items: [], active: "demo" });
  assert.equal(find("[data-test=card-foryou-item]"), null);
  assert.equal(find("[data-test=card-foryou]"), null);
});

test("532 each entry carries `data-tab`, the view it opens", async () => {
  const { findAll } = await mount(ForYou, { items: LIST, active: "demo" });
  assert.deepEqual(findAll("[data-test=card-foryou-item]").map((i) => i.getAttribute("data-tab")), ["demo", "questions", "pr"]);
});

test("on a card that is over, what was not read is folded under « Non lu · n », with no numbered pill once open (UX 46)", async () => {
  const { find, findAll, set } = await mount(ForYou, { items: LIST, active: "", over: true });
  const head = find("[data-test=card-foryou-fold]") as HTMLButtonElement;
  assert.equal(head.textContent!.trim(), "Non lu · 3");
  assert.deepEqual([head.getAttribute("aria-expanded"), findAll("[data-test=card-foryou-item]").length], ["false", 0]);
  head.click(); await set({});
  assert.equal(findAll("[data-test=card-foryou-item]").length, 3);
  assert.deepEqual(findAll(".card-foryou__rank").map((r) => r.textContent!.trim()), ["", "", ""]);
});
