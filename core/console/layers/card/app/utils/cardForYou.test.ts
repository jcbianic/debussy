import { test } from "node:test";
import assert from "node:assert/strict";
import { CARD_TALK_TAB, CARD_JOURNAL_TAB } from "./cards.ts";
import { cardForYou, cardOpening, cardOpeningNews, cardForYouTidy, cardForYouDone, cardForYouNext } from "./cardForYou.ts";
import { DEMO, FRAMING, PR, QUESTIONS, AWAITED, WAITING, COURSE, SHELVES } from "../../test/fixtures.ts";
import type { CardDetail } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const forYou = (more: Partial<CardDetail> = {}, news = { talk: false, pieces: [] as string[] }, kept: Parameters<typeof cardForYou>[3] = []) =>
  cardForYou({ course: COURSE, groups: [{ label: "", types: SHELVES }], awaited: [], waiting: [], handler: null, ...more } as never, news, FR_TONGUE, kept);

test("« À vous » lists the answers open, then a decision awaited, then the conversations that wait, then the handler's unread message, then a new piece", () => {
  const all = forYou(
    { awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING], handler: { name: "card-42", awaits: true } as never },
    { talk: true, pieces: ["framing", "pr"] },
  );
  assert.deepEqual(all.map((i) => [i.kind, i.tab]), [["answer", "questions"], ["decision", "demo"], ["conversation", CARD_TALK_TAB], ["handler", CARD_TALK_TAB], ["piece", "framing"], ["piece", "pr"]]);
  assert.deepEqual([all[2]!.key, all[2]!.tab], ["conversation:14", CARD_TALK_TAB], "a line that waits opens the conversation, where it is a bubble");
  assert.equal(all[3]!.label, "Le handler", "the conversation says the role, not the name of the session (card-42)");
  assert.equal(all[3]!.sub, "attend votre réponse");
  assert.match(all[1]!.sub, /sur La démo v1 · votre décision/);
  assert.match(all[0]!.sub, /1 question ouverte/);
  const unread = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: [] });
  assert.deepEqual(unread.map((i) => [i.kind, i.tab, i.done, i.sub]), [["answer", "questions", false, "1 question ouverte"], ["handler", CARD_TALK_TAB, false, "a écrit"]]);
  assert.equal(forYou({}, { talk: false, pieces: [] }).some((i) => i.kind === "handler" || i.kind === "piece"), false, "the server says nothing new");
});

test("the handler that has spoken and is read once waits for nothing: only a `question` line of the journal is a conversation that waits", () => {
  assert.deepEqual(forYou({ handler: { name: "card-42", awaits: true } as never }, { talk: false, pieces: [] }).map((i) => i.kind), ["answer"]);
  assert.deepEqual(forYou({ waiting: [WAITING] }, { talk: false, pieces: [] }).map((i) => i.kind), ["answer", "conversation"]);
});

test("a piece that already waits for an answer or a verdict is not listed a second time as new", () => {
  const list = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: ["demo", "questions", "pr"] });
  assert.deepEqual(list.map((i) => i.tab), ["questions", "demo", "pr"]);
});

test("a prototype with no answer is an answer awaited, listed", () => {
  const proto = { ...FRAMING, type: "prototype", label: "Le prototype", form: "prototype", versions: [{ ...FRAMING.versions[1]!, decision: null, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, id: 40, type: "prototype" }] }] };
  const list = forYou({ groups: [{ label: "", types: [FRAMING, proto] }] as never, course: [] as never });
  assert.deepEqual(list.map((i) => [i.kind, i.tab, i.sub]), [["answer", "prototype", "à essayer"]]);
});

test("the handler that finishes while the page is open replaces its unread message in its place, and a new entry takes its rank without moving the ones before it", () => {
  const read = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: ["pr"] });
  assert.deepEqual(read.map((i) => i.key), ["answer:questions", "handler", "piece:pr"]);
  const awaits = forYou({ handler: { name: "card-42", awaits: true } as never }, { talk: true, pieces: ["pr"] }, read);
  assert.deepEqual(awaits.map((i) => [i.key, i.done, i.sub]), [["answer:questions", false, "1 question ouverte"], ["handler", false, "attend votre réponse"], ["piece:pr", false, "v2 nouvelle"]], "the same place, not ticked read, not added at the foot");
  const first = forYou({ handler: null }, { talk: false, pieces: ["pr"] });
  const decided = forYou({ handler: { name: "card-42", awaits: true } as never, awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(decided.map((i) => i.kind), ["answer", "decision", "conversation", "piece"], "by priority: before the lower ones");
  const clicked = forYou({ handler: null, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(clicked.map((i) => [i.key, i.done]), [["answer:questions", true], ["piece:pr", false]]);
  const after = forYou({ handler: { name: "card-42", awaits: true } as never, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: true, pieces: ["pr"] }, clicked);
  assert.deepEqual(after.map((i) => i.key), ["answer:questions", "handler", "piece:pr"], "after the entry ticked, before the piece");
});

test("an entry once dealt with stays in its place, ticked, until the list is tidied", () => {
  const first = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: ["pr"] });
  assert.deepEqual(first.map((i) => i.key), ["answer:questions", "handler", "piece:pr"]);
  const later = forYou({ handler: { name: "card-42", awaits: false } as never, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(later.map((i) => [i.key, i.done]), [["answer:questions", true], ["handler", true], ["piece:pr", false]], "the same places, not moved up");
  assert.deepEqual(cardForYouTidy(later).map((i) => i.key), ["piece:pr"]);
  const added = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: [] }, later);
  assert.deepEqual(added.map((i) => i.key).at(-1), "decision:validation", "what comes after the entries dealt with is added after them");
});

test("a ticked entry says what became of it: open, read, answered or decided", () => {
  const item = (kind: string, tab: string) => ({ key: kind, kind, tab, label: "", sub: "", done: true }) as never;
  assert.equal(cardForYouDone(item("piece", "pr"), "pr", FR_TONGUE), "ouverte");
  assert.equal(cardForYouDone(item("piece", "pr"), "demo", FR_TONGUE), "lue");
  assert.equal(cardForYouDone(item("handler", CARD_TALK_TAB), "demo", FR_TONGUE), "lue");
  assert.equal(cardForYouDone(item("answer", "questions"), "demo", FR_TONGUE), "répondu");
  assert.equal(cardForYouDone(item("decision", "demo"), "pr", FR_TONGUE), "tranché");
});

test("the next entry of « À vous » is the next one not dealt with after the one open, going round; none when all are", () => {
  const e = (key: string, done = false) => ({ key, kind: "piece", tab: key, label: "", sub: "", done }) as never;
  assert.equal(cardForYouNext([e("a"), e("b", true), e("c")], "a"), "c");
  assert.equal(cardForYouNext([e("a"), e("b"), e("c", true)], "b"), "a", "round");
  assert.equal(cardForYouNext([e("a"), e("b")], "elsewhere"), "a");
  assert.equal(cardForYouNext([e("a", true)], "a"), null);
  assert.equal(cardForYouNext([], "a"), null);
});

const shelfOf = (type: string, id: number, more: Partial<typeof FRAMING> = {}) => ({ ...FRAMING, type, label: type, count: 1, awaited: false, versions: [{ ...FRAMING.versions[1]!, decision: null, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, id, type }] }], ...more });
const PROTO = shelfOf("prototype", 40, { form: "prototype" });
const verdict = [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }];
const none = { talk: false, pieces: [] as string[] };
const OPENINGS: [string, Partial<CardDetail>, { talk: boolean; pieces: string[] }, string][] = [
  ["framing, nothing deposited", { groups: [{ label: "", types: [shelfOf("framing", 0, { count: 0, versions: [] })] }] as never }, none, "echange"],
  ["a session asks a `question` in the journal", { groups: [{ label: "", types: [FRAMING] }] as never, waiting: [WAITING] }, none, "echange"],
  ["the handler waits for an answer and its message is not read", { groups: [{ label: "", types: [FRAMING] }] as never, handler: { name: "card-42", awaits: true } as never }, { talk: true, pieces: [] }, "echange"],
  ["the handler waits for an answer, read: it counts for nothing", { groups: [{ label: "", types: [FRAMING, PR] }] as never, handler: { name: "card-42", awaits: true } as never }, none, "pr"],
  ["a questionnaire is open", { groups: [{ label: "", types: [FRAMING, QUESTIONS] }] as never }, none, "questions"],
  ["a prototype with no answer", { groups: [{ label: "", types: [FRAMING, PROTO] }] as never }, none, "prototype"],
  ["a prototype overtaken by a later deposit asks nothing", { groups: [{ label: "", types: [PROTO, shelfOf("demo", 41)] }] as never }, none, "demo"],
  ["the framing verdict is awaited", { groups: [{ label: "", types: [{ ...FRAMING, awaited: true }] }] as never, awaited: [{ ...AWAITED, id: "framing", deposits: FRAMING.versions[1]!.deposits }] }, none, "framing"],
  ["nothing waits: the last deposit", { groups: [{ label: "", types: [FRAMING, PR] }] as never }, none, "pr"],
  ["a validation with its before / after", { groups: [{ label: "", types: [FRAMING, DEMO] }] as never, awaited: verdict }, none, "demo"],
  ["a validation without before / after: the talk, not the journal", { groups: [{ label: "", types: [FRAMING, PR] }] as never, awaited: [{ ...AWAITED, deposits: [] }] }, none, "echange"],
  ["only an unread message of the handler", { groups: [{ label: "", types: [FRAMING, PR] }] as never, handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: [] }, "echange"],
  ["a verdict and a `question` at once: the verdict's piece", { groups: [{ label: "", types: [FRAMING, DEMO] }] as never, awaited: verdict, waiting: [WAITING] }, none, "demo"],
  ["the answer before the verdict", { groups: [{ label: "", types: [{ ...FRAMING, awaited: true }, QUESTIONS] }] as never, awaited: [{ ...AWAITED, id: "framing", deposits: FRAMING.versions[1]!.deposits }] }, none, "questions"],
  ["a new card: no deposit, nothing waits", { groups: [{ label: "", types: [] }] as never }, none, "echange"],
  ["a first visit: the piece new earliest in the course", { groups: [{ label: "", types: [FRAMING, PR] }] as never }, { talk: false, pieces: ["pr", "framing"] }, "framing"],
];
const detailOf = (more: Partial<CardDetail>) => ({ course: COURSE, awaited: [], waiting: [], handler: null, groups: [], ...more }) as never;

for (const [name, more, news, tab] of OPENINGS) {
  test(`opens on ${tab}: ${name}`, () => {
    const d = detailOf(more);
    assert.equal(cardOpening(d, news), tab);
    const list = cardForYou(d, news, FR_TONGUE);
    if (list.length && list[0]!.tab !== CARD_JOURNAL_TAB) assert.equal(cardOpening(d, news), list[0]!.tab, "the first entry of « À vous »");
  });
}

test("a verdict and a `question` at once: the verdict first, then `n` leads to the talk", () => {
  const d = detailOf({ groups: [{ label: "", types: [FRAMING, DEMO] }] as never, awaited: verdict, waiting: [WAITING] });
  assert.equal(cardForYouNext(cardForYou(d, none, FR_TONGUE), "demo"), CARD_TALK_TAB);
});

test("a validation with no piece deposited is the first entry of « À vous », on the journal; two such decisions are two entries", () => {
  const d = detailOf({ groups: [{ label: "", types: [FRAMING, PR] }] as never, awaited: [{ ...AWAITED, deposits: [] }, { ...AWAITED, id: "other", deposits: [] }] });
  const list = cardForYou(d, none, FR_TONGUE);
  assert.deepEqual(list.map((i) => [i.kind, i.tab]), [["decision", "journal"], ["decision", "journal"]]);
  assert.match(list[0]!.label, /Validation/);
  assert.equal(list[0]!.sub, "au journal · votre décision");
});

test("532:H6 a card loaded directly opens on the tab the server drew, an unread message or a new piece does not move it; reached from the console it takes them", () => {
  const d = detailOf({ groups: [{ label: "", types: [FRAMING, PR] }] as never, handler: { name: "card-42", awaits: false } as never });
  const seen = { opened: true, arrived: ["framing"] };
  assert.deepEqual(cardOpeningNews(true, seen), { talk: false, pieces: [] });
  assert.equal(cardOpening(d, cardOpeningNews(true, seen)), "pr", "direct: the type deposited last, as the server drew it");
  assert.deepEqual(cardOpeningNews(false, seen), { talk: true, pieces: ["framing"] });
  assert.equal(cardOpening(d, cardOpeningNews(false, seen)), CARD_TALK_TAB, "from the console: the message not read");
});

test("the handler of a card that is over is not said to wait: it wrote (UX 46)", () => {
  const said = (outcome: string) => forYou({ handler: { name: "card-42", awaits: true } as never, outcome } as never, { talk: true, pieces: [] }).find((i) => i.kind === "handler")!.sub;
  assert.deepEqual([said(""), said("success")], ["attend votre réponse", "a écrit"]);
});

test("on another Director's card the handler awaits their answer, by name, in both languages, never « votre » (UX 98)", () => {
  const d = detailOf({ handler: { name: "card-42", awaits: true } as never, for_reader: false, card: { director_name: "Théo Marchand" } as never });
  const said = (language: "fr" | "en") => cardForYou(d, { talk: true, pieces: [] }, tongueOf(language)).find((i) => i.kind === "handler")!.sub;
  assert.deepEqual([said("fr"), said("en")], ["attend la réponse de Théo Marchand", "awaits Théo Marchand's answer"]);
});
