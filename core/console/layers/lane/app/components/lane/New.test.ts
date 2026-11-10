import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { emptyNewLane } from "../../utils/lanes.ts";
import New from "./New.vue";

const fill = async (el: Element | null, value: string) => {
  (el as HTMLInputElement).value = value;
  el!.dispatchEvent(new Event("input"));
  await nextTick();
};
const choose = (el: Element | null, value: string) => {
  (el as HTMLSelectElement).value = value;
  el!.dispatchEvent(new Event("change"));
};
const types = [{ id: "release", label: "Release" }, { id: "feature", label: "Feature" }];
const props = { busy: false, error: "", open: true, types, destinations: ["1.8.0"] };

test("a lane's form updates the page's model, field by field, and is sent once it has an id and a title", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(New, { ...props, form: emptyNewLane(), "onUpdate:form": (f: unknown) => forms.push(f) });
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);   // nothing to open
  await fill(find("[data-test=lane-new-id]"), "1.8.0");
  assert.deepEqual(forms.at(-1), { ...emptyNewLane(), id: "1.8.0" });
  await set({ form: { ...emptyNewLane(), id: "1.8.0" } });
  assert.equal(send.disabled, true);   // an id is not enough
  await fill(find("[data-test=lane-new-title]"), "La 1.8.0");
  await set({ form: { ...emptyNewLane(), id: "1.8.0", title: "La 1.8.0" } });
  await fill(find("[data-test=lane-new-brief]"), "Les cartes de la release.");
  assert.deepEqual(forms.at(-1), { id: "1.8.0", title: "La 1.8.0", brief: "Les cartes de la release.", type: "", destination: "" });
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("the type is chosen among the board's lane types, the first being the default; the lane lands in the trunk or in a lane the brick offers", async () => {
  const forms: unknown[] = [];
  const { find, findAll } = await mount(New, { ...props, form: emptyNewLane(), "onUpdate:form": (f: unknown) => forms.push(f) });
  const type = find("[data-test=lane-new-type]") as HTMLSelectElement;
  assert.deepEqual([...type.options].map((o) => [o.value, o.textContent]), [["", "Release"], ["feature", "Feature"]]);
  const where = find("[data-test=lane-new-destination]") as HTMLSelectElement;
  assert.deepEqual([...where.options].map((o) => [o.value, o.textContent]), [["", "le tronc"], ["1.8.0", "la lane 1.8.0"]]);
  choose(type, "feature");
  assert.deepEqual(forms.at(-1), { ...emptyNewLane(), type: "feature" });
  choose(where, "1.8.0");
  assert.deepEqual(forms.at(-1), { ...emptyNewLane(), destination: "1.8.0" });
  assert.equal(findAll("[data-label=Type]").length, 1);
});

test("a board that declares no lane type offers no type, and the trunk is the only destination without a lane to offer", async () => {
  const { find } = await mount(New, { ...props, types: [], destinations: [], form: emptyNewLane() });
  assert.equal(find("[data-test=lane-new-type]"), null);
  assert.equal((find("[data-test=lane-new-destination]") as HTMLSelectElement).options.length, 1);
});

test("the brick's refusal is shown in the form", async () => {
  const { find } = await mount(New, { ...props, error: "id de lane invalide '1..8'", form: { ...emptyNewLane(), id: "1..8", title: "x" } });
  assert.equal(find("[role=alert]")!.textContent, "id de lane invalide '1..8'");
});
