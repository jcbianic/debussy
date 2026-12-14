import { test } from "node:test";
import assert from "node:assert/strict";
import { cardArtifactBar, cardArtifactTarget, cardArtifactStep, cardCourseRail, cardCourseRows, cardIsArtifact } from "./cardCourse.ts";
import { DEMO, FRAMING, PR, QUESTIONS, COURSE, SHELVES, COURSE_AWAITS as awaits, courseStep as step, COURSE_TAKEN as taken } from "../../test/fixtures.ts";
import type { CardCourseRow, CardRailRow } from "./cardCourse.ts";

const frieze = (more = {}) => cardCourseRows({ course: COURSE, groups: [{ label: "", types: SHELVES }], ...more });

const named = (rows: CardCourseRow[]) => rows.map((r) => `${r.kind}:${r.kind === "stage" ? r.stage : r.kind === "decision" ? r.decision : r.kind === "heading" ? r.section : r.tab}`);


test("the frieze draws the course in order: the pieces to answer under « Interactif » just before their decision, the others after it; the result stage is one block with its decision; « Observabilité » at the foot", () => {
  assert.deepEqual(named(frieze()), [
    "stage:framing", "heading:interactive", "piece:questions", "decision:framing", "piece:framing", "stage:build",
    "stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr",
    "heading:observability", "tool:journal", "tool:timeline",
  ]);
  assert.deepEqual(frieze().filter((r) => r.kind === "piece" || r.kind === "tool").map((r) => [r.tab, r.section]).filter(([, s]) => s), [["questions", "interactive"], ["journal", "observability"], ["timeline", "observability"]]);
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
  assert.deepEqual(named(frieze({ course: [] })), ["heading:undeclared", "piece:framing", "piece:questions", "piece:demo", "piece:pr", "heading:observability", "tool:journal", "tool:timeline"]);
});

test("340:C9 a type deposited that the course does not place is still a line, before the foot; a card with no course has the deposited types, then the foot", () => {
  const other = { ...PR, type: "notes", label: "Les notes" };
  assert.deepEqual(named(frieze({ groups: [{ label: "", types: [...SHELVES, other] }] })).slice(-6), ["piece:pr", "heading:undeclared", "piece:notes", "heading:observability", "tool:journal", "tool:timeline"]);
  assert.deepEqual(named(frieze({ course: [], groups: [{ label: "", types: [FRAMING, { ...other, count: 0, versions: [] }] }] })), ["heading:undeclared", "piece:framing", "heading:observability", "tool:journal", "tool:timeline"]);   // nothing deposited, nothing to open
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
  assert.deepEqual(tail.slice(tail.indexOf("stage:validation")), ["stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr", "heading:interactive", "piece:prototype", "heading:observability", "tool:journal", "tool:timeline"]);
  assert.ok(!tail.slice(tail.indexOf("stage:validation")).some((r) => r.startsWith("decision:")), "the decision is the stage's own line");
  const two = COURSE.map((g) => (g.result ? { ...g, decisions: [awaits, { ...awaits, decision: "landing", label: "Atterrissage", pieces: [] }] } : g));
  const many = named(frieze({ course: two } as never));
  assert.deepEqual(many.slice(many.indexOf("stage:validation"), -3), ["stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr", "decision:validation", "decision:landing"], "with several decisions, the diamonds close the stage");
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

// 459 T2: the bar of the artifacts is the course drawn as a band: the same lines, the artifacts alone, grouped by stage.
test("459 cardArtifactBar: the artifacts in the order of the frieze, grouped by their stage, none of the card's own views among them", () => {
  const d = { course: COURSE, groups: [{ label: "", types: SHELVES }] } as never;
  const bar = cardArtifactBar(d, "framing");
  assert.deepEqual(bar.groups.flatMap((g) => g.tabs.map((t) => t.tab)), ["questions", "framing", "demo", "diff", "pr"]);
  assert.deepEqual(bar.groups.map((g) => [g.stage, g.tabs.map((t) => t.tab)]), [["Cadrage", ["questions", "framing"]], ["À valider", ["demo", "diff", "pr"]]], "the stage of each piece is the one above its diamond, the Diff is the result stage's");
  assert.equal(bar.groups[0]!.tabs[1]!.label, "Le cadrage");
  for (const tab of ["echange", "journal", "metrics", "timeline", "contract"]) assert.ok(!bar.groups.some((g) => g.tabs.some((t) => t.tab === tab)), tab);
});

test("459 cardArtifactBar: awaits carries the dot (a piece that waits for the Director), at and count say 3 / 5, the ends have no neighbour", () => {
  const d = { course: COURSE, groups: [{ label: "", types: SHELVES }] } as never;
  const all = cardArtifactBar(d, "framing").groups.flatMap((g) => g.tabs);
  assert.deepEqual(all.filter((t) => t.awaits).map((t) => t.tab), ["questions", "demo"]);
  const mid = cardArtifactBar(d, "demo");
  assert.deepEqual([mid.at, mid.count, mid.prev, mid.next], [3, 5, "framing", "diff"]);
  assert.equal(cardArtifactBar(d, "questions").prev, null);
  assert.equal(cardArtifactBar(d, "pr").next, null);
});

test("459 cardArtifactBar: from a view that is not an artifact there is no position, and a deposit the course does not place is under no stage", () => {
  const d = { course: COURSE, groups: [{ label: "", types: SHELVES }] } as never;
  const out = cardArtifactBar(d, "echange");
  assert.deepEqual([out.at, out.count, out.prev, out.next], [null, 5, null, null]);
  const stray = { ...PR, type: "free:note", label: "Une note" };
  const bar = cardArtifactBar({ course: COURSE, groups: [{ label: "", types: [...SHELVES, stray] }] } as never, "free:note");
  assert.deepEqual(bar.groups.at(-1), { stage: "", tabs: [{ tab: "free:note", label: "Une note", awaits: false }] });
});

test("523:C4 cardArtifactBar for a stage: its deposited pieces and the stray ones, the Diff aside, its expected pieces apart; n / N stays across all", () => {
  const stray = { ...PR, type: "free:note", label: "Une note" };
  const plan = { ...PR, type: "plan", label: "Le plan", form: "file", count: 0, versions: [], awaited: false };
  const course = COURSE.map((g) => (g.stage === "validation" ? { ...g, pieces: [...g.pieces, { type: "plan", role: "free" }] } : g));
  const d = { course, groups: [{ label: "", types: [...SHELVES, stray, plan] }] } as never;
  const tabs = (stage: string, tab = "framing") => cardArtifactBar(d, tab, stage).groups.flatMap((g) => g.tabs.map((t) => t.tab));
  assert.deepEqual(tabs("framing"), ["questions", "framing", "free:note"], "the stage's pieces, then the stray ones");
  assert.deepEqual(tabs("validation"), ["demo", "pr", "free:note"], "the Diff is not among them");
  assert.deepEqual(tabs("build"), ["free:note"], "a stage with no piece keeps the stray ones");
  assert.deepEqual(cardArtifactBar(d, "demo", "validation").expected.map((t) => t.tab), ["plan"], "what the stage expects and has not got");
  assert.deepEqual(cardArtifactBar(d, "demo", "framing").expected, []);
  assert.deepEqual(cardArtifactBar(d, "demo").expected, [], "without a stage, nothing is apart");
  const all = cardArtifactBar(d, "demo", "framing"), whole = cardArtifactBar(d, "demo");
  assert.deepEqual([all.at, all.count, all.prev, all.next], [whole.at, whole.count, whole.prev, whole.next], "n / N, [ and ] count on every piece");
  assert.deepEqual(cardArtifactBar(d, "demo").groups.flatMap((g) => g.tabs.map((t) => t.tab)).includes("diff"), true, "without a stage, the Diff stays in the result stage");
});

// 459 T3: from the page of an artifact, a tab of the bar leads to the page of its artifact, on its latest version; the Diff and a link have no page of their own.
test("459 cardArtifactTarget: the artifact's page on its latest version, else the card's tab (the Diff, a link)", () => {
  const d = { card: { id: 7 }, groups: [{ label: "", types: SHELVES }] } as never;
  const latest = FRAMING.versions.at(-1)!.n;
  assert.equal(cardArtifactTarget(d, "framing"), `/cards/7/artifacts/framing/${latest}`);
  assert.equal(cardArtifactTarget(d, "diff"), "/cards/7?vue=diff");
  assert.equal(cardArtifactTarget(d, "pr"), "/cards/7?vue=pr", "a link has no page");
  assert.equal(cardArtifactTarget(d, "nope"), "/cards/7?vue=nope");
});

// 523 E1: the rail draws the course alone, in two rules: a diamond stands before the stage it opens, or after the line of its stage when it stands inside it; the pieces of a decision belong to the stage above its diamond.
const rail = (more = {}) => cardCourseRail({ course: COURSE, outcome: "", ...more } as never);
const railNamed = (rows: CardRailRow[]) => rows.map((r) => `${r.kind}:${r.kind === "stage" ? r.stage : r.decision}`);
const stageRow = (rows: CardRailRow[], id: string) => rows.find((r) => r.kind === "stage" && r.stage === id) as Extract<CardRailRow, { kind: "stage" }>;

test("523:C3 cardCourseRail: a decision stands before the stage it opens, after its stage's line when it stands inside it", () => {
  assert.deepEqual(railNamed(rail()), ["stage:framing", "decision:framing", "stage:build", "stage:validation", "decision:validation"]);
  const rows = rail();
  assert.deepEqual(rows.filter((r) => r.kind === "decision").map((r) => [r.decision, r.status, r.option]), [["framing", "taken", "Go"], ["validation", "awaited", ""]]);
  assert.deepEqual(railNamed(rail({ course: [] })), [], "a card on no board has no rail");
});

test("cardCourseRail: a decision's pieces belong to the stage above its diamond; a stage keeps its own", () => {
  const rows = rail();
  assert.deepEqual(stageRow(rows, "framing").pieces, ["questions", "framing"], "the questionnaire and the framing: under the stage the diamond closes, not the one it opens");
  assert.deepEqual(stageRow(rows, "build").pieces, []);
  assert.deepEqual(stageRow(rows, "validation").pieces, ["demo", "pr"], "the piece judged, then the stage's own");
  const plan = COURSE.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }] } : g));
  assert.deepEqual(stageRow(rail({ course: plan }), "framing").pieces, ["questions", "framing", "plan"]);
  const first = COURSE.filter((g) => g.stage !== "framing");
  assert.deepEqual(stageRow(rail({ course: first }), "build").pieces, ["questions", "framing"], "a diamond with no stage above it belongs to the first stage");
});

const back = (more = {}) => ({ ...step("implement", "visited"), visits: [{ entered: "2026-11-08T09:00:00Z", left: "2026-11-08T10:00:00Z" }, { entered: "2026-11-08T11:00:00Z", left: "2026-11-08T12:00:00Z" }], seconds: 7_200, ...more });

test("523:C2 cardCourseRail: a stage carries its seconds and its states visited more than once", () => {
  const course = COURSE.map((g) => (g.stage === "build" ? { ...g, seconds: 25_500, steps: [step("plan", "visited"), back({ label: "Implémentation" }), step("review", "visited")] } : g));
  const build = stageRow(rail({ course }), "build");
  assert.equal(build.seconds, 25_500);
  assert.deepEqual(build.again, [{ label: "Implémentation", visits: 2 }]);
  assert.deepEqual(stageRow(rail(), "framing").again, [], "a state visited once is not said");
  const landing = COURSE.map((g) => (g.result ? { ...g, steps: [step("validation", "visited"), step("landing", "current")] } : g));
  assert.deepEqual([stageRow(rail({ course: landing }), "validation").waiting, stageRow(rail(), "validation").waiting], ["landing", ""], "the sub-state the card waits in, when it is not the stage's first");
});

test("523:C7 cardCourseRail: at an end the stage says the outcome, and its time stops at the end", () => {
  const course = COURSE.map((g) => (g.result ? { ...g, seconds: 250_000, steps: [step("validation", "visited"), { ...step("landing", "current"), seconds: 248_000 }] } : g));
  const ended = rail({ course, outcome: "success" });
  assert.equal(stageRow(ended, "validation").ended, "success");
  assert.equal(stageRow(ended, "validation").seconds, 2_000, "the time in the state where the card stands runs since the end: it is not counted");
  assert.equal(stageRow(ended, "framing").ended, "", "only the stage the card is in");
  const going = rail({ course, outcome: "" });
  assert.deepEqual([stageRow(going, "validation").ended, stageRow(going, "validation").seconds], ["", 250_000]);
  assert.equal(stageRow(rail({ course, outcome: "failure" }), "validation").ended, "failure");
  const alone = COURSE.map((g) => (g.result ? { ...g, seconds: 90, steps: [{ ...step("landing", "current"), seconds: 90 }] } : g));
  assert.equal(stageRow(rail({ course: alone, outcome: "success" }), "validation").seconds, 0, "an end that is a stage of its own has no time");
});
