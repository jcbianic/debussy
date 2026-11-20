// The board page's presenters in English: the words are the catalogue's, the plurals agree, the data stays as the instance wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { BoardDetail, BoardWatch } from "../../utils/boards.ts";
import Capacity from "./Capacity.vue";
import NewCard from "./NewCard.vue";
import Remove from "./Remove.vue";
import Routines from "./Routines.vue";
import Rail from "./Rail.vue";
import ToDecide from "./ToDecide.vue";
import Line from "./Line.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("a board's capacity, its places and its pause are said in English", async () => {
  const turns = { capacity: 3, active: [1, 2], queue: [4], paused: true };
  await inLanguage("en", async () => {
    const { find } = await mount(Capacity, { turns, awaiting: [2], busy: false });
    assert.equal(text(find, "[data-test=board-capacity-text]"), "Paused · 2 / 3 active · 1 in line");
    assert.equal(find("[data-test=board-capacity-pause]")!.getAttribute("aria-label"), "Resume the board");
    assert.equal(find("[data-test=board-capacity-less]")!.getAttribute("aria-label"), "One card fewer (0: no limit)");
    assert.equal(find("[data-test=board-capacity-slot]")!.getAttribute("aria-label"), "Card 1");
  });
});

test("a new card's form says its words in English, the default button and title too, a post's board asking for a request", async () => {
  await inLanguage("en", async () => {
    const form = { title: "", brief: "", type: "", ask: { to: "", picks: {} } };
    const { find } = await mount(NewCard, { open: true, form, busy: false, error: "", born: "To do" });
    assert.match(text(find, "button"), /^New card$/);   // the default button is the reader's language's
    const post = await mount(NewCard, { open: false, form, busy: false, error: "", trigger: "New request", title: "New request" });
    assert.match(text(post.find, "button"), /^New request$/);   // a trigger given is kept as it is
  });
});

test("the deletion's confirmation is a sentence in English with the name and what goes, and its cards agree", async () => {
  await inLanguage("en", async () => {
    for (const [cards, said] of [[0, "no card"], [1, "1 card"], [2, "2 cards"]] as const) {
      const { unmount } = await mount(Remove, { board: { id: "flux", name: "Flux" }, removal: { board: "flux", name: "Flux", cards }, busy: false, error: "", open: true, typed: "" });
      const says = document.querySelector("[data-test=board-remove-says]")!.textContent!.replace(/\s+/g, " ").trim();
      assert.match(says, new RegExp(`^Deleting Flux takes away ${said}, with journals, deposits and files`));
      unmount();
    }
  });
});

test("a routine says in English when it runs, what holds it and when it last opened a card; what the brick wrote stays", async () => {
  const declared = { id: "hygiene", label: "Hygiène d'architecture", every: 120, title: "T", type: "", brief: "", quota: "", places: 2 };
  const now = Date.parse("2026-11-10T10:18:00Z");
  const waiting = { routine: declared, on: true, card: 12, last_at: "2026-11-10T10:00:00Z", next_at: "2026-11-10T10:30:00Z", held: "waiting", why: "" };
  const off = { routine: { ...declared, id: "vite", label: "Vite" }, on: false, card: 0, last_at: "", next_at: "", held: "quota", why: "le quota dépasse « ok »" };
  await inLanguage("en", async () => {
    const { find } = await mount(Routines, { board: "flux", routines: [waiting, off], now, busy: false, failure: "" });
    const r = "[data-test=board-routine-hygiene]";
    assert.equal(text(find, `${r} .board-routine__head .num`), "every 2 h");
    assert.equal(text(find, `${r} [data-test=board-routine-held]`), "Waiting");
    assert.equal(text(find, `${r} [data-test=board-routine-asks]`), "Asks: 2 free places");
    assert.equal(text(find, `${r} [data-test=board-routine-next]`), "next in 12 min");
    assert.equal(text(find, `${r} [data-test=board-routine-last]`), "Last card: no. 12 · 18 min ago");
    assert.equal(text(find, "[data-test=board-routine-vite] [data-test=board-routine-next]"), "le quota dépasse « ok »");
    assert.equal(text(find, "[data-test=board-routine-vite] [data-test=board-routine-never]"), "No card opened yet.");
    assert.equal(text(find, "[data-test=board-routine-vite] [data-test=board-routine-switch]"), "Switch back on");
  });
});

test("the header's pill counts what is to decide and the answers, each agreeing, at 0, 1 and 2", async () => {
  await inLanguage("en", async () => {
    const said = async (verdicts: number, answers: number) => text((await mount(ToDecide, { verdicts, answers, first: { id: 1, board: "flux", title: "x" } })).find, "[data-test=board-to-decide]");
    assert.deepEqual([await said(3, 0), await said(0, 1), await said(2, 2)], ["3 to decide", "1 answer", "2 to decide · 2 answers"]);
  });
});

test("the rail says the watch and its cards in English, the unsaid ones agreeing with their number", async () => {
  const detail = { board: { id: "flux", name: "Flux", updated_at: "2026-01-01T10:00:00Z", watch: {}, steward: null, types: [], states: [], activity: { first: "", late: 5 }, issues: [], repositories: [] }, definition: "", steward: null, conversations: [], sessions: [], journal: [] } as unknown as BoardDetail;
  const watch = (unsaid: number[]): BoardWatch => ({ keepers: [{ name: "task-1", cards: [{ id: 3, title: "Garde", state: "doing", since: "2026-11-10T10:00:00Z", told_at: "", n: 0, tries: 2, asks: true }] }], unsaid } as unknown as BoardWatch);
  await inLanguage("en", async () => {
    const one = await mount(Rail, { detail, watch: watch([4]) });
    assert.match(text(one.find, "[data-test=board-facts]"), /Definition[\s\S]*Delay\s*after 5 min waiting for the Director/);
    assert.match(text(one.find, "[data-test=board-watch-card]"), /doing · stopped since[\s\S]*not reported yet · the Director is being asked/);
    assert.equal(text(one.find, "[data-test=board-watch-unsaid]"), "1 card stopped, not reported yet");
    assert.equal(text((await mount(Rail, { detail, watch: watch([4, 5]) })).find, "[data-test=board-watch-unsaid]"), "2 cards stopped, not reported yet");
  });
});

test("what waits on a board is grouped in English, the rank and the date as the page says them", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Line, { board: "flux", cards: [{ card: 7, title: "Une carte", reason: "capacity", rank: 2, since: "2026-11-10T10:00:00Z" }] });
    assert.match(text(find, "[data-test=board-line]"), /Board full\s*no\. 2\s*Une carte\s*since/);
  });
});
