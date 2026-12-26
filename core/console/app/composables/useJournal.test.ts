import { test } from "node:test";
import assert from "node:assert/strict";
import { createApp, defineComponent, h, ref } from "vue";
import { gateway, mountComposable, nuxt, startEach, tick, settle } from "../../test/composable.ts";
import { fromTop } from "../utils/fromTop.ts";
import type { JournalLine } from "../utils/journal.ts";
import { useJournal } from "./useJournal.ts";
import { readRedrawn } from "./useRead.ts";

startEach(import.meta.url);

const line = (id: number, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", owner: "card:1", owner_name: "T", parent: "board:b", parent_name: "", kind: "state", text: "x",
  note: "", to: 0, label: "", weight: "fact", role: "moves", tone: "", state: "", state_label: "", state_rank: -1, state_ranks: 0, state_end: "", file: null, files: [], about: "", player: "", player_name: "", has_face: false, ...more,
});
const page = (ids: number[], more = false) => ({ lines: ids.map((id) => line(id)), more, day: "" });
const ids = (r: { lines: { value: JournalLine[] } }) => r.lines.value.map((l) => l.id);
const asked = () => gateway.to("GET /api/journal").map((c) => c.query);

test("it reads the page the gateway gives first, at the scope named", async () => {
  gateway.on("GET /api/journal", page([3, 4], true));
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:debussy"));
  assert.deepEqual(ids(result), [3, 4]);
  assert.equal(result.more.value, true);
  assert.deepEqual(asked(), [{ scope: "board:debussy" }]);
  await unmount();
});

test("a journal not shown reads nothing, its digest neither, and polls nothing; shown, it reads its first page and its digest", async () => {
  gateway.on("GET /api/journal", page([3, 4]));
  gateway.on("GET /api/journal/digest", { scope: "board:b" });
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:b", { poll: true, shown: () => shown.value }));
  await tick(4000);
  assert.deepEqual([gateway.to("GET /api/journal").length, gateway.to("GET /api/journal/digest").length], [0, 0]);
  assert.deepEqual(ids(result), []);
  shown.value = true;
  await settle();
  assert.deepEqual(ids(result), [3, 4]);
  assert.deepEqual([asked(), gateway.to("GET /api/journal/digest").length], [[{ scope: "board:b" }], 1]);
  await unmount();
});

test("it is busy while its first page is read, never while it is not shown", async () => {
  let answer = () => {};
  gateway.on("GET /api/journal", () => new Promise((ok) => { answer = () => ok(page([3])); }));
  gateway.on("GET /api/journal/digest", { scope: "card:1" });
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useJournal(() => "card:1", { shown: () => shown.value }));
  assert.equal(result.busy.value, false);
  shown.value = true;
  await tick(10);
  assert.equal(result.busy.value, true);
  answer();
  await settle();
  assert.deepEqual([result.busy.value, ids(result)], [false, [3]]);
  await unmount();
});

test("polled, it asks only for what is newer than the newest place and adds it, never reading the page again", async () => {
  gateway.on("GET /api/journal", page([3, 4]));
  const { result, unmount } = await mountComposable(() => useJournal(() => "*", { poll: true }));
  gateway.on("GET /api/journal", page([5]));
  await tick(2000);
  assert.deepEqual(ids(result), [3, 4, 5]);
  gateway.on("GET /api/journal", page([]));
  await tick(2000);
  assert.deepEqual(ids(result), [3, 4, 5]);
  assert.deepEqual(asked(), [{ scope: "*" }, { scope: "*", after: 4 }, { scope: "*", after: 5 }]);
  await unmount();
});

test("a move heard while its first page is still read waits for it, then asks what came after it: the page is never asked twice", async () => {
  let answer = () => {};
  gateway.on("GET /api/journal", (c: { query?: Record<string, unknown> }) => (c.query?.after ? page([5]) : new Promise((ok) => { answer = () => ok(page([3, 4])); })));
  gateway.on("GET /api/journal/digest", { scope: "*" });
  const { result, unmount } = await mountComposable(() => useJournal(() => "*", { poll: true }));
  await tick(2000);
  assert.deepEqual([asked(), result.busy.value], [[{ scope: "*" }], true]);
  answer();
  await settle();
  assert.deepEqual(ids(result), [3, 4, 5]);
  assert.deepEqual(asked(), [{ scope: "*" }, { scope: "*", after: 4 }]);
  await unmount();
});

test("a move heard while its first page is still read is not lost when that page is empty: the page is asked again", async () => {
  const answers: ((v: unknown) => void)[] = [];
  gateway.on("GET /api/journal", () => new Promise((ok) => { answers.push(ok); }));
  gateway.on("GET /api/journal/digest", { scope: "*" });
  const { result, unmount } = await mountComposable(() => useJournal(() => "*", { poll: true }));
  await tick(2000);
  answers[0]!(page([]));
  await settle();
  assert.equal(answers.length, 2);
  answers[1]!(page([1]));
  await settle();
  assert.deepEqual(ids(result), [1]);
  await unmount();
});

test("a move heard while the newer lines are read is not lost: what was written after that answer is asked next", async () => {
  gateway.on("GET /api/journal", page([1]));
  const grown = ref(1);
  const { result, unmount } = await mountComposable(() => useJournal(() => "card:1", { changed: () => grown.value }));
  let answer!: () => void;
  gateway.on("GET /api/journal", () => new Promise((done) => { answer = () => done(page([2])); }));
  grown.value = 2;
  await settle();
  grown.value = 3;
  await settle();
  gateway.on("GET /api/journal", page([3]));
  answer();
  await settle();
  assert.deepEqual([ids(result), asked().slice(1)], [[1, 2, 3], [{ scope: "card:1", after: 1 }, { scope: "card:1", after: 2 }]]);
  await unmount();
});

test("polled, a scope the gateway says does not exist is not asked for again", async () => {
  gateway.on("GET /api/journal", () => { throw gateway.failure(404, "introuvable"); });
  gateway.on("GET /api/journal/digest", () => { throw gateway.failure(404, "introuvable"); });
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:absent", { poll: true }));
  await tick(6000);
  assert.equal(asked().length, 1, "a board deleted, or never there: its page says so, and no tick asks again (the browser would log every 404)");
  assert.ok(result.failure.value);
  await unmount();
});

test("a card's page asks for the newer lines when its journal grew, and not on a tick", async () => {
  gateway.on("GET /api/journal", page([1, 2]));
  const grown = ref(2);
  const { result, unmount } = await mountComposable(() => useJournal(() => "card:1", { changed: () => grown.value }));
  await tick(6000);
  assert.equal(asked().length, 1);
  gateway.on("GET /api/journal", page([3]));
  grown.value = 3;
  await settle();
  assert.deepEqual(ids(result), [1, 2, 3]);
  assert.deepEqual(asked().at(-1), { scope: "card:1", after: 2 });
  await unmount();
});

test("a page of newer lines that says more remains is followed by the next", async () => {
  gateway.on("GET /api/journal", page([1]));
  const { result, unmount } = await mountComposable(() => useJournal(() => "*", { poll: true }));
  gateway.on("GET /api/journal", (c: { query?: Record<string, unknown> }) => (c.query?.after === 1 ? page([2, 3], true) : page([4])));
  await tick(2000);
  assert.deepEqual(ids(result), [1, 2, 3, 4]);
  await unmount();
});

test("older lines are asked for `before` the oldest place held, page after page with no cap on all of them", async () => {
  gateway.on("GET /api/journal", page([7, 8], true));
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:b"));
  gateway.on("GET /api/journal", page([5, 6], true));
  await result.older();
  assert.deepEqual(ids(result), [5, 6, 7, 8]);
  assert.equal(result.more.value, true);
  gateway.on("GET /api/journal", page([1, 2, 3, 4], false));
  await result.older();
  assert.deepEqual(ids(result), [1, 2, 3, 4, 5, 6, 7, 8]);
  assert.equal(result.more.value, false);
  assert.deepEqual(asked().slice(1), [{ scope: "board:b", before: 7 }, { scope: "board:b", before: 5 }]);
  await unmount();
});

test("a change of scope, of state or of whose lines starts again from the first page", async () => {
  gateway.on("GET /api/journal", page([3, 4], true));
  const at = ref("board:a");
  const state = ref("");
  const { result, unmount } = await mountComposable(() => useJournal(() => at.value, { state: () => state.value }));
  gateway.on("GET /api/journal", page([1, 2]));
  await result.older();
  assert.deepEqual(ids(result), [1, 2, 3, 4]);
  gateway.on("GET /api/journal", page([9]));
  at.value = "board:b";
  await settle();
  assert.deepEqual(ids(result), [9]);
  state.value = "build";
  await settle();
  result.who.value = "director";
  await settle();
  assert.deepEqual(asked().slice(-2), [{ scope: "board:b", state: "build" }, { scope: "board:b", actor: "director", state: "build" }]);
  assert.deepEqual(ids(result), [9]);
  await unmount();
});

const DIGEST = { days: [{ day: "2026-11-09", hours: Array(24).fill(0), facts: 1, traces: 0, roles: {}, moved: ["card:1"], green: [], not_green: [], ended: [], waits: 0, longest: 0 }], owners: [], waiting_now: [] };
const digests = () => gateway.to("GET /api/journal/digest").map((c) => c.query);

test("it reads the digest of its scope at the start, with no filter: the glance does not follow the state nor whose lines", async () => {
  gateway.on("GET /api/journal", page([3, 4]));
  gateway.on("GET /api/journal/digest", DIGEST);
  const state = ref("");
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:debussy", { state: () => state.value }));
  assert.deepEqual(result.digest.value, DIGEST);
  assert.deepEqual(digests(), [{ scope: "board:debussy" }]);
  state.value = "build";
  await settle();
  result.who.value = "director";
  await settle();
  assert.equal(digests().length, 1);
  await unmount();
});

test("the digest is read again only when a page of newer lines brings places, never on an empty tick", async () => {
  gateway.on("GET /api/journal", page([3, 4]));
  gateway.on("GET /api/journal/digest", DIGEST);
  const { result, unmount } = await mountComposable(() => useJournal(() => "*", { poll: true }));
  gateway.on("GET /api/journal", page([]));
  await tick(2000);
  await tick(2000);
  assert.equal(digests().length, 1);
  gateway.on("GET /api/journal", page([5]));
  gateway.on("GET /api/journal/digest", { ...DIGEST, waiting_now: [{ owner: "card:1", owner_name: "T", since: "2026-11-09T10:00:00Z", what: [] }] });
  await tick(2000);
  assert.equal(digests().length, 2);
  assert.equal(result.digest.value!.waiting_now.length, 1);
  gateway.on("GET /api/journal", page([]));
  await tick(2000);
  assert.equal(digests().length, 2);
  await unmount();
});

test("a card's page that is told its journal grew reads the digest too, once", async () => {
  gateway.on("GET /api/journal", page([1]));
  gateway.on("GET /api/journal/digest", DIGEST);
  const grown = ref(1);
  const { unmount } = await mountComposable(() => useJournal(() => "card:1", { changed: () => grown.value }));
  gateway.on("GET /api/journal", page([2]));
  grown.value = 2;
  await settle();
  assert.equal(digests().length, 2);
  await unmount();
});

test("a day asked for that is not held is read by `day`, with the days between it and what is held; a day held asks nothing", async () => {
  gateway.on("GET /api/journal", { lines: [line(10, { at: "2026-11-09T09:00:00Z" })], more: true, day: "2026-11-09" });
  gateway.on("GET /api/journal/digest", DIGEST);
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:b"));
  gateway.on("GET /api/journal", (c: { query?: Record<string, unknown> }) => (c.query?.day
    ? { lines: [line(2, { at: "2026-11-06T09:00:00Z" }), line(3, { at: "2026-11-06T10:00:00Z" })], more: true, day: "2026-11-06" }
    : { lines: [line(4, { at: "2026-11-07T09:00:00Z" }), line(5, { at: "2026-11-08T09:00:00Z" })], more: false, day: "" }));
  await result.goTo("2026-11-06");
  assert.deepEqual(ids(result), [2, 3, 4, 5, 10]);
  assert.deepEqual(asked().slice(1), [{ scope: "board:b", day: "2026-11-06" }, { scope: "board:b", after: 3 }]);
  await result.goTo("2026-11-09");
  await result.goTo("2026-11-06");
  assert.equal(asked().length, 3);
  await unmount();
});

test("older lines and a day, asked before the first page its server drew is read again, are asked beside the one that stays: no line is missing between them", async () => {
  for (const [ask, first] of [[(j: ReturnType<typeof useJournal>) => j.older(), { before: 20 }], [(j: ReturnType<typeof useJournal>) => j.goTo("2026-11-06"), { day: "2026-11-06" }]] as const) {
    gateway.calls.length = 0;
    gateway.on("GET /api/journal", page([3, 4], true));
    gateway.on("GET /api/journal/digest", DIGEST);
    const { result, unmount } = await mountComposable(() => useJournal(() => "board:b"));
    let there = () => {};
    readRedrawn([], new Promise<void>((ok) => { there = ok; }));
    const asking = ask(result);
    await settle();
    assert.equal(asked().length, 1, "nothing beside a page about to go");
    if ("before" in first) assert.equal(result.busy.value, true, "the press is seen");
    const read = nuxt.data.get("journal-board:b---all")!;
    read.data.value = page([20, 21], true);
    for (const reader of read.peers!.keys()) reader();
    gateway.on("GET /api/journal", { lines: [line(18, { at: "2026-11-06T09:00:00Z" }), line(20)], more: true, day: "" });
    there();
    await asking;
    assert.deepEqual([asked().slice(1), ids(result)], [[{ scope: "board:b", ...first }], [18, 20, 21]]);
    await unmount();
  }
});

test("polled before the first page its server drew is read again, it asks what is newer than the one that stays: no line is missing between them", async () => {
  gateway.on("GET /api/journal", ((c: { query?: { after?: number } }) => (c.query?.after ? page([]) : page([3, 4], true))) as never);
  gateway.on("GET /api/journal/digest", DIGEST);
  const { unmount } = await mountComposable(() => useJournal(() => "board:b", { poll: true }));
  let there = () => {};
  readRedrawn([], new Promise<void>((ok) => { there = ok; }));
  await tick(2000);
  assert.equal(asked().length, 1, "nothing beside a page about to go");
  const read = nuxt.data.get("journal-board:b---all")!;
  read.data.value = page([20, 21], true);
  for (const reader of read.peers!.keys()) reader();
  there();
  await settle();
  assert.deepEqual(asked().slice(1), [{ scope: "board:b", after: 21 }]);
  await unmount();
});

test("polled, a beat that comes while the newer lines are read asks nothing on top of them, nor behind them: a slow gateway is never asked without a rest", async () => {
  gateway.on("GET /api/journal", page([1]));
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:b", { poll: true }));
  let answer!: () => void;
  gateway.on("GET /api/journal", (({ query }: { query?: { after?: number } }) => (query?.after ? new Promise((done) => { answer = () => done(page([])); }) : page([1]))) as never);
  await tick(2000);
  result.who.value = "director";   // another list, whose own beat knows nothing of the read under way
  await settle();
  await tick(2000);
  assert.deepEqual(asked().slice(1), [{ scope: "board:b", after: 1 }, { scope: "board:b", actor: "director" }]);
  answer();
  await settle();
  assert.equal(asked().length, 3);
  await unmount();
});

test("a day asked for is drawn before the page is scrolled to it, however far below the lines drawn yet", async (t) => {
  gateway.on("GET /api/journal", page([1, 2]));
  const { result, unmount } = await mountComposable(() => useJournal(() => "*"));
  const days = ["2026-11-09", "2026-11-08", "2026-11-07"];
  const list = createApp(defineComponent({ setup: () => { const drawn = fromTop(() => days.length, { first: 1, step: 1 }); return () => days.slice(0, drawn.value).map((day) => h("section", { "data-test": "journal-day", "data-day": day })); } }));
  const el = document.body.appendChild(document.createElement("div"));
  list.mount(el);
  t.after(() => { list.unmount(); el.remove(); });
  const scrolled: (string | undefined)[] = [];
  t.mock.method(Element.prototype, "scrollIntoView", function (this: HTMLElement) { scrolled.push(this.dataset.day); });
  assert.equal(el.children.length, 1);
  await result.goTo("2026-11-09");
  assert.deepEqual([el.children.length, scrolled], [3, ["2026-11-09"]]);
  await unmount();
});

test("the rhythm is folded on a narrow screen and open otherwise", async () => {
  gateway.on("GET /api/journal", page([1]));
  gateway.on("GET /api/journal/digest", DIGEST);
  for (const [width, open] of [[639, false], [640, true]] as const) {
    nuxt.states.set("window-width", ref(width));
    let drawn: boolean | undefined;
    const { unmount } = await mountComposable(() => { const journal = useJournal(() => "*"); drawn = journal.rhythmOpen.value; return journal; });
    assert.equal(drawn, open, `${width} px, as the server draws it: a script would fold it under the reader's eyes`);
    await unmount();
  }
});

test("the rhythm the server drew at another window's width, or at none, is the window's own once the page is there; a window resized later leaves it as it is", async () => {
  gateway.on("GET /api/journal", page([1]));
  gateway.on("GET /api/journal/digest", DIGEST);
  const was = window.innerWidth;
  const set = (value: number) => Object.defineProperty(window, "innerWidth", { configurable: true, value });
  try {
    for (const [said, own, before, after] of [[1440, 390, true, false], [390, 1440, false, true], [null, 390, true, false], [null, 1440, true, true]] as const) {
      const width = ref<number | null>(said);   // the cookie's: what the browser's last window said, a phone's beside a desk's
      nuxt.states.set("window-width", width);
      set(own);
      let drawn: boolean | undefined;
      const { result, unmount } = await mountComposable(() => { const journal = useJournal(() => "*"); drawn = journal.rhythmOpen.value; return journal; });
      assert.deepEqual([drawn, result.rhythmOpen.value], [before, after], `said ${said}, ${own} px wide`);
      width.value = 1830 - own;
      await settle();
      assert.equal(result.rhythmOpen.value, after);
      await unmount();
    }
  } finally { set(was); }
});

test("the kinds kept go to the first page, `before`, `after` and `day`, a change of them starts again from the first page, and the digest ignores them", async () => {
  gateway.on("GET /api/journal", page([7, 8], true));
  gateway.on("GET /api/journal/digest", DIGEST);
  const kinds = ref<string[]>([]);
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:b", { poll: true, kinds: () => kinds.value }));
  gateway.on("GET /api/journal", page([5]));
  kinds.value = ["incident"];
  await settle();
  assert.deepEqual(asked().at(-1), { scope: "board:b", kind: ["incident"] });
  assert.deepEqual(ids(result), [5], "the lines of the other filter are not kept");
  gateway.on("GET /api/journal", page([3], true));
  await result.older();
  gateway.on("GET /api/journal", page([9]));
  await tick(2000);
  gateway.on("GET /api/journal", page([1]));
  await result.goTo("2026-11-01");
  const incident = ["incident"];
  assert.deepEqual(asked().slice(-4).map((q) => [q?.kind, q?.before, q?.after, q?.day]), [
    [incident, 5, undefined, undefined], [incident, undefined, 5, undefined], [incident, undefined, undefined, "2026-11-01"], [incident, undefined, 1, undefined],
  ]);
  assert.equal(digests().length, 1 + 1, "read at the start, and again once a newer page brought places: never for a filter");
  await unmount();
});

test("the first word of what says it changed is no change: a page's journal is asked once, beside it", async () => {
  gateway.on("GET /api/journal", page([3]));
  const grown = ref<number | undefined>(undefined);
  const { unmount } = await mountComposable(() => useJournal(() => "card:1", { changed: () => grown.value }));
  grown.value = 1;
  await settle();
  assert.equal(asked().length, 1);
  grown.value = 2;
  await settle();
  assert.deepEqual(asked().at(-1), { scope: "card:1", after: 3 });
  await unmount();
});
