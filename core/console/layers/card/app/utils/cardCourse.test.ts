import { test } from "node:test";
import assert from "node:assert/strict";
import { cardProgress } from "./cardCourse.ts";
import { COURSE, courseStep as step } from "../../test/fixtures.ts";

const progress = (course: unknown = COURSE, outcome = "") => cardProgress({ course: course as never, outcome });
const named = (p: ReturnType<typeof progress>) => p.steps.map((s) => s.key);

test("650:C6 every state in order, each decision just before the state it opens, the current state and its rank", () => {
  const p = progress();
  assert.deepEqual(named(p), ["state:framing", "decision:framing", "state:build", "state:validation", "decision:validation", "state:landing"]);
  assert.deepEqual([p.current?.label, p.rank, p.total], ["validation", 3, 4]);
});

test("650:C6 the passages and the durations are each state's; a card on no board has none", () => {
  const visits = [{ entered: "a", left: "b" }, { entered: "c", left: "d" }];
  const course = [{ ...COURSE[1]!, decisions: [], steps: [{ ...step("implement", "current"), visits, seconds: 3600 }] }];
  const p = progress(course);
  assert.deepEqual([p.current?.visits, p.current?.seconds], [2, 3600]);
  assert.deepEqual(progress([]), { steps: [], current: null, rank: 0, total: 0, ended: "" });
});

test("650:C6 a finished card says its end, and the time in the state it stands in is not counted", () => {
  const course = [{ ...COURSE[2]!, decisions: [], steps: [step("validation"), { ...step("landing", "current"), seconds: 248_000 }] }];
  const done = progress(course, "success");
  assert.deepEqual([done.ended, done.current?.seconds], ["success", 0]);
  assert.deepEqual([progress(course, "failure").ended, progress(course).current?.seconds], ["failure", 248_000]);
});
