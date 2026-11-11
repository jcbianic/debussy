import { test } from "node:test";
import assert from "node:assert/strict";
import { askBody, emptyAsk } from "./ask.ts";

test("nothing picked asks for nothing", () => {
  assert.equal(askBody(emptyAsk()), null);
  assert.equal(askBody({ to: "validation", picks: { shots: "" } }), null);   // a step with no type asks nothing
});

test("each type picked goes to the demand, required or optional, in the order they were picked; the step goes with it", () => {
  const form = { to: "validation", picks: { shots: "required", proto: "optional", plan: "", demo: "required" } } as const;
  assert.deepEqual(askBody(form), { to: "validation", required: ["shots", "demo"], optional: ["proto"] });
  assert.deepEqual(askBody({ to: "", picks: { proto: "optional" } }), { to: "", required: [], optional: ["proto"] });   // the next step
});
