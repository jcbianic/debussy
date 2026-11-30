import { test } from "node:test";
import assert from "node:assert/strict";
import { CARD_TALK_TAB, CARD_JOURNAL_TAB } from "./cards.ts";
import { cardCourseRows, cardCourseStep, cardForYou, cardForYouTidy, cardForYouDone, cardForYouNext } from "./cardCourse.ts";
import { DEMO, FRAMING, PR, QUESTIONS, AWAITED, WAITING, COURSE, SHELVES, COURSE_AWAITS as awaits, courseStep as step, COURSE_TAKEN as taken } from "../../test/fixtures.ts";
import type { CardCourseRow } from "./cardCourse.ts";
import type { CardDetail } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const frieze = (more = {}) => cardCourseRows({ course: COURSE, groups: [{ label: "", types: SHELVES }], ...more });

const named = (rows: CardCourseRow[]) => rows.map((r) => `${r.kind}:${r.kind === "stage" ? r.stage : r.kind === "decision" ? r.decision : r.kind === "heading" ? r.section : r.tab}`);

// « À toi » : what waits for the Director, in the order of priority; the browser adds what it alone knows (an unread message of the handler, a piece not read).
const forYou = (more: Partial<CardDetail> = {}, news = { talk: false, pieces: [] as string[] }, kept: Parameters<typeof cardForYou>[3] = []) =>
  cardForYou({ course: COURSE, groups: [{ label: "", types: SHELVES }], awaited: [], waiting: [], handler: null, ...more } as never, news, FR_TONGUE, kept);

test("the frieze draws the course in order: the pieces to answer under « Interactif » just before their decision, the others after it; the result stage is one block with its decision; « Observabilité » at the foot", () => {
  assert.deepEqual(named(frieze()), [
    "stage:framing", "heading:interactive", "piece:questions", "decision:framing", "piece:framing", "stage:build",
    "stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr",
    "heading:observability", "tool:echange", "tool:journal", "tool:timeline",
  ]);
  assert.deepEqual(frieze().filter((r) => r.kind === "piece" || r.kind === "tool").map((r) => [r.tab, r.section]).filter(([, s]) => s), [["questions", "interactive"], ["echange", "observability"], ["journal", "observability"], ["timeline", "observability"]]);
});

test("the free pieces of the stage before a decision (the plan, the architecture) are drawn under that decision, after the piece it judges; the group to answer opens the stage", () => {
  const plan = { ...PR, type: "plan", label: "Le plan" }, archi = { ...PR, type: "archi", label: "L'architecture" };
  const course = COURSE.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }, { type: "archi", role: "free" }] } : g));
  const rows = named(frieze({ course, groups: [{ label: "", types: [...SHELVES, plan, archi] }] } as never));
  assert.deepEqual(rows.slice(0, 8), ["stage:framing", "heading:interactive", "piece:questions", "decision:framing", "piece:framing", "piece:plan", "piece:archi", "stage:build"]);
  assert.equal(new Set(rows).size, rows.length, "none twice");
  const toResult = COURSE.filter((g) => g.stage !== "build").map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }] } : g));
  assert.deepEqual(named(frieze({ course: toResult, groups: [{ label: "", types: [...SHELVES, plan] }] } as never)).slice(0, 3), ["stage:framing", "piece:plan", "stage:validation"], "before a result stage, they stay in their stage");
});

test("a type with no decision (large, quick) and a card on no board draw each piece once, none lost, with the foot", () => {
  const flat = [{ stage: "framing", label: "Cadrage", status: "current", seconds: 0, result: false, decisions: [], pieces: [{ type: "framing", role: "entry" }, { type: "questions", role: "free" }], steps: [step("framing", "current")] }];
  const rows = named(frieze({ course: flat } as never));
  assert.deepEqual(rows.slice(0, 3), ["stage:framing", "piece:framing", "piece:questions"]);
  assert.equal(new Set(rows).size, rows.length, "no duplicate line");
  assert.ok(!rows.includes("heading:interactive"));
  assert.deepEqual(named(frieze({ course: [] })), ["piece:framing", "piece:questions", "piece:demo", "piece:pr", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
});

test("a type deposited that the course does not place is still a line, before the foot; a card with no course has the deposited types, then the foot", () => {
  const other = { ...PR, type: "notes", label: "Les notes" };
  assert.deepEqual(named(frieze({ groups: [{ label: "", types: [...SHELVES, other] }] })).slice(-6), ["piece:pr", "piece:notes", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
  assert.deepEqual(named(frieze({ course: [], groups: [{ label: "", types: [FRAMING, { ...other, count: 0, versions: [] }] }] })), ["piece:framing", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);   // nothing deposited, nothing to open
});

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

test("no title for an empty group; the pieces to answer keep the board's order, the prototype before the questions; in the result stage the group to answer comes after the stage's pieces and before the diamond, and no piece is after a diamond", () => {
  const noAnswer = COURSE.map((g) => ({ ...g, decisions: g.decisions.map((x) => ({ ...x, pieces: x.pieces.filter((p) => p.role !== "answer") })) }));
  assert.ok(!named(frieze({ course: noAnswer } as never)).includes("heading:interactive"));
  const proto = { ...PR, type: "prototype", label: "Le prototype", count: 0, versions: [] };
  const both = COURSE.map((g) => ({ ...g, decisions: g.decisions.map((x) => (x.decision === "framing" ? { ...x, pieces: [{ type: "framing", role: "judged" }, { type: "prototype", role: "answer" }, { type: "questions", role: "answer" }] } : x)) }));
  const rows = named(frieze({ course: both, groups: [{ label: "", types: [...SHELVES, proto] }] } as never));
  assert.deepEqual(rows.slice(1, 5), ["heading:interactive", "piece:prototype", "piece:questions", "decision:framing"]);
  const validation = COURSE.map((g) => (g.result ? { ...g, decisions: [{ ...awaits, pieces: [{ type: "demo", role: "judged" }, { type: "prototype", role: "answer" }] }] } : g));
  const tail = named(frieze({ course: validation, groups: [{ label: "", types: [...SHELVES, proto] }] } as never));
  assert.deepEqual(tail.slice(tail.indexOf("stage:validation")), ["stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr", "heading:interactive", "piece:prototype", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
  assert.ok(!tail.slice(tail.indexOf("stage:validation")).some((r) => r.startsWith("decision:")), "the decision is the stage's own line");
  const two = COURSE.map((g) => (g.result ? { ...g, decisions: [awaits, { ...awaits, decision: "landing", label: "Atterrissage", pieces: [] }] } : g));
  const many = named(frieze({ course: two } as never));
  assert.deepEqual(many.slice(many.indexOf("stage:validation"), -4), ["stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr", "decision:validation", "decision:landing"], "with several decisions, the diamonds close the stage");
  const merged = frieze().find((r) => r.kind === "stage" && r.stage === "validation") as Extract<CardCourseRow, { kind: "stage" }>;
  assert.deepEqual(merged.decision, { decision: "validation", label: "Validation", status: "awaited", option: "" });
  assert.equal((frieze().find((r) => r.kind === "stage" && r.stage === "build") as Extract<CardCourseRow, { kind: "stage" }>).decision, null, "an ordinary stage keeps its diamond before it");
});

test("each line of the frieze says what the data says: a piece awaits, is decided, or is expected / optional while not deposited; what is to come is dotted", () => {
  const rows = frieze();
  const piece = (tab: string) => rows.find((r) => r.kind === "piece" && r.tab === tab) as Extract<CardCourseRow, { kind: "piece" }>;
  assert.equal(piece("framing").state, "decided");   // judged by a decision taken
  assert.equal(piece("questions").state, "awaits");   // open questions
  assert.equal(piece("questions").answered, "1/2");
  assert.equal(piece("demo").state, "awaits");   // the validation awaits on it
  assert.deepEqual([piece("demo").version, piece("demo").at], [1, DEMO.versions[0]!.deposits.at(-1)!.at]);
  const pr = { ...PR, count: 0, versions: [] };
  const empty = frieze({ groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, pr] }] });
  assert.equal((empty.find((r) => r.kind === "piece" && r.tab === "pr") as Extract<CardCourseRow, { kind: "piece" }>).state, "expected");   // asked for to enter a state
  const optional = frieze({ course: [{ ...COURSE[0]!, pieces: [{ type: "pr", role: "free" }] }], groups: [{ label: "", types: [pr] }] } as never);
  assert.equal((optional.find((r) => r.kind === "piece") as Extract<CardCourseRow, { kind: "piece" }>).state, "optional");
  const decision = (id: string) => rows.find((r) => r.kind === "decision" && r.decision === id) as Extract<CardCourseRow, { kind: "decision" }>;
  assert.deepEqual([decision("framing").status, decision("framing").option], ["taken", "Go"]);
  assert.equal((rows.find((r) => r.kind === "stage" && r.stage === "validation") as Extract<CardCourseRow, { kind: "stage" }>).decision?.status, "awaited");
  const ahead = frieze({ course: [{ ...COURSE[0]!, status: "current" }, { ...COURSE[1]!, status: "never", decisions: [{ ...taken, status: "upcoming", option: "", option_label: "" }] }, { ...COURSE[2]!, status: "never", decisions: [{ ...awaits, status: "upcoming" }] }] } as never);
  assert.deepEqual(ahead.filter((r) => r.future).map((r) => r.key), ["heading:interactive:framing", "piece:questions", "decision:framing", "piece:framing", "stage:build", "stage:validation", "piece:demo", "piece:pr"]);
});

test("a stage names the state the card waits in when it holds several and the card is not at the first; none otherwise", () => {
  const at = (state: string) => (frieze({ course: [{ ...COURSE[2]!, steps: [step("validation", state === "validation" ? "current" : "visited"), step("landing", state === "landing" ? "current" : "never")] }] } as never).find((r) => r.kind === "stage") as Extract<CardCourseRow, { kind: "stage" }>).waiting;
  assert.equal(at("validation"), "");
  assert.equal(at("landing"), "landing");
});

test("`[` and `]` go to the previous and the next line of the frieze that opens a view, in the order of the frieze, the Échange among them; at its ends they stay, from a view it does not hold they enter it", () => {
  const rows = frieze();
  const tabs = rows.flatMap((r) => (r.kind === "piece" || r.kind === "tool" ? [r.tab] : []));
  assert.deepEqual(tabs, ["questions", "framing", "demo", "diff", "metrics", "pr", "echange", "journal", "timeline"]);
  assert.equal(cardCourseStep(rows, "questions", 1), "framing");
  assert.equal(cardCourseStep(rows, "demo", -1), "framing");
  assert.equal(cardCourseStep(rows, "questions", -1), null);
  assert.equal(cardCourseStep(rows, "pr", 1), "echange", "the Échange is in the frieze");
  assert.equal(cardCourseStep(rows, "echange", 1), "journal");
  assert.equal(cardCourseStep(rows, "echange", -1), "pr");
  assert.equal(cardCourseStep(rows, "timeline", 1), null);
  assert.equal(cardCourseStep(rows, "nope", 1), "questions");
  assert.equal(cardCourseStep(rows, "nope", -1), "timeline");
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
