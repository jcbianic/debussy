import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardStep } from "../../utils/cards.ts";
import Course from "./Course.vue";

const COURSE: CardStep[] = [
  { state: "framing", label: "Cadrage", status: "visited", visits: [{ entered: "a", left: "b" }], seconds: 14_940 },
  { state: "build", label: "Construction", status: "current", visits: [{ entered: "b", left: "c" }, { entered: "d", left: null }], seconds: 136_800 },
  { state: "delivered", label: "Livrée", status: "never", visits: [], seconds: 0 },
];

test("the course draws each state of the board, the card's visits and time there, the current one marked", async () => {
  const { findAll } = await mount(Course, { course: COURSE, focus: null });
  const steps = findAll("[data-test^=card-step-]");
  assert.deepEqual(steps.map((s) => [s.getAttribute("data-status"), s.textContent]), [
    ["visited", "Cadrage1 passage · 4 h 09"], ["current", "Construction2 passages · 1 j 14 h"], ["never", "Livrée—"],
  ]);
  assert.equal(steps[1]!.getAttribute("aria-current"), "step");
});

test("a state is put forward with a click, and taken back with a second one", async () => {
  const { find, emitted, set } = await mount(Course, { course: COURSE, focus: null });
  (find("[data-test=card-step-build]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.focus?.at(-1), ["build"]);
  await set({ focus: "build" });
  assert.equal(find("[data-test=card-step-build]")!.getAttribute("aria-pressed"), "true");
  (find("[data-test=card-step-build]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.focus?.at(-1), [null]);
});
