import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING, PR, QUESTIONS, detail } from "../../../test/fixtures.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Course from "./Course.vue";

// The course of a Debussy-shaped type, the card at « À valider » waiting in its landing: Cadrage ◆ Verdict de cadrage, Construction, then the result stage.
const step = (state: string, status: string, label = state) => ({ state, label, status, visits: [], seconds: 0 });
const framing = { decision: "framing", label: "Verdict de cadrage", status: "taken", option: "go", option_label: "Go", green: true, before: "build", opens: "build", pieces: [{ type: "framing", role: "judged" }, { type: "questions", role: "answer" }] };
const validation = { decision: "validation", label: "Validation", status: "awaited", option: "", option_label: "", green: false, before: "landing", opens: "validation", pieces: [{ type: "demo", role: "judged" }] };
const COURSE = [
  { stage: "framing", label: "Cadrage", status: "visited", seconds: 0, result: false, decisions: [], pieces: [], steps: [step("framing", "visited")] },
  { stage: "build", label: "Construction", status: "visited", seconds: 0, result: false, decisions: [framing], pieces: [], steps: [step("build", "visited")] },
  { stage: "validation", label: "À valider", status: "current", seconds: 0, result: true, decisions: [validation], pieces: [{ type: "pr", role: "entry" }], steps: [step("validation", "visited", "À valider"), step("landing", "current", "Atterrissage")] },
] as unknown as CardDetail["course"];
const PROPS = (more = {}) => ({ detail: detail({ course: COURSE, groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, PR] }], journal: [], ...more }), active: "demo", diff: 12 });

test("the frieze draws the course as a column: its stages, its decisions with their pieces under them, the result stage with Diff and Metrics, the Journal and the Timeline at the foot", async () => {
  const { find, findAll } = await mount(Course, PROPS());
  assert.deepEqual(findAll("[data-test=card-course] [data-row]").map((li) => li.getAttribute("data-row")), [
    "stage:framing", "decision:framing", "piece:framing", "piece:questions", "stage:build",
    "stage:validation", "piece:demo", "tool:diff", "tool:metrics", "decision:validation", "piece:pr",
    "tool:journal", "tool:timeline",
  ]);
  assert.ok(find("[data-test=card-course]"));
});

test("a stage line says its name, its status, and the state the card waits in when it holds several", async () => {
  const { find } = await mount(Course, PROPS());
  const text = (id: string) => find(`[data-test=card-stage-${id}]`)!.textContent!.replace(/\s+/g, " ").trim();
  assert.equal(text("framing"), "Cadrage · passée");
  assert.equal(text("validation"), "À valider · en cours · Atterrissage");
});

test("a decision shows a diamond, tinted when it awaits the Director; taken, a tick and the option; to come, dotted", async () => {
  const { find } = await mount(Course, PROPS());
  const row = (id: string) => find(`[data-test=card-frieze-${id}]`)!;
  assert.equal(row("validation").getAttribute("data-status"), "awaited");
  assert.match(row("validation").textContent!, /Validation.*attend ta décision/);
  assert.equal(row("framing").getAttribute("data-status"), "taken");
  assert.match(row("framing").textContent!, /Verdict de cadrage.*Go/);
  assert.ok(row("framing").querySelector("svg, .iconify, [data-test=card-frieze-tick]"), "a tick");
  const ahead = await mount(Course, PROPS({ course: COURSE.map((g) => ({ ...g, status: "never", decisions: g.decisions.map((x) => ({ ...x, status: "upcoming", option: "", option_label: "" })) })) }));
  assert.equal(ahead.find("[data-test=card-frieze-validation]")!.hasAttribute("data-future"), true);
  assert.equal(ahead.find("[data-test=card-stage-build]")!.hasAttribute("data-future"), true);
  assert.equal(ahead.find("[data-row='piece:demo']")!.hasAttribute("data-future"), true);
});

test("a piece line says its name, its version and time, then its state: awaiting the verdict, decided, expected, optional", async () => {
  const { find } = await mount(Course, PROPS());
  const row = (type: string) => find(`[data-test=card-tab-${type}]`)!;
  const cells = (type: string) => [".card-line__name", ".card-line__meta", ".card-line__tag"].map((c) => row(type).querySelector(c)?.textContent ?? "");
  assert.deepEqual(cells("demo").map((c, i) => (i === 1 ? c.replace(/\d\d:\d\d/, "hh:mm") : c)), ["La démo", "v1 · 08/11 hh:mm", "attend ton avis"]);   // the deposit's time, as the page says it everywhere
  assert.deepEqual(cells("framing").map((c, i) => (i === 1 ? c.replace(/\d\d:\d\d/, "hh:mm") : c)), ["Le cadrage", "v2 · 08/11 hh:mm", "tranchée"]);
  assert.equal(row("questions").querySelector("[data-test=card-tab-count-questions]")!.textContent, "1/2");
  const none = { ...PR, count: 0, versions: [] };
  const empty = await mount(Course, PROPS({ groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, none] }] }));
  assert.deepEqual([".card-line__name", ".card-line__meta", ".card-line__tag"].map((c) => empty.find(`[data-test=card-tab-pr] ${c}`)?.textContent ?? null), ["La PR", null, "attendue"]);   // nothing deposited: no version, no time
  const free = await mount(Course, PROPS({ course: [{ ...COURSE[0], pieces: [{ type: "pr", role: "free" }] }], groups: [{ label: "", types: [none] }] }));
  assert.equal(free.find("[data-test=card-tab-pr] .card-line__tag")!.textContent, "facultative");
});

test("a click on a line asks for its view; the open one is selected, the others are not", async () => {
  const { find, findAll, emitted, set } = await mount(Course, PROPS());
  assert.deepEqual(findAll("[role=tab]").filter((b) => b.getAttribute("aria-selected") === "true").map((b) => b.id), ["card-tab-demo"]);
  (find("[data-test=card-tab-diff]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.select?.at(-1), ["diff"]);
  (find("[data-test=card-tab-metrics]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.select?.at(-1), ["metrics"]);
  (find("[data-test=card-tab-framing]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.select?.at(-1), ["framing"]);
  await set({ active: "journal" });
  assert.equal(find("#card-tab-journal")!.getAttribute("aria-selected"), "true");
  assert.equal(find("#card-tab-demo")!.getAttribute("aria-selected"), "false");
});

test("the Diff says how many files, the Journal how many lines; the Director's demand stays marked on its piece", async () => {
  const { find } = await mount(Course, PROPS({ demands: [{ type: "pr", missing: true, required: false }] }));
  assert.match(find("[data-test=card-tab-diff]")!.textContent!, /Diff\s*12/);
  assert.equal(find("[data-test=card-tab-diff]")!.id, "card-tab-diff");
  assert.ok(find("#card-tab-pr .card-tab__ask"));
  assert.equal(find("#card-tab-demo .card-tab__ask"), null);
});

test("↑ and ↓ move the focus along the lines of the list itself, without opening them; only the open line is in the tab order", async () => {
  const { find, findAll } = await mount(Course, PROPS());
  const tabs = () => findAll("[role=tab]") as HTMLButtonElement[];
  assert.deepEqual(tabs().filter((b) => b.tabIndex === 0).map((b) => b.id), ["card-tab-demo"]);
  tabs().find((b) => b.id === "card-tab-demo")!.focus();
  const down = new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true });
  let reached = false;
  document.addEventListener("keydown", () => { reached = true; }, { once: true });
  tabs().find((b) => b.id === "card-tab-demo")!.dispatchEvent(down);
  assert.equal(document.activeElement?.id, "card-tab-diff");
  assert.equal(down.defaultPrevented, true);
  assert.equal(reached, false, "not a key of the page");
  find("[data-test=card-tab-diff]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true }));
  assert.equal(document.activeElement?.id, "card-tab-demo");
  const none = await mount(Course, { ...PROPS(), active: "echange" });
  assert.equal((none.findAll("[role=tab]") as HTMLButtonElement[]).filter((b) => b.tabIndex === 0).length, 1, "the first line, when none is open");
});

test("a piece new has a full mark, a piece read a hollow one; a piece not deposited has neither", async () => {
  const none = { ...PR, count: 0, versions: [] };
  const { find } = await mount(Course, { ...PROPS({ groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, none] }] }), fresh: ["demo"] });
  const mark = (tab: string) => find(`[data-test=card-tab-${tab}] .card-line__mark`)!.getAttribute("data-seen");
  assert.equal(mark("demo"), "new");
  assert.equal(mark("framing"), "read");
  assert.equal(mark("pr"), null);
});

test("the head of the column is the slot: « À toi » comes before the course", async () => {
  const { find } = await mount(Course, PROPS(), { head: () => "HEAD" });
  const nav = find("[data-test=card-course]")!;
  assert.equal(nav.firstElementChild!.tagName, "DIV");
  assert.equal(nav.firstElementChild!.textContent, "HEAD");
  assert.equal(nav.lastElementChild!.tagName, "UL");
});
