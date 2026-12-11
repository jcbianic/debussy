import { test } from "node:test";
import assert from "node:assert/strict";
import { cardArtifactStep, cardCourseRows, cardCourseStep, cardIsArtifact } from "./cardCourse.ts";
import { DEMO, FRAMING, PR, QUESTIONS, COURSE, SHELVES, COURSE_AWAITS as awaits, courseStep as step, COURSE_TAKEN as taken } from "../../test/fixtures.ts";
import type { CardCourseRow } from "./cardCourse.ts";

const frieze = (more = {}) => cardCourseRows({ course: COURSE, groups: [{ label: "", types: SHELVES }], ...more });

const named = (rows: CardCourseRow[]) => rows.map((r) => `${r.kind}:${r.kind === "stage" ? r.stage : r.kind === "decision" ? r.decision : r.kind === "heading" ? r.section : r.tab}`);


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
  assert.deepEqual(named(frieze({ course: [] })), ["heading:undeclared", "piece:framing", "piece:questions", "piece:demo", "piece:pr", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
});

test("340:C9 a type deposited that the course does not place is still a line, before the foot; a card with no course has the deposited types, then the foot", () => {
  const other = { ...PR, type: "notes", label: "Les notes" };
  assert.deepEqual(named(frieze({ groups: [{ label: "", types: [...SHELVES, other] }] })).slice(-7), ["piece:pr", "heading:undeclared", "piece:notes", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
  assert.deepEqual(named(frieze({ course: [], groups: [{ label: "", types: [FRAMING, { ...other, count: 0, versions: [] }] }] })), ["heading:undeclared", "piece:framing", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);   // nothing deposited, nothing to open
});

test("340:C9 no title « Hors déclaration » when every type deposited is placed by the course", () => {
  assert.ok(!named(frieze({ groups: [{ label: "", types: SHELVES }] })).includes("heading:undeclared"));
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

const GRID = { type: "framing", criteria: 2, promised: 3, tickets: 0, promise: null, outside: [], rows: [{ id: "C1", text: "Un", cells: [{ proof: "test", state: "promised", found: [], missing: [], why: "" }, { proof: "capture", state: "promised", found: [], missing: [], why: "" }], tickets: [] }, { id: "C2", text: "Deux", cells: [{ proof: "structure", state: "promised", found: [], missing: [], why: "" }], tickets: [] }] } as const;

test("the Contrat line follows the first piece of the type that carries the contract, once, for a card with a decision as for a flat one", () => {
  const rows = named(frieze({ contract: GRID } as never));
  assert.deepEqual(rows.slice(0, 7), ["stage:framing", "heading:interactive", "piece:questions", "decision:framing", "piece:framing", "tool:contract", "stage:build"]);
  assert.equal(rows.filter((r) => r === "tool:contract").length, 1);
  const flat = [{ stage: "framing", label: "Cadrage", status: "current", seconds: 0, result: false, decisions: [], pieces: [{ type: "framing", role: "entry" }, { type: "questions", role: "free" }], steps: [step("framing", "current")] }];
  assert.deepEqual(named(frieze({ course: flat, contract: GRID } as never)).slice(0, 4), ["stage:framing", "piece:framing", "tool:contract", "piece:questions"]);
});

test("there is no Contrat line without a grid", () => {
  assert.ok(!named(frieze({ contract: null } as never)).includes("tool:contract"));
  assert.ok(!named(frieze()).includes("tool:contract"));
});

// 459: a card is in focus on an artifact: a shelf that holds a version, or the Diff.
const shelf = (type: string, versions: number) => ({ type, versions: Array.from({ length: versions }, (_, i) => ({ n: i + 1 })) });
const detail = (...shelves: ReturnType<typeof shelf>[]) => ({ groups: [{ label: "", types: shelves }] }) as never;

test("459 cardIsArtifact: a shelf with a version, or the Diff, is an artifact; the card's own views, an expected piece and an unknown tab are not", () => {
  const d = detail(shelf("framing", 1), shelf("walkthrough", 2), shelf("demo", 0));
  for (const form of ["framing", "walkthrough"]) assert.equal(cardIsArtifact(d, form), true, form);
  assert.equal(cardIsArtifact(d, "demo"), false, "a piece expected, not yet deposited");
  assert.equal(cardIsArtifact(d, "diff"), true);
  for (const tab of ["echange", "journal", "timeline", "metrics", "contract", "nope"]) assert.equal(cardIsArtifact(d, tab), false, tab);
});

test("458:C11 a walkthrough is an artifact, the Échange is not", () => {
  const d = detail(shelf("walkthrough", 1));
  assert.equal(cardIsArtifact(d, "walkthrough"), true);
  assert.equal(cardIsArtifact(d, "echange"), false);
});

test("459 cardArtifactStep goes along the artifacts only: it skips the Échange, the Journal and the Metrics, stays at the ends, and from the Échange enters the first or the last", () => {
  const d = { course: COURSE, groups: [{ label: "", types: SHELVES }] } as never;
  const arts = cardCourseRows(d as never).flatMap((r) => (r.kind === "piece" && r.version > 0 ? [r.tab] : r.kind === "tool" && r.tab === "diff" ? [r.tab] : []));
  assert.ok(arts.length >= 2);
  assert.equal(cardArtifactStep(d, arts[0]!, -1), null);
  assert.equal(cardArtifactStep(d, arts.at(-1)!, 1), null, "the Échange and the Journal after the last artifact are not stepped to");
  assert.equal(cardArtifactStep(d, arts[0]!, 1), arts[1]);
  assert.equal(cardArtifactStep(d, "echange", 1), arts[0]);
  assert.equal(cardArtifactStep(d, "echange", -1), arts.at(-1));
  for (const tab of arts) for (const by of [1, -1]) assert.ok(!["echange", "journal", "metrics", "timeline"].includes(cardArtifactStep(d, tab, by) ?? ""));
});
