import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { COURSE, SHELVES } from "../../../test/fixtures.ts";
import ArtifactBar from "./ArtifactBar.vue";

// 459 T2: the course drawn as a band, in focus. The bar only reads the detail and says which tab is asked; what the page alone knows (« Parcours ▾ », « Revue N », « Déplier ») arrives by slots.
const detail = { course: COURSE, groups: [{ label: "", types: SHELVES }] } as never;
const props = (tab: string) => ({ detail, tab });

test("459 one tab per artifact, under its stage, and the open one is selected; the card's own views are not tabs", async () => {
  const { find, findAll } = await mount(ArtifactBar, props("framing"));
  assert.deepEqual(findAll("[role=tab]").map((t) => t.getAttribute("data-test")), ["card-tab-questions", "card-tab-framing", "card-tab-demo", "card-tab-diff", "card-tab-pr"]);
  assert.deepEqual(findAll("[role=tab][aria-selected=true]").map((t) => t.getAttribute("data-test")), ["card-tab-framing"], "one selected");
  assert.equal(find("[data-test=card-tab-framing]")!.getAttribute("aria-selected"), "true");
  assert.deepEqual(findAll("[data-test=card-bar-stage]").map((s) => s.textContent!.trim()), ["Cadrage", "À valider"]);
  assert.match(find("[data-test=card-tab-diff]")!.textContent!, /Changements|Diff/i, "the Diff says its name, which the piece does not carry");
  assert.ok(!find("[data-test=card-tab-echange]"));
});

test("459 the dot is said in words, on what waits for the Director's answer", async () => {
  const { find } = await mount(ArtifactBar, props("framing"));
  for (const tab of ["questions", "demo"]) assert.match(find(`[data-test=card-tab-${tab}] [data-test=card-bar-awaits]`)!.textContent!, /attend/i, tab);
  assert.equal(find("[data-test=card-tab-framing] [data-test=card-bar-awaits]"), null);
});

test("459 a click on a tab, and ‹ ›, say the tab asked; ‹ and › are off at the ends; the position reads n / N", async () => {
  const { find, emitted, set } = await mount(ArtifactBar, props("demo"));
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.replace(/\s+/g, ""), "3/5");
  (find("[data-test=card-bar-next]") as HTMLElement).click();
  (find("[data-test=card-bar-prev]") as HTMLElement).click();
  (find("[data-test=card-tab-pr]") as HTMLElement).click();
  assert.deepEqual(emitted.tab!.map((a) => a[0]), ["diff", "framing", "pr"]);
  await set({ tab: "questions" });
  assert.equal((find("[data-test=card-bar-prev]") as HTMLButtonElement).disabled, true);
  await set({ tab: "pr" });
  assert.equal((find("[data-test=card-bar-next]") as HTMLButtonElement).disabled, true);
  await set({ tab: "echange" });
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.replace(/\s+/g, ""), "–/5");
});

test("459 the open tab is brought into view in the strip, at the mount and each time the tab changes; the window does not scroll for it (532)", async () => {
  const proto = Element.prototype as { scrollIntoView?: unknown };
  const before = proto.scrollIntoView;
  let page = 0;
  proto.scrollIntoView = () => { page += 1; };   // what would scroll the window as well as the strip
  const rect = (el: HTMLElement, left: number, width: number) => { el.getBoundingClientRect = () => ({ left, right: left + width, width, top: 0, bottom: 0, height: 0, x: left, y: 0 }) as DOMRect; };
  try {
    const { find, set } = await mount(ArtifactBar, props("demo"));
    const strip = find("[data-test=card-bar-tabs]") as HTMLElement;
    rect(strip, 100, 300);   // the strip shows 100…400
    rect(find("[data-test=card-tab-pr]") as HTMLElement, 450, 80);   // the next tab is past its right edge
    strip.scrollLeft = 0;
    await set({ tab: "pr" });
    await new Promise((r) => setTimeout(r));
    assert.equal(strip.scrollLeft, 130, "the strip brings the open tab to its right edge (450 + 80 − 400)");
    rect(find("[data-test=card-tab-diff]") as HTMLElement, 20, 80);   // the previous one is past its left edge
    await set({ tab: "diff" });
    await new Promise((r) => setTimeout(r));
    assert.equal(strip.scrollLeft, 50, "and to its left edge when the tab is before it (130 + 20 − 100)");
    assert.equal(page, 0, "the window is never scrolled by the bar");
  } finally { proto.scrollIntoView = before; }
});

test("532 each tab of the bar carries `data-tab`, which the dashboard reads to keep the clicked one under the pointer", async () => {
  const { findAll } = await mount(ArtifactBar, props("demo"));
  assert.deepEqual(findAll("[role=tab]").map((t) => t.getAttribute("data-tab")), ["questions", "framing", "demo", "diff", "pr"]);
  assert.equal((await mount(ArtifactBar, props("demo"))).find("[data-test=card-bar-talk]")!.getAttribute("data-tab"), "echange", "the Échange button too: it is the tab of the talk");
});

test("459 « Revue N » and « Déplier » end the bar, from the page's slot; only the Échange leads it", async () => {
  const { find } = await mount(ArtifactBar, props("demo"), { end: () => h("button", { id: "end" }, "Déplier") });
  const bar = find("[data-test=card-artifact-bar]")!;
  assert.ok(bar.lastElementChild!.contains(bar.querySelector("#end")), "last");
  assert.ok(bar.firstElementChild!.contains(bar.querySelector("[data-test=card-bar-talk]")), "the Échange leads");
  assert.ok(bar.children[1]!.contains(bar.querySelector("[role=tablist]")), "then the tabs");
});

const TOOLS = (slot: { stop: (tab: string) => boolean }) => [["metrics", "Métriques"], ["echange", "Échange"], ["journal", "Journal"]].map(([tab, label]) => h("button", { id: `card-tab-${tab}`, role: "tab", type: "button", "aria-selected": "false", tabindex: slot.stop(tab!) ? 0 : -1, "data-test": `card-tab-${tab}` }, label));

test("523:C6 the tools follow the pieces in the same tablist; ← → move the focus, Enter opens", async () => {
  const { find, findAll, emitted } = await mount(ArtifactBar, props("demo"), { tools: TOOLS });
  const list = find("[data-test=card-bar-tabs]")!;
  assert.deepEqual(findAll("[data-test=card-bar-tabs] [role=tab]").map((t) => t.id), ["card-tab-questions", "card-tab-framing", "card-tab-demo", "card-tab-diff", "card-tab-pr", "card-tab-metrics", "card-tab-echange", "card-tab-journal"], "pieces, then tools, one list");
  assert.ok(list.contains(find("#card-tab-journal")));
  (find("#card-tab-demo") as HTMLElement).focus();
  const key = (k: string) => { const e = new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }); document.activeElement!.dispatchEvent(e); return e; };
  assert.equal(key("ArrowRight").defaultPrevented, true);
  assert.equal(document.activeElement?.id, "card-tab-diff");
  key("ArrowRight"); key("ArrowRight");
  assert.equal(document.activeElement?.id, "card-tab-metrics", "from the last piece into the tools");
  key("ArrowLeft");
  assert.equal(document.activeElement?.id, "card-tab-pr");
  assert.equal(emitted.tab?.length ?? 0, 0, "the focus alone: nothing opens until Enter, which presses the button");
  (document.activeElement as HTMLElement).click();
  assert.deepEqual(emitted.tab?.at(-1), ["pr"]);
  (find("#card-tab-questions") as HTMLElement).focus();
  key("ArrowLeft");
  assert.equal(document.activeElement?.id, "card-tab-questions", "stays at the start");
});

test("523:C6 one tab is in the tab order: the open one, the first piece when none is, never two", async () => {
  const { findAll, set } = await mount(ArtifactBar, { ...props("demo"), tools: ["metrics", "echange", "journal"] }, { tools: TOOLS });
  const stops = () => findAll("[role=tab]").filter((t) => (t as HTMLButtonElement).tabIndex === 0).map((t) => t.id);
  assert.deepEqual(stops(), ["card-tab-demo"]);
  await set({ tab: "echange" });
  assert.deepEqual(stops(), ["card-tab-echange"], "an open tool holds the stop, no piece does");
  await set({ tab: "nope" });
  assert.deepEqual(stops(), ["card-tab-questions"]);
});

test("each tab names its id for the panel, and the Diff has no slot of its own in the bar (it is a tool of the page)", async () => {
  const { find } = await mount(ArtifactBar, props("diff"), { "diff-tally": () => h("span", { "data-test": "slotted" }, "3/12") });
  assert.equal(find("#card-tab-diff")!.getAttribute("data-test"), "card-tab-diff");
  assert.ok(!find("[data-test=slotted]"), "no slot");
});

const staged = (stage: string, tab = "demo") => {
  const plan = { type: "plan", label: "Le plan", form: "file", description: "", count: 0, awaited: false, open: 0, questions: 0, answered: 0, versions: [] };
  const course = COURSE.map((g) => (g.stage === "validation" ? { ...g, pieces: [...g.pieces, { type: "plan", role: "free" }] } : g));
  return { detail: { course, groups: [{ label: "", types: [...SHELVES, plan] }] } as never, tab, stage };
};

test("523:C1 for a stage the bar names no stage: only that stage's pieces, no Diff", async () => {
  const { findAll } = await mount(ArtifactBar, staged("validation"));
  assert.deepEqual(findAll("[role=tab]").map((t) => t.id), ["card-tab-demo", "card-tab-pr"]);
  assert.equal(findAll("[data-test=card-bar-stage]").length, 0);
});

test("523:C4 « +N attendues » shows the expected pieces, dotted; « Rien de déposé à X » when the stage has none", async () => {
  const { find, findAll, emitted } = await mount(ArtifactBar, staged("validation"));
  const more = find("[data-test=card-bar-expected]") as HTMLButtonElement;
  assert.match(more.textContent!, /\+1 attendue/);
  assert.equal(more.getAttribute("aria-pressed"), "false");
  assert.ok(!find("[data-test=card-tab-plan]"), "folded");
  more.click();
  await new Promise((r) => setTimeout(r));
  assert.equal(more.getAttribute("aria-pressed"), "true");
  const plan = find("[data-test=card-tab-plan]") as HTMLElement;
  assert.equal(plan.getAttribute("data-expected"), "true");
  plan.click();
  assert.deepEqual(emitted.tab!.at(-1), ["plan"]);
  const none = await mount(ArtifactBar, staged("build"));
  assert.match(none.find("[data-test=card-bar-none]")!.textContent!, /Rien de déposé à Construction/);
  assert.equal(none.findAll("[role=tab]").length, 0);
  assert.equal(findAll("[data-test=card-bar-none]").length, 0, "a stage with pieces does not say it");
});

test("a demand on a piece stays marked on its tab", async () => {
  const { find } = await mount(ArtifactBar, { detail: { ...(detail as object), demands: [{ type: "pr", missing: true, required: false }] }, tab: "demo" });
  assert.ok(find("#card-tab-pr .card-tab__ask"));
  assert.equal(find("#card-tab-demo .card-tab__ask"), null);
});

const stops = (findAll: (s: string) => Element[]) => findAll("[role=tab]").filter((t) => (t as HTMLButtonElement).tabIndex === 0).map((t) => t.id);

test("523:C4 the tab order enters the bar on a tab that is drawn: the open one, else the first piece of the stage, else the first tool; never none, never two", async () => {
  const names = ["metrics", "echange", "journal"];
  // Another stage's piece is open: the bar holds none of it, and the first piece drawn takes the stop.
  const other = await mount(ArtifactBar, { ...staged("validation", "framing"), tools: names }, { tools: TOOLS });
  assert.deepEqual(stops(other.findAll), ["card-tab-demo"]);
  // A stage with nothing deposited, a piece of another stage open: the first tool takes it.
  const none = await mount(ArtifactBar, { ...staged("build", "demo"), tools: names }, { tools: TOOLS });
  assert.deepEqual(stops(none.findAll), ["card-tab-metrics"]);
  // A tool is open: it holds it, and no piece does.
  const tool = await mount(ArtifactBar, { ...staged("validation", "journal"), tools: names }, { tools: TOOLS });
  assert.deepEqual(stops(tool.findAll), ["card-tab-journal"]);
  // The piece open is the stage's own: it holds it.
  const own = await mount(ArtifactBar, { ...staged("validation", "pr"), tools: names }, { tools: TOOLS });
  assert.deepEqual(stops(own.findAll), ["card-tab-pr"]);
});

test("523:C4 « Rien de déposé à X » is said though a piece the course does not place is drawn with every stage", async () => {
  const stray = { type: "free:note", label: "Une note", form: "file", description: "", count: 1, awaited: false, open: 0, questions: 0, answered: 0, versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", deposits: [], decision: null }] };
  const d = { course: COURSE, groups: [{ label: "", types: [...SHELVES, stray] }] } as never;
  const { find, findAll } = await mount(ArtifactBar, { detail: d, tab: "free:note", stage: "build" });
  assert.match(find("[data-test=card-bar-none]")!.textContent!, /Rien de déposé à Construction/);
  assert.deepEqual(findAll("[role=tab]").map((t) => t.id), ["card-tab-free:note"], "the stray piece is still there");
});

test("526 « Échange » is the first control of the bar, before the tabs, and says the talk tab; it is not a tab", async () => {
  const { find, findAll } = await mount(ArtifactBar, props("demo"));
  const bar = find("[data-test=card-artifact-bar]")!;
  const talk = bar.querySelector<HTMLButtonElement>("[data-test=card-bar-talk]")!;
  assert.ok(bar.querySelector("button") === talk, "first focusable");
  assert.equal(talk.textContent!.trim(), "Échange");
  assert.ok(talk.title);
  assert.ok(talk.compareDocumentPosition(bar.querySelector("[role=tablist]")!) & 4, "before the tabs");
  assert.ok(find("[data-test=card-course-no-session]"), "no handler: it says so");
  assert.equal(bar.querySelector("[role=tablist]")!.contains(talk), false);
  assert.equal(findAll("[role=tab]").some((x) => x.getAttribute("data-test") === "card-bar-talk"), false);
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.replace(/\s+/g, ""), "3/5");
});

test("526 a click on « Échange » says the talk tab", async () => {
  const { find, emitted } = await mount(ArtifactBar, props("demo"));
  (find("[data-test=card-bar-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.tab, [["echange"]]);
});

// 536 T2: a wish is asked from the bar, on the stage chosen: the page's `ask` slot is drawn beside an expected tab and, for the tray, after « +N attendues ».
const wishing = (extra: Record<string, unknown> = {}, tab = "demo", stage = "validation") => {
  const d = staged(stage, tab).detail as unknown as Record<string, unknown>;
  const course = (d.course as typeof COURSE).map((g) => (g.stage === "validation" ? { ...g, pieces: [...g.pieces, { type: "architecture", role: "free" }, { type: "report", role: "free" }] } : g));
  const type = { artifacts: [{ id: "architecture", label: "L'architecture", form: "file" }, { id: "report", label: "Le rapport", form: "link" }] };
  return { detail: { ...d, course, type, card: { id: 5, archived_at: null }, ...extra }, tab, stage };
};
const ask = { ask: ((a: { type: string; label: string; icon: string }) => h("i", { class: "wish", "data-type": a.type, "data-label": a.label, "data-icon": a.icon })) as never };
const open = async (m: Awaited<ReturnType<typeof mount>>) => { (m.find("[data-test=card-bar-expected]") as HTMLElement).click(); await new Promise((r) => setTimeout(r)); };

test("536:C1 each expected tab carries the hand, no deposited tab does; an archived card has neither hand nor tray", async () => {
  const m = await mount(ArtifactBar, wishing(), ask);
  assert.equal(m.findAll(".wish").length, 2, "the tray, before the tabs are unfolded");
  await open(m);
  const tabs = m.findAll("[role=tab]");
  assert.equal(tabs.filter((t) => t.querySelector(".wish")).length, 0, "nothing is inside a tab: a button is never in a tab");
  assert.deepEqual(tabs.filter((t) => t.nextElementSibling?.matches(".wish")).map((t) => t.id), ["card-tab-plan"], "the expected one, next to its tab; the deposited ones carry none");
  assert.deepEqual(m.findAll("[data-test=card-bar-tabs] > .wish").map((w) => [w.getAttribute("data-type"), w.getAttribute("data-icon")]), [["plan", "i-lucide-hand-helping"]]);
  const archived = await mount(ArtifactBar, wishing({ card: { id: 5, archived_at: "2026-12-01T10:00:00Z" } }), ask);
  await open(archived);
  assert.equal(archived.findAll(".wish").length, 0);
  assert.equal(archived.find("[data-test=card-bar-offered]"), null);
  assert.equal((await mount(ArtifactBar, wishing())).findAll("[data-test=card-bar-offered]").length, 0, "without what asks (no slot), no tray");
});

test("536:C3 the tray offers the types the stage places and the card holds no shelf for, with the icon of their form", async () => {
  const m = await mount(ArtifactBar, wishing(), ask);
  assert.deepEqual([...m.find("[data-test=card-bar-offered]")!.querySelectorAll(".wish")].map((w) => [w.getAttribute("data-type"), w.getAttribute("data-label"), w.getAttribute("data-icon")]), [["architecture", "L'architecture", "i-lucide-file"], ["report", "Le rapport", "i-lucide-link"]]);
});

test("536:C2 an expected tab that was wished says « demandé · facultatif · manquant »", async () => {
  const demands = [{ type: "plan", missing: true, required: false, deposited: false }];
  const m = await mount(ArtifactBar, wishing({ demands }), ask);
  await open(m);
  assert.equal(m.find("#card-tab-plan .card-tab__ask")!.getAttribute("aria-label"), "demandé · facultatif · manquant");
});
