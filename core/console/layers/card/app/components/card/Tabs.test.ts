import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { GROUPS, PR, QUESTIONS } from "../../../test/fixtures.ts";
import Tabs from "./Tabs.vue";

test("the tabs are the board's types of artifact by category, then the card's own tabs, diff and journal; the open one is marked", async () => {
  const { findAll, find } = await mount(Tabs, { groups: GROUPS, active: "demo", journal: 15 });
  assert.deepEqual(findAll(".card-tabs__label").map((p) => p.textContent), ["Handler", "Cadrage", "Revue", "Observabilité"]);
  assert.deepEqual(findAll("[role=tab]").map((b) => b.getAttribute("data-test")), ["card-tab-talk", "card-tab-framing", "card-tab-questions", "card-tab-demo", "card-tab-diff", "card-tab-journal", "card-tab-timeline"]);
  assert.equal(find("[data-test=card-tab-demo]")!.getAttribute("aria-selected"), "true");
  assert.match(find("[data-test=card-tab-journal]")!.textContent!, /Journal15/);
  assert.ok(find("[data-test=card-tab-demo] .card-tab__dot"));   // a decision awaits on it
  assert.ok(find("[data-test=card-tab-questions] .card-tab__dot"));   // a question is open
  assert.equal(find("[data-test=card-tab-framing] .card-tab__dot"), null);
});

test("every tab has a stable id, for the panel it opens to be named by it", async () => {
  const { findAll } = await mount(Tabs, { groups: GROUPS, active: "demo", journal: 15 });
  assert.deepEqual(findAll("[role=tab]").map((b) => b.id), ["card-tab-echange", "card-tab-framing", "card-tab-questions", "card-tab-demo", "card-tab-diff", "card-tab-journal", "card-tab-timeline"]);
});

test("the card's timeline is a tab of its own, after its journal, and a click asks for it", async () => {
  const { find, emitted } = await mount(Tabs, { groups: GROUPS, active: "timeline", journal: 15 });
  assert.equal(find("[data-test=card-tab-timeline]")!.getAttribute("aria-selected"), "true");
  assert.equal(find("[data-test=card-tab-journal]")!.getAttribute("aria-selected"), "false");
  assert.match(find("[data-test=card-tab-timeline]")!.textContent!, /Chronologie/);
  (find("[data-test=card-tab-journal]") as HTMLButtonElement).click();
  (find("[data-test=card-tab-timeline]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.select, [["journal"], ["timeline"]]);
});

test("a category with no name is the artifacts', a type with nothing deposited is dimmed, and a click asks for its tab", async () => {
  const { find, findAll, emitted } = await mount(Tabs, { groups: [{ label: "", types: [{ ...GROUPS[0]!.types[0]!, count: 0, versions: [] }] }], active: "journal", journal: 0 });
  assert.equal(findAll(".card-tabs__label")[1]!.textContent, "Artefacts");
  assert.equal(find("[data-test=card-tab-framing]")!.getAttribute("data-empty"), "true");
  (find("[data-test=card-tab-framing]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.select?.at(-1), ["framing"]);
});

test("a type comes and goes with the groups the page sends: an optional one has its tab once the page sends it", async () => {
  const demo = GROUPS.flatMap((g) => g.types).find((t) => t.type === "demo")!;
  const without = GROUPS.map((g) => ({ ...g, types: g.types.filter((t) => t !== demo) })).filter((g) => g.types.length);
  const hidden = await mount(Tabs, { groups: without, active: "journal", journal: 0 });
  assert.equal(hidden.find("[data-test=card-tab-demo]"), null);
  const shown = await mount(Tabs, { groups: GROUPS, active: "journal", journal: 0 });
  assert.ok(shown.find("[data-test=card-tab-demo]"));
});

test("a type of artifact that is a link has its own icon, a questionnaire its own", async () => {
  const { find } = await mount(Tabs, { groups: [...GROUPS, { label: "Livraison", types: [PR] }], active: "pr", journal: 0 });
  assert.deepEqual(["pr", "questions", "demo"].map((t) => find(`[data-test=card-tab-${t}] [data-icon]`)!.getAttribute("data-icon")), ["i-lucide-link", "i-lucide-list-checks", "i-lucide-file-text"]);
});

test("the card's diff tab comes before its journal, counts its files once they are read, and a click asks for it", async () => {
  const unread = await mount(Tabs, { groups: GROUPS, active: "diff", journal: 3 });
  assert.deepEqual(unread.findAll("[role=tab]").map((b) => b.getAttribute("data-test")).slice(-3, -1), ["card-tab-diff", "card-tab-journal"]);
  assert.equal(unread.find("[data-test=card-tab-diff]")!.getAttribute("aria-selected"), "true");
  assert.equal(unread.find("[data-test=card-tab-diff] .card-tab__count"), null);   // not read: no count
  const read = await mount(Tabs, { groups: GROUPS, active: "journal", journal: 3, diff: 2 });
  assert.match(read.find("[data-test=card-tab-diff]")!.textContent!, /Diff2/);
  (read.find("[data-test=card-tab-diff]") as HTMLButtonElement).click();
  assert.deepEqual(read.emitted.select?.at(-1), ["diff"]);
});

test("the talk leads the tabs, and a dot says the handler is at work", async () => {
  const idle = await mount(Tabs, { groups: GROUPS, active: "echange", journal: 0 });
  assert.equal(idle.find("[role=tab]")!.getAttribute("data-test"), "card-tab-talk");
  assert.equal(idle.find("[data-test=card-tab-talk]")!.getAttribute("aria-selected"), "true");
  const group = idle.find(".card-tabs__group--talk")!;   // titled like the others, its title before its pill
  assert.equal(group.querySelector(".card-tabs__label")!.textContent, "Handler");
  assert.ok(group.querySelector(".card-tabs__label")!.compareDocumentPosition(group.querySelector("[role=tablist]")!) & Node.DOCUMENT_POSITION_FOLLOWING);
  assert.equal(idle.find(".card-tab__live"), null);
  const live = await mount(Tabs, { groups: GROUPS, active: "journal", journal: 0, live: true });
  assert.ok(live.find("[data-test=card-tab-talk] .card-tab__live"));
});

const asked = (type: string, more = {}) => ({ state: "validation", state_label: "À valider", type, type_label: type, required: true, deposited: false, missing: true, always: false, ...more });

test("a type asked for is marked on its tab with how it is asked and whether it is deposited, the others not", async () => {
  const demands = [asked("demo"), asked("framing", { required: false, missing: false, deposited: true })];
  const { find } = await mount(Tabs, { groups: GROUPS, active: "journal", journal: 1, demands });
  assert.equal(find("[data-test=card-tab-demo] .card-tab__ask")!.getAttribute("title"), "demandé · obligatoire · manquant");
  assert.equal(find("[data-test=card-tab-demo] .card-tab__ask")!.getAttribute("data-missing"), "true");
  assert.equal(find("[data-test=card-tab-framing] .card-tab__ask")!.getAttribute("title"), "demandé · facultatif · déposé");
  assert.equal(find("[data-test=card-tab-framing] .card-tab__ask")!.getAttribute("data-missing"), null);
  assert.equal(find("[data-test=card-tab-questions] .card-tab__ask"), null);
});

test("the mark of a type asked for is read by a screen reader as it is by the title", async () => {
  const { find } = await mount(Tabs, { groups: GROUPS, active: "journal", journal: 1, demands: [asked("demo")] });
  const mark = find("[data-test=card-tab-demo] .card-tab__ask")!;
  assert.equal(mark.getAttribute("role"), "img");
  assert.equal(mark.getAttribute("aria-label"), mark.getAttribute("title"));
});

test("a questionnaire's tab counts the questions answered over those asked, 0 included; another type keeps its count", async () => {
  const { find } = await mount(Tabs, { groups: [{ label: "", types: [{ ...QUESTIONS, questions: 5, answered: 3 }, { ...GROUPS[0]!.types[0]!, count: 4 }] }], active: "journal", journal: 0 });
  assert.equal(find("[data-test=card-tab-count-questions]")!.textContent, "3/5");
  assert.equal(find("[data-test=card-tab-count-framing]")!.textContent, "4");
  const none = await mount(Tabs, { groups: [{ label: "", types: [{ ...QUESTIONS, questions: 5, answered: 0 }] }], active: "journal", journal: 0 });
  assert.equal(none.find("[data-test=card-tab-count-questions]")!.textContent, "0/5");
});

test("a type's tab carries its description as its title, and none when the board says nothing", async () => {
  const groups = [{ label: "", types: [{ ...GROUPS[0]!.types[0]!, description: "Le problème, le changement." }, { ...GROUPS[1]!.types[0]!, description: "" }] }];
  const { find } = await mount(Tabs, { groups, active: "", journal: 0 });
  assert.equal(find(`[data-test=card-tab-${groups[0]!.types[0]!.type}]`)!.getAttribute("title"), "Le problème, le changement.");
  assert.equal(find(`[data-test=card-tab-${groups[0]!.types[1]!.type}]`)!.hasAttribute("title"), false);
});
