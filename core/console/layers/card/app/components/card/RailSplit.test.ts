import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { CardDetail } from "../../utils/cards.ts";
import RailSplit from "./RailSplit.vue";

type Split = NonNullable<CardDetail["split"]>;
const sub = (id: number, o: Partial<Split["cards"][number]> = {}): Split["cards"][number] => ({ id, title: `Fille ${id}`, state: "work", column: "build", outcome: "", word: "running", ...o });
const split = (o: Partial<Split> = {}): Split => ({ parent: 10, title: "Mère", cards: [sub(11), sub(12, { state: "integrated", outcome: "success", word: "done" })], done: 1, total: 2, waiting: 0, columns: [], ...o });

test("on a parent card, a link per sub-card to its page, with its issue, and the count of the split", async () => {
  const { find, findAll } = await mount(RailSplit, { split: split(), card: 10 });
  const rows = findAll("[data-test=split-card]");
  assert.deepEqual(rows.map((r) => r.querySelector("a")!.getAttribute("href")), ["/cards/11", "/cards/12"]);
  assert.match(rows[0]!.textContent!, /En cours/);
  assert.match(rows[1]!.textContent!, /réussie/);
  assert.match(find("[data-test=split-count]")!.textContent!, /1.*2/);
  assert.equal(find("[data-test=split-parent]"), null);
});

test("on a sub-card, a link to its parent card, its sisters listed, and itself marked current", async () => {
  const { find, findAll } = await mount(RailSplit, { split: split(), card: 11 });
  assert.equal(find("[data-test=split-parent] a")!.getAttribute("href"), "/cards/10");
  assert.match(find("[data-test=split-parent]")!.textContent!, /Mère/);
  const rows = findAll("[data-test=split-card]");
  assert.deepEqual(rows.map((r) => r.getAttribute("aria-current")), ["page", null]);
});

test("a row of the split never says the same thing twice, in either language (UX 47)", async () => {
  const said = async () => (await mount(RailSplit, { split: split(), card: 10 })).findAll(".rail-split__issue").map((r) => r.textContent!.trim());
  assert.deepEqual(await said(), ["En cours", "finie, réussie"]);
  await inLanguage("en", async () => { assert.deepEqual(await said(), ["In progress", "finished, succeeded"]); });
});

test("the sub-cards that wait for the Director are counted", async () => {
  const { find } = await mount(RailSplit, { split: split({ waiting: 1 }), card: 10 });
  assert.match(find("[data-test=split-count]")!.textContent!, /· 1 attend/);
});

test("the count of those that wait agrees in number, in French", async () => {
  const { find, set } = await mount(RailSplit, { split: split({ waiting: 1 }), card: 10 });
  assert.match(find("[data-test=split-count]")!.textContent!, /1 attend un Directeur/);
  await set({ split: split({ waiting: 2 }) });
  assert.match(find("[data-test=split-count]")!.textContent!, /2 attendent un Directeur/);
});
