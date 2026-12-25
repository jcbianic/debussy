import { test } from "node:test";
import assert from "node:assert/strict";
import { browserReads, hydrates, readAnswered, readReady, readRedrawn, readRule, readSoon, useRead } from "./useRead.ts";
import { usePolledRead } from "./usePolledRead.ts";
import { LEDGER, ledgerFeed } from "../utils/polling.ts";
import { sayingMark } from "../utils/serverRead.ts";
import { soon } from "../utils/soon.ts";
import { gateway, nuxt, mountComposable, settle, shallowRef, startEach, tick } from "../../test/composable.ts";

startEach(import.meta.url);

// A request's payload, as Nuxt holds it: the answers read so far, by key, and the reads that failed; and its reads (`reads`), each with
// the count of its readers, which counts the times it is read again (`executed`). `rendered()`: the page is drawn.
type Rule = ReturnType<typeof readRule>;
type App = Parameters<Rule["left"]>[0];
const app = (o: { hydrating?: boolean; data?: Record<string, unknown>; errors?: Record<string, unknown>; fixed?: Record<string, unknown>; reads?: Record<string, number> } = {}) => {
  const executed: string[] = [], drawn: (() => void)[] = [];
  const reads = Object.entries(o.reads ?? {}).map(([k, deps]) => [k, { _deps: deps, execute: async () => { executed.push(k); } }]);
  return Object.assign({ isHydrating: o.hydrating ?? false, payload: { serverRendered: true, data: o.data ?? {}, _errors: o.errors ?? {} }, static: { data: o.fixed ?? {} }, _asyncData: Object.fromEntries(reads), hook: (_: string, f: () => void) => { drawn.push(f); } } as unknown as App, { executed, rendered: () => { for (const f of drawn) f(); } });
};
const behind = () => tick(1);   // the read behind is asked once Nuxt holds the key's read
const initial = { cause: "initial" } as const;
/** A tab's rule, while the gateway's stream says its marks, on a clock the test moves. */
const open = (kept?: number) => {
  let at = 0;
  const feed = ledgerFeed();
  feed.said("1");
  return { feed, rule: readRule(false, kept, feed, () => at), later: (ms: number) => { at += ms; } };
};
/** A read whose answers the test gives (`says`), in the order they were asked. */
const asked = (key: string, outside?: boolean) => {
  const answers: ((v: unknown) => void)[] = [];
  return { key, outside, fetch: () => new Promise<unknown>((r) => { answers.push(r); }), get times() { return answers.length; }, says: async (v: unknown) => { answers.at(-1)!(v); await behind(); } };
};
/** What a page that arrives, and reads on, does with `read`: draws what the tab keeps, else asks it, joining the read under way if the rule says so. */
const arrives = (rule: Rule, tab: App, read: { key: string; fetch: () => Promise<unknown> }, more: { fresh?: boolean; polled?: boolean } = {}) => {
  const o = { polled: true, ...more };
  tab._asyncData[read.key] = { _deps: 1, execute: async () => { (tab as unknown as { executed: string[] }).executed.push(read.key); } } as unknown as App["_asyncData"][string];
  return rule.cached(o)(read.key, tab, initial) ?? rule.noted(tab, read.key, read.fetch);
};

test("on the server, a key the layout already read answers what it answered: the page that asks it again draws the same as the header", () => {
  const request = app({ data: { "instance-upkeep": { sessions: ["running"] } } });
  const kept = readRule(true).cached();
  assert.deepEqual(kept("instance-upkeep", request, initial), { sessions: ["running"] });
  assert.equal(kept("instance", request, initial), undefined, "a key not read yet is read");
  assert.equal(kept("instance-upkeep", request, { cause: "refresh:manual" }), undefined, "a refresh asked for reads");
});

test("on the server, a key asked again while its read is under way joins that read: one read per key per request", () => {
  assert.equal(readRule(true).dedupe, "defer");
  assert.equal(readRule(false).dedupe, "cancel", "in the browser the newest ask wins: a watch or the refresh after an act supersedes a read under way");
});

test("on the server, the page's reads are asked before it is set up, once each: its answer is nothing to the request until its reader takes it", async () => {
  const rule = readRule(true), request = app(), board = asked("board"), failed = asked("failed");
  rule.ahead(request, board);
  rule.ahead(request, board);
  rule.ahead(request, { ...failed, fetch: () => Promise.reject(new Error("502")) });
  await board.says("the board");
  assert.deepEqual([board.times, request.payload.data], [1, {}], "asked once, and what nobody would draw is not in the payload");
  assert.equal(await arrives(rule, request, board), "the board");
  assert.equal(board.times, 1, "the page draws the answer it finds");
  await assert.rejects(rule.noted(request, "failed", async () => 1), /502/, "a failure too: the page says it");
  const other = app();
  assert.equal(rule.cached()("board", other, initial), undefined);
  void arrives(rule, other, board);
  assert.equal(board.times, 2, "another request is another page: it reads for itself");
});

test("on the server, a key whose answer the render did not wait for is not asked again in it: the page draws the header's answer, that there is none yet; another request asks", async () => {
  const rule = readRule(true), request = app(), late = asked("connectors");
  const header = rule.noted(request, late.key, () => soon(late.fetch(), true));
  await tick(80);
  assert.deepEqual([await header, await rule.noted(request, late.key, async () => "at hand by now")], [undefined, undefined]);
  assert.equal(await rule.noted(app(), late.key, async () => "at hand"), "at hand");
});

test("on the server, what the render did not wait for is drawn as its reader's default, which the payload does not say: Nuxt takes any default it says for an answer, and the browser would not read the key", async () => {
  const rule = readRule(true), request = app(), late = asked("providers");
  const reads = async (reader: Promise<unknown>) => { request.payload.data[late.key] = await reader; return request.payload.data[late.key]; };   // what Nuxt does of each
  const header = reads(rule.noted<unknown>(request, late.key, () => soon(late.fetch(), true), undefined, () => null));
  await tick(80);
  const [name, ask] = rule.later(request, Promise.resolve(), () => late.key, () => rule.noted<unknown>(request, late.key, () => assert.fail("asked twice"), undefined, () => null));
  request.payload.data[name] = await ask();
  assert.deepEqual([await header, await reads(rule.noted<unknown>(request, late.key, async () => "at hand by now", undefined, () => null))], [null, null]);
  request.rendered();
  assert.deepEqual(request.payload.data, {});
});

test("on the server, the keys drawn on an answer of a moment ago are said, for the page to read them again, and no other", async () => {
  const said = (when: "now" | "before", answer: unknown) => sayingMark((async (_: string, o: { onResponse: ((ctx: unknown) => void)[] }) => {
    for (const hear of o.onResponse) hear({ response: { headers: new Headers(when === "before" ? { "x-debussy-past": "1" } : {}) } });
    return answer;
  }) as unknown as typeof $fetch, () => {})("/api/x");
  const rule = readRule(true), request = app(), past = rule.past(request);
  await rule.noted(request, "board", () => said("now", { cards: [] }).then((b) => ({ ...b as object })));
  await rule.noted(request, "cards", () => said("before", { cards: [] }));
  await rule.noted(request, "both", () => Promise.all([said("now", {}), said("before", {})]));
  await assert.rejects(rule.noted(request, "failed", () => Promise.reject(new Error("502"))));
  rule.ahead(request, { key: "team", fetch: () => said("before", []) });
  await behind();
  assert.deepEqual(past, ["cards", "both"], "one asked ahead that no reader draws is not said");
  await rule.noted(request, "team", async () => []);
  assert.deepEqual([past, rule.past(app())], [["cards", "both", "team"], []], "each request its own");
});

test("on the server, a read whose key another one tells is asked once that one has answered, once whoever asks, and is found under its key in the payload", async () => {
  const rule = readRule(true), request = app(), texts = asked("texts");
  let shown = "", card!: () => void;
  const read = new Promise<void>((r) => { card = r; });
  const two = [0, 1].map(() => rule.later(request, read, () => `texts-${shown}`, texts.fetch));
  const drawn = Promise.all(two.map(async ([name, ask]) => { request.payload.data[name] = await ask(); }));   // what Nuxt does of each
  assert.equal(new Set(two.map(([name]) => name)).size, 2);
  await behind();
  assert.equal(texts.times, 0, "what the card shows is not known");
  shown = "5";
  card();
  await behind();
  assert.equal(texts.times, 1);
  await texts.says("# Cadrage");
  await drawn;
  request.rendered();
  assert.deepEqual(request.payload.data, { "texts-5": "# Cadrage" });
});

test("on the server, of a key another read tells: what the request holds already is drawn, a failure is said under it, and what was not waited for is no answer", async () => {
  const rule = readRule(true), request = app({ data: { "persona-ravel": "Ravel" } }), read = Promise.resolve();
  const [, ask] = rule.later(request, read, () => "persona-ravel", () => assert.fail("asked twice"));
  assert.equal(await ask(), "Ravel");
  const [failed] = rule.later(request, read, () => "recap", async () => 1), [late] = rule.later(request, read, () => "diff", async () => undefined);
  Object.assign(request.payload, { _errors: { [failed]: "502" }, data: { ...request.payload.data, [late]: undefined } });
  request.rendered();
  assert.deepEqual([request.payload.data, request.payload._errors], [{ "persona-ravel": "Ravel" }, { recap: "502" }]);
  const said = rule.past(request);
  assert.equal(await rule.noted(request, "diff", async () => undefined), undefined);
  assert.deepEqual(said, [], "the browser asks it as it mounts: there is nothing to read again");
});

test("while the page hydrates, what the server gave no answer to is asked once the page is there, which waits for none of it", async () => {
  nuxt.hydrating = true;
  const never = new Promise<void>(() => {});
  const { result, unmount } = await mountComposable(() => { useRead("late", async () => 1); return { ready: readSoon(never) }; });
  assert.equal(nuxt.options.get("late")?.lazy, true, "asked in its setup, it would hydrate onto « reading… »");
  await result.ready;
  await unmount();
});

test("a page no server drew waits for its reads, as one reached from the console: Nuxt says it hydrates too, and its curtain would leave it half drawn", async () => {
  Object.assign(nuxt, { hydrating: true, drawn: false });
  let answer!: (v: string) => void;
  const { result, unmount } = await mountComposable(() => ({ ready: readReady(useRead("home", () => new Promise<string>((r) => { answer = r; }))), text: readSoon(new Promise(() => {})) }));
  assert.equal(nuxt.options.get("home")?.lazy, undefined, "asked in its setup");
  const drawn: string[] = [];
  for (const [name, ready] of Object.entries(result)) void ready.then(() => drawn.push(name));
  await settle();
  assert.deepEqual(drawn, []);
  answer("home");
  await settle();
  assert.deepEqual(drawn, ["ready"]);
  await tick(80);
  assert.deepEqual(drawn, ["ready", "text"]);
  await unmount();
  assert.deepEqual([hydrates(app({ hydrating: true })), hydrates(app())], [true, false]);
});

test("a page seen again waits for nothing of what it draws at once, read again behind it; it does for what another key answered, or for an answer that says nothing", async () => {
  Object.assign(nuxt, { kept: true });
  const never = () => new Promise<never>(() => {}), id = shallowRef("");
  let told!: () => void;
  for (const [key, answer] of Object.entries({ "text-1": "a text", "face-1": null })) nuxt.data.set(key, { data: shallowRef(answer), error: shallowRef(undefined) });
  const { result, unmount } = await mountComposable(() => ({
    text: readSoon(readReady(useRead("text-1", never))),
    face: readSoon(readReady(useRead("face-1", never))),
    other: readSoon(readReady(useRead(() => `text-${id.value}`, () => (id.value ? never() : Promise.resolve("none yet")))), new Promise<void>((r) => { told = r; })),
  }));
  const drawn: string[] = [];
  for (const [name, ready] of Object.entries(result)) void ready.then(() => drawn.push(name));
  await settle();
  id.value = "2";
  await settle();
  told();
  await settle();
  assert.deepEqual(drawn, ["text"]);
  await tick(80);
  assert.deepEqual(drawn.sort(), ["face", "other", "text"]);
  await unmount();
});

test("a page draws at once what the layout read for its last visit, but waits for it after an act of the tab: a read held at rest heard nothing of the act", async () => {
  const shown = shallowRef(true), answers: ((v: string) => void)[] = [];
  const { result: cards, unmount } = await mountComposable(() => usePolledRead("cards", () => new Promise<string>((r) => { answers.push(r); }), { during: () => shown.value }));
  /** The page left, then reached: whether it is drawn before the read asked for its arrival has answered, and once it has. */
  const visit = async (answer: string) => {
    shown.value = false;
    await settle();
    shown.value = true;
    const page = await mountComposable(() => ({ ready: readSoon(cards.ready) }));
    let there = false;
    void page.result.ready.then(() => { there = true; });
    await settle();
    const before = there;
    answers.at(-1)!(answer);
    await settle();
    await page.unmount();
    return [before, there, cards.data.value];
  };
  answers[0]!("one waits");
  await settle();
  assert.deepEqual(await visit("one waits still"), [true, true, "one waits still"]);
  LEDGER.acted();
  assert.deepEqual(await visit("none waits"), [false, true, "none waits"]);
  assert.deepEqual(await visit("none waits"), [true, true, "none waits"]);
  assert.equal(answers.length, 4);
  await unmount();
});

test("a page reached from the console waits a moment for what it can be shown without, once it knows what that is", async () => {
  let card!: () => void, text!: () => void;
  const { result, unmount } = await mountComposable(() => {
    useRead("text", async () => 1);
    return { soon: readSoon(new Promise<void>((r) => { text = r; }), new Promise<void>((r) => { card = r; })), late: readSoon(new Promise(() => {})) };
  });
  assert.equal(nuxt.options.get("text")?.lazy, undefined, "asked at once");
  const drawn: string[] = [];
  for (const [name, ready] of Object.entries(result)) void ready.then(() => drawn.push(name));
  await tick(79);
  assert.deepEqual(drawn, []);
  await tick(1);
  assert.deepEqual(drawn, ["late"]);
  card();
  await settle();
  text();
  await settle();
  assert.deepEqual(drawn, ["late", "soon"]);
  await unmount();
});

test("in the browser, the payload while it hydrates; then a new reader that reads at once draws the key's last answer, and the key is read again behind it", async () => {
  const kept = readRule(false).cached();
  assert.equal(kept("a", app({ hydrating: true, data: { a: 1 } }), initial), 1);
  const tab = app({ data: { a: 1 }, reads: { a: 1 } });
  assert.equal(kept("a", tab, initial), 1, "a page seen again draws at once");
  await behind();
  assert.deepEqual(tab.executed, ["a"], "and reads the key again: its answer wins");
  assert.equal(kept("b", tab, initial), undefined, "a key never read is read");
  assert.equal(kept("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "watch" }), 2);
  assert.equal(kept("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "refresh:manual" }), undefined, "a refresh reads");
});

test("in the browser, no last answer to a reader that does not read at once or draws only what it read, nor of a key whose last read failed", async () => {
  const tab = app({ data: { a: 1, b: 2 }, errors: { b: new Error("502") }, reads: { a: 1, b: 1 } });
  const rule = readRule(false);
  assert.equal(rule.cached({ immediate: false })("a", tab, initial), undefined, "a holder not shown reads nothing, and draws nothing old");
  assert.equal(rule.cached({ fresh: true })("a", tab, initial), undefined, "a page that fixes something on the first answer draws it from a read (ADR 0102's seen)");
  assert.equal(rule.cached()("b", tab, initial), undefined, "the failure is read again, never the answer before it");
  await behind();
  assert.deepEqual(tab.executed, []);
});

test("in the browser, the key read again behind is read only while a reader holds it", async () => {
  const tab = app({ data: { a: 1 }, reads: { a: 0 } });
  assert.equal(readRule(false).cached()("a", tab, initial), 1);
  await behind();
  assert.deepEqual(tab.executed, []);
});

test("in the browser, a key no reader holds any longer loses its read; its answer is kept among the last keys left, the oldest forgotten", () => {
  const tab = app({ data: { a: 1, b: 2, c: 3, d: 4 }, errors: { a: undefined }, reads: { a: 0, b: 0, c: 1, d: 0 } });
  const rule = readRule(false, 2);
  rule.left(tab, "a");
  assert.deepEqual([Object.keys(tab._asyncData), tab.payload.data], [["b", "c", "d"], { a: 1, b: 2, c: 3, d: 4 }], "the page left lets its reads go");
  rule.left(tab, "c");
  assert.deepEqual(Object.keys(tab._asyncData), ["b", "c", "d"], "a key another reader holds keeps its read");
  rule.left(tab, "b");
  rule.left(tab, "a");   // left again: the newest
  rule.left(tab, "d");
  assert.deepEqual([Object.keys(tab._asyncData), tab.payload.data, tab.payload._errors], [["c"], { a: 1, c: 3, d: 4 }, { a: undefined }], "b, the oldest left, is forgotten");
});

test("in the browser, a key read again since it was left keeps its answer when it would be forgotten", () => {
  const tab = app({ data: { a: 1, b: 2 }, reads: { a: 0, b: 0 } });
  const rule = readRule(false, 1);
  rule.left(tab, "a");
  tab._asyncData.a = { _deps: 1 } as unknown as App["_asyncData"][string];   // a new reader of « a »
  rule.left(tab, "b");
  assert.deepEqual(tab.payload.data, { a: 1, b: 2 });
});

test("in the browser, a key left before the tab's last act is read before it is drawn: the card just archived does not show on its board", () => {
  const { rule, feed } = open();
  const tab = app({ data: { a: 1, b: 2 }, reads: { a: 0, b: 0 } });
  rule.left(tab, "a");
  feed.acted();   // the tab archived a card
  rule.left(tab, "b");
  assert.equal(rule.cached()("a", tab, initial), undefined, "left before the act: read");
  assert.equal(rule.cached()("b", tab, initial), 2, "left after it: drawn at once, read behind");
});

test("in the browser, a reader's first ask joins the read under way, unless that read began before the tab's last act", async () => {
  const { rule, feed } = open();
  const tab = app();
  assert.equal(rule.first(tab, "a"), "defer", "nothing is under way: it reads");
  let answer!: (n: number) => void;
  const under = rule.noted(tab, "a", () => new Promise<number>((r) => { answer = r; }));
  assert.equal(rule.first(tab, "a"), "defer", "the shell and the page ask the boards at once: one read");
  feed.acted();
  assert.equal(rule.first(tab, "a"), "cancel", "a read begun before the act may say the state before it");
  assert.equal(rule.first(tab, "b"), "defer");
  const newer = rule.noted(tab, "a", async () => 2);
  assert.equal(rule.first(tab, "a"), "defer", "the newest read began after the act");
  answer(1);
  assert.deepEqual([await under, await newer], [1, 2]);
  await assert.rejects(rule.noted(tab, "a", async () => { throw new Error("502"); }), /502/);
  feed.acted();
  assert.equal(rule.first(tab, "a"), "defer", "a read that ended, a failure included, is under way no longer");
});

test("in the browser, what a page reads is asked before it is there: the page joins the read under way, or draws its answer and asks nothing", async () => {
  const { rule, later } = open();
  const tab = app(), board = asked("board"), cards = asked("cards");
  for (const read of [board, cards, board]) rule.ahead(tab, read);   // the pointer rests on the link, then presses it
  await board.says({ name: "Debussy" });
  later(20_000);   // he rests there
  assert.deepEqual(arrives(rule, tab, board), { name: "Debussy" }, "drawn at once");
  const joined = arrives(rule, tab, cards) as Promise<unknown>;
  await cards.says(["a card"]);
  assert.deepEqual(await joined, ["a card"]);
  assert.deepEqual([board.times, cards.times, tab.executed], [1, 1, []], "one request a key, and none again behind");
});

test("in the browser, an answer read ahead is read again once the ledger moved, behind what it draws, and before it is drawn once the tab acted", async () => {
  const { rule, feed } = open();
  const tab = app(), board = asked("board"), cards = asked("cards"), late = asked("late");
  for (const read of [board, cards]) { rule.ahead(tab, read); await read.says({ at: 1 }); }
  feed.said("2");
  assert.deepEqual(arrives(rule, tab, board), { at: 1 });
  rule.ahead(tab, late);
  feed.said("3");
  const joined = arrives(rule, tab, late) as Promise<unknown>;
  await late.says({ at: 2 });
  await behind();
  assert.deepEqual([await joined, tab.executed], [{ at: 2 }, ["board", "late"]], "what moved while it was under way, before its reader could hear it, is read too");
  feed.acted();
  assert.ok(arrives(rule, tab, cards) instanceof Promise);
  assert.equal(cards.times, 2, "the act changed what it says");
  assert.equal(rule.first(tab, "cards"), "defer");
});

test("in the browser, an answer of the ledger holds no longer than an open page's; one of nothing the mark says, or while no mark is said, holds for the arrival alone", async () => {
  const { rule, feed, later } = open();
  const tab = app(), board = asked("board"), plain = asked("plain", true);
  for (const read of [board, plain]) { rule.ahead(tab, read); await read.says({ at: 1 }); }
  later(1_999);
  arrives(rule, tab, plain, { fresh: true });
  await behind();
  assert.deepEqual([plain.times, tab.executed], [1, []], "the arrival's own, to a reader that draws no other");
  later(1);
  arrives(rule, tab, plain);
  await behind();
  assert.deepEqual(tab.executed, ["plain"]);
  assert.ok(arrives(rule, tab, plain, { fresh: true }) instanceof Promise);
  later(27_999);
  arrives(rule, tab, board);
  await behind();
  assert.deepEqual(tab.executed, ["plain"], "nothing moved: the board is as it was");
  feed.lost();
  arrives(rule, tab, board);
  await behind();
  assert.deepEqual(tab.executed, ["plain", "board"], "the stream is closed: nothing says it");
  feed.said("1");
  later(1);
  arrives(rule, tab, board);
  await behind();
  assert.deepEqual(tab.executed, ["plain", "board", "board"], "what a view judges by the time, a card late, is read again");
});

test("in the browser, a reader that does not read on has what holds read again behind it, but the arrival's own: nothing else would correct it for its whole visit", async () => {
  const { rule, later } = open();
  const tab = app(), agent = asked("agent");
  rule.ahead(tab, agent);
  await agent.says({ missing: ["a skill"] });
  later(1_999);
  assert.deepEqual(arrives(rule, tab, agent, { polled: false }), { missing: ["a skill"] });
  await behind();
  assert.deepEqual(tab.executed, [], "read for this arrival");
  later(1);
  for (const o of [{ polled: false }, { polled: false, fresh: true }]) assert.deepEqual(arrives(rule, tab, agent, o), { missing: ["a skill"] }, "drawn at once all the same");
  await behind();
  assert.deepEqual(tab.executed, ["agent", "agent"], "a folder the mark says nothing of, or a move not said yet");
});

test("in the browser, what a page seen again draws is as old as when it was asked, for its poll to count from there; what the server drew is new", async () => {
  const { rule, later } = open();
  const tab = app(), board = asked("board");
  rule.ahead(tab, board);
  await board.says({ at: 1 });
  later(29_000);
  assert.equal(rule.age("board"), 0, "nobody draws it");
  arrives(rule, tab, board);
  assert.equal(rule.age("board"), 29_000);
  void rule.noted(tab, "board", async () => ({ at: 2 }));
  assert.equal(rule.age("board"), 0, "read again");
  later(500);
  assert.deepEqual([rule.age("board"), rule.age("drawn by the server")], [500, 0]);
  tab._asyncData.board!._deps = 0;
  rule.left(tab, "board");
  assert.equal(rule.age("board"), 0, "nobody draws it any longer");
});

test("in the browser, what the server drew the page with is read again when its readers hold it, once, and left as it is where the answer says the same", async () => {
  const { rule } = open();
  const board = { cards: [1] }, limits = { max: 9 };
  const tab = app({ data: { board, limits, gone: 1 }, reads: { board: 2, limits: 1, gone: 0 } });
  rule.redrawn(tab, ["board", "limits", "gone", "never held"]);
  assert.deepEqual(tab.executed, ["board", "limits"]);
  assert.deepEqual(await rule.noted(tab, "board", async () => ({ cards: [1, 2] })), { cards: [1, 2] });
  assert.equal(await rule.noted(tab, "limits", async () => ({ max: 9 })), limits, "an editor filled with it is not filled again");
  assert.notEqual(await rule.noted(tab, "limits", async () => ({ max: 9 })), limits, "a reader's own refresh gives the answer, as ever");
});

test("in the browser, what waits for a read of this visit waits for the page its server drew on answers of a moment ago to read again, once it is there", async () => {
  const status = shallowRef("success");
  const ready = readReady(Object.assign(Promise.resolve(), { status }) as Parameters<typeof readReady>[0]);
  let there!: () => void, answered = false;
  readRedrawn([], new Promise<void>((ok) => { there = ok; }));
  void readAnswered(ready).then(() => { answered = true; });
  await settle();
  assert.equal(answered, false, "drawn, and not there yet");
  status.value = "pending";   // what `redrawn` does of a key its reader holds
  there();
  await settle();
  assert.equal(answered, false, "read again");
  status.value = "success";
  await settle();
  assert.equal(answered, true);
});

test("in the browser, an answer asked ahead before the tab's act and come after it is not drawn: it may say the state before the act", async () => {
  const { feed, rule } = open();
  const tab = app(), board = asked("board");
  rule.ahead(tab, board);
  feed.acted();
  await board.says({ archived: false });
  assert.ok(arrives(rule, tab, board) instanceof Promise);
  assert.equal(board.times, 2);
});

test("in the browser, the answers of the links only pointed at are kept apart: however many, they never push out those of the page left", async () => {
  const { rule } = open(2);
  const tab = app({ data: { board: 1, cards: 2 }, reads: { board: 0, cards: 0 } });
  for (const key of ["board", "cards"]) rule.left(tab, key);
  for (const key of ["row 1", "row 2", "row 3"]) { const row = asked(key); rule.ahead(tab, row); await row.says({ of: key }); }
  assert.deepEqual(tab.payload.data, { "board": 1, "cards": 2, "row 3": { of: "row 3" } });
  arrives(rule, tab, { key: "row 3", fetch: async () => 0 });
  tab._asyncData["row 3"]!._deps = 0;
  rule.left(tab, "row 3");   // opened, then left: among the pages'
  assert.deepEqual(tab.payload.data, { "cards": 2, "row 3": { of: "row 3" } });
});

test("in the browser, what a reader read of a key asked ahead holds as well; another key's answer, the same object, says nothing of it", async () => {
  const { rule } = open();
  const tab = app(), board = asked("board"), twin = asked("twin");
  rule.ahead(tab, board);
  rule.ahead(tab, twin);
  await board.says({ at: 1 });
  const again = rule.noted(tab, "board", async () => ({ at: 1 }), () => tab.payload.data.board as { at: number });   // the same said again: the object held is kept (`keepSame`)
  assert.equal(await again, tab.payload.data.board);
  tab.payload.data.twin = tab.payload.data.board;
  arrives(rule, tab, board);
  arrives(rule, tab, twin);
  await behind();
  assert.deepEqual(tab.executed, ["twin"]);
});

test("in the browser, a key is asked ahead only when it would be read: not one held, nor one whose answer holds, nor while the page hydrates", async () => {
  const { rule, feed } = open();
  const tab = app({ data: { held: 1 }, reads: { held: 1 } }), held = asked("held"), board = asked("board"), loading = asked("loading"), cold = asked("cold");
  rule.ahead(tab, held);
  rule.ahead(tab, board);
  await board.says({ at: 1 });
  rule.ahead(tab, board);
  rule.ahead(app({ hydrating: true }), loading);
  assert.deepEqual([held.times, board.times, loading.times], [0, 1, 0]);
  const started = app({ hydrating: true });
  started.payload.serverRendered = false;
  rule.ahead(started, cold);
  assert.equal(cold.times, 1, "a page no server drew hydrates onto nothing");
  feed.said("2");
  rule.ahead(tab, board);
  assert.equal(board.times, 2, "the ledger moved: the page would read it");
  feed.acted();
  rule.ahead(tab, board);
  assert.equal(board.times, 3, "the read under way began before the act");
});

test("in the browser, a failure asked ahead is the page's to ask again; an answer nobody came for is forgotten among the keys left", async () => {
  const { rule } = open(1);
  const tab = app({ data: { failed: 1 }, errors: { failed: new Error("502"), board: new Error("502") } });
  rule.ahead(tab, { key: "failed", fetch: () => Promise.reject(new Error("502")) });
  await behind();
  assert.equal(await arrives(rule, tab, { key: "failed", fetch: async () => 2 }), 2);
  for (const read of [asked("board"), asked("cards")]) { rule.ahead(tab, read); await read.says({ at: 1 }); }
  assert.deepEqual([tab.payload.data, Object.keys(tab.payload._errors)], [{ failed: 1, cards: { at: 1 } }, ["failed"]], "and the failure before it with it");
});

test("in the browser, that there is nothing there (404) is an answer: asked ahead, the page that arrives says it and does not ask twice; pointed at long before, or before the ledger moved, it is asked again", async () => {
  const { feed, rule, later } = open();
  const none = Object.assign(new Error("404"), { statusCode: 404 });
  let times = 0;
  const agent = { key: "agent", fetch: () => { times += 1; return Promise.reject(none); } };
  const tab = app();
  for (let pointed = 0; pointed < 2; pointed++) { rule.ahead(tab, agent); await behind(); }
  assert.equal(rule.first(tab, "agent"), "defer");
  await assert.rejects(async () => arrives(rule, tab, agent), none);
  assert.equal(times, 1);
  await assert.rejects(rule.noted(tab, "agent", agent.fetch), none);
  assert.equal(times, 2, "said once: a refresh asks");
  rule.ahead(tab, { ...agent, key: "card" });
  await behind();
  later(2_000);
  await assert.rejects(async () => arrives(rule, tab, { ...agent, key: "card" }), none);
  assert.equal(times, 4);
  rule.ahead(tab, { ...agent, key: "session" });
  await behind();
  feed.said("2");
  await assert.rejects(async () => arrives(rule, tab, { ...agent, key: "session" }), none);
  assert.equal(times, 6, "it may be there now");
});

test("in the browser, an act whose page was left before its answer reads nothing again: the next page would find a read nobody holds, and draw it for its whole visit; what another page draws is read again", async () => {
  let times = 0;
  const page = () => mountComposable(() => useRead("digest", async () => (times += 1)));
  const { result: left, unmount } = await page();
  await unmount();
  await left.refresh();
  await left.execute();
  assert.equal(times, 1);
  const { result: next, unmount: gone } = await page();
  await left.refresh();
  assert.deepEqual([times, next.data.value], [3, 3], "the reader is back before the act is answered");
  await gone();
});

const read = (key: string) => useRead(key, async () => 1);

test("596:R1 a read begun inside browserReads is not the server's", async () => {
  gateway.on("GET /x", 1);
  const { unmount } = await mountComposable(() => {
    read("outside");
    browserReads(() => read("inside"));
    browserReads(() => read("home"), true);
    browserReads(() => read("off"), false);
  });
  assert.notEqual(nuxt.options.get("outside")?.server, false, "a read outside is the server's");
  assert.equal(nuxt.options.get("inside")?.server, false);
  assert.notEqual(nuxt.options.get("home")?.server, false, "the page that draws it reads it at the server");
  assert.equal(nuxt.options.get("off")?.server, false);
  await unmount();
});

test("596:R2 browserReads gives the flag back, after a throw and when nested", async () => {
  const { unmount } = await mountComposable(() => {
    browserReads(() => { read("a"); browserReads(() => read("b")); read("c"); });
    assert.throws(() => browserReads(() => { throw new Error("no"); }), /no/);
    read("d");
    assert.equal(browserReads(() => 7), 7, "what make returns is returned");
  });
  assert.deepEqual(["a", "b", "c", "d"].map((k) => nuxt.options.get(k)?.server === false), [true, true, true, false]);
  await unmount();
});
