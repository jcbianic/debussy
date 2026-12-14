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
  assert.deepEqual(findAll("[role=tab]").map((t) => t.getAttribute("data-test")), ["card-bar-tab-questions", "card-bar-tab-framing", "card-bar-tab-demo", "card-bar-tab-diff", "card-bar-tab-pr"]);
  assert.deepEqual(findAll("[role=tab][aria-selected=true]").map((t) => t.getAttribute("data-test")), ["card-bar-tab-framing"], "one selected");
  assert.equal(find("[data-test=card-bar-tab-framing]")!.getAttribute("aria-selected"), "true");
  assert.deepEqual(findAll("[data-test=card-bar-stage]").map((s) => s.textContent!.trim()), ["Construction", "À valider"]);
  assert.match(find("[data-test=card-bar-tab-diff]")!.textContent!, /Changements|Diff/i, "the Diff says its name, which the piece does not carry");
  assert.ok(!find("[data-test=card-bar-tab-echange]"));
});

test("459 the dot is said in words, on what waits for the Director's answer", async () => {
  const { find } = await mount(ArtifactBar, props("framing"));
  for (const tab of ["questions", "demo"]) assert.match(find(`[data-test=card-bar-tab-${tab}] [data-test=card-bar-awaits]`)!.textContent!, /attend/i, tab);
  assert.equal(find("[data-test=card-bar-tab-framing] [data-test=card-bar-awaits]"), null);
});

test("459 a click on a tab, and ‹ ›, say the tab asked; ‹ and › are off at the ends; the position reads n / N", async () => {
  const { find, emitted, set } = await mount(ArtifactBar, props("demo"));
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.replace(/\s+/g, ""), "3/5");
  (find("[data-test=card-bar-next]") as HTMLElement).click();
  (find("[data-test=card-bar-prev]") as HTMLElement).click();
  (find("[data-test=card-bar-tab-pr]") as HTMLElement).click();
  assert.deepEqual(emitted.tab!.map((a) => a[0]), ["diff", "framing", "pr"]);
  await set({ tab: "questions" });
  assert.equal((find("[data-test=card-bar-prev]") as HTMLButtonElement).disabled, true);
  await set({ tab: "pr" });
  assert.equal((find("[data-test=card-bar-next]") as HTMLButtonElement).disabled, true);
  await set({ tab: "echange" });
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.replace(/\s+/g, ""), "–/5");
});

test("459 the open tab is brought into view when the bar mounts and each time the tab changes", async () => {
  const seen: string[] = [];
  const proto = Element.prototype as { scrollIntoView?: unknown };
  const before = proto.scrollIntoView;
  proto.scrollIntoView = function (this: Element, o: unknown) { seen.push(`${this.getAttribute("data-test")}:${JSON.stringify(o)}`); };
  try {
    const { set } = await mount(ArtifactBar, props("demo"));
    assert.deepEqual(seen, ['card-bar-tab-demo:{"inline":"nearest","block":"nearest"}']);
    await set({ tab: "pr" });
    await new Promise((r) => setTimeout(r));
    assert.equal(seen.length, 2);
    assert.match(seen[1]!, /card-bar-tab-pr/);
  } finally { proto.scrollIntoView = before; }
});

test("459 « Parcours ▾ » leads the bar and « Revue N » and « Déplier » end it, from the page's slots", async () => {
  const { find } = await mount(ArtifactBar, props("demo"), { lead: () => h("button", { id: "lead" }, "Parcours"), end: () => h("button", { id: "end" }, "Déplier") });
  const bar = find("[data-test=card-artifact-bar]")!;
  assert.ok(bar.querySelector("#lead") && bar.querySelector("#end"));
  assert.ok(bar.firstElementChild!.contains(bar.querySelector("#lead")), "first");
  assert.ok(bar.lastElementChild!.contains(bar.querySelector("#end")), "last");
});

test("526 « Échange » is the first control of the bar, before the lead slot, and says the talk tab; it is not a tab", async () => {
  const { find, findAll } = await mount(ArtifactBar, props("demo"), { lead: () => h("button", { id: "lead" }, "Parcours") });
  const bar = find("[data-test=card-artifact-bar]")!;
  const talk = bar.querySelector<HTMLButtonElement>("[data-test=card-bar-talk]")!;
  assert.ok(bar.querySelector("button") === talk, "first focusable");
  assert.equal(talk.textContent!.trim(), "Échange");
  assert.ok(talk.title);
  assert.ok(talk.compareDocumentPosition(bar.querySelector("#lead")!) & 4, "before the lead");
  assert.equal(bar.querySelector("[role=tablist]")!.contains(talk), false);
  assert.equal(findAll("[role=tab]").some((x) => x.getAttribute("data-test") === "card-bar-talk"), false);
  assert.equal(find("[data-test=card-bar-pos]")!.textContent!.replace(/\s+/g, ""), "3/5");
});

test("526 a click on « Échange » says the talk tab", async () => {
  const { find, emitted } = await mount(ArtifactBar, props("demo"));
  (find("[data-test=card-bar-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.tab, [["echange"]]);
});
