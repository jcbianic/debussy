import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { emptyLearning } from "../../utils/assignments.ts";
import Learn from "./Learn.vue";

const props = { busy: false, error: "", open: true };

test("the Director chooses which assignments a learning reads, how many of the last ones, and launches it", async () => {
  const forms: unknown[] = [];
  const { find, findAll, set, emitted } = await mount(Learn, { ...props, form: emptyLearning(), "onUpdate:form": (f: unknown) => forms.push(f) });
  assert.equal(find("[data-test=agent-learn-last]"), null);   // its version now: no count
  const [, last] = findAll("[data-test=agent-learn-among] button") as HTMLButtonElement[];
  last!.click();
  assert.deepEqual(forms[0], { among: "last", last: 5 });
  await set({ form: { among: "last", last: 5 } });
  const count = find("[data-test=agent-learn-last]") as HTMLInputElement;
  count.value = "500";
  count.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(forms.at(-1), { among: "last", last: 100 });   // a hundred at most
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("a refusal of the brick is shown in the dialog", async () => {
  const { find } = await mount(Learn, { ...props, error: "aucune affectation de 'lead' à relire", form: emptyLearning() });
  assert.match(document.body.textContent!, /aucune affectation de 'lead' à relire/);
  assert.ok(find("button[type=submit]"));
});

test("no button opens the dialog from outside it: the page opens it", async () => {
  const { findAll } = await mount(Learn, { ...props, form: emptyLearning() });
  const outside = findAll("button").filter((b) => !b.closest("form"));
  assert.deepEqual(outside.map((b) => b.textContent), []);
});
