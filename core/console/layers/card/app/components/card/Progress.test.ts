import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { cardProgress } from "../../utils/cardCourse.ts";
import { COURSE, courseStep } from "../../../test/fixtures.ts";
import Progress from "./Progress.vue";

const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
const of = (course: unknown = COURSE, outcome = "") => ({ progress: cardProgress({ course: course as never, outcome }) });

test("650:C6 one line says the current state and its rank; a click unfolds every state and decision, the durations and the passages", async () => {
  const course = COURSE.map((g) => (g.stage === "build" ? { ...g, steps: [{ ...courseStep("build"), seconds: 25_500, visits: [{ entered: "a", left: "b" }, { entered: "c", left: "d" }] }] } : g));
  const { find, findAll } = await mount(Progress, of(course));
  assert.equal(text(find("[data-test=card-progress-now]")), "validation3/4");
  assert.deepEqual(findAll(".card-prog__ticks i").map((i) => [i.getAttribute("data-s"), i.hasAttribute("data-decision")]), [["visited", false], ["taken", true], ["visited", false], ["current", false], ["awaited", true], ["never", false]]);
  assert.equal(find("[data-test=card-progress-steps]"), null, "folded at first");
  (find("[data-test=card-progress-now]") as HTMLElement).click();
  await nextTick();
  assert.equal(find("[data-test=card-progress-now]")!.getAttribute("aria-expanded"), "true");
  assert.deepEqual(findAll("[data-test=card-progress-steps] li").map(text), ["framing", "Verdict de cadrageGo", "build×27 h 05 min", "validation", "Validationà vous", "landing"]);
});

test("650:C6 a finished card keeps the drawing of its state, says its end and no n/N", async () => {
  const course = [{ ...COURSE[2]!, decisions: [], steps: [courseStep("landing", "current")] }];
  const { find } = await mount(Progress, of(course, "success"));
  assert.equal(find("[data-test=card-course-progress]")!.getAttribute("data-ended"), "success");
  assert.equal(text(find("[data-test=card-progress-now]")), "landingfinie, réussie");
});

test("a card on no board draws no progress", async () => {
  const { find } = await mount(Progress, of([]));
  assert.equal(find("[data-test=card-course-progress]"), null);
});
