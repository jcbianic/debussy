import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Theme from "./Theme.vue";

const base = { theme: "La conversation", busy: false, failure: "", suggestions: [] as string[] };
const field = (m: Awaited<ReturnType<typeof mount>>) => m.find("[data-test=card-theme-field]") as HTMLInputElement;
const type = async (m: Awaited<ReturnType<typeof mount>>, text: string) => { field(m).value = text; field(m).dispatchEvent(new Event("input")); await m.set({}); };

test("the theme is shown, and « Sans thème » when the card has none", async () => {
  const m = await mount(Theme, base);
  assert.equal(m.find("[data-test=card-theme]")!.textContent!.trim(), "La conversation");
  await m.set({ theme: "" });
  assert.equal(m.find("[data-test=card-theme]")!.textContent!.trim(), "Sans thème");
  m.unmount();
});

test("the field is bounded to 40 and named, and Save emits the trimmed theme once it differs", async () => {
  const m = await mount(Theme, base);
  assert.equal(field(m).value, "La conversation");
  assert.equal(field(m).getAttribute("maxlength"), "40");
  assert.equal(field(m).getAttribute("aria-label"), "Thème de la carte");
  (m.find("[data-test=card-theme-save]") as HTMLButtonElement).click();
  assert.equal(m.emitted.set, undefined, "unchanged: nothing sent");
  await type(m, "  Le quota ");
  (m.find("[data-test=card-theme-save]") as HTMLButtonElement).click();
  assert.deepEqual(m.emitted.set, [["Le quota"]]);
  m.unmount();
});

test("Enter sends, and an emptied field sends the empty theme", async () => {
  const m = await mount(Theme, base);
  await type(m, "");
  field(m).dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  assert.deepEqual(m.emitted.set, [[""]]);
  m.unmount();
});

test("a refusal says its why, and a theme read again replaces the draft", async () => {
  const m = await mount(Theme, base);
  await m.set({ failure: "le Directeur a donné ce thème : lui seul le change" });
  assert.match(m.find("[data-test=card-theme-failure]")!.textContent!, /lui seul/);
  await type(m, "brouillon");
  await m.set({ theme: "Le quota" });
  assert.equal(field(m).value, "Le quota");
  m.unmount();
});

test("the board's themes are offered to the field, by name, and none when there are none", async () => {
  const m = await mount(Theme, { ...base, suggestions: ["La conversation", "Le quota"] });
  const list = m.find("[data-test=card-theme-suggestions]") as HTMLDataListElement;
  assert.deepEqual([...list.options].map((o) => o.value), ["La conversation", "Le quota"]);
  assert.equal(field(m).getAttribute("list"), list.id);
  await m.set({ suggestions: [] });
  assert.equal(m.find("[data-test=card-theme-suggestions]"), null);
  assert.equal(field(m).getAttribute("list"), null);
  m.unmount();
});

test("the suggestions are asked for as the field is entered, not before", async () => {
  const m = await mount(Theme, base);
  assert.equal(m.emitted.suggest, undefined);
  field(m).dispatchEvent(new Event("focus"));
  assert.equal(m.emitted.suggest?.length, 1);
  m.unmount();
});
