import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { COURSE, SHELVES, WAITING } from "../../../test/fixtures.ts";
import Bar from "./Bar.vue";

const detail = (more = {}) => ({ course: COURSE, groups: [{ label: "", types: SHELVES }], journal: [{ id: 1 }, { id: 2 }], measure: null, contract: null, handler: null, waiting: [], ...more }) as never;
const props = (tab: string, more = {}) => ({ detail: detail(more), tab });
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, "");

test("650:C3 the card's bar has no tab of a piece: the one tablist holds the tools", async () => {
  const { find, findAll } = await mount(Bar, props("demo"));
  assert.deepEqual(findAll("[role=tab]").map((t) => t.id), ["card-tab-diff", "card-tab-metrics", "card-tab-journal", "card-tab-timeline"]);
  assert.equal(findAll("[role=tablist]").length, 1);
  assert.equal(find("[data-test=card-tab-demo]"), null);
});

test("650:C8 the open piece is named, with its place; ‹ › say the next one; a tool has no name and says how many pieces there are", async () => {
  const { find, set, emitted } = await mount(Bar, props("demo"));
  assert.equal(find("[data-test=card-bar-open]")!.textContent!.trim(), SHELVES[2]!.label);
  assert.equal(text(find("[data-test=card-bar-pos]")), "Artefact3sur4");
  (find("[data-test=card-bar-next]") as HTMLElement).click();
  (find("[data-test=card-bar-prev]") as HTMLElement).click();
  assert.deepEqual(emitted.tab!.map((a) => a[0]), ["pr", "questions"]);
  await set({ tab: "journal" });
  assert.equal(find("[data-test=card-bar-open]")!.textContent!.trim(), "");
  assert.equal(text(find("[data-test=card-bar-pos]")), "4artefacts");
});

test("650 « Échange » leads the bar with its session, a button apart from the tabs, pressed when open", async () => {
  const { find, set, emitted } = await mount(Bar, props("demo"));
  const bar = find("[data-test=card-artifact-bar]")!;
  const talk = find("[data-test=card-bar-talk]") as HTMLElement;
  assert.equal(bar.querySelector("button"), talk);
  assert.equal(talk.getAttribute("data-tab"), "echange");
  assert.equal(talk.getAttribute("aria-pressed"), "false");
  assert.ok(find("[data-test=card-course-no-session]"));
  talk.click();
  assert.deepEqual(emitted.tab, [["echange"]]);
  await set({ tab: "echange" });
  assert.equal(talk.getAttribute("aria-pressed"), "true");
});

test("650:C7 a question that waits marks « Échange », in words too; none, no mark", async () => {
  assert.equal((await mount(Bar, props("demo"))).find("[data-test=card-bar-waits]"), null);
  const { find } = await mount(Bar, props("demo", { waiting: [WAITING] }));
  assert.match(find("[data-test=card-bar-talk] [data-test=card-bar-waits]")!.textContent!, /attend/i);
});

test("650 the parts in the prototype's order: Échange, the piece, its place, the tools, then the page's end", async () => {
  const { find } = await mount(Bar, props("demo"), { end: () => h("button", { id: "end" }, "Déplier") });
  const bar = find("[data-test=card-artifact-bar]")!;
  const parts = ["[data-test=card-bar-talk]", "[data-test=card-bar-open]", "[data-test=card-bar-pos]", "[role=tablist]", "#end"].map((s) => bar.querySelector(s)!);
  for (let i = 1; i < parts.length; i++) assert.ok(parts[i - 1]!.compareDocumentPosition(parts[i]!) & 4, `part ${i} follows`);
});

test("523:C6 each tool opens in one click; the counts are the tools' own, the Contrat only with a grid; the Diff takes its tally", async () => {
  const { find, findAll, emitted } = await mount(Bar, props("demo", { contract: { criteria: 4 } }), { "diff-tally": () => h("i", { id: "tally" }) });
  for (const tab of ["diff", "metrics", "contract", "journal", "timeline"]) {
    (find(`#card-tab-${tab}`) as HTMLElement).click();
    assert.deepEqual(emitted.tab?.at(-1), [tab], tab);
  }
  assert.equal(find("#card-tab-contract .card-line__meta")!.textContent!.trim(), "4");
  assert.equal(find("#card-tab-journal .card-line__meta")!.textContent!.trim(), "2");
  assert.ok(find("#card-tab-diff #tally"));
  assert.deepEqual(findAll("[role=tab]").map((t) => t.getAttribute("title")), ["Diff", "Métriques", "Contrat", "Journal", "Chronologie"], "named even where only the icon shows");
});

test("523:C6 one tool is in the tab order, the open one, else the first; ← → move the focus without opening", async () => {
  const { find, findAll, set, emitted } = await mount(Bar, props("demo"));
  const stops = () => findAll("[role=tab]").filter((t) => (t as HTMLButtonElement).tabIndex === 0).map((t) => t.id);
  assert.deepEqual(stops(), ["card-tab-diff"]);
  await set({ tab: "journal" });
  assert.deepEqual(stops(), ["card-tab-journal"]);
  (find("#card-tab-diff") as HTMLElement).focus();
  document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, cancelable: true }));
  assert.equal(document.activeElement?.id, "card-tab-metrics");
  assert.equal(emitted.tab?.length ?? 0, 0);
});

test("650 the page's mark for an unread message stands on « Échange »; a question that waits comes first", async () => {
  const { find, set } = await mount(Bar, props("demo"), { "talk-mark": () => h("i", { id: "unread" }) });
  assert.ok(find("[data-test=card-bar-talk] #unread"));
  await set({ detail: detail({ waiting: [WAITING] }) });
  assert.equal(find("#unread"), null);
  assert.ok(find("[data-test=card-bar-waits]"));
});

test("a card that touches no code has no Diff among the tools, and the keyboard still enters the strip (UX 50)", async () => {
  const { find, findAll } = await mount(Bar, props("demo", { codes: false }));
  assert.equal(find("#card-tab-diff"), null);
  assert.deepEqual(findAll("[role=tab]").filter((x) => x.getAttribute("tabindex") === "0").map((x) => x.id), ["card-tab-metrics"]);
});
