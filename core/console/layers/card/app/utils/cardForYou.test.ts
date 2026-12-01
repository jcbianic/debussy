import { test } from "node:test";
import assert from "node:assert/strict";
import { CARD_TALK_TAB } from "./cards.ts";
import { cardForYou, cardForYouTidy, cardForYouDone, cardForYouNext } from "./cardForYou.ts";
import { DEMO, FRAMING, PR, QUESTIONS, AWAITED, WAITING, COURSE, SHELVES } from "../../test/fixtures.ts";
import type { CardDetail } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

// « À toi » : what waits for the Director, in the order of priority; the browser adds what it alone knows (an unread message of the handler, a piece not read).
const forYou = (more: Partial<CardDetail> = {}, news = { talk: false, pieces: [] as string[] }, kept: Parameters<typeof cardForYou>[3] = []) =>
  cardForYou({ course: COURSE, groups: [{ label: "", types: SHELVES }], awaited: [], waiting: [], handler: null, ...more } as never, news, FR_TONGUE, kept);

test("« À toi » lists a decision awaited, then the questions open, then a conversation that waits, then the handler's unread message, then a new piece", () => {
  const all = forYou(
    { awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING], handler: { name: "card-42", awaits: true } as never },
    { talk: true, pieces: ["framing", "pr"] },
  );
  assert.deepEqual(all.map((i) => [i.kind, i.tab]), [["decision", "demo"], ["questions", "questions"], ["conversation", CARD_TALK_TAB], ["conversation", CARD_TALK_TAB], ["piece", "framing"], ["piece", "pr"]]);
  assert.deepEqual([all[3]!.key, all[3]!.tab], ["conversation:14", CARD_TALK_TAB], "a line that waits opens the conversation, where it is a bubble");
  assert.equal(all[2]!.label, "Le handler", "the conversation says the role, not the name of the session (card-42)");
  assert.match(all[0]!.sub, /sur La démo v1 · ta décision/);
  assert.match(all[1]!.sub, /1 question ouverte/);
  const unread = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: [] });
  assert.deepEqual(unread.map((i) => [i.kind, i.tab, i.done]), [["questions", "questions", false], ["handler", CARD_TALK_TAB, false]]);   // the unread message comes after what the brick lists
  assert.equal(forYou({}, { talk: false, pieces: [] }).some((i) => i.kind === "handler" || i.kind === "piece"), false, "the server says nothing new");
});

test("a piece that already waits for an answer or a verdict is not listed a second time as new", () => {
  const list = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: ["demo", "questions", "pr"] });
  assert.deepEqual(list.map((i) => i.tab), ["demo", "questions", "pr"]);
});

test("the handler that finishes while the page is open replaces its unread message in its place, and a new entry takes its rank without moving the ones before it", () => {
  const read = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: ["pr"] });
  assert.deepEqual(read.map((i) => i.key), ["questions:questions", "handler", "piece:pr"]);
  const awaits = forYou({ handler: { name: "card-42", awaits: true } as never }, { talk: true, pieces: ["pr"] }, read);
  assert.deepEqual(awaits.map((i) => [i.key, i.done]), [["questions:questions", false], ["conversation:handler", false], ["piece:pr", false]], "the same place, not ticked read, not added at the foot");
  const first = forYou({ handler: null }, { talk: false, pieces: ["pr"] });
  const decided = forYou({ handler: { name: "card-42", awaits: true } as never, awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(decided.map((i) => i.kind), ["decision", "questions", "conversation", "piece"], "by priority: before the lower ones");
  const clicked = forYou({ handler: null, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(clicked.map((i) => [i.key, i.done]), [["questions:questions", true], ["piece:pr", false]]);
  const after = forYou({ handler: { name: "card-42", awaits: true } as never, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, clicked);
  assert.deepEqual(after.map((i) => i.key), ["questions:questions", "conversation:handler", "piece:pr"], "after the entry ticked, before the piece");
});

test("an entry once dealt with stays in its place, ticked, until the list is tidied", () => {
  const first = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: ["pr"] });
  assert.deepEqual(first.map((i) => i.key), ["questions:questions", "handler", "piece:pr"]);
  const later = forYou({ handler: { name: "card-42", awaits: false } as never, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(later.map((i) => [i.key, i.done]), [["questions:questions", true], ["handler", true], ["piece:pr", false]], "the same places, not moved up");
  assert.deepEqual(cardForYouTidy(later).map((i) => i.key), ["piece:pr"]);
  const added = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: [] }, later);
  assert.deepEqual(added.map((i) => i.key).at(-1), "decision:validation", "what comes after the entries dealt with is added after them");
});

test("a ticked entry says what became of it: open, read, answered or decided", () => {
  const item = (kind: string, tab: string) => ({ key: kind, kind, tab, label: "", sub: "", done: true }) as never;
  assert.equal(cardForYouDone(item("piece", "pr"), "pr", FR_TONGUE), "ouverte");
  assert.equal(cardForYouDone(item("piece", "pr"), "demo", FR_TONGUE), "lue");
  assert.equal(cardForYouDone(item("handler", CARD_TALK_TAB), "demo", FR_TONGUE), "lue");
  assert.equal(cardForYouDone(item("questions", "questions"), "demo", FR_TONGUE), "répondu");
  assert.equal(cardForYouDone(item("decision", "demo"), "pr", FR_TONGUE), "tranché");
});

test("the next entry of « À toi » is the next one not dealt with after the one open, going round; none when all are", () => {
  const e = (key: string, done = false) => ({ key, kind: "piece", tab: key, label: "", sub: "", done }) as never;
  assert.equal(cardForYouNext([e("a"), e("b", true), e("c")], "a"), "c");
  assert.equal(cardForYouNext([e("a"), e("b"), e("c", true)], "b"), "a", "round");
  assert.equal(cardForYouNext([e("a"), e("b")], "elsewhere"), "a");
  assert.equal(cardForYouNext([e("a", true)], "a"), null);
  assert.equal(cardForYouNext([], "a"), null);
});
