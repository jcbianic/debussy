import { test } from "node:test";
import assert from "node:assert/strict";
import { CARD_TALK_TAB, CARD_JOURNAL_TAB } from "./cards.ts";
import { cardForYou, cardOpening, cardOpeningNews, cardForYouNext } from "./cardForYou.ts";
import { DEMO, FRAMING, PR, QUESTIONS, AWAITED, WAITING, COURSE, SHELVES } from "../../test/fixtures.ts";
import type { CardDetail } from "./cards.ts";

const forYou = (more: Partial<CardDetail> = {}) => cardForYou({ course: COURSE, groups: [{ label: "", types: SHELVES }], awaited: [], waiting: [], handler: null, ...more } as never);

test("650:C7 « À vous » counts only what is awaited: the answers, the decisions, then the conversations that wait; never a new piece or an unread message", () => {
  const all = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING], handler: { name: "card-42", awaits: true } as never });
  assert.deepEqual(all.map((i) => [i.kind, i.tab]), [["answer", "questions"], ["decision", "demo"], ["conversation", CARD_TALK_TAB]]);
  assert.deepEqual(forYou({ handler: { name: "card-42", awaits: true } as never }).map((i) => i.kind), ["answer"], "only a `question` line of the journal is a conversation that waits");
});

test("650:C7 « À vous » and `n` go to each thing awaited in turn, a question of the talk included, and loop", () => {
  const list = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING] });
  assert.equal(cardForYouNext(list, "questions"), "demo");
  assert.equal(cardForYouNext(list, "demo"), CARD_TALK_TAB);
  assert.equal(cardForYouNext(list, CARD_TALK_TAB), "questions", "round");
  assert.equal(cardForYouNext(list, "elsewhere"), "questions");
  assert.equal(cardForYouNext([{ kind: "answer", tab: "a" }], "a"), null, "nowhere else to go");
  assert.equal(cardForYouNext([], "a"), null);
});

test("a prototype with no answer is an answer awaited", () => {
  const proto = { ...FRAMING, type: "prototype", label: "Le prototype", form: "prototype", versions: [{ ...FRAMING.versions[1]!, decision: null, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, id: 40, type: "prototype" }] }] };
  assert.deepEqual(forYou({ groups: [{ label: "", types: [FRAMING, proto] }] as never, course: [] as never }), [{ kind: "answer", tab: "prototype" }]);
});

test("a validation with no piece deposited is awaited on the journal; two such decisions are two entries", () => {
  assert.deepEqual(forYou({ groups: [{ label: "", types: [FRAMING, PR] }] as never, awaited: [{ ...AWAITED, deposits: [] }, { ...AWAITED, id: "other", deposits: [] }] }).map((i) => i.tab), [CARD_JOURNAL_TAB, CARD_JOURNAL_TAB]);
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
    const first = cardForYou(d)[0]?.tab;
    if (first && first !== CARD_JOURNAL_TAB) assert.equal(cardOpening(d, news), first, "the first thing awaited");
  });
}

test("532:H6 a card loaded directly opens on the tab the server drew, an unread message or a new piece does not move it; reached from the console it takes them", () => {
  const d = detailOf({ groups: [{ label: "", types: [FRAMING, PR] }] as never, handler: { name: "card-42", awaits: false } as never });
  const seen = { opened: true, arrived: ["framing"] };
  assert.deepEqual(cardOpeningNews(true, seen), { talk: false, pieces: [] });
  assert.equal(cardOpening(d, cardOpeningNews(true, seen)), "pr", "direct: the type deposited last, as the server drew it");
  assert.deepEqual(cardOpeningNews(false, seen), { talk: true, pieces: ["framing"] });
  assert.equal(cardOpening(d, cardOpeningNews(false, seen)), CARD_TALK_TAB, "from the console: the message not read");
});

// Card 675: the course places the prototype under the framing verdict, in the role `answer`.
const courseWith = (status: string, green = false) => COURSE.map((g) => ({ ...g, decisions: g.decisions.map((x) => (x.decision === "framing" ? { ...x, status, green, pieces: [...x.pieces, { type: "prototype", role: "answer" }, { type: "mockup", role: "answer" }] } : x)) })) as unknown as CardDetail["course"];
const awaitedCourse = courseWith("awaited");
const framingAt = (id: number, more: Partial<typeof FRAMING> = {}) => shelfOf("framing", id, more);
const protoAt = (id: number, type = "prototype") => shelfOf(type, id, { form: "prototype" });
const open = (id: number) => shelfOf("questions", id, { form: "questionnaire", open: 1 });
const verdictOnFraming = [{ ...AWAITED, id: "framing", deposits: FRAMING.versions[1]!.deposits }];
const taken = (id: number, green: boolean) => [{ id, decision: "framing", option: green ? "go" : "revise", text: "", green, note: "", at: "", actor: "director", actor_name: "director" }];
const read = (types: unknown[], more: Record<string, unknown> = {}) => detailOf({ course: awaitedCourse, groups: [{ label: "", types }] as never, outcome: "", decisions: [], card: { archived_at: null } as never, ...more });
const tabs = (d: Parameters<typeof cardForYou>[0]) => cardForYou(d).map((i) => i.tab);
const opens = (d: Parameters<typeof cardOpening>[0]) => cardOpening(d, none);

test("675:C1 a prototype comes first while the framing verdict is not taken, before the questionnaire deposited after it", () => {
  const d = read([framingAt(10), protoAt(11), open(12)]);
  assert.deepEqual(tabs(d), ["prototype", "questions"]);
  assert.equal(opens(d), "prototype");
});

test("675:C2 the framing deposited again after the answers, its verdict awaited: the prototype, then the verdict", () => {
  const d = read([framingAt(20, { awaited: true }), protoAt(11)], { awaited: verdictOnFraming });
  assert.deepEqual(tabs(d), ["prototype", "framing"]);
  assert.equal(opens(d), "prototype");
});

test("675:C3 a prototype deposited alone comes first, the decision still ahead or held", () => {
  for (const status of ["upcoming", "held"]) {
    const d = read([protoAt(11)], { course: courseWith(status) });
    assert.deepEqual(tabs(d), ["prototype"], status);
    assert.equal(opens(d), "prototype", status);
  }
});

test("675:C5 after « Réviser » the old prototype has been judged; one deposited since comes first again", () => {
  const revised = { decisions: taken(15, false), course: courseWith("taken") };
  const alone = read([framingAt(20, { awaited: true }), protoAt(11)], { ...revised, awaited: verdictOnFraming });
  assert.deepEqual(tabs(alone), ["framing"]);
  assert.equal(opens(alone), "framing");
  assert.deepEqual(tabs(read([framingAt(30, { awaited: true }), protoAt(25)], { ...revised, awaited: verdictOnFraming })), ["prototype", "framing"]);
});

test("675:C6 after « Go », on a card closed or archived, or with no verdict on the course: as before", () => {
  const pieces = [open(12), protoAt(40)];
  const before: [string, Record<string, unknown>][] = [
    ["Go", { course: courseWith("taken", true), decisions: taken(15, true) }],
    ["closed", { outcome: "success" }],
    ["archived", { card: { archived_at: "2026-12-01T00:00:00Z" } }],
    ["under no decision", { course: COURSE }],
  ];
  for (const [name, more] of before) assert.deepEqual(tabs(read(pieces, more)), ["questions", "prototype"], name);
});

test("675:C9 two types of prototype both come first, the one deposited last first", () => {
  assert.deepEqual(tabs(read([open(30), protoAt(11), protoAt(21, "mockup")])), ["mockup", "prototype", "questions"]);
});
