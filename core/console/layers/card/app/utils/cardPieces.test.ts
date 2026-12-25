import { test } from "node:test";
import assert from "node:assert/strict";
import { cardArtifactStep, cardArtifactTarget, cardIsArtifact, cardPieces } from "./cardPieces.ts";
import { DEMO, FRAMING, PR, QUESTIONS, COURSE, detail } from "../../test/fixtures.ts";
import type { CardDetail, CardShelf } from "./cards.ts";

const art = (id: string, group: string, more = {}) => ({ id, label: id, group, form: "file", ...more });
const TYPE = { artifacts: [art("framing", "Cadrage"), art("questions", "Cadrage"), art("plan", "Plan"), art("pr", "Livraison", { form: "link" }), art("demo", "Revue")] };
const none = (shelf: CardShelf, more = {}): CardShelf => ({ ...shelf, count: 0, versions: [], awaited: false, open: 0, ...more });
const PLAN = none(PR, { type: "plan", label: "Le plan", form: "file" });
const FREE = { ...PR, type: "free:review", label: "Review" };
const groups = (...types: CardShelf[]) => [{ label: "Cadrage", types: types.filter((s) => s.type === "framing" || s.type === "questions") }, { label: "Plan", types: types.filter((s) => s.type === "plan") }, { label: "Livraison", types: types.filter((s) => s.type === "pr") }, { label: "Revue", types: types.filter((s) => s.type === "demo") }, { label: "", types: types.filter((s) => s.type.startsWith("free:")) }].filter((g) => g.types.length);
const course = (placed: Record<string, { type: string; role: string }[]> = {}) => COURSE.map((g) => ({ ...g, pieces: [...g.pieces, ...(placed[g.stage] ?? [])] })) as unknown as CardDetail["course"];
const card = (more: Partial<CardDetail> = {}) => detail({ course: course(), type: TYPE as never, groups: groups(FRAMING, QUESTIONS, DEMO, PR), awaited: [], ...more });
const named = (d: CardDetail) => cardPieces(d, "").groups.map((g) => [g.label, g.lines.map((l) => l.type), g.offers.map((o) => o.type)]);
const line = (d: CardDetail, type: string) => cardPieces(d, "").groups.flatMap((g) => g.lines).find((l) => l.type === type)!;

test("650:C1 a piece stands under the group its board declares, not under the stage that asks it, in the type's order", () => {
  assert.deepEqual(named(card()), [["Cadrage", ["framing", "questions"], []], ["Livraison", ["pr"], []], ["Revue", ["demo"], []]]);
  const guided = { artifacts: TYPE.artifacts.map((a) => (a.id === "pr" ? { ...a, group: "Revue" } : a)) };
  const [framing] = groups(FRAMING, QUESTIONS, DEMO, PR);
  assert.deepEqual(named(card({ type: guided as never, groups: [framing!, { label: "Revue", types: [PR, DEMO] }] })).at(-1), ["Revue", ["pr", "demo"], []], "the guided review and the PR together");
});

test("650:C2 a free piece stands in the unnamed group, last", () => {
  assert.deepEqual(named(card({ course: [], groups: [{ label: "", types: [FREE] }, ...groups(FRAMING)] })).map((g) => g[0]), ["Cadrage", ""]);
});

test("650:C3 every deposited piece has one line, and only one, placed by the course or not", () => {
  const d = card({ course: course({ framing: [{ type: "pr", role: "free" }] }), groups: groups(FRAMING, QUESTIONS, DEMO, PR, FREE) });
  const all = cardPieces(d, "").groups.flatMap((g) => g.lines.map((l) => l.type));
  assert.deepEqual(all.sort(), ["demo", "framing", "free:review", "pr", "questions"]);
});

test("650:C4 a piece offered, asked or deposited stays in its group; an archived card offers none", () => {
  const d = card({ course: course({ framing: [{ type: "plan", role: "free" }] }), groups: groups(FRAMING) });
  assert.deepEqual(named(d).find((g) => g[0] === "Plan"), ["Plan", [], ["plan"]]);
  assert.deepEqual(cardPieces(d, "").groups.find((g) => g.label === "Plan")!.offers, [{ type: "plan", label: "plan", form: "file" }]);
  const asked = card({ course: course({ framing: [{ type: "plan", role: "free" }] }), groups: groups(FRAMING, PLAN), demands: [{ type: "plan", required: false } as never] });
  assert.deepEqual(named(asked).find((g) => g[0] === "Plan"), ["Plan", ["plan"], []]);
  assert.equal(line(asked, "plan").asked, "optional");
  const deposited = card({ course: course({ framing: [{ type: "plan", role: "free" }] }), groups: groups(FRAMING, { ...PR, type: "plan" }), demands: [{ type: "plan", required: true } as never] });
  assert.equal(line(deposited, "plan").asked, "", "« demandé » goes with the deposit");
  const archived = card({ course: d.course, groups: d.groups, card: { ...d.card, archived_at: "2026-12-01T00:00:00Z" } });
  assert.deepEqual(cardPieces(archived, "").groups.flatMap((g) => g.offers), []);
});

test("650:C5 a piece the card is spared (a shelf, no deposit, no place on the course) is neither a line nor offered", () => {
  const d = card({ groups: groups(FRAMING, none(QUESTIONS), DEMO) });
  const spared = card({ course: course().map((g) => ({ ...g, decisions: g.decisions.map((x) => ({ ...x, pieces: x.pieces.filter((p) => p.type !== "questions") })) })), groups: d.groups });
  assert.equal(line(d, "questions")?.state, "optional", "placed: it has its line");
  assert.equal(line(spared, "questions"), undefined);
  assert.ok(!cardPieces(spared, "").groups.some((g) => g.offers.some((o) => o.type === "questions")));
});

test("650:C8 at, count, prev and next follow the order of the lines, deposited pieces alone, never the Diff", () => {
  const d = card({ groups: groups(FRAMING, QUESTIONS, PLAN, PR, DEMO), course: course({ framing: [{ type: "plan", role: "free" }] }) });
  const at = (tab: string) => { const p = cardPieces(d, tab); return [p.at, p.count, p.prev, p.next]; };
  assert.deepEqual(at("questions"), [2, 4, "framing", "pr"], "the plan, not deposited, is stepped over");
  assert.deepEqual(at("framing"), [1, 4, null, "questions"]);
  assert.deepEqual(at("demo"), [4, 4, "pr", null]);
  assert.deepEqual(at("diff"), [null, 4, null, null]);
  assert.equal(cardArtifactStep(d, "echange", 1), "framing");
  assert.equal(cardArtifactStep(d, "diff", -1), "demo");
  assert.equal(cardArtifactStep(d, "pr", 1), "demo");
  assert.equal(cardArtifactStep(d, "demo", 1), null);
});

// What the domain sends for a board that declares no group (test_card_page): the groups carry the names of the states that file the pieces, and `grouped` is false.
test("650:C11 a board that declares no group shows one group with no name, whatever the states the domain files the pieces under", () => {
  const filed = { grouped: false, artifacts: [art("framing", "Cadrage"), art("plan", "Cadrage"), art("demo", "Construction"), art("questions", ""), art("pr", "", { form: "link" })] };
  const d = card({ type: filed as never, groups: [{ label: "Cadrage", types: [FRAMING] }, { label: "Construction", types: [DEMO] }, { label: "", types: [QUESTIONS, PR] }], course: course({ framing: [{ type: "plan", role: "free" }] }) });
  assert.deepEqual(named(d), [["", ["framing", "demo", "questions", "pr"], ["plan"]]]);
});

test("556 a type listed comes first in its group, in the list's order; ‹ › follow", () => {
  const d = card({ artifacts_first: ["questions", "nowhere"] });
  assert.deepEqual(cardPieces(d, "").groups[0]!.lines.map((l) => l.type), ["questions", "framing"]);
  assert.equal(cardArtifactStep(d, "questions", 1), "framing");
});

test("each line says what the data says: it awaits (a decision or an answer), its verdict, its version", () => {
  const d = card();
  assert.deepEqual([line(d, "questions").state, line(d, "questions").awaits], ["deposited", "answer"]);
  assert.deepEqual([line(d, "demo").state, line(d, "demo").awaits, line(d, "demo").version], ["deposited", "decision", 1]);
  assert.deepEqual(line(d, "framing").verdict, { label: "Verdict de cadrage", option: "Go", green: true });
  assert.equal(line(d, "framing").state, "decided");
  assert.equal(line(d, "pr").verdict, null);
  const revised = card({ course: course().map((g) => ({ ...g, decisions: g.decisions.map((x) => (x.decision === "framing" ? { ...x, option_label: "Réviser", green: false } : x)) })) });
  assert.deepEqual(line(revised, "framing").verdict, { label: "Verdict de cadrage", option: "Réviser", green: false });
  assert.equal(line(card({ groups: groups(none(PR)) }), "pr").state, "expected");
});

test("536:C1 the hand on each line not deposited and not asked; the lock on a wish, at the first step ahead that takes it; none on an archived card", () => {
  const steps = [{ state: "build", label: "Construction", demandable: ["plan"] }];
  const placed = course({ framing: [{ type: "plan", role: "free" }] });
  const fresh = card({ course: placed, groups: groups(PLAN) });
  assert.deepEqual([line(fresh, "plan").ask, line(fresh, "plan").require], [true, null]);
  const wished = card({ course: placed, groups: groups(PLAN), demands: [{ type: "plan", required: false } as never], ask_steps: steps });
  assert.deepEqual([line(wished, "plan").ask, line(wished, "plan").require], [false, { state: "build", label: "Construction" }]);
  const archived = card({ course: placed, groups: groups(PLAN), demands: wished.demands, ask_steps: steps, card: { ...fresh.card, archived_at: "2026-12-01T00:00:00Z" } });
  assert.deepEqual([line(archived, "plan").ask, line(archived, "plan").require, line(archived, "plan").asked], [false, null, "optional"]);
});

test("544:C1 a piece the Gate waits on says why: missing, before the answers (count 0), before the feedback", () => {
  const held = (kind: string, count = 0) => card({ held: [{ reasons: [{ kind, type: "framing", count }] }] as never });
  assert.equal(line(held("missing"), "framing").held, "missing");
  assert.equal(line(held("stale"), "framing").held, "answers");
  assert.equal(line(held("stale", 2), "framing").held, "feedback");
  assert.equal(line(card(), "framing").held, "");
});

test("459 cardIsArtifact: a shelf with a version, or the Diff; the card's own views and an expected piece are not", () => {
  const d = card({ groups: groups(FRAMING, none(DEMO)) });
  assert.equal(cardIsArtifact(d, "framing"), true);
  assert.equal(cardIsArtifact(d, "diff"), true);
  for (const tab of ["demo", "echange", "journal", "timeline", "metrics", "contract", "nope"]) assert.equal(cardIsArtifact(d, tab), false, tab);
});

test("a card that touches no code has no Diff to open or to step to (UX 50)", () => {
  assert.equal(cardIsArtifact(card({ codes: false }), "diff"), false);
  assert.equal(cardIsArtifact(card({ codes: true }), "diff"), true);
});

test("459 cardArtifactTarget: the artifact's page on its latest version, else the card's tab (the Diff, a link)", () => {
  const d = card();
  assert.equal(cardArtifactTarget(d, "framing"), `/cards/1/artifacts/framing/${FRAMING.versions.at(-1)!.n}`);
  assert.equal(cardArtifactTarget(d, "diff"), "/cards/1?vue=diff");
  assert.equal(cardArtifactTarget(d, "pr"), "/cards/1?vue=pr");
  assert.equal(cardArtifactTarget(d, "nope"), "/cards/1?vue=nope");
});

test("a new version nobody judged says no verdict of the one before", () => {
  const reworked = { ...FRAMING, versions: [...FRAMING.versions, { ...FRAMING.versions[1]!, n: 3, decision: null }] };
  assert.equal(line(card({ groups: groups(reworked) }), "framing").verdict, null);
});

// Card 675: a prototype the course places under the framing verdict, deposited before the framing.
const prototyped = (status: "awaited" | "taken", green: boolean) => {
  const PROTO: CardShelf = { ...FRAMING, type: "prototype", label: "Le prototype", form: "prototype", count: 1, awaited: false, versions: [{ ...FRAMING.versions[1]!, decision: null, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, id: 2, type: "prototype" }] }] };
  const under = course().map((g) => ({ ...g, decisions: g.decisions.map((x) => (x.decision === "framing" ? { ...x, status, green, pieces: [...x.pieces, { type: "prototype", role: "answer" as const }] } : x)) }));
  return card({ course: under, groups: [{ label: "Cadrage", types: [{ ...FRAMING, awaited: status === "awaited" }, PROTO] }] });
};

test("675:C2 the prototype and the cadrage both say what they owe", () => {
  const d = prototyped("awaited", false);
  assert.deepEqual([line(d, "prototype").awaits, line(d, "framing").awaits], ["answer", "decision"]);
});

test("675:C6 after « Go » a prototype something followed says it owes nothing", () => {
  assert.equal(line(prototyped("taken", true), "prototype").awaits, "");
});
