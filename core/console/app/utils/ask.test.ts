import { test } from "node:test";
import assert from "node:assert/strict";
import { askBody, askForm, emptyAsk, wishBody, requireBody } from "./ask.ts";

test("nothing picked asks for nothing", () => {
  assert.equal(askBody(emptyAsk()), null);
  assert.equal(askBody({ to: "validation", picks: { shots: "" } }), null);   // a step with no type asks nothing
});

test("each type picked goes to the demand, required or optional, in the order they were picked; the step goes with it", () => {
  const form = { to: "validation", picks: { shots: "required", proto: "optional", plan: "", demo: "required" } } as const;
  assert.deepEqual(askBody(form), { to: "validation", required: ["shots", "demo"], optional: ["proto"] });
  assert.deepEqual(askBody({ to: "", picks: { proto: "optional" } }), { to: "", required: [], optional: ["proto"] });   // the next step
});

test("a demand gives back the form it was made from", () => {
  const form = { to: "validation", picks: { shots: "required", proto: "optional" } } as const;
  assert.deepEqual(askForm(askBody(form)!), form);
  assert.deepEqual(askForm({ required: [], optional: ["proto"] }), { to: "", picks: { proto: "optional" } });
});

test("536 wishBody: anytime, optional, no step, no note", () => {
  assert.deepEqual(wishBody("report"), { anytime: true, optional: ["report"] });
});

test("536 requireBody: the step's demand kept, the type moved to required; the wishes and the other steps left out", () => {
  const d = (type: string, state: string, required: boolean) => ({ type, state, required, type_label: type, state_label: "", deposited: false, missing: true, always: false, description: "" });
  const demands = [d("plan", "validation", true), d("review", "validation", false), d("note", "build", false), d("report", "", false), d("architecture", "validation", false)];
  assert.deepEqual(requireBody(demands, "validation", "architecture"), { to: "validation", required: ["plan", "architecture"], optional: ["review"] });
  assert.deepEqual(requireBody(demands, "landing", "report"), { to: "landing", required: ["report"], optional: [] }, "no demand yet on that step");
});
