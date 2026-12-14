import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { detail } from "../../../test/fixtures.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Course from "./Course.vue";

// The course of a Debussy-shaped type, the card at « À valider » waiting in its landing: Cadrage ◆ Verdict de cadrage, Construction, then the result stage.
const step = (state: string, status: string, label = state, more = {}) => ({ state, label, status, visits: [], seconds: 0, ...more });
const framing = { decision: "framing", label: "Verdict de cadrage", status: "taken", option: "go", option_label: "Go", green: true, before: "build", opens: "build", pieces: [{ type: "framing", role: "judged" }, { type: "questions", role: "answer" }] };
const validation = { decision: "validation", label: "Validation", status: "awaited", option: "", option_label: "", green: false, before: "landing", opens: "validation", pieces: [{ type: "demo", role: "judged" }] };
const COURSE = [
  { stage: "framing", label: "Cadrage", status: "visited", seconds: 0, result: false, decisions: [], pieces: [], steps: [step("framing", "visited")] },
  { stage: "build", label: "Construction", status: "visited", seconds: 0, result: false, decisions: [framing], pieces: [], steps: [step("build", "visited")] },
  { stage: "validation", label: "À valider", status: "current", seconds: 0, result: true, decisions: [validation], pieces: [{ type: "pr", role: "entry" }], steps: [step("validation", "visited", "À valider"), step("landing", "current", "Atterrissage")] },
] as unknown as CardDetail["course"];
const PROPS = (more = {}) => ({ detail: detail({ course: COURSE, outcome: "", ...more }) });
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

test("523:C1 the rail draws « À toi », then the stages and the decisions, and nothing else", async () => {
  const { find, findAll } = await mount(Course, PROPS(), { head: () => "HEAD" });
  assert.deepEqual(findAll("[data-test=card-course] [data-row]").map((li) => li.getAttribute("data-row")), ["stage:framing", "decision:framing", "stage:build", "stage:validation", "decision:validation"]);
  const nav = find("[data-test=card-course]")!;
  assert.equal(nav.firstElementChild!.textContent, "HEAD", "« À toi » is first");
  assert.equal(nav.lastElementChild!.tagName, "UL");
  assert.equal(nav.querySelectorAll("button, a, [data-test=card-course-interactive], [data-test=card-course-observability]").length, 0, "no piece, no tool, no title, no link");
  assert.deepEqual([...nav.querySelectorAll("[role=tab]")].map((t) => t.getAttribute("data-row")), ["stage:framing", "stage:build", "stage:validation"], "the stages are the tabs, the decisions are not");
  const none = await mount(Course, PROPS({ course: [] }));
  assert.equal(none.findAll("[data-row]").length, 0, "a card on no board has an empty rail");
});

test("523:C2 a stage says its name and duration on its first line, its sub-state and ×n on the second; ×n is said in words", async () => {
  const again = { visits: [{ entered: "a", left: "b" }, { entered: "c", left: "d" }] };
  const course = COURSE.map((g) => (g.stage === "build" ? { ...g, seconds: 25_500, steps: [step("plan", "visited"), step("implement", "visited", "impl.", again), step("review", "visited")] } : g.result ? { ...g, seconds: 600 } : g)) as unknown as CardDetail["course"];
  const { find } = await mount(Course, PROPS({ course }));
  const build = find("[data-test=card-stage-build]")!;
  assert.equal(text(build.querySelector(".card-stage__first")), "Construction 7 h 05");
  assert.match(text(build.querySelector(".card-stage__second")), /^passée · impl\. ×2/);
  assert.equal(text(build.querySelector(".card-stage__again")), "impl. ×2");
  assert.equal(text(build.querySelector(".sr-only")), "impl. visitée 2 fois", "said in words for a reader");
  assert.equal(build.querySelector(".card-stage__again")!.getAttribute("aria-hidden"), "true");
  assert.equal(text(find("[data-test=card-stage-validation] .card-stage__second")), "en cours · Atterrissage");
  assert.equal(text(find("[data-test=card-stage-validation] .card-stage__first")), "À valider 10 min");
  assert.equal(text(find("[data-test=card-stage-framing] .card-stage__first")), "Cadrage", "no time, none said");
  assert.equal(find("[data-test=card-stage-framing] .card-stage__again"), null);
});

test("523:C3 a decision: tinted and « attend ta décision » when awaited, a tick and its option once taken, dotted and « à venir » to come", async () => {
  const { find } = await mount(Course, PROPS());
  const row = (id: string) => find(`[data-test=card-frieze-${id}]`)!;
  assert.equal(row("validation").getAttribute("data-status"), "awaited");
  assert.match(row("validation").textContent!, /attend ta décision/);
  assert.equal(row("framing").getAttribute("data-status"), "taken");
  assert.match(row("framing").textContent!, /Verdict de cadrage.*Go/);
  assert.ok(row("framing").querySelector("[data-test=card-frieze-tick]"), "a tick");
  const ahead = await mount(Course, PROPS({ course: COURSE.map((g) => ({ ...g, status: "never", decisions: g.decisions.map((x) => ({ ...x, status: "upcoming", option: "", option_label: "" })) })) }));
  assert.equal(ahead.find("[data-test=card-frieze-validation]")!.textContent, "Validationà venir");
  assert.equal(ahead.find("[data-test=card-frieze-validation]")!.hasAttribute("data-future"), true);
  assert.equal(ahead.find("[data-test=card-stage-build]")!.hasAttribute("data-future"), true);
  assert.equal(ahead.find("[data-test=card-stage-build] .card-stage__second")!.textContent, "jamais atteinte");
});

test("523:C7 a finished card says its end on its last stage, never « en cours »", async () => {
  const course = COURSE.map((g) => (g.result ? { ...g, seconds: 250_000, steps: [step("validation", "visited"), step("landing", "current", "Atterrissage", { seconds: 248_000 })] } : g)) as unknown as CardDetail["course"];
  const done = await mount(Course, PROPS({ course, outcome: "success" }));
  assert.equal(text(done.find("[data-test=card-stage-validation] .card-stage__second")), "finie, réussie · Atterrissage");
  assert.equal(text(done.find("[data-test=card-stage-validation] .card-stage__first")), "À valider 33 min", "the time stops at the end");
  assert.equal(done.find("[data-test=card-stage-validation]")!.getAttribute("data-ended"), "success");
  assert.doesNotMatch(done.find("[data-test=card-course]")!.textContent!, /en cours/);
  const failed = await mount(Course, PROPS({ course, outcome: "failure" }));
  assert.match(text(failed.find("[data-test=card-stage-validation] .card-stage__second")), /^finie, échouée/);
  const going = await mount(Course, PROPS({ course }));
  assert.match(text(going.find("[data-test=card-stage-validation] .card-stage__second")), /^en cours/);
});

const key = (k: string) => { const e = new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }); document.activeElement!.dispatchEvent(e); return e; };
const tab = (find: (s: string) => Element | null, stage: string) => find(`[data-test=card-stage-${stage}]`) as HTMLElement;

test("523:C4 the stages are a vertical tablist: ↑ ↓ move between stages, not decisions; Enter or a click chooses", async () => {
  const { find, emitted } = await mount(Course, { ...PROPS(), stage: "build" });
  const list = find("[role=tablist]")!;
  assert.equal(list.getAttribute("aria-orientation"), "vertical");
  assert.equal(tab(find, "build").getAttribute("aria-selected"), "true");
  assert.equal(tab(find, "framing").getAttribute("aria-selected"), "false");
  assert.deepEqual([...list.querySelectorAll("[role=tab]")].map((t) => (t as HTMLElement).tabIndex), [-1, 0, -1], "the chosen stage alone is in the tab order");
  assert.ok([...list.children].filter((li) => li.getAttribute("role") !== "tab").every((li) => li.getAttribute("role") === "presentation"), "a decision is not a tab");
  tab(find, "build").focus();
  assert.equal(key("ArrowDown").defaultPrevented, true);
  assert.equal(document.activeElement?.getAttribute("data-test"), "card-stage-validation", "from Construction to À valider, over nothing (the diamond is between)");
  key("ArrowDown");
  assert.equal(document.activeElement?.getAttribute("data-test"), "card-stage-validation", "none after the last");
  key("ArrowUp"); key("ArrowUp"); key("ArrowUp");
  assert.equal(document.activeElement?.getAttribute("data-test"), "card-stage-framing");
  assert.equal(emitted.stage?.length ?? 0, 0, "the focus alone: nothing is chosen until Enter or a click");
  key("Enter");
  tab(find, "validation").click();
  assert.deepEqual(emitted.stage!.map((a) => a[0]), ["framing", "validation"]);
});

test("523:C4 a stage's accessible name says its status, its time and its states visited more than once", async () => {
  const again = { visits: [{ entered: "a", left: "b" }, { entered: "c", left: "d" }] };
  const course = COURSE.map((g) => (g.stage === "build" ? { ...g, seconds: 25_500, steps: [step("plan", "visited"), step("implement", "visited", "impl.", again)] } : g)) as unknown as CardDetail["course"];
  const { find } = await mount(Course, { ...PROPS({ course }), stage: "build" });
  assert.equal(tab(find, "build").getAttribute("aria-label"), "Construction, passée, 7 h 05, impl. visitée 2 fois");
  assert.equal(tab(find, "framing").getAttribute("aria-label"), "Cadrage, passée");
});

test("523:C4 with no stage chosen, the first stage is in the tab order", async () => {
  const { find } = await mount(Course, PROPS());
  assert.equal(tab(find, "framing").tabIndex, 0);
  assert.equal(tab(find, "build").tabIndex, -1);
});
