import { test } from "node:test";
import assert from "node:assert/strict";
import { cardArtifactBar, cardRailPieces, cardArtifactTarget, cardArtifactStep, cardCourseRail, cardCourseRows, cardIsArtifact } from "./cardCourse.ts";
import { DEMO, FRAMING, PR, QUESTIONS, COURSE, SHELVES, COURSE_AWAITS as awaits, courseStep as step } from "../../test/fixtures.ts";
import type { CardCourseRow, CardRailRow } from "./cardCourse.ts";

const frieze = (more = {}) => cardCourseRows({ course: COURSE, groups: [{ label: "", types: SHELVES }], ...more });
const named = (rows: CardCourseRow[]) => rows.map((r) => `${r.kind}:${r.tab}`);

test("the course's pieces come in order: the pieces to answer, then the others after the decision they come with; the result stage holds the piece judged, the Diff, then the stage's own; no heading, no stage, no foot", () => {
  assert.deepEqual(named(frieze()), ["piece:questions", "piece:framing", "piece:demo", "tool:diff", "piece:pr"]);
});

test("the free pieces of the stage before a decision (the plan, the architecture) follow that decision, after the piece it judges; before a result stage, they stay in their stage", () => {
  const plan = { ...PR, type: "plan", label: "Le plan" }, archi = { ...PR, type: "archi", label: "L'architecture" };
  const course = COURSE.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }, { type: "archi", role: "free" }] } : g));
  const rows = named(frieze({ course, groups: [{ label: "", types: [...SHELVES, plan, archi] }] } as never));
  assert.deepEqual(rows.slice(0, 5), ["piece:questions", "piece:framing", "piece:plan", "piece:archi", "piece:demo"]);
  assert.equal(new Set(rows).size, rows.length, "none twice");
  const toResult = COURSE.filter((g) => g.stage !== "build").map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }] } : g));
  assert.deepEqual(named(frieze({ course: toResult, groups: [{ label: "", types: [...SHELVES, plan] }] } as never)).slice(0, 2), ["piece:plan", "piece:demo"], "before a result stage, they stay in their stage");
});

test("a type with no decision (large, quick) and a card on no board draw each piece once, none lost", () => {
  const flat = [{ stage: "framing", label: "Cadrage", status: "current", seconds: 0, result: false, decisions: [], pieces: [{ type: "framing", role: "entry" }, { type: "questions", role: "free" }], steps: [step("framing", "current")] }];
  const rows = named(frieze({ course: flat } as never));
  assert.deepEqual(rows.slice(0, 2), ["piece:framing", "piece:questions"]);
  assert.equal(new Set(rows).size, rows.length, "no duplicate line");
  assert.deepEqual(named(frieze({ course: [] })), ["piece:framing", "piece:questions", "piece:demo", "piece:pr"]);
});

test("340:C9 a type deposited that the course does not place is still a line, after the others; with nothing deposited, nothing to open", () => {
  const other = { ...PR, type: "notes", label: "Les notes" };
  assert.deepEqual(named(frieze({ groups: [{ label: "", types: [...SHELVES, other] }] })).slice(-2), ["piece:pr", "piece:notes"]);
  assert.deepEqual(named(frieze({ course: [], groups: [{ label: "", types: [FRAMING, { ...other, count: 0, versions: [] }] }] })), ["piece:framing"]);
});

test("the pieces to answer keep the board's order, the prototype before the questions; in the result stage the group to answer comes after the stage's pieces, and no piece is after it", () => {
  const proto = { ...PR, type: "prototype", label: "Le prototype", count: 0, versions: [] };
  const both = COURSE.map((g) => ({ ...g, decisions: g.decisions.map((x) => (x.decision === "framing" ? { ...x, pieces: [{ type: "framing", role: "judged" }, { type: "prototype", role: "answer" }, { type: "questions", role: "answer" }] } : x)) }));
  assert.deepEqual(named(frieze({ course: both, groups: [{ label: "", types: [...SHELVES, proto] }] } as never)).slice(0, 3), ["piece:prototype", "piece:questions", "piece:framing"]);
  const validation = COURSE.map((g) => (g.result ? { ...g, decisions: [{ ...awaits, pieces: [{ type: "demo", role: "judged" }, { type: "prototype", role: "answer" }] }] } : g));
  assert.deepEqual(named(frieze({ course: validation, groups: [{ label: "", types: [...SHELVES, proto] }] } as never)).slice(-4), ["piece:demo", "tool:diff", "piece:pr", "piece:prototype"]);
});

test("each piece says what the data says: it awaits, is decided, or is expected / optional while not deposited", () => {
  const rows = frieze();
  const piece = (tab: string) => rows.find((r) => r.kind === "piece" && r.tab === tab) as Extract<CardCourseRow, { kind: "piece" }>;
  assert.equal(piece("framing").state, "decided");
  assert.equal(piece("questions").state, "awaits");
  assert.equal(piece("demo").state, "awaits");
  assert.equal(piece("demo").version, 1);
  const pr = { ...PR, count: 0, versions: [] };
  const empty = frieze({ groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, pr] }] });
  assert.equal((empty.find((r) => r.kind === "piece" && r.tab === "pr") as Extract<CardCourseRow, { kind: "piece" }>).state, "expected");
  const optional = frieze({ course: [{ ...COURSE[0]!, pieces: [{ type: "pr", role: "free" }] }], groups: [{ label: "", types: [pr] }] } as never);
  assert.equal((optional.find((r) => r.kind === "piece") as Extract<CardCourseRow, { kind: "piece" }>).state, "optional");
});

test("a stage of the rail names the state the card waits in when it holds several and the card is not at the first; none otherwise", () => {
  const at = (state: string) => (cardCourseRail({ outcome: "", course: [{ ...COURSE[2]!, steps: [step("validation", state === "validation" ? "current" : "visited"), step("landing", state === "landing" ? "current" : "never")] }] as never }).find((r) => r.kind === "stage") as Extract<CardRailRow, { kind: "stage" }>).waiting;
  assert.equal(at("validation"), "");
  assert.equal(at("landing"), "landing");
});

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
  assert.deepEqual(bar.groups.at(-1), { key: "", stage: "", tabs: [{ tab: "free:note", label: "Une note", awaits: false }] });
});

test("523:C4 cardArtifactBar for a stage: its deposited pieces and the stray ones, the Diff aside; n / N stays across all", () => {
  const stray = { ...PR, type: "free:note", label: "Une note" };
  const plan = { ...PR, type: "plan", label: "Le plan", form: "file", count: 0, versions: [], awaited: false };
  const course = COURSE.map((g) => (g.stage === "validation" ? { ...g, pieces: [...g.pieces, { type: "plan", role: "free" }] } : g));
  const d = { course, groups: [{ label: "", types: [...SHELVES, stray, plan] }] } as never;
  const tabs = (stage: string, tab = "framing") => cardArtifactBar(d, tab, stage).groups.flatMap((g) => g.tabs.map((t) => t.tab));
  assert.deepEqual(tabs("framing"), ["questions", "framing", "free:note"], "the stage's pieces, then the stray ones");
  assert.deepEqual(tabs("validation"), ["demo", "pr", "free:note"], "the Diff is not among them");
  assert.deepEqual(tabs("build"), ["free:note"], "a stage with no piece keeps the stray ones");
  assert.equal("expected" in cardArtifactBar(d, "demo", "validation"), false, "what a stage expects is the rail's lines, not the bar's");
  const all = cardArtifactBar(d, "demo", "framing"), whole = cardArtifactBar(d, "demo");
  assert.deepEqual([all.at, all.count, all.prev, all.next], [whole.at, whole.count, whole.prev, whole.next], "n / N, [ and ] count on every piece");
  assert.deepEqual(cardArtifactBar(d, "demo").groups.flatMap((g) => g.tabs.map((t) => t.tab)).includes("diff"), true, "without a stage, the Diff stays in the result stage");
});

test("523 cardArtifactBar: stages are told apart by their key, not their name: two stages of one name stay two, a stage with no name is not a deposit the course does not place", () => {
  const plan = { ...PR, type: "plan", label: "Le plan", count: 1 };
  const same = COURSE.map((g) => (g.stage === "framing" ? { ...g, label: "Étape", pieces: [{ type: "plan", role: "free" }] } : g.stage === "build" ? { ...g, label: "Étape" } : g.stage === "validation" ? { ...g, label: "" } : g));
  const d = { course: same, groups: [{ label: "", types: [...SHELVES, plan] }] } as never;
  const all = cardArtifactBar(d, "demo");
  assert.deepEqual(all.groups.map((g) => g.key), ["framing", "validation"], "a nameless stage keeps its own group, apart from the strays");
  assert.deepEqual(cardArtifactBar(d, "demo", "validation").groups.map((g) => [g.key, g.tabs.map((t) => t.tab)]), [["validation", ["demo", "pr"]]], "the Diff, the result stage's, is a tool of the page");
  const twin = COURSE.map((g) => (g.stage === "validation" ? { ...g, label: "Cadrage" } : g));
  assert.deepEqual(cardArtifactBar({ course: twin, groups: [{ label: "", types: SHELVES }] } as never, "demo", "framing").groups.map((g) => g.tabs.map((t) => t.tab)), [["questions", "framing"]], "two stages of one name: the chosen one's pieces alone");
});

test("a piece two stages take is under the first one, where the rail draws it, in the bar as in the course (UX 40)", () => {
  const course = COURSE.map((g) => (g.stage === "build" ? { ...g, pieces: [{ type: "questions", role: "free" }, { type: "framing", role: "free" }, ...g.pieces] } : g));
  const d = { course, groups: [{ label: "", types: SHELVES }] } as never;
  const bar = cardArtifactBar(d, "framing").groups.map((g) => [g.key, g.tabs.map((t) => t.tab)]);
  assert.deepEqual(bar[0], ["framing", ["questions", "framing"]], "not under « En cours », which takes them again");
});

test("the bar's (stage, tab) are the course's, artifacts alone (UX 40)", () => {
  const plan = { ...PR, type: "plan", label: "Le plan" };
  const course = COURSE.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }] } : g.stage === "build" ? { ...g, pieces: [{ type: "questions", role: "free" }] } : g));
  const d = { course, groups: [{ label: "", types: [...SHELVES, plan] }], outcome: "" } as never;
  const drawn = cardCourseRail(d).flatMap((r) => (r.kind === "stage" ? r.pieces.map((tab) => [r.stage, tab]) : []));   // each piece under the first stage that holds it
  const first = cardCourseRows(d).filter((r) => cardIsArtifact(d, r.tab)).map((r) => [r.tab === "diff" ? "validation" : drawn.find(([, tab]) => tab === r.tab)![0], r.tab]);
  assert.deepEqual(cardArtifactBar(d, "framing").groups.flatMap((g) => g.tabs.map((t) => [g.key, t.tab])), first);
});

test("a card that touches no code has no Diff, in its course nor in its bar (UX 50)", () => {
  const d = { course: COURSE, groups: [{ label: "", types: SHELVES }], codes: false } as never;
  assert.deepEqual(named(cardCourseRows(d)), ["piece:questions", "piece:framing", "piece:demo", "piece:pr"]);
  assert.equal(cardIsArtifact(d, "diff"), false);
  assert.deepEqual(cardArtifactBar(d, "framing").groups.flatMap((g) => g.tabs.map((t) => t.tab)), ["questions", "framing", "demo", "pr"]);
});

test("459 cardArtifactTarget: the artifact's page on its latest version, else the card's tab (the Diff, a link)", () => {
  const d = { card: { id: 7 }, groups: [{ label: "", types: SHELVES }] } as never;
  const latest = FRAMING.versions.at(-1)!.n;
  assert.equal(cardArtifactTarget(d, "framing"), `/cards/7/artifacts/framing/${latest}`);
  assert.equal(cardArtifactTarget(d, "diff"), "/cards/7?vue=diff");
  assert.equal(cardArtifactTarget(d, "pr"), "/cards/7?vue=pr", "a link has no page");
  assert.equal(cardArtifactTarget(d, "nope"), "/cards/7?vue=nope");
});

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


const STEPS = [{ state: "build", label: "Construction", demandable: ["architecture"] }, { state: "validation", label: "À valider", demandable: ["architecture", "plan"] }];
const WISHING = (more = {}) => {
  const plan = { ...PR, type: "plan", label: "Le plan", form: "file", count: 0, versions: [], awaited: false };
  const course = COURSE.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }, { type: "architecture", role: "free" }, { type: "report", role: "free" }] } : g));
  const artifacts = [{ id: "architecture", label: "L'architecture", form: "file" }, { id: "report", label: "Le rapport", form: "link" }, { id: "plan", label: "Le plan", form: "file" }];
  return { course, groups: [{ label: "", types: [...SHELVES, plan] }], demands: [], ask_steps: STEPS, type: { artifacts }, card: { archived_at: null }, ...more } as never;
};
const framingPieces = (d: never) => cardCourseRail({ course: (d as { course: never }).course, outcome: "" }).flatMap((r) => (r.kind === "stage" && r.stage === "framing" ? [r.pieces] : []))[0]!;

test("536:C1 cardRailPieces: a stage's lines are its shelved pieces in the rail's order; the hand on each one not deposited and not asked, on none deposited", () => {
  const d = WISHING();
  const { lines } = cardRailPieces(d, framingPieces(d));
  assert.deepEqual(lines.map((l) => [l.tab, l.label, l.state, l.ask]), [["questions", "Questions", "awaits", false], ["framing", "Le cadrage", "decided", false], ["plan", "Le plan", "optional", true]]);
  assert.deepEqual(lines.map((l) => [l.asked, l.require]), [["", null], ["", null], ["", null]]);
});

test("536:C3 cardRailPieces: the tray holds the types the stage places with no shelf, named and formed by the card type; a wished type leaves it for a line", () => {
  const d = WISHING();
  assert.deepEqual(cardRailPieces(d, framingPieces(d)).tray, [{ tab: "architecture", label: "L'architecture", form: "file" }, { tab: "report", label: "Le rapport", form: "link" }]);
  const wished = WISHING({ groups: [{ label: "", types: [...SHELVES, { ...PR, type: "plan", label: "Le plan", count: 0, versions: [] }, { ...PR, type: "architecture", label: "L'architecture", count: 0, versions: [] }] }] });
  const out = cardRailPieces(wished, framingPieces(wished));
  assert.deepEqual(out.tray.map((x) => x.tab), ["report"]);
  assert.deepEqual(out.lines.map((l) => l.tab), ["questions", "framing", "plan", "architecture"]);
  assert.deepEqual(cardRailPieces(d, ["framing"]).tray, [], "a stage that places only shelved pieces has no tray");
});

const ASKED = (type: string, required: boolean, more = {}) => ({ type, type_label: type, state: required ? "build" : "", state_label: "", required, deposited: false, missing: true, always: false, description: "", ...more });

test("536 cardRailPieces: a line asked says optional, then required; the lock aims at the first step ahead that makes it demandable, none when no step does", () => {
  const wished = (demands: unknown[]) => WISHING({ demands, groups: [{ label: "", types: [...SHELVES, { ...PR, type: "plan", label: "Le plan", count: 0, versions: [] }, { ...PR, type: "architecture", label: "L'architecture", count: 0, versions: [] }] }] });
  const line = (d: never, tab: string) => cardRailPieces(d, framingPieces(d)).lines.find((l) => l.tab === tab)!;
  const optional = wished([ASKED("architecture", false), ASKED("plan", false)]);
  assert.deepEqual([line(optional, "architecture").asked, line(optional, "architecture").ask, line(optional, "architecture").require], ["optional", false, { state: "build", label: "Construction" }]);
  assert.deepEqual(line(optional, "plan").require, { state: "validation", label: "À valider" }, "the first step ahead that takes it");
  const none = wished([ASKED("architecture", false)]);
  assert.equal(cardRailPieces({ ...(none as object), ask_steps: [{ state: "build", label: "Construction", demandable: [] }] } as never, framingPieces(none)).lines.find((l) => l.tab === "architecture")!.require, null);
  const required = wished([ASKED("architecture", true)]);
  assert.deepEqual([line(required, "architecture").asked, line(required, "architecture").require], ["required", null], "nothing more to offer once required");
});

test("536:C6 cardRailPieces: a deposit after the wish makes the line deposited, with no gesture", () => {
  const d = WISHING({ demands: [ASKED("framing", false, { deposited: true, missing: false })] });
  const framing = cardRailPieces(d, framingPieces(d)).lines.find((l) => l.tab === "framing")!;
  assert.deepEqual([framing.asked, framing.ask, framing.require], ["", false, null]);
});

test("544:C1 cardRailPieces: a piece the Gate waits on says why: missing, deposited before the answers (count 0), before the Director's feedback (count above 0); the others say nothing", () => {
  const why = (kind: string, type: string, count = 0) => ({ id: "framing", label: "V", on: [], options: [], reasons: [{ kind, who: "handler", what: "", type, label: "", count, line: 0 }] });
  const heldOf = (type: string, kind: string, count = 0) => WISHING({ held: [why(kind, type, count)] });
  const line = (d: never, tab: string) => cardRailPieces(d, framingPieces(d)).lines.find((l) => l.tab === tab)!;
  assert.equal(line(heldOf("framing", "missing"), "framing").held, "missing");
  assert.equal(line(heldOf("framing", "stale", 0), "framing").held, "answers");
  assert.equal(line(heldOf("framing", "stale", 2), "framing").held, "feedback");
  assert.equal(line(heldOf("framing", "stale", 2), "plan").held, "");
  assert.equal(line(WISHING() as never, "framing").held, "");
});

test("536:C1 cardRailPieces: an archived card has its lines, and no hand, no lock, no tray", () => {
  const d = WISHING({ card: { archived_at: "2026-12-01T00:00:00Z" }, demands: [ASKED("plan", false)], groups: [{ label: "", types: [...SHELVES, { ...PR, type: "plan", label: "Le plan", count: 0, versions: [] }, { ...PR, type: "architecture", label: "L'architecture", count: 0, versions: [] }] }] });
  const out = cardRailPieces(d, framingPieces(d));
  assert.equal(out.lines.length, 4);
  assert.deepEqual(out.lines.map((l) => [l.ask, l.require]), [[false, null], [false, null], [false, null], [false, null]]);
  assert.equal(out.lines.find((l) => l.tab === "plan")!.asked, "optional", "what was asked is still said");
  assert.deepEqual(out.tray, []);
});

const tabs = (d: never, first?: string[]) => cardArtifactBar({ ...(d as object), artifacts_first: first } as never, "framing").groups.map((g) => g.tabs.map((t) => t.tab));
const piecesOf = (first?: string[]) => cardCourseRail({ course: COURSE, outcome: "", artifacts_first: first } as never).flatMap((r) => (r.kind === "stage" ? [r.pieces] : []));
const card = { course: COURSE, groups: [{ label: "", types: SHELVES }] } as never;

test("556:C1 without a list, or with an empty one, the bar, the rail and the steps are what they were", () => {
  const before = { bar: tabs(card), rail: piecesOf(), step: cardArtifactStep(card, "demo", 1) };
  for (const first of [undefined, []]) {
    assert.deepEqual(tabs(card, first), before.bar);
    assert.deepEqual(piecesOf(first), before.rail);
    assert.equal(cardArtifactStep({ ...(card as object), artifacts_first: first } as never, "demo", 1), before.step);
  }
});

test("556:C2 a type listed comes first in its stage, in the list's order, in the bar and in the rail; ‹ › follow the bar", () => {
  const first = ["pr", "framing"];
  assert.deepEqual(tabs(card, first), [["framing", "questions"], ["pr", "demo", "diff"]]);
  assert.deepEqual(piecesOf(first).filter((p) => p.length).map((p) => p.slice(0, 2)), [["framing", "questions"], ["pr", "demo"]]);
  const d = { ...(card as object), artifacts_first: first } as never;
  assert.equal(cardArtifactStep(d, "framing", 1), "questions");
  assert.equal(cardArtifactStep(d, "questions", 1), "pr", "the next stage's first, as the bar shows it");
  assert.equal(cardArtifactStep(d, "pr", -1), "questions");
});

test("556 the Diff follows the piece judged, whatever comes first; with none before it in its stage it stays at the head", () => {
  assert.deepEqual(tabs(card, ["pr", "demo"])[1], ["pr", "demo", "diff"]);
  const solo = { course: COURSE.map((g) => (g.result ? { ...g, decisions: [], pieces: [{ type: "pr", role: "free" }, { type: "demo", role: "free" }] } : g)), groups: [{ label: "", types: SHELVES }] } as never;
  assert.deepEqual(tabs(solo, ["demo"])[1]?.[0], "diff", "no piece before it: the head of the stage");
});

test("556 a deposit the course does not place stays at the end of the bar, a type listed that the stage does not hold changes nothing", () => {
  const note = { ...PR, type: "free:note", label: "Une note" }, other = { ...PR, type: "notes", label: "Les notes" };
  const d = { course: COURSE, groups: [{ label: "", types: [...SHELVES, note, other] }] } as never;
  assert.deepEqual(tabs(d, ["notes", "free:note"]).at(-1), ["free:note", "notes"]);
  assert.deepEqual(tabs(card, ["nowhere"]), tabs(card));
});
