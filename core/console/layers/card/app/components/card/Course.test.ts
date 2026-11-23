import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardStage } from "../../utils/cards.ts";
import Course from "./Course.vue";

const COURSE: CardStage[] = [
  {
    stage: "frame", label: "Cadrage", status: "visited", seconds: 14_940, result: false, decisions: [], pieces: [],
    steps: [
      { state: "idea", label: "Idée déposée", status: "visited", visits: [{ entered: "a", left: "b" }], seconds: 3_600 },
      { state: "framing", label: "Cadrage rédigé", status: "visited", visits: [{ entered: "b", left: "c" }], seconds: 11_340 },
    ],
  },
  {
    stage: "build", label: "Construction", status: "current", seconds: 136_800, result: false, decisions: [], pieces: [],
    steps: [
      { state: "planning", label: "Plan", status: "visited", visits: [{ entered: "c", left: "d" }], seconds: 60 },
      { state: "implementation", label: "Implémentation", status: "current", visits: [{ entered: "d", left: null }], seconds: 136_740 },
      { state: "review", label: "Revue", status: "never", visits: [], seconds: 0 },
    ],
  },
  { stage: "ship", label: "Atterrissage", status: "never", seconds: 0, result: true, decisions: [], pieces: [], steps: [{ state: "landing", label: "Atterrissage", status: "never", visits: [], seconds: 0 }] },
];

test("the course draws a segment per stage with its time, and a dot per state, the current one named", async () => {
  const { find, findAll } = await mount(Course, { course: COURSE, focus: null });
  const stages = findAll("[data-test^=card-stage-]");
  assert.deepEqual(stages.map((s) => [s.getAttribute("data-status"), s.querySelector("header")!.textContent]), [
    ["visited", "Cadrage4 h 09"], ["current", "Construction1 j 14 h"], ["never", "Atterrissage—"],
  ]);
  assert.deepEqual(stages.map((s) => s.querySelectorAll("[data-test^=card-step-]").length), [2, 3, 1]);
  assert.equal(find("[data-test=card-stage-build]")!.getAttribute("style")?.includes("flex-grow: 3"), true, "a segment is as wide as it has states");
  const steps = findAll("[data-test^=card-step-]");
  assert.deepEqual(steps.map((s) => s.textContent), ["", "", "", "Implémentation", "", ""]);
  assert.equal(find("[data-test=card-step-implementation]")!.getAttribute("aria-current"), "step");
  assert.equal(find("[data-test=card-step-idea]")!.getAttribute("title"), "Idée déposée · 1 passage · 1 h 00");
  assert.equal(find("[data-test=card-step-review]")!.getAttribute("aria-label"), "Revue : jamais atteinte");
  assert.equal(find("[data-test=card-step-idea]")!.getAttribute("aria-label"), "Idée déposée : passée");
  assert.equal(find("[data-test=card-step-implementation]")!.getAttribute("aria-label"), "Implémentation : en cours");
});

test("a state is put forward with a click on its dot, and taken back with a second one", async () => {
  const { find, emitted, set } = await mount(Course, { course: COURSE, focus: null });
  (find("[data-test=card-step-planning]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.focus?.at(-1), ["planning"]);
  await set({ focus: "planning" });
  assert.equal(find("[data-test=card-step-planning]")!.getAttribute("aria-pressed"), "true");
  (find("[data-test=card-step-planning]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.focus?.at(-1), [null]);
});

test("a stage of one state is that state: its label once, the dot unnamed even when current", async () => {
  const { find } = await mount(Course, { course: [{ stage: "a", label: "Atterrissage", status: "current", seconds: 60, steps: [{ state: "a", label: "Atterrissage", status: "current", visits: [{ entered: "x", left: null }], seconds: 60 }] }], focus: null });
  assert.equal(find("[data-test=card-stage-a]")!.textContent!.split("Atterrissage").length, 2);
});
