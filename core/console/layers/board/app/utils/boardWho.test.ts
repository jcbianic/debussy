import { test } from "node:test";
import assert from "node:assert/strict";
import { flowBand, flowLit, flowPieces, flowPresence, flowVerdicts, flowWho } from "./boardWho.ts";
import type { BoardFlow } from "./boards.ts";

type S = BoardFlow["states"][number];
const need = (kind: "artifact" | "decision" | "demanded" | "children", label: string, more = {}) => ({ kind, label, hand: kind === "decision" ? "director" as const : kind === "children" ? "children" as const : "handler" as const, demandable: [], form: "", forms: [], ...more });
const st = (id: string, more: Partial<S> = {}): S => ({ id, label: id.toUpperCase(), stage: id, start: false, end: "", rank: 0, line: 1, anywhere: false, entry: [], types: ["work", "quick"], steward: "", recruits: [], ...more });
const flow: BoardFlow = {
  states: [
    st("framing", { start: true, recruits: ["chopin", "clara"] }),
    st("plan", { entry: [need("decision", "Verdict"), need("demanded", "", { demandable: ["Prototype"], forms: ["prototype"] })], recruits: ["farrenc"], types: ["work"] }),
    st("implement", { entry: [need("decision", "Verdict"), need("artifact", "Plan", { form: "file" })], recruits: ["vivaldi"] }),
    st("landing", { entry: [need("decision", "Validation"), need("artifact", "La PR", { form: "link" }), need("children", "")], steward: "schubert" }),
  ],
  edges: [], stages: [], stage_edges: [], flat: true,
  types: [
    { id: "work", label: "work", states: ["framing", "plan", "implement", "landing"], handler: "bach", verdicts: [{ state: "plan", decision: "framing", label: "Verdict", same_as: "" }, { state: "implement", decision: "framing", label: "Verdict", same_as: "plan" }, { state: "landing", decision: "validation", label: "Validation", same_as: "" }] },
    { id: "quick", label: "quick", states: ["framing", "implement", "landing"], handler: "bach", verdicts: [{ state: "implement", decision: "framing", label: "Verdict", same_as: "" }, { state: "landing", decision: "validation", label: "Validation", same_as: "" }] },
  ],
  steward: "beethoven", watch: { agent: "beethoven", stalled: 15 }, unplaced: ["tchai"],
  agents: ["beethoven", "bach", "chopin", "clara", "farrenc", "vivaldi", "schubert", "tchai"].map((agent) => ({ agent, agent_name: agent.toUpperCase(), has_face: agent !== "clara" })),
};

test("with a type chosen, the mark is full where the gate is the first to ask the verdict and dimmed, naming the state, where it asks it again", () => {
  assert.deepEqual(flowVerdicts(flow, "plan", "work"), [{ label: "Verdict", same: "" }]);
  assert.deepEqual(flowVerdicts(flow, "implement", "work"), [{ label: "Verdict", same: "PLAN" }]);
  assert.deepEqual(flowVerdicts(flow, "implement", "quick"), [{ label: "Verdict", same: "" }]);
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
  assert.deepEqual(at("plan"), [["state", "dir", "director", ""], ["state", "farrenc", "recruit", ""], ["type", "bach", "handler", "work"], ["board", "beethoven", "steward", ""]]);
  assert.deepEqual(at("landing"), [["state", "dir", "director", ""], ["state", "schubert", "post", ""], ["type", "bach", "handler", "work+quick"], ["board", "beethoven", "steward", ""]]);
  assert.deepEqual(at("framing").map((p) => p[0]), ["state", "state", "type", "board"]);
});

test("the Director's row of a state says the verdict, or the one it only asks again on the type's path", () => {
  const dir = (id: string, type: string) => flowPresence(flow, flow.states.find((s) => s.id === id)!, type).find((p) => p.agent === "dir")!.verdicts;
  assert.deepEqual(dir("implement", "work"), [{ label: "Verdict", same: "PLAN" }]);
  assert.deepEqual(dir("implement", ""), [{ label: "Verdict", same: "" }]);
});
