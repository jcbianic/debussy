import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { inLanguage } from "../../../../../test/i18n.ts";
import { mount } from "../../../../../test/mount.ts";
import { COURSE, SHELVES } from "../../../test/fixtures.ts";
import ArtifactBar from "./ArtifactBar.vue";

const [FRAMING, QUESTIONS, DEMO, PR] = SHELVES as [typeof SHELVES[0], typeof SHELVES[0], typeof SHELVES[0], typeof SHELVES[0]];
const detail = { course: COURSE, groups: [{ label: "Cadrage", types: [QUESTIONS, FRAMING] }, { label: "Revue", types: [DEMO, PR] }] } as never;
const props = (tab: string) => ({ detail, tab });

test("650:C9 one tab per deposited piece, under its group, in the order of the rail; the card's own views are not tabs", async () => {
  const { find, findAll } = await mount(ArtifactBar, props("framing"));
  assert.deepEqual(findAll("[role=tab]").map((t) => t.getAttribute("data-test")), ["card-tab-questions", "card-tab-framing", "card-tab-demo", "card-tab-pr", "card-tab-diff"]);
  assert.deepEqual(findAll("[role=tab][aria-selected=true]").map((t) => t.getAttribute("data-test")), ["card-tab-framing"], "one selected");
  assert.deepEqual(findAll("[data-test=card-bar-stage]").map((s) => s.textContent!.trim()), ["Cadrage", "Revue"]);
  assert.ok(!find("[data-test=card-tab-echange]"));
});

test("650:C9 the unnamed group is titled only beside a named one", async () => {
  const flat = await mount(ArtifactBar, { detail: { course: COURSE, groups: [{ label: "", types: SHELVES }] } as never, tab: "demo" });
  assert.equal(flat.findAll("[data-test=card-bar-stage]").length, 0);
  const free = { ...PR, type: "free:note", label: "Note" };
  const mixed = await mount(ArtifactBar, { detail: { course: COURSE, groups: [{ label: "Revue", types: [DEMO] }, { label: "", types: [free] }] } as never, tab: "demo" });
  assert.deepEqual(mixed.findAll("[data-test=card-bar-stage]").map((s) => s.textContent!.trim()), ["Revue", "Autres"]);
});

test("650:C9 the Diff stays after the pieces, outside their count, on a bar that is given no tools", async () => {
  const { find, emitted } = await mount(ArtifactBar, props("pr"));
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.trim(), "Artefact 4 sur 4");
  (find("[data-test=card-tab-diff]") as HTMLElement).click();
  assert.deepEqual(emitted.tab!.map((a) => a[0]), ["diff"]);
});

test("459 the dot is said in words, on what waits for the Director's answer", async () => {
  const { find } = await mount(ArtifactBar, props("framing"));
  for (const tab of ["questions", "demo"]) assert.match(find(`[data-test=card-tab-${tab}] [data-test=card-bar-awaits]`)!.textContent!, /attend/i, tab);
  assert.equal(find("[data-test=card-tab-framing] [data-test=card-bar-awaits]"), null);
});

test("459 a click on a tab, and ‹ ›, say the tab asked; ‹ and › are off at the ends; the position says what it counts", async () => {
  const { find, emitted, set } = await mount(ArtifactBar, props("demo"));
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.trim(), "Artefact 3 sur 4");
  (find("[data-test=card-bar-next]") as HTMLElement).click();
  (find("[data-test=card-bar-prev]") as HTMLElement).click();
  (find("[data-test=card-tab-pr]") as HTMLElement).click();
  assert.deepEqual(emitted.tab!.map((a) => a[0]), ["pr", "framing", "pr"]);
  await set({ tab: "questions" });
  assert.equal((find("[data-test=card-bar-prev]") as HTMLButtonElement).disabled, true);
  await set({ tab: "pr" });
  assert.equal((find("[data-test=card-bar-next]") as HTMLButtonElement).disabled, true);
  await set({ tab: "echange" });
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.trim(), "4 artefacts");
});

test("459 the open tab is brought into view in the strip, at the mount and each time the tab changes; the window does not scroll for it (532)", async () => {
  const proto = Element.prototype as { scrollIntoView?: unknown };
  const before = proto.scrollIntoView;
  let page = 0;
  proto.scrollIntoView = () => { page += 1; };
  const rect = (el: HTMLElement, left: number, width: number) => { el.getBoundingClientRect = () => ({ left, right: left + width, width, top: 0, bottom: 0, height: 0, x: left, y: 0 }) as DOMRect; };
  try {
    const { find, set } = await mount(ArtifactBar, props("demo"));
    const strip = find("[data-test=card-bar-tabs]") as HTMLElement;
    rect(strip, 100, 300);
    rect(find("[data-test=card-tab-pr]") as HTMLElement, 450, 80);
    strip.scrollLeft = 0;
    await set({ tab: "pr" });
    await new Promise((r) => setTimeout(r));
    assert.equal(strip.scrollLeft, 130, "the strip brings the open tab to its right edge (450 + 80 − 400)");
    rect(find("[data-test=card-tab-framing]") as HTMLElement, 20, 80);
    await set({ tab: "framing" });
    await new Promise((r) => setTimeout(r));
    assert.equal(strip.scrollLeft, 50, "and to its left edge when the tab is before it (130 + 20 − 100)");
    assert.equal(page, 0, "the window is never scrolled by the bar");
  } finally { proto.scrollIntoView = before; }
});

test("532 each tab of the bar carries `data-tab`, which the dashboard reads to keep the clicked one under the pointer", async () => {
  const { findAll } = await mount(ArtifactBar, props("demo"));
  assert.deepEqual(findAll("[role=tab]").map((t) => t.getAttribute("data-tab")), ["questions", "framing", "demo", "pr", "diff"]);
  assert.equal((await mount(ArtifactBar, props("demo"))).find("[data-test=card-bar-talk]")!.getAttribute("data-tab"), "echange", "the Échange button too: it is the tab of the talk");
});

test("459 « Revue N » and « Déplier » end the bar, from the page's slot; only the Échange leads it", async () => {
  const { find } = await mount(ArtifactBar, props("demo"), { end: () => h("button", { id: "end" }, "Déplier") });
  const bar = find("[data-test=card-artifact-bar]")!;
  assert.ok(bar.lastElementChild!.contains(bar.querySelector("#end")), "last");
  const main = bar.firstElementChild!;
  assert.ok(main.firstElementChild!.contains(bar.querySelector("[data-test=card-bar-talk]")), "the Échange leads");
  assert.ok(main.children[1]!.contains(bar.querySelector("[role=tablist]")), "then the tabs");
});

const TOOLS = (slot: { stop: (tab: string) => boolean }) => [["metrics", "Métriques"], ["echange", "Échange"], ["journal", "Journal"]].map(([tab, label]) => h("button", { id: `card-tab-${tab}`, role: "tab", type: "button", "aria-selected": "false", tabindex: slot.stop(tab!) ? 0 : -1, "data-test": `card-tab-${tab}` }, label));

test("523:C6 the tools follow the pieces in the same tablist; ← → move the focus, Enter opens", async () => {
  const { find, findAll, emitted } = await mount(ArtifactBar, props("demo"), { tools: TOOLS });
  const list = find("[data-test=card-bar-tabs]")!;
  assert.deepEqual(findAll("[data-test=card-bar-tabs] [role=tab]").map((t) => t.id), ["card-tab-questions", "card-tab-framing", "card-tab-demo", "card-tab-pr", "card-tab-metrics", "card-tab-echange", "card-tab-journal"], "pieces, then tools, one list");
  assert.ok(list.contains(find("#card-tab-journal")));
  (find("#card-tab-demo") as HTMLElement).focus();
  const key = (k: string) => { const e = new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }); document.activeElement!.dispatchEvent(e); return e; };
  assert.equal(key("ArrowRight").defaultPrevented, true);
  assert.equal(document.activeElement?.id, "card-tab-pr");
  key("ArrowRight");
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

test("each tab names its id for the panel", async () => {
  const { find } = await mount(ArtifactBar, props("demo"));
  assert.equal(find("#card-tab-demo")!.getAttribute("data-test"), "card-tab-demo");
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
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.trim(), "Artefact 3 sur 4");
});

test("526 a click on « Échange » says the talk tab", async () => {
  const { find, emitted } = await mount(ArtifactBar, props("demo"));
  (find("[data-test=card-bar-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.tab, [["echange"]]);
});

test("a tab that waits for another Director names them, and its dot does not call the reader", async () => {
  const theirs = { ...(detail as object), for_reader: false, card: { director: "theo", director_name: "Théo Marchand" } } as never;
  const { find } = await mount(ArtifactBar, { detail: theirs, tab: "framing" });
  assert.equal(find("[data-test=card-tab-demo] [data-test=card-bar-awaits]")!.textContent, "Attend la réponse de Théo Marchand");
  assert.ok(find("[data-test=card-tab-demo] .card-artifact-bar__dot")!.hasAttribute("data-theirs"));
  assert.equal((await mount(ArtifactBar, props("framing"))).find("[data-test=card-tab-demo] [data-test=card-bar-awaits]")!.textContent, "Attend votre réponse");
});

test("a strip that hides tabs fades and shows an arrow on the side where some are left to see (UX 49)", async () => {
  const { find } = await mount(ArtifactBar, props("framing"));
  const strip = find("[data-test=card-bar-tabs]") as HTMLElement;
  const arrows = () => ["before", "after"].filter((a) => find(`[data-test=card-bar-${a}]`));
  assert.deepEqual([strip.dataset.fade, arrows()], [undefined, []], "a strip that holds its tabs has neither");
  const at = async (left: number) => {
    for (const [name, value] of Object.entries({ scrollWidth: 645, clientWidth: 469, scrollLeft: left })) Object.defineProperty(strip, name, { value, configurable: true });
    strip.dispatchEvent(new Event("scroll"));
    await new Promise((r) => setTimeout(r));
    return [strip.dataset.fade, arrows()];
  };
  assert.deepEqual(await at(0), ["end", ["after"]]);
  assert.deepEqual(await at(80), ["both", ["before", "after"]]);
  const asked: ScrollToOptions[] = [];
  strip.scrollBy = ((o: ScrollToOptions) => { asked.push(o); }) as typeof strip.scrollBy;
  (find("[data-test=card-bar-after]") as HTMLElement).click();
  assert.ok(asked[0]!.left! > 0);
  assert.deepEqual(await at(176), ["start", ["before"]]);
});

test("the position is said in English too (UX 49)", () => inLanguage("en", async () => {
  assert.equal((await mount(ArtifactBar, props("demo"))).find("[data-test=card-bar-pos]")!.textContent!.trim(), "Artifact 3 of 4");
}));
