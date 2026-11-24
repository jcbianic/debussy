// The journal's and the split's presenters, and the talk button, in English: the words are the catalogue's, the plurals agree at 0, 1 and 2.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import type { JournalDigestDay } from "../../utils/journal.ts";
import JournalFacts from "./JournalFacts.vue";
import SplitBand from "./SplitBand.vue";
import TalkButton from "./TalkButton.vue";

const day = (ended: { end: string }[], waits = 0): JournalDigestDay => ({ day: "2026-11-09", hours: [], facts: 1, traces: 0, roles: {}, moved: ["a", "b"], green: ["a"], not_green: [], ended, waits, longest: 7800 }) as unknown as JournalDigestDay;
const facts = async (d: JournalDigestDay) => (await mount(JournalFacts, { day: d })).find(".journal-facts")!.textContent;
const band = (done: number, waiting: number) => ({ split: { parent: 5, title: "Le graphe", done, total: 3, waiting, cards: [], columns: [] }, to: "/c/5", tone: "family" });

test("the day's facts agree with their numbers, in both languages", async () => {
  const d = day([{ end: "success" }, { end: "failure" }, { end: "failure" }], 2);
  assert.match((await facts(d))!, /2 ont bougé.*1 livrée, 2 fermées.*2 attentes, max 2 h 10/);
  await inLanguage("en", async () => {
    assert.match((await facts(d))!, /2 moved.*1 delivered, 2 closed.*2 waits, max 2 h 10/);
    assert.match((await facts(day([{ end: "success" }], 1)))!, /1 delivered.*1 wait, max/);
  });
});

test("the split's count and who waits agree with their numbers, at 0, 1 and 2, in both languages", async () => {
  const said = async () => Promise.all([[0, 0], [1, 1], [2, 2]].map(async ([done, waiting]) => (await mount(SplitBand, band(done!, waiting!))).find(".splitband__lead")!.textContent + [...(await mount(SplitBand, band(done!, waiting!))).findAll("[data-test=split-count]")].map((e) => e.getAttribute("aria-label")).join()));
  const [a, b, c] = await said();
  assert.match(a!, /Carte mère 5.*0\/3.*0 terminée sur 3/); assert.match(b!, /1\/3.*1 vous attend.*1 terminée sur 3/); assert.match(c!, /2\/3.*2 vous attendent.*2 terminées sur 3/);
  await inLanguage("en", async () => {
    const [x, y, z] = await said();
    assert.match(x!, /Mother card 5.*0\/3.*0 ended of 3/); assert.match(y!, /1\/3.*1 waits for you.*1 ended of 3/); assert.match(z!, /2\/3.*2 wait for you.*2 ended of 3/);
  });
});

test("the talk button names whom it is for, in the reader's language", async () => {
  assert.equal((await mount(TalkButton, { name: "Ravel", labelled: true })).find("button")!.getAttribute("title"), "Converser avec Ravel");
  await inLanguage("en", async () => {
    const { find } = await mount(TalkButton, { name: "Ravel", labelled: true });
    assert.equal(find("button")!.getAttribute("title"), "Talk with Ravel");
    assert.equal(find("button")!.textContent?.trim(), "Talk");
  });
});

test("the split's fold names the action and the mother card in English", async () => {
  await inLanguage("en", async () => {
    const { find, set } = await mount(SplitBand, { ...band(0, 0), folded: false });
    assert.equal(find("[data-test=split-fold]")!.getAttribute("aria-label"), "Fold the sub-cards of mother card 5");
    await set({ folded: true });
    assert.equal(find("[data-test=split-fold]")!.getAttribute("aria-label"), "Unfold the sub-cards of mother card 5");
    assert.equal(find("[data-test=split-fold]")!.textContent!.trim(), "Unfold");
  });
});
