import { test } from "node:test";
import assert from "node:assert/strict";
import { askBody, askForm, emptyAsk, wishBody } from "./ask.ts";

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

test("536 wishBody: anytime, optional, the note", () => {
  assert.deepEqual(wishBody("report", "pour juger"), { anytime: true, optional: ["report"], note: "pour juger" });
  assert.deepEqual(wishBody("report", ""), { anytime: true, optional: ["report"], note: "" }, "the note is optional");
});
