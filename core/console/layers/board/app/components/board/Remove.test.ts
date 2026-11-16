import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Remove from "./Remove.vue";

const props = { board: { id: "flux", name: "Flux" }, removal: { board: "flux", name: "Flux", cards: 3, lanes: 1 }, busy: false, error: "", open: true, typed: "" };

test("the rail's button opens the confirmation", async () => {
  const { find, emitted } = await mount(Remove, { ...props, open: false });
  (find("[data-test=board-remove-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:open"], [[true]]);
});

test("the confirmation says what goes and stays disabled until the name is typed exactly", async () => {
  const { find, set, emitted } = await mount(Remove, props);
  assert.match(find("[data-test=board-remove-says]")!.textContent!, /3 cartes et 1 lane/);
  const confirm = find("[data-test=board-remove-confirm]") as HTMLButtonElement;
  assert.equal(confirm.disabled, true);
  for (const typed of ["flux", "Flux ", "Flu"]) { await set({ typed }); assert.equal(confirm.disabled, true, typed); }
  await set({ typed: "Flux" });
  assert.equal(confirm.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.confirm, [[]]);
});

test("typing in the field is the page's: it emits the text", async () => {
  const { find, emitted } = await mount(Remove, props);
  const field = find("[data-test=board-remove-name]") as HTMLInputElement;
  field.value = "Flu";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(emitted["update:typed"]?.at(-1), ["Flu"]);
});

test("a form submitted before the name matches deletes nothing", async () => {
  const { find, emitted } = await mount(Remove, { ...props, typed: "Fl" });
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.confirm, undefined);
});

test("the gateway's refusal is shown", async () => {
  const { find } = await mount(Remove, { ...props, error: "le board est celui d'un poste" });
  assert.equal(find("[role=alert]")!.textContent, "le board est celui d'un poste");
});
