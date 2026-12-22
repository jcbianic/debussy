import { test } from "node:test";
import assert from "node:assert/strict";
import { flowExits, flowPersona, flowBand, flowGate, flowLit, flowNamed, flowPieces, flowPresence, flowVerdicts, flowWho } from "./boardWho.ts";
import type { BoardFlow } from "./boards.ts";
import { DEBUSSY_FLOW } from "../../test/fixtures.ts";
import { tongueOf } from "../../../../test/i18n.ts";

type S = BoardFlow["states"][number];
const need = (kind: "artifact" | "decision" | "demanded" | "children", label: string, more = {}) => ({ kind, label, hand: kind === "decision" ? "director" as const : kind === "children" ? "children" as const : "handler" as const, demandable: [], form: "", forms: [], id: "", ids: [] as string[], judges: [] as string[], options: [] as { label: string; green: boolean }[], ...more });
const st = (id: string, more: Partial<S> = {}): S => ({ id, label: id.toUpperCase(), stage: id, start: false, end: "", rank: 0, line: 1, anywhere: false, entry: [], types: ["work", "quick"], steward: "", recruits: [], produces: [], ...more });
const GO = [{ label: "Go", green: true }, { label: "Réviser", green: false }];
const flow: BoardFlow = {
  states: [
    st("framing", { start: true, recruits: ["chopin", "clara"] }),
    st("plan", { entry: [need("decision", "Verdict", { id: "framing", options: GO, judges: ["Le cadrage"] }), need("demanded", "", { demandable: ["Prototype"], forms: ["prototype"], ids: ["prototype"] })], recruits: ["farrenc"], types: ["work"] }),
    st("implement", { entry: [need("decision", "Verdict", { id: "framing", options: GO, judges: ["Le cadrage"] }), need("artifact", "Plan", { form: "file", id: "build-plan" })], recruits: ["vivaldi"] }),
    st("landing", { entry: [need("decision", "Validation"), need("artifact", "La PR", { form: "link" }), need("children", "")], steward: "schubert" }),
  ],
  edges: [], stages: [], stage_edges: [], flat: true,
  types: [
    { id: "work", label: "work", states: ["framing", "plan", "implement", "landing"], handler: "bach", verdicts: [{ state: "plan", decision: "framing", label: "Verdict", same_as: "" }, { state: "implement", decision: "framing", label: "Verdict", same_as: "plan" }, { state: "landing", decision: "validation", label: "Validation", same_as: "" }] },
    { id: "quick", label: "quick", states: ["framing", "implement", "landing"], handler: "bach", verdicts: [{ state: "implement", decision: "framing", label: "Verdict", same_as: "" }, { state: "landing", decision: "validation", label: "Validation", same_as: "" }] },
  ],
  steward: "beethoven", watch: { agent: "beethoven", stalled: 15 }, unplaced: ["tchai"],
  agents: ["beethoven", "bach", "chopin", "clara", "farrenc", "vivaldi", "schubert", "tchai"].map((agent) => ({ agent, agent_name: agent.toUpperCase(), has_face: agent !== "clara", title: "", description: "" })),
};

test("with a type chosen, the mark is full where the gate is the first to ask the verdict and dimmed, naming the state, where it asks it again", () => {
  assert.deepEqual(flowVerdicts(flow, "plan", "work"), [{ label: "Verdict", same: "", options: GO }]);
  assert.deepEqual(flowVerdicts(flow, "implement", "work"), [{ label: "Verdict", same: "PLAN", options: GO }]);
  assert.deepEqual(flowVerdicts(flow, "implement", "quick"), [{ label: "Verdict", same: "", options: GO }]);
  assert.deepEqual(flowVerdicts(flow, "framing", "work"), []);
});

test("with every type, no way is chosen: each gate that asks a verdict carries the full mark", () => {
  assert.deepEqual(["plan", "implement", "landing", "framing"].map((id) => flowVerdicts(flow, id, "").length), [1, 1, 1, 0]);
  assert.ok(flowVerdicts(flow, "implement", "").every((v) => v.same === ""));
});

test("a state off the path of the type chosen carries no mark", () => {
  assert.deepEqual(flowVerdicts(flow, "plan", "quick"), []);
});

test("the pieces of a gate are its artifacts by form, what the Director may demand, and the sub-cards; a verdict is no piece", () => {
  assert.deepEqual(flowPieces(flow.states[1]!), [{ kind: "demand", label: "Prototype", form: "prototype" }]);
  assert.deepEqual(flowPieces(flow.states[3]!), [{ kind: "artifact", label: "La PR", form: "link" }, { kind: "children", label: "", form: "" }]);
  assert.deepEqual(flowPieces(flow.states[0]!), []);
});

test("who stands on a state: its Stage Steward as a post, then its recruits", () => {
  assert.deepEqual(flowWho(flow.states[3]!), [{ agent: "schubert", kind: "post" }]);
  assert.deepEqual(flowWho(flow.states[0]!), [{ agent: "chopin", kind: "recruit" }, { agent: "clara", kind: "recruit" }]);
});

test("the band: the Board Steward and the watch once each, whoever stands on a state with the states they stand on, and those placed nowhere", () => {
  const band = flowBand(flow);
  assert.deepEqual(band.board, [{ agent: "beethoven", posts: ["steward", "watch"] }]);
  assert.deepEqual(band.states.map((p) => [p.agent, p.kind, p.n]), [["dir", "director", 3], ["chopin", "recruit", 1], ["clara", "recruit", 1], ["farrenc", "recruit", 1], ["vivaldi", "recruit", 1], ["schubert", "post", 1]]);
  assert.deepEqual(band.unplaced, ["tchai"]);
});

test("lighting an agent lights the states it stands on, the Director's the gates that ask a verdict; nobody lit lights all", () => {
  assert.equal(flowLit(flow, ""), null);
  assert.deepEqual([...flowLit(flow, "vivaldi")!], ["implement"]);
  assert.deepEqual([...flowLit(flow, "dir")!], ["plan", "implement", "landing"]);
});

test("who steps in on a state, by level: on the state (the Director, a post, the recruits), through its type (its handler, with the types it leads) and on the whole board", () => {
  const at = (id: string, type = "") => flowPresence(flow, flow.states.find((s) => s.id === id)!, type).map((p) => [p.level, p.agent, p.kind, p.types.join("+")]);
  assert.deepEqual(at("plan"), [["state", "farrenc", "recruit", ""], ["state", "dir", "director", ""], ["type", "bach", "handler", "work"], ["board", "beethoven", "steward", ""]]);
  assert.deepEqual(at("landing"), [["state", "schubert", "post", ""], ["state", "dir", "director", ""], ["type", "bach", "handler", "work+quick"], ["board", "beethoven", "steward", ""]]);
  assert.deepEqual(at("framing").map((p) => p[0]), ["state", "state", "type", "board"]);
});

test("the Director's row of a state says the verdict, or the one it only asks again on the type's path", () => {
  const dir = (id: string, type: string) => flowPresence(flow, flow.states.find((s) => s.id === id)!, type).find((p) => p.agent === "dir")!.verdicts;
  assert.deepEqual(dir("implement", "work"), [{ label: "Verdict", same: "PLAN", options: GO }]);
  assert.deepEqual(dir("implement", ""), [{ label: "Verdict", same: "", options: GO }]);
});

test("the gate of a state, by hand: the verdict (with the option that opens it, what it judges, the one it only asks again), what is demanded, the pieces, the sub-cards, each with the line of the file that asks it", () => {
  const at = (id: string, type = "") => flowGate(flow, flow.states.find((s) => s.id === id)!, type).map((g) => [g.hand, g.rows.map((r) => [r.kind, r.label, r.same, r.code])]);
  assert.deepEqual(at("plan", "work"), [["director", [["decision", "Verdict", "", 'when : decision = "framing"'], ["demand", "Prototype", "", 'demandable = ["prototype"]']]]]);
  assert.deepEqual(at("implement", "work"), [["director", [["decision", "Verdict", "PLAN", 'when : decision = "framing"']]], ["handler", [["artifact", "Plan", "", 'when : artifact = "build-plan"']]]]);
  assert.deepEqual(at("landing").map((g) => g[0]), ["director", "handler", "children"]);
  assert.deepEqual(at("framing"), []);
  const verdict = flowGate(flow, flow.states[1]!, "work")[0]!.rows[0]!;
  assert.deepEqual([verdict.option, verdict.judges], ["Go", ["Le cadrage"]]);
});

test("the Board Steward before it has a conversation is still a face and a name: the drawing's table of agents says them", () => {
  assert.deepEqual(flowPersona(flow, "beethoven"), { id: "beethoven", name: "BEETHOVEN", has_face: true });
  assert.deepEqual(flowPersona(flow, "clara"), { id: "clara", name: "CLARA", has_face: false });
  assert.equal(flowPersona(flow, "nobody"), null);
  assert.equal(flowPersona(null, "beethoven"), null);
});

test("393:C3 an agent of the drawing is named with its title, and by its name alone without one", () => {
  const titled = { ...flow, agents: flow.agents.map((a) => (a.agent === "bach" ? { ...a, title: "Dev" } : a)) } as BoardFlow;
  assert.equal(flowNamed(titled, "bach", { name: "Jean", face: null }, tongueOf("fr")), "BACH, Dev");
  assert.equal(flowNamed(titled, "chopin", { name: "Jean", face: null }, tongueOf("fr")), "CHOPIN");
  assert.equal(flowNamed(titled, "dir", { name: "Jean", face: null }, tongueOf("fr")), "Jean");
});

const flowHost = (f: BoardFlow, state: string, type: string) => f.states.find((h) => flowExits(f, h.id, type).some((s) => s.id === state))?.id ?? "";

test("529:H1 a gate is carried by the state before it on the path: linear, several sources, a back edge ignored", () => {
  assert.equal(flowHost(DEBUSSY_FLOW, "review", "work"), "implement");
  assert.equal(flowHost(DEBUSSY_FLOW, "plan", "work"), "go");
  assert.equal(flowHost(DEBUSSY_FLOW, "plan", ""), "go");
  assert.equal(flowHost(DEBUSSY_FLOW, "implement", "work"), "plan");
});

test("529:H2 a type chosen changes the host; off its path there is none; the birth state keeps its own gate", () => {
  assert.equal(flowHost(DEBUSSY_FLOW, "implement", "quick"), "go");
  assert.equal(flowHost(DEBUSSY_FLOW, "implement", ""), "plan");
  assert.equal(flowHost(DEBUSSY_FLOW, "delivered", "large"), "go");
  assert.equal(flowHost(DEBUSSY_FLOW, "plan", "quick"), "");
  assert.equal(flowHost(flow, "implement", ""), "implement");
});

test("529:H3 a box carries the gates of the states it opens, in the board's order; Fermée carries none", () => {
  assert.deepEqual(flowExits(DEBUSSY_FLOW, "go", "work").map((s) => s.id), ["plan"]);
  assert.deepEqual(flowExits(DEBUSSY_FLOW, "go", "quick").map((s) => s.id), ["implement"]);
  assert.deepEqual(flowExits(DEBUSSY_FLOW, "closed", "").map((s) => s.id), []);
  const all = DEBUSSY_FLOW.states.flatMap((h) => flowExits(DEBUSSY_FLOW, h.id, "").map((s) => s.id));
  assert.deepEqual([...all].sort(), DEBUSSY_FLOW.states.filter((s) => s.entry.length).map((s) => s.id).sort());
});

test("529:H4 a verdict asked again names the state that carries the first one; the Director is lit where he gives his verdict", () => {
  assert.equal(flowVerdicts(DEBUSSY_FLOW, "implement", "work")[0]!.same, "En attente du Go");
  assert.deepEqual([...flowLit(DEBUSSY_FLOW, "dir", "work")!].sort(), ["go", "plan", "validation"]);
  assert.deepEqual([...flowLit(DEBUSSY_FLOW, "dir", "quick")!].sort(), ["go", "validation"]);
});

test("529:C6 the Director stands on the state where he gives his verdict, not on the one it opens", () => {
  const dir = (id: string, type: string) => flowPresence(DEBUSSY_FLOW, DEBUSSY_FLOW.states.find((s) => s.id === id)!, type).find((p) => p.agent === "dir");
  assert.deepEqual(dir("go", "work")!.verdicts.map((v) => [v.label, v.same]), [["Verdict de cadrage", ""]]);
  assert.deepEqual(dir("plan", "work")!.verdicts.map((v) => v.same), ["En attente du Go"]);
  assert.equal(dir("implement", "work"), undefined);
});

test("529:H5 the host is before the state: a forward edge from a later state is no host; with a type, the order is its path", () => {
  const e = (source: string, target: string, types: string[] = []) => ({ source, target, types, back: false });
  const f: BoardFlow = { ...flow, states: ["a", "b", "c"].map((id) => st(id, { entry: [need("artifact", "X")], types: ["work"] })), edges: [e("c", "a"), e("a", "b", ["work"]), e("c", "b", ["work"])], types: [{ id: "work", label: "work", states: ["a", "b", "c"], handler: "", verdicts: [] }] };
  assert.equal(flowHost(f, "b", ""), "a");
  assert.equal(flowHost(f, "b", "work"), "a");
  const path: BoardFlow = { ...f, states: f.states, edges: [e("a", "b", ["work"]), e("a", "c", ["work"]), e("b", "c", ["x"])], types: [{ ...f.types[0]!, states: ["a", "c", "b"] }] };
  assert.equal(flowHost(path, "b", "work"), "a");
  assert.equal(flowHost(path, "c", "work"), "a");
});

test("641:C4 the blockers condition is a row of its own hand, and a piece of the gate", () => {
  const state = { ...flow.states[3]!, entry: [{ ...need("children", ""), kind: "blockers" as const, hand: "blockers" as const, label: "Intégrée", id: "integrated" }] };
  assert.deepEqual(flowPieces(state), [{ kind: "blockers", label: "Intégrée", form: "" }]);
  assert.deepEqual(flowGate(flow, state, "").map((g) => [g.hand, g.rows.map((r) => [r.kind, r.label, r.code])]), [["blockers", [["blockers", "Intégrée", 'when : blockers = "integrated"']]]]);
});
